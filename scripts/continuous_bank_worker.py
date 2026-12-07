#!/usr/bin/env python3
"""
scripts/continuous_bank_worker.py
=================================
المصنع المستمر التلقائي (مخصص لـ Google Colab T4 و Lightning AI و Kaggle التفاعلي):
- بدون بطاقة بنكية وبدون طابور.
- يحمّل الموديل مرة واحدة فقط في الذاكرة.
- يأخذ الشرائح الناقصة من state/bank_manifest.json + bank_extra_catalog.py بالترتيب.
- فور انتهاء أي شريحة ونجاح فحص الحركة: يرفعها لتلجرام، يثبت الفهرس، ويبدأ الشريحة التالية تلقائياً.
"""

from __future__ import annotations

import argparse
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
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

WORK_DIR = Path("/content/work") if Path("/content").exists() else (_REPO_ROOT / "work_continuous")
WORK_DIR.mkdir(parents=True, exist_ok=True)
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

# كاش ذكي لتجنب امتلاء القرص
CACHE_DIR = Path("/tmp/hf_cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(CACHE_DIR))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

VIDEO_W = 720
VIDEO_H = 1280
OUT_FPS = 24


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


def _ensure_deps():
    need_install = False
    try:
        import diffusers
        from diffusers import AutoencoderKLWan, WanPipeline  # noqa: F401
        import bitsandbytes  # noqa: F401
        import transformers  # noqa: F401
        import accelerate  # noqa: F401
        import imageio_ffmpeg  # noqa: F401
        ver = tuple(int(x) for x in diffusers.__version__.split(".")[:2] if x.isdigit())
        if ver < (0, 33):
            need_install = True
    except Exception:
        need_install = True

    if not need_install:
        return

    print("📦 تثبيت المكتبات المطلوبة لأول مرة فقط...", flush=True)
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "-q", "-U",
            "diffusers>=0.33.0", "transformers>=4.46.0", "accelerate>=0.34.0",
            "bitsandbytes", "ftfy", "sentencepiece", "imageio-ffmpeg", "requests",
        ],
        check=True,
    )


def _send_report(bot_token: str, chat_id: str, text: str):
    print(f"📣 {text}", flush=True)
    if not bot_token or not chat_id:
        return
    try:
        import requests
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _load_pinned_records(bot_token: str, chat_id: str) -> list[dict]:
    import requests
    if not bot_token or not chat_id:
        return []
    try:
        r = requests.get(f"https://api.telegram.org/bot{bot_token}/getChat", params={"chat_id": chat_id}, timeout=20)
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
    except Exception:
        pass


def _upload_video(video_path: Path, task: dict, bot_token: str, chat_id: str, dur: float) -> dict | None:
    import requests
    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", task["tag"])
    caption = f"#{clean_tag} | scope:{task.get('scope','shared')} | kind:{task.get('kind','world')} | src:auto_wan21"
    for _ in range(3):
        try:
            with open(video_path, "rb") as vf:
                r = requests.post(
                    f"https://api.telegram.org/bot{bot_token}/sendVideo",
                    data={"chat_id": chat_id, "caption": caption, "supports_streaming": "true"},
                    files={"video": vf},
                    timeout=120,
                )
            if r.status_code == 429:
                time.sleep(min(15, int((r.json().get("parameters") or {}).get("retry_after", 4))))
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
                        "duration": float(vid_obj.get("duration") or dur),
                        "source": "auto_wan21",
                    }
        except Exception:
            time.sleep(3)
    return None


def _verify_motion(frames, is_overlay: bool) -> tuple[bool, float]:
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
                arr = (np.clip(arr, 0.0, 1.0) * 255.0).astype(np.uint8) if arr.max() <= 1.5 else np.clip(arr, 0, 255).astype(np.uint8)
            im = Image.fromarray(arr)
        samples.append(np.asarray(im.convert("L").resize((96, 160)), dtype=np.float32))
    diffs = [float(np.mean(np.abs(samples[k + 1] - samples[k]))) for k in range(len(samples) - 1)]
    mad = sum(diffs) / max(1, len(diffs))
    return (mad >= (0.30 if is_overlay else 2.2)), round(mad, 2)


def _encode_hd(raw_mp4: Path, out_mp4: Path, dur: float) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
                "-t", f"{dur:.2f}",
                "-vf", f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,fps={OUT_FPS},unsharp=3:3:0.30,format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ],
            check=True, timeout=120,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 15000
    except Exception:
        return False


def _filter_kwargs(fn, kwargs: dict) -> dict:
    sig = inspect.signature(fn)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return kwargs
    return {k: v for k, v in kwargs.items() if k in sig.parameters}


def _collect_pending_tasks(bot_token: str, bank_chat_id: str, limit: int, include_chars: bool) -> tuple[list[dict], list[dict]]:
    import bank_manifest
    import telegram_bank

    try:
        import bank_extra_catalog
    except Exception:
        bank_extra_catalog = None

    telegram_bank.sync_from_bot_updates()
    pinned_recs = _load_pinned_records(bot_token, bank_chat_id)
    telegram_bank.merge_uploaded_records(pinned_recs)

    manifest = bank_manifest.build_manifest()
    items = list(manifest.get("items", []))
    if bank_extra_catalog is not None:
        seen = {it.get("tag") for it in items if it.get("tag")}
        for extra in bank_extra_catalog.get_extra_items():
            tg = extra.get("tag")
            if tg and tg not in seen:
                items.append(extra)
                seen.add(tg)

    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    existing.update(r.get("tag") for r in pinned_recs if r.get("tag"))

    pending = [it for it in items if it.get("tag") not in existing]
    if not include_chars:
        non_char = [it for it in pending if it.get("kind") not in ("char_portrait", "char_action")]
        if non_char:
            pending = non_char

    def _prio(it: dict) -> tuple[int, str]:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        if tg.startswith("asma_"):
            r = 0
        elif tg.startswith("nabawi_"):
            r = 1
        elif tg.startswith("world_miracle_"):
            r = 2
        elif sc == "shared" and kd == "world":
            r = 3
        elif sc == "islamic":
            r = 4
        elif sc == "romance" and kd != "overlay":
            r = 5
        elif kd == "story_elem":
            r = 6
        elif kd == "overlay":
            r = 7
        else:
            r = 8
        return (r, tg)

    pending.sort(key=_prio)
    if limit > 0:
        pending = pending[:limit]
    return pending, pinned_recs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="الحد الأقصى للشرائح في هذه الجلسة (0 = كل المتبقي)")
    parser.add_argument("--include-chars", action="store_true", help="تضمين مشاهد الشخصيات البشرية أيضاً")
    parser.add_argument("--steps", type=int, default=26, help="عدد خطوات التوليد (افتراضي 26)")
    args = parser.parse_args()

    bot_token = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_chat_id = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    report_chat_id = (os.getenv("TELEGRAM_REPORT_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or bank_chat_id).strip()

    if not bot_token or not bank_chat_id:
        raise RuntimeError("❌ عيّن TELEGRAM_BOT_TOKEN و TELEGRAM_BANK_CHAT_ID قبل التشغيل.")

    _ensure_deps()

    import torch
    from diffusers import AutoencoderKLWan, WanPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from diffusers.utils import export_to_video

    if not torch.cuda.is_available():
        raise RuntimeError("❌ تأكد من تفعيل GPU (T4 أو L4) من إعدادات Colab/Lightning.")

    tasks, all_records = _collect_pending_tasks(bot_token, bank_chat_id, args.limit, args.include_chars)
    if not tasks:
        _send_report(bot_token, report_chat_id, "🎉 كل شرائح البنك جاهزة ومرفوعة بالفعل في تلجرام!")
        return

    gpu_name = torch.cuda.get_device_name(0)
    major, _ = torch.cuda.get_device_capability(0)
    model_dtype = torch.bfloat16 if major >= 8 else torch.float16
    model_id = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"

    _send_report(
        bot_token,
        report_chat_id,
        f"🚀 [المصنع التلقائي - {gpu_name}] جاري تحميل Wan2.1 مرة واحدة لتوليد {len(tasks)} شريحة متواصلة بدون طابور!",
    )

    text_encoder = None
    try:
        from transformers import BitsAndBytesConfig, UMT5EncoderModel
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=model_dtype)
        text_encoder = UMT5EncoderModel.from_pretrained(
            model_id, subfolder="text_encoder", quantization_config=bnb, torch_dtype=model_dtype, low_cpu_mem_usage=True
        )
    except Exception:
        text_encoder = None

    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32, low_cpu_mem_usage=True)
    pipe_kw = {"vae": vae, "torch_dtype": model_dtype, "low_cpu_mem_usage": True}
    if text_encoder is not None:
        pipe_kw["text_encoder"] = text_encoder
    pipe = WanPipeline.from_pretrained(model_id, **pipe_kw)
    pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=3.0)
    pipe.enable_model_cpu_offload()
    if hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()

    neg_world = (
        "static, frozen frame, still picture, slideshow, motionless, Bright tones, overexposed, blurred details, "
        "subtitles, paintings, illustrations, drawings, 3D render, CGI, plastic toy, cartoon, anime, "
        "overall gray, worst quality, low quality, JPEG compression residue, ugly, deformed, people, faces, text, watermark"
    )
    neg_sacred = neg_world + ", human, person, man, woman, child, statue, idol, alcohol, musical instrument, Arabic letters"
    neg_overlay = "white background, gray background, daytime sky, landscape, room, people, faces, static, frozen, text, watermark, blurry"

    ok_count = 0
    for i, task in enumerate(tasks, 1):
        tag = task["tag"]
        is_overlay = task.get("kind") == "overlay"
        is_sacred = bool(task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith(("asma_", "nabawi_", "world_miracle_")))
        t0 = time.time()

        raw_p = re.sub(r"epic fantasy atmosphere|ultra-detailed epic fantasy", "raw 35mm documentary reality", task["prompt_en"], flags=re.I)
        if is_overlay:
            prompt = f"Continuous smooth dynamic particle motion across black void, {raw_p}"
            neg_p = neg_overlay
        else:
            prompt = f"Smooth continuous camera glide forward, active dynamic real-world motion, wind swaying plants and flowing water, {raw_p}"
            neg_p = neg_sacred if is_sacred else neg_world

        frames = None
        motion_ok = False
        mad = 0.0
        for try_i in range(1, 3):
            try:
                cur_p = prompt if try_i == 1 else f"Fast sweeping drone tracking shot with strong continuous physical movement, {prompt}"
                gen = torch.Generator(device="cpu").manual_seed(1000 * try_i + abs(hash(tag)) % 90000)
                kw = _filter_kwargs(
                    pipe.__call__,
                    {
                        "prompt": cur_p,
                        "negative_prompt": neg_p,
                        "width": 480,
                        "height": 832,
                        "num_frames": 81,
                        "num_inference_steps": args.steps,
                        "guidance_scale": 5.5,
                        "generator": gen,
                    },
                )
                with torch.inference_mode():
                    frames = pipe(**kw).frames[0]
                motion_ok, mad = _verify_motion(frames, is_overlay=is_overlay)
                if motion_ok:
                    break
                print(f"⚠️ #{tag} حركة ضعيفة ({mad})، إعادة المحاولة...", flush=True)
                del frames
                frames = None
                _trim_memory()
            except Exception as e:
                print(f"⚠️ خطأ في #{tag}: {e}", flush=True)
                _trim_memory()

        if frames is not None and motion_ok:
            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            dur = round(max(3.5, (len(frames) - 1) / 16.0), 1)
            export_to_video(frames, str(raw_mp4), fps=16)
            del frames
            _trim_memory()

            if _encode_hd(raw_mp4, hd_mp4, dur):
                rec = _upload_video(hd_mp4, task, bot_token, bank_chat_id, dur)
                if rec:
                    ok_count += 1
                    all_records.append(rec)
                    _publish_pinned_index(all_records, bot_token, bank_chat_id)
                    _send_report(
                        bot_token,
                        report_chat_id,
                        f"✅ [{i}/{len(tasks)}] #{tag} (حركة={mad} | {(time.time()-t0)/60:.1f} د) — الانتقال تلقائياً للشريحة التالية...",
                    )
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
        else:
            _send_report(bot_token, report_chat_id, f"❌ تم تخطي #{tag} لعدم توفر حركة كافية (mad={mad})، الانتقال للتالية...")

        _trim_memory()

    _send_report(bot_token, report_chat_id, f"🏁 اكتملت الجلسة التلقائية! تم رفع {ok_count}/{len(tasks)} شريحة بنجاح لتلجرام.")


if __name__ == "__main__":
    main()
