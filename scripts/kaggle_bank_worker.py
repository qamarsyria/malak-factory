#!/usr/bin/env python3
"""
scripts/kaggle_bank_worker.py
=============================
العامل التنفيذي على Kaggle GPU مع تقارير لحظية كاملة إلى تلجرام في كل مرحلة:
- يتحقق فوراً من وجود CUDA GPU (ويمنع ضياع الساعات على CPU).
- يرسل تقريراً لتلجرام عند: البدء، جاهزية صور المفتاح، نجاح/فشل كل شريحة بالسبب الدقيق، والملخص النهائي (حتى عند الانهيار).
- يولّد لقطات 6 ثوانٍ (145 فريم @ 24fps) عبر RealVisXL V4.0 + LTX-Video، ومؤثرات 5 ثوانٍ عبر Wan2.1.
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

# ضمان طباعة السجل لحظياً بدون تأخير
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

EMBEDDED_RUNTIME_B64 = ""

WORK_DIR = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path("./kaggle_work")
WORK_DIR.mkdir(parents=True, exist_ok=True)
UPLOADED_LOG = WORK_DIR / "kaggle_uploaded.json"
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

VIDEO_W = 720
VIDEO_H = 1280
OUT_FPS = 24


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
    """يرسل رسالة تقرير فورية على تلجرام، ولا يوقف التنفيذ إذا تعذر الإرسال."""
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
    pkgs = ["diffusers>=0.33.0", "transformers>=4.46.0", "accelerate>=0.34.0", "ftfy", "sentencepiece", "imageio-ffmpeg"]
    print("📦 التأكد من حزم Diffusers الحديثة على Kaggle...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", *pkgs], check=False)


def _clear_hf_cache():
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
    for p in (Path.home() / ".cache" / "huggingface", Path("/root/.cache/huggingface")):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)


def _upscale_to_hd_24fps(raw_mp4: Path, out_mp4: Path, target_dur: float) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
                "-t", f"{target_dur:.2f}",
                "-vf", (
                    f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,"
                    f"fps={OUT_FPS},unsharp=3:3:0.35,format=yuv420p,setsar=1"
                ),
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ],
            check=True, timeout=120,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ خطأ تحويل دقة الفيديو: {e}", flush=True)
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
    caption = f"#{clean_tag} | scope:{task.get('scope','shared')} | kind:{task.get('kind','world')} | src:kaggle"
    try:
        with open(video_path, "rb") as vf:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendVideo",
                data={"chat_id": chat_id, "caption": caption, "supports_streaming": "true"},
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
                    "source": "kaggle",
                }
        print(f"❌ فشل رفع #{clean_tag}: {r.text[:160]}", flush=True)
    except Exception as e:
        print(f"⚠️ خطأ رفع #{clean_tag}: {str(e)[:100]}", flush=True)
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


def _run_ltx_i2v_batch(
    tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
):
    if not tasks:
        return
    import torch
    from diffusers import EulerAncestralDiscreteScheduler, LTXImageToVideoPipeline, StableDiffusionXLPipeline
    from diffusers.utils import export_to_video, load_image

    t0 = time.time()
    _send_report(bot_token, report_chat_id, f"📸 [Kaggle] جاري تحميل RealVisXL V4.0 لرسم {len(tasks)} صور مفتاح...")
    sdxl = StableDiffusionXLPipeline.from_pretrained(
        "SG161222/RealVisXL_V4.0_Lightning",
        torch_dtype=torch.float16,
        use_safetensors=True,
    )
    sdxl.scheduler = EulerAncestralDiscreteScheduler.from_config(sdxl.scheduler.config)
    sdxl.enable_model_cpu_offload()

    neg_char = (
        "Pixar, Disney, 3D cartoon, plastic toy, anime, 2D illustration, flat drawing, low detail, "
        "beard, mustache, stubble, facial hair, adult man, uncovered female hair, ponytail showing, "
        "short sleeves, bare arms, immodest clothes, deformed face, cross-eyed, extra fingers, text, watermark"
    )
    neg_world = "Pixar, Disney, cartoon, 3D plastic toy, flat 2D painting, low quality, people, human faces, ugly, deformed, text, watermark"

    keyframes: list[tuple[dict, Path]] = []
    for i, task in enumerate(tasks, 1):
        tag = task["tag"]
        is_char = task.get("kind") in ("char_portrait", "char_action")
        try:
            gen = torch.Generator(device="cpu").manual_seed(5000 + abs(hash(tag)) % 90000)
            img = sdxl(
                prompt=task["prompt_en"],
                negative_prompt=neg_char if is_char else neg_world,
                width=768,
                height=1344,
                num_inference_steps=8,
                guidance_scale=1.8,
                generator=gen,
            ).images[0]
            kf_path = WORK_DIR / f"kf_{tag}.jpg"
            img.resize((480, 832)).save(kf_path, "JPEG", quality=95)
            keyframes.append((task, kf_path))
        except Exception as e:
            stats["failed"].append(f"#{tag} (صورة مفتاح): {str(e)[:90]}")
            _send_report(bot_token, report_chat_id, f"⚠️ [Kaggle] فشل رسم صورة مفتاح #{tag}:\n{str(e)[:250]}")

    del sdxl
    _clear_hf_cache()

    if not keyframes:
        return

    _send_report(bot_token, report_chat_id, f"🎥 [Kaggle] تم رسم {len(keyframes)} صور في {(time.time()-t0)/60:.1f} د. جاري تحميل LTX-Video للتحريك (6 ثوانٍ/شريحة)...")
    ltx = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
    ltx.enable_model_cpu_offload()
    ltx.vae.enable_tiling()

    for i, (task, kf_path) in enumerate(keyframes, 1):
        tag = task["tag"]
        is_char = task.get("kind") in ("char_portrait", "char_action")
        clip_t0 = time.time()
        try:
            img_in = load_image(str(kf_path))
            if is_char:
                motion_p = f"natural realistic live-action film motion, gentle blinking, natural breathing and movement, warm sunlight, {task['prompt_en'][:220]}"
                neg_m = "worst quality, inconsistent motion, blurry, jittery, distorted face, beard, uncovered hair, cartoon"
            else:
                motion_p = f"sweeping epic cinema camera glide, flowing water and mist, swaying foliage, floating golden light particles, ultra-smooth motion, {task['prompt_en'][:220]}"
                neg_m = "worst quality, static frozen frame, blurry, jittery, people, cartoon, text, watermark"

            frames = ltx(
                image=img_in,
                prompt=motion_p,
                negative_prompt=neg_m,
                width=480,
                height=832,
                num_frames=145,
                num_inference_steps=24,
                guidance_scale=3.5,
                decode_timestep=0.05,
                image_cond_noise_scale=0.025,
            ).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=OUT_FPS)
            if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=6.0):
                rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, 6.0)
                if rec:
                    _record_and_pin(rec, all_records, bot_token, bank_chat_id)
                    stats["ok"].append(tag)
                    _send_report(bot_token, report_chat_id, f"✅ [Kaggle {i}/{len(keyframes)}] تم رفع #{tag} للبنك خلال {(time.time()-clip_t0)/60:.1f} دقيقة!")
                else:
                    stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
            kf_path.unlink(missing_ok=True)
        except Exception as e:
            stats["failed"].append(f"#{tag}: {str(e)[:90]}")
            _send_report(bot_token, report_chat_id, f"❌ [Kaggle] فشل تحريك #{tag}:\n{str(e)[:300]}")
            gc.collect()
            torch.cuda.empty_cache()

    del ltx
    _clear_hf_cache()


def _run_fx_overlay_batch(
    tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
):
    if not tasks:
        return
    import torch
    from diffusers import AutoencoderKLWan, WanPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from diffusers.utils import export_to_video

    _send_report(bot_token, report_chat_id, f"✨ [Kaggle] جاري تحميل Wan2.1 لتوليد {len(tasks)} طبقة مؤثرات (5 ثوانٍ)...")
    model_id = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32)
    scheduler = UniPCMultistepScheduler(prediction_type="flow_prediction", use_flow_sigmas=True, num_train_timesteps=1000, flow_shift=3.0)
    pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=torch.float16)
    pipe.scheduler = scheduler
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()

    neg_overlay = "white background, gray background, daytime sky, landscape, room, people, text, watermark, blurry"

    for i, task in enumerate(tasks, 1):
        tag = task["tag"]
        clip_t0 = time.time()
        try:
            gen = torch.Generator(device="cpu").manual_seed(1000 + abs(hash(tag)) % 90000)
            frames = pipe(
                prompt=task["prompt_en"],
                negative_prompt=neg_overlay,
                height=832,
                width=480,
                num_frames=81,
                num_inference_steps=24,
                guidance_scale=5.0,
                generator=gen,
            ).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=16)
            if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=5.0):
                rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, 5.0)
                if rec:
                    _record_and_pin(rec, all_records, bot_token, bank_chat_id)
                    stats["ok"].append(tag)
                    _send_report(bot_token, report_chat_id, f"✅ [Kaggle FX {i}/{len(tasks)}] تم رفع #{tag} خلال {(time.time()-clip_t0)/60:.1f} دقيقة!")
                else:
                    stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
        except Exception as e:
            stats["failed"].append(f"#{tag}: {str(e)[:90]}")
            _send_report(bot_token, report_chat_id, f"❌ [Kaggle FX] فشل #{tag}:\n{str(e)[:300]}")
            gc.collect()
            torch.cuda.empty_cache()

    del pipe, vae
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
            _send_report(bot_token, report_chat_id, "ℹ️ [Kaggle] لا توجد مهام توليد جديدة في هذه الدفعة.")
            return

        tags_str = " ، ".join(f"#{t['tag']}" for t in tasks)
        _send_report(
            bot_token,
            report_chat_id,
            f"🚀 [Kaggle] بدأ المصنع العمل!\n"
            f"🖥 الكرت: {gpu_name} (×{gpu_cnt} | {vram_gb:.1f}GB VRAM)\n"
            f"📦 الشرائح ({len(tasks)}): {tags_str}",
        )

        all_records = _load_existing_pinned_records(bot_token, bank_chat_id)
        fx_tasks = [t for t in tasks if t.get("kind") == "overlay"]
        ltx_tasks = [t for t in tasks if t.get("kind") != "overlay"]

        _run_ltx_i2v_batch(ltx_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats)
        _run_fx_overlay_batch(fx_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats)

    except Exception as e:
        crash_err = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()[-600:]}"
        raise
    finally:
        mins = (time.time() - start_ts) / 60.0
        summary = (
            f"🏁 [Kaggle] تقرير انتهاء الدفعة (المدة: {mins:.1f} دقيقة)\n"
            f"✅ نجح: {len(stats['ok'])} ({', '.join(stats['ok']) or 'لا يوجد'})\n"
            f"❌ فشل: {len(stats['failed'])}"
        )
        if stats["failed"]:
            summary += "\nتفاصيل الفشل:\n" + "\n".join(stats["failed"][:4])
        if crash_err:
            summary += f"\n🚨 توقف غير متوقع:\n{crash_err[:800]}"
        _send_report(bot_token, report_chat_id, summary)


if __name__ == "__main__":
    main()
