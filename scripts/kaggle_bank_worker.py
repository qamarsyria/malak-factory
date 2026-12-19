#!/usr/bin/env python3
"""
scripts/kaggle_bank_worker.py
=============================
مصنع شرائح فيديو القصص عالي الجودة على Kaggle GPU:
- يثبّت huggingface-hub<2.0 و pillow<13.0 لمنع تعارض الحزم في Kaggle.
- يرسم الصور المفتاح بجودة IMAX 70mm عبر Z-Image-Turbo (واحتياط RealVisXL_V5.0).
- يحرّك الصور عبر Wan 2.2 TI2V-5B (واحتياط LTX-Video bfloat16).
- يكتب أي خطأ في worker_error.log ويرسله لتلجرام ليقرأه GitHub أيضاً.
"""

from __future__ import annotations

import base64
import gc
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

EMBEDDED_RUNTIME_B64 = ""

WORK_DIR = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path("./kaggle_work")
WORK_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR = Path("/kaggle/tmp/hf_cache") if Path("/kaggle/tmp").exists() else Path("/tmp/hf_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ["HF_HOME"] = str(CACHE_DIR)
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

UPLOADED_LOG = WORK_DIR / "kaggle_uploaded.json"
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"
ERROR_LOG = WORK_DIR / "worker_error.log"

VIDEO_W = 720
VIDEO_H = 1280
OUT_FPS = 24
WAN_NUM_FRAMES = int(os.getenv("WAN_NUM_FRAMES", "97"))


def _append_error_log(msg: str):
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(msg.rstrip() + "\n---\n")
    except Exception:
        pass


def _load_runtime_config() -> dict:
    cfg: dict = {}
    if EMBEDDED_RUNTIME_B64:
        try:
            cfg = json.loads(base64.b64decode(EMBEDDED_RUNTIME_B64.encode("ascii")).decode("utf-8"))
        except Exception:
            cfg = {}

    try:
        from kaggle_secrets import UserSecretsClient
        usc = UserSecretsClient()
        for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
            if not cfg.get(key):
                try:
                    val = usc.get_secret(key)
                    if val:
                        cfg[key] = val.strip()
                except Exception:
                    pass
    except Exception:
        pass

    for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
        if os.getenv(key):
            cfg[key] = os.getenv(key, "").strip()

    if cfg.get("HF_TOKEN"):
        os.environ["HF_TOKEN"] = cfg["HF_TOKEN"]
    return cfg


def _send_report(bot_token: str, report_chat_id: str, text: str):
    print(f"📣 {text}", flush=True)
    if not bot_token or not report_chat_id:
        return
    try:
        import requests
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": report_chat_id, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _ensure_deps():
    print("📦 تثبيت الحزم اللازمة مع منع تعارض huggingface-hub و pillow...", flush=True)
    res = subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "-q", "-U",
            "huggingface-hub>=0.34.0,<2.0", "pillow>=10.0.0,<13.0",
            "diffusers>=0.36.0", "transformers>=4.49.0", "accelerate>=1.0.0",
            "bitsandbytes>=0.44.0", "safetensors", "ftfy", "sentencepiece", "imageio-ffmpeg",
        ],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        _append_error_log(f"pip install warning:\n{(res.stderr or res.stdout)[-1000:]}")
    try:
        from diffusers import WanImageToVideoPipeline, ZImagePipeline  # noqa: F401
    except ImportError:
        print("📦 تثبيت diffusers من GitHub main...", flush=True)
        res2 = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "--no-deps", "git+https://github.com/huggingface/diffusers.git"],
            capture_output=True, text=True,
        )
        if res2.returncode != 0:
            _append_error_log(f"diffusers git install failed:\n{(res2.stderr or res2.stdout)[-1000:]}")
            raise RuntimeError(f"فشل تثبيت diffusers: {(res2.stderr or '')[-300:]}")


def _clear_hf_cache():
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    for p in (CACHE_DIR, Path.home() / ".cache" / "huggingface", Path("/root/.cache/huggingface")):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _ffmpeg_cfr_args() -> list[str]:
    try:
        r = subprocess.run(["ffmpeg", "-h"], capture_output=True, text=True, timeout=10)
        if "-fps_mode" in (r.stdout or "") + (r.stderr or ""):
            return ["-fps_mode", "cfr"]
    except Exception:
        pass
    return ["-vsync", "cfr"]


def _upscale_to_hd_24fps(raw_mp4: Path, out_mp4: Path, target_dur: float | None = None) -> bool:
    try:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4)]
        if target_dur:
            cmd += ["-t", f"{target_dur:.2f}"]
        cmd += [
            "-vf", (
                f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,"
                f"fps={OUT_FPS},unsharp=5:5:0.35:5:5:0.0,format=yuv420p,setsar=1"
            ),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            *_ffmpeg_cfr_args(), "-an", str(out_mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
        if res.returncode != 0:
            err = f"FFmpeg error: {(res.stderr or '')[:400]}"
            print(f"⚠️ {err}", flush=True)
            _append_error_log(err)
            return False
        return out_mp4.exists() and out_mp4.stat().st_size > 15000
    except Exception as e:
        _append_error_log(f"FFmpeg exception: {e}")
        return False


def _load_existing_pinned_records(bot_token: str, chat_id: str) -> list[dict]:
    import requests
    if not bot_token or not chat_id:
        return []
    try:
        r = requests.get(f"https://api.telegram.org/bot{bot_token}/getChat", params={"chat_id": chat_id}, timeout=20)
        if r.status_code != 200 or not r.json().get("ok"):
            return []
        pinned = (r.json().get("result") or {}).get("pinned_message") or {}
        doc = pinned.get("document") or {}
        fid = doc.get("file_id")
        if not fid or "bank_index" not in (doc.get("file_name") or "").lower():
            return []
        gf = requests.get(f"https://api.telegram.org/bot{bot_token}/getFile", params={"file_id": fid}, timeout=20)
        fpath = (gf.json().get("result") or {}).get("file_path")
        if not fpath:
            return []
        dl = requests.get(f"https://api.telegram.org/file/bot{bot_token}/{fpath}", timeout=30)
        if dl.status_code == 200:
            data = dl.json()
            return data if isinstance(data, list) else data.get("records", [])
    except Exception:
        pass
    return []


def _publish_pinned_index(records: list[dict], bot_token: str, chat_id: str):
    import requests
    if not bot_token or not chat_id or not records:
        return
    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(BANK_INDEX_FILE, "rb") as df:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendDocument",
                data={"chat_id": chat_id, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"},
                files={"document": df},
                timeout=45,
            )
        if r.status_code == 200 and r.json().get("ok"):
            mid = r.json()["result"]["message_id"]
            requests.post(
                f"https://api.telegram.org/bot{bot_token}/pinChatMessage",
                data={"chat_id": chat_id, "message_id": mid, "disable_notification": "true"},
                timeout=20,
            )
    except Exception as e:
        print(f"   ⚠️ تعذر تثبيت الفهرس: {str(e)[:80]}", flush=True)


def _upload_to_telegram(video_path: Path, task: dict, bot_token: str, chat_id: str, default_dur: float) -> dict | None:
    import requests
    if not bot_token or not chat_id or not video_path.exists():
        return None
    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", task["tag"])
    ap = task.get("audio_profile", "none")
    caption = f"#{clean_tag} | scope:{task.get('scope','islamic')} | kind:{task.get('kind','world')} | origin:ai_drawn | src:kaggle_wan22"
    if ap and ap != "none":
        caption += f" | sfx:{ap}"
    try:
        with open(video_path, "rb") as vf:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendVideo",
                data={"chat_id": chat_id, "caption": caption[:1000], "supports_streaming": "true", "disable_notification": "true"},
                files={"video": vf},
                timeout=120,
            )
        data = r.json() if r.status_code == 200 else {}
        if data.get("ok"):
            msg = data["result"]
            vid_obj = msg.get("video") or msg.get("document") or {}
            fid = vid_obj.get("file_id")
            if fid:
                return {
                    "tag": clean_tag,
                    "file_id": fid,
                    "msg_id": msg.get("message_id", 0),
                    "duration": float(vid_obj.get("duration") or default_dur),
                    "source": "kaggle_wan22",
                    "origin": "ai_drawn",
                    "audio_profile": ap,
                    "keywords_ar": str(task.get("keywords_ar") or "")[:160],
                }
        err = f"فشل رفع #{clean_tag}: {r.text[:200]}"
        print(f"❌ {err}", flush=True)
        _append_error_log(err)
    except Exception as e:
        _append_error_log(f"خطأ رفع #{clean_tag}: {e}")
    return None


def _record_and_pin(rec: dict, all_records: list[dict], bot_token: str, chat_id: str):
    session_recs = []
    if UPLOADED_LOG.exists():
        try:
            session_recs = json.loads(UPLOADED_LOG.read_text(encoding="utf-8"))
        except Exception:
            session_recs = []
    session_recs.append(rec)
    UPLOADED_LOG.write_text(json.dumps(session_recs, ensure_ascii=False, indent=2), encoding="utf-8")

    if not any(r.get("file_id") == rec["file_id"] for r in all_records):
        all_records.append(rec)
    _publish_pinned_index(all_records, bot_token, chat_id)


def _generate_worldclass_keyframes(
    tasks: list[dict],
    bot_token: str,
    report_chat_id: str,
    stats: dict,
) -> list[tuple[dict, Path]]:
    if not tasks:
        return []
    import torch

    keyframes: list[tuple[dict, Path]] = []
    t0 = time.time()
    use_zimage = True
    pipe = None

    try:
        from diffusers import ZImagePipeline
        _send_report(bot_token, report_chat_id, f"🎨 [Kaggle] جاري تحميل Z-Image-Turbo لرسم {len(tasks)} صور مفتاح...")
        pipe = ZImagePipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
    except Exception as e:
        use_zimage = False
        _append_error_log(f"Z-Image-Turbo fallback: {traceback.format_exc()[-500:]}")
        _clear_hf_cache()
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
        _send_report(bot_token, report_chat_id, f"📸 [Kaggle] تحويل الرسم إلى RealVisXL_V5.0 (سبب التحويل: {str(e)[:120]})...")
        pipe = StableDiffusionXLPipeline.from_pretrained(
            "SG161222/RealVisXL_V5.0",
            torch_dtype=torch.float16,
            use_safetensors=True,
        )
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
        pipe.enable_model_cpu_offload()

    neg_world = (
        "Pixar, Disney, cartoon, 3D render, Unreal Engine, CGI, plastic, video game, flat 2D painting, "
        "low quality, people, human faces, women, angels, wings, books, notebooks, ugly, deformed, text, watermark"
    )

    for task in tasks:
        tag = task["tag"]
        raw_p = task["prompt_en"]
        full_prompt = raw_p if "IMAX" in raw_p else f"masterpiece IMAX 70mm ARRI Alexa 65 raw cinema photograph, {raw_p}"
        try:
            gen = torch.Generator(device="cpu").manual_seed(5000 + abs(hash(tag)) % 90000)
            if use_zimage:
                img = pipe(
                    prompt=full_prompt,
                    height=1344,
                    width=768,
                    num_inference_steps=9,
                    guidance_scale=0.0,
                    generator=gen,
                ).images[0]
            else:
                img = pipe(
                    prompt=full_prompt,
                    negative_prompt=neg_world,
                    width=768,
                    height=1344,
                    num_inference_steps=28,
                    guidance_scale=5.5,
                    generator=gen,
                ).images[0]
            kf_path = WORK_DIR / f"kf_{tag}.jpg"
            img.resize((480, 832)).save(kf_path, "JPEG", quality=96)
            keyframes.append((task, kf_path))
        except Exception as e:
            _append_error_log(f"Keyframe #{tag} failed:\n{traceback.format_exc()[-500:]}")
            stats["failed"].append(f"#{tag} (صورة مفتاح): {str(e)[:120]}")
            _send_report(bot_token, report_chat_id, f"⚠️ [Kaggle] فشل رسم صورة مفتاح #{tag}:\n{str(e)[:250]}")

    del pipe
    _clear_hf_cache()
    if keyframes:
        _send_report(bot_token, report_chat_id, f"✅ [Kaggle] اكتمل رسم {len(keyframes)} صور في {(time.time()-t0)/60:.1f} د.")
    return keyframes


def _load_wan22_pipelines():
    import torch
    from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanPipeline
    from transformers import BitsAndBytesConfig, UMT5EncoderModel

    model_id = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    q4_cfg = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
    )
    text_encoder = UMT5EncoderModel.from_pretrained(
        model_id,
        subfolder="text_encoder",
        torch_dtype=torch.float16,
        quantization_config=q4_cfg,
    )
    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32)
    i2v_pipe = WanImageToVideoPipeline.from_pretrained(
        model_id,
        text_encoder=text_encoder,
        vae=vae,
        torch_dtype=torch.float16,
    )
    i2v_pipe.enable_model_cpu_offload()
    i2v_pipe.vae.enable_tiling()
    i2v_pipe.vae.enable_slicing()

    t2v_pipe = WanPipeline(**i2v_pipe.components)
    t2v_pipe.enable_model_cpu_offload()
    t2v_pipe.vae.enable_tiling()
    t2v_pipe.vae.enable_slicing()
    return i2v_pipe, t2v_pipe


def _run_video_batch(
    keyframes: list[tuple[dict, Path]],
    overlay_tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
):
    if not keyframes and not overlay_tasks:
        return
    import torch
    from diffusers.utils import export_to_video, load_image

    i2v_pipe = None
    t2v_pipe = None
    use_wan = True
    try:
        _send_report(bot_token, report_chat_id, f"🎬 [Kaggle] جاري تحميل Wan 2.2 TI2V-5B لتحريك {len(keyframes) + len(overlay_tasks)} شرائح...")
        i2v_pipe, t2v_pipe = _load_wan22_pipelines()
    except Exception as e:
        use_wan = False
        _append_error_log(f"Wan 2.2 load fallback:\n{traceback.format_exc()[-500:]}")
        _clear_hf_cache()
        from diffusers import LTXImageToVideoPipeline
        _send_report(bot_token, report_chat_id, f"🎥 [Kaggle] تحويل التحريك إلى LTX-Video (سبب التحويل: {str(e)[:120]})...")
        i2v_pipe = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.bfloat16)
        i2v_pipe.enable_model_cpu_offload()
        i2v_pipe.vae.enable_tiling()

    total = len(keyframes) + len(overlay_tasks)
    idx = 0

    for task, kf_path in keyframes:
        idx += 1
        tag = task["tag"]
        clip_t0 = time.time()
        try:
            img_in = load_image(str(kf_path))
            motion_p = f"sweeping epic IMAX cinema camera glide, authentic natural physics, flowing elements, ultra-smooth 24fps motion, {task['prompt_en'][:230]}"
            neg_m = "worst quality, static frozen frame, blurry, jittery, people, faces, women, wings, cartoon, 3D CGI, text, watermark"

            gen = torch.Generator(device="cpu").manual_seed(7000 + abs(hash(tag)) % 90000)
            if use_wan:
                frames = i2v_pipe(
                    image=img_in,
                    prompt=motion_p,
                    negative_prompt=neg_m,
                    height=832,
                    width=480,
                    num_frames=WAN_NUM_FRAMES,
                    num_inference_steps=25,
                    guidance_scale=5.0,
                    generator=gen,
                ).frames[0]
            else:
                frames = i2v_pipe(
                    image=img_in,
                    prompt=motion_p,
                    negative_prompt=neg_m,
                    width=480,
                    height=832,
                    num_frames=WAN_NUM_FRAMES,
                    num_inference_steps=24,
                    guidance_scale=3.5,
                    decode_timestep=0.05,
                    decode_noise_scale=0.025,
                    generator=gen,
                ).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=OUT_FPS)
            if _upscale_to_hd_24fps(raw_mp4, hd_mp4):
                dur_sec = round(WAN_NUM_FRAMES / float(OUT_FPS), 2)
                rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, dur_sec)
                if rec:
                    _record_and_pin(rec, all_records, bot_token, bank_chat_id)
                    stats["ok"].append(tag)
                    _send_report(bot_token, report_chat_id, f"✅ [Kaggle {idx}/{total}] تم رفع شريحة القصة #{tag} ({dur_sec:.1f}ث) خلال {(time.time()-clip_t0)/60:.1f} د!")
                else:
                    stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
            else:
                stats["failed"].append(f"#{tag} (فشل FFmpeg)")
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
            kf_path.unlink(missing_ok=True)
        except Exception as e:
            _append_error_log(f"Video #{tag} failed:\n{traceback.format_exc()[-600:]}")
            stats["failed"].append(f"#{tag}: {str(e)[:120]}")
            _send_report(bot_token, report_chat_id, f"❌ [Kaggle] فشل تحريك #{tag}:\n{str(e)[:300]}")
            gc.collect()
            torch.cuda.empty_cache()

    if overlay_tasks and t2v_pipe is not None:
        neg_overlay = "white background, gray background, daytime sky, landscape, room, people, text, watermark, blurry"
        for task in overlay_tasks:
            idx += 1
            tag = task["tag"]
            clip_t0 = time.time()
            try:
                gen = torch.Generator(device="cpu").manual_seed(1000 + abs(hash(tag)) % 90000)
                frames = t2v_pipe(
                    prompt=task["prompt_en"],
                    negative_prompt=neg_overlay,
                    height=832,
                    width=480,
                    num_frames=WAN_NUM_FRAMES,
                    num_inference_steps=25,
                    guidance_scale=5.0,
                    generator=gen,
                ).frames[0]

                raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
                hd_mp4 = WORK_DIR / f"{tag}.mp4"
                export_to_video(frames, str(raw_mp4), fps=OUT_FPS)
                if _upscale_to_hd_24fps(raw_mp4, hd_mp4):
                    dur_sec = round(WAN_NUM_FRAMES / float(OUT_FPS), 2)
                    rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, dur_sec)
                    if rec:
                        _record_and_pin(rec, all_records, bot_token, bank_chat_id)
                        stats["ok"].append(tag)
                        _send_report(bot_token, report_chat_id, f"✅ [Kaggle FX {idx}/{total}] تم رفع #{tag} ({dur_sec:.1f}ث) خلال {(time.time()-clip_t0)/60:.1f} د!")
                    else:
                        stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
                else:
                    stats["failed"].append(f"#{tag} (فشل FFmpeg)")
                raw_mp4.unlink(missing_ok=True)
                hd_mp4.unlink(missing_ok=True)
            except Exception as e:
                _append_error_log(f"FX #{tag} failed:\n{traceback.format_exc()[-600:]}")
                stats["failed"].append(f"#{tag}: {str(e)[:120]}")
                _send_report(bot_token, report_chat_id, f"❌ [Kaggle FX] فشل #{tag}:\n{str(e)[:300]}")
                gc.collect()
                torch.cuda.empty_cache()

    del i2v_pipe, t2v_pipe
    _clear_hf_cache()


def main():
    start_ts = time.time()
    cfg = _load_runtime_config()
    bot_token = cfg.get("TELEGRAM_BOT_TOKEN", "")
    bank_chat_id = cfg.get("TELEGRAM_BANK_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID", "")
    report_chat_id = cfg.get("TELEGRAM_REPORT_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID") or bank_chat_id

    stats: dict = {"ok": [], "failed": []}
    crash_err = ""

    try:
        _ensure_deps()
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("No CUDA GPU detected! تم تشغيل Kaggle بدون كرت شاشة GPU.")

        gpu_name = torch.cuda.get_device_name(0)
        gpu_cnt = torch.cuda.device_count()
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)

        tasks = cfg.get("tasks", [])
        if not tasks and len(sys.argv) > 1 and Path(sys.argv[1]).exists():
            tasks = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))

        if not tasks:
            _send_report(bot_token, report_chat_id, "ℹ️ [Kaggle] لا توجد مهام فيديو قصص جديدة في هذه الدفعة.")
            return

        tags_str = " ، ".join(f"#{t['tag']}" for t in tasks)
        _send_report(
            bot_token,
            report_chat_id,
            f"🚀 [Kaggle] بدأ مصنع شرائح فيديو القصص العمل!\n"
            f"🖥 الكرت: {gpu_name} (×{gpu_cnt} | {vram_gb:.1f}GB VRAM)\n"
            f"📦 الشرائح ({len(tasks)}): {tags_str}",
        )

        all_records = _load_existing_pinned_records(bot_token, bank_chat_id)
        overlay_tasks = [t for t in tasks if t.get("kind") == "overlay"]
        story_tasks = [t for t in tasks if t.get("kind") != "overlay"]

        keyframes = _generate_worldclass_keyframes(story_tasks, bot_token, report_chat_id, stats)
        _run_video_batch(keyframes, overlay_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats)

    except Exception as e:
        crash_err = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()[-800:]}"
        _append_error_log(crash_err)
        raise
    finally:
        mins = (time.time() - start_ts) / 60.0
        summary = (
            f"🏁 [Kaggle] تقرير انتهاء الدفعة (المدة: {mins:.1f} دقيقة)\n"
            f"✅ نجح: {len(stats['ok'])} ({', '.join(stats['ok']) or 'لا يوجد'})\n"
            f"❌ فشل: {len(stats['failed'])}"
        )
        if stats["failed"]:
            summary += "\nتفاصيل الفشل:\n" + "\n".join(stats["failed"][:5])
        if crash_err:
            summary += f"\n🚨 توقف غير متوقع:\n{crash_err[:800]}"
        _send_report(bot_token, report_chat_id, summary)


if __name__ == "__main__":
    main()
