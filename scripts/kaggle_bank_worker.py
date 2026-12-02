#!/usr/bin/env python3
"""
scripts/kaggle_bank_worker.py
=============================
العامل التنفيذي الذي يعمل داخل بيئة Kaggle GPU (T4 x2 - 30 ساعة أسبوعياً مجاناً):
1) يولّد مشاهد العوالم والمؤثرات والحيوانات عبر Wan-AI/Wan2.1-T2V-1.3B-Diffusers.
2) يولّد لقطات الشخصيات (طبيعية 100% مع الحجاب الكامل لميار ونور، وزيد طفل بدون لحية)
   عبر SG161222/RealVisXL_V4.0_Lightning ثم يحرّكها بسلاسة عبر Lightricks/LTX-Video.
3) يرفع كل شريحة فور اكتمالها إلى قناة البنك على تلجرام ويسجل النتيجة في /kaggle/working/kaggle_uploaded.json.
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
from pathlib import Path

# يُحقن آلياً عند الدفع الخاص من trigger_kaggle_bank.py (يبقى فارغاً تماماً على GitHub)
EMBEDDED_RUNTIME_B64 = ""

WORK_DIR = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path("./kaggle_work")
WORK_DIR.mkdir(parents=True, exist_ok=True)
UPLOADED_LOG = WORK_DIR / "kaggle_uploaded.json"

VIDEO_W = 720
VIDEO_H = 1280
OUT_FPS = 24


def _ensure_deps():
    pkgs = ["diffusers>=0.33.0", "transformers>=4.46.0", "accelerate>=0.34.0", "ftfy", "sentencepiece", "imageio-ffmpeg"]
    print("📦 التأكد من حزم Diffusers الحديثة على Kaggle...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", *pkgs], check=False)


def _load_runtime_config() -> dict:
    cfg: dict = {}
    if EMBEDDED_RUNTIME_B64:
        try:
            cfg = json.loads(base64.b64decode(EMBEDDED_RUNTIME_B64.encode("ascii")).decode("utf-8"))
        except Exception:
            cfg = {}

    # الأولوية القصوى لـ Kaggle User Secrets ثم متغيرات البيئة ثم المحقون في النسخة الخاصة
    try:
        from kaggle_secrets import UserSecretsClient
        usc = UserSecretsClient()
        for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
            try:
                val = usc.get_secret(key)
                if val:
                    cfg[key] = val.strip()
            except Exception:
                pass
    except Exception:
        pass

    for key in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_BANK_CHAT_ID", "TELEGRAM_CHAT_ID", "HF_TOKEN"):
        if os.getenv(key):
            cfg[key] = os.getenv(key, "").strip()

    if cfg.get("HF_TOKEN"):
        os.environ["HF_TOKEN"] = cfg["HF_TOKEN"]
    return cfg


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


def _upscale_to_hd_24fps(raw_mp4: Path, out_mp4: Path, target_dur: float = 5.0) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp4),
                "-t", f"{target_dur:.2f}",
                "-vf", (
                    f"scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,"
                    f"fps={OUT_FPS},unsharp=3:3:0.3,format=yuv420p,setsar=1"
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


def _upload_to_telegram(video_path: Path, task: dict, bot_token: str, chat_id: str) -> dict | None:
    import requests
    if not bot_token or not chat_id or not video_path.exists():
        print(f"⚠️ تخطي الرفع لغياب التوكن أو القناة: {task['tag']}", flush=True)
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
                rec = {
                    "tag": clean_tag,
                    "file_id": fid,
                    "msg_id": msg.get("message_id", 0),
                    "duration": float(vid_obj.get("duration") or 5.0),
                    "source": "kaggle",
                }
                print(f"   ☁️ تم رفع #{clean_tag} لبنك تلجرام بنجاح!", flush=True)
                return rec
        print(f"❌ فشل رفع #{clean_tag}: {r.text[:160]}", flush=True)
    except Exception as e:
        print(f"⚠️ خطأ رفع #{clean_tag}: {str(e)[:100]}", flush=True)
    return None


def _save_uploaded_record(rec: dict):
    existing = []
    if UPLOADED_LOG.exists():
        try:
            existing = json.loads(UPLOADED_LOG.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing.append(rec)
    UPLOADED_LOG.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


def _run_wan_t2v_batch(tasks: list[dict], bot_token: str, chat_id: str):
    if not tasks:
        return
    import torch
    from diffusers import AutoencoderKLWan, WanPipeline
    from diffusers.schedulers.scheduling_unipc_multistep import UniPCMultistepScheduler
    from diffusers.utils import export_to_video

    print(f"\n🎬 تحميل Wan2.1-T2V-1.3B لتوليد {len(tasks)} شريحة...", flush=True)
    model_id = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(model_id, subfolder="vae", torch_dtype=torch.float32)
    scheduler = UniPCMultistepScheduler(prediction_type="flow_prediction", use_flow_sigmas=True, num_train_timesteps=1000, flow_shift=3.0)
    pipe = WanPipeline.from_pretrained(model_id, vae=vae, torch_dtype=torch.float16)
    pipe.scheduler = scheduler
    pipe.enable_model_cpu_offload()
    pipe.vae.enable_tiling()

    neg_general = (
        "blurry, distorted, static frozen frame, ugly, deformed, cartoon, 3D plastic toy, "
        "people, human faces, text, watermark, subtitles, low quality, flickering"
    )
    neg_overlay = "white background, gray background, daytime sky, landscape, room, people, text, watermark, blurry"

    for i, task in enumerate(tasks, 1):
        tag = task["tag"]
        is_fx = task.get("kind") == "overlay"
        print(f"   ▶ [{i}/{len(tasks)}] توليد #{tag}...", flush=True)
        try:
            gen = torch.Generator(device="cpu").manual_seed(1000 + abs(hash(tag)) % 90000)
            frames = pipe(
                prompt=task["prompt_en"],
                negative_prompt=neg_overlay if is_fx else neg_general,
                height=832,
                width=480,
                num_frames=81,
                num_inference_steps=30,
                guidance_scale=5.0,
                generator=gen,
            ).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=16)
            if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=5.0):
                rec = _upload_to_telegram(hd_mp4, task, bot_token, chat_id)
                if rec:
                    _save_uploaded_record(rec)
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
        except Exception as e:
            print(f"   ⚠️ فشل #{tag}: {str(e)[:120]}", flush=True)

    del pipe, vae
    _clear_hf_cache()


def _run_character_batch(tasks: list[dict], bot_token: str, chat_id: str):
    if not tasks:
        return
    import torch
    from diffusers import EulerAncestralDiscreteScheduler, LTXImageToVideoPipeline, StableDiffusionXLPipeline
    from diffusers.utils import export_to_video, load_image

    # المرحلة 1: توليد لقطات مفتاح طبيعية 100% عبر RealVisXL V4.0 Lightning
    print(f"\n📸 تحميل RealVisXL V4.0 Lightning لتوليد لقطات مفتاح لـ {len(tasks)} مشهد شخصيات...", flush=True)
    sdxl = StableDiffusionXLPipeline.from_pretrained(
        "SG161222/RealVisXL_V4.0_Lightning",
        torch_dtype=torch.float16,
        use_safetensors=True,
    )
    sdxl.scheduler = EulerAncestralDiscreteScheduler.from_config(sdxl.scheduler.config)
    sdxl.enable_model_cpu_offload()

    neg_char = (
        "Pixar, Disney, 3D cartoon, plastic toy, anime, 2D illustration, harsh blemishes, "
        "beard, mustache, stubble, facial hair, adult man, uncovered female hair, ponytail showing, "
        "short sleeves, bare arms, immodest clothes, deformed face, cross-eyed, extra fingers, text, watermark"
    )

    keyframes: list[tuple[dict, Path]] = []
    for i, task in enumerate(tasks, 1):
        tag = task["tag"]
        print(f"   🖼 [{i}/{len(tasks)}] صورة مفتاح #{tag}...", flush=True)
        try:
            gen = torch.Generator(device="cpu").manual_seed(5000 + abs(hash(tag)) % 90000)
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
            img.resize((480, 832)).save(kf_path, "JPEG", quality=95)
            keyframes.append((task, kf_path))
        except Exception as e:
            print(f"   ⚠️ فشل صورة مفتاح #{tag}: {str(e)[:120]}", flush=True)

    del sdxl
    _clear_hf_cache()

    if not keyframes:
        return

    # المرحلة 2: تحريك لقطات الشخصيات بسلاسة 24fps عبر LTX-Video
    print(f"\n🎥 تحميل LTX-Video لتحريك {len(keyframes)} لقطة شخصيات...", flush=True)
    ltx = LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video", torch_dtype=torch.float16)
    ltx.enable_model_cpu_offload()
    ltx.vae.enable_tiling()

    for i, (task, kf_path) in enumerate(keyframes, 1):
        tag = task["tag"]
        print(f"   ▶ [{i}/{len(keyframes)}] تحريك #{tag}...", flush=True)
        try:
            img_in = load_image(str(kf_path))
            motion_p = f"natural realistic live-action film motion, gentle blinking, natural breathing and movement, warm sunlight, {task['prompt_en'][:240]}"
            frames = ltx(
                image=img_in,
                prompt=motion_p,
                negative_prompt="worst quality, inconsistent motion, blurry, jittery, distorted face, beard, uncovered hair, cartoon",
                width=480,
                height=832,
                num_frames=121,
                num_inference_steps=35,
                guidance_scale=3.5,
                decode_timestep=0.05,
                image_cond_noise_scale=0.025,
            ).frames[0]

            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            export_to_video(frames, str(raw_mp4), fps=24)
            if _upscale_to_hd_24fps(raw_mp4, hd_mp4, target_dur=5.0):
                rec = _upload_to_telegram(hd_mp4, task, bot_token, chat_id)
                if rec:
                    _save_uploaded_record(rec)
            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
            kf_path.unlink(missing_ok=True)
        except Exception as e:
            print(f"   ⚠️ فشل تحريك #{tag}: {str(e)[:120]}", flush=True)

    del ltx
    _clear_hf_cache()


def main():
    _ensure_deps()
    cfg = _load_runtime_config()
    bot_token = cfg.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = cfg.get("TELEGRAM_BANK_CHAT_ID") or cfg.get("TELEGRAM_CHAT_ID", "")

    tasks = cfg.get("tasks", [])
    if not tasks and len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        tasks = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))

    if not tasks:
        print("ℹ️ لا توجد مهام توليد جديدة في هذه الدفعة.", flush=True)
        return

    print(f"🚀 بدء دفعة Kaggle: {len(tasks)} شريحة | قناة البنك: {'محددة' if chat_id else 'غير محددة'}", flush=True)
    wan_tasks = [t for t in tasks if t.get("kind") in ("world", "overlay", "story_elem")]
    char_tasks = [t for t in tasks if t.get("kind") in ("char_portrait", "char_action")]

    _run_wan_t2v_batch(wan_tasks, bot_token, chat_id)
    _run_character_batch(char_tasks, bot_token, chat_id)
    print(f"\n✅ اكتملت دفعة Kaggle! السجل: {UPLOADED_LOG}", flush=True)


if __name__ == "__main__":
    main()
