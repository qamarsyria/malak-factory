#!/usr/bin/env python3
"""
scripts/kids_video.py
=====================
المخرج السينمائي لمشروع «مَلَاكُ المَعْرِفَةِ» (720×1280 @ 24fps):
- الأسلوب البصري: 80% طبيعي سينمائي واقعي + 20% لمسة فنية مستوحاة من عالم أفاتار الخيالي (بدون كرتون بيكسار وبدون مسام جلد قاسية).
- يحافظ على هوية الشخصيات من assets/characters/ عبر PuLID-FLUX و FLUX.1-Kontext مع فرض الحجاب الشرعي الكامل لميار ونور، واللباس المحتشم لزيد.
- يمنع استيراد صور عامة لا علاقة لها بالقصة في مشاهد الحوار، ويغطي كل مشاهد القصة بالذكاء الاصطناعي.
- يوزّع التحريك بالتساوي على كامل الحلقة (البداية والوسط والنهاية)، ويضغط الفيديو النهائي لحوالي 10-12 MB.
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

try:
    import arabic_reshaper
    from bidi.algorithm import get_display as bidi_display
    HAS_RESHAPER = True
except Exception:
    arabic_reshaper = None
    bidi_display = None
    HAS_RESHAPER = False

try:
    from huggingface_hub import InferenceClient
    HAS_HF_HUB = True
except Exception:
    InferenceClient = None
    HAS_HF_HUB = False

try:
    from fx_8d import render_8d_animation_clip
    HAS_FX8D = True
except Exception:
    render_8d_animation_clip = None
    HAS_FX8D = False

VIDEO_W = 720
VIDEO_H = 1280
FPS = 24
XFADE_DUR = 0.35
HAS_RAQM = features.check("raqm")

BOY_NAME = os.getenv("KIDS_BOY_NAME", "زَيْد").strip() or "زَيْد"
GIRL_NAME = os.getenv("KIDS_GIRL_NAME", "نُور").strip() or "نُور"
MAYAR_NAME = os.getenv("KIDS_MAYAR_NAME", "مَيَّار").strip() or "مَيَّار"
CHANNEL_BRAND = "مَلَاكُ المَعْرِفَةِ"
PIXABAY_KEY = os.getenv("PIXABAY_API_KEY", "").strip()

# حلقة كل 48 ساعة = رصيد التوكنات كامل لتغطية كل مشاهد القصة + التحريك الموزع
MAX_ZEROGPU_IMAGES = max(4, min(28, int(os.getenv("KIDS_MAX_ZEROGPU_IMAGES", "22"))))
MAX_TALKING_CLIPS = max(1, min(22, int(os.getenv("KIDS_MAX_TALKING_CLIPS", "10"))))
MAX_I2V_CLIPS = max(0, min(10, int(os.getenv("KIDS_MAX_I2V_CLIPS", "4"))))
PREFER_LONGCAT = os.getenv("KIDS_PREFER_LONGCAT", "0") == "1"

_STATE_LOCK = threading.Lock()
_GRADIO_LOCK = threading.Lock()
_RUNTIME = {
    "gemini_img_disabled": False,
    "gemini_img_models": None,
    "hf_inf_disabled": False,
    "zerogpu_exhausted": False,
    "zerogpu_logged_skip": False,
    "zerogpu_img_count": 0,
    "horde_failures": 0,
    "horde_disabled": False,
    "bad_spaces": set(),
    "space_clients": {},
    "exhausted_tokens": set(),
    "avatar_refs": {},
    "avatar_checked": set(),
}

# ضغط ذكي يحافظ على النقاء ويخفض حجم حلقة 3 دقائق من 25MB إلى ~10-12MB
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

FACE_REF_SPACES = (
    "yanze/PuLID-FLUX",
    "black-forest-labs/FLUX.1-Kontext-Dev",
)

EDIT_SPACES = (
    "black-forest-labs/FLUX.1-Kontext-Dev",
    "multimodalart/Qwen-Image-Edit-Fast",
)

TALKING_SPACES = (
    (
        "victor/LongCat-Video-Avatar-1.6",
        "multimodalart/MoDA-fast-talking-head",
        "akhaliq/LongCat-Avatar-Studio",
        "alexnasa/OmniAvatar",
    )
    if PREFER_LONGCAT
    else (
        "multimodalart/MoDA-fast-talking-head",
        "victor/LongCat-Video-Avatar-1.6",
        "akhaliq/LongCat-Avatar-Studio",
        "alexnasa/OmniAvatar",
    )
)

I2V_SPACES = (
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "Lightricks/LTX-2-3",
    "Lightricks/ltx-video-distilled",
    "r3gm/wan2-2-fp8da-aoti-preview",
)

CAMERA_ANGLES = (
    "dramatic low-angle wide live-action fantasy cinema shot with glowing foreground flora and sweeping depth",
    "intimate eye-level medium cinema shot with soft golden rim lighting and floating light particles",
    "cinematic over-the-shoulder perspective looking into a luminous Pandora-inspired bioluminescent valley",
    "sweeping high-angle establishing fantasy vista with crystal waterfalls, volumetric mist and golden sunbeams",
    "rich detailed medium-wide fantasy film frame with glowing blossoms and shimmering aurora sky",
)


def _find_amiri_font() -> str:
    candidates = [
        "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/hosny-amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/amiri/Amiri-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    try:
        r = subprocess.run(["fc-list", ":lang=ar", "--format=%{file}\n"], capture_output=True, text=True)
        files = [f.strip() for f in r.stdout.splitlines() if f.strip()]
        for f in files:
            if "Amiri" in f and "Bold" in f:
                return f
        if files:
            return files[0]
    except Exception:
        pass
    raise RuntimeError("❌ لم يُعثر على أي خط عربي في النظام.")


def _find_character_ref(who: str, speaker: str) -> tuple[str, Path] | tuple[None, None]:
    target = speaker if speaker in ("boy", "girl", "mayar") else who
    names_map = {
        "mayar": ("mayar_hijab", "mayar", "ميار"),
        "boy": ("zayd_clean", "zayd", "boy", "زيد"),
        "girl": ("nour_hijab", "nour", "girl", "نور"),
    }
    candidates = names_map.get(target, ())
    if not candidates:
        return None, None

    char_dir = _REPO_ROOT / "assets" / "characters"
    for base_dir in (char_dir, _REPO_ROOT / "assets"):
        if not base_dir.exists():
            continue
        for cname in candidates:
            for ext in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".PNG"):
                p = base_dir / f"{cname}{ext}"
                if p.exists() and p.stat().st_size > 2000:
                    return target, p
    return None, None


def _get_hf_tokens_pool() -> list[str]:
    raw = os.getenv("HF_TOKENS", "") or os.getenv("HF_TOKEN", "") or os.getenv("HUGGINGFACE_HUB_TOKEN", "")
    tokens = [t.strip() for t in re.split(r"[,\s]+", raw) if t.strip()]
    with _STATE_LOCK:
        avail = [t for t in tokens if t not in _RUNTIME["exhausted_tokens"]]
    random.shuffle(avail)
    return avail


def _mark_hf_token_exhausted(tok: str | None):
    if tok:
        with _STATE_LOCK:
            _RUNTIME["exhausted_tokens"].add(tok)


def _is_true_token_quota_error(msg: str) -> bool:
    ml = (msg or "").lower()
    return any(
        q in ml
        for q in ("zerogpu", "gpu quota", "remaining quota", "daily quota", "401", "unauthorized", "invalid token")
    )


def _check_valid_hf_token() -> str | None:
    pool = _get_hf_tokens_pool()
    return pool[0] if pool else None


def _ensure_gradio_client():
    with _GRADIO_LOCK:
        try:
            from gradio_client import Client as GradioClient, handle_file
            return GradioClient, handle_file
        except ImportError:
            print("   📦 تثبيت gradio_client...", flush=True)
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gradio_client"], check=False, timeout=90)
            from gradio_client import Client as GradioClient, handle_file
            return GradioClient, handle_file


def _open_gradio_client(space_id: str, tok: str | None):
    tok_id = hashlib.md5(tok.encode()).hexdigest()[:10] if tok else "anon"
    with _STATE_LOCK:
        if space_id in _RUNTIME["bad_spaces"]:
            return None
        cache_k = f"{space_id}:{tok_id}"
        if cache_k in _RUNTIME["space_clients"]:
            return _RUNTIME["space_clients"][cache_k]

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
            _RUNTIME["space_clients"][cache_k] = cl
        return cl
    except Exception as e:
        print(f"   ⚠️ تعذر فتح {space_id}: {str(e)[:80]}", flush=True)
        with _STATE_LOCK:
            _RUNTIME["bad_spaces"].add(space_id)
        return None


def _pick_video_endpoint(named: dict) -> str | None:
    preferred = ("/generate_video", "/generate_motion", "/image_to_video", "/infer", "/generate", "/run", "/predict")
    for cand in preferred:
        if cand in named:
            rets = str(named[cand].get("returns", "")).lower()
            if "video" in rets or not rets:
                return cand
    for ep_name, info in named.items():
        if any(bad in ep_name.lower() for bad in ("clear", "update", "slider", "check", "preprocess", "upload")):
            continue
        if "video" in str(info.get("returns", "")).lower():
            return ep_name
    return None


def _pick_image_endpoint(named: dict) -> str | None:
    preferred = ("/generate_image", "/generate", "/infer", "/edit", "/run", "/predict")
    for cand in preferred:
        if cand in named:
            rets = str(named[cand].get("returns", "")).lower()
            if "image" in rets or not rets:
                return cand
    for ep_name, info in named.items():
        if any(bad in ep_name.lower() for bad in ("clear", "update", "slider", "check", "preprocess", "upload", "example")):
            continue
        if "image" in str(info.get("returns", "")).lower():
            return ep_name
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


def _extract_gradio_path(obj, work_dir: Path) -> str | None:
    if not obj:
        return None
    if isinstance(obj, str):
        if os.path.exists(obj):
            return obj
        if obj.startswith(("http://", "https://")):
            try:
                ir = requests.get(obj, timeout=30)
                if ir.status_code == 200 and len(ir.content) > 8000:
                    ext = ".mp4" if ".mp4" in obj.lower() else ".png"
                    p = work_dir / f"gr_{random.randint(1000,9999)}{ext}"
                    p.write_bytes(ir.content)
                    return str(p)
            except Exception:
                return None
        return None
    if isinstance(obj, dict):
        for key in ("path", "video", "image", "url"):
            if key in obj and obj[key]:
                found = _extract_gradio_path(obj[key], work_dir)
                if found:
                    return found
        return None
    if isinstance(obj, (list, tuple)):
        for item in obj:
            found = _extract_gradio_path(item, work_dir)
            if found:
                return found
    return None


def _clean_scene_prompt_to_avatar_realism(scene_en: str, speaker: str, idx: int, who: str = "all") -> str:
    cleaned = re.sub(
        r"\b(?:3D\s*Pixar|Pixar|Disney|3D\s*animated|animated\s*movie|cartoon|toy\s*look|chibi|RAW\s*8K|skin\s*pores)\b",
        "",
        scene_en or "",
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    hijab_enforce = ""
    if speaker in ("girl", "mayar") or who in ("girl", "mayar", "girls", "boy_girl", "boy_mayar", "all", "both"):
        hijab_enforce = (
            "EVERY girl character MUST wear a neat modest hijab headscarf completely covering all hair and neck, "
            "and modest long-sleeved Islamic dress, "
        )

    angle = (
        "Close-up 50mm cinematic live-action fantasy portrait facing the camera, natural realistic human eyes with soft artistic glow"
        if speaker in ("boy", "girl", "mayar")
        else CAMERA_ANGLES[idx % len(CAMERA_ANGLES)]
    )

    lead = (
        "Cinematic live-action fantasy film still with 80% natural human realism and 20% painterly Avatar Pandora digital art polish, "
        "natural human proportions and realistic fabric textures, soft luminous cinematic skin glow (no harsh skin pores, no blemishes)"
    )
    tail = (
        "breathtaking bioluminescent Pandora-inspired glowing forest, crystal waterfalls, floating golden fireflies and shimmering aurora sky, "
        "100% Islamic modesty, vertical 9:16 portrait composition, no Pixar cartoon, no 3D plastic toy, no flat 2D animation, no text, no watermark"
    )
    return f"{lead}, {hijab_enforce}{angle}, {cleaned}, {tail}"


def _vision_check_kids_image(
    img_path: Path,
    scene_en: str,
    require_clean_child_boy: bool = False,
    require_hijab_girls: bool = False,
) -> bool:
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

    boy_rule = (
        "CRITICAL: Any boy MUST look like a young 6-9 year old child with smooth clean-shaven face — "
        "STRICTLY REJECT any beard, mustache, stubble, or grown bearded man look! "
        if require_clean_child_boy
        else ""
    )
    hijab_rule = (
        "CRITICAL ISLAMIC MODESTY: EVERY girl character shown MUST wear a proper modest hijab headscarf "
        "covering her hair and neck, plus modest long-sleeved dress. "
        "STRICTLY REJECT if any girl has uncovered hair, ponytail showing outside, bare arms, or short sleeves! "
        if require_hijab_girls
        else ""
    )
    prompt = (
        f"Inspect this vertical cinematic live-action fantasy frame.\nIntended scene: '{scene_en[:160]}'\n"
        f"{boy_rule}{hijab_rule}"
        "Islamic Ethics Rules: Natural semi-realistic 6-8 year old children (modestly dressed boy, and girls wearing hijab + long sleeves) and animals are ALLOWED. "
        "STRICTLY REJECT: uncovered female hair, bare arms/legs, immodest clothes, prophets/angels, bearded adult men, horror/violence, sorcery/witchcraft symbols, musical instruments/dancing, crosses, churches, idols/statues, alcohol, or severely deformed faces/extra limbs.\n"
        'Return ONLY JSON: {"safe": true}'
    )
    for model_id in ("gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash"):
        for k in keys[:3]:
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={k}",
                    json={
                        "contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": b64}}, {"text": prompt}]}],
                        "generationConfig": {"maxOutputTokens": 120, "responseMimeType": "application/json"},
                    },
                    timeout=20,
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    txt = "\n".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                    s, e = txt.find("{"), txt.rfind("}")
                    if s != -1 and e > s:
                        res = json.loads(txt[s : e + 1])
                        return bool(res.get("safe", True))
            except Exception:
                continue
    return True


def _discover_gemini_image_models(keys: list[str]) -> list[str]:
    with _STATE_LOCK:
        if _RUNTIME["gemini_img_models"] is not None:
            return _RUNTIME["gemini_img_models"]

    found: list[str] = []
    for k in keys[:2]:
        try:
            r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=12)
            if r.status_code == 200:
                for m in r.json().get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    nl = name.lower()
                    if "image" in nl and "generateContent" in m.get("supportedGenerationMethods", []):
                        found.append(name)
                break
        except Exception:
            continue
    if not found:
        found = ["gemini-2.5-flash-image", "gemini-3.1-flash-image-preview"]
    with _STATE_LOCK:
        _RUNTIME["gemini_img_models"] = found[:4]
    return _RUNTIME["gemini_img_models"]


def _gemini_kids_image(
    prompt: str,
    out_jpg: Path,
    ref_img_path: Path | None = None,
    custom_ref_instruction: str = "",
    ref_role: str | None = None,
) -> bool:
    if _RUNTIME["gemini_img_disabled"]:
        return False
    raw_keys = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    keys = [k.strip() for k in re.split(r"[\s,;]+", raw_keys.strip()) if len(k.strip()) > 20]
    if not keys:
        _RUNTIME["gemini_img_disabled"] = True
        return False

    parts_payload: list[dict] = []
    if ref_img_path and ref_img_path.exists():
        try:
            with Image.open(ref_img_path) as rim:
                rim = ImageOps.exif_transpose(rim).convert("RGB")
                rim.thumbnail((768, 768), Image.Resampling.LANCZOS)
                rbuf = io.BytesIO()
                rim.save(rbuf, format="JPEG", quality=88)
                rb64 = base64.b64encode(rbuf.getvalue()).decode("ascii")
            parts_payload.append({"inline_data": {"mime_type": "image/jpeg", "data": rb64}})
            hijab_note = (
                "AND dress her in a neat modest pastel hijab headscarf completely covering ALL her hair and neck, with modest long sleeves "
                if ref_role in ("mayar", "girl")
                else ""
            )
            instruction = custom_ref_instruction or (
                "CRITICAL: Render the child in an 80% natural live-action human look with a subtle 20% painterly Avatar Pandora digital fantasy art polish "
                "(NO Pixar cartoon, NO plastic toy look, soft luminous skin without harsh pores). "
                "Keep the exact facial identity, eyes, eyebrows, nose, cheek dimples, and warm smile of the child in the reference photo, "
                f"{hijab_note}and place this character naturally inside this enchanted fantasy scene: {prompt}"
            )
            parts_payload.append({"text": instruction})
        except Exception:
            parts_payload = [{"text": prompt}]
    else:
        parts_payload = [{"text": prompt}]

    img_models = _discover_gemini_image_models(keys)
    saw_retryable = False
    for model_id in img_models:
        logged_err = False
        for k in keys[:5]:
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={k}",
                    json={
                        "contents": [{"parts": parts_payload}],
                        "generationConfig": {
                            "responseModalities": ["IMAGE", "TEXT"],
                            "imageConfig": {"aspectRatio": "9:16"},
                        },
                    },
                    timeout=50,
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    for p in parts:
                        inline = p.get("inlineData") or p.get("inline_data")
                        if inline and inline.get("data"):
                            with Image.open(io.BytesIO(base64.b64decode(inline["data"]))) as im:
                                im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                                im.save(out_jpg, "JPEG", quality=94)
                            if out_jpg.exists() and out_jpg.stat().st_size > 20000:
                                tag = "مع صورة مرجعية 80/20" if ref_img_path else ""
                                print(f"   ✨ [Avatar Gemini Image] {model_id} {tag}", flush=True)
                                return True
                elif r.status_code in (429, 503):
                    saw_retryable = True
                    if not logged_err:
                        print(f"   ℹ️ Gemini Image ({model_id}): HTTP {r.status_code} (تجاوز الحصة)", flush=True)
                        logged_err = True
                    continue
                elif r.status_code in (400, 404):
                    if not logged_err:
                        print(f"   ℹ️ Gemini Image ({model_id}): HTTP {r.status_code}", flush=True)
                        logged_err = True
                    break
                elif r.status_code == 403:
                    continue
            except Exception:
                continue
    if not saw_retryable:
        _RUNTIME["gemini_img_disabled"] = True
    return False


def _generate_zimage_portrait(prompt: str, out_jpg: Path, seed: int, tok: str | None) -> bool:
    if _RUNTIME["zerogpu_exhausted"]:
        return False
    tok_candidates = _get_hf_tokens_pool()
    if tok and tok not in tok_candidates and tok not in _RUNTIME["exhausted_tokens"]:
        tok_candidates.insert(0, tok)
    for try_tok in tok_candidates[:2]:
        ex = ThreadPoolExecutor(max_workers=1)
        try:
            client = _open_gradio_client("Tongyi-MAI/Z-Image-Turbo", try_tok)
            if not client:
                continue
            res = ex.submit(
                lambda cl=client, sc=prompt, sd=int(seed): cl.predict(
                    prompt=sc,
                    resolution="720x1280 ( 9:16 )",
                    seed=sd,
                    steps=8,
                    shift=3.0,
                    random_seed=False,
                    api_name="/generate",
                )
            ).result(timeout=75)
            fpath = _extract_gradio_path(res, out_jpg.parent)
            if fpath and os.path.exists(fpath):
                with Image.open(fpath) as im:
                    im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                    im.save(out_jpg, "JPEG", quality=94)
                if out_jpg.exists() and out_jpg.stat().st_size > 20000:
                    return True
        except Exception as e:
            if _is_true_token_quota_error(str(e)):
                _mark_hf_token_exhausted(try_tok)
                continue
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
    return False


def _prepare_avatar_character_reference(role: str, raw_ref_path: Path | None, work_dir: Path, tok: str | None) -> Path | None:
    """
    يجهز مرجعاً نظيفاً ومحتشماً لكل شخصية مرة واحدة في بداية الحلقة لتثبيت الملامح عبر PuLID-FLUX:
    - للولد (`boy`): يحول الصورة لطفل 7 سنوات بدون لحية، وإذا فشل يولّد مرجع طفل نظيف ثابت لكل مشاهد زيد.
    - لميار/نور (`mayar`/`girl`): يجهز بورتريه بالحجاب أو يمرر الصورة لـ PuLID-FLUX الذي يضيف الحجاب مع حفظ ملامح الوجه.
    """
    with _STATE_LOCK:
        if role in _RUNTIME["avatar_checked"]:
            return _RUNTIME["avatar_refs"].get(role)

    out_ref = work_dir / f"ref_{role}_avatar.jpg"
    if role == "boy":
        style_prompt = (
            "Cinematic live-action fantasy portrait (80% natural realistic human child look with 20% smooth painterly Avatar fantasy polish) "
            "of a 7-year-old Middle Eastern boy child with 100% smooth clean-shaven youthful child skin and ZERO beard, ZERO mustache, ZERO facial hair, "
            "neat thick dark hair, expressive dark brown eyes, gentle friendly smile, wearing a modest long-sleeved ivory-white embroidered linen tunic"
        )
        check_kw = {"require_clean_child_boy": True, "require_hijab_girls": False}
    elif role == "mayar":
        style_prompt = (
            "Cinematic live-action fantasy portrait (80% natural realistic human child look with 20% smooth painterly Avatar fantasy polish) "
            "of an adorable 6-year-old Middle Eastern girl with soft warm ivory skin, rosy cheeks, sweet dimples when smiling, big sparkling dark brown eyes, "
            "wearing a neat modest pastel teal-and-ivory hijab headscarf completely covering ALL her hair and neck, and a modest long-sleeved cream-white dress"
        )
        check_kw = {"require_clean_child_boy": False, "require_hijab_girls": True}
    else:
        style_prompt = (
            "Cinematic live-action fantasy portrait (80% natural realistic human child look with 20% smooth painterly Avatar fantasy polish) "
            "of a sweet 6-year-old Middle Eastern girl with soft rosy-cheeked skin, innocent dark brown eyes, gentle smile, "
            "wearing a neat modest ivory-white hijab headscarf completely covering ALL her hair and neck, and a modest long-sleeved cream dress"
        )
        check_kw = {"require_clean_child_boy": False, "require_hijab_girls": True}

    if raw_ref_path and raw_ref_path.exists():
        if _gemini_kids_image(style_prompt, out_ref, ref_img_path=raw_ref_path, custom_ref_instruction=style_prompt, ref_role=role):
            if _vision_check_kids_image(out_ref, f"80% natural 20% avatar {role} portrait", **check_kw):
                print(f"   🎨 [Avatar-Ref {role}] تم تجهيز مرجع (80% طبيعي / 20% أفاتار) بنجاح!", flush=True)
                with _STATE_LOCK:
                    _RUNTIME["avatar_refs"][role] = out_ref
                    _RUNTIME["avatar_checked"].add(role)
                return out_ref

        if not _RUNTIME["zerogpu_exhausted"]:
            _, handle_file = _ensure_gradio_client()
            tok_candidates = _get_hf_tokens_pool()
            if tok and tok not in tok_candidates and tok not in _RUNTIME["exhausted_tokens"]:
                tok_candidates.insert(0, tok)

            for try_tok in tok_candidates[:2]:
                for space_id in EDIT_SPACES:
                    ex = ThreadPoolExecutor(max_workers=1)
                    try:
                        client = _open_gradio_client(space_id, try_tok)
                        if not client:
                            continue
                        api = client.view_api(return_format="dict") or {}
                        named = api.get("named_endpoints", {})
                        ep_name = _pick_image_endpoint(named) if named else None
                        if not ep_name:
                            continue
                        kwargs = {}
                        for p in named[ep_name].get("parameters", []):
                            pn = (p.get("parameter_name") or "").lower()
                            if pn in ("image", "input_image", "img", "reference_image"):
                                kwargs[p["parameter_name"]] = handle_file(str(raw_ref_path))
                            elif pn in ("prompt", "instruction", "positive_prompt"):
                                kwargs[p["parameter_name"]] = style_prompt
                            elif pn == "seed":
                                kwargs[p["parameter_name"]] = 777
                            elif pn in ("randomize_seed", "random_seed", "rewrite_prompt"):
                                kwargs[p["parameter_name"]] = False
                            elif pn == "steps":
                                kwargs[p["parameter_name"]] = 18
                            elif "parameter_default" in p and p.get("parameter_has_default", True):
                                kwargs[p["parameter_name"]] = p["parameter_default"]

                        res = ex.submit(lambda cl=client, kw=kwargs, ep=ep_name: cl.predict(**kw, api_name=ep)).result(timeout=95)
                        fpath = _extract_gradio_path(res, work_dir)
                        if fpath and os.path.exists(fpath):
                            with Image.open(fpath) as im:
                                im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                                im.save(out_ref, "JPEG", quality=94)
                            if out_ref.exists() and _vision_check_kids_image(out_ref, f"80% natural 20% avatar {role} portrait", **check_kw):
                                print(f"   🎨 [Avatar-Ref {role}] تم تجهيز المرجع عبر {space_id}", flush=True)
                                with _STATE_LOCK:
                                    _RUNTIME["avatar_refs"][role] = out_ref
                                    _RUNTIME["avatar_checked"].add(role)
                                return out_ref
                            else:
                                print(f"   ⚠️ [Avatar-Ref {role}] رُفضت من فاحص الآداب ({space_id})", flush=True)
                    except Exception as e:
                        print(f"   ⚠️ [Avatar-Ref {space_id}]: {type(e).__name__}: {str(e)[:80]}", flush=True)
                        if _is_true_token_quota_error(str(e)):
                            _mark_hf_token_exhausted(try_tok)
                            break
                    finally:
                        ex.shutdown(wait=False, cancel_futures=True)

    # للولد: إذا لم تنجح إزالة اللحية من الصورة المرجعية، نولد مرجع طفل 7 سنوات نظيف ثابت لكامل الحلقة!
    # وللبنات: نولد مرجعاً محجباً أو نعتمد raw_ref_path مع PuLID-FLUX الذي يفرض الحجاب
    if role == "boy" or raw_ref_path is None:
        if _generate_zimage_portrait(style_prompt, out_ref, seed=404 + hash(role) % 100, tok=tok):
            if _vision_check_kids_image(out_ref, f"80% natural 20% avatar {role} portrait", **check_kw):
                print(f"   👦 [Avatar-Ref {role}] تم تثبيت مرجع طفل نظيف للحلقة كلها!", flush=True)
                with _STATE_LOCK:
                    _RUNTIME["avatar_refs"][role] = out_ref
                    _RUNTIME["avatar_checked"].add(role)
                return out_ref

    with _STATE_LOCK:
        _RUNTIME["avatar_checked"].add(role)
        if raw_ref_path and role != "boy":
            _RUNTIME["avatar_refs"][role] = raw_ref_path
            return raw_ref_path
    return None


def _zerogpu_face_reference_image(
    ref_path: Path,
    prompt: str,
    neg: str,
    out_jpg: Path,
    seed: int,
    tok: str | None,
    ref_role: str | None = None,
) -> bool:
    if _RUNTIME["zerogpu_exhausted"] or not ref_path.exists():
        return False
    if _RUNTIME["zerogpu_img_count"] >= MAX_ZEROGPU_IMAGES:
        return False

    _, handle_file = _ensure_gradio_client()
    tok_candidates = _get_hf_tokens_pool()
    if tok and tok not in tok_candidates and tok not in _RUNTIME["exhausted_tokens"]:
        tok_candidates.insert(0, tok)

    hijab_edit = (
        "wearing a neat modest hijab headscarf completely covering all hair and neck with modest long sleeves, "
        if ref_role in ("mayar", "girl")
        else ""
    )

    for try_tok in tok_candidates[:2]:
        for space_id in FACE_REF_SPACES:
            ex = ThreadPoolExecutor(max_workers=1)
            try:
                client = _open_gradio_client(space_id, try_tok)
                if not client:
                    continue
                api = client.view_api(return_format="dict") or {}
                named = api.get("named_endpoints", {})
                if not named:
                    continue
                ep_name = _pick_image_endpoint(named)
                if not ep_name:
                    continue

                kwargs = {}
                for p in named[ep_name].get("parameters", []):
                    pn = (p.get("parameter_name") or "").lower()
                    if pn in ("id_image", "face_image", "reference_image", "ref_image", "image", "input_image", "img"):
                        kwargs[p["parameter_name"]] = handle_file(str(ref_path))
                    elif pn in ("prompt", "positive_prompt", "instruction"):
                        if "kontext" in space_id.lower():
                            kwargs[p["parameter_name"]] = (
                                "Keep the child in an 80% natural realistic human look with 20% soft painterly Avatar fantasy polish, "
                                f"preserving exact eyes and facial identity, {hijab_edit}inside this scene: {prompt[:260]}"
                            )
                        else:
                            kwargs[p["parameter_name"]] = prompt
                    elif pn in ("negative_prompt", "neg_prompt"):
                        kwargs[p["parameter_name"]] = neg
                    elif pn == "seed":
                        kwargs[p["parameter_name"]] = int(seed)
                    elif pn in ("randomize_seed", "random_seed", "rewrite_prompt"):
                        kwargs[p["parameter_name"]] = False
                    elif pn == "steps":
                        kwargs[p["parameter_name"]] = 18
                    elif pn == "width":
                        kwargs[p["parameter_name"]] = 768
                    elif pn == "height":
                        kwargs[p["parameter_name"]] = 1280
                    elif pn == "aspect_ratio":
                        kwargs[p["parameter_name"]] = "9:16"
                    elif pn in ("id_weight", "fidelity"):
                        kwargs[p["parameter_name"]] = 0.85
                    elif "parameter_default" in p and p.get("parameter_has_default", True):
                        kwargs[p["parameter_name"]] = p["parameter_default"]

                res = ex.submit(lambda cl=client, kw=kwargs, ep=ep_name: cl.predict(**kw, api_name=ep)).result(timeout=95)
                fpath = _extract_gradio_path(res, out_jpg.parent)
                if fpath and os.path.exists(fpath):
                    with Image.open(fpath) as im:
                        im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                        im.save(out_jpg, "JPEG", quality=94)
                    if out_jpg.exists() and out_jpg.stat().st_size > 20000:
                        with _STATE_LOCK:
                            _RUNTIME["zerogpu_img_count"] += 1
                        print(f"   🪪 [Face-Lock 80/20] عبر {space_id} ({_RUNTIME['zerogpu_img_count']}/{MAX_ZEROGPU_IMAGES})", flush=True)
                        return True
            except Exception as e:
                msg = str(e).lower()
                print(f"   ⚠️ [Face-Lock {space_id}]: {type(e).__name__}: {str(e)[:80]}", flush=True)
                if _is_true_token_quota_error(msg):
                    _mark_hf_token_exhausted(try_tok)
                    break
            finally:
                ex.shutdown(wait=False, cancel_futures=True)
    return False


def _hf_inference_kids_image(prompt: str, neg: str, out_jpg: Path, tok: str | None) -> bool:
    if not HAS_HF_HUB or not tok or _RUNTIME["hf_inf_disabled"]:
        return False
    for model in ("black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-xl-base-1.0"):
        try:
            client = InferenceClient(token=tok, timeout=50)
            img = client.text_to_image(
                prompt=prompt,
                negative_prompt=neg,
                model=model,
                width=VIDEO_W,
                height=VIDEO_H,
                num_inference_steps=4 if "schnell" in model else 20,
            )
            if isinstance(img, Image.Image):
                img = ImageOps.fit(img.convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                img.save(out_jpg, "JPEG", quality=94)
                if out_jpg.exists() and out_jpg.stat().st_size > 20000:
                    print(f"   🎨 [Avatar HF Inference] {model}", flush=True)
                    return True
        except Exception as e:
            msg = str(e).lower()
            if any(x in msg for x in ("401", "402", "403", "credit", "payment", "subscribe")):
                _RUNTIME["hf_inf_disabled"] = True
                return False
    return False


def _get_kids_horde_models() -> list[str]:
    preferred = ["Juggernaut XL", "RealVisXL", "AlbedoBase XL (SDXL)", "DreamShaper XL", "ICBINP XL"]
    chosen = []
    try:
        r = requests.get("https://aihorde.net/api/v2/status/models?type=image", timeout=15)
        if r.status_code == 200:
            active = sorted(
                [m for m in r.json() if isinstance(m, dict) and int(m.get("count", 0)) >= 1],
                key=lambda x: (-int(x.get("count", 0)), int(x.get("queued", 999))),
            )
            for p in preferred:
                for m in active:
                    name = str(m.get("name", ""))
                    if p.lower() in name.lower() and name not in chosen:
                        chosen.append(name)
            for m in active:
                name = str(m.get("name", ""))
                nl = name.lower()
                if "xl" in nl and not any(b in nl for b in ("anime", "pony", "hentai", "toon", "comic", "nsfw")):
                    if name not in chosen:
                        chosen.append(name)
                    if len(chosen) >= 5:
                        break
    except Exception:
        pass
    return chosen[:5] or ["Juggernaut XL", "RealVisXL", "AlbedoBase XL (SDXL)"]


def _generate_kids_scene_image(
    scene_en: str,
    out_jpg: Path,
    seed: int,
    tok: str | None,
    speaker: str = "narrator",
    idx: int = 0,
    who: str = "all",
    work_dir: Path | None = None,
) -> bool:
    neg = (
        "Pixar, Disney, 3D cartoon, plastic toy, doll face, chibi, anime, 2D cartoon, flat illustration, cel shaded, claymation, "
        "harsh raw webcam photo, gritty skin pores, wrinkles, nudity, immodest, revealing clothes, sleeveless, bare arms, short skirt, shorts, "
        "uncovered female hair, ponytail showing, adult woman, beard, mustache, stubble, facial hair, adult man, "
        "scary, horror, blood, weapon, sorcery, witchcraft, spellbook, musical instrument, dancing, idol, statue, "
        "deformed face, distorted eyes, cross-eyed, extra fingers, extra limbs, mutated hands, cross, church, text, words, watermark, blurry"
    )
    enhanced_prompt = _clean_scene_prompt_to_avatar_realism(scene_en, speaker, idx, who=who)
    ref_role, ref_path = _find_character_ref(who, speaker)
    is_boy_scene = (ref_role == "boy" or who == "boy" or speaker == "boy")
    has_girl_scene = (
        ref_role in ("girl", "mayar")
        or speaker in ("girl", "mayar")
        or who in ("girl", "mayar", "girls", "boy_girl", "boy_mayar", "all", "both")
    )

    if ref_role is not None:
        active_ref = _prepare_avatar_character_reference(ref_role, ref_path, work_dir or out_jpg.parent, tok)
        if active_ref is not None:
            if _gemini_kids_image(enhanced_prompt, out_jpg, ref_img_path=active_ref, ref_role=ref_role) and _vision_check_kids_image(
                out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
            ):
                return True
            if _zerogpu_face_reference_image(active_ref, enhanced_prompt, neg, out_jpg, seed, tok, ref_role=ref_role) and _vision_check_kids_image(
                out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
            ):
                return True

    if _gemini_kids_image(enhanced_prompt, out_jpg) and _vision_check_kids_image(
        out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
    ):
        return True

    if _hf_inference_kids_image(enhanced_prompt, neg, out_jpg, tok) and _vision_check_kids_image(
        out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
    ):
        return True

    if not _RUNTIME["zerogpu_exhausted"] and _RUNTIME["zerogpu_img_count"] < MAX_ZEROGPU_IMAGES:
        tok_candidates = _get_hf_tokens_pool()
        if tok and tok not in tok_candidates and tok not in _RUNTIME["exhausted_tokens"]:
            tok_candidates.insert(0, tok)

        for try_tok in tok_candidates[:3]:
            for space_id in ("Tongyi-MAI/Z-Image-Turbo", "black-forest-labs/FLUX.1-schnell"):
                ex = ThreadPoolExecutor(max_workers=1)
                try:
                    client = _open_gradio_client(space_id, try_tok)
                    if not client:
                        continue
                    if "Z-Image" in space_id:
                        fn = lambda cl=client, sc=enhanced_prompt, sd=int(seed): cl.predict(
                            prompt=sc,
                            resolution="720x1280 ( 9:16 )",
                            seed=sd,
                            steps=8,
                            shift=3.0,
                            random_seed=False,
                            api_name="/generate",
                        )
                    else:
                        fn = lambda cl=client, sc=enhanced_prompt, sd=int(seed): cl.predict(
                            prompt=sc,
                            seed=sd,
                            randomize_seed=False,
                            width=720,
                            height=1280,
                            num_inference_steps=4,
                            api_name="/infer",
                        )
                    res = ex.submit(fn).result(timeout=75)
                    fpath = _extract_gradio_path(res, out_jpg.parent)
                    if fpath and os.path.exists(fpath):
                        with Image.open(fpath) as im:
                            im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                            im.save(out_jpg, "JPEG", quality=94)
                        if out_jpg.exists() and out_jpg.stat().st_size > 20000 and _vision_check_kids_image(
                            out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
                        ):
                            with _STATE_LOCK:
                                _RUNTIME["zerogpu_img_count"] += 1
                            print(f"   🎨 [Avatar ZeroGPU] {space_id} ({_RUNTIME['zerogpu_img_count']}/{MAX_ZEROGPU_IMAGES})", flush=True)
                            return True
                except Exception as e:
                    msg = str(e).lower()
                    print(f"   ⚠️ [Avatar ZeroGPU {space_id}]: {str(e)[:85]}", flush=True)
                    if _is_true_token_quota_error(msg):
                        _mark_hf_token_exhausted(try_tok)
                        break
                finally:
                    ex.shutdown(wait=False, cancel_futures=True)

        if not _get_hf_tokens_pool():
            with _STATE_LOCK:
                _RUNTIME["zerogpu_exhausted"] = True

    with _STATE_LOCK:
        skip_horde = _RUNTIME["horde_disabled"]
    if skip_horde:
        return False

    try:
        models = _get_kids_horde_models()
        print(f"   🎨 [Avatar AI Horde] {models[:3]}", flush=True)
        headers = {
            "apikey": os.getenv("AI_HORDE_API_KEY", "").strip() or "0000000000",
            "Client-Agent": "MalakAvatar:4.0:fantasy",
            "Content-Type": "application/json",
        }
        payload = {
            "prompt": f"{enhanced_prompt} ### {neg}",
            "params": {"sampler_name": "k_euler_a", "width": 512, "height": 896, "steps": 16, "cfg_scale": 6.5, "seed": str(seed), "n": 1},
            "nsfw": False, "censor_nsfw": True, "r2": True, "models": models,
        }
        r = requests.post("https://aihorde.net/api/v2/generate/async", headers=headers, json=payload, timeout=20)
        if r.status_code in (200, 202) and r.json().get("id"):
            job_id = r.json()["id"]
            deadline = time.time() + 180
            while time.time() < deadline:
                time.sleep(5)
                chk = requests.get(f"https://aihorde.net/api/v2/generate/check/{job_id}", headers=headers, timeout=15)
                if chk.status_code != 200:
                    continue
                cd = chk.json()
                if cd.get("faulted"):
                    break
                if cd.get("wait_time", 0) > 300 and not cd.get("done"):
                    break
                if cd.get("done"):
                    st = requests.get(f"https://aihorde.net/api/v2/generate/status/{job_id}", headers=headers, timeout=20)
                    gens = st.json().get("generations") or [] if st.status_code == 200 else []
                    if gens and gens[0].get("img"):
                        ir = requests.get(gens[0]["img"], timeout=30)
                        if ir.status_code == 200 and len(ir.content) > 8000:
                            tmp = out_jpg.with_suffix(".webp")
                            tmp.write_bytes(ir.content)
                            with Image.open(tmp) as im:
                                im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                                im.save(out_jpg, "JPEG", quality=94)
                            tmp.unlink(missing_ok=True)
                            if out_jpg.exists() and _vision_check_kids_image(
                                out_jpg, scene_en, require_clean_child_boy=is_boy_scene, require_hijab_girls=has_girl_scene
                            ):
                                print("   ✅ [Avatar AI Horde] تم توليد اللقطة (80% طبيعي / 20% أفاتار)!", flush=True)
                                return True
                    break
    except Exception as e:
        print(f"   ⚠️ [Avatar AI Horde]: {str(e)[:80]}", flush=True)

    with _STATE_LOCK:
        _RUNTIME["horde_failures"] += 1
        if _RUNTIME["horde_failures"] >= 4:
            _RUNTIME["horde_disabled"] = True
    return False


def _try_pixabay_kids_media(query: str, out_base: Path, used_urls: set) -> Path | None:
    if not PIXABAY_KEY:
        return None
    q = query or "green nature meadow flowers"
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": PIXABAY_KEY, "q": q, "safesearch": "true", "per_page": 25, "min_width": 640},
            timeout=15,
        )
        if r.status_code == 200:
            hits = r.json().get("hits", [])
            random.shuffle(hits)
            for h in hits[:6]:
                tags = (h.get("tags") or "").lower()
                if any(b in tags for b in ("woman", "girl", "bikini", "church", "cross", "alcohol", "violence", "dance", "music")):
                    continue
                vids = h.get("videos", {})
                u = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
                if not u or u in used_urls:
                    continue
                resp = requests.get(u, timeout=45, stream=True)
                if resp.status_code == 200 and "video" in resp.headers.get("Content-Type", "").lower():
                    vpath = out_base.with_suffix(".mp4")
                    with open(vpath, "wb") as f:
                        for ch in resp.iter_content(16384):
                            f.write(ch)
                    if vpath.stat().st_size > 40000:
                        used_urls.add(u)
                        print(f"   🎞️ [Pixabay Nature] {q}", flush=True)
                        return vpath
                    vpath.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def _normalize_ai_clip_to_duration(raw_vid: str, out_mp4: Path, target_dur: float, allow_pingpong: bool = True) -> bool:
    try:
        vdur = max(1.0, _get_audio_dur(Path(raw_vid), 4.5))
        scale_crop = (
            f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,crop={VIDEO_W}:{VIDEO_H},"
            f"fps={FPS},unsharp=3:3:0.3,eq=contrast=1.03:saturation=1.06,format=yuv420p,setsar=1"
        )
        if vdur >= target_dur - 0.15:
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_vid),
                "-t", f"{target_dur:.3f}", "-vf", scale_crop,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-fps_mode", "cfr", "-an", str(out_mp4),
            ]
        elif target_dur <= vdur * 1.30:
            pts_factor = target_dur / vdur
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_vid),
                "-t", f"{target_dur:.3f}", "-vf", f"setpts={pts_factor:.4f}*PTS,{scale_crop}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-fps_mode", "cfr", "-an", str(out_mp4),
            ]
        elif allow_pingpong:
            fc = f"[0:v]{scale_crop}[fwd];[fwd]split[a][b];[b]reverse[rev];[a][rev]concat=n=2:v=1:a=0[pp]"
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "1", "-i", str(raw_vid),
                "-filter_complex", fc, "-map", "[pp]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-fps_mode", "cfr", "-an", str(out_mp4),
            ]
        else:
            slow_dur = vdur * 1.18
            pad_sec = max(0.0, target_dur - slow_dur + 0.20)
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_vid),
                "-vf", (
                    f"setpts=1.18*PTS,{scale_crop},tpad=stop_mode=clone:stop_duration={pad_sec:.2f},"
                    f"scale={VIDEO_W*2}:{VIDEO_H*2},"
                    f"zoompan=z='min(zoom+0.00025,1.035)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={VIDEO_W}x{VIDEO_H}:fps={FPS},"
                    f"format=yuv420p,setsar=1"
                ),
                "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-fps_mode", "cfr", "-an", str(out_mp4),
            ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception as e:
        print(f"   ⚠️ خطأ تطبيع مقطع الفيديو: {str(e)[:70]}", flush=True)
        return False


def _try_kids_talking_character(
    img_path: Path,
    audio_path: Path,
    t_start: float,
    target_dur: float,
    scene_en: str,
    idx: int,
    work_dir: Path,
    tok: str | None,
) -> Path | None:
    if os.getenv("ENABLE_KIDS_I2V", "1") != "1":
        return None
    if _RUNTIME["zerogpu_exhausted"]:
        if not _RUNTIME["zerogpu_logged_skip"]:
            print("   ⏭️ تم تخطي التحريك (ZeroGPU) لأن رصيد التوكنات استُنفد لتجارب اليوم.", flush=True)
            _RUNTIME["zerogpu_logged_skip"] = True
        return None
    tok_pool = _get_hf_tokens_pool()
    if tok and tok not in tok_pool and tok not in _RUNTIME["exhausted_tokens"]:
        tok_pool.insert(0, tok)
    if not tok_pool:
        return None

    seg_wav = work_dir / f"seg_talk_{idx}.wav"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{t_start:.3f}", "-t", f"{min(11.0, target_dur):.3f}",
                "-i", str(audio_path),
                "-af", "acompressor=threshold=-20dB:ratio=3:attack=10:release=100,volume=0.70,highpass=f=95,lowpass=f=7000",
                "-ar", "16000", "-ac", "1", str(seg_wav),
            ],
            check=True, capture_output=True, timeout=30,
        )
    except Exception:
        return None

    _, handle_file = _ensure_gradio_client()
    out_mp4 = work_dir / f"kids_talk_{idx}.mp4"
    talk_prompt = (
        f"natural cinematic fantasy child character (80% realistic live-action with 20% Avatar polish) speaking softly and calmly "
        f"with subtle natural lip movement, relaxed jaw, warm gentle smile, natural blinking, minimal calm head movement, {scene_en[:110]}"
    )

    for try_tok in tok_pool[:4]:
        for space_id in TALKING_SPACES:
            ex = ThreadPoolExecutor(max_workers=1)
            try:
                client = _open_gradio_client(space_id, try_tok)
                if not client:
                    continue
                api = client.view_api(return_format="dict") or {}
                named = api.get("named_endpoints", {})
                if not named:
                    continue
                ep_name = _pick_video_endpoint(named)
                if not ep_name:
                    continue
                kwargs = {}
                for p in named[ep_name].get("parameters", []):
                    pn = (p.get("parameter_name") or "").lower()
                    if pn in ("image_path", "source_image_path", "image_input", "image", "input_image", "img"):
                        kwargs[p["parameter_name"]] = handle_file(str(img_path))
                    elif pn in ("audio_path", "driving_audio_path", "audio_input", "audio", "input_audio", "wav"):
                        kwargs[p["parameter_name"]] = handle_file(str(seg_wav))
                    elif pn in ("prompt", "text_input", "positive_prompt"):
                        kwargs[p["parameter_name"]] = talk_prompt
                    elif pn in ("duration", "duration_seconds", "max_duration"):
                        kwargs[p["parameter_name"]] = min(10.0, max(4.0, round(target_dur, 1)))
                    elif pn == "seed":
                        kwargs[p["parameter_name"]] = 42 + idx
                    elif "parameter_default" in p and p.get("parameter_has_default", True):
                        kwargs[p["parameter_name"]] = p["parameter_default"]

                res = ex.submit(lambda cl=client, kw=kwargs, ep=ep_name: cl.predict(**kw, api_name=ep)).result(timeout=160)
                vid = _extract_gradio_path(res, work_dir)
                if vid and vid.endswith(".mp4") and Path(vid).stat().st_size > 20000:
                    if _normalize_ai_clip_to_duration(vid, out_mp4, target_dur, allow_pingpong=False):
                        print(f"   🗣️ [Avatar Talking] كلام هادئ ومتزامن للمشهد {idx} عبر {space_id}", flush=True)
                        return out_mp4
            except Exception as e:
                msg = str(e).lower()
                print(f"   ⚠️ [Talking {space_id}]: {str(e)[:80]}", flush=True)
                if _is_true_token_quota_error(msg):
                    _mark_hf_token_exhausted(try_tok)
                    break
            finally:
                ex.shutdown(wait=False, cancel_futures=True)
    return None


def _try_kids_i2v(img_path: Path, scene_en: str, target_dur: float, idx: int, work_dir: Path, tok: str | None) -> Path | None:
    if os.getenv("ENABLE_KIDS_I2V", "1") != "1":
        return None
    if _RUNTIME["zerogpu_exhausted"]:
        if not _RUNTIME["zerogpu_logged_skip"]:
            print("   ⏭️ تم تخطي التحريك (ZeroGPU) لأن رصيد التوكنات استُنفد لتجارب اليوم.", flush=True)
            _RUNTIME["zerogpu_logged_skip"] = True
        return None
    tok_pool = _get_hf_tokens_pool()
    if tok and tok not in tok_pool and tok not in _RUNTIME["exhausted_tokens"]:
        tok_pool.insert(0, tok)
    if not tok_pool:
        return None

    _, handle_file = _ensure_gradio_client()
    out_mp4 = work_dir / f"kids_i2v_{idx}.mp4"
    motion_prompt = (
        f"natural live-action fantasy cinema motion (80% realistic with 20% Avatar fantasy glow), smooth gentle camera glide, "
        f"glowing fireflies floating softly, shimmering water and leaves swaying in warm breeze, natural eye blinking, {scene_en[:140]}"
    )

    for try_tok in tok_pool[:4]:
        for space_id in I2V_SPACES:
            ex = ThreadPoolExecutor(max_workers=1)
            try:
                client = _open_gradio_client(space_id, try_tok)
                if not client:
                    continue
                api = client.view_api(return_format="dict") or {}
                named = api.get("named_endpoints", {})
                if not named:
                    continue
                ep_name = _pick_video_endpoint(named)
                if not ep_name:
                    continue
                kwargs = {}
                for p in named[ep_name].get("parameters", []):
                    pn = (p.get("parameter_name") or "").lower()
                    if pn in ("input_image", "image", "img", "first_frame"):
                        kwargs[p["parameter_name"]] = handle_file(str(img_path))
                    elif pn in ("prompt", "positive_prompt"):
                        kwargs[p["parameter_name"]] = motion_prompt
                    elif pn in ("negative_prompt", "neg_prompt"):
                        kwargs[p["parameter_name"]] = "static, frozen, blurry, distorted face, deformed hands, extra limbs, Pixar cartoon, immodest, text, watermark"
                    elif pn in ("duration_seconds", "duration"):
                        kwargs[p["parameter_name"]] = min(5.0, max(3.0, round(target_dur, 1)))
                    elif pn == "width":
                        kwargs[p["parameter_name"]] = 576
                    elif pn == "height":
                        kwargs[p["parameter_name"]] = 1024
                    elif pn == "steps":
                        kwargs[p["parameter_name"]] = 6
                    elif "parameter_default" in p and p.get("parameter_has_default", True):
                        kwargs[p["parameter_name"]] = p["parameter_default"]

                res = ex.submit(lambda cl=client, kw=kwargs, ep=ep_name: cl.predict(**kw, api_name=ep)).result(timeout=150)
                vid = _extract_gradio_path(res, work_dir)
                if vid and vid.endswith(".mp4") and Path(vid).stat().st_size > 20000:
                    if _normalize_ai_clip_to_duration(vid, out_mp4, target_dur, allow_pingpong=True):
                        print(f"   🎬 [Avatar AI Video] حركة سينمائية للمشهد {idx} عبر {space_id}", flush=True)
                        return out_mp4
            except Exception as e:
                msg = str(e).lower()
                print(f"   ⚠️ [I2V {space_id}]: {str(e)[:80]}", flush=True)
                if _is_true_token_quota_error(msg):
                    _mark_hf_token_exhausted(try_tok)
                    break
            finally:
                ex.shutdown(wait=False, cancel_futures=True)
    return None


def _make_kids_storybook_scenery_fallback(out_jpg: Path, seed: int = 1):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H))
    d = ImageDraw.Draw(img)
    for y in range(VIDEO_H):
        t = y / VIDEO_H
        r = int(42 + 120 * t)
        g = int(112 + 88 * t)
        b = int(208 - 30 * t)
        d.line([(0, y), (VIDEO_W, y)], fill=(r, g, b))
    d.ellipse([510, 120, 640, 250], fill=(255, 224, 118))
    rng = random.Random(seed)
    for _ in range(5):
        cx, cy = rng.randint(60, 560), rng.randint(150, 420)
        d.ellipse([cx, cy, cx + 130, cy + 56], fill=(246, 250, 255))
        d.ellipse([cx + 32, cy - 22, cx + 115, cy + 44], fill=(252, 254, 255))
    d.pieslice([-140, 780, 540, 1450], 180, 360, fill=(84, 168, 92))
    d.pieslice([200, 820, 920, 1480], 180, 360, fill=(64, 146, 78))
    d.rectangle([0, 1080, VIDEO_W, VIDEO_H], fill=(56, 134, 70))
    img.save(out_jpg, "JPEG", quality=92)


def _make_kids_overlay_png(text: str, speaker: str, title: str, show_title: bool, font_path: str, out_png: Path):
    overlay = Image.new("RGBA", (VIDEO_W, VIDEO_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    if show_title and title:
        t_font = _load_font(font_path, 30)
        bb = _measure(d, title, t_font)
        tw = min(VIDEO_W - 60, (bb[2] - bb[0]) + 56)
        x0, x1 = (VIDEO_W - tw) // 2, (VIDEO_W + tw) // 2
        d.rounded_rectangle([x0, 34, x1, 96], radius=28, fill=(24, 34, 68, 200), outline=(255, 212, 104, 235), width=3)
        tx = (VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0]
        if HAS_RAQM:
            d.text((tx, 46), _prep_txt(title), font=t_font, fill=(255, 232, 148, 255), direction="rtl")
        else:
            d.text((tx, 46), _prep_txt(title), font=t_font, fill=(255, 232, 148, 255))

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
        lines: list[str] = []
        lh = 44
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
        if HAS_RAQM:
            d.text((stx, box_y0 - 20), _prep_txt(sp_label), font=sp_font, fill=(255, 255, 255, 255), direction="rtl")
        else:
            d.text((stx, box_y0 - 20), _prep_txt(sp_label), font=sp_font, fill=(255, 255, 255, 255))

        cy = box_y0 + 26
        for ln in lines:
            bb = _measure(d, ln, chosen_f)
            lx = (VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0]
            if HAS_RAQM:
                d.text((lx, cy), _prep_txt(ln), font=chosen_f, fill=(255, 250, 242, 255), direction="rtl")
            else:
                d.text((lx, cy), _prep_txt(ln), font=chosen_f, fill=(255, 250, 242, 255))
            cy += lh

    wm_font = _load_font(font_path, 24)
    wm = f"{CHANNEL_BRAND} — قصص الأطفال"
    wbb = _measure(d, wm, wm_font)
    wx = (VIDEO_W - (wbb[2] - wbb[0])) // 2 - wbb[0]
    if HAS_RAQM:
        d.text((wx, VIDEO_H - 68), _prep_txt(wm), font=wm_font, fill=(255, 222, 132, 235), direction="rtl")
    else:
        d.text((wx, VIDEO_H - 68), _prep_txt(wm), font=wm_font, fill=(255, 222, 132, 235))

    overlay.save(out_png)


def _make_kids_moral_storybook_card(moral_text: str, font_path: str, out_png: Path, bg_reuse: Path | None = None):
    if bg_reuse and bg_reuse.exists() and bg_reuse.suffix.lower() in (".jpg", ".png"):
        with Image.open(bg_reuse) as im:
            card = ImageOps.fit(im.convert("RGB"), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS).convert("RGBA")
    else:
        img = Image.new("RGB", (VIDEO_W, VIDEO_H), (248, 241, 226))
        noise = Image.effect_noise((VIDEO_W // 2, VIDEO_H // 2), 14).resize((VIDEO_W, VIDEO_H), Image.Resampling.BILINEAR).convert("RGB")
        img = ImageChops.soft_light(img, noise)
        d0 = ImageDraw.Draw(img)
        d0.rounded_rectangle([38, 120, VIDEO_W - 38, VIDEO_H - 120], radius=40, outline=(218, 168, 68), width=5)
        card = img.convert("RGBA")

    d = ImageDraw.Draw(card)
    d.rounded_rectangle([54, 210, VIDEO_W - 54, VIDEO_H - 220], radius=36, fill=(252, 247, 236, 228), outline=(212, 164, 62, 225), width=4)

    h_font = _load_font(font_path, 34)
    hdr = "حِكْمَةُ القِصَّةِ اليَوْم"
    hbb = _measure(d, hdr, h_font)
    hx = (VIDEO_W - (hbb[2] - hbb[0])) // 2 - hbb[0]
    if HAS_RAQM:
        d.text((hx, 255), _prep_txt(hdr), font=h_font, fill=(182, 88, 28, 255), direction="rtl")
    else:
        d.text((hx, 255), _prep_txt(hdr), font=h_font, fill=(182, 88, 28, 255))

    m_font = _load_font(font_path, 30)
    lines = []
    lh = 52
    for sz in range(38, 22, -2):
        f = _load_font(font_path, sz)
        lns = _wrap_text(moral_text, f, VIDEO_W - 168, d)
        cand_lh = max(48, int(sz * 1.70))
        if len(lns) * cand_lh <= 560:
            m_font, lines, lh = f, lns, cand_lh
            break
    if not lines:
        lines = _wrap_text(moral_text, m_font, VIDEO_W - 168, d)

    total_h = len(lines) * lh
    cy = 340 + max(0, (580 - total_h) // 2)
    for ln in lines:
        bb = _measure(d, ln, m_font)
        lx = (VIDEO_W - (bb[2] - bb[0])) // 2 - bb[0]
        if HAS_RAQM:
            d.text((lx, cy), _prep_txt(ln), font=m_font, fill=(32, 24, 18, 255), direction="rtl")
        else:
            d.text((lx, cy), _prep_txt(ln), font=m_font, fill=(32, 24, 18, 255))
        cy += lh

    sig_font = _load_font(font_path, 26)
    sig = f"{CHANNEL_BRAND} — حكايات هادفة للأطفال"
    sbb = _measure(d, sig, sig_font)
    sx = (VIDEO_W - (sbb[2] - sbb[0])) // 2 - sbb[0]
    if HAS_RAQM:
        d.text((sx, VIDEO_H - 300), _prep_txt(sig), font=sig_font, fill=(154, 92, 28, 255), direction="rtl")
    else:
        d.text((sx, VIDEO_H - 300), _prep_txt(sig), font=sig_font, fill=(154, 92, 28, 255))

    card.convert("RGB").save(out_png)


def _get_audio_dur(path: Path, fallback: float) -> float:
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


def _even_spread_pick(items: list[int], count: int) -> list[int]:
    if count <= 0 or not items:
        return []
    if len(items) <= count:
        return list(items)
    if count == 1:
        return [items[len(items) // 2]]
    picked = []
    used_pos = set()
    for i in range(count):
        pos = round(i * (len(items) - 1) / (count - 1))
        while pos in used_pos and pos + 1 < len(items):
            pos += 1
        used_pos.add(pos)
        picked.append(items[pos])
    return picked


def _select_balanced_talking_indices(segs: list[dict], scene_media: list[Path | None], limit: int) -> set[int]:
    buckets: dict[str, list[int]] = {"mayar": [], "boy": [], "girl": []}
    for idx, s in enumerate(segs):
        if s.get("type") == "moral":
            continue
        m = scene_media[idx]
        if not m or m.suffix.lower() not in (".jpg", ".png"):
            continue
        sp = s.get("speaker", "narrator")
        who = s.get("who_visible", "all")
        sc_en = s.get("scene_prompt_en", "").lower()
        is_group = any(w in sc_en for w in ("three children", "two children", "together", "group"))
        if sp in buckets and who == sp and not is_group:
            buckets[sp].append(idx)

    per_role_quota = max(1, (limit + 2) // 3)
    spread_buckets = {
        role: _even_spread_pick(idxs, per_role_quota + 1)
        for role, idxs in buckets.items()
    }

    chosen: set[int] = set()
    round_idx = 0
    while len(chosen) < limit:
        added = False
        for role in ("mayar", "boy", "girl"):
            if round_idx < len(spread_buckets[role]):
                chosen.add(spread_buckets[role][round_idx])
                added = True
                if len(chosen) >= limit:
                    break
        if not added:
            break
        round_idx += 1
    return chosen


def _select_i2v_indices(segs: list[dict], scene_media: list[Path | None], talking_idxs: set[int], limit: int) -> set[int]:
    if limit <= 0:
        return set()
    candidates = [
        idx for idx, s in enumerate(segs)
        if s.get("type") != "moral"
        and idx not in talking_idxs
        and scene_media[idx] is not None
        and scene_media[idx].suffix.lower() in (".jpg", ".png")
    ]
    if not candidates:
        return set()
    return set(_even_spread_pick(candidates, limit))


def _interleave_timeline_order(indices: list[int]) -> list[int]:
    ordered: list[int] = []
    s_list = sorted(indices)
    left, right = 0, len(s_list) - 1
    take_left = True
    while left <= right:
        if take_left:
            ordered.append(s_list[left])
            left += 1
        else:
            ordered.append(s_list[right])
            right -= 1
        take_left = not take_left
    return ordered


def build_kids_video(ep_json_path: str, out_mp4: str) -> bool:
    ep_p = Path(ep_json_path).resolve()
    ep = json.loads(ep_p.read_text(encoding="utf-8"))
    audio_p = Path(ep["audio_path"]).resolve()
    out_p = Path(out_mp4).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    title = ep.get("title", "قصة للأطفال")
    moral = ep.get("moral_card", "")
    segs = ep.get("segments", [])
    total_dur = _get_audio_dur(audio_p, float(ep.get("total_duration") or 30.0))
    font_path = _find_amiri_font()
    hf_tok = _check_valid_hf_token()
    used_pixabay_urls: set = set()

    work = Path(tempfile.mkdtemp(prefix="kids_vid_"))
    try:
        scene_media: list[Path | None] = [None] * len(segs)
        generated_imgs: list[tuple[int, str, Path]] = []

        seg_starts: list[float] = []
        t_cur = 0.0
        for s in segs:
            seg_starts.append(t_cur)
            t_cur += float(s["duration"])

        non_moral_idxs = [i for i, s in enumerate(segs) if s.get("type") != "moral"]
        for idx in _interleave_timeline_order(non_moral_idxs):
            s = segs[idx]
            out_img = work / f"ksc_{idx}.jpg"
            seed = 9000 + idx * 107 + random.randint(1, 50)
            who = s.get("who_visible", "nature_only")
            sp = s.get("speaker", "narrator")

            if _generate_kids_scene_image(s["scene_prompt_en"], out_img, seed, hf_tok, speaker=sp, idx=idx, who=who, work_dir=work):
                scene_media[idx] = out_img
                generated_imgs.append((idx, who, out_img))
            elif who == "nature_only":
                pb_res = _try_pixabay_kids_media(s.get("fallback_query", ""), work / f"pb_{idx}", used_pixabay_urls)
                if pb_res:
                    scene_media[idx] = pb_res

        for idx, s in enumerate(segs):
            if s.get("type") == "moral" or scene_media[idx] is not None:
                continue
            who = s.get("who_visible", "nature_only")
            matched = next((p for _, w, p in generated_imgs if w == who), None)
            if not matched and generated_imgs:
                matched = generated_imgs[idx % len(generated_imgs)][2]
            if matched:
                reframed = work / f"reframe_{idx}.jpg"
                with Image.open(matched) as im:
                    w0, h0 = im.size
                    crop_box = (int(w0 * 0.06), int(h0 * 0.04), int(w0 * 0.94), int(h0 * 0.92)) if idx % 2 == 0 else (0, 0, w0, int(h0 * 0.94))
                    im = ImageOps.fit(im.crop(crop_box), (VIDEO_W, VIDEO_H), Image.Resampling.LANCZOS)
                    im.save(reframed, "JPEG", quality=92)
                scene_media[idx] = reframed
                print(f"   🔄 المشهد {idx}: إعادة تأطير سينمائية", flush=True)
            else:
                fb_jpg = work / f"kfb_{idx}.jpg"
                _make_kids_storybook_scenery_fallback(fb_jpg, seed=idx + 17)
                scene_media[idx] = fb_jpg

        talking_idxs = _select_balanced_talking_indices(segs, scene_media, MAX_TALKING_CLIPS)
        i2v_idxs = _select_i2v_indices(segs, scene_media, talking_idxs, MAX_I2V_CLIPS)
        anim_queue = _interleave_timeline_order(list(talking_idxs | i2v_idxs))
        print(
            f"   🎯 خطة التحريك الموزعة (بداية/وسط/نهاية): {sorted(talking_idxs)} كلام + {sorted(i2v_idxs)} I2V",
            flush=True,
        )

        animated_videos: dict[int, Path] = {}
        for idx in anim_queue:
            s = segs[idx]
            sdur = float(s["duration"])
            is_last = (idx == len(segs) - 1)
            render_dur = sdur + (0.0 if is_last else XFADE_DUR)
            sc_en = s.get("scene_prompt_en", "")
            vid_res = None

            if idx in talking_idxs:
                vid_res = _try_kids_talking_character(
                    scene_media[idx], audio_p, seg_starts[idx], render_dur,
                    sc_en, idx, work, hf_tok,
                )
            elif idx in i2v_idxs:
                vid_res = _try_kids_i2v(
                    scene_media[idx], sc_en, render_dur, idx, work, hf_tok,
                )

            if vid_res is not None:
                animated_videos[idx] = vid_res

        clip_slots: list[tuple[Path, float]] = []
        moves = ("orbit_in", "orbit_out", "orbit_left", "orbit_right")
        particle_mode = "gold" if os.getenv("ENABLE_8D_PARTICLES", "1") == "1" else "none"

        for idx, s in enumerate(segs):
            sdur = float(s["duration"])
            is_last = (idx == len(segs) - 1)
            render_dur = sdur + (0.0 if is_last else XFADE_DUR)
            is_moral = (s.get("type") == "moral")
            clip_mp4 = work / f"kclip_{idx}.mp4"

            if is_moral and moral:
                moral_png = work / "moral_card.png"
                reuse_bg = generated_imgs[0][2] if generated_imgs else None
                _make_kids_moral_storybook_card(moral, font_path, moral_png, bg_reuse=reuse_bg)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-loop", "1", "-t", f"{render_dur:.3f}", "-i", str(moral_png),
                        "-vf", f"scale={VIDEO_W}:{VIDEO_H},fps={FPS},format=yuv420p,setsar=1",
                        "-t", f"{render_dur:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-an",
                        str(clip_mp4),
                    ],
                    check=True, capture_output=True, timeout=180,
                )
            else:
                ov_png = work / f"kov_{idx}.png"
                _make_kids_overlay_png(
                    s["text"],
                    speaker=s.get("speaker", "narrator"),
                    title=title,
                    show_title=(idx == 0),
                    font_path=font_path,
                    out_png=ov_png,
                )

                media_p = scene_media[idx]
                bg_mp4 = work / f"kbg_{idx}.mp4"

                if idx in animated_videos:
                    bg_mp4 = animated_videos[idx]
                elif media_p and media_p.suffix.lower() == ".mp4":
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-loglevel", "error",
                            "-stream_loop", "-1", "-i", str(media_p), "-t", f"{render_dur:.3f}",
                            "-vf", f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,crop={VIDEO_W}:{VIDEO_H},fps={FPS},format=yuv420p,setsar=1",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(bg_mp4),
                        ],
                        check=True, capture_output=True, timeout=120,
                    )
                elif HAS_FX8D and render_8d_animation_clip is not None and media_p is not None:
                    render_8d_animation_clip(
                        img_path=media_p,
                        out_mp4=bg_mp4,
                        duration=render_dur,
                        W=VIDEO_W,
                        H=VIDEO_H,
                        fps=FPS,
                        mood="warm_romance",
                        particles=particle_mode,
                        move=moves[idx % len(moves)],
                        is_notebook=False,
                        seed=500 + idx * 19,
                    )
                else:
                    frames = max(18, int(round(render_dur * FPS)) + 8)
                    z_expr = "min(zoom+0.0005,1.07)" if idx % 2 == 0 else "max(1.07-0.0005*on,1.0)"
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-loglevel", "error",
                            "-loop", "1", "-t", f"{render_dur:.3f}", "-i", str(media_p),
                            "-vf", f"scale={VIDEO_W*4}:{VIDEO_H*4}:force_original_aspect_ratio=increase,crop={VIDEO_W*4}:{VIDEO_H*4},zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={VIDEO_W}x{VIDEO_H}:fps={FPS},format=yuv420p,setsar=1",
                            "-t", f"{render_dur:.3f}",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(bg_mp4),
                        ],
                        check=True, capture_output=True, timeout=150,
                    )

                fc = (
                    f"[0:v]fps={FPS}[bg];"
                    f"[1:v]fps={FPS},format=rgba[ov];"
                    f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p,setsar=1[v]"
                )
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(bg_mp4),
                        "-loop", "1", "-t", f"{render_dur:.3f}", "-i", str(ov_png),
                        "-filter_complex", fc, "-map", "[v]", "-t", f"{render_dur:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-an",
                        str(clip_mp4),
                    ],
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
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    *inputs, "-filter_complex", ";".join(filters), "-map", "[vout]",
                    "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
                    str(vid_only),
                ],
                check=True, capture_output=True, timeout=240,
            )

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(vid_only), "-i", str(audio_p),
                "-map", "0:v", "-map", "1:a", "-t", f"{total_dur:.3f}",
                *FINAL_ENCODE, "-c:a", "aac", "-ac", "1", "-b:a", "44k", "-ar", "24000", "-shortest",
                str(out_p),
            ],
            check=True, capture_output=True, timeout=240,
        )
        mb = out_p.stat().st_size / (1024 * 1024)
        print(f"✅ اكتمل فيديو Avatar (80% طبيعي / 20% أفاتار): {out_p.name} ({mb:.2f} MB)", flush=True)
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    ep_file = sys.argv[1] if len(sys.argv) > 1 else str(_REPO_ROOT / "out" / "kids" / "latest_kids_ep.txt")
    if Path(ep_file).name == "latest_kids_ep.txt":
        ep_file = Path(ep_file).read_text(encoding="utf-8").strip()
    out_file = sys.argv[2] if len(sys.argv) > 2 else str(Path(ep_file).with_suffix(".mp4"))
    build_kids_video(ep_file, out_file)
