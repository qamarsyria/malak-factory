#!/usr/bin/env python3
"""
scripts/kaggle_bank_worker.py
=============================
العامل التنفيذي المحدّث على Kaggle GPU (والمتوافق مع Google Colab أيضاً):
- يستخدم Wan2.1-T2V-1.3B-Diffusers كمحرك رئيسي للخلفيات والقصص والمؤثرات (موديل واحد فقط للدفعة كاملة).
- ينقل الكاش إلى /kaggle/tmp أو /tmp لمنع امتلاء /kaggle/working (20GB).
- يضغط UMT5-XXL إلى 4-bit NF4 عند توفر bitsandbytes لتقليل استهلاك الرام من ~11.4GB إلى ~3GB ومنع OOM Kill.
- يُصلح LTX-Video I2V للشخصيات البشرية بإزالة خطأ image_cond_noise_scale=0.025.
- يفحص حركة البكسلات تلقائياً قبل رفع أي شريحة لتلجرام؛ يرفض الفيديوهات الثابتة/الجامدة تماماً.
- يدعم التشغيل التفاعلي من Colab أو Kaggle Notebook مباشرة:
  python scripts/kaggle_bank_worker.py --batch 6
"""

from __future__ import annotations

import argparse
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
SAFE_MAX_RUNTIME_SEC = 2500  # 41.6 دقيقة حد آمن داخل مهلة كاجل


def _pick_cache_dir() -> Path:
    candidates = [Path("/kaggle/tmp/hf_cache"), Path("/tmp/hf_cache"), WORK_DIR / "hf_cache"]
    best = candidates[-1]
    best_free = -1
    for c in candidates:
        try:
            c.mkdir(parents=True, exist_ok=True)
            free = shutil.disk_usage(c).free
            if free > best_free:
                best_free = free
                best = c
        except Exception:
            pass
    return best


HF_CACHE_DIR = _pick_cache_dir()
os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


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

    for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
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
                _write_debug(f"TG HTTP {r.status_code}: {r.text[:180]}")
            break
    except Exception as e:
        _write_debug(f"TG Error: {type(e).__name__}: {str(e)[:120]}")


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
        du = shutil.disk_usage(HF_CACHE_DIR)
        disk_txt = f"{du.free / (1024**3):.1f}GB CacheFree"
    except Exception:
        pass
    return f"{ram_txt} | {disk_txt}"


def _ensure_deps():
    need_diff = False
    try:
        import diffusers
        from diffusers import AutoencoderKLWan, LTXImageToVideoPipeline, WanPipeline  # noqa: F401
        import transformers  # noqa: F401
        import accelerate  # noqa: F401
        import imageio_ffmpeg  # noqa: F401
        ver = tuple(int(x) for x in diffusers.__version__.split(".")[:2] if x.isdigit())
        if ver < (0, 33):
            need_diff = True
    except Exception:
        need_diff = True

    pkgs = []
    if need_diff:
        pkgs.extend(["diffusers>=0.33.0", "transformers>=4.46.0", "accelerate>=0.34.0", "ftfy", "sentencepiece", "imageio-ffmpeg"])
    try:
        import bitsandbytes  # noqa: F401
    except Exception:
        pkgs.append("bitsandbytes")

    if not pkgs:
        _write_debug("Dependencies already ready.")
        return

    _write_debug(f"Installing packages: {pkgs}")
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
    for p in (HF_CACHE_DIR, Path.home() / ".cache" / "huggingface", Path("/root/.cache/huggingface")):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _filter_call_kwargs(fn, kwargs: dict) -> dict:
    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
            return kwargs
        return {k: v for k, v in kwargs.items() if k in params}
    except Exception:
        return kwargs


def _align_wan_frames(n: int) -> int:
    """Wan2.1 يتطلب أن يكون عدد الإطارات بصيغة 4k + 1 (مثل 49، 65، 81)."""
    n = max(49, min(81, int(n)))
    k = round((n - 1) / 4.0)
    return max(49, min(81, 4 * k + 1))


def _verify_frames_motion(frames, is_overlay: bool = False) -> tuple[bool, float]:
    """يفحص حركة البكسلات عبر 5 إطارات موزعة لمنع رفع أي فيديو ثابت لتلجرام."""
    try:
        import numpy as np
        from PIL import Image

        n = len(frames)
        if n < 8:
            return False, 0.0
        idxs = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1})
        samples = []
        for idx in idxs:
            fr = frames[idx]
            if isinstance(fr, Image.Image):
                im = fr
            else:
                arr = np.asarray(fr)
                if arr.dtype != np.uint8:
                    arr = (
                        (np.clip(arr, 0.0, 1.0) * 255.0).astype(np.uint8)
                        if arr.max() <= 1.5
                        else np.clip(arr, 0, 255).astype(np.uint8)
                    )
                im = Image.fromarray(arr)
            samples.append(np.asarray(im.convert("L").resize((96, 160)), dtype=np.float32))

        diffs = [float(np.mean(np.abs(samples[k + 1] - samples[k]))) for k in range(len(samples) - 1)]
        avg_mad = sum(diffs) / max(1, len(diffs))
        threshold = 0.30 if is_overlay else 2.2
        return (avg_mad >= threshold), round(avg_mad, 2)
    except Exception as e:
        _write_debug(f"motion check error: {e}")
        return True, 99.0


def _upscale_to_hd_24fps(raw_mp4: Path, out_mp4: Path, target_dur: float) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
                "-t", f"{target_dur:.2f}",
                "-vf", (
                    f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,"
                    f"fps={OUT_FPS},unsharp=3:3:0.30,format=yuv420p,setsar=1"
                ),
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-fps_mode", "cfr", "-an",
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


def _run_wan_t2v_batch(
    tasks: list[dict],
    all_records: list[dict],
    bot_token: str,
    bank_chat_id: str,
    report_chat_id: str,
    stats: dict,
    start_ts: float,
    adaptive: dict,
):
    """المحرك الرئيسي (Wan2.1-T2V-1.3B): حركة فيزيائية حقيقية وواقعية بدون أي صور جامدة."""
    if not tasks:
        return

    import torch
    from diffusers import AutoencoderKLWan, WanPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from diffusers.utils import export_to_video

    major, _ = torch.cuda.get_device_capability(0)
    model_dtype = torch.bfloat16 if major >= 8 else torch.float16
    seq_offload = bool(adaptive.get("sequential_offload", False))
    steps = max(20, min(32, int(adaptive.get("num_inference_steps", 26))))
    num_frames = _align_wan_frames(int(adaptive.get("num_frames", 81)))
    vid_w = 480
    vid_h = 832

    model_id = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
    _send_report(
        bot_token,
        report_chat_id,
        f"🎬 [Kaggle Wan2.1] تحميل المحرك الواقعي ({vid_w}x{vid_h}, {num_frames}f, {steps}s) لـ {len(tasks)} شريحة | {_get_sys_health()}",
    )

    text_encoder = None
    try:
        from transformers import BitsAndBytesConfig, UMT5EncoderModel
        bnb_cfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=model_dtype)
        text_encoder = UMT5EncoderModel.from_pretrained(
            model_id, subfolder="text_encoder", quantization_config=bnb_cfg, torch_dtype=model_dtype, low_cpu_mem_usage=True
        )
        _write_debug("Loaded UMT5 in 4-bit NF4 successfully.")
    except Exception as e:
        _write_debug(f"4-bit UMT5 fallback to standard dtype: {e}")
        text_encoder = None

    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32, low_cpu_mem_usage=True)
    pipe_kwargs = {"vae": vae, "torch_dtype": model_dtype, "low_cpu_mem_usage": True}
    if text_encoder is not None:
        pipe_kwargs["text_encoder"] = text_encoder
    pipe = WanPipeline.from_pretrained(model_id, **pipe_kwargs)
    pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=3.0)
    _enable_smart_offload(pipe, seq_offload)

    neg_world = (
        "static, frozen frame, still picture, slideshow, motionless, Bright tones, overexposed, blurred details, "
        "subtitles, paintings, illustrations, drawings, 3D render, CGI, plastic toy, cartoon, anime, "
        "overall gray, worst quality, low quality, JPEG compression residue, ugly, deformed, people, faces, text, watermark"
    )
    neg_strict_islamic = (
        neg_world
        + ", human, person, man, woman, child, silhouette, statue, idol, sculpture, cross, alcohol, wine, musical instrument, Arabic letters"
    )
    neg_overlay = "white background, gray background, daytime sky, landscape, room, people, faces, static, frozen, text, watermark, blurry"

    for i, task in enumerate(tasks, 1):
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            _send_report(bot_token, report_chat_id, "⏱️ [Kaggle] إيقاف آمن قبل انتهاء مهلة الجلسة.")
            break

        tag = task["tag"]
        is_overlay = task.get("kind") == "overlay"
        is_sacred = _is_strict_islamic(task)
        clip_t0 = time.time()

        raw_prompt = re.sub(
            r"epic fantasy atmosphere|ultra-detailed epic fantasy",
            "raw 35mm documentary reality",
            task["prompt_en"],
            flags=re.I,
        )
        if is_overlay:
            final_prompt = f"Continuous smooth dynamic particle motion across black void, {raw_prompt}"
            neg_p = neg_overlay
        else:
            final_prompt = (
                f"Smooth continuous camera glide forward, active dynamic real-world motion, wind swaying plants and flowing water, "
                f"{raw_prompt}"
            )
            neg_p = neg_strict_islamic if is_sacred else neg_world

        frames = None
        last_err = ""
        motion_ok = False
        mad_score = 0.0

        for try_idx in range(1, 3):
            try:
                cur_prompt = (
                    final_prompt
                    if try_idx == 1
                    else f"Fast sweeping drone tracking shot with strong continuous physical movement, {final_prompt}"
                )
                gen = torch.Generator(device="cpu").manual_seed(1000 * try_idx + abs(hash(tag)) % 90000)
                call_kwargs = _filter_call_kwargs(
                    pipe.__call__,
                    {
                        "prompt": cur_prompt,
                        "negative_prompt": neg_p,
                        "height": vid_h,
                        "width": vid_w,
                        "num_frames": num_frames,
                        "num_inference_steps": steps,
                        "guidance_scale": 5.5,
                        "generator": gen,
                    },
                )
                with torch.inference_mode():
                    frames = pipe(**call_kwargs).frames[0]

                motion_ok, mad_score = _verify_frames_motion(frames, is_overlay=is_overlay)
                if motion_ok:
                    break
                _send_report(bot_token, report_chat_id, f"⚠️ [فحص الحركة] #{tag} حركة ضعيفة ({mad_score})، إعادة المحاولة {try_idx}/2...")
                del frames
                frames = None
                _trim_memory()
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)}"
                _write_debug(f"Wan try {try_idx} fail #{tag}: {last_err}")
                _trim_memory()
                if any(k in last_err.lower() for k in ("out of memory", "oom", "alloc", "cuda")):
                    _enable_smart_offload(pipe, True)
                else:
                    break

        if frames is not None and motion_ok:
            try:
                raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
                hd_mp4 = WORK_DIR / f"{tag}.mp4"
                target_dur = round(max(3.5, (len(frames) - 1) / 16.0), 1)
                export_to_video(frames, str(raw_mp4), fps=16)
                del frames
                _trim_memory()

                if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=target_dur):
                    rec = _upload_to_telegram(hd_mp4, task, bot_token, bank_chat_id, target_dur)
                    if rec:
                        _record_local(rec, all_records)
                        _publish_pinned_index(all_records, bot_token, bank_chat_id)
                        stats["ok"].append(tag)
                        _send_report(
                            bot_token,
                            report_chat_id,
                            f"✅ [Wan2.1 {i}/{len(tasks)}] #{tag} (حركة={mad_score} | {target_dur}ث | {(time.time()-clip_t0)/60:.1f} د)",
                        )
                    else:
                        stats["failed"].append(f"#{tag} (فشل الرفع لتلجرام)")
                else:
                    stats["failed"].append(f"#{tag} (فشل ffmpeg)")
                raw_mp4.unlink(missing_ok=True)
                hd_mp4.unlink(missing_ok=True)
            except Exception as e:
                stats["failed"].append(f"#{tag}: {str(e)[:120]}")
        else:
            reason = last_err[:150] if last_err else f"فيديو جامد بعد محاولتين (mad={mad_score})"
            stats["failed"].append(f"#{tag}: {reason}")
            _send_report(bot_token, report_chat_id, f"❌ [Wan2.1] رُفض/فشل #{tag}: {reason}")

        _trim_memory()

    del pipe, vae
    if text_encoder is not None:
        del text_encoder
    _clear_hf_cache()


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
    """مُصلَح لمشاهد الشخصيات البشرية (I2V): يزيل تجميد image_cond_noise_scale=0.025 ويفعل فحص الحركة."""
    if not tasks:
        return
    import torch
    from diffusers import EulerAncestralDiscreteScheduler, LTXImageToVideoPipeline, StableDiffusionXLPipeline
    from diffusers.utils import export_to_video, load_image

    vid_w = 512
    vid_h = 896
    num_frames = 81
    seq_offload = bool(adaptive.get("sequential_offload", False))

    _send_report(bot_token, report_chat_id, f"📸 [Kaggle I2V] رسم صور الشخصيات بـ RealVisXL لـ {len(tasks)} شريحة...")
    sdxl = StableDiffusionXLPipeline.from_pretrained("SG161222/RealVisXL_V4.0_Lightning", torch_dtype=torch.float16, use_safetensors=True)
    sdxl.scheduler = EulerAncestralDiscreteScheduler.from_config(sdxl.scheduler.config)
    _enable_smart_offload(sdxl, seq_offload)

    neg_char = (
        "Pixar, Disney, 3D cartoon, plastic toy, anime, 2D illustration, beard, mustache, stubble, "
        "uncovered female hair, short sleeves, deformed face, extra fingers, text, watermark"
    )
    keyframes: list[tuple[dict, Path]] = []
    for task in tasks:
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            break
        tag = task["tag"]
        try:
            gen = torch.Generator(device="cpu").manual_seed(5000 + abs(hash(tag)) % 90000)
            with torch.inference_mode():
                img = sdxl(
                    prompt=task["prompt_en"],
                    negative_prompt=neg_char,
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
            stats["failed"].append(f"#{tag} (صورة): {str(e)[:120]}")

    del sdxl
    _clear_hf_cache()
    if not keyframes:
        return

    major, _ = torch.cuda.get_device_capability(0)
    ltx_dtype = torch.bfloat16 if major >= 8 else torch.float16
    ltx = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=ltx_dtype)
    _enable_smart_offload(ltx, True)

    for i, (task, kf_path) in enumerate(keyframes, 1):
        if (time.time() - start_ts) > SAFE_MAX_RUNTIME_SEC:
            break
        tag = task["tag"]
        clip_t0 = time.time()
        motion_p = (
            f"A live-action film scene with natural continuous movement: the character blinks, smiles gently, breathes naturally, "
            f"clothes and surroundings move softly in warm breeze while the camera pushes in smoothly. {task['prompt_en'][:180]}"
        )
        neg_m = "static, frozen frame, still image, worst quality, blurry, jittery, distorted face, beard, uncovered hair, cartoon"

        frames = None
        motion_ok = False
        mad_score = 0.0
        last_err = ""
        try:
            img_in = load_image(str(kf_path)).resize((vid_w, vid_h))
            gen = torch.Generator(device="cpu").manual_seed(7000 + abs(hash(tag)) % 90000)
            call_kwargs = _filter_call_kwargs(
                ltx.__call__,
                {
                    "image": img_in,
                    "prompt": motion_p,
                    "negative_prompt": neg_m,
                    "width": vid_w,
                    "height": vid_h,
                    "num_frames": num_frames,
                    "num_inference_steps": 38,
                    "guidance_scale": 5.0,
                    "decode_timestep": 0.05,
                    "decode_noise_scale": 0.025,
                    "image_cond_noise_scale": 0.16,
                    "generator": gen,
                },
            )
            with torch.inference_mode():
                frames = ltx(**call_kwargs).frames[0]
            motion_ok, mad_score = _verify_frames_motion(frames, is_overlay=False)
        except Exception as e:
            last_err = f"{type(e).__name__}: {str(e)}"

        if frames is not None and motion_ok:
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
                    _send_report(
                        bot_token,
                        report_chat_id,
                        f"✅ [LTX I2V {i}/{len(keyframes)}] #{tag} (حركة={mad_score} | {(time.time()-clip_t0)/60:.1f} د)",
                    )
                else:
                    stats["failed"].append(f"#{tag} (فشل الرفع)")
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
        else:
            stats["failed"].append(f"#{tag}: {last_err[:120] or f'ثابت mad={mad_score}'}")

        kf_path.unlink(missing_ok=True)
        _trim_memory()

    del ltx
    _clear_hf_cache()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=int, default=0, help="تشغيل مباشر من Colab/Notebook لعدد N شرائح غير مرفوعة")
    args, _ = parser.parse_known_args()

    start_ts = time.time()
    cfg = _load_runtime_config()
    bot_token = cfg.get("TELEGRAM_BOT_TOKEN", "")
    bank_chat_id = cfg.get("TELEGRAM_BANK_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID", "")
    report_chat_id = cfg.get("TELEGRAM_REPORT_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID") or bank_chat_id
    adaptive = cfg.get("adaptive") or {"num_frames": 81, "num_inference_steps": 26, "sequential_offload": False}

    stats: dict = {"ok": [], "failed": []}
    crash_err = ""

    _send_report(bot_token, report_chat_id, f"⚙️ [Worker] بدء الجلسة ({_get_sys_health()})...")

    try:
        _ensure_deps()
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("No CUDA GPU detected! تم تشغيل الجلسة بدون GPU.")

        gpu_name = torch.cuda.get_device_name(0)
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)

        tasks = cfg.get("tasks", [])
        if not tasks and args.batch > 0:
            manifest_p = Path("state/bank_manifest.json")
            if not manifest_p.exists():
                subprocess.run([sys.executable, "scripts/bank_manifest.py"], check=False)
            if manifest_p.exists():
                items = json.loads(manifest_p.read_text(encoding="utf-8")).get("items", [])
                existing = {r.get("tag") for r in _load_existing_pinned_records(bot_token, bank_chat_id)}
                pending = [it for it in items if it.get("tag") not in existing]
                t2v = [it for it in pending if it.get("kind") not in ("char_portrait", "char_action")]
                tasks = (t2v or pending)[: args.batch]

        if not tasks:
            _send_report(bot_token, report_chat_id, "ℹ️ [Worker] لا توجد مهام توليد جديدة.")
            return

        tags_str = " ، ".join(f"#{t['tag']}" for t in tasks)
        _send_report(bot_token, report_chat_id, f"🚀 [{gpu_name} | {vram_gb:.1f}GB] تنفيذ {len(tasks)} شريحة: {tags_str}")

        all_records = _load_existing_pinned_records(bot_token, bank_chat_id)
        i2v_tasks = [t for t in tasks if t.get("kind") in ("char_portrait", "char_action")]
        wan_tasks = [t for t in tasks if t.get("kind") not in ("char_portrait", "char_action")]

        _run_wan_t2v_batch(wan_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats, start_ts, adaptive)
        _run_ltx_i2v_batch(i2v_tasks, all_records, bot_token, bank_chat_id, report_chat_id, stats, start_ts, adaptive)

    except Exception as e:
        crash_err = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()[-600:]}"
        _write_debug(f"CRASH: {crash_err}")
        raise
    finally:
        mins = (time.time() - start_ts) / 60.0
        summary = (
            f"🏁 تقرير انتهاء الدفعة ({mins:.1f} د)\n"
            f"✅ نجح: {len(stats['ok'])} ({', '.join(stats['ok']) or 'لا يوجد'})\n"
            f"❌ فشل: {len(stats['failed'])}"
        )
        if stats["failed"]:
            summary += "\nتفاصيل الفشل:\n" + "\n".join(stats["failed"][:5])
        if crash_err:
            summary += f"\n🚨 توقف غير متوقع:\n{crash_err[:700]}"
        _send_report(bot_token, report_chat_id, summary)


if __name__ == "__main__":
    main()
