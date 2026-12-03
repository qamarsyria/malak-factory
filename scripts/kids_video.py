#!/usr/bin/env python3
"""
scripts/kids_video.py
=====================
المخرج السينمائي المربوط ببنك تلجرام لمشروع «مَلَاكُ المَعْرِفَةِ» (720×1280 @ 24fps):
- 100% شخصيات طبيعية (بدون كرتون وبدون أفاتار على الوجوه) مع التزام كامل بالحجاب لميار ونور.
- يسحب مشاهد القصة والخلفيات (cinema_broll) + طبقات الفراشات والمؤثرات من بنك تلجرام ويركبها بفلتر screen blend.
- يحرّك الشفاه بهدوء في 4 لقطات ترويسة فقط (lipsync_hook) مع تثبيت الملامح عبر البنك أو PuLID-FLUX.
- خالٍ تماماً من الشاشة الثابتة ومن fx_8d، ويضغط حلقة 3 دقائق لحوالي 10-12 MB.
"""

from __future__ import annotations

import base64
import hashlib
import inspect
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, features

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import telegram_bank

try:
    import arabic_reshaper
    from bidi.algorithm import get_display as bidi_display
    HAS_RESHAPER = True
except Exception:
    arabic_reshaper = None
    bidi_display = None
    HAS_RESHAPER = False

VIDEO_W = 720
VIDEO_H = 1280
FPS = 24
XFADE_DUR = 0.35
HAS_RAQM = features.check("raqm")

BOY_NAME = os.getenv("KIDS_BOY_NAME", "زَيْد").strip() or "زَيْد"
GIRL_NAME = os.getenv("KIDS_GIRL_NAME", "نُور").strip() or "نُور"
MAYAR_NAME = os.getenv("KIDS_MAYAR_NAME", "مَيَّار").strip() or "مَيَّار"
CHANNEL_BRAND = "مَلَاكُ المَعْرِفَةِ"

MAX_HOOK_TALKS = max(1, min(10, int(os.getenv("KIDS_MAX_TALKING_CLIPS", "4"))))
PREFER_LONGCAT = os.getenv("KIDS_PREFER_LONGCAT", "0") == "1"

_STATE_LOCK = threading.Lock()
_GRADIO_LOCK = threading.Lock()
_RUNTIME = {
    "zerogpu_exhausted": False,
    "horde_disabled": False,
    "horde_failures": 0,
    "bad_spaces": set(),
    "space_clients": {},
    "exhausted_tokens": set(),
    "hook_portraits": {},
}

FINAL_ENCODE = [
    "-c:v", "libx264",
    "-preset", "medium",
    "-crf", "25",
    "-maxrate", "480k",
    "-bufsize", "960k",
    "-profile:v", "high",
    "-level:v", "4.0",
    "-g", str(FPS * 4),
    "-bf", "3",
    "-aq-mode", "3",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
]

TALKING_SPACES = (
    ("victor/LongCat-Video-Avatar-1.6", "multimodalart/MoDA-fast-talking-head", "akhaliq/LongCat-Avatar-Studio")
    if PREFER_LONGCAT
    else ("multimodalart/MoDA-fast-talking-head", "victor/LongCat-Video-Avatar-1.6", "akhaliq/LongCat-Avatar-Studio")
)

I2V_SPACES = (
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "Lightricks/LTX-2-3",
)


def _find_amiri_font() -> str:
    for c in (
        "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    ):
        if os.path.exists(c):
            return c
    r = subprocess.run(["fc-list", ":lang=ar", "--format=%{file}\n"], capture_output=True, text=True)
    files = [f.strip() for f in r.stdout.splitlines() if f.strip()]
    for f in files:
        if "Amiri" in f and "Bold" in f:
            return f
    if files:
        return files[0]
    raise RuntimeError("❌ لم يُعثر على أي خط عربي في النظام.")


def _find_local_character_ref(role: str) -> Path | None:
    names_map = {
        "mayar": ("mayar_hijab", "mayar", "ميار"),
        "boy": ("zayd_clean", "zayd", "boy", "زيد"),
        "girl": ("nour_hijab", "nour", "girl", "نور"),
    }
    char_dir = _REPO_ROOT / "assets" / "characters"
    for base_dir in (char_dir, _REPO_ROOT / "assets"):
        if not base_dir.exists():
            continue
        for cname in names_map.get(role, ()):
            for ext in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".PNG"):
                p = base_dir / f"{cname}{ext}"
                if p.exists() and p.stat().st_size > 2000:
                    return p
    return None


def _prep_txt(text: str) -> str:
    if HAS_RAQM or not HAS_RESHAPER:
        return text
    return bidi_display(arabic_reshaper.reshape(text))


def _load_font(font_path: str, size: int):
    if HAS_RAQM:
        return ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.truetype(font_path, size)


def _measure(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int, int, int]:
    pt = _prep_txt(text)
    if HAS_RAQM:
        return draw.textbbox((0, 0), pt, font=font, direction="rtl")
    return draw.textbbox((0, 0), pt, font=font)


def _wrap_text(text: str, font, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines():
        words = para.split()
        if not words:
            continue
        cur = ""
        for w in words:
            trial = f"{cur} {w}".strip() if cur else w
            bb = _measure(draw, trial, font)
            if (bb[2] - bb[0]) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
    return lines


def _get_media_dur(path: Path, fallback: float = 5.0) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        v = float(r.stdout.strip() or 0)
        return v if v > 0 else fallback
    except Exception:
        return fallback


def _get_hf_tokens_pool() -> list[str]:
    raw = os.getenv("HF_TOKENS", "") or os.getenv("HF_TOKEN", "") or os.getenv("HUGGINGFACE_HUB_TOKEN", "")
    tokens = [t.strip() for t in re.split(r"[,\s]+", raw) if t.strip()]
    with _STATE_LOCK:
        avail = [t for t in tokens if t not in _RUNTIME["exhausted_tokens"]]
    random.shuffle(avail)
    return avail


def _is_true_quota_err(msg: str) -> bool:
    ml = (msg or "").lower()
    return any(q in ml for q in ("zerogpu", "gpu quota", "remaining quota", "daily quota", "401", "unauthorized"))


def _ensure_gradio_client():
    with _GRADIO_LOCK:
        try:
            from gradio_client import Client as GradioClient, handle_file
            return GradioClient, handle_file
        except ImportError:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gradio_client"], check=False, timeout=90)
            from gradio_client import Client as GradioClient, handle_file
            return GradioClient, handle_file


def _open_gradio_client(space_id: str, tok: str | None):
    tok_id = hashlib.md5(tok.encode()).hexdigest()[:10] if tok else "anon"
    with _STATE_LOCK:
        if space_id in _RUNTIME["bad_spaces"]:
            return None
        ck = f"{space_id}:{tok_id}"
        if ck in _RUNTIME["space_clients"]:
            return _RUNTIME["space_clients"][ck]
    GradioClient, _ = _ensure_gradio_client()
    try:
        sig = inspect.signature(GradioClient.__init__).parameters
        if tok and "token" in sig:
            cl = GradioClient(space_id, token=tok)
        elif tok and "hf_token" in sig:
            cl = GradioClient(space_id, hf_token=tok)
        else:
            cl = GradioClient(space_id)
        with _STATE_LOCK:
            _RUNTIME["space_clients"][ck] = cl
        return cl
    except Exception as e:
        print(f"   ⚠️ تعذر فتح {space_id}: {str(e)[:80]}", flush=True)
        with _STATE_LOCK:
            _RUNTIME["bad_spaces"].add(space_id)
        return None


def _pick_endpoint(named: dict, kind: str = "video") -> str | None:
    cands = ("/generate_motion", "/generate_video", "/image_to_video", "/infer", "/generate", "/run", "/predict") if kind == "video" else ("/generate_image", "/generate", "/infer", "/run", "/predict")
    for cand in cands:
        if cand in named:
            return cand
    for ep_name, info in named.items():
        if any(b in ep_name.lower() for b in ("clear", "update", "slider", "check", "preprocess")):
            continue
        if kind in str(info.get("returns", "")).lower():
            return ep_name
    return None


def _extract_gradio_path(obj, work_dir: Path) -> str | None:
    if not obj:
        return None
    if isinstance(obj, str):
        if os.path.exists(obj):
            return obj
        if obj.startswith(("http://", "https://")):
            ir = requests.get(obj, timeout=30)
            if ir.status_code == 200 and len(ir.content) > 8000:
                ext = ".mp4" if ".mp4" in obj.lower() else ".png"
                p = work_dir / f"gr_{random.randint(1000,9999)}{ext}"
                p.write_bytes(ir.content)
                return str(p)
        return None
    if isinstance(obj, dict):
        for k in ("path", "video", "image", "url"):
            if obj.get(k):
                f = _extract_gradio_path(obj[k], work_dir)
                if f:
                    return f
    if isinstance(obj, (list, tuple)):
        for it in obj:
            f = _extract_gradio_path(it, work_dir)
            if f:
                return f
    return None


def _vision_check_natural_child(img_path: Path, role: str) -> bool:
    raw_keys = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    keys = [k.strip() for k in re.split(r"[\s,;]+", raw_keys.strip()) if len(k.strip()) > 20]
    if not keys:
        return True
    try:
        with Image.open(img_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((512, 512), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=82)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return False

    rule = (
        "Boy MUST be a 6-8yo child with zero beard/mustache/stubble."
        if role == "boy"
        else "Girl MUST wear a proper modest hijab headscarf covering all hair and neck, with modest long sleeves."
    )
    prompt = f"Check Islamic modesty & natural realism: {rule} Reject deformed faces or cartoon toys. Return ONLY JSON: {{\"safe\": true}}"
    for k in keys[:3]:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={k}",
                json={"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": b64}}, {"text": prompt}]}],
                      "generationConfig": {"maxOutputTokens": 80, "responseMimeType": "application/json"}},
                timeout=18,
            )
            if r.status_code == 200:
                txt = "".join(p.get("text", "") for p in (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", []) if p.get("text"))
                s, e = txt.find("{"), txt.rfind("}")
                if s != -1 and e > s:
                    return bool(json.loads(txt[s : e + 1]).get("safe", True))
        except Exception:
            continue
    return True


def _pulid_natural_portrait(ref_path: Path, prompt: str, out_jpg: Path, seed: int) -> bool:
    if _RUNTIME["zerogpu_exhausted"] or not ref_path.exists():
        return False
    _, handle_file = _ensure_gradio_client()
    for tok in _get_hf_tokens_pool()[:2]:
        ex = ThreadPoolExecutor(max_workers=1)
        try:
            cl = _open_gradio_client("yanze/PuLID-FLUX", tok)
            if not cl:
                continue
            named = (cl.view_api(return_format="dict") or {}).get("named_endpoints", {})
            ep = _pick_endpoint(named, "image") if named else None
            if not ep:
                continue
            kwargs = {}
            for p in named[ep].get("parameters", []):
                pn = (p.get("parameter_name") or "").lower()
                if pn in ("id_image", "face_image", "reference_image", "image", "input_image"):
                    kwargs[p["parameter_name"]] = handle_file(str(ref_path))
                elif pn in ("prompt", "positive_prompt"):
                    kwargs[p["parameter_name"]] = prompt
                elif pn in ("negative_prompt", "neg_prompt"):
                    kwargs[p["parameter_name"]] = "cartoon, Pixar, 3D toy, beard, mustache, uncovered hair, short sleeves, deformed, text"
                elif pn == "seed":
                    kwargs[p["parameter_name"]] = seed
                elif pn == "width":
                    kwargs[p["parameter_name"]] = 768
                elif pn == "height":
                    kwargs[p["parameter_name"]] = 1280
                elif pn in ("id_weight", "fidelity"):
                    kwargs[p["parameter_name"]] = 0.85
                elif "parameter_default" in p and p.get("parameter_has_default", True):
                    kwargs[p["parameter_name"]] = p["parameter_default"]
            res = ex.submit(lambda c=cl, kw=kwargs, e=ep: c.predict(**kw, api_name=e)).result(timeout=95)
            fp = _extract_gradio_path(res, out_jpg.parent)
            if fp and os.path.exists(fp):
                with Image.open(fp) as im:
                    ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS).save(out_jpg, "JPEG", quality=94)
                return out_jpg.exists() and out_jpg.stat().st_size > 20000
        except Exception as e:
            if _is_true_quota_err(str(e)):
                with _STATE_LOCK:
                    _RUNTIME["exhausted_tokens"].add(tok)
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
    return False


def _generate_zimage_natural(prompt: str, out_jpg: Path, seed: int) -> bool:
    if _RUNTIME["zerogpu_exhausted"]:
        return False
    for tok in _get_hf_tokens_pool()[:2]:
        ex = ThreadPoolExecutor(max_workers=1)
        try:
            cl = _open_gradio_client("Tongyi-MAI/Z-Image-Turbo", tok)
            if not cl:
                continue
            res = ex.submit(
                lambda c=cl, p=prompt, s=seed: c.predict(
                    prompt=p, resolution="720x1280 ( 9:16 )", seed=s, steps=8, shift=3.0, random_seed=False, api_name="/generate"
                )
            ).result(timeout=75)
            fp = _extract_gradio_path(res, out_jpg.parent)
            if fp and os.path.exists(fp):
                with Image.open(fp) as im:
                    ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS).save(out_jpg, "JPEG", quality=94)
                return out_jpg.exists() and out_jpg.stat().st_size > 20000
        except Exception as e:
            print(f"   ⚠️ [Z-Image]: {str(e)[:80]}", flush=True)
            if _is_true_quota_err(str(e)):
                with _STATE_LOCK:
                    _RUNTIME["exhausted_tokens"].add(tok)
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
    return False


def _generate_horde_natural(prompt: str, out_jpg: Path, seed: int) -> bool:
    if _RUNTIME["horde_disabled"]:
        return False
    neg = "cartoon, Pixar, Disney, 3D toy, beard, mustache, uncovered female hair, short sleeves, immodest, deformed face, text, watermark"
    try:
        headers = {"apikey": os.getenv("AI_HORDE_API_KEY", "").strip() or "0000000000", "Client-Agent": "MalakBank:1.0", "Content-Type": "application/json"}
        r = requests.post(
            "https://aihorde.net/api/v2/generate/async",
            headers=headers,
            json={"prompt": f"{prompt} ### {neg}", "params": {"sampler_name": "k_euler_a", "width": 512, "height": 896, "steps": 16, "cfg_scale": 6.5, "seed": str(seed), "n": 1}, "nsfw": False, "censor_nsfw": True, "r2": True, "models": ["Juggernaut XL", "RealVisXL"]},
            timeout=20,
        )
        if r.status_code in (200, 202) and r.json().get("id"):
            jid = r.json()["id"]
            deadline = time.time() + 140
            while time.time() < deadline:
                time.sleep(5)
                chk = requests.get(f"https://aihorde.net/api/v2/generate/check/{jid}", headers=headers, timeout=15)
                if chk.status_code == 200 and chk.json().get("done"):
                    st = requests.get(f"https://aihorde.net/api/v2/generate/status/{jid}", headers=headers, timeout=20)
                    gens = st.json().get("generations") or []
                    if gens and gens[0].get("img"):
                        ir = requests.get(gens[0]["img"], timeout=30)
                        if ir.status_code == 200:
                            tmp = out_jpg.with_suffix(".webp")
                            tmp.write_bytes(ir.content)
                            with Image.open(tmp) as im:
                                ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS).save(out_jpg, "JPEG", quality=94)
                            tmp.unlink(missing_ok=True)
                            return out_jpg.exists() and out_jpg.stat().st_size > 20000
                    break
    except Exception:
        pass
    with _STATE_LOCK:
        _RUNTIME["horde_failures"] += 1
        if _RUNTIME["horde_failures"] >= 4:
            _RUNTIME["horde_disabled"] = True
    return False


def _get_hook_portrait(role: str, prompt_en: str, work_dir: Path, cache_dir: Path) -> Path | None:
    """يجلب بورتريه الترويسة الطبيعي 100% من بنك تلجرام أولاً، ثم PuLID من assets/characters، ثم Z-Image."""
    if role in _RUNTIME["hook_portraits"]:
        return _RUNTIME["hook_portraits"][role]

    tag_map = {"boy": "char_zayd_hook_base", "girl": "char_nour_hook_base", "mayar": "char_mayar_hook_base"}
    out_jpg = work_dir / f"hook_portrait_{role}.jpg"
    bank_mp4 = work_dir / f"hook_bank_{role}.mp4"

    # 1) استخراج لقطة أمامية نظيفة من فيديو البورتريه المخزن في بنك تلجرام
    if role in tag_map and telegram_bank.fetch_clip_by_tag(tag_map[role], bank_mp4, cache_dir=cache_dir):
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(bank_mp4), "-vframes", "1", "-q:v", "2", str(out_jpg)],
                check=True, timeout=20,
            )
            if out_jpg.exists() and out_jpg.stat().st_size > 15000:
                print(f"   🪪 [Bank Portrait] استُخرج بورتريه {role} من بنك تلجرام بنجاح!", flush=True)
                _RUNTIME["hook_portraits"][role] = out_jpg
                return out_jpg
        except Exception:
            pass

    # 2) ربط مع assets/characters عبر PuLID-FLUX لميار ونور (يحفظ ملامحهما ويضيف الحجاب)
    local_ref = _find_local_character_ref(role)
    if local_ref and role in ("mayar", "girl"):
        if _pulid_natural_portrait(local_ref, prompt_en, out_jpg, seed=700 + hash(role) % 90):
            if _vision_check_natural_child(out_jpg, role):
                print(f"   🪪 [PuLID Portrait] ثُبتت ملامح {role} من assets/characters!", flush=True)
                _RUNTIME["hook_portraits"][role] = out_jpg
                return out_jpg

    # 3) احتياط نظيف لمرة واحدة بالحلقة
    if _generate_zimage_natural(prompt_en, out_jpg, seed=880 + hash(role) % 90):
        if _vision_check_natural_child(out_jpg, role):
            _RUNTIME["hook_portraits"][role] = out_jpg
            return out_jpg
    if _generate_horde_natural(prompt_en, out_jpg, seed=990 + hash(role) % 90):
        if _vision_check_natural_child(out_jpg, role):
            _RUNTIME["hook_portraits"][role] = out_jpg
            return out_jpg
    return None


def _normalize_talking_clip(raw_vid: str, out_mp4: Path, target_dur: float) -> bool:
    try:
        vdur = max(1.0, _get_media_dur(Path(raw_vid), 4.5))
        scale_crop = (
            f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,crop={VIDEO_W}:{VIDEO_H},"
            f"fps={FPS},unsharp=3:3:0.3,format=yuv420p,setsar=1"
        )
        if vdur >= target_dur - 0.15:
            vf = scale_crop
        elif target_dur <= vdur * 1.25:
            vf = f"setpts={target_dur / vdur:.4f}*PTS,{scale_crop}"
        else:
            slow_dur = vdur * 1.15
            pad_sec = max(0.0, target_dur - slow_dur + 0.15)
            vf = f"setpts=1.15*PTS,{scale_crop},tpad=stop_mode=clone:stop_duration={pad_sec:.2f}"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_vid), "-t", f"{target_dur:.3f}", "-vf", vf,
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-fps_mode", "cfr", "-an", str(out_mp4)],
            check=True, capture_output=True, timeout=120,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception as e:
        print(f"   ⚠️ خطأ تطبيع الترويسة الناطقة: {str(e)[:70]}", flush=True)
        return False


def _try_talking_hook(img_path: Path, audio_path: Path, t_start: float, target_dur: float, idx: int, work_dir: Path) -> Path | None:
    if os.getenv("ENABLE_KIDS_I2V", "1") != "1" or _RUNTIME["zerogpu_exhausted"]:
        return None
    tok_pool = _get_hf_tokens_pool()
    if not tok_pool:
        return None

    seg_wav = work_dir / f"hook_wav_{idx}.wav"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t_start:.3f}", "-t", f"{min(10.0, target_dur):.3f}",
             "-i", str(audio_path), "-af", "acompressor=threshold=-20dB:ratio=3:attack=10:release=100,volume=0.70,highpass=f=95,lowpass=f=7000",
             "-ar", "16000", "-ac", "1", str(seg_wav)],
            check=True, capture_output=True, timeout=30,
        )
    except Exception:
        return None

    _, handle_file = _ensure_gradio_client()
    out_mp4 = work_dir / f"hook_talk_{idx}.mp4"
    talk_prompt = "natural real-life human child speaking softly and calmly with gentle natural lip movement, warm smile, blinking eyes"

    for tok in tok_pool[:4]:
        for space_id in TALKING_SPACES:
            ex = ThreadPoolExecutor(max_workers=1)
            try:
                cl = _open_gradio_client(space_id, tok)
                if not cl:
                    continue
                named = (cl.view_api(return_format="dict") or {}).get("named_endpoints", {})
                ep = _pick_endpoint(named, "video") if named else None
                if not ep:
                    continue
                kwargs = {}
                for p in named[ep].get("parameters", []):
                    pn = (p.get("parameter_name") or "").lower()
                    if pn in ("image_path", "source_image_path", "image_input", "image", "input_image", "img"):
                        kwargs[p["parameter_name"]] = handle_file(str(img_path))
                    elif pn in ("audio_path", "driving_audio_path", "audio_input", "audio", "input_audio", "wav"):
                        kwargs[p["parameter_name"]] = handle_file(str(seg_wav))
                    elif pn in ("prompt", "text_input", "positive_prompt"):
                        kwargs[p["parameter_name"]] = talk_prompt
                    elif pn in ("duration", "duration_seconds", "max_duration"):
                        kwargs[p["parameter_name"]] = min(9.0, max(4.0, round(target_dur, 1)))
                    elif pn == "seed":
                        kwargs[p["parameter_name"]] = 42 + idx
                    elif "parameter_default" in p and p.get("parameter_has_default", True):
                        kwargs[p["parameter_name"]] = p["parameter_default"]

                res = ex.submit(lambda c=cl, kw=kwargs, e=ep: c.predict(**kw, api_name=e)).result(timeout=150)
                vid = _extract_gradio_path(res, work_dir)
                if vid and vid.endswith(".mp4") and Path(vid).stat().st_size > 20000:
                    if _normalize_talking_clip(vid, out_mp4, target_dur):
                        print(f"   🗣️ [Hook Lip-Sync] ترويسة المشهد {idx} عبر {space_id}", flush=True)
                        return out_mp4
            except Exception as e:
                print(f"   ⚠️ [Hook {space_id}]: {str(e)[:80]}", flush=True)
                if _is_true_quota_err(str(e)):
                    with _STATE_LOCK:
                        _RUNTIME["exhausted_tokens"].add(tok)
                    break
            finally:
                ex.shutdown(wait=False, cancel_futures=True)
    return None


def _render_still_with_optional_fx(img_path: Path, out_mp4: Path, target_dur: float, idx: int, fx_mp4: Path | None) -> bool:
    """يحول صورة احتياطية لحركة كاميرا بانورامية ناعمة 4x + يركب فوقها طبقة الفراشات/اليراعات من تلجرام إن وجدت!"""
    tmp_pan = out_mp4.with_suffix(".pan.mp4")
    frames = max(24, int(round(target_dur * FPS)) + 8)
    z_expr = "min(zoom+0.00045,1.07)" if idx % 2 == 0 else "max(1.07-0.00045*on,1.0)"
    x_expr = "iw/2-(iw/zoom/2)+sin(on/45)*16"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(img_path),
             "-vf", f"scale={VIDEO_W*4}:{VIDEO_H*4}:force_original_aspect_ratio=increase,crop={VIDEO_W*4}:{VIDEO_H*4},zoompan=z='{z_expr}':x='{x_expr}':y='ih/2-(ih/zoom/2)':d={frames}:s={VIDEO_W}x{VIDEO_H}:fps={FPS},format=yuv420p,setsar=1",
             "-t", f"{target_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(tmp_pan)],
            check=True, capture_output=True, timeout=120,
        )
        if fx_mp4 and fx_mp4.exists():
            if telegram_bank.compose_world_with_fx(tmp_pan, out_mp4, target_dur, fx_mp4=fx_mp4, fx_opacity=0.80):
                tmp_pan.unlink(missing_ok=True)
                return True
        shutil.move(str(tmp_pan), str(out_mp4))
        return out_mp4.exists()
    except Exception:
        tmp_pan.unlink(missing_ok=True)
        return False


def _make_overlay_png(text: str, speaker: str, title: str, show_title: bool, font_path: str, out_png: Path):
    overlay = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    if show_title and title:
        t_font = _load_font(font_path, 30)
        bb = _measure(d, title, t_font)
        tw = min(VIDEO_W - 60, (bb[2] - bb[0]) + 56)
        x0, x1 = (VIDEO_W - tw) // 2, (VIDEO_W + tw) // 2
        d.rounded_rectangle([x0, 34, x1, 96], radius=28, fill=(24, 34, 68, 200), outline=(255, 212, 104, 235), width=3)
        tx = (VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0]
        d.text((tx, 46), _prep_txt(title), font=t_font, fill=(255, 232, 148, 255), **({"direction": "rtl"} if HAS_RAQM else {}))

    speaker_cfg = {
        "boy": (BOY_NAME, (46, 134, 212, 245)),
        "girl": (GIRL_NAME, (226, 98, 146, 245)),
        "mayar": (MAYAR_NAME, (28, 168, 158, 245)),
        "narrator": ("الحكواتي", (212, 148, 38, 245)),
    }
    sp_label, sp_col = speaker_cfg.get(speaker, speaker_cfg["narrator"])

    clean_text = (text or "").strip()
    if clean_text:
        chosen_f = _load_font(font_path, 26)
        lines, lh = [], 44
        for sz in range(36, 20, -2):
            f = _load_font(font_path, sz)
            lns = _wrap_text(clean_text, f, VIDEO_W - 104, d)
            cand_lh = max(40, int(sz * 1.54))
            if len(lns) <= 5 and len(lns) * cand_lh <= 260:
                chosen_f, lines, lh = f, lns, cand_lh
                break
        if not lines:
            lines = _wrap_text(clean_text, chosen_f, VIDEO_W - 104, d)[:6]

        box_h = len(lines) * lh + 38
        box_y1 = VIDEO_H - 110
        box_y0 = box_y1 - box_h
        d.rounded_rectangle([30, box_y0, VIDEO_W - 30, box_y1], radius=28, fill=(18, 24, 46, 208), outline=(255, 222, 138, 200), width=2)

        sp_font = _load_font(font_path, 24)
        sbb = _measure(d, sp_label, sp_font)
        sw = (sbb[2] - sbb[0]) + 46
        sx0, sx1 = (VIDEO_W - sw) // 2, (VIDEO_W + sw) // 2
        d.rounded_rectangle([sx0, box_y0 - 24, sx1, box_y0 + 18], radius=20, fill=sp_col, outline=(255, 255, 255, 220), width=2)
        stx = (VIDEO_W - (sbb[2] - sbb[0])) // 2 - sbb[0]
        d.text((stx, box_y0 - 20), _prep_txt(sp_label), font=sp_font, fill=(255, 255, 255, 255), **({"direction": "rtl"} if HAS_RAQM else {}))

        cy = box_y0 + 26
        for ln in lines:
            bb = _measure(d, ln, chosen_f)
            lx = (VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0]
            d.text((lx, cy), _prep_txt(ln), font=chosen_f, fill=(255, 250, 242, 255), **({"direction": "rtl"} if HAS_RAQM else {}))
            cy += lh

    wm_font = _load_font(font_path, 24)
    wm = f"{CHANNEL_BRAND} — قصص الأطفال"
    wbb = _measure(d, wm, wm_font)
    wx = (VIDEO_W - (wbb[2] - wbb[0])) // 2 - wbb[0]
    d.text((wx, VIDEO_H - 68), _prep_txt(wm), font=wm_font, fill=(255, 222, 132, 235), **({"direction": "rtl"} if HAS_RAQM else {}))
    overlay.save(out_png)


def _make_moral_card(moral_text: str, font_path: str, out_png: Path):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), (248, 241, 226))
    noise = Image.effect_noise((VIDEO_W // 2, VIDEO_H // 2), 14).resize((VIDEO_W, VIDEO_H), Image.Resampling.BILINEAR).convert("RGB")
    img = ImageChops.soft_light(img, noise)
    card = img.convert("RGBA")
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([38, 120, VIDEO_W - 38, VIDEO_H - 120], radius=40, outline=(218, 168, 68, 255), width=5)
    d.rounded_rectangle([54, 210, VIDEO_W - 54, VIDEO_H - 220], radius=36, fill=(252, 247, 236, 235), outline=(212, 164, 62, 225), width=4)

    h_font = _load_font(font_path, 34)
    hdr = "حِكْمَةُ القِصَّةِ اليَوْم"
    hbb = _measure(d, hdr, h_font)
    d.text(((VIDEO_W - (hbb[2] - hbb[0])) // 2 - hbb[0], 255), _prep_txt(hdr), font=h_font, fill=(182, 88, 28, 255), **({"direction": "rtl"} if HAS_RAQM else {}))

    m_font = _load_font(font_path, 30)
    lines, lh = [], 52
    for sz in range(38, 22, -2):
        f = _load_font(font_path, sz)
        lns = _wrap_text(moral_text, f, VIDEO_W - 168, d)
        cand_lh = max(48, int(sz * 1.70))
        if len(lns) * cand_lh <= 560:
            m_font, lines, lh = f, lns, cand_lh
            break
    if not lines:
        lines = _wrap_text(moral_text, m_font, VIDEO_W - 168, d)

    cy = 340 + max(0, (580 - len(lines) * lh) // 2)
    for ln in lines:
        bb = _measure(d, ln, m_font)
        d.text(((VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0], cy), _prep_txt(ln), font=m_font, fill=(32, 24, 18, 255), **({"direction": "rtl"} if HAS_RAQM else {}))
        cy += lh

    sig_font = _load_font(font_path, 26)
    sig = f"{CHANNEL_BRAND} — حكايات هادفة للأطفال"
    sbb = _measure(d, sig, sig_font)
    d.text(((VIDEO_W - (sbb[2] - sbb[0])) // 2 - sbb[0], VIDEO_H - 300), _prep_txt(sig), font=sig_font, fill=(154, 92, 28, 255), **({"direction": "rtl"} if HAS_RAQM else {}))
    card.convert("RGB").save(out_png)


def _select_hook_indices(segs: list[dict], limit: int) -> set[int]:
    candidates = [
        i for i, s in enumerate(segs)
        if s.get("type") != "moral" and s.get("speaker") in ("boy", "girl", "mayar") and s.get("shot_role") == "lipsync_hook"
    ]
    if not candidates:
        candidates = [i for i, s in enumerate(segs) if s.get("type") != "moral" and s.get("speaker") in ("boy", "girl", "mayar")]
    if len(candidates) <= limit:
        return set(candidates)
    return {candidates[round(k * (len(candidates) - 1) / max(1, limit - 1))] for k in range(limit)}


def build_kids_video(ep_json_path: str, out_mp4: str) -> bool:
    ep_p = Path(ep_json_path).resolve()
    ep = json.loads(ep_p.read_text(encoding="utf-8"))
    audio_p = Path(ep["audio_path"]).resolve()
    out_p = Path(out_mp4).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    title = ep.get("title", "قصة للأطفال")
    moral = ep.get("moral_card", "")
    segs = ep.get("segments", [])
    total_dur = _get_media_dur(audio_p, float(ep.get("total_duration") or 30.0))
    font_path = _find_amiri_font()

    synced = telegram_bank.sync_from_bot_updates()
    bank_st = telegram_bank.load_bank_state()
    print(f"🏦 بنك تلجرام: {len(bank_st.get('clips', {}))} وسم جاهز (تحديثات جديدة: +{synced})", flush=True)

    work = Path(tempfile.mkdtemp(prefix="kids_cinema_"))
    bank_cache = work / "bank_cache"
    used_fids: set[str] = set()
    fallback_imgs: list[Path] = []

    try:
        seg_starts: list[float] = []
        t_cur = 0.0
        for s in segs:
            seg_starts.append(t_cur)
            t_cur += float(s["duration"])

        hook_idxs = _select_hook_indices(segs, MAX_HOOK_TALKS)
        print(f"🎬 خطة الإخراج: {len(hook_idxs)} ترويسات ناطقة {sorted(hook_idxs)} | الباقي من بنك تلجرام + المؤثرات!", flush=True)

        clip_slots: list[tuple[Path, float]] = []

        for idx, s in enumerate(segs):
            sdur = float(s["duration"])
            is_last = (idx == len(segs) - 1)
            render_dur = sdur + (0.0 if is_last else XFADE_DUR)
            clip_mp4 = work / f"kclip_{idx}.mp4"

            if s.get("type") == "moral" and moral:
                moral_png = work / "moral_card.png"
                _make_moral_card(moral, font_path, moral_png)
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{render_dur:.3f}", "-i", str(moral_png),
                     "-vf", f"scale={VIDEO_W}:{VIDEO_H},fps={FPS},format=yuv420p,setsar=1", "-t", f"{render_dur:.3f}",
                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(clip_mp4)],
                    check=True, capture_output=True, timeout=120,
                )
                clip_slots.append((clip_mp4, sdur))
                continue

            ov_png = work / f"kov_{idx}.png"
            _make_overlay_png(s["text"], speaker=s.get("speaker", "narrator"), title=title, show_title=(idx == 0), font_path=font_path, out_png=ov_png)

            bg_mp4 = work / f"kbg_{idx}.mp4"
            got_bg = False

            # تحضير طبقة المؤثرات (من البنك إذا توفرت حتى للمشاهد الاحتياطية!)
            fx_mp4 = None
            o_tag = s.get("overlay_tag", "none")
            if o_tag and o_tag != "none":
                fx_cand = work / f"bank_fx_{idx}.mp4"
                if telegram_bank.fetch_clip_by_tag(o_tag, fx_cand, cache_dir=bank_cache):
                    fx_mp4 = fx_cand
            if fx_mp4 is None:
                _, fx_auto = telegram_bank.fetch_by_keywords(
                    s.get("text", ""), work / f"bank_fx_auto_{idx}.mp4",
                    allowed_scopes=("shared",), allowed_kinds=("overlay",), cache_dir=bank_cache,
                )
                if fx_auto:
                    fx_mp4 = fx_auto

            # 1) ترويسة المتكلم (Lip-Sync Hook)
            if idx in hook_idxs:
                role = s.get("speaker", "mayar")
                portrait = _get_hook_portrait(role, s.get("scene_prompt_en", ""), work, bank_cache)
                if portrait:
                    talk_res = _try_talking_hook(portrait, audio_p, seg_starts[idx], render_dur, idx, work)
                    if talk_res:
                        bg_mp4 = talk_res
                        got_bg = True

            # 2) خيال المشهد من بنك تلجرام + دمج طبقة المؤثرات
            if not got_bg:
                b_tag = s.get("bank_tag", "world_enchanted_forest")
                world_mp4 = work / f"bank_w_{idx}.mp4"
                fetched = telegram_bank.fetch_clip_by_tag(b_tag, world_mp4, used_file_ids=used_fids, cache_dir=bank_cache)
                if not fetched:
                    _, fetched = telegram_bank.fetch_by_keywords(
                        s.get("text", ""), world_mp4,
                        allowed_scopes=("shared", "islamic", "kids"),
                        allowed_kinds=("world", "story_elem", "char_action"),
                        used_file_ids=used_fids, cache_dir=bank_cache,
                    )
                if fetched and fetched.exists():
                    if telegram_bank.compose_world_with_fx(fetched, bg_mp4, render_dur, fx_mp4=fx_mp4):
                        print(f"   🎞️ المشهد {idx}: بنك تلجرام (#{b_tag})" + (" + مؤثر" if fx_mp4 else ""), flush=True)
                        got_bg = True

            # 3) احتياط أثناء امتلاء البنك: توليد صورة حقيقية للمشهد + دمج مؤثر تلجرام + حركة بانورامية ناعمة
            if not got_bg:
                fb_img = work / f"fb_img_{idx}.jpg"
                role = s.get("speaker", "narrator")
                who = s.get("who_visible", "nature_only")
                made_img = False

                if who in ("boy", "girl", "mayar") and _find_local_character_ref(who) and who in ("mayar", "girl"):
                    made_img = _pulid_natural_portrait(_find_local_character_ref(who), s["scene_prompt_en"], fb_img, 7100 + idx * 17)
                if not made_img:
                    made_img = _generate_zimage_natural(s["scene_prompt_en"], fb_img, 7000 + idx * 31)
                if not made_img:
                    made_img = _generate_horde_natural(s["scene_prompt_en"], fb_img, 7000 + idx * 31)

                if made_img:
                    fallback_imgs.append(fb_img)
                    print(f"   🎨 المشهد {idx}: صورة قصة احتياطية" + (" + مؤثر تلجرام" if fx_mp4 else ""), flush=True)
                elif fallback_imgs:
                    shutil.copy2(fallback_imgs[idx % len(fallback_imgs)], fb_img)
                    print(f"   🔄 المشهد {idx}: إعادة تأطير من لقطة القصة", flush=True)
                else:
                    Image.new("RGB", (VIDEO_W, VIDEO_H), (26, 52, 76)).save(fb_img, "JPEG", quality=90)

                _render_still_with_optional_fx(fb_img, bg_mp4, render_dur, idx, fx_mp4)

            fc = f"[0:v]fps={FPS}[bg];[1:v]fps={FPS},format=rgba[ov];[bg][ov]overlay=0:0:shortest=1,format=yuv420p,setsar=1[v]"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(bg_mp4), "-loop", "1", "-t", f"{render_dur:.3f}", "-i", str(ov_png),
                 "-filter_complex", fc, "-map", "[v]", "-t", f"{render_dur:.3f}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-an", str(clip_mp4)],
                check=True, capture_output=True, timeout=180,
            )
            clip_slots.append((clip_mp4, sdur))

        vid_only = work / "kids_vid_only.mp4"
        if len(clip_slots) == 1:
            shutil.copy2(clip_slots[0][0], vid_only)
        else:
            inputs, filters, last_tag, offset = [], [], "[0:v]", 0.0
            for p, _ in clip_slots:
                inputs.extend(["-i", str(p)])
            for k in range(len(clip_slots) - 1):
                offset += float(clip_slots[k][1])
                out_tag = "[vout]" if k == len(clip_slots) - 2 else f"[vx{k}]"
                filters.append(f"{last_tag}[{k+1}:v]xfade=transition=dissolve:duration={XFADE_DUR:.3f}:offset={offset:.3f}{out_tag}")
                last_tag = out_tag
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters), "-map", "[vout]",
                 "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(vid_only)],
                check=True, capture_output=True, timeout=240,
            )

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid_only), "-i", str(audio_p), "-map", "0:v", "-map", "1:a",
             "-t", f"{total_dur:.3f}", *FINAL_ENCODE, "-c:a", "aac", "-ac", "1", "-b:a", "44k", "-ar", "24000", "-shortest", str(out_p)],
            check=True, capture_output=True, timeout=240,
        )
        mb = out_p.stat().st_size / (1024 * 1024)
        print(f"✅ اكتمل الفيلم السينمائي: {out_p.name} ({mb:.2f} MB)", flush=True)
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    ep_file = sys.argv[1] if len(sys.argv) > 1 else str(_REPO_ROOT / "out" / "kids" / "latest_kids_ep.txt")
    if Path(ep_file).name == "latest_kids_ep.txt":
        ep_file = Path(ep_file).read_text(encoding="utf-8").strip()
    out_file = sys.argv[2] if len(sys.argv) > 2 else str(Path(ep_file).with_suffix(".mp4"))
    build_kids_video(ep_file, out_file)
