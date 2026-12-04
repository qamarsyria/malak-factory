#!/usr/bin/env python3
"""
scripts/kaggle_bank_worker.py
=============================
العامل التنفيذي المتسلسل الذكي على Kaggle GPU:
- يستلم دفعة متتالية (مثلاً 6 شرائح) ويتخطى أي شريحة موجودة بالفعل في فهرس تلجرام.
- يحمّل نموذج الفيديو مرة واحدة، وبمجرد رفع الشريحة على تلجرام يبدأ بالتالية فوراً.
- يستخدم inspect.signature للتكيف مع معاملات Diffusers، ويعالج CUDA OOM ذاتياً.
- يدعم (اختيارياً) إطلاق الدفعة التالية على GitHub Actions فور انتهاء هذه الجلسة عبر GH_CHAIN_PAT.
"""

from __future__ import annotations

import base64
import ctypes
import gc
import inspect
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
UPLOADED_LOG = WORK_DIR / "kaggle_uploaded.json"
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"
DEBUG_LOG_FILE = WORK_DIR / "worker_debug.log"

VIDEO_W = 720
VIDEO_H = 1280
OUT_FPS = 24
SAFE_MAX_RUNTIME_SEC = 4500  # 75 دقيقة داخل مهلة كاجل 90 دقيقة (-t 5400)


def _write_debug(line: str):
    ts = time.strftime("%H:%M:%S")
    try:
        with open(DEBUG_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {line}\n")
    except Exception:
        pass


def _load_runtime_config() -> dict:
    cfg: dict = {}
    if EMBEDDED_RUNTIME_B64:
        try:
            cfg = json.loads(base64.b64decode(EMBEDDED_RUNTIME_B64.encode("ascii")).decode("utf-8"))
        except Exception:
            cfg = {}

    for key in (
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_BANK_CHAT_ID",
        "TELEGRAM_REPORT_CHAT_ID",
        "TELEGRAM_CHAT_ID",
        "HF_TOKEN",
        "GH_CHAIN_PAT",
        "GH_REPO",
    ):
        if os.getenv(key):
            cfg[key] = os.getenv(key, "").strip()

    try:
        from kaggle_secrets import UserSecretsClient
        usc = UserSecretsClient()
        for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
            if not cfg.get(key):
                try:
                    val = usc.get_secret(key)
                    if val and val.strip():
                        cfg[key] = val.strip()
                except Exception:
                    pass
    except Exception:
        pass

    if cfg.get("HF_TOKEN"):
        os.environ["HF_TOKEN"] = cfg["HF_TOKEN"]
    return cfg


def _send_report(bot_token: str, report_chat_id: str, text: str):
    print(f"📣 {text}", flush=True)
    _write_debug(f"REPORT: {text}")
    if not bot_token or not report_chat_id:
        msg = f"⚠️ [TG Skipped] token={bool(bot_token)} chat_id={bool(report_chat_id)}"
        print(msg, flush=True)
        _write_debug(msg)
        return
    try:
        import requests
        for attempt in range(2):
            r = requests.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": report_chat_id, "text": text[:3900], "disable_web_page_preview": True},
                timeout=15,
            )
            if r.status_code == 429 and attempt == 0:
                wait_s = min(15, int((r.json().get("parameters") or {}).get("retry_after", 3)))
                time.sleep(wait_s)
                continue
            if r.status_code != 200:
                err = f"⚠️ [TG HTTP {r.status_code}] {r.text[:200]}"
                print(err, flush=True)
                _write_debug(err)
            break
    except Exception as e:
        err = f"⚠️ [TG Error] {type(e).__name__}: {str(e)[:180]}"
        print(err, flush=True)
        _write_debug(err)


def _get_sys_health() -> str:
    ram_txt = "?"
    try:
        mem = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2:
                mem[parts[0].rstrip(":")] = int(parts[1]) / (1024 * 1024)
        avail = mem.get("MemAvailable", 0.0)
        tot = mem.get("MemTotal", 0.0)
        if tot > 0:
            ram_txt = f"{avail:.1f}/{tot:.1f}GB RAM"
    except Exception:
        pass

    disk_txt = "?"
    try:
        du = shutil.disk_usage(WORK_DIR)
        disk_txt = f"{du.free / (1024**3):.1f}GB Free"
    except Exception:
        pass
    return f"{ram_txt} | {disk_txt}"


def _ensure_deps():
    need_install = False
    try:
        import diffusers
        from diffusers import LTXImageToVideoPipeline, WanPipeline  # noqa: F401
        import transformers  # noqa: F401
        import accelerate  # noqa: F401
        import imageio_ffmpeg  # noqa: F401
        ver = tuple(int(x) for x in diffusers.__version__.split(".")[:2] if x.isdigit())
        if ver < (0, 33):
            need_install = True
    except Exception:
        need_install = True

    if not need_install:
        _write_debug("Diffusers already ready, skipping pip install.")
        return

    pkgs = ["diffusers>=0.33.0", "transformers>=4.46.0", "accelerate>=0.34.0", "ftfy", "sentencepiece", "imageio-ffmpeg"]
    _write_debug("Installing/upgrading diffusers stack...")
    res = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", *pkgs], capture_output=True, text=True)
    if res.returncode != 0:
        _write_debug(f"pip warning: {res.stderr[-300:]}")


def _trim_memory():
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except Exception:
        pass


def _clear_hf_cache():
    _trim_memory()
    for p in (Path.home() / ".cache" / "huggingface", Path("/root/.cache/huggingface")):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)


def _filter_call_kwargs(fn, kwargs: dict) -> dict:
    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return kwargs
        filtered = {}
        for k, v in kwargs.items():
            if k in params:
                filtered[k] = v
            elif k == "decode_noise_scale" and "image_cond_noise_scale" in params:
                filtered["image_cond_noise_scale"] = v
        return filtered
    except Exception:
        return kwargs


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
        _write_debug(f"ffmpeg error: {e}")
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
        for _ in range(3):
            with open(BANK_INDEX_FILE, "rb") as df:
                r = requests.post(
                    f"https://api.telegram.org/bot{bot_token}/sendDocument",
                    data={"chat_id": chat_id, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"},
                    files={"document": df},
                    timeout=45,
                )
            if r.status_code == 429:
                wait_s = min(20, int((r.json().get("parameters") or {}).get("retry_after", 4)))
                time.sleep(wait_s)
                continue
            if r.status_code == 200 and r.json().get("ok"):
                mid = r.json()["result"]["message_id"]
                requests.post(
                    f"https://api.telegram.org/bot{bot_token}/pinChatMessage",
                    data={"chat_id": chat_id, "message_id": mid, "disable_notification": "true"},
                    timeout=20,
                )
            break
    except Exception as e:
        _write_debug(f"pin error: {str(e)[:80]}")


def _upload_to_telegram(video_path: Path, task: dict, bot_token: str, chat_id: str, default_dur: float) -> dict | None:
    import requests
    if not bot_token or not chat_id or not video_path.exists():
        return None
    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", task["tag"])
    caption = f"#{clean_tag} | scope:{task.get('scope','shared')} | kind:{task.get('kind','world')} | src:kaggle"
    for attempt in range(3):
        try:
            with open(video_path, "rb") as vf:
                r = requests.post(
                    f"https://api.telegram.org/bot{bot_token}/sendVideo",
                    data={"chat_id": chat_id, "caption": caption, "supports_streaming": "true"},
                    files={"video": vf},
                    timeout=120,
                )
            if r.status_code == 429:
                wait_s = min(20, int((r.json().get("parameters") or {}).get("retry_after", 5)))
                time.sleep(wait_s)
                continue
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
            _write_debug(f"upload fail #{clean_tag}: HTTP {r.status_code} {r.text[:160]}")
            break
        except Exception as e:
            _write_debug(f"upload err #{clean_tag} (try {attempt+1}): {str(e)[:100]}")
            time.sleep(3)
    return None


def _record_local(rec: dict, all_records: list[dict]):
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


def _is_strict_islamic(task: dict) -> bool:
    tag = task.get("tag", "")
    return bool(
        task.get("strict_islamic")
        or task.get("scope") == "islamic"
        or tag.startswith(("asma_", "nabawi_", "world_miracle_"))
    )


def _enable_smart_offload(pipe, use_sequential: bool):
    if use_sequential and hasattr(pipe, "enable_sequential_cpu_offload"):
        pipe.enable_sequential_cpu_offload()
    else:
        pipe.enable_model_cpu_offload()
    if hasattr(pipe, "vae") and hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()


def _run_ltx_i2v_batch(
    tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
    start_ts: float,
    adaptive: dict,
):
    if not tasks:
        return
    import torch
    from diffusers import EulerAncestralDiscreteScheduler, LTXImageToVideoPipeline, StableDiffusionXLPipeline
    from diffusers.utils import export_to_video, load_image

    vid_w = int(adaptive.get("width", 480))
    vid_h = int(adaptive.get("height", 832))
    num_frames = int(adaptive.get("num_frames", 97))
    steps = int(adaptive.get("num_inference_steps", 20))
    seq_offload = bool(adaptive.get("sequential_offload", False))

    t0 = time.time()
    _send_report(
        bot_token,
        report_chat_id,
        f"📸 [Kaggle] تحميل RealVisXL لرسم {len(tasks)} شرائح متتالية ({vid_w}x{vid_h}, {num_frames}f)...",
    )
    sdxl = StableDiffusionXLPipeline.from_pretrained(
        "SG161222/RealVisXL_V4.0_Lightning",
        torch_dtype=torch.float16,
        use_safetensors=True,
    )
    sdxl.scheduler = EulerAncestralDiscreteScheduler.from_config(sdxl.scheduler.config)
    _enable_smart_offload(sdxl, seq_offload)

    neg_char = (
        "Pixar, Disney, 3D cartoon, plastic toy, anime, 2D illustration, flat drawing, low detail, "
        "beard, mustache, stubble, facial hair, adult man, uncovered female hair, ponytail showing, "
        "short sleeves, bare arms, immodest clothes, deformed face, cross-eyed, extra fingers, text, watermark"
    )
    neg_strict_islamic = (
        "human, person, people, face, portrait, man, woman, child, silhouette, statue, idol, sculpture, "
        "cross, crucifix, pagan symbol, alcohol, wine glass, bottle, musical instrument, guitar, dice, cards, "
        "Arabic letters, Arabic script, calligraphy text, gibberish text, letters, numbers, watermark, signature, "
        "cartoon, anime, 3D plastic toy, ugly, deformed, low quality, blurry"
    )
    neg_world = (
        "Pixar, Disney, cartoon, 3D plastic toy, flat 2D painting, low quality, people, human faces, "
        "statues, alcohol, immodest, ugly, deformed, text, watermark"
    )

    keyframes: list[tuple[dict, Path]] = []
    for task in tasks:
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            break
        tag = task["tag"]
        is_char = task.get("kind") in ("char_portrait", "char_action")
        neg_p = neg_char if is_char else (neg_strict_islamic if _is_strict_islamic(task) else neg_world)
        try:
            gen = torch.Generator(device="cpu").manual_seed(5000 + abs(hash(tag)) % 90000)
            with torch.inference_mode():
                img = sdxl(
                    prompt=task["prompt_en"],
                    negative_prompt=neg_p,
                    width=768,
                    height=1344,
                    num_inference_steps=8,
                    guidance_scale=1.8,
                    generator=gen,
                ).images[0]
            kf_path = WORK_DIR / f"kf_{tag}.jpg"
            img.resize((vid_w, vid_h)).save(kf_path, "JPEG", quality=95)
            keyframes.append((task, kf_path))
        except Exception as e:
            stats["failed"].append(f"#{tag} (صورة مفتاح): {str(e)[:120]}")
            _send_report(bot_token, report_chat_id, f"⚠️ [Kaggle] فشل رسم #{tag}: {str(e)[:250]}")

    del sdxl
    _clear_hf_cache()

    if not keyframes:
        return

    _send_report(
        bot_token,
        report_chat_id,
        f"🎥 [Kaggle] رُسمت {len(keyframes)} صور في {(time.time()-t0)/60:.1f} د. تحميل LTX-Video ({_get_sys_health()})...",
    )
    ltx = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
    _enable_smart_offload(ltx, seq_offload)

    for i, (task, kf_path) in enumerate(keyframes, 1):
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            _send_report(bot_token, report_chat_id, "⏱️ [Kaggle] إيقاف آمن قبل انتهاء مهلة الجلسة مع حفظ كل ما رُفع.")
            break
        tag = task["tag"]
        is_char = task.get("kind") in ("char_portrait", "char_action")
        is_sacred = _is_strict_islamic(task)
        clip_t0 = time.time()

        if is_char:
            motion_p = f"natural realistic live-action film motion, gentle blinking, natural breathing, warm sunlight, {task['prompt_en'][:200]}"
            neg_m = "worst quality, inconsistent motion, blurry, jittery, distorted face, beard, uncovered hair, cartoon"
        elif is_sacred:
            motion_p = (
                f"majestic ultra-smooth serene cinema camera glide, gentle radiant volumetric light rays, "
                f"floating golden dust particles, peaceful slow atmospheric motion, {task['prompt_en'][:190]}"
            )
            neg_m = (
                "worst quality, static frozen frame, blurry, jittery, humans, faces, people, statues, "
                "alcohol, musical instruments, text, Arabic letters, watermark, cartoon"
            )
        else:
            motion_p = f"sweeping epic cinema camera glide, flowing water and mist, floating golden light particles, {task['prompt_en'][:200]}"
            neg_m = "worst quality, static frozen frame, blurry, jittery, people, cartoon, text, watermark"

        attempts = [
            (vid_w, vid_h, num_frames, steps, False),
            (384, 672, 73, 16, True),
        ]
        frames = None
        last_err = ""

        for try_idx, (cw, ch, cf, csteps, force_seq) in enumerate(attempts, 1):
            try:
                if force_seq:
                    _send_report(bot_token, report_chat_id, f"🩺 [إنقاذ ذاتي] وضع مخفف ({cw}x{ch}, {cf}f) لـ #{tag}...")
                    _trim_memory()
                    _enable_smart_offload(ltx, True)

                img_in = load_image(str(kf_path)).resize((cw, ch))
                gen = torch.Generator(device="cpu").manual_seed(7000 + abs(hash(tag)) % 90000)
                call_kwargs = _filter_call_kwargs(
                    ltx.__call__,
                    {
                        "image": img_in,
                        "prompt": motion_p,
                        "negative_prompt": neg_m,
                        "width": cw,
                        "height": ch,
                        "num_frames": cf,
                        "num_inference_steps": csteps,
                        "guidance_scale": 3.4,
                        "decode_timestep": 0.05,
                        "decode_noise_scale": 0.025,
                        "generator": gen,
                    },
                )
                with torch.inference_mode():
                    frames = ltx(**call_kwargs).frames[0]
                break
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)}"
                _write_debug(f"LTX try {try_idx} failed for #{tag}: {last_err}")
                _trim_memory()
                is_oom = any(k in last_err.lower() for k in ("out of memory", "oom", "alloc", "cuda"))
                if not is_oom or try_idx == len(attempts):
                    break

        if frames is not None:
            try:
                raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
                hd_mp4 = WORK_DIR / f"{tag}.mp4"
                target_dur = round(max(3.0, (len(frames) - 1) / float(OUT_FPS)), 1)
                export_to_video(frames, str(raw_mp4), fps=OUT_FPS)
                del frames
                _trim_memory()

                if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=target_dur):
                    rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, target_dur)
                    if rec:
                        _record_local(rec, all_records)
                        _publish_pinned_index(all_records, bot_token, bank_chat_id)
                        stats["ok"].append(tag)
                        next_msg = " ➡️ بدء الشريحة التالية تلقائياً!" if i < len(keyframes) else ""
                        _send_report(
                            bot_token,
                            report_chat_id,
                            f"✅ [Kaggle {i}/{len(keyframes)}] رُفع #{tag} ({target_dur}ث) في {(time.time()-clip_t0)/60:.1f} د!{next_msg}",
                        )
                    else:
                        stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
                else:
                    stats["failed"].append(f"#{tag} (فشل ffmpeg)")
                raw_mp4.unlink(missing_ok=True)
                hd_mp4.unlink(missing_ok=True)
            except Exception as e:
                stats["failed"].append(f"#{tag}: {str(e)[:120]}")
                _send_report(bot_token, report_chat_id, f"❌ [Kaggle] فشل تصدير #{tag}: {str(e)[:250]}")
        else:
            stats["failed"].append(f"#{tag}: {last_err[:140]}")
            _send_report(bot_token, report_chat_id, f"❌ [Kaggle] فشل تحريك #{tag}:\n{last_err[:320]}")

        kf_path.unlink(missing_ok=True)
        _trim_memory()

    del ltx
    _clear_hf_cache()


def _run_fx_overlay_batch(
    tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
    start_ts: float,
    adaptive: dict,
):
    if not tasks:
        return
    import torch
    from diffusers import AutoencoderKLWan, WanPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from diffusers.utils import export_to_video

    seq_offload = bool(adaptive.get("sequential_offload", False))
    _send_report(bot_token, report_chat_id, f"✨ [Kaggle] تحميل Wan2.1 لتوليد {len(tasks)} طبقة مؤثرات...")

    model_id = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float16)
    scheduler = UniPCMultistepScheduler(prediction_type="flow_prediction", use_flow_sigmas=True, num_train_timesteps=1000, flow_shift=3.0)
    pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=torch.float16)
    pipe.scheduler = scheduler
    _enable_smart_offload(pipe, seq_offload)

    neg_overlay = "white background, gray background, daytime sky, landscape, room, people, faces, text, watermark, blurry"

    for i, task in enumerate(tasks, 1):
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            break
        tag = task["tag"]
        clip_t0 = time.time()
        try:
            gen = torch.Generator(device="cpu").manual_seed(1000 + abs(hash(tag)) % 90000)
            call_kwargs = _filter_call_kwargs(
                pipe.__call__,
                {
                    "prompt": task["prompt_en"],
                    "negative_prompt": neg_overlay,
                    "height": 832,
                    "width": 480,
                    "num_frames": 81,
                    "num_inference_steps": 20,
                    "guidance_scale": 5.0,
                    "generator": gen,
                },
            )
            with torch.inference_mode():
                frames = pipe(**call_kwargs).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=16)
            del frames
            _trim_memory()

            if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=5.0):
                rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, 5.0)
                if rec:
                    _record_local(rec, all_records)
                    _publish_pinned_index(all_records, bot_token, bank_chat_id)
                    stats["ok"].append(tag)
                    next_msg = " ➡️ بدء التالية تلقائياً!" if i < len(tasks) else ""
                    _send_report(bot_token, report_chat_id, f"✅ [Kaggle FX {i}/{len(tasks)}] تم رفع #{tag} خلال {(time.time()-clip_t0)/60:.1f} د!{next_msg}")
                else:
                    stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
        except Exception as e:
            stats["failed"].append(f"#{tag}: {str(e)[:120]}")
            _send_report(bot_token, report_chat_id, f"❌ [Kaggle FX] فشل #{tag}:\n{str(e)[:300]}")
            _trim_memory()

    del pipe, vae
    _clear_hf_cache()


def _trigger_next_chain_if_configured(cfg: dict, stats: dict, bot_token: str, report_chat_id: str):
    """إذا أضاف المستخدم GH_CHAIN_PAT ونجحت شريحة واحدة على الأقل، يطلق الجلسة التالية فوراً على GitHub."""
    pat = (cfg.get("GH_CHAIN_PAT") or "").strip()
    repo = (cfg.get("GH_REPO") or "").strip()
    if not pat or not repo or not stats.get("ok"):
        return
    try:
        import requests
        inputs = {
            "batch_size": str(cfg.get("batch_size") or "6"),
            "batch_mode": str(cfg.get("batch_mode") or "auto"),
            "force_reset": False,
        }
        r = requests.post(
            f"https://api.github.com/repos/{repo}/actions/workflows/bank_factory.yml/dispatches",
            headers={
                "Authorization": f"Bearer {pat}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            json={"ref": "main", "inputs": inputs},
            timeout=20,
        )
        if r.status_code in (201, 204):
            _send_report(bot_token, report_chat_id, "🔗 [Auto-Chain] تم إطلاق الدفعة التالية تلقائياً على GitHub Actions!")
        else:
            _write_debug(f"Auto-Chain HTTP {r.status_code}: {r.text[:160]}")
    except Exception as e:
        _write_debug(f"Auto-Chain err: {str(e)[:120]}")


def main():
    start_ts = time.time()
    cfg = _load_runtime_config()
    bot_token = cfg.get("TELEGRAM_BOT_TOKEN", "")
    bank_chat_id = cfg.get("TELEGRAM_BANK_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID", "")
    report_chat_id = cfg.get("TELEGRAM_REPORT_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID") or bank_chat_id
    adaptive = cfg.get("adaptive") or {"width": 480, "height": 832, "num_frames": 97, "num_inference_steps": 20, "sequential_offload": False}

    stats: dict = {"ok": [], "failed": []}
    crash_err = ""

    _send_report(bot_token, report_chat_id, f"⚙️ [Kaggle] دخلت الجلسة حيز التنفيذ! فحص GPU ({_get_sys_health()})...")

    try:
        _ensure_deps()
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("No CUDA GPU detected! تم تشغيل Kaggle بدون كرت شاشة GPU.")

        gpu_name = torch.cuda.get_device_name(0)
        gpu_cnt = torch.cuda.device_count()
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)

        raw_tasks = cfg.get("tasks", [])
        if not raw_tasks and len(sys.argv) > 1 and Path(sys.argv[1]).exists():
            raw_tasks = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))

        all_records = _load_existing_pinned_records(bot_token, bank_chat_id)
        already_tags = {r.get("tag") for r in all_records if r.get("tag")}
        tasks = [t for t in raw_tasks if t.get("tag") not in already_tags]

        if not tasks:
            _send_report(bot_token, report_chat_id, "ℹ️ [Kaggle] كل شرائح هذه الدفعة مخزنة بالفعل في تلجرام.")
            return

        tags_str = " ، ".join(f"#{t['tag']}" for t in tasks)
        _send_report(
            bot_token,
            report_chat_id,
            f"🚀 [Kaggle] بدأ المصنع المتسلسل | {gpu_name} (×{gpu_cnt} | {vram_gb:.1f}GB) | {_get_sys_health()}\n"
            f"📦 الشرائح ({len(tasks)}): {tags_str}",
        )

        fx_tasks = [t for t in tasks if t.get("kind") == "overlay"]
        ltx_tasks = [t for t in tasks if t.get("kind") != "overlay"]

        _run_ltx_i2v_batch(ltx_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats, start_ts, adaptive)
        _run_fx_overlay_batch(fx_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats, start_ts, adaptive)

    except Exception as e:
        crash_err = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()[-600:]}"
        _write_debug(f"CRASH: {crash_err}")
        raise
    finally:
        mins = (time.time() - start_ts) / 60.0
        summary = (
            f"🏁 [Kaggle] تقرير انتهاء الدفعة (المدة: {mins:.1f} د)\n"
            f"✅ نجح: {len(stats['ok'])} ({', '.join(stats['ok']) or 'لا يوجد'})\n"
            f"❌ فشل: {len(stats['failed'])}"
        )
        if stats["failed"]:
            summary += "\nتفاصيل الفشل:\n" + "\n".join(stats["failed"][:4])
        if crash_err:
            summary += f"\n🚨 توقف غير متوقع:\n{crash_err[:800]}"
        _send_report(bot_token, report_chat_id, summary)
        _trigger_next_chain_if_configured(cfg, stats, bot_token, report_chat_id)


if __name__ == "__main__":
    main()
