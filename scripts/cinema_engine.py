"""
cinema_engine.py — محرك الفهم العميق والتفسير الدقيق (v19.4)
- تمديد الشريحة من آخر إطار حقيقي (_extract_last_frame) بدون تكرار (-stream_loop) وبدون عكس (Ping-Pong).
- إصلاح حساب offset في xfade والتحقق من المدد لمنع قص الفيديو أو فقدان التزامن نهائياً.
- منع حرق توكنات HF_TOKENS السليمة عند تعطل سبيس، وفصل كوتا الصور عن كوتا I2V.
- جلب فيديو طبيعة حي تلقائياً عند فشل تحريك I2V (PREFER_LIVE_VIDEO_ON_I2V_FAIL=1) حتى لا يظهر ماء جامد.
"""

from __future__ import annotations

import os
import re
import io
import sys
import json
import math
import time
import base64
import hashlib
import random
import shutil
import inspect
import tempfile
import threading
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import PIXABAY_KEY

try:
    from config import FREESOUND_API_KEY as _CFG_FREESOUND_KEY
except Exception:
    _CFG_FREESOUND_KEY = ""

try:
    import telegram_bank
except Exception:
    telegram_bank = None

try:
    import numpy as np
    import cv2
    HAS_CV2 = True
except Exception:
    np = None
    cv2 = None
    HAS_CV2 = False

try:
    from huggingface_hub import InferenceClient
    HAS_HF_HUB = True
except Exception:
    InferenceClient = None
    HAS_HF_HUB = False

try:
    from gradio_client import Client as GradioClient, handle_file as gradio_handle_file
    HAS_GRADIO = True
except Exception:
    GradioClient = None
    gradio_handle_file = None
    HAS_GRADIO = False

try:
    from fx_8d import render_8d_animation_clip
    HAS_FX8D = True
except Exception:
    render_8d_animation_clip = None
    HAS_FX8D = False

CINEMA_AVAILABLE = HAS_CV2 and (np is not None)
CINEMA_FPS = max(12, int(os.getenv("CINEMA_FPS", "24")))
CINEMA_AVATAR_MODE = os.getenv("CINEMA_AVATAR_MODE", "0") == "1"
UA_HEADER = {"User-Agent": "MalakAlMarifa/19.4 (https://github.com/qamarsyria/malak-factory)"}

_STATE_LOCK = threading.Lock()
_CLIENT_INIT_LOCK = threading.Lock()
_VISION_LOCK = threading.Lock()
_BANK_LOCK = threading.Lock()
_SFX_LOCK = threading.Lock()
_LAST_VISION_TS = 0.0

STYLE_BY_MOOD = {
    "serenity_quran": (
        "shot on IMAX 70mm film ARRI Alexa 65 anamorphic lens, authentic real-world physical photography, "
        "crisp atmospheric depth, vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI, no 3D render look"
    ),
    "sacred_heritage": (
        "shot on IMAX 70mm film ARRI Alexa 65 lens, authentic historical Middle Eastern photography, "
        "crisp natural physical textures, vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI, no 3D render look"
    ),
    "cosmic_awe": (
        "shot on medium format full-frame cinema lens, monumental physical scale and crisp natural depth, "
        "vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI"
    ),
    "ancient_civilization": (
        "shot on IMAX 70mm film ARRI Alexa 65 lens, National Geographic historical documentary photography, "
        "authentic pre-modern physical setting, vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI, no 3D render look"
    ),
    "storm_trial": (
        "shot on IMAX 70mm film ARRI Alexa 65 lens, authentic real-world weather documentary photography, "
        "high dynamic range natural lighting, vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI"
    ),
    "wrath_torment": (
        "shot on IMAX 70mm film ARRI Alexa 65 low-angle monumental camera, raw physical realism, "
        "well-exposed fiery rim lighting so every rock and foreground detail is clearly visible (never pitch-black solid darkness), "
        "vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark, no CGI"
    ),
}

AVATAR_STYLE_BY_MOOD = {
    "serenity_quran": (
        "Avatar Pandora-inspired photorealistic magical nature cinema still, shot on IMAX 70mm ARRI Alexa 65 lens, "
        "lush hyper-detailed realistic foliage and crystal water with delicate bioluminescent cyan-gold glow, "
        "volumetric golden sunbeams through soft mist, drifting fireflies, serene healing atmosphere, vertical 9:16 portrait composition, 8k, no text, no watermark"
    ),
    "sacred_heritage": (
        "Avatar Pandora-inspired photorealistic enchanted sanctuary cinema still, shot on IMAX 70mm ARRI Alexa 65 lens, "
        "emerald mossy stone oasis and glowing turquoise water under warm volumetric sunrays, floating luminous dust motes, vertical 9:16 portrait, 8k, no text, no watermark"
    ),
    "cosmic_awe": (
        "Avatar Pandora-inspired photorealistic bioluminescent night paradise, mirror-still crystal lake reflecting vivid emerald aurora and milky way stars, "
        "soft glowing shoreline flora and floating light spores, IMAX 70mm live-action cinema, vertical 9:16 portrait, 8k, no text, no watermark"
    ),
    "ancient_civilization": (
        "Avatar Pandora-inspired photorealistic lush misty canyon paradise, cascading emerald waterfalls and glowing twilight mist, "
        "volumetric sunbeams and peaceful nature depth, IMAX 70mm live-action cinema, vertical 9:16 portrait, 8k, no text, no watermark"
    ),
    "storm_trial": (
        "Epic photorealistic magical storm over luminous turquoise ocean cliffs, volumetric golden-teal lightning through mist, "
        "IMAX 70mm live-action cinema, vertical 9:16 portrait composition, 8k, no text, no watermark"
    ),
    "wrath_torment": (
        "Epic photorealistic volcanic obsidian canyon with glowing magma rivers, swirling fiery embers and dramatic rim light, "
        "IMAX 70mm live-action cinema, vertical 9:16 portrait composition, 8k, no text, no watermark"
    ),
}

AVATAR_FALLBACK_SCENES = [
    ("lush emerald waterfall cascading down mossy cliffs into a glowing turquoise lagoon with golden sunbeams and drifting fireflies", "waterfall forest"),
    ("tranquil misty enchanted forest bathed in warm volumetric sunrays with softly glowing cyan-gold flowers and floating light motes", "misty forest sunbeams"),
    ("mirror-still alpine crystal lake reflecting vibrant aurora borealis and starry night sky amid misty peaks", "aurora borealis lake"),
    ("serene blossom-lined canyon river with soft pastel petals drifting on turquoise water under golden sunset clouds", "river forest stream"),
]

CINEMATIC_HUMAN_STYLE = (
    "shot on ARRI Alexa 65 50mm anamorphic prime lens, historical live-action cinema still, "
    "ordinary pre-modern Middle Eastern men in modest historical wool and linen robes and turbans, "
    "realistic skin and natural fabric weave, vertical 9:16 portrait composition, 8k raw film photograph, "
    "no text, no watermark, no CGI, strictly zero women"
)

SHARIA_NEGATIVE_BASE = (
    "cartoon, comic, anime, illustration, text, watermark, logo, "
    "modern clothing, modern city, modern vehicles, idol, statue, cross, crucifix, church, cathedral, "
    "halo, angelic wings, nudity, revealing clothes, woman, women, female, girl, girls, lady, ladies, hijab, niqab, abaya, bride"
)

NO_HUMANS_NEGATIVE = "human, humans, person, people, man, men, face, faces, portrait, crowd, hand, hands, silhouette, "
NO_ANIMALS_NEGATIVE = "animal, animals, bird, birds, wildlife, creature, "

_FORBIDDEN_HUMAN_ENTITIES_RE = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك)?(?:ال)?(?:"
    r"الله|جل جلاله|سبحانه|رب العالمين|ربي|ربنا|الرحمن|الخالق|"
    r"ملائكة|ملاك|جبريل|ميكائيل|إسرافيل|اسرافيل|عزرائيل|ملك الموت|"
    r"نبي|أنبياء|انبياء|رسول|رسل|مرسل|آدم|ادم|إدريس|ادريس|نوح|هود|صالح|"
    r"إبراهيم|ابراهيم|لوط|إسماعيل|اسماعيل|إسحاق|اسحاق|يعقوب|يوسف|أيوب|ايوب|"
    r"شعيب|موسى|هارون|ذو الكفل|داود|داوود|سليمان|إلياس|الياس|اليسع|يونس|"
    r"زكريا|يحيى|عيسى|المسيح|محمد|المصطفى|خاتم الأنبياء|الخليل|الكليم|"
    r"صحابي|صحابة|أبو بكر|ابو بكر|الصديق|سيدنا عمر|عمر بن الخطاب|الفاروق|"
    r"عثمان بن عفان|ذو النورين|علي بن أبي طالب|سيدنا علي|الإمام علي|"
    r"طلحة|الزبير|عبد الرحمن بن عوف|سعد بن أبي وقاص|سعيد بن زيد|أبو عبيدة|ابو عبيدة|"
    r"بلال|خالد بن الوليد|سلمان الفارسي|عمار بن ياسر|حمزة|العباس|الحسن|الحسين|"
    r"أنس بن مالك|أبو هريرة|ابو هريرة|ابن عباس|ابن مسعود|معاذ بن جبل|أبي بن كعب|"
    r"عشرة مبشرين|مبشرين بالجنة|أم المؤمنين|أمهات المؤمنين|مريم|آسية|اسيه|خديجة|عائشة|فاطمة|حفصة|زينب|"
    r"هاجر|سارة|أم سلمة|صفية|جويرية|ميمونة|سودة|رملة|سمية|أسماء|خولة|"
    r"امرأة|المرأة|نساء|النساء|زوجة|زوجته|والدة|والدته|أمه|أمهات|ابنة|ابنته|بنت|فتاة|أخت|أخته|مؤمنة|مسلمة"
    r")(?=$|[^\u0621-\u064A])"
)

_FORBIDDEN_GHAYB_RE = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك)?(?:ال)?(?:"
    r"عرش|كرسي|لوح|مقادير|سدرة|منتهى|سماوات|أفلاك|قيامة|حساب|صراط|ميزان|برزخ|جنة|جنات|فردوس|جهنم|جحيم|نار|سعير|خلق|جن|جان|إبليس|شياطين|شيطان"
    r")(?=$|[^\u0621-\u064A])"
)

_STORY_ANIMALS_RE = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك)?(?:ال)?(?:"
    r"ناقة|جمل|إبل|ابل|بعير|خيل|فرس|حصان|بغل|حمار|"
    r"هدهد|طير|طيور|أبابيل|ابابيل|غراب|حمام|"
    r"حوت|سمك|نمل|نملة|نحل|عنكبوت|ثعبان|حية|"
    r"بقرة|عجل|كبش|غنم|شاة|ذئب|فيل|كلب"
    r")(?=$|[^\u0621-\u064A])"
)

MOOD_PALETTES = {
    "cosmic_awe": {"desc": "vast starry night sky and quiet horizon", "default_sfx": "none"},
    "ancient_civilization": {"desc": "authentic pre-modern landscape in natural sunlight", "default_sfx": "wind"},
    "storm_trial": {"desc": "natural storm clouds, turbulent sea or wind-swept terrain", "default_sfx": "thunder"},
    "serenity_quran": {"desc": "serene unspoiled nature and warm dawn light", "default_sfx": "water_spring"},
    "sacred_heritage": {"desc": "peaceful sunlit ancient valley in natural stillness", "default_sfx": "water_spring"},
    "wrath_torment": {"desc": "barren scorching volcanic basalt terrain, glowing fissures and dark ash smoke", "default_sfx": "hellfire"},
}

SFX_ALIASES = {
    "desert_breeze": "wind",
    "rain_thunder": "thunder",
    "stream_water": "water_spring",
    "ocean": "flood",
    "embers": "hellfire",
    "water_stream": "water_spring",
}

SFX_PROFILES: dict[str, dict] = {
    "hellfire": {
        "queries": ["wildfire flames no speech", "forest fire blazing", "raging fire inferno", "fire crackling roar"],
        "required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "roar", "crackling"},
        "forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waves", "waterfall", "candle", "match", "lighter", "stove", "bbq", "grill", "pan", "firework", "fireworks", "people", "talking", "crowd"},
        "wiki_cats": ["Category:Sounds of burning", "Category:Sounds of fire"],
        "wiki_queries": ["wildfire", "forest fire", "fire crackling", "burning fire"],
        "post_af": "highpass=f=85,lowpass=f=6400",
        "allow_birds": False, "allow_water": False, "allow_fire": True, "gain": 0.95,
    },
    "volcano": {
        "queries": ["volcano eruption", "lava rumble", "volcano magma", "deep rumble fire"],
        "required": {"volcano", "volcanic", "lava", "magma", "eruption", "rumble", "explosion", "boom"},
        "forbidden": {"bird", "birds", "chirp", "water", "ocean", "rain", "river", "stream", "waterfall", "splash", "kettle"},
        "wiki_cats": ["Category:Sounds of volcanoes", "Category:Sounds of fire"],
        "wiki_queries": ["volcano", "lava", "eruption", "deep rumble"],
        "post_af": "highpass=f=85,lowpass=f=5000",
        "allow_birds": False, "allow_water": False, "allow_fire": True, "gain": 0.95,
    },
    "earthquake": {
        "queries": ["rockslide rocks", "avalanche landslide", "falling rocks", "earthquake rumble", "deep ground rumble"],
        "required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "boulders", "stone", "rumble", "collapse", "debris"},
        "forbidden": {"bird", "birds", "water", "rain", "ocean", "river", "stream", "waterfall", "train"},
        "wiki_cats": ["Category:Sounds of avalanches", "Category:Audio files of thunder"],
        "wiki_queries": ["rockslide", "landslide", "earthquake", "avalanche"],
        "post_af": "highpass=f=85,lowpass=f=4800",
        "allow_birds": False, "allow_water": False, "allow_fire": False, "gain": 0.95,
    },
    "thunder": {
        "queries": ["thunderclap thunder", "thunderstorm rain", "thunder rumble", "lightning thunder"],
        "required": {"thunder", "thunderclap", "thunderstorm", "lightning"},
        "forbidden": {"bird", "birds", "chirp", "tweet"},
        "wiki_cats": ["Category:Audio files of thunder"],
        "wiki_queries": ["thunderclap", "thunderstorm", "thunder"],
        "post_af": "highpass=f=85,lowpass=f=5400",
        "allow_birds": False, "allow_water": True, "allow_fire": False, "gain": 0.95,
    },
    "rain": {
        "queries": ["rain forest trees", "rain on leaves", "heavy rain outdoor", "pouring rain nature"],
        "required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"},
        "forbidden": {"umbrella", "indoor", "car", "traffic", "city"},
        "wiki_cats": ["Category:Sounds of rain"],
        "wiki_queries": ["heavy rain", "rainfall", "rain"],
        "post_af": "highpass=f=110,lowpass=f=5800",
        "allow_birds": True, "allow_water": True, "allow_fire": False, "gain": 0.90,
    },
    "wind": {
        "queries": ["natural wind field recording", "desert wind ambient", "strong wind outdoor", "wind gust nature", "wind blowing trees"],
        "required": {"wind", "gale", "howl", "howling", "breeze", "hurricane", "tornado", "blizzard", "sandstorm", "gust", "storm"},
        "forbidden": {"bird", "birds", "chirp", "water", "rain", "door", "chime", "synth", "drone"},
        "wiki_cats": ["Category:Recordings of wind"],
        "wiki_queries": ["wind blowing", "howling wind", "gale wind", "desert wind"],
        "post_af": "highpass=f=85,lowpass=f=4600",
        "allow_birds": False, "allow_water": False, "allow_fire": False, "gain": 0.95,
    },
    "flood": {
        "queries": ["stormy ocean waves", "crashing sea waves", "roaring ocean surf", "raging flood river"],
        "required": {"ocean", "waves", "sea", "surf", "tsunami", "flood", "rapids"},
        "forbidden": {"bird", "birds", "gull", "seagull", "fire", "fountain", "stream", "brook", "sine", "hz"},
        "wiki_cats": ["Category:Sounds of waves", "Category:Audio files of ocean waves"],
        "wiki_queries": ["ocean waves", "crashing waves", "sea surf"],
        "post_af": "highpass=f=90,lowpass=f=5400",
        "allow_birds": False, "allow_water": True, "allow_fire": False, "gain": 0.90,
    },
    "water_spring": {
        "queries": ["flowing brook stream", "mountain creek water", "gentle river stream", "natural water spring"],
        "required": {"stream", "brook", "creek", "river", "spring", "water", "lake"},
        "forbidden": {"fire", "volcano", "fountain", "pipe", "drain", "kettle", "toilet", "sink"},
        "wiki_cats": ["Category:Sounds of rivers and streams"],
        "wiki_queries": ["stream water", "mountain brook", "flowing river"],
        "post_af": "highpass=f=120,lowpass=f=5200",
        "allow_birds": True, "allow_water": True, "allow_fire": False, "gain": 0.90,
    },
    "waterfall": {
        "queries": ["waterfall nature", "waterfall cascade", "flowing waterfall"],
        "required": {"waterfall", "cascade"},
        "forbidden": {"fire", "volcano"},
        "wiki_cats": ["Category:Audio files of waterfalls"],
        "wiki_queries": ["waterfall"],
        "post_af": "highpass=f=100,lowpass=f=5200",
        "allow_birds": True, "allow_water": True, "allow_fire": False, "gain": 0.90,
    },
    "birds": {
        "queries": ["birds flock flying", "wild birds nature", "songbirds outdoor"],
        "required": {"bird", "birds", "songbird", "songbirds", "flock", "wings", "chirp"},
        "forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "cage", "parrot"},
        "wiki_cats": ["Category:Sounds of birds"],
        "wiki_queries": ["birds singing", "wild birds"],
        "post_af": "anull",
        "allow_birds": True, "allow_water": True, "allow_fire": False, "gain": 0.85,
    },
}

SFX_FALLBACK_CHAIN = {
    "volcano": ["hellfire", "earthquake"],
    "earthquake": ["thunder", "volcano"],
    "hellfire": ["volcano", "earthquake"],
    "waterfall": ["water_spring"],
    "water_spring": ["waterfall"],
    "birds": ["water_spring"],
    "rain": ["thunder", "water_spring"],
    "flood": ["rain", "thunder"],
    "wind": [],
    "thunder": ["rain", "wind"],
}

BAD_AUDIO_GLOBAL = set(
    "music song singing melody guitar piano synth synthesized synthetic artificial ai-generated pad drone chord "
    "vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator "
    "narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- "
    "de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub shower tap faucet glass tram car traffic "
    "highway city indoor window windshield score soundtrack ost bgm binaural chime bell bells windchime gong harp "
    "cello string strings brass organ percussion drum beat bpm album band concert symphony sonata prelude nocturne "
    "jazz rock pop electronic techno lofi jingle musical melodic harmonic oscillator firework fireworks sine square "
    "sawtooth hz khz tone beep frequency waveform calibration signal generator white pink brown".split()
)

KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")

CAMERA_MOVES = ("dolly_in", "dolly_out", "truck_left", "truck_right", "tilt_up")
XFADE_TYPES = ("fade", "dissolve", "smoothleft", "smoothright")

_DEFAULT_IMAGE_SPACES = [
    s.strip() for s in os.getenv(
        "HF_IMAGE_SPACES",
        "Tongyi-MAI/Z-Image-Turbo,mrfakename/Z-Image-Turbo,black-forest-labs/FLUX.2-dev,black-forest-labs/FLUX.2-klein-9B,black-forest-labs/FLUX.1-dev",
    ).split(",") if s.strip()
]

_DEFAULT_I2V_SPACES = [
    s.strip() for s in os.getenv(
        "HF_I2V_SPACES",
        "dream2589632147/Dream-wan2-2-faster-Pro,zerogpu-aoti/wan2-2-fp8da-aoti-faster,linoyts/wan2-2-i2v-rCM,r3gm/wan2-2-fp8da-aoti-preview,hf-Asdqqq/wan2-2-i2v-v3,multimodalart/wan2-1-fast",
    ).split(",") if s.strip()
]

_SURAH_SIMPLE_MEM: dict[int, list[str]] = {}
_SAADI_SURAH_MEM: dict[int, dict[int, str]] = {}

_RUNTIME_STATE = {
    "hf_checked": False,
    "zerogpu_img_exhausted": False,
    "zerogpu_i2v_exhausted": False,
    "i2v_disabled": False,
    "i2v_consecutive_fails": 0,
    "hf_inference_disabled": False,
    "gemini_image_disabled": False,
    "deapi_disabled": False,
    "deapi_count": 0,
    "horde_disabled": False,
    "horde_failures": 0,
    "horde_models": None,
    "bad_spaces": set(),
    "space_clients": {},
    "space_apis": {},
    "exhausted_tokens": set(),
    "bank_synced": False,
    "bank_state": None,
    "bank_md5s": set(),
    "bank_vhashes": set(),
    "bank_stock_ids": set(),
    "run_used_fids": set(),
    "run_used_tags": set(),
    "used_stock_queries": set(),
    "ai_draws_count": 0,
}

_QUOTA_ERR_KEYS = (
    "401", "403", "unauthorized", "quota", "runs limit",
    "exceeded", "too many requests", "rate limit",
)


def _norm_ar(text: str) -> str:
    t = re.sub(r"[\u0610-\u061A\u0640\u064B-\u065F\u0670\u06D6-\u06ED۞۩﴿﴾]", "", text or "")
    t = t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    t = t.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"\s+", " ", t).lower().strip()


def _ar_skeleton(text: str) -> str:
    t = _norm_ar(text)
    t = re.sub(r"[^\u0621-\u064A\s]", "", t)
    words = [w[0] + w[1:].replace("ا", "") if len(w) > 2 else w for w in t.split()]
    return " ".join(words)


def _find_anchor_pos(raw_text: str, anchor_phrase: str) -> float:
    if not raw_text or not anchor_phrase:
        return -1.0
    nf = _norm_ar(raw_text)
    anc = _norm_ar(anchor_phrase)
    if nf and anc:
        pos = nf.find(anc)
        if pos < 0 and len(anc.split()) >= 2:
            pos = nf.find(" ".join(anc.split()[:2]))
        if pos >= 0:
            return pos / max(1, len(nf))

    sf = _ar_skeleton(raw_text)
    sanc = _ar_skeleton(anchor_phrase)
    if sf and sanc:
        pos = sf.find(sanc)
        if pos < 0 and len(sanc.split()) >= 2:
            pos = sf.find(" ".join(sanc.split()[:2]))
        if pos >= 0:
            return pos / max(1, len(sf))
    return -1.0


def _infer_matching_sfx(c_text: str, planned_sfx: str, mood: str, prompt_en: str = "") -> str:
    norm = _norm_ar(c_text)
    p_low = (prompt_en or "").lower()
    sfx = _normalize_sfx_profile(planned_sfx, mood)

    if sfx == "waterfall" and "waterfall" not in p_low and "cascade" not in p_low:
        sfx = "water_spring"
    if mood == "wrath_torment" and sfx in ("water_spring", "waterfall", "birds", "rain"):
        sfx = "hellfire" if "lava" in p_low or "magma" in p_low or "fire" in p_low else "wind"

    if not norm:
        return sfx

    if mood == "wrath_torment" and any(w in norm for w in ("جهنم", "جحيم", "سعير", "حريق", "لهب", "شواظ")):
        if sfx in ("none", "wind", "water_spring", "waterfall"):
            return "hellfire"
    if mood != "sacred_heritage" and any(w in norm for w in ("زلزل", "زلزلت", "رجفه", "صيحه", "دكا", "خسف", "عهن")):
        if sfx in ("none",):
            return "earthquake"
    if any(w in norm for w in ("رعد", "برق", "صاعقه", "صواعق")):
        if sfx in ("none", "wind"):
            return "thunder"
    if any(w in norm for w in ("ريح", "رياح", "عاصف", "عواصف", "صرصر", "ذاريات", "مرسلات", "هبوب", "اعصار")):
        if sfx in ("none",):
            return "wind"
    return sfx


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def _get_vid_dur(path: Path) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        return float((r.stdout or "").strip() or 0)
    except Exception:
        return 0.0


def _extract_last_frame(src_vid: Path, out_jpg: Path) -> bool:
    try:
        dur = _get_vid_dur(src_vid)
        ss = max(0.0, dur - 0.12) if dur > 0.25 else 0.0
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.3f}", "-i", str(src_vid), "-frames:v", "1", "-q:v", "2", str(out_jpg)],
            check=True, capture_output=True, timeout=20,
        )
        return out_jpg.exists() and out_jpg.stat().st_size > 5000
    except Exception:
        return False


def _cache_root() -> Path:
    p = Path(tempfile.gettempdir()) / "story_media_cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _share_enabled() -> bool:
    return os.getenv("SHARE_EPISODE_MEDIA", "0") == "1"


def _advance_pool(pool):
    if hasattr(pool, "advance"):
        pool.advance()
    elif hasattr(pool, "_advance"):
        pool._advance()


def _normalize_sfx_profile(raw: str, mood: str = "") -> str:
    s = (raw or "").strip().lower()
    s = SFX_ALIASES.get(s, s)
    if s == "none":
        return "none"
    if s in SFX_PROFILES:
        return s
    fb = MOOD_PALETTES.get(mood, {}).get("default_sfx", "none")
    return SFX_ALIASES.get(fb, fb)


def _get_hf_tokens_pool() -> list[str]:
    raw = os.getenv("HF_TOKENS", "") or os.getenv("HF_TOKEN", "") or os.getenv("HUGGINGFACE_HUB_TOKEN", "")
    tokens = list(dict.fromkeys(t.strip() for t in re.split(r"[,\s]+", raw) if t.strip()))
    with _STATE_LOCK:
        avail = [t for t in tokens if t not in _RUNTIME_STATE["exhausted_tokens"]]
    random.shuffle(avail)
    return avail


def _is_hf_token_valid(hf_token: str) -> bool:
    try:
        r = requests.get(
            "https://huggingface.co/api/whoami-v2",
            headers={"Authorization": f"Bearer {hf_token}"},
            timeout=8,
        )
        return r.status_code != 401
    except Exception:
        return True


def _mark_hf_token_exhausted(tok: str | None, reason: str = ""):
    if not tok:
        return
    with _STATE_LOCK:
        if tok not in _RUNTIME_STATE["exhausted_tokens"]:
            _RUNTIME_STATE["exhausted_tokens"].add(tok)
            rem = [
                t for t in re.split(r"[,\s]+", (os.getenv("HF_TOKENS", "") or os.getenv("HF_TOKEN", "")))
                if t.strip() and t.strip() not in _RUNTIME_STATE["exhausted_tokens"]
            ]
            print(f"   🔄 تدوير التوكن ({reason}) — المتبقي: {len(rem)}", flush=True)


def _detect_allowed_animals(text: str) -> bool:
    if not text:
        return False
    norm = re.sub(r"[\u0640\u064B-\u065F\u0670]", "", text)
    return bool(_STORY_ANIMALS_RE.search(norm))


def _allows_ordinary_humans(text: str, stype: str, story_id: str = "") -> bool:
    if stype in ("quran", "cta", "outro", "hadith", "fiqh", "adhkar", "dua") or CINEMA_AVATAR_MODE:
        return False
    if str(story_id or "").startswith("creation-"):
        return False
    cleaned = re.sub(
        r"م[\u064B-\u065F]*ل[\u064B-\u065F]*ا[\u064B-\u065F]*ك[\u064B-\u065F]*"
        r"\s+ال[\u064B-\u065F]*م[\u064B-\u065F]*ع[\u064B-\u065F]*ر[\u064B-\u065F]*ف[\u064B-\u065F]*ة[\u064B-\u065F]*",
        "",
        text or "",
    )
    norm = re.sub(r"[\u0640\u064B-\u065F\u0670]", "", cleaned)
    if _FORBIDDEN_HUMAN_ENTITIES_RE.search(norm) or _FORBIDDEN_GHAYB_RE.search(norm):
        return False
    return True


def _check_hf_token_once():
    with _STATE_LOCK:
        if _RUNTIME_STATE["hf_checked"]:
            return
        _RUNTIME_STATE["hf_checked"] = True
    pool = _get_hf_tokens_pool()
    if pool:
        print(f"🤗 تم تحميل {len(pool)} توكن(ات) HF_TOKENS للرسم والتحريك بالفيديو.", flush=True)


def _get_gemini_pool_and_models():
    try:
        from gemini_tts_pool import get_pool
        from model_discovery import discover_and_cache
        from utilities import get_breaker
        pool = get_pool()
        breaker = get_breaker()
        raw_models = discover_and_cache(force=False) or []
        models = []
        seen = set()
        for m in raw_models:
            clean_m = m.removeprefix("models/").strip()
            if "tts" in clean_m.lower() or "image" in clean_m.lower():
                continue
            if clean_m and clean_m not in seen:
                seen.add(clean_m)
                models.append(clean_m)
        for fb in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            if fb not in seen:
                seen.add(fb)
                models.append(fb)
        return pool, breaker, models[:8]
    except Exception:
        return None, None, []


def _thinking_cfg(model: str, think: bool = False) -> dict | None:
    ml = model.lower()
    if any(x in ml for x in ("gemini-3", "gemini-4")):
        return {"thinkingLevel": ("medium" if think else ("minimal" if "lite" in ml else "low"))}
    if "gemini-2.5" in ml:
        return {"thinkingBudget": (2048 if think else 0)}
    return None


def _call_gemini_json(parts: list[dict], timeout: int = 45, max_tokens: int = 4096, think: bool = False) -> dict | None:
    pool, breaker, models = _get_gemini_pool_and_models()
    if not pool or not models:
        return None

    for model in models:
        if breaker and breaker.is_open(f"cinema:{model}"):
            continue
        use_thinking = True
        use_temperature = True
        tries = 0
        dead_skips = 0
        while tries < 2:
            try:
                key = pool.get_current()
                if not key:
                    return None
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                gen_cfg: dict = {
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                }
                if use_temperature:
                    gen_cfg["temperature"] = 0.20 if think else 0.10
                if use_thinking:
                    tc = _thinking_cfg(model, think=think)
                    if tc:
                        gen_cfg["thinkingConfig"] = tc

                r = requests.post(
                    url,
                    json={"contents": [{"parts": parts}], "generationConfig": gen_cfg},
                    timeout=(12, timeout),
                )
                if r.status_code == 200:
                    resp = r.json()
                    cand = (resp.get("candidates") or [{}])[0]
                    cparts = cand.get("content", {}).get("parts", [])
                    txt_list = [p.get("text", "") for p in cparts if not p.get("thought") and p.get("text")]
                    raw = "\n".join(txt_list) if txt_list else (cparts[-1].get("text", "") if cparts else "")
                    s, e = raw.find("{"), raw.rfind("}")
                    if s != -1 and e > s:
                        parsed = json.loads(raw[s:e + 1])
                        _advance_pool(pool)
                        if breaker:
                            breaker.record_success(f"cinema:{model}")
                        return parsed
                    break
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    pool.mark_dead(f"HTTP {r.status_code}")
                    dead_skips += 1
                    if dead_skips >= 15:
                        break
                    continue
                elif r.status_code == 400:
                    low_err = r.text.lower()
                    if use_thinking and "thinking" in low_err:
                        use_thinking = False
                        continue
                    if use_temperature and ("temperature" in low_err or "sampling" in low_err):
                        use_temperature = False
                        continue
                    if breaker:
                        breaker.record_failure(f"cinema:{model}")
                    break
                elif r.status_code == 429:
                    pool.mark_failed(35)
                    tries += 1
                    time.sleep(1.0)
                    continue
                elif r.status_code in (403, 404, 503):
                    if breaker:
                        breaker.record_failure(f"cinema:{model}")
                    break
                else:
                    tries += 1
                    _advance_pool(pool)
                    time.sleep(1.5)
            except Exception:
                tries += 1
                _advance_pool(pool)
    return None


def _get_surah_simple_list(surah: int) -> list[str]:
    if surah in _SURAH_SIMPLE_MEM:
        return _SURAH_SIMPLE_MEM[surah]
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}/quran-simple-clean", timeout=12)
        if r.status_code == 200:
            ays = [(x.get("text") or "").strip() for x in (r.json().get("data") or {}).get("ayahs", [])]
            if ays:
                _SURAH_SIMPLE_MEM[surah] = ays
                return ays
    except Exception:
        pass
    return []


def _get_saadi_surah_map(surah: int) -> dict[int, str]:
    if surah in _SAADI_SURAH_MEM:
        return _SAADI_SURAH_MEM[surah]
    urls = (
        f"https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir/ar-tafseer-al-saddi/{surah}.json",
        f"https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir/ar-tafseer-al-saddi/{surah}.json",
    )
    for url in urls:
        try:
            r = requests.get(url, timeout=12)
            if r.status_code == 200:
                mp = {}
                for row in (r.json().get("ayahs") or []):
                    an = int(row.get("ayah") or 0)
                    tx = (row.get("text") or "").strip()
                    if an and tx:
                        mp[an] = tx
                if mp:
                    _SAADI_SURAH_MEM[surah] = mp
                    return mp
        except Exception:
            continue
    return {}


def _fetch_ayah_tafsirs_and_context(surah: int, ayah_list: list[int]) -> dict:
    if not surah or not ayah_list:
        return {}
    tdir = _cache_root() / "tafsir_cache"
    tdir.mkdir(parents=True, exist_ok=True)
    sig = f"{surah}_{ayah_list[0]}_{ayah_list[-1]}"
    cfile = tdir / f"tafsir_{sig}.json"
    if cfile.exists():
        try:
            return json.loads(cfile.read_text(encoding="utf-8"))
        except Exception:
            pass

    surah_ays = _get_surah_simple_list(surah)
    saadi_map = _get_saadi_surah_map(surah)

    prev_txt = surah_ays[ayah_list[0] - 2] if (surah_ays and ayah_list[0] >= 2 and (ayah_list[0] - 2) < len(surah_ays)) else ""
    next_txt = surah_ays[ayah_list[-1]] if (surah_ays and ayah_list[-1] < len(surah_ays)) else ""

    saadi_parts, muyassar_parts, kathir_parts = [], [], []
    for a in ayah_list[:3]:
        if a in saadi_map:
            saadi_parts.append(saadi_map[a][:600])
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{a}/ar.muyassar", timeout=10)
            if r.status_code == 200:
                m_txt = ((r.json().get("data") or {}).get("text") or "").strip()
                if m_txt:
                    muyassar_parts.append(m_txt[:450])
        except Exception:
            pass
        try:
            r2 = requests.get(f"https://api.quran.com/api/v4/tafsirs/14/by_ayah/{surah}:{a}", timeout=10)
            if r2.status_code == 200:
                raw_ik = ((r2.json().get("tafsir") or {}).get("text") or "").strip()
                clean_ik = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_ik)).strip()
                clean_ik = re.sub(r"(?:حدثنا|أخبرنا|عن\s+[^\s]+){2,}", "", clean_ik).strip()
                if clean_ik:
                    kathir_parts.append(clean_ik[:600])
        except Exception:
            pass

    out = {
        "context_before": prev_txt,
        "context_after": next_txt,
        "tafsir_saadi": " | ".join(saadi_parts)[:1100],
        "tafsir_muyassar": " | ".join(muyassar_parts)[:800],
        "tafsir_ibn_kathir": " | ".join(kathir_parts)[:900],
    }
    try:
        cfile.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return out


def _auto_tag_manual_bridge(video_path: Path, raw_cap: str = "") -> dict | None:
    frames = _extract_video_frames(video_path, max_frames=4)
    if not frames:
        return {
            "tag": f"islamic_manual_{_file_md5(video_path)[:8]}",
            "scope": "islamic",
            "keywords_ar": raw_cap or "مشهد إسلامي يدوي",
            "audio_profile": "none",
            "prompt_en": "Manually curated Islamic clip",
        }
    try:
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        for i, p in enumerate(frames[:4]):
            with Image.open(p) as im:
                grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
        buf = io.BytesIO()
        grid.save(buf, "JPEG", quality=80)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        manifest_tags = []
        if telegram_bank:
            manifest_tags = [
                f"{it['tag']}: {it.get('keywords_ar', '')}"
                for it in telegram_bank._load_manifest_items()
                if it.get("kind") == "world"
            ][:80]
        prompt = (
            f"The owner manually uploaded and pre-approved this video clip to the bank.\n"
            f"User caption: '{raw_cap}'\nPick the closest tag from catalog OR create a new descriptive tag starting with 'islamic_manual_'.\n"
            f"Catalog:\n" + "\n".join(manifest_tags) + "\n"
            'Return JSON: {"tag": "islamic_...", "scope": "islamic|shared", "keywords_ar": "كلمات، عربية", '
            '"audio_profile": "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none", "prompt_en": "short description"}'
        )
        res = _call_gemini_json([{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}], timeout=25, max_tokens=512)
        if isinstance(res, dict) and res.get("tag"):
            return res
    except Exception:
        pass
    finally:
        shutil.rmtree(frames[0].parent, ignore_errors=True)
    return {
        "tag": f"islamic_manual_{_file_md5(video_path)[:8]}",
        "scope": "islamic",
        "keywords_ar": raw_cap or "مشهد إسلامي يدوي",
        "audio_profile": "none",
        "prompt_en": "Manually curated Islamic clip",
    }


def _sync_bank_once() -> dict:
    with _BANK_LOCK:
        if _RUNTIME_STATE["bank_synced"] and _RUNTIME_STATE["bank_state"] is not None:
            return _RUNTIME_STATE["bank_state"]

        bank_state = {"clips": {}}
        if telegram_bank is not None and os.getenv("SKIP_TELEGRAM_BANK", "0") != "1":
            sync_flag = _cache_root() / "bank_synced.flag"
            try:
                if _share_enabled() and sync_flag.exists():
                    bank_state = telegram_bank.load_bank_state()
                else:
                    telegram_bank.sync_from_bot_updates(prune_deleted=True, auto_tagger=_auto_tag_manual_bridge)
                    bank_state = telegram_bank.load_bank_state()
                    if _share_enabled():
                        sync_flag.write_text("ok", encoding="utf-8")
                _, md5s, stock_ids = telegram_bank.get_used_media_fingerprints(bank_state)
                vhs = telegram_bank.get_used_vhashes(bank_state)
                _RUNTIME_STATE["bank_md5s"] = set(md5s)
                _RUNTIME_STATE["bank_stock_ids"] = set(stock_ids)
                _RUNTIME_STATE["bank_vhashes"] = set(vhs)
                print(
                    f"📦 مخزن تلجرام جاهز: {len(bank_state.get('clips', {}))} وسم | {len(md5s)} بصمة",
                    flush=True,
                )
            except Exception as e:
                print(f"⚠️ تعذر مزامنة مخزن تلجرام: {str(e)[:90]}", flush=True)

        _RUNTIME_STATE["bank_state"] = bank_state
        _RUNTIME_STATE["bank_synced"] = True
        return bank_state


def _get_bank_drawn_catalog_summary() -> list[str]:
    if telegram_bank is None:
        return []
    bank_state = _sync_bank_once()
    b_clips = bank_state.get("clips") or {}
    if not b_clips:
        return []
    items = telegram_bank._load_manifest_items()
    item_map = {it["tag"]: it for it in items if it.get("tag")}
    lines = []
    for tg, ents in b_clips.items():
        if str(tg).startswith(("fx_", "char_", "asma_", "nabawi_")):
            continue
        lst = ents if isinstance(ents, list) else [ents]
        orgs = {telegram_bank.infer_entry_origin(e, tg) for e in lst if isinstance(e, dict)}
        if not (orgs & {"manual", "ai_drawn"}):
            continue
        it = item_map.get(tg, {})
        kws = it.get("keywords_ar") or next((str(e.get("keywords_ar") or "") for e in lst if isinstance(e, dict) and e.get("keywords_ar")), "")
        desc_en = str(it.get("prompt_en") or "") or next((str(e.get("prompt_en") or "") for e in lst if isinstance(e, dict) and e.get("prompt_en")), "")
        lines.append(f"- {tg}: {kws} | {desc_en[:140]}" if desc_en else f"- {tg}: {kws}")
    return lines[:100]


def _extract_video_frames(video_path: Path, max_frames: int = 4) -> list[Path]:
    fdir = Path(tempfile.mkdtemp(prefix=f"frm_{video_path.stem[:12]}_"))
    dur = max(0.8, _get_vid_dur(video_path) or 4.0)
    fracs = (0.14, 0.39, 0.64, 0.88)[:max_frames]
    frames: list[Path] = []
    for i, fr in enumerate(fracs):
        fp = fdir / f"f_{i:02d}.jpg"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-ss", f"{max(0.0, dur * fr):.2f}", "-i", str(video_path),
                    "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854",
                    "-q:v", "3", str(fp),
                ],
                check=True, capture_output=True, timeout=12,
            )
            if fp.exists() and fp.stat().st_size > 1200:
                frames.append(fp)
        except Exception:
            continue
    return frames


def _verify_video_motion(mp4_path: Path) -> bool:
    if np is None or not mp4_path.exists():
        return True
    frames = _extract_video_frames(mp4_path, max_frames=4)
    try:
        if len(frames) < 2:
            return False
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        mad = sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)
        return mad >= 0.85
    except Exception:
        return True
    finally:
        if frames:
            shutil.rmtree(frames[0].parent, ignore_errors=True)


def _frames_have_human(frames: list[Path]) -> bool:
    if not HAS_CV2 or not frames:
        return False
    try:
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            img = cv2.imread(str(p))
            if img is None:
                continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.72 for x in w):
                return True
    except Exception:
        pass
    return False


def _frames_have_burned_text(frames: list[Path]) -> bool:
    if not shutil.which("tesseract") or not frames:
        return False
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(frames[:3]):
            res = subprocess.run(
                ["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"],
                capture_output=True, text=True, timeout=12,
            )
            aligned = []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12:
                    continue
                try:
                    conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception:
                    continue
                raw = cols[11].strip()
                c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c):
                    continue
                if conf >= 86.0 and w_px >= 20 and (
                    re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c)
                    or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c)
                    or c.upper() in KNOWN_2CHAR_BADGES
                ):
                    return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c):
                    aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2:
                        return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1:
                    return True
    except Exception:
        pass
    return False


def _vision_guard_video_grid(
    frames: list[Path],
    allow_humans: bool,
    allow_animals: bool,
    expected_scene: str,
    narration_ar: str,
    mood: str = "",
    require_gemini: bool = False,
) -> tuple[bool, str]:
    global _LAST_VISION_TS
    if not frames:
        return False, "no_frames"
    if len(frames) == 1:
        return _vision_guard_check(frames[0], allow_humans, allow_animals, expected_scene, narration_ar, require_gemini=require_gemini)

    try:
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        for i, p in enumerate(frames[:4]):
            with Image.open(p) as im:
                rgb = ImageOps.exif_transpose(im).convert("RGB").resize((270, 480), Image.Resampling.BILINEAR)
                grid.paste(rgb, ((i % 2) * 270, (i // 2) * 480))
        buf = io.BytesIO()
        grid.save(buf, format="JPEG", quality=82)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as e:
        return False, f"grid_fail: {e}"

    human_rule = (
        "Only modest pre-modern men are allowed if fitting the historical narration; ZERO women, angels, prophets, or modern clothing."
        if allow_humans
        else "ZERO humans, faces, hands, silhouettes, women, or angels allowed in ANY panel."
    )
    animal_rule = (
        "Only real natural animals belonging strictly to the story are allowed."
        if allow_animals
        else "ZERO animals or creatures allowed."
    )

    if CINEMA_AVATAR_MODE:
        guard_prompt = f"""Inspect ALL 4 panels of this Avatar-inspired ethereal nature video clip for an Islamic reflection channel.
Scene planned: "{expected_scene[:240]}"

Check strictly:
1. ISLAMIC SHARIA COMPLIANCE: {human_rule} {animal_rule} Zero religious idols/crosses, zero angels/wings/halos, zero burned text/watermarks.
2. VISUAL BEAUTY & COHERENCE: Lush glowing bioluminescent waterfalls, misty emerald forests, fireflies, aurora lakes, and cinematic light are ALLOWED and desired! Reject ONLY modern cars/cities/buildings, distorted glitch artifacts, or solid pitch-black darkness.

Return ONLY JSON:
{{
  "sharia_compliant": true,
  "historically_and_physically_faithful": true,
  "reason": "short note"
}}"""
    else:
        guard_prompt = f"""Inspect ALL 4 panels of this Islamic documentary video clip.
Scene planned from Tafsir & narration: "{expected_scene[:240]}"
Arabic context: "{narration_ar[:200]}"

Check strictly on TWO principles:
1. ISLAMIC SHARIA COMPLIANCE: {human_rule} {animal_rule} Zero religious idols/crosses, zero magic/wings/halos, zero burned text/watermarks.
2. DEEP HISTORICAL & PHYSICAL COHERENCE: Every visible element across ALL 4 panels must genuinely belong to this exact pre-modern Quranic/historical setting and match the intended scene faithfully. Reject ANY modern or anachronistic object (vehicles, toys, aircraft, modern structures/roads, plastic items) or hallucinated/morphing artifacts.

Return ONLY JSON:
{{
  "sharia_compliant": true,
  "historically_and_physically_faithful": true,
  "reason": "short note"
}}"""

    with _VISION_LOCK:
        gap = 0.7 - (time.time() - _LAST_VISION_TS)
        if gap > 0:
            time.sleep(gap)
        res = _call_gemini_json(
            [
                {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                {"text": guard_prompt},
            ],
            timeout=28,
            max_tokens=256,
        )
        _LAST_VISION_TS = time.time()

    if res:
        if not res.get("sharia_compliant", True) or not res.get("historically_and_physically_faithful", True):
            return False, str(res.get("reason", "vision_guard_rejected"))
        return True, "ok"

    if require_gemini:
        return False, "unverified_stock_rejected"
    if (not allow_humans) and _frames_have_human(frames):
        return False, "local_cv_detected_human"
    if _frames_have_burned_text(frames):
        return False, "local_ocr_detected_text"
    return True, "local_checked"


def _pull_from_bank_by_origins(
    shot: dict,
    target_origins: tuple[str, ...],
    out_mp4: Path,
) -> tuple[Path | None, str]:
    if telegram_bank is None or os.getenv("SKIP_TELEGRAM_BANK", "0") == "1":
        return None, ""

    bank_state = _sync_bank_once()
    b_clips = bank_state.get("clips") or {}
    if not b_clips:
        return None, ""

    mood = shot.get("mood", "ancient_civilization")
    narration_ar = str(shot.get("narration_ar", ""))
    allow_humans = bool(shot.get("allow_humans", False))
    allow_animals = bool(shot.get("allow_animals", False))
    expected_scene = str(shot.get("prompt_en", ""))

    cand_tags: list[str] = []
    for bt in (shot.get("bank_tags") or []):
        if bt in b_clips and bt not in cand_tags:
            cand_tags.append(bt)
    if shot.get("draw_tag") and shot["draw_tag"] in b_clips and shot["draw_tag"] not in cand_tags:
        cand_tags.append(shot["draw_tag"])

    if CINEMA_AVATAR_MODE and mood != "wrath_torment":
        avatar_tags = [t for t in b_clips if str(t).startswith("islamic_avatar_") and t not in cand_tags]
        random.shuffle(avatar_tags)
        cand_tags.extend(avatar_tags)

    for tg in cand_tags:
        chosen = None
        org = ""
        fid = ""
        with _BANK_LOCK:
            if tg in _RUNTIME_STATE["run_used_tags"] or tg not in b_clips:
                continue
            entries = b_clips[tg] if isinstance(b_clips[tg], list) else [b_clips[tg]]
            used_fids = _RUNTIME_STATE["run_used_fids"]
            matching = []
            for e in entries:
                if not isinstance(e, dict) or not e.get("file_id"):
                    continue
                e_org = telegram_bank.infer_entry_origin(e, tg)
                if e_org in target_origins and e["file_id"] not in used_fids:
                    matching.append((e, e_org))
            if not matching:
                continue
            random.shuffle(matching)
            chosen, org = matching[0]
            fid = chosen["file_id"]
            # حجز الوسم والبصمة ذرياً فوراً لمنع تكراره من الـ 3 ثريدات المتوازية
            _RUNTIME_STATE["run_used_tags"].add(tg)
            _RUNTIME_STATE["run_used_fids"].add(fid)

        tmp_dl = out_mp4.with_suffix(f".bk_{org}.mp4")
        if telegram_bank.download_file_id(fid, tmp_dl) and tmp_dl.exists() and tmp_dl.stat().st_size > 15000:
            if org == "manual":
                shutil.move(str(tmp_dl), str(out_mp4))
                print(f"   🖐️✅ [المخزن — يدوي] #{tg}", flush=True)
                return out_mp4, f"manual:{tg}"

            if not _verify_video_motion(tmp_dl):
                tmp_dl.unlink(missing_ok=True)
                with _BANK_LOCK:
                    _RUNTIME_STATE["run_used_tags"].discard(tg)
                continue

            frames = _extract_video_frames(tmp_dl, max_frames=4)
            bad = False
            if frames:
                if _frames_have_burned_text(frames) or ((not allow_humans) and _frames_have_human(frames)):
                    bad = True
                else:
                    ok_v, reason = _vision_guard_video_grid(
                        frames,
                        allow_humans=allow_humans,
                        allow_animals=allow_animals,
                        expected_scene=expected_scene,
                        narration_ar=narration_ar,
                        mood=mood,
                        require_gemini=(org == "stock"),
                    )
                    if not ok_v:
                        bad = True
                        print(f"   👁️🚫 رُفضت شريحة المخزن ({org}:#{tg}): {reason}", flush=True)
                shutil.rmtree(frames[0].parent, ignore_errors=True)
            if bad:
                tmp_dl.unlink(missing_ok=True)
                with _BANK_LOCK:
                    _RUNTIME_STATE["run_used_tags"].discard(tg)
                continue
            shutil.move(str(tmp_dl), str(out_mp4))
            lbl = "رسومات سابقة بالمخزن" if org == "ai_drawn" else "مخزن مستورد"
            print(f"   {'🎨✅' if org == 'ai_drawn' else '🎞️✅'} [{lbl}] #{tg}", flush=True)
            return out_mp4, f"{org}:{tg}"
        tmp_dl.unlink(missing_ok=True)
        with _BANK_LOCK:
            _RUNTIME_STATE["run_used_tags"].discard(tg)
    return None, ""


def _store_clip_to_bank(
    clip_mp4: Path,
    tag: str,
    origin: str,
    sfx_profile: str,
    source: str,
    stock_id: str = "",
    keywords_ar: str = "",
    prompt_en: str = "",
):
    if telegram_bank is None or os.getenv("SKIP_TELEGRAM_BANK", "0") == "1":
        return
    if not os.getenv("TELEGRAM_BOT_TOKEN") or not (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID")):
        return
    if not clip_mp4.exists() or clip_mp4.stat().st_size < 15000:
        return
    clean_tag = re.sub(r"[^a-z0-9_]", "_", (tag or "").lower()).strip("_") or f"story_clip_{int(time.time())}"
    with _BANK_LOCK:
        try:
            dur = round(_get_vid_dur(clip_mp4) or 8.0, 1)
            rec = telegram_bank.upload_clip_to_bank(
                clip_mp4,
                tag=clean_tag,
                scope="islamic" if origin == "ai_drawn" else "shared",
                kind="world",
                duration=dur,
                source=source,
                save_state=True,
                replace=False,
                stock_id=stock_id,
                audio_profile=sfx_profile or "none",
                origin=origin,
                keywords_ar=keywords_ar[:200] if keywords_ar else "",
                prompt_en=prompt_en[:260] if prompt_en else "",
            )
            if rec and rec.get("file_id"):
                _RUNTIME_STATE["run_used_fids"].add(rec["file_id"])
                _RUNTIME_STATE["run_used_tags"].add(clean_tag)
                _RUNTIME_STATE["bank_state"] = telegram_bank.load_bank_state()
        except Exception as e:
            print(f"   ⚠️ تعذر حفظ #{clean_tag} بالمخزن: {str(e)[:80]}", flush=True)


def _target_shots_for_duration(c_dur: float, is_quran: bool) -> int:
    if c_dur <= 18.0:
        return 1
    if c_dur <= 32.0:
        return 2
    return 3


def _normalize_shot_durations(shots: list[dict], total_dur: float, raw_text: str = "") -> list[dict]:
    if not shots:
        return shots
    n = len(shots)

    has_audio_ts = (n > 1 and all(isinstance(s.get("_audio_dur"), (int, float)) and s["_audio_dur"] > 0.5 for s in shots))
    if has_audio_ts:
        raw_durs = [float(s["_audio_dur"]) for s in shots]
    elif raw_text and n > 1 and any(s.get("anchor_phrase") for s in shots[1:]):
        fracs = [0.0]
        min_step = 0.16 if n >= 3 else 0.25
        for i in range(1, n):
            f = _find_anchor_pos(raw_text, str(shots[i].get("anchor_phrase") or ""))
            if f <= 0:
                f = i / n
            fracs.append(max(fracs[-1] + min_step, min(1.0 - min_step * (n - i), f)))
        fracs.append(1.0)
        raw_durs = [max(4.0, total_dur * (fracs[i + 1] - fracs[i])) for i in range(n)]
    else:
        raw_durs = [max(4.0, float(s.get("duration") or (total_dur / n))) for s in shots]

    ratio = total_dur / max(0.1, sum(raw_durs))
    scaled = [max(1.0, round(d * ratio, 3)) for d in raw_durs]
    if n > 1:
        diff = round(total_dur - sum(scaled[:-1]), 3)
        if diff >= 1.0:
            scaled[-1] = diff
        else:
            factor = total_dur / sum(scaled)
            scaled = [round(d * factor, 3) for d in scaled]
            scaled[-1] = round(total_dur - sum(scaled[:-1]), 3)
    else:
        scaled[0] = round(total_dur, 3)

    for s, d in zip(shots, scaled):
        s["duration"] = max(0.8, d)
    return shots


def _fallback_shots_for_chunk(
    c_text: str,
    c_dur: float,
    stype: str,
    seg_idx: int = 0,
    c_idx: int = 0,
    story_id: str = "",
    seg_context: str = "",
) -> list[dict]:
    is_quran = (stype == "quran")
    allow_h = _allows_ordinary_humans(c_text, stype, story_id)
    allow_anim = (not is_quran) and _detect_allowed_animals(c_text)
    n_shots = _target_shots_for_duration(c_dur, is_quran)

    if CINEMA_AVATAR_MODE:
        mood = "serenity_quran"
        norm = _norm_ar(c_text)
        if any(w in norm for w in ("عذاب", "جهنم", "نار", "سعير", "عقاب", "كافرين")):
            mood = "wrath_torment"
        elif any(w in norm for w in ("سماء", "نجوم", "قمر", "ليل", "شمس", "عرش")):
            mood = "cosmic_awe"

        shot_types = ("wide", "medium", "closeup")
        shots = []
        for i in range(n_shots):
            st = shot_types[i % len(shot_types)]
            av_p, av_q = AVATAR_FALLBACK_SCENES[(seg_idx + c_idx + i) % len(AVATAR_FALLBACK_SCENES)]
            if mood == "wrath_torment":
                av_p = "volcanic obsidian canyon with glowing fiery magma rivers and dark embers under dramatic rim lighting"
                av_q = "volcano lava night"
            shots.append({
                "sub_idx": i,
                "duration": round(c_dur / n_shots, 3),
                "anchor_phrase": "",
                "shot_type": st,
                "camera_move": CAMERA_MOVES[(i + seg_idx + c_idx) % len(CAMERA_MOVES)],
                "mood": mood,
                "sfx_type": "none",
                "particles": "gold_motes",
                "bank_tags": [],
                "draw_tag": f"islamic_avatar_{re.sub(r'[^a-z0-9_]', '_', story_id)[:12]}_s{seg_idx}_c{c_idx}_{i}",
                "keywords_ar": (c_text or "")[:60],
                "allow_humans": False,
                "allow_animals": False,
                "is_hero_climax": (i == 0),
                "narration_ar": (c_text or "")[:220],
                "prompt_en": f"{st} cinematic scene, {av_p}",
                "motion_en": "slow serene forward camera glide, gentle water and mist flow, drifting glowing light motes",
                "fallback_query": av_q,
            })
        return _normalize_shot_durations(shots, c_dur, c_text)

    env_desc = seg_context.strip() if seg_context.strip() else "authentic barren ancient Middle Eastern sandstone valley bathed in warm directional golden daylight, uninhabited"
    mood = "serenity_quran" if is_quran else "ancient_civilization"
    if "lava" in env_desc.lower() or "fire" in env_desc.lower() or "smoke" in env_desc.lower():
        mood = "wrath_torment"
    elif "storm" in env_desc.lower() or "flood" in env_desc.lower() or "ocean" in env_desc.lower():
        mood = "storm_trial"
    elif "night" in env_desc.lower() or "stars" in env_desc.lower() or "milky way" in env_desc.lower():
        mood = "cosmic_awe"

    shot_types = ("wide", "medium", "closeup")
    shots = []
    for i in range(n_shots):
        st = shot_types[i % len(shot_types)]
        shots.append({
            "sub_idx": i,
            "duration": round(c_dur / n_shots, 3),
            "anchor_phrase": "",
            "shot_type": st,
            "camera_move": "dolly_in" if st == "closeup" else ("dolly_out" if st == "wide" else CAMERA_MOVES[(i + seg_idx + c_idx) % len(CAMERA_MOVES)]),
            "mood": mood,
            "sfx_type": _infer_matching_sfx(c_text, MOOD_PALETTES[mood]["default_sfx"], mood, env_desc),
            "bank_tags": [],
            "draw_tag": f"story_{re.sub(r'[^a-z0-9_]', '_', story_id)[:12]}_s{seg_idx}_c{c_idx}_{i}",
            "keywords_ar": (c_text or "")[:60],
            "allow_humans": allow_h,
            "allow_animals": allow_anim,
            "is_hero_climax": (i == 0),
            "narration_ar": (c_text or "")[:220],
            "prompt_en": f"{st} cinematic documentary photograph, {env_desc}",
            "motion_en": "slow steady documentary camera glide across the physical terrain, keeping all structures stable without morphing",
            "fallback_query": "desert canyon sunlight",
        })
    return _normalize_shot_durations(shots, c_dur, c_text)


def _clean_shot_metadata(shot: dict, c_text: str, stype: str, seg_idx: int = 0, c_idx: int = 0, story_id: str = "") -> dict:
    is_quran = (stype == "quran")
    allow_h = _allows_ordinary_humans(c_text, stype, story_id)
    allow_anim = (not is_quran) and (not CINEMA_AVATAR_MODE) and _detect_allowed_animals(c_text)

    shot["allow_humans"] = allow_h and bool(shot.get("allow_humans", allow_h))
    shot["allow_animals"] = allow_anim
    shot["narration_ar"] = (c_text or "")[:240]

    prompt = re.sub(r"[^\x20-\x7E]", " ", str(shot.get("prompt_en", ""))).strip()
    if len(prompt) < 15:
        if CINEMA_AVATAR_MODE:
            prompt = "wide cinematic scene of a lush glowing emerald waterfall and misty enchanted forest with drifting fireflies"
        else:
            prompt = "wide cinematic documentary shot of an authentic ancient Middle Eastern desert mountain valley in golden sunlight"
    shot["prompt_en"] = re.sub(r"\s+", " ", prompt).strip()

    motion = re.sub(r"[^\x20-\x7E]", " ", str(shot.get("motion_en", ""))).strip()
    if len(motion) < 10:
        motion = "steady gentle camera drift over the exact existing landscape, keeping all solid elements stable without adding new objects"
    shot["motion_en"] = re.sub(r"\s+", " ", motion).strip()

    if shot.get("mood") not in MOOD_PALETTES:
        shot["mood"] = "serenity_quran" if (is_quran or CINEMA_AVATAR_MODE) else "ancient_civilization"
    if shot.get("camera_move") not in CAMERA_MOVES:
        shot["camera_move"] = random.choice(CAMERA_MOVES)
    shot["particles"] = "gold_motes" if CINEMA_AVATAR_MODE else "none"
    shot["sfx_type"] = _infer_matching_sfx(c_text, str(shot.get("sfx_type") or ""), shot["mood"], shot["prompt_en"])
    if stype in ("cta", "outro", "hadith", "fiqh", "adhkar", "dua") or CINEMA_AVATAR_MODE:
        shot["sfx_type"] = "none"
    if not shot.get("draw_tag"):
        prefix = "islamic_avatar" if CINEMA_AVATAR_MODE else "story"
        shot["draw_tag"] = f"{prefix}_{re.sub(r'[^a-z0-9_]', '_', story_id)[:12]}_s{seg_idx}_c{c_idx}_{shot.get('sub_idx', 0)}"
    shot["bank_tags"] = [str(t).strip() for t in (shot.get("bank_tags") or []) if str(t).strip()]
    return shot


def _measure_spoken_anchors_with_gemini(
    audio_path: str,
    chunk_start: float,
    c_dur: float,
    shots: list[dict],
    work_dir: Path,
    cache_key: str,
) -> list[float] | None:
    if len(shots) <= 1 or c_dur < 3.0 or not os.path.exists(audio_path):
        return None
    anchors = [str(s.get("anchor_phrase") or "").strip() for s in shots[1:]]
    if not any(anchors):
        return None

    ts_cache = _cache_root() / f"aud_sync_{cache_key}.json"
    if ts_cache.exists():
        try:
            saved = json.loads(ts_cache.read_text(encoding="utf-8"))
            if isinstance(saved, list) and len(saved) == len(shots):
                return [float(x) for x in saved]
        except Exception:
            pass

    slice_mp3 = work_dir / f"sync_{cache_key}.mp3"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{max(0.0, chunk_start):.3f}", "-t", f"{c_dur:.3f}",
                "-i", str(audio_path), "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "48k", str(slice_mp3),
            ],
            check=True, capture_output=True, timeout=20,
        )
        if not slice_mp3.exists() or slice_mp3.stat().st_size < 1500:
            return None

        b64 = base64.b64encode(slice_mp3.read_bytes()).decode("ascii")
        anchors_desc = "\n".join(f"[{i+1}] \"{a}\"" for i, a in enumerate(anchors))
        prompt = (
            f"Listen carefully to this {c_dur:.2f}-second Arabic speech/Quran recitation clip.\n"
            f"Identify the EXACT timestamp in seconds (from 0.00 to {c_dur:.2f}) when the speaker BEGINS pronouncing each anchor phrase:\n"
            f"{anchors_desc}\n"
            f"Rules: timestamps must be strictly increasing, each between 2.0 and {max(2.5, c_dur - 2.0):.2f}.\n"
            'Return ONLY JSON: {"starts_sec": [8.4]}'
        )
        res = _call_gemini_json(
            [{"inline_data": {"mime_type": "audio/mpeg", "data": b64}}, {"text": prompt}],
            timeout=25,
            max_tokens=256,
        )
        starts = (res or {}).get("starts_sec")
        if isinstance(starts, list) and len(starts) == len(anchors):
            pts = [0.0]
            for st in starts:
                v = float(st)
                if v <= pts[-1] + 1.5 or v >= (c_dur - 1.5):
                    return None
                pts.append(v)
            pts.append(c_dur)
            durs = [round(pts[i + 1] - pts[i], 3) for i in range(len(shots))]
            try:
                ts_cache.write_text(json.dumps(durs), encoding="utf-8")
            except Exception:
                pass
            return durs
    except Exception:
        pass
    finally:
        slice_mp3.unlink(missing_ok=True)
    return None


def _deep_understand_episode(ep_title: str, story_id: str, meta: dict, segments: list[dict], tafsir_by_seg: dict[int, str]) -> dict:
    full_script = []
    for s_idx, seg in enumerate(segments):
        stype = seg.get("type", "narration")
        joined = " ".join((c.get("_plain_ar") or c.get("text") or "").strip() for c in seg.get("chunks", []))
        if not joined:
            continue
        entry = {"seg_idx": s_idx, "type": stype, "text": joined}
        if s_idx in tafsir_by_seg and tafsir_by_seg[s_idx]:
            entry["tafsir"] = tafsir_by_seg[s_idx]
        full_script.append(entry)

    if not full_script:
        return {}

    extra_ctx = " | ".join(f"{k}: {meta[k]}" for k in ("series", "era", "lesson", "moral", "summary") if meta.get(k))
    if CINEMA_AVATAR_MODE:
        prompt = f"""أنت مخرج فني لقناة ("ملاك المعرفة"). نريد إخراج مشاهد طبيعية سحرية واقعية وهادئة ومريحة نفسياً بأسلوب أفلام Avatar (غابات خضراء متوهجة، شلالات زمردية، ضباب ناعم، أشعة شمس ذهبية، بحيرات تعكس الشفق القطبي والنجوم، يراعات متطايرة) تلائم روحانية كل فقرة.
عنوان الحلقة: "{ep_title}" | معرف القصة: "{story_id}"
النص:
{json.dumps(full_script, ensure_ascii=False)}

قواعد صارمة: ممنوع وجود بشر أو نساء أو ملائكة أو أصنام أو مدن حديثة. صِف الطبيعة الخيالية الواقعية المريحة للنفس فقط (أو براكين/صخور حارقة في آيات العذاب فقط).
أعد JSON فقط:
{{
  "story_comprehension_ar": "الجو البصري العام للحلقة",
  "visual_world_rules_en": "Avatar-inspired photorealistic luminous nature aesthetic, lush glowing waterfalls, misty forests, aurora lakes, fireflies, zero humans",
  "segment_visual_direction": {{"0": "vivid English visual description of lush glowing natural scenery", "1": "..."}}
}}"""
    else:
        prompt = f"""أنت عالم تفسير سلفي ومخرج أفلام وثائقية تاريخية لقناة ("ملاك المعرفة").
اقرأ هذه الحلقة كاملة من البداية للنهاية (السرد والآيات والتفسير الكامل) وفكّر بعمق لتحديد القصة والمكان الحقيقي والزمن والبيئة الفيزيائية بدقة تامة.
عنوان الحلقة: "{ep_title}" | معرف القصة: "{story_id}"
{f"معلومات القصة: {extra_ctx}" if extra_ctx else ""}

النص الكامل للحلقة وتفاسيرها:
{json.dumps(full_script, ensure_ascii=False)}

قواعد حاسمة لمنع الهلوسة البصرية:
- **قاعدة عدسة الكاميرا:** أي توجيه بصري تكتبه بالإنجليزية (`segment_visual_direction`) يجب أن يصف **فقط أشياء مادية ملموسة تلتقطها عدسة كاميرا حقيقية** (صخور، رمل، أمواج، خشب، بلاط حجري، ضوء شمس، دخان، إلخ). **ممنوع تماماً** كتابة أي كلمات معنوية أو غيبية مثل (`miracle, wrath, divine, holy, sacred, curse, doom, spiritual, magic, soul, evil`).
- **الضوابط الشرعية:** ممنوع مطلقاً تجسيد الذات الإلهية، الملائكة، الأنبياء، الصحابة، أهل الجنة، والنساء عموماً.
- **الاتصال الجغرافي:** حتى الجمل الوعظية أو المجردة تُصوَّر داخل نفس المكان الجغرافي والتاريخي للحدث بزاوية بصرية هادئة.

أعد JSON فقط:
{{
  "story_comprehension_ar": "فهم عميق ومفصل لقصة الحلقة وأحداثها ومكانها الحقيقي",
  "visual_world_rules_en": "concrete English physical description of era, geography, climate, and strictly excluded anachronisms",
  "segment_visual_direction": {{"0": "concrete camera-visible physical description in English", "1": "..."}}
}}"""
    res = _call_gemini_json([{"text": prompt}], timeout=55, max_tokens=4096, think=True)
    if isinstance(res, dict) and res.get("story_comprehension_ar"):
        print(f"🧠 الفهم العميق للحلقة: {str(res['story_comprehension_ar'])[:140]}", flush=True)
        return res
    return {}


def plan_episode_shots(meta: dict, audio_path: str | None = None) -> dict:
    ep_title = meta.get("title", "")
    story_id = str(meta.get("story_id", ""))
    segments = meta.get("segments", [])

    _sync_bank_once()
    bank_catalog_lines = _get_bank_drawn_catalog_summary()

    sig_parts = [f"{s.get('type')}:{len(s.get('chunks', []))}" for s in segments]
    mode_tag = "av_" if CINEMA_AVATAR_MODE else "v19_1_deep_"
    plan_key = hashlib.md5(f"{mode_tag}{story_id}:{ep_title}:{'|'.join(sig_parts)}".encode("utf-8")).hexdigest()[:10]
    shared_plan_file = _cache_root() / f"cinema_plan_{plan_key}.json"

    cached_chunks_plan: dict[str, dict] = {}
    deep_understanding: dict = {}

    if _share_enabled() and shared_plan_file.exists():
        try:
            saved = json.loads(shared_plan_file.read_text(encoding="utf-8"))
            cached_chunks_plan = saved.get("chunks", {})
            deep_understanding = saved.get("deep_understanding", {})
        except Exception:
            cached_chunks_plan = {}

    pending_items = []
    tafsir_by_seg: dict[int, str] = {}

    for seg_idx, seg in enumerate(segments):
        stype = seg.get("type", "narration")
        seg_tafsirs = []
        for c_idx, chunk in enumerate(seg.get("chunks", [])):
            c_dur = float(chunk.get("duration", 0))
            if c_dur <= 0:
                continue
            tafsir_ctx = {}
            if stype == "quran":
                surah = int(chunk.get("surah") or seg.get("surah") or 0)
                a_list = [int(x) for x in (chunk.get("ayah_numbers") or []) if str(x).isdigit()]
                if not a_list and chunk.get("ayah"):
                    a_list = [int(chunk["ayah"])]
                if surah and a_list:
                    tafsir_ctx = _fetch_ayah_tafsirs_and_context(surah, a_list)
                    parts_t = [
                        tafsir_ctx.get("tafsir_saadi", "")[:350],
                        tafsir_ctx.get("tafsir_muyassar", "")[:250],
                        tafsir_ctx.get("tafsir_ibn_kathir", "")[:300],
                    ]
                    merged_t = " / ".join(p for p in parts_t if p)
                    if merged_t:
                        seg_tafsirs.append(merged_t)

            ckey = f"{seg_idx}_{c_idx}"
            if ckey in cached_chunks_plan:
                continue
            c_text = (chunk.get("_plain_ar") or chunk.get("text") or "").strip()
            allow_h = _allows_ordinary_humans(c_text, stype, story_id)
            allow_anim = (stype != "quran") and (not CINEMA_AVATAR_MODE) and _detect_allowed_animals(c_text)

            pending_items.append({
                "key": ckey,
                "seg_idx": seg_idx,
                "c_idx": c_idx,
                "type": stype,
                "duration": round(c_dur, 3),
                "n_shots": _target_shots_for_duration(c_dur, stype == "quran"),
                "allow_ordinary_men": allow_h,
                "allow_animals": allow_anim,
                "text": c_text[:600],
                **({"tafsir_and_context": tafsir_ctx} if tafsir_ctx else {}),
            })
        if seg_tafsirs:
            tafsir_by_seg[seg_idx] = " | ".join(seg_tafsirs)[:1200]

    if pending_items:
        if not deep_understanding:
            deep_understanding = _deep_understand_episode(ep_title, story_id, meta, segments, tafsir_by_seg)
        print(f"🎬 المخرج السينمائي: توجيه {len(pending_items)} شريحة...", flush=True)

    bank_catalog_txt = "\n".join(bank_catalog_lines) or "(لا توجد رسومات سابقة حالياً)"
    story_comp = str(deep_understanding.get("story_comprehension_ar") or "")
    world_rules = str(deep_understanding.get("visual_world_rules_en") or "")
    seg_directions = deep_understanding.get("segment_visual_direction") or {}

    used_bank_tags_in_plan: list[str] = []
    used_scenes_in_plan: list[str] = []
    for existing_ck in cached_chunks_plan.values():
        for sh in (existing_ck.get("shots") or []):
            for bt in (sh.get("bank_tags") or []):
                if bt not in used_bank_tags_in_plan:
                    used_bank_tags_in_plan.append(bt)
            if sh.get("prompt_en"):
                used_scenes_in_plan.append(str(sh["prompt_en"])[:95])

    batches = [pending_items[i:i + 4] for i in range(0, len(pending_items), 4)]
    for batch in batches:
        for it in batch:
            sd = seg_directions.get(str(it["seg_idx"]))
            if sd:
                it["story_segment_direction"] = sd

        batch_desc = json.dumps(batch, ensure_ascii=False, indent=2)
        used_tags_txt = ", ".join(used_bank_tags_in_plan[-40:]) or "لا يوجد بعد"
        used_scenes_txt = " | ".join(used_scenes_in_plan[-10:]) or "لا يوجد بعد"

        if CINEMA_AVATAR_MODE:
            prompt = f"""أنت مخرج فني لقناة ("ملاك المعرفة"). حوّل كل فقرة إلى مشاهد طبيعية سحرية واقعية ومريحة نفسياً بأسلوب أفلام Avatar (غابات مضيئة، شلالات زمردية متوهجة، بحيرات شفق، يراعات ذهبية، ضباب مضاء بأشعة الشمس).
الفهم العام: "{story_comp}"
مخزون البنك المتاح (اختر من `islamic_avatar_*` أو غيره في `bank_tags` إن طابق المشهد ولم يتكرر):
{bank_catalog_txt}
🚫 ممنوع تكرار: [{used_tags_txt}] | [{used_scenes_txt}]
قواعد: صفر بشر/نساء/ملائكة/أصنام. `fallback_query` يجب أن يكون استعلام فيديو Pexels/Pixabay من كلمتين إلى ثلاث مثل `waterfall forest` أو `forest stream` أو `aurora lake`.

المدخلات:
{batch_desc}

أعد JSON فقط:
{{
  "chunks": {{
    "0_0": {{
      "shots": [
        {{
          "anchor_phrase": "",
          "shot_type": "wide|medium|closeup",
          "camera_move": "dolly_in|dolly_out|truck_left|truck_right|tilt_up",
          "mood": "serenity_quran|sacred_heritage|cosmic_awe|storm_trial|wrath_torment",
          "sfx_type": "none",
          "bank_tags": [],
          "draw_tag": "islamic_avatar_descriptive_scene",
          "keywords_ar": "وصف عربي للطبيعة السحرية",
          "allow_humans": false,
          "is_hero_climax": true,
          "duration": 10.0,
          "prompt_en": "lush photorealistic Avatar-style glowing natural scene...",
          "motion_en": "serene camera glide, gentle water/mist flow and drifting luminous light motes",
          "fallback_query": "waterfall forest"
        }}
      ]
    }}
  }}
}}"""
        else:
            prompt = f"""أنت عالم تفسير سلفي ومخرج أفلام وثائقية لقناة ("ملاك المعرفة").
الفهم العميق الكامل للحلقة: "{story_comp}"
قواعد البيئة المادية والتاريخية للحلقة: "{world_rules}"

مخزون المقاطع المرسومة مسبقاً (اختر منه في `bank_tags` **فقط** إذا طابق المشهد الحقيقي بنسبة 100% ولم يُستخدم في هذه الحلقة):
{bank_catalog_txt}

🚫 ممنوع تكرار أي وسم أو مشهد من المشاهد السابقة في نفس الحلقة:
- الوسوم المستخدمة: [{used_tags_txt}]
- المشاهد السابقة: [{used_scenes_txt}]

قواعد الإخراج ومنع الهلوسة البصرية:
1. **الضوابط الشرعية القطعية:** ممنوع مطلقاً تجسيد الذات الإلهية، الملائكة، الأنبياء والرسل، الصحابة وأمهات المؤمنين، أهل الجنة، والنساء عموماً. عندما `allow_ordinary_men=false`: صفر بشر/وجوه/أجنحة. عندما `allow_ordinary_men=true`: رجال تاريخيون عاديون بلباس قديم محتشم فقط.
2. **قاعدة عدسة الكاميرا:** اكتب في `prompt_en` **فقط أشياء مادية ملموسة تلتقطها عدسة كاميرا وثائقية** (تضاريس، مواد، إضاءة، طقس، ماء، نار، صخور). ممنوع وضع كلمات معنوية/غيبية مثل (`miracle`, `wrath`, `divine`, `holy`, `sacred`, `curse`, `doom`, `magic`, `spiritual`, `heavenly`).
3. **وصف حركة مخصص (`motion_en`):** اكتب في `motion_en` حركة العناصر المادية الموجودة **بالفعل** داخل `prompt_en` للأمام فقط (بدون اختراع عناصر جديدة).
4. **وسم وصفي مفصل (`draw_tag`):** اكتب اسماً إنجليزياً وصفياً واضحاً بالشرطة السفلية يصف موضوع الرسمة ومكانها وتوقيتها بدقة.
5. **المؤثر الصوتي (`sfx_type`):** اختر ما يناسب المشهد بدقة.

المدخلات:
{batch_desc}

أعد JSON فقط:
{{
  "chunks": {{
    "0_0": {{
      "shots": [
        {{
          "anchor_phrase": "",
          "shot_type": "wide|medium|closeup",
          "camera_move": "dolly_in|dolly_out|truck_left|truck_right|tilt_up",
          "mood": "cosmic_awe|ancient_civilization|storm_trial|serenity_quran|sacred_heritage|wrath_torment",
          "sfx_type": "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none",
          "bank_tags": [],
          "draw_tag": "islamic_descriptive_scene_tag_name",
          "keywords_ar": "وصف عربي واضح ومفصل للرسمة",
          "allow_humans": false,
          "is_hero_climax": true,
          "duration": 10.0,
          "prompt_en": "concrete camera-visible documentary description faithful to Tafsir and episode geography...",
          "motion_en": "concrete forward physical motion of ONLY the elements present in prompt_en, keeping solid structures stable",
          "fallback_query": "desert canyon sunlight"
        }}
      ]
    }}
  }}
}}"""
        res = _call_gemini_json([{"text": prompt}], timeout=55, max_tokens=6144, think=True)
        if res and isinstance(res.get("chunks"), dict):
            for item in batch:
                ck = item["key"]
                ck_obj = res["chunks"].get(ck)
                planned_list = ck_obj.get("shots") if isinstance(ck_obj, dict) else (ck_obj if isinstance(ck_obj, list) else None)
                if isinstance(planned_list, list) and planned_list:
                    cleaned_list = []
                    for s_i, sh in enumerate(planned_list[:item["n_shots"]]):
                        if not isinstance(sh, dict):
                            continue
                        sh["sub_idx"] = s_i
                        sh["bank_tags"] = [str(b).strip() for b in (sh.get("bank_tags") or []) if str(b).strip() and str(b).strip() not in used_bank_tags_in_plan]
                        cleaned_sh = _clean_shot_metadata(sh, item["text"], item["type"], item["seg_idx"], item["c_idx"], story_id)
                        for bt in cleaned_sh["bank_tags"]:
                            if bt not in used_bank_tags_in_plan:
                                used_bank_tags_in_plan.append(bt)
                        used_scenes_in_plan.append(cleaned_sh["prompt_en"][:95])
                        cleaned_list.append(cleaned_sh)
                    if cleaned_list:
                        cached_chunks_plan[ck] = {
                            "shots": _normalize_shot_durations(cleaned_list, item["duration"], item["text"]),
                        }
                        continue
                fb_s = _fallback_shots_for_chunk(
                    item["text"], item["duration"], item["type"], item["seg_idx"], item["c_idx"], story_id,
                    seg_context=str(seg_directions.get(str(item["seg_idx"])) or world_rules),
                )
                cached_chunks_plan[ck] = {"shots": fb_s}
        else:
            for item in batch:
                fb_s = _fallback_shots_for_chunk(
                    item["text"], item["duration"], item["type"], item["seg_idx"], item["c_idx"], story_id,
                    seg_context=str(seg_directions.get(str(item["seg_idx"])) or world_rules),
                )
                cached_chunks_plan[item["key"]] = {"shots": fb_s}

    final_chunks: dict[str, list[dict]] = {}
    audio_cursor = 0.0
    sync_work = Path(tempfile.mkdtemp(prefix="aud_sync_")) if audio_path else None
    aud_sig = hashlib.md5(f"{Path(audio_path).name}:{_get_vid_dur(Path(audio_path)):.2f}".encode()).hexdigest()[:8] if audio_path and os.path.exists(audio_path) else "noaud"

    try:
        for seg_idx, seg in enumerate(segments):
            stype = seg.get("type", "narration")
            for c_idx, chunk in enumerate(seg.get("chunks", [])):
                c_dur = float(chunk.get("duration", 0))
                if c_dur <= 0:
                    continue
                ck = f"{seg_idx}_{c_idx}"
                c_text = chunk.get("_plain_ar") or chunk.get("text", "")
                base_entry = cached_chunks_plan.get(ck)
                if base_entry and base_entry.get("shots"):
                    shots_copy = [_clean_shot_metadata(dict(s), c_text, stype, seg_idx, c_idx, story_id) for s in base_entry["shots"]]
                else:
                    shots_copy = _fallback_shots_for_chunk(
                        c_text, c_dur, stype, seg_idx, c_idx, story_id,
                        seg_context=str(seg_directions.get(str(seg_idx)) or world_rules),
                    )

                if audio_path and sync_work and len(shots_copy) > 1:
                    ts_durs = _measure_spoken_anchors_with_gemini(
                        audio_path, audio_cursor, c_dur, shots_copy, sync_work, f"{plan_key}_{aud_sig}_{ck}"
                    )
                    if ts_durs and len(ts_durs) == len(shots_copy):
                        for sh, d_real in zip(shots_copy, ts_durs):
                            sh["_audio_dur"] = d_real

                final_chunks[ck] = _normalize_shot_durations(shots_copy, c_dur, c_text)
                audio_cursor += c_dur
    finally:
        if sync_work:
            shutil.rmtree(sync_work, ignore_errors=True)

    if _share_enabled():
        try:
            shared_plan_file.write_text(
                json.dumps({"holistic_summary": story_comp, "deep_understanding": deep_understanding, "chunks": cached_chunks_plan}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    return {
        "plan_key": plan_key,
        "episode_anchor": world_rules,
        "holistic_summary": story_comp,
        "chunks": final_chunks,
    }


def _vision_guard_check(
    img_path: Path,
    allow_humans: bool,
    allow_animals: bool,
    expected_scene: str,
    narration_ar: str,
    require_gemini: bool = False,
) -> tuple[bool, str]:
    global _LAST_VISION_TS
    try:
        with Image.open(img_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((512, 512), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=82)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception as e:
        return False, f"unreadable_image: {e}"

    human_rule = (
        "Only modest pre-modern men are allowed if fitting the historical narration; ZERO women, angels, prophets, or modern clothes."
        if allow_humans
        else "ZERO humans, faces, hands, silhouettes, women, or angels allowed."
    )
    animal_rule = (
        "Only real natural animals belonging strictly to the story are allowed."
        if allow_animals
        else "ZERO animals or creatures allowed."
    )

    if CINEMA_AVATAR_MODE:
        guard_prompt = f"""Inspect this image for an Avatar-inspired serene Islamic nature video.
Scene planned: "{expected_scene[:240]}"

Check strictly:
1. ISLAMIC SHARIA COMPLIANCE: {human_rule} {animal_rule} Zero religious idols/crosses, zero angels/wings/halos, zero burned text/watermarks.
2. VISUAL BEAUTY & QUALITY: Luminous bioluminescent forests, glowing waterfalls, fireflies, aurora lakes are ALLOWED and desired! Reject ONLY modern cars/cities/buildings, ugly distortions, or solid black frames.

Return ONLY JSON:
{{
  "sharia_compliant": true,
  "historically_and_physically_faithful": true,
  "reason": "short note"
}}"""
    else:
        guard_prompt = f"""Inspect this image for an Islamic documentary.
Scene planned from Tafsir & narration: "{expected_scene[:240]}"
Arabic context: "{narration_ar[:200]}"

Check strictly:
1. ISLAMIC SHARIA COMPLIANCE: {human_rule} {animal_rule} Zero religious idols/crosses, zero magic/wings/halos, zero burned text/watermarks.
2. DEEP HISTORICAL & PHYSICAL COHERENCE: Every visible object must genuinely belong to this exact pre-modern Quranic/historical setting and faithfully match the scene. Reject ANY modern or anachronistic object (vehicles, toys, aircraft, modern structures/roads, plastic items), cartoon/3D-CGI look, or solid pitch-black darkness.

Return ONLY JSON:
{{
  "sharia_compliant": true,
  "historically_and_physically_faithful": true,
  "reason": "short note"
}}"""

    with _VISION_LOCK:
        gap = 0.7 - (time.time() - _LAST_VISION_TS)
        if gap > 0:
            time.sleep(gap)
        res = _call_gemini_json(
            [
                {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                {"text": guard_prompt},
            ],
            timeout=25,
            max_tokens=256,
        )
        _LAST_VISION_TS = time.time()

    if res:
        if not res.get("sharia_compliant", True) or not res.get("historically_and_physically_faithful", True):
            return False, str(res.get("reason", "vision_guard_rejected"))
        return True, "ok"

    if allow_humans and _frames_have_human([img_path]):
        return False, "unverified_human_rejected_for_women_safety"
    if (not allow_humans) and _frames_have_human([img_path]):
        return False, "local_cv_detected_human"
    if require_gemini and allow_humans:
        return False, "gemini_unavailable_for_human_check"
    return True, "local_checked"


def _get_hf_token() -> str | None:
    pool = _get_hf_tokens_pool()
    return pool[0] if pool else None


def _ensure_gradio_available() -> bool:
    global HAS_GRADIO, GradioClient, gradio_handle_file
    if HAS_GRADIO and GradioClient is not None:
        return True
    with _CLIENT_INIT_LOCK:
        if HAS_GRADIO and GradioClient is not None:
            return True
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gradio_client"], check=False, timeout=90)
            from gradio_client import Client as _GC, handle_file as _GHF
            GradioClient = _GC
            gradio_handle_file = _GHF
            HAS_GRADIO = True
            return True
        except Exception:
            return False


def _get_gradio_client(space_id: str, hf_token: str | None = None):
    if not _ensure_gradio_available():
        return None
    tok_id = hashlib.md5(hf_token.encode()).hexdigest()[:10] if hf_token else "anon"
    cache_k = f"{space_id}:{tok_id}"

    with _STATE_LOCK:
        if space_id in _RUNTIME_STATE["bad_spaces"]:
            return None
        if cache_k in _RUNTIME_STATE["space_clients"]:
            return _RUNTIME_STATE["space_clients"][cache_k]

    with _CLIENT_INIT_LOCK:
        with _STATE_LOCK:
            if cache_k in _RUNTIME_STATE["space_clients"]:
                return _RUNTIME_STATE["space_clients"][cache_k]
            if space_id in _RUNTIME_STATE["bad_spaces"]:
                return None

        try:
            sig = inspect.signature(GradioClient.__init__)
            kwargs = {}
            if hf_token:
                if "token" in sig.parameters:
                    kwargs["token"] = hf_token
                elif "hf_token" in sig.parameters:
                    kwargs["hf_token"] = hf_token
            if "httpx_kwargs" in sig.parameters:
                kwargs["httpx_kwargs"] = {"timeout": 240}
            if "verbose" in sig.parameters:
                kwargs["verbose"] = False
            client = GradioClient(space_id, **kwargs)
            with _STATE_LOCK:
                has_api = space_id in _RUNTIME_STATE["space_apis"]
            if not has_api:
                try:
                    api_info = client.view_api(all_endpoints=True, return_format="dict") or {}
                except Exception:
                    api_info = {}
                with _STATE_LOCK:
                    _RUNTIME_STATE["space_apis"][space_id] = api_info
            with _STATE_LOCK:
                _RUNTIME_STATE["space_clients"][cache_k] = client
            return client
        except Exception as e:
            msg = str(e)
            if hf_token and ("401" in msg or "403" in msg or "invalid" in msg.lower()):
                if not _is_hf_token_valid(hf_token):
                    _mark_hf_token_exhausted(hf_token, "invalid_token")
                    return None
                print(f"   ⚠️ Space رفض الوصول ({space_id}) مع توكن سليم: {msg[:90]}", flush=True)
                with _STATE_LOCK:
                    _RUNTIME_STATE["bad_spaces"].add(space_id)
                return None
            print(f"   ⚠️ تعذر فتح Space ({space_id}): {msg[:90]}", flush=True)
            with _STATE_LOCK:
                _RUNTIME_STATE["bad_spaces"].add(space_id)
            return None


def _extract_media_path(result, out_dir: Path, prefix: str) -> Path | None:
    def _walk(obj):
        if isinstance(obj, str) and obj.strip():
            return obj.strip()
        if isinstance(obj, dict):
            for k in ("path", "url", "video", "image"):
                if k in obj:
                    v = _walk(obj[k])
                    if v:
                        return v
        if isinstance(obj, (list, tuple)):
            for item in obj:
                v = _walk(item)
                if v:
                    return v
        return None

    found = _walk(result)
    if not found:
        return None
    if os.path.exists(found):
        return Path(found)
    if found.startswith("http"):
        try:
            r = requests.get(found, timeout=45)
            if r.status_code == 200 and len(r.content) > 5000:
                ext = ".mp4" if ".mp4" in found.lower() else ".png"
                dst = out_dir / f"{prefix}_{int(time.time()*1000)}_{threading.get_ident()}{ext}"
                dst.write_bytes(r.content)
                return dst
        except Exception:
            pass
    return None


def _build_gradio_kwargs(space_id: str, prompt: str, neg_prompt: str, seed: int, w: int, h: int, image_file: Path | None = None, target_dur: float = 5.0):
    sl = space_id.lower()
    if image_file is None and "z-image" in sl and "tongyi" in sl:
        return "/generate", {
            "prompt": prompt,
            "resolution": "720x1280 ( 9:16 )",
            "seed": int(seed),
            "steps": 9,
            "shift": 3.0,
            "random_seed": False,
        }

    with _STATE_LOCK:
        api = _RUNTIME_STATE["space_apis"].get(space_id, {})
    named = api.get("named_endpoints", {})
    if not named:
        return None, None

    if image_file is not None:
        ep_name = None
        for cname in ("/generate_video", "/image_to_video", "/generate", "/infer", "/predict"):
            if cname in named:
                pnames = {(p.get("parameter_name") or "").lower() for p in named[cname].get("parameters", [])}
                if any("prompt" in n for n in pnames) and any(k in n for n in pnames for k in ("image", "img", "frame")):
                    ep_name = cname
                    break
        if ep_name is None:
            for cname, ep in named.items():
                pnames = {(p.get("parameter_name") or "").lower() for p in ep.get("parameters", [])}
                if any("prompt" in n for n in pnames) and any(k in n for n in pnames for k in ("image", "img", "frame")):
                    ep_name = cname
                    break
        if ep_name is None:
            ep_name = next(iter(named.keys()))
    else:
        ep_candidates = ("/infer", "/generate", "/predict", "/generate_image")
        ep_name = next((c for c in ep_candidates if c in named), next(iter(named.keys())))

    params = named[ep_name].get("parameters", [])
    req_w = 480 if image_file is not None else int(w)
    req_h = 832 if image_file is not None else int(h)

    mode_choice_val = None
    for p in params:
        if (p.get("parameter_name") or "").lower() == "mode_choice":
            enum_vals = (p.get("type") or {}).get("enum") or (p.get("python_type") or {}).get("enum") or []
            for ev in enum_vals:
                if any(k in str(ev).lower() for k in ("base", "regular", "30", "50")):
                    mode_choice_val = ev
                    break

    kwargs = {}
    img_assigned = False
    for p in params:
        pname = (p.get("parameter_name") or "").lower()
        pdefault = p.get("parameter_default")
        comp_type = f"{p.get('component', '')} {p.get('python_type', '')}".lower()
        if pname in ("gallery_images", "gallery"):
            continue
        if image_file is not None and (not img_assigned) and (
            pname in ("image", "input_image", "img", "first_frame", "start_image", "input_img")
            or ("image" in comp_type and "last" not in pname and "end" not in pname)
        ):
            kwargs[p["parameter_name"]] = gradio_handle_file(str(image_file))
            img_assigned = True
        elif image_file is not None and pname in ("last_image", "end_image"):
            kwargs[p["parameter_name"]] = pdefault if p.get("parameter_has_default") else None
        elif pname in ("prompt", "positive_prompt", "caption"):
            kwargs[p["parameter_name"]] = prompt
        elif pname in ("negative_prompt", "neg_prompt"):
            kwargs[p["parameter_name"]] = neg_prompt
        elif pname == "mode_choice":
            kwargs[p["parameter_name"]] = mode_choice_val if mode_choice_val is not None else pdefault
        elif pname == "seed":
            kwargs[p["parameter_name"]] = int(seed)
        elif pname in ("randomize_seed", "random_seed"):
            kwargs[p["parameter_name"]] = False
        elif pname in ("width", "output_width"):
            kwargs[p["parameter_name"]] = req_w
        elif pname in ("height", "output_height"):
            kwargs[p["parameter_name"]] = req_h
        elif pname in ("prompt_upsampling", "rewrite_prompt"):
            kwargs[p["parameter_name"]] = False
        elif pname == "num_frames" and image_file is not None:
            kwargs[p["parameter_name"]] = min(121, max(73, int(pdefault))) if isinstance(pdefault, (int, float)) else 81
        elif pname in ("num_inference_steps", "steps"):
            if image_file is not None:
                kwargs[p["parameter_name"]] = pdefault if pdefault is not None else 6
            elif "flux.2-klein" in sl:
                kwargs[p["parameter_name"]] = 28 if mode_choice_val else 4
            elif "flux.2-dev" in sl or "flux.1-dev" in sl:
                kwargs[p["parameter_name"]] = 28
            elif "z-image" in sl:
                kwargs[p["parameter_name"]] = 9
            elif "schnell" in sl:
                kwargs[p["parameter_name"]] = 4
            else:
                kwargs[p["parameter_name"]] = 20
        elif pname in ("guidance_scale", "guidance", "guidance_scale_2", "true_guidance_scale"):
            if image_file is not None and pdefault is not None:
                kwargs[p["parameter_name"]] = pdefault
            elif "flux.2-klein" in sl:
                kwargs[p["parameter_name"]] = 4.0 if mode_choice_val else 1.0
            elif "flux.2-dev" in sl or "flux.1-dev" in sl:
                kwargs[p["parameter_name"]] = 3.5
            else:
                kwargs[p["parameter_name"]] = 0.0 if ("schnell" in sl or "z-image" in sl) else 3.5
        elif pname == "resolution":
            enum_vals = (p.get("type") or {}).get("enum") or []
            chosen_res = next((ev for ev in enum_vals if "720x1280" in str(ev) or "9:16" in str(ev)), None)
            kwargs[p["parameter_name"]] = chosen_res or "720x1280 ( 9:16 )"
        elif pname == "aspect_ratio":
            kwargs[p["parameter_name"]] = "9:16"
        elif "duration" in pname and image_file is not None:
            raw_max = (
                (p.get("type") or {}).get("maximum")
                or (p.get("python_type") or {}).get("maximum")
                or (p.get("component_props") or {}).get("maximum")
                or (p.get("constraints") or {}).get("maximum")
            )
            default_cap = 8.0 if ("r3gm" in sl or "dream" in sl) else 5.0
            pmax = float(raw_max) if isinstance(raw_max, (int, float)) else default_cap
            kwargs[p["parameter_name"]] = round(min(pmax, max(4.5, float(target_dur))), 1)
        elif pname == "mode" and image_file is not None:
            kwargs[p["parameter_name"]] = "image-to-video"
        elif "parameter_default" in p and p.get("parameter_has_default", True):
            kwargs[p["parameter_name"]] = pdefault

    return ep_name, kwargs


def _call_deapi_video(prompt: str, seed: int, out_mp4: Path, target_dur: float = 10.0) -> bool:
    api_key = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
    max_deapi = max(0, int(os.getenv("MAX_DEAPI_VIDEOS_PER_EP", "2")))
    with _STATE_LOCK:
        if not api_key or _RUNTIME_STATE["deapi_disabled"] or _RUNTIME_STATE["deapi_count"] >= max_deapi:
            return False

    model = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    req_frames = min(240, max(120, int(round(target_dur * 24))))
    req_id = ""
    for fcount in (req_frames, 120):
        payload = {"model": model, "prompt": prompt, "width": 768, "height": 1344, "frames": fcount, "fps": 24, "seed": 1000 + (seed % 900000)}
        try:
            r = requests.post("https://api.deapi.ai/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        except Exception:
            return False
        if r.status_code == 429:
            time.sleep(20)
            continue
        if r.status_code in (401, 402, 403):
            with _STATE_LOCK:
                _RUNTIME_STATE["deapi_disabled"] = True
            return False
        if r.status_code in (200, 201, 202):
            req_id = (r.json().get("data") or {}).get("request_id") or r.json().get("request_id") or ""
            if req_id:
                break
        elif r.status_code == 400 and fcount > 120:
            continue
        else:
            return False
    if not req_id:
        return False
    t0 = time.time()
    while (time.time() - t0) < 240:
        time.sleep(6)
        try:
            jr = requests.get(f"https://api.deapi.ai/api/v2/jobs/{req_id}", headers=headers, timeout=30)
            if jr.status_code != 200:
                continue
            jdata = jr.json().get("data") or jr.json()
            status = str(jdata.get("status", "")).lower()
            if status == "done":
                dl = requests.get(jdata.get("result_url") or jdata.get("url") or "", stream=True, timeout=120)
                if dl.status_code == 200:
                    tmp = out_mp4.with_suffix(".deapi_raw.mp4")
                    with open(tmp, "wb") as f:
                        for ch in dl.iter_content(65536):
                            f.write(ch)
                    if tmp.exists() and tmp.stat().st_size > 30000:
                        subprocess.run(
                            [
                                "ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp),
                                "-vf", f"scale=720:1280:flags=lanczos:force_original_aspect_ratio=increase,crop=720:1280,fps={CINEMA_FPS},settb=AVTB,format=yuv420p,setsar=1",
                                "-t", "15.0", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(out_mp4),
                            ],
                            check=True, capture_output=True, timeout=90,
                        )
                        tmp.unlink(missing_ok=True)
                        with _STATE_LOCK:
                            _RUNTIME_STATE["deapi_count"] += 1
                        return out_mp4.exists() and out_mp4.stat().st_size > 25000
                return False
            if status in ("error", "failed", "canceled"):
                return False
        except Exception:
            continue
    return False


def _call_nvidia_nim_image(prompt: str, out_path: Path) -> bool:
    api_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not api_key:
        return False
    url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "mode": "base", "cfg_scale": 3.5, "width": 768, "height": 1344, "steps": 28, "seed": 42}
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=75)
        if r.status_code == 200:
            arts = r.json().get("artifacts") or []
            if arts and arts[0].get("base64"):
                tmp = out_path.with_suffix(f".nv_{threading.get_ident()}.png")
                tmp.write_bytes(base64.b64decode(arts[0]["base64"]))
                ok = _normalize_generated_image(tmp, out_path, 720, 1280)
                tmp.unlink(missing_ok=True)
                return ok
    except Exception:
        pass
    return False


def _call_gemini_image(prompt: str, out_path: Path) -> bool:
    if _RUNTIME_STATE["gemini_image_disabled"]:
        return False

    try:
        from gemini_tts_pool import get_pool
        pool = get_pool()
    except Exception:
        pool = None

    raw_keys = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    fallback_keys = [k.strip() for k in re.split(r"[\s,;]+", raw_keys.strip()) if len(k.strip()) > 20]
    if not pool and not fallback_keys:
        _RUNTIME_STATE["gemini_image_disabled"] = True
        return False

    image_models = (
        "gemini-3.1-flash-image-preview",
        "gemini-2.5-flash-image",
    )

    for model_id in image_models:
        img_cfg = {"aspectRatio": "9:16"}
        if "3.1" in model_id or "3-pro" in model_id:
            img_cfg["imageSize"] = "1K"

        tried = 0
        dead_skips = 0
        max_tries = 5
        while tried < max_tries:
            key = pool.get_current() if pool else (fallback_keys[tried % len(fallback_keys)])
            if not key:
                break
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={key}",
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {
                            "responseModalities": ["IMAGE", "TEXT"],
                            "imageConfig": img_cfg,
                        },
                    },
                    timeout=45,
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    for p in parts:
                        inline = p.get("inlineData") or p.get("inline_data")
                        if inline and inline.get("data"):
                            tmp = out_path.with_suffix(f".gem_{threading.get_ident()}.png")
                            tmp.write_bytes(base64.b64decode(inline["data"]))
                            ok = _normalize_generated_image(tmp, out_path, 720, 1280)
                            tmp.unlink(missing_ok=True)
                            if ok:
                                if pool:
                                    _advance_pool(pool)
                                return True
                    break
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    if pool:
                        pool.mark_dead(f"Image HTTP {r.status_code}")
                    dead_skips += 1
                    if dead_skips >= 15:
                        break
                    continue
                elif r.status_code == 429:
                    if pool:
                        pool.mark_failed(45)
                    tried += 1
                    continue
                elif r.status_code in (400, 404):
                    break
                else:
                    tried += 1
                    if pool:
                        _advance_pool(pool)
            except Exception:
                tried += 1
                if pool:
                    _advance_pool(pool)

    _RUNTIME_STATE["gemini_image_disabled"] = True
    return False


def _call_zerogpu_image(prompt: str, neg_prompt: str, seed: int, out_path: Path) -> bool:
    if not _ensure_gradio_available():
        return False
    with _STATE_LOCK:
        if _RUNTIME_STATE["zerogpu_img_exhausted"]:
            return False

    tok_candidates = _get_hf_tokens_pool() + [None]
    for tok in tok_candidates:
        for space_id in _DEFAULT_IMAGE_SPACES:
            with _STATE_LOCK:
                if space_id in _RUNTIME_STATE["bad_spaces"]:
                    continue
            client = _get_gradio_client(space_id, tok)
            if not client:
                continue

            ep_name, kwargs = _build_gradio_kwargs(space_id, prompt, neg_prompt, seed, 720, 1280)
            if not ep_name:
                continue

            def _invoke(cl=client, kw=kwargs, ep=ep_name):
                return cl.predict(**kw, api_name=ep)

            ex = ThreadPoolExecutor(max_workers=1)
            try:
                res = ex.submit(_invoke).result(timeout=85)
                media = _extract_media_path(res, out_path.parent, out_path.stem)
                if media and _normalize_generated_image(media, out_path, 720, 1280):
                    return True
            except FuturesTimeoutError:
                print(f"   ⏱️ ZeroGPU timeout ({space_id})", flush=True)
            except Exception as e:
                msg = str(e).lower()
                if any(k in msg for k in _QUOTA_ERR_KEYS):
                    if tok is not None:
                        if "401" in msg and not _is_hf_token_valid(tok):
                            _mark_hf_token_exhausted(tok, "invalid_token")
                        elif any(q in msg for q in ("quota", "runs limit", "exceeded", "too many requests", "rate limit")):
                            _mark_hf_token_exhausted(tok, "quota")
                        else:
                            print(f"   ⚠️ ZeroGPU space auth ({space_id}): {str(e)[:80]}", flush=True)
                            with _STATE_LOCK:
                                _RUNTIME_STATE["bad_spaces"].add(space_id)
                            continue
                        break
                    else:
                        with _STATE_LOCK:
                            _RUNTIME_STATE["zerogpu_img_exhausted"] = True
                        return False
                print(f"   ⚠️ ZeroGPU ({space_id}): {str(e)[:90]}", flush=True)
            finally:
                ex.shutdown(wait=False, cancel_futures=True)
    return False


def _call_hf_inference_image(prompt: str, neg_prompt: str, out_path: Path) -> bool:
    hf_token = _get_hf_token()
    if not HAS_HF_HUB or not hf_token or _RUNTIME_STATE["hf_inference_disabled"]:
        return False
    for model_id, steps in (("black-forest-labs/FLUX.1-dev", 24), ("black-forest-labs/FLUX.1-schnell", 4)):
        try:
            client = InferenceClient(token=hf_token, timeout=55)
            img = client.text_to_image(
                prompt=prompt,
                negative_prompt=neg_prompt,
                model=model_id,
                width=720,
                height=1280,
                num_inference_steps=steps,
            )
            if isinstance(img, Image.Image):
                tmp = out_path.with_suffix(f".hf_{threading.get_ident()}.png")
                img.save(tmp)
                ok = _normalize_generated_image(tmp, out_path, 720, 1280)
                tmp.unlink(missing_ok=True)
                if ok:
                    return True
        except Exception as e:
            msg = str(e).lower()
            if any(k in msg for k in ("401", "402", "403", "credit", "payment", "subscribe", "unauthorized")):
                if "401" in msg and not _is_hf_token_valid(hf_token):
                    _mark_hf_token_exhausted(hf_token, "HF Inf 401")
                else:
                    _RUNTIME_STATE["hf_inference_disabled"] = True
                return False
    return False


def _get_photoreal_horde_models() -> list[str]:
    with _STATE_LOCK:
        if _RUNTIME_STATE["horde_models"] is not None:
            return _RUNTIME_STATE["horde_models"]

    preferred = ["Juggernaut XL", "RealVisXL", "AlbedoBase XL (SDXL)", "ICBINP XL", "EpicRealism", "epicrealismXL"]
    chosen = []
    try:
        r = requests.get("https://aihorde.net/api/v2/status/models?type=image", timeout=15)
        if r.status_code == 200:
            active = {m.get("name"): int(m.get("count", 0)) for m in r.json() if isinstance(m, dict)}
            for p in preferred:
                for name, cnt in active.items():
                    if cnt >= 1 and p.lower() in str(name).lower() and name not in chosen:
                        chosen.append(name)
            if len(chosen) < 2:
                for name, cnt in sorted(active.items(), key=lambda kv: -kv[1]):
                    nl = str(name).lower()
                    if cnt >= 2 and "xl" in nl and not any(b in nl for b in ("anime", "pony", "toon", "illust", "comic", "hentai")):
                        if name not in chosen:
                            chosen.append(name)
                        if len(chosen) >= 4:
                            break
    except Exception:
        pass
    if not chosen:
        chosen = ["Juggernaut XL", "RealVisXL", "AlbedoBase XL (SDXL)"]
    with _STATE_LOCK:
        _RUNTIME_STATE["horde_models"] = chosen
    return chosen


def _record_horde_failure():
    with _STATE_LOCK:
        _RUNTIME_STATE["horde_failures"] += 1
        if _RUNTIME_STATE["horde_failures"] >= 2 and not _RUNTIME_STATE["horde_disabled"]:
            _RUNTIME_STATE["horde_disabled"] = True


def _call_ai_horde_image(prompt: str, neg_prompt: str, seed: int, out_path: Path) -> bool:
    if _RUNTIME_STATE["horde_disabled"]:
        return False
    api_key = os.getenv("AI_HORDE_API_KEY", "").strip() or "0000000000"
    headers = {"apikey": api_key, "Client-Agent": "MalakAlMarifa:4.1:3d-engine", "Content-Type": "application/json"}
    payload = {
        "prompt": f"{prompt} ### {neg_prompt}",
        "params": {"sampler_name": "k_euler_a", "width": 576, "height": 1024, "steps": 24, "cfg_scale": 6.5, "seed": str(seed), "n": 1},
        "nsfw": False, "censor_nsfw": True, "r2": True, "models": _get_photoreal_horde_models(),
    }
    try:
        r = requests.post("https://aihorde.net/api/v2/generate/async", headers=headers, json=payload, timeout=20)
        if r.status_code not in (200, 202):
            _record_horde_failure()
            return False
        job_id = r.json().get("id")
        if not job_id:
            _record_horde_failure()
            return False
        deadline = time.time() + 70
        while time.time() < deadline:
            time.sleep(4)
            chk = requests.get(f"https://aihorde.net/api/v2/generate/check/{job_id}", headers=headers, timeout=15)
            if chk.status_code != 200:
                continue
            cdata = chk.json()
            if cdata.get("faulted") or (cdata.get("wait_time", 0) > 120 and not cdata.get("done")):
                _record_horde_failure()
                return False
            if cdata.get("done"):
                st = requests.get(f"https://aihorde.net/api/v2/generate/status/{job_id}", headers=headers, timeout=20)
                gens = st.json().get("generations") or [] if st.status_code == 200 else []
                if gens and gens[0].get("img"):
                    img_resp = requests.get(gens[0]["img"], timeout=30)
                    if img_resp.status_code == 200 and len(img_resp.content) > 5000:
                        tmp = out_path.with_suffix(f".horde_{threading.get_ident()}.webp")
                        tmp.write_bytes(img_resp.content)
                        ok = _normalize_generated_image(tmp, out_path, 720, 1280)
                        tmp.unlink(missing_ok=True)
                        if ok:
                            with _STATE_LOCK:
                                _RUNTIME_STATE["horde_failures"] = 0
                            return True
                _record_horde_failure()
                return False
        _record_horde_failure()
    except Exception:
        _record_horde_failure()
    return False


def _prescreen_stock_thumbs(candidates: list[dict], brief: str) -> list[dict]:
    if len(candidates) < 3:
        return candidates
    batch = [c for c in candidates if c.get("thumb")][:8]
    if len(batch) < 3:
        return candidates

    def _dl_t(it: dict):
        try:
            r = requests.get(it["thumb"], headers=UA_HEADER, timeout=7)
            return (it, r.content) if (r.status_code == 200 and len(r.content) > 1500) else (it, None)
        except Exception:
            return it, None

    with ThreadPoolExecutor(max_workers=5) as ex:
        valid = [(it, raw) for it, raw in ex.map(_dl_t, batch) if raw]
    if len(valid) < 2:
        return candidates

    try:
        cols = 3 if len(valid) >= 3 else 2
        sheet = Image.new("RGB", (cols * 240, math.ceil(len(valid) / cols) * 240), (15, 15, 15))
        draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=26)
        except Exception:
            font = ImageFont.load_default()
        for idx, (_, raw_b) in enumerate(valid):
            with Image.open(io.BytesIO(raw_b)) as im:
                rgb = im.convert("RGB")
                rgb.thumbnail((240, 240), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 240, (idx // cols) * 240
                sheet.paste(rgb, (x0 + (240 - rgb.width) // 2, y0 + (240 - rgb.height) // 2))
                draw.rectangle([x0 + 5, y0 + 5, x0 + 38, y0 + 36], fill=(0, 0, 0))
                draw.text((x0 + 13, y0 + 7), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO()
        sheet.save(buf, "JPEG", quality=76)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        res = _call_gemini_json(
            [
                {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                {"text": (
                    f"Pre-screen {len(valid)} stock thumbnails for an Islamic scene: ({brief[:200]}).\n"
                    "Keep ONLY numbers that are clean nature/historical scenes matching the brief, with ZERO women and ZERO modern/toy/vehicle/city items.\n"
                    'JSON: {"approved": [1, 3]}'
                )},
            ],
            timeout=22, max_tokens=256,
        )
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز المصغرات] قُبل {len(kept)} من {len(valid)}.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception:
        pass
    return candidates


def _fallback_stock_media(
    query: str,
    allow_humans: bool,
    allow_animals: bool,
    expected_scene: str,
    narration_ar: str,
    out_vid_path: Path,
    used_urls: set,
    shot: dict,
) -> Path | None:
    if os.getenv("ALLOW_STOCK_FALLBACK", "0") != "1":
        return None
    safe_q = (query or "").strip() or ("waterfall forest" if CINEMA_AVATAR_MODE else "desert canyon sunset")
    mood = shot.get("mood", "")
    sfx_prof = shot.get("sfx_type", "none")
    draw_tag = shot.get("draw_tag", f"stock_{int(time.time())}")
    kw_ar = shot.get("keywords_ar", narration_ar[:60])
    clip_cap = min(15.0, max(10.0, float(shot.get("duration") or 12.0)))

    queries_to_try = [safe_q]
    if len(safe_q.split()) >= 3:
        short_q = " ".join(safe_q.split()[:2])
        if short_q not in queries_to_try:
            queries_to_try.append(short_q)
    if CINEMA_AVATAR_MODE:
        fb_pool = ("volcano lava", "fire embers") if mood == "wrath_torment" else ("waterfall forest", "forest stream", "aurora lake", "misty forest")
        for aq in fb_pool:
            if aq not in queries_to_try:
                queries_to_try.append(aq)
    queries_to_try = queries_to_try[:3]

    pexels_key = (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()
    with _STATE_LOCK:
        _RUNTIME_STATE["used_stock_queries"].add(safe_q)

    if pexels_key:
        for q_try in queries_to_try:
            try:
                r = requests.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": pexels_key},
                    params={"query": q_try, "orientation": "portrait", "per_page": 10, "page": 1},
                    timeout=12,
                )
                if r.status_code != 200:
                    continue
                cands = []
                for v in r.json().get("videos", []):
                    sid = f"pexels:{v.get('id')}"
                    if sid in _RUNTIME_STATE["bank_stock_ids"] or float(v.get("duration") or 0) < 5.0:
                        continue
                    fs = sorted(
                        [f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720],
                        key=lambda x: abs(int(x.get("height") or 0) - 1280),
                    )
                    if fs and (u := fs[0].get("link")) and u not in used_urls:
                        pics = v.get("video_pictures") or []
                        cands.append({"sid": sid, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or ""})
                for c in _prescreen_stock_thumbs(cands, expected_scene):
                    with _STATE_LOCK:
                        if c["url"] in used_urls:
                            continue
                        used_urls.add(c["url"])
                    tmp_vid = out_vid_path.with_suffix(f".pxl_{threading.get_ident()}.mp4")
                    try:
                        resp = requests.get(c["url"], headers=UA_HEADER, timeout=45, stream=True)
                        if resp.status_code == 200:
                            with open(tmp_vid, "wb") as f:
                                for ch in resp.iter_content(32768):
                                    f.write(ch)
                            if tmp_vid.exists() and tmp_vid.stat().st_size > 50000:
                                clip_hd = out_vid_path.with_suffix(f".pxlhd_{threading.get_ident()}.mp4")
                                eq_vf = ",eq=brightness=-0.01:contrast=1.08:saturation=1.24" if CINEMA_AVATAR_MODE else ""
                                subprocess.run(
                                    [
                                        "ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(tmp_vid), "-t", f"{clip_cap:.2f}",
                                        "-vf", f"scale=720:1280:flags=lanczos:force_original_aspect_ratio=increase,crop=720:1280{eq_vf},fps={CINEMA_FPS},settb=AVTB,format=yuv420p,setsar=1",
                                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(clip_hd),
                                    ],
                                    check=True, capture_output=True, timeout=90,
                                )
                                tmp_vid.unlink(missing_ok=True)
                                if not _verify_video_motion(clip_hd):
                                    clip_hd.unlink(missing_ok=True)
                                    continue
                                frames = _extract_video_frames(clip_hd, max_frames=4)
                                bad = True
                                if frames:
                                    if not (_frames_have_burned_text(frames) or ((not allow_humans) and _frames_have_human(frames))):
                                        ok_v, _ = _vision_guard_video_grid(
                                            frames, allow_humans, allow_animals, expected_scene, narration_ar, mood=mood, require_gemini=(not CINEMA_AVATAR_MODE)
                                        )
                                        bad = not ok_v
                                    shutil.rmtree(frames[0].parent, ignore_errors=True)
                                if not bad:
                                    shutil.move(str(clip_hd), str(out_vid_path))
                                    _RUNTIME_STATE["bank_stock_ids"].add(c["sid"])
                                    _store_clip_to_bank(out_vid_path, draw_tag, "stock", sfx_prof, "stock:pexels_hd", stock_id=c["sid"], keywords_ar=kw_ar, prompt_en=expected_scene)
                                    print(f"   🎞️✅ [فيديو طبيعة حي Pexels] {q_try}", flush=True)
                                    return out_vid_path
                                clip_hd.unlink(missing_ok=True)
                    except Exception:
                        pass
                    tmp_vid.unlink(missing_ok=True)
            except Exception:
                pass

    if PIXABAY_KEY:
        for q_try in queries_to_try:
            try:
                r = requests.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": PIXABAY_KEY, "q": q_try, "video_type": "film", "safesearch": "true", "per_page": 14, "min_width": 720},
                    timeout=15,
                )
                if r.status_code != 200:
                    continue
                hits = r.json().get("hits", [])
                random.shuffle(hits)
                cands = []
                for h in hits:
                    sid = f"pixabay:{h.get('id')}"
                    if sid in _RUNTIME_STATE["bank_stock_ids"] or float(h.get("duration") or 0) < 5.0:
                        continue
                    vids = h.get("videos", {})
                    med = vids.get("medium") or {}
                    lrg = vids.get("large") or {}
                    cv_d = med if med.get("url") else lrg
                    u = cv_d.get("url")
                    if u and u not in used_urls:
                        cands.append({"sid": sid, "url": u, "thumb": cv_d.get("thumbnail") or (vids.get("tiny") or {}).get("thumbnail") or ""})
                for c in _prescreen_stock_thumbs(cands, expected_scene)[:4]:
                    with _STATE_LOCK:
                        if c["url"] in used_urls:
                            continue
                        used_urls.add(c["url"])
                    tmp_vid = out_vid_path.with_suffix(f".pb_{threading.get_ident()}.mp4")
                    try:
                        resp = requests.get(c["url"], timeout=45, stream=True)
                        if resp.status_code == 200 and "video" in resp.headers.get("Content-Type", "").lower():
                            with open(tmp_vid, "wb") as f:
                                for ch in resp.iter_content(32768):
                                    f.write(ch)
                            if tmp_vid.exists() and tmp_vid.stat().st_size > 40000:
                                clip_hd = out_vid_path.with_suffix(f".pbhd_{threading.get_ident()}.mp4")
                                eq_vf = ",eq=brightness=-0.01:contrast=1.08:saturation=1.24" if CINEMA_AVATAR_MODE else ""
                                subprocess.run(
                                    [
                                        "ffmpeg", "-y", "-loglevel", "error", "-ss", "0.5", "-i", str(tmp_vid), "-t", f"{clip_cap:.2f}",
                                        "-vf", f"scale=720:1280:flags=lanczos:force_original_aspect_ratio=increase,crop=720:1280{eq_vf},fps={CINEMA_FPS},settb=AVTB,format=yuv420p,setsar=1",
                                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(clip_hd),
                                    ],
                                    check=True, capture_output=True, timeout=90,
                                )
                                tmp_vid.unlink(missing_ok=True)
                                if not _verify_video_motion(clip_hd):
                                    clip_hd.unlink(missing_ok=True)
                                    continue
                                frames = _extract_video_frames(clip_hd, max_frames=4)
                                bad = True
                                if frames:
                                    if not (_frames_have_burned_text(frames) or ((not allow_humans) and _frames_have_human(frames))):
                                        ok_v, _ = _vision_guard_video_grid(
                                            frames, allow_humans, allow_animals, expected_scene, narration_ar, mood=mood, require_gemini=(not CINEMA_AVATAR_MODE)
                                        )
                                        bad = not ok_v
                                    shutil.rmtree(frames[0].parent, ignore_errors=True)
                                if not bad:
                                    shutil.move(str(clip_hd), str(out_vid_path))
                                    _RUNTIME_STATE["bank_stock_ids"].add(c["sid"])
                                    _store_clip_to_bank(out_vid_path, draw_tag, "stock", sfx_prof, "stock:pixabay_hd", stock_id=c["sid"], keywords_ar=kw_ar, prompt_en=expected_scene)
                                    print(f"   🎞️✅ [فيديو طبيعة حي Pixabay] {q_try}", flush=True)
                                    return out_vid_path
                                clip_hd.unlink(missing_ok=True)
                    except Exception:
                        pass
                    tmp_vid.unlink(missing_ok=True)
            except Exception:
                pass

    return None


def _animate_keyframe_cinematic(
    img_path: Path,
    out_mp4: Path,
    duration: float,
    W: int,
    H: int,
    move: str,
    seed: int,
    mood: str = "ancient_civilization",
    particles: str = "none",
):
    if HAS_FX8D and render_8d_animation_clip is not None:
        try:
            render_8d_animation_clip(
                img_path=img_path,
                out_mp4=out_mp4,
                duration=duration,
                W=W,
                H=H,
                fps=CINEMA_FPS,
                mood=mood,
                particles=particles,
                move=move,
                is_notebook=False,
                seed=seed,
            )
            if out_mp4.exists() and out_mp4.stat().st_size > 20000 and _get_vid_dur(out_mp4) >= (duration - 0.12):
                return
        except Exception:
            pass

    frames_cnt = max(24, int(round(duration * CINEMA_FPS)))
    step_z = 0.18 / max(1, frames_cnt)
    if move == "dolly_out":
        zp = f"zoompan=z='max(1.18-on*{step_z:.6f},1.0)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={W}x{H}:fps={CINEMA_FPS}"
    elif move == "truck_left":
        zp = f"zoompan=z='1.14':x='max(0,iw*0.12-on*{(0.12/max(1,frames_cnt)):.6f}*iw)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={W}x{H}:fps={CINEMA_FPS}"
    elif move == "truck_right":
        zp = f"zoompan=z='1.14':x='min(iw*0.12,on*{(0.12/max(1,frames_cnt)):.6f}*iw)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={W}x{H}:fps={CINEMA_FPS}"
    elif move == "tilt_up":
        zp = f"zoompan=z='1.14':x='iw/2-(iw/zoom/2)':y='max(0,ih*0.12-on*{(0.12/max(1,frames_cnt)):.6f}*ih)':d={frames_cnt}:s={W}x{H}:fps={CINEMA_FPS}"
    else:
        zp = f"zoompan=z='min(1.0+on*{step_z:.6f},1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames_cnt}:s={W}x{H}:fps={CINEMA_FPS}"

    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{duration:.3f}", "-i", str(img_path),
            "-vf", f"scale={W*2}:{H*2}:flags=lanczos,{zp},settb=AVTB,format=yuv420p,setsar=1",
            "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
        ],
        check=True, capture_output=True, timeout=150,
    )


def _make_animated_atmospheric_video(out_mp4: Path, mood: str, seed: int, duration: float = 10.0):
    tmp_jpg = out_mp4.with_suffix(".atm_tmp.jpg")
    rng = random.Random(seed)
    W, H = 720, 1280
    if mood == "cosmic_awe":
        c1, c2 = np.array([28, 16, 10]), np.array([68, 44, 22])
    elif mood == "wrath_torment":
        c1, c2 = np.array([18, 14, 58]), np.array([28, 30, 110])
    elif mood == "storm_trial":
        c1, c2 = np.array([28, 24, 15]), np.array([68, 58, 40])
    else:
        c1, c2 = np.array([24, 34, 18]), np.array([48, 68, 76])

    grad = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    arr = np.clip(c1 * (1.0 - grad) + c2 * grad, 0, 255).astype(np.uint8)
    arr = np.broadcast_to(arr, (H, W, 3)).copy()
    for _ in range(45):
        x, y = rng.randint(20, W - 20), rng.randint(20, H - 20)
        cv2.circle(arr, (x, y), 1, (140, 200, 235), -1)
    arr = cv2.GaussianBlur(arr, (3, 3), 0)
    cv2.imwrite(str(tmp_jpg), arr, [int(cv2.IMWRITE_JPEG_QUALITY), 94])
    d_sec = max(6.0, duration)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{d_sec:.2f}", "-i", str(tmp_jpg),
                "-vf", f"scale=1080:1920,zoompan=z='min(zoom+0.0012,1.16)':x='iw/2-(iw/zoom/2)+sin(on/24)*18':y='ih/2-(ih/zoom/2)+cos(on/26)*18':d={int(CINEMA_FPS*d_sec)}:s=720x1280:fps={CINEMA_FPS},settb=AVTB,format=yuv420p",
                "-t", f"{d_sec:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
            ],
            check=True, capture_output=True, timeout=90,
        )
    finally:
        tmp_jpg.unlink(missing_ok=True)


def _normalize_generated_image(src_path: Path, dst_path: Path, W: int, H: int) -> bool:
    try:
        with Image.open(src_path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            if min(im.size) < 320:
                return False
            im = ImageOps.fit(im, (W, H), method=Image.Resampling.LANCZOS)
            im.save(dst_path, "JPEG", quality=96)
        return dst_path.exists() and dst_path.stat().st_size > 15000
    except Exception:
        return False


def generate_and_guard_shot(
    shot: dict,
    episode_anchor: str,
    shot_id: str,
    work_dir: Path,
    used_urls: set,
) -> tuple[Path, bool]:
    cache_vid = _cache_root() / f"keyclip_{shot_id}.mp4"
    cache_img = _cache_root() / f"keyframe_{shot_id}.jpg"
    if _share_enabled():
        if cache_vid.exists() and cache_vid.stat().st_size > 35000:
            return cache_vid, False
        if cache_img.exists() and cache_img.stat().st_size > 15000:
            return cache_img, True

    out_img = cache_img if _share_enabled() else (work_dir / f"keyframe_{shot_id}.jpg")
    out_vid = cache_vid if _share_enabled() else (work_dir / f"keyclip_{shot_id}.mp4")

    bank_hit, _ = _pull_from_bank_by_origins(shot, ("manual", "ai_drawn"), out_vid)
    if bank_hit:
        return bank_hit, False

    allow_humans = bool(shot.get("allow_humans", False))
    allow_animals = bool(shot.get("allow_animals", False))
    mood = shot.get("mood", "ancient_civilization")
    narration_ar = str(shot.get("narration_ar", ""))
    expected_scene = str(shot.get("prompt_en", ""))
    target_dur = float(shot.get("duration") or 10.0)

    style_map = AVATAR_STYLE_BY_MOOD if CINEMA_AVATAR_MODE else STYLE_BY_MOOD
    style_suffix = CINEMATIC_HUMAN_STYLE if allow_humans else style_map.get(mood, style_map["serenity_quran"])
    neg_prompt = SHARIA_NEGATIVE_BASE
    if not CINEMA_AVATAR_MODE:
        neg_prompt = "3d render, cgi, unreal engine, plastic, " + neg_prompt
    if not allow_animals:
        neg_prompt = NO_ANIMALS_NEGATIVE + neg_prompt
    if not allow_humans:
        neg_prompt = NO_HUMANS_NEGATIVE + neg_prompt

    base_seed = int(hashlib.md5(shot_id.encode("utf-8")).hexdigest()[:8], 16) % 2147483000
    max_ai_draws = max(0, int(os.getenv("MAX_AI_DRAWS_PER_EP", "24")))
    with _STATE_LOCK:
        can_draw = (os.getenv("AI_DRAW_FIRST", "1") == "1") and (_RUNTIME_STATE["ai_draws_count"] < max_ai_draws)

    if can_draw:
        full_prompt = f"{expected_scene}, {style_suffix}"
        if shot.get("is_hero_climax") and _call_deapi_video(full_prompt, base_seed, out_vid, target_dur=target_dur) and _verify_video_motion(out_vid):
            frames = _extract_video_frames(out_vid, max_frames=4)
            bad = False
            if frames:
                if _frames_have_burned_text(frames) or ((not allow_humans) and _frames_have_human(frames)):
                    bad = True
                else:
                    ok_v, reason = _vision_guard_video_grid(frames, allow_humans, allow_animals, expected_scene, narration_ar, mood=mood)
                    if not ok_v:
                        bad = True
                        print(f"   🛡️ Video Guard رفض deAPI {shot_id}: {reason}", flush=True)
                shutil.rmtree(frames[0].parent, ignore_errors=True)
            if not bad:
                with _STATE_LOCK:
                    _RUNTIME_STATE["ai_draws_count"] += 1
                _store_clip_to_bank(
                    out_vid,
                    shot.get("draw_tag") or f"story_{shot_id}",
                    origin="ai_drawn",
                    sfx_profile=shot.get("sfx_type", "none"),
                    source="deapi_ltx25",
                    keywords_ar=shot.get("keywords_ar", narration_ar[:120]),
                    prompt_en=expected_scene[:260],
                )
                return out_vid, False
            out_vid.unlink(missing_ok=True)

        for attempt in range(2):
            seed = base_seed + attempt * 7919
            p_draw = f"{expected_scene}, {style_suffix}"

            generated = (
                _call_zerogpu_image(p_draw, neg_prompt, seed, out_img)
                or _call_gemini_image(p_draw, out_img)
                or _call_nvidia_nim_image(p_draw, out_img)
                or _call_hf_inference_image(p_draw, neg_prompt, out_img)
                or _call_ai_horde_image(p_draw, neg_prompt, seed, out_img)
            )
            if generated:
                ok, reason = _vision_guard_check(
                    out_img,
                    allow_humans=allow_humans,
                    allow_animals=allow_animals,
                    expected_scene=expected_scene,
                    narration_ar=narration_ar,
                    require_gemini=(not CINEMA_AVATAR_MODE),
                )
                if ok and not _frames_have_burned_text([out_img]):
                    with _STATE_LOCK:
                        _RUNTIME_STATE["ai_draws_count"] += 1
                    return out_img, True
                print(f"   🛡️ Vision Guard رفض رسم {shot_id} (محاولة {attempt+1}): {reason}", flush=True)
                out_img.unlink(missing_ok=True)

    bank_stock, _ = _pull_from_bank_by_origins(shot, ("stock",), out_vid)
    if bank_stock:
        return bank_stock, False

    stock_res = _fallback_stock_media(
        shot.get("fallback_query", "waterfall forest" if CINEMA_AVATAR_MODE else "desert canyon sunset"),
        allow_humans=allow_humans,
        allow_animals=allow_animals,
        expected_scene=expected_scene,
        narration_ar=narration_ar,
        out_vid_path=out_vid,
        used_urls=used_urls,
        shot=shot,
    )
    if stock_res:
        return stock_res, False

    _make_animated_atmospheric_video(out_vid, mood, base_seed, duration=target_dur)
    return out_vid, False


def try_upgrade_hero_i2v(
    media_path: Path,
    shot: dict,
    shot_id: str,
    target_dur: float,
    W: int,
    H: int,
    work_dir: Path,
) -> Path | None:
    if media_path.suffix.lower() == ".mp4":
        return media_path
    if os.getenv("ENABLE_HERO_I2V", "1") != "1" or not _ensure_gradio_available():
        return None
    with _STATE_LOCK:
        if _RUNTIME_STATE["zerogpu_i2v_exhausted"] or _RUNTIME_STATE["i2v_disabled"]:
            return None

    cached_i2v = _cache_root() / f"hero_i2v_{shot_id}_{W}x{H}.mp4"
    if _share_enabled() and cached_i2v.exists() and cached_i2v.stat().st_size > 25000:
        return cached_i2v

    mood = shot.get("mood", "ancient_civilization")
    allow_humans = bool(shot.get("allow_humans", False))
    allow_animals = bool(shot.get("allow_animals", False))
    expected_scene = str(shot.get("prompt_en", ""))
    narration_ar = str(shot.get("narration_ar", ""))

    out_mp4 = cached_i2v if _share_enabled() else (work_dir / f"hero_i2v_{shot_id}.mp4")
    shot_motion = str(shot.get("motion_en") or "").strip()
    motion_prompt = (
        f"{shot_motion}, strictly preserve existing landscape and objects without morphing or spawning new objects, 24fps"
        if shot_motion else
        "steady smooth cinema camera glide over the exact existing landscape, keeping all solid structures stable without spawning new objects, 24fps"
    )

    neg = SHARIA_NEGATIVE_BASE
    if not allow_animals:
        neg = NO_ANIMALS_NEGATIVE + neg
    if not allow_humans:
        neg = NO_HUMANS_NEGATIVE + neg

    attempts_for_shot = 0
    max_attempts_per_shot = 6

    for space_id in _DEFAULT_I2V_SPACES:
        with _STATE_LOCK:
            if (
                attempts_for_shot >= max_attempts_per_shot
                or _RUNTIME_STATE["i2v_disabled"]
                or _RUNTIME_STATE["zerogpu_i2v_exhausted"]
            ):
                break
            if space_id in _RUNTIME_STATE["bad_spaces"]:
                continue

        tok_candidates = _get_hf_tokens_pool() + [None]
        for tok in tok_candidates:
            if attempts_for_shot >= max_attempts_per_shot:
                break
            with _STATE_LOCK:
                if _RUNTIME_STATE["i2v_disabled"] or _RUNTIME_STATE["zerogpu_i2v_exhausted"]:
                    break

            client = _get_gradio_client(space_id, tok)
            if not client:
                if tok is None:
                    break
                continue

            ep_name, kwargs = _build_gradio_kwargs(
                space_id, motion_prompt, neg, 42, W, H, image_file=media_path, target_dur=target_dur
            )
            if not ep_name:
                with _STATE_LOCK:
                    _RUNTIME_STATE["bad_spaces"].add(space_id)
                break

            attempts_for_shot += 1

            def _invoke(cl=client, kw=kwargs, ep=ep_name):
                return cl.predict(**kw, api_name=ep)

            ex = ThreadPoolExecutor(max_workers=1)
            try:
                try:
                    res = ex.submit(_invoke).result(timeout=120)
                except Exception as e1:
                    m_max = re.search(r"maximum\s+value\s+([\d.]+)", str(e1), re.I)
                    if m_max:
                        cap_v = float(m_max.group(1))
                        for dk in list(kwargs.keys()):
                            if "duration" in dk.lower() and isinstance(kwargs[dk], (int, float)):
                                kwargs[dk] = cap_v
                        res = ex.submit(_invoke).result(timeout=120)
                    else:
                        raise
                vid = _extract_media_path(res, work_dir, f"raw_i2v_{shot_id}")
                if vid and vid.exists() and vid.stat().st_size > 25000:
                    raw_dur = max(3.0, _get_vid_dur(vid) or 5.0)
                    vf = (
                        f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},"
                        f"unsharp=5:5:0.35:5:5:0.0,fps={CINEMA_FPS},settb=AVTB,"
                        f"eq=contrast=1.05:saturation=1.08,vignette=PI/7,format=yuv420p,setsar=1"
                    )
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-i", str(vid),
                            "-t", f"{max(raw_dur, min(15.0, target_dur)):.3f}", "-vf", vf,
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(out_mp4),
                        ],
                        check=True, capture_output=True, timeout=90,
                    )
                    if out_mp4.exists() and out_mp4.stat().st_size > 20000 and _verify_video_motion(out_mp4):
                        frames = _extract_video_frames(out_mp4, max_frames=4)
                        grid_ok = True
                        grid_reason = "ok"
                        if frames:
                            if _frames_have_burned_text(frames) or ((not allow_humans) and _frames_have_human(frames)):
                                grid_ok, grid_reason = False, "post_i2v_text_or_human"
                            else:
                                grid_ok, grid_reason = _vision_guard_video_grid(
                                    frames, allow_humans, allow_animals, expected_scene, narration_ar, mood=mood
                                )
                            shutil.rmtree(frames[0].parent, ignore_errors=True)

                        if not grid_ok:
                            print(f"   🛡️🚫 رُفض فيديو I2V {shot_id} بعد التحريك ({grid_reason})", flush=True)
                            out_mp4.unlink(missing_ok=True)
                            break

                        with _STATE_LOCK:
                            _RUNTIME_STATE["i2v_consecutive_fails"] = 0
                        print(f"   🎞️✅ تحوّلت الرسمة {shot_id} إلى فيديو AI ({_get_vid_dur(out_mp4):.1f}ث) عبر {space_id}", flush=True)
                        _store_clip_to_bank(
                            out_mp4,
                            shot.get("draw_tag") or f"story_{shot_id}",
                            origin="ai_drawn",
                            sfx_profile=shot.get("sfx_type", "none"),
                            source=f"hf:{space_id}",
                            keywords_ar=shot.get("keywords_ar", narration_ar[:120]),
                            prompt_en=expected_scene[:260],
                        )
                        return out_mp4
                    out_mp4.unlink(missing_ok=True)
                else:
                    print(f"   ⚠️ I2V لم يُرجع فيديو ({space_id} -> {ep_name})", flush=True)
                    with _STATE_LOCK:
                        _RUNTIME_STATE["bad_spaces"].add(space_id)
                    break
            except FuturesTimeoutError:
                print(f"   ⏱️ I2V timeout ({space_id})", flush=True)
                break
            except Exception as e:
                msg = str(e).lower()
                if any(k in msg for k in _QUOTA_ERR_KEYS):
                    if tok is not None:
                        if "401" in msg and not _is_hf_token_valid(tok):
                            _mark_hf_token_exhausted(tok, "invalid_token")
                        elif any(q in msg for q in ("quota", "runs limit", "exceeded", "too many requests", "rate limit")):
                            _mark_hf_token_exhausted(tok, "I2V quota")
                        else:
                            print(f"   ⚠️ I2V space auth ({space_id}): {str(e)[:80]}", flush=True)
                            with _STATE_LOCK:
                                _RUNTIME_STATE["bad_spaces"].add(space_id)
                            break
                        continue
                    with _STATE_LOCK:
                        _RUNTIME_STATE["zerogpu_i2v_exhausted"] = True
                    return None
                print(f"   ⚠️ I2V فشل ({space_id}): {str(e)[:90]}", flush=True)
                with _STATE_LOCK:
                    _RUNTIME_STATE["bad_spaces"].add(space_id)
                break
            finally:
                ex.shutdown(wait=False, cancel_futures=True)

    with _STATE_LOCK:
        _RUNTIME_STATE["i2v_consecutive_fails"] += 1
        if _RUNTIME_STATE["i2v_consecutive_fails"] >= 8:
            _RUNTIME_STATE["i2v_disabled"] = True
            print("   ⏭️ إيقاف محاولات I2V مؤقتاً — التبديل للفيديو الحي / محرك 3D Depth.", flush=True)
    return None


def _pad_video_to_duration(src_mp4: Path, out_mp4: Path, target_dur: float, W: int, H: int):
    tmp_p = out_mp4.with_suffix(".padtmp.mp4")
    vf = (
        f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"fps={CINEMA_FPS},settb=AVTB,tpad=stop_mode=clone:stop_duration={max(2.0, target_dur):.2f},format=yuv420p,setsar=1"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4),
            "-vf", vf, "-t", f"{target_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(tmp_p),
        ],
        check=True, capture_output=True, timeout=120,
    )
    shutil.move(str(tmp_p), str(out_mp4))


def _render_seamless_video_subclip(
    src_vid: Path,
    out_mp4: Path,
    render_dur: float,
    W: int,
    H: int,
    fallback_img: Path | None = None,
    move: str = "dolly_in",
    seed: int = 42,
):
    vf_base = (
        f"scale={W}:{H}:flags=lanczos:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"fps={CINEMA_FPS},settb=AVTB,format=yuv420p,setsar=1"
    )
    vid_dur = _get_vid_dur(src_vid)

    if vid_dur >= (render_dur - 0.10):
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_vid),
                "-t", f"{render_dur:.3f}", "-vf", vf_base,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
            ],
            check=True, capture_output=True, timeout=120,
        )
        if out_mp4.exists() and _get_vid_dur(out_mp4) < (render_dur - 0.08):
            _pad_video_to_duration(out_mp4, out_mp4, render_dur, W, H)
        return

    if 0.8 <= vid_dur and render_dur <= (vid_dur * 1.65):
        pts_factor = (render_dur + 0.15) / vid_dur
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_vid),
                "-vf", f"setpts={pts_factor:.4f}*PTS,framerate=fps={CINEMA_FPS},{vf_base},tpad=stop_mode=clone:stop_duration=2",
                "-t", f"{render_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
            ],
            check=True, capture_output=True, timeout=120,
        )
        return

    last_jpg = out_mp4.with_suffix(".last_kf.jpg")
    part1 = out_mp4.with_suffix(".p1.mp4")
    part2 = out_mp4.with_suffix(".p2.mp4")
    try:
        if _extract_last_frame(src_vid, last_jpg) and vid_dur >= 1.2:
            fade_d = min(0.45, vid_dur * 0.20)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_vid),
                    "-vf", f"setpts=1.50*PTS,framerate=fps={CINEMA_FPS},{vf_base}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(part1),
                ],
                check=True, capture_output=True, timeout=120,
            )
            p1_dur = _get_vid_dur(part1)
            offset = min(render_dur - 0.80, p1_dur - fade_d - 0.20)
            tail_needed = render_dur - offset
            if offset >= 1.0 and tail_needed >= 0.8 and p1_dur >= (offset + fade_d + 0.12):
                _animate_keyframe_cinematic(last_jpg, part2, tail_needed + 0.35, W, H, move, seed)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error", "-i", str(part1), "-i", str(part2),
                        "-filter_complex", f"[0:v]settb=AVTB[a];[1:v]settb=AVTB[b];[a][b]xfade=transition=dissolve:duration={fade_d:.3f}:offset={offset:.3f}[v]",
                        "-map", "[v]", "-t", f"{render_dur:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-an", str(out_mp4),
                    ],
                    check=True, capture_output=True, timeout=120,
                )
                if out_mp4.exists() and _get_vid_dur(out_mp4) >= (render_dur - 0.10):
                    return
    except Exception:
        pass
    finally:
        last_jpg.unlink(missing_ok=True)
        part1.unlink(missing_ok=True)
        part2.unlink(missing_ok=True)

    pts_f = min(1.65, max(1.0, render_dur / max(1.0, vid_dur)))
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_vid),
            "-vf", f"setpts={pts_f:.3f}*PTS,framerate=fps={CINEMA_FPS},{vf_base},tpad=stop_mode=clone:stop_duration={max(2.0, render_dur):.2f}",
            "-t", f"{render_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_mp4),
        ],
        check=True, capture_output=True, timeout=120,
    )


def prepare_and_render_episode_chunks(
    meta: dict,
    plan: dict,
    W: int,
    H: int,
    work_dir: Path,
) -> dict[tuple[int, int], Path]:
    _check_hf_token_once()
    segments = meta.get("segments", [])
    used_urls = set()
    plan_key = plan["plan_key"]
    ep_anchor = plan["episode_anchor"]

    jobs: list[tuple[int, int, int, dict, str, bool]] = []
    for seg_idx, seg in enumerate(segments):
        stype = seg.get("type", "narration")
        is_quran = (stype == "quran")
        for c_idx, chunk in enumerate(seg.get("chunks", [])):
            c_dur = float(chunk.get("duration", 0))
            if c_dur <= 0:
                continue
            shots = plan["chunks"].get(f"{seg_idx}_{c_idx}", [])
            for s_idx, sh in enumerate(shots):
                shot_id = f"{plan_key}_{seg_idx}_{c_idx}_{s_idx}"
                jobs.append((seg_idx, c_idx, s_idx, sh, shot_id, is_quran))

    print(f"🎨 تجهيز {len(jobs)} مشهد فيديو (10-15 ثانية للأمام فقط | بدون تكرار أو عكس)...", flush=True)
    shot_assets: dict[tuple[int, int, int], dict] = {}
    i2v_candidates: list[tuple[int, int, int, float]] = []

    def _run_shot_job(job):
        seg_idx, c_idx, s_idx, sh, shot_id, is_quran = job
        media_path, needs_i2v = generate_and_guard_shot(sh, ep_anchor, shot_id, work_dir, used_urls)
        return seg_idx, c_idx, s_idx, sh, shot_id, is_quran, media_path, needs_i2v

    with ThreadPoolExecutor(max_workers=3) as pool_ex:
        for seg_idx, c_idx, s_idx, sh, shot_id, is_quran, media_path, needs_i2v in pool_ex.map(_run_shot_job, jobs):
            is_mp4 = media_path.suffix.lower() == ".mp4"
            shot_assets[(seg_idx, c_idx, s_idx)] = {
                "shot": sh,
                "shot_id": shot_id,
                "media_path": media_path,
                "is_quran": is_quran,
                "i2v_path": media_path if is_mp4 else None,
                "has_real_motion": is_mp4,
            }
            if not is_mp4 and needs_i2v:
                i2v_candidates.append((seg_idx, c_idx, s_idx, float(sh["duration"])))

    i2v_candidates.sort(key=lambda c: (0 if shot_assets[(c[0], c[1], c[2])]["shot"].get("is_hero_climax") else 1, c[0], c[1], c[2]))

    max_i2v = max(2, int(os.getenv("MAX_HERO_I2V_SHOTS", "12")))
    max_i2v_sec = max(120, int(os.getenv("MAX_I2V_EPISODE_SEC", "720")))
    i2v_t0 = time.time()

    i2v_batch = i2v_candidates[:max_i2v]

    def _run_i2v_job(cand):
        seg_idx, c_idx, s_idx, sdur = cand
        if (time.time() - i2v_t0) >= max_i2v_sec or _RUNTIME_STATE["i2v_disabled"]:
            return cand, None
        asset = shot_assets[(seg_idx, c_idx, s_idx)]
        vid_p = try_upgrade_hero_i2v(
            asset["media_path"], asset["shot"], asset["shot_id"], sdur, W, H, work_dir
        )
        return cand, vid_p

    if i2v_batch:
        with ThreadPoolExecutor(max_workers=2) as i2v_ex:
            for cand, vid_p in i2v_ex.map(_run_i2v_job, i2v_batch):
                seg_idx, c_idx, s_idx, _ = cand
                asset = shot_assets[(seg_idx, c_idx, s_idx)]
                if vid_p:
                    asset["i2v_path"] = vid_p
                    asset["has_real_motion"] = True

    if os.getenv("PREFER_LIVE_VIDEO_ON_I2V_FAIL", "1") == "1" and os.getenv("ALLOW_STOCK_FALLBACK", "0") == "1":
        for key, asset in shot_assets.items():
            if asset["i2v_path"] is not None:
                continue
            sh = asset["shot"]
            shot_id = asset["shot_id"]
            live_mp4 = _cache_root() / f"live_fb_{shot_id}.mp4" if _share_enabled() else (work_dir / f"live_fb_{shot_id}.mp4")
            bank_stk, _ = _pull_from_bank_by_origins(sh, ("stock",), live_mp4)
            if bank_stk:
                asset["i2v_path"] = bank_stk
                asset["has_real_motion"] = True
                continue
            stk_res = _fallback_stock_media(
                sh.get("fallback_query", "waterfall forest" if CINEMA_AVATAR_MODE else "desert canyon sunset"),
                allow_humans=bool(sh.get("allow_humans", False)),
                allow_animals=bool(sh.get("allow_animals", False)),
                expected_scene=str(sh.get("prompt_en", "")),
                narration_ar=str(sh.get("narration_ar", "")),
                out_vid_path=live_mp4,
                used_urls=used_urls,
                shot=sh,
            )
            if stk_res and stk_res.exists():
                asset["i2v_path"] = stk_res
                asset["has_real_motion"] = True

    for asset in shot_assets.values():
        asset["shot"]["_has_real_motion"] = bool(asset.get("has_real_motion", False))

    chunk_bg_map: dict[tuple[int, int], Path] = {}

    for seg_idx, seg in enumerate(segments):
        for c_idx, chunk in enumerate(seg.get("chunks", [])):
            c_dur = float(chunk.get("duration", 0))
            if c_dur <= 0:
                continue
            shots = plan["chunks"].get(f"{seg_idx}_{c_idx}", [])
            if not shots:
                continue

            dur_sig = "_".join(f"{float(s['duration']):.2f}" for s in shots)
            cache_chunk_mp4 = _cache_root() / f"chunk_bg_{plan_key}_{seg_idx}_{c_idx}_{hashlib.md5(dur_sig.encode()).hexdigest()[:6]}_{W}x{H}.mp4"
            nomotion_flag = cache_chunk_mp4.with_suffix(".nomotion")

            if _share_enabled() and cache_chunk_mp4.exists() and abs(_get_vid_dur(cache_chunk_mp4) - c_dur) <= 0.08:
                chunk_bg_map[(seg_idx, c_idx)] = cache_chunk_mp4
                for sh in shots:
                    sh["_has_real_motion"] = not nomotion_flag.exists()
                continue

            anchor_txt = chunk.get("_plain_ar") or chunk.get("text", "")
            shots_scaled = _normalize_shot_durations([dict(s) for s in shots], c_dur, anchor_txt)
            n = len(shots_scaled)
            min_slot = min(s["duration"] for s in shots_scaled)
            fade_dur = min(0.45, min_slot * 0.30) if n > 1 else 0.0

            sub_clips: list[Path] = []
            chunk_has_motion = True
            for s_idx, sh in enumerate(shots_scaled):
                asset = shot_assets[(seg_idx, c_idx, s_idx)]
                if not asset.get("has_real_motion", False):
                    chunk_has_motion = False
                slot_dur = float(sh["duration"])
                render_dur = slot_dur + (fade_dur + 0.10 if s_idx < n - 1 else 0.0)
                sub_mp4 = work_dir / f"sub_{seg_idx}_{c_idx}_{s_idx}.mp4"
                seed_val = int(hashlib.md5(asset["shot_id"].encode("utf-8")).hexdigest()[:8], 16) % 99999

                if asset["i2v_path"]:
                    _render_seamless_video_subclip(
                        asset["i2v_path"], sub_mp4, render_dur, W, H,
                        move=sh.get("camera_move", "dolly_in"), seed=seed_val,
                    )
                elif asset["media_path"].exists():
                    _animate_keyframe_cinematic(
                        asset["media_path"], sub_mp4, render_dur, W, H,
                        sh.get("camera_move", "dolly_in"), seed_val,
                        mood=sh.get("mood", "serenity_quran" if CINEMA_AVATAR_MODE else "ancient_civilization"),
                        particles=("gold_motes" if CINEMA_AVATAR_MODE else sh.get("particles", "none")),
                    )
                else:
                    _make_animated_atmospheric_video(sub_mp4, sh.get("mood", "cosmic_awe"), seg_idx * 101 + c_idx, duration=render_dur)

                if sub_mp4.exists() and _get_vid_dur(sub_mp4) < (render_dur - 0.06):
                    _pad_video_to_duration(sub_mp4, sub_mp4, render_dur, W, H)
                sub_clips.append(sub_mp4)

            final_chunk_bg = cache_chunk_mp4 if _share_enabled() else (work_dir / f"chunk_bg_{seg_idx}_{c_idx}.mp4")

            if len(sub_clips) == 1:
                shutil.copy2(sub_clips[0], final_chunk_bg)
            else:
                inputs = []
                for sc in sub_clips:
                    inputs.extend(["-i", str(sc)])
                filters = [f"[{i}:v]fps={CINEMA_FPS},settb=AVTB[s{i}]" for i in range(len(sub_clips))]
                last_tag = "[s0]"
                offset = 0.0
                for k in range(len(sub_clips) - 1):
                    offset += float(shots_scaled[k]["duration"])
                    trans = XFADE_TYPES[(seg_idx + c_idx + k) % len(XFADE_TYPES)]
                    out_tag = "[vout]" if k == len(sub_clips) - 2 else f"[vx{k}]"
                    filters.append(f"{last_tag}[s{k+1}]xfade=transition={trans}:duration={fade_dur:.3f}:offset={offset:.3f}{out_tag}")
                    last_tag = out_tag

                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        *inputs,
                        "-filter_complex", ";".join(filters),
                        "-map", "[vout]",
                        "-t", f"{c_dur:.3f}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-an", str(final_chunk_bg),
                    ],
                    check=True, capture_output=True, timeout=180,
                )

            if final_chunk_bg.exists() and _get_vid_dur(final_chunk_bg) < (c_dur - 0.08):
                _pad_video_to_duration(final_chunk_bg, final_chunk_bg, c_dur, W, H)

            if _share_enabled() and not chunk_has_motion:
                try:
                    nomotion_flag.write_text("1", encoding="utf-8")
                except Exception:
                    pass

            chunk_bg_map[(seg_idx, c_idx)] = final_chunk_bg

    return chunk_bg_map


def _dl_audio_file(url: str, dest: Path, timeout: int = 16, min_bytes: int = 15000, max_bytes: int = 4_500_000) -> bool:
    try:
        t0, total = time.time(), 0
        r = requests.get(url, headers=UA_HEADER, timeout=(6, min(14, timeout)), stream=True)
        if r.status_code != 200:
            return False
        with open(dest, "wb") as f:
            for ch in r.iter_content(65536):
                if (time.time() - t0) > timeout:
                    return False
                total += len(ch)
                if total > max_bytes:
                    return False
                f.write(ch)
        return dest.exists() and dest.stat().st_size >= min_bytes
    except Exception:
        return False


def _measure_audio_stats(path: Path, af: str = "anull", max_sec: int = 60) -> tuple[float, float]:
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(path), "-t", str(max_sec), "-af", f"{af},volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
        )
        m1 = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        m2 = re.search(r"max_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return (float(m1.group(1)) if m1 else -99.0, float(m2.group(1)) if m2 else -99.0)
    except Exception:
        return -99.0, -99.0


def _measure_band_db(path: Path, af: str, max_sec: int = 25) -> float:
    return _measure_audio_stats(path, af, max_sec)[0]


def _passes_spectral_audit(path: Path) -> bool:
    mean_db, max_db = _measure_audio_stats(path, "anull", 15)
    mid_db = _measure_band_db(path, "highpass=f=220,lowpass=f=2600", 15)
    return mean_db > -50.0 and max_db <= 0.0 and mid_db > -44.0 and (max_db - mean_db) >= 4.2


def _local_halal_audio_audit(path: Path, sfx_profile: str) -> bool:
    low_db = _measure_band_db(path, "lowpass=f=320")
    mid_db = _measure_band_db(path, "highpass=f=220,lowpass=f=2600")
    high_db = _measure_band_db(path, "highpass=f=2800")
    if max(low_db, mid_db, high_db) < -50.0 or mid_db < -42.0:
        return False
    if sfx_profile in ("volcano", "earthquake", "thunder"):
        return low_db > -38.0 and (mid_db > -44.0 or low_db >= mid_db - 6.0)
    if sfx_profile == "hellfire":
        return low_db > -42.0 and mid_db > -40.0 and high_db > -52.0
    if sfx_profile in ("rain", "water_spring", "waterfall", "flood", "wind"):
        return mid_db > -44.0 and high_db > -56.0
    return True


def _meta_audio_ok(blob: str, prof: dict) -> bool:
    low = (blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL):
        return False
    if any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("forbidden", set())):
        return False
    req = prof.get("required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _gemini_audio_pure(audio_path: Path, sfx_profile: str, visual_brief: str) -> tuple[bool, bool]:
    if sfx_profile not in SFX_PROFILES:
        return False, False
    prof = SFX_PROFILES[sfx_profile]
    tmp_mp3 = audio_path.with_suffix(".gchk.mp3")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)],
            check=True, capture_output=True, timeout=20,
        )
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
            return False, True
        b64 = base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")
        res = _call_gemini_json(
            [
                {"text": (
                    f"Audit this audio strictly as a clean outdoor nature field recording for '{sfx_profile}' ({visual_brief[:120]}).\n"
                    f"RULES: has_music=true if music/instrument/singing/chime/bell/drum; has_speech=true if voice/speech; "
                    f"is_artificial_or_ai=true if synth/sine-wave/test-tone/AI/noise-gen/harsh clipping/studio; "
                    f"has_traffic_or_indoor=true if cars/city/tap/sink/indoor; matches_scene=true ONLY if clean real outdoor nature matching '{sfx_profile}'.\n"
                    'JSON: {"has_music": true, "has_speech": false, "is_artificial_or_ai": true, "has_traffic_or_indoor": false, "has_birds": false, "has_water": false, "has_fire": false, "matches_scene": false, "heard": "short"}'
                )},
                {"inline_data": {"mime_type": "audio/mpeg", "data": b64}},
            ],
            timeout=24, max_tokens=256,
        )
        if not isinstance(res, dict):
            return False, False
        if (
            res.get("has_music") is not False
            or res.get("has_speech") is not False
            or res.get("is_artificial_or_ai") is not False
            or res.get("has_traffic_or_indoor") is not False
            or res.get("matches_scene") is not True
        ):
            print(f"   🚫🎵 رُفض صوت ({sfx_profile}): {res.get('heard', res)}", flush=True)
            return False, True
        if (
            (not prof["allow_birds"] and res.get("has_birds") is not False)
            or (not prof["allow_water"] and res.get("has_water") is not False)
            or (not prof["allow_fire"] and res.get("has_fire") is not False)
        ):
            print(f"   🚫🔊 رُفض صوت متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True)
            return False, True
        print(f"   ✅🔊 صوت طبيعي نقي ({sfx_profile}): {res.get('heard', '')}", flush=True)
        return True, True
    except Exception:
        return False, False
    finally:
        tmp_mp3.unlink(missing_ok=True)


def _fetch_sfx_sample(
    sfx_profile: str,
    visual_brief: str,
    work_dir: Path,
    sfx_cache_dir: Path,
    _visited: set[str] | None = None,
) -> Path | None:
    if not sfx_profile or sfx_profile == "none" or sfx_profile not in SFX_PROFILES:
        return None
    cached_wav = sfx_cache_dir / f"sfx_verified_v2_{sfx_profile}.wav"
    if cached_wav.exists() and cached_wav.stat().st_size > 20000:
        return cached_wav

    visited = set(_visited or set()) | {sfx_profile}
    prof = SFX_PROFILES[sfx_profile]
    paf = prof.get("post_af", "anull")
    min_mid_db = -48.0 if sfx_profile in ("wind", "thunder", "volcano", "earthquake") else -42.0
    sfx_t0, checked, local_backup = time.time(), 0, None
    norm_af = (
        f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-36dB,"
        f"areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-38dB,areverse,"
        f"{paf},aresample=24000,aformat=channel_layouts=mono,loudnorm=I=-22:TP=-3.0:LRA=9"
    )
    print(f"   🔊 جاري جلب صوت طبيعي نقي ({sfx_profile})...", flush=True)

    fs_key = (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()
    if fs_key and prof.get("queries"):
        for q in prof["queries"]:
            if checked >= 8 or (time.time() - sfx_t0) > 32:
                break
            try:
                r = requests.get(
                    "https://freesound.org/apiv2/search/text/",
                    params={"query": q, "filter": "duration:[4 TO 180]", "sort": "downloads_desc", "fields": "id,name,previews,tags,description", "page_size": 35, "token": fs_key},
                    timeout=12,
                )
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if checked >= 8 or (time.time() - sfx_t0) > 32:
                        break
                    blob = f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}"
                    pv = (s.get("previews") or {}).get("preview-hq-mp3", "")
                    if pv and _meta_audio_ok(blob, prof):
                        checked += 1
                        rm = work_dir / f"fs_{sfx_profile}_{s['id']}.mp3"
                        cw = work_dir / f"sfx_{sfx_profile}_tmp.wav"
                        if _dl_audio_file(pv, rm) and _get_vid_dur(rm) >= 3.5 and _passes_spectral_audit(rm):
                            ok_p, gem_ok = _gemini_audio_pure(rm, sfx_profile, visual_brief)
                            if ok_p or (not gem_ok and _local_halal_audio_audit(rm, sfx_profile)):
                                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(rm), "-af", norm_af, str(cw)], check=True, capture_output=True, timeout=25)
                                rm.unlink(missing_ok=True)
                                if cw.exists() and cw.stat().st_size > 20000 and _get_vid_dur(cw) >= 3.0 and _measure_band_db(cw, "highpass=f=220,lowpass=f=2600") > min_mid_db:
                                    if ok_p:
                                        shutil.copy2(cw, cached_wav)
                                        print(f"   ✅🔊 مؤثر Freesound موثق ({sfx_profile} id={s['id']})", flush=True)
                                        return cached_wav
                                    local_backup = cw
                        rm.unlink(missing_ok=True)
            except Exception:
                continue

    if (time.time() - sfx_t0) <= 38 and (prof.get("wiki_cats") or prof.get("wiki_queries")):
        cands = []
        for cat in prof.get("wiki_cats", []):
            try:
                r = requests.get(
                    "https://commons.wikimedia.org/w/api.php",
                    headers=UA_HEADER,
                    params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"},
                    timeout=10,
                )
                for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                    ii = (pg.get("imageinfo") or [{}])[0]
                    cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                    mime = str(ii.get("mime") or "").lower()
                    if _meta_audio_ok(f"{pg.get('title', '')} {cats_t}", prof) and (mime.startswith("audio/") or "ogg" in mime) and 25_000 <= int(ii.get("size") or 0) <= 4_500_000:
                        cands.append((ii["url"], pg.get("title", "")))
            except Exception:
                pass
        if len(cands) < 3:
            for wq in prof.get("wiki_queries", [])[:2]:
                try:
                    r = requests.get(
                        "https://commons.wikimedia.org/w/api.php",
                        headers=UA_HEADER,
                        params={"action": "query", "generator": "search", "gsrsearch": f"{wq} filetype:audio", "gsrnamespace": "6", "gsrlimit": "15", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "20", "format": "json"},
                        timeout=10,
                    )
                    for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                        ii = (pg.get("imageinfo") or [{}])[0]
                        cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                        mime = str(ii.get("mime") or "").lower()
                        if _meta_audio_ok(f"{pg.get('title', '')} {cats_t}", prof) and (mime.startswith("audio/") or "ogg" in mime) and 25_000 <= int(ii.get("size") or 0) <= 4_500_000:
                            cands.append((ii["url"], pg.get("title", "")))
                except Exception:
                    pass
        cands = list(dict.fromkeys(cands))
        random.shuffle(cands)
        for idx, (url, wtitle) in enumerate(cands[:4]):
            if (time.time() - sfx_t0) > 44:
                break
            ra = work_dir / f"wk_{sfx_profile}_{idx}"
            cw = work_dir / f"sfx_{sfx_profile}_wk.wav"
            try:
                if _dl_audio_file(url, ra) and _get_vid_dur(ra) >= 3.5 and _passes_spectral_audit(ra):
                    ok_p, gem_ok = _gemini_audio_pure(ra, sfx_profile, visual_brief)
                    if ok_p or (not gem_ok and _local_halal_audio_audit(ra, sfx_profile)):
                        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ra), "-af", norm_af, str(cw)], check=True, capture_output=True, timeout=30)
                        ra.unlink(missing_ok=True)
                        if cw.exists() and cw.stat().st_size > 20000 and _get_vid_dur(cw) >= 3.0 and _measure_band_db(cw, "highpass=f=220,lowpass=f=2600") > min_mid_db:
                            if ok_p:
                                shutil.copy2(cw, cached_wav)
                                print(f"   ✅🔊 مؤثر Wikimedia موثق ({sfx_profile} {wtitle[:36]})", flush=True)
                                return cached_wav
                            local_backup = local_backup or cw
            except Exception:
                pass
            ra.unlink(missing_ok=True)

    if local_backup and local_backup.exists():
        shutil.copy2(local_backup, cached_wav)
        print(f"   ✅🔊 قُبل مؤثر طبيعي بالتدقيق المحلي ({sfx_profile})", flush=True)
        return cached_wav

    if len(visited) <= 2:
        for fb_sfx in SFX_FALLBACK_CHAIN.get(sfx_profile, []):
            if fb_sfx not in visited:
                fb_wav = _fetch_sfx_sample(fb_sfx, visual_brief, work_dir, sfx_cache_dir, visited)
                if fb_wav and fb_wav.exists():
                    shutil.copy2(fb_wav, cached_wav)
                    return cached_wav
    return None


def _render_seamless_sfx_span(smp: Path, dur: float, gain: float, out_wav: Path):
    d_smp = max(0.5, _get_vid_dur(smp) or 4.0)
    fade_io = f"afade=t=in:st=0:d=0.30:curve=hsin,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35:curve=hsin"
    if d_smp >= dur + 0.10:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(smp), "-t", f"{dur:.3f}", "-af", f"volume={gain:.2f},{fade_io},aresample=24000,aformat=channel_layouts=mono", str(out_wav)],
            check=True, capture_output=True, timeout=30,
        )
        return
    cf = min(0.45, max(0.15, d_smp * 0.15))
    reps = min(26, max(2, math.ceil((dur + 0.8) / max(0.8, d_smp - cf))))
    in_args = [a for _ in range(reps) for a in ("-i", str(smp))]
    fc_parts, prev = [], "[0:a]"
    for k in range(1, reps):
        nxt = f"[cf{k}]" if k < reps - 1 else "[joined]"
        fc_parts.append(f"{prev}[{k}:a]acrossfade=d={cf:.2f}:c1=tri:c2=tri{nxt};")
        prev = f"[cf{k}]"
    fc_parts.append(f"[joined]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume={gain:.2f},{fade_io},aresample=24000,aformat=channel_layouts=mono[out]")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", *in_args, "-filter_complex", "".join(fc_parts), "-map", "[out]", str(out_wav)],
        check=True, capture_output=True, timeout=45,
    )


def build_halal_ambient_mix(meta: dict, plan: dict, voice_audio_path: str, work_dir: Path) -> str:
    if os.getenv("ENABLE_HALAL_SFX", "1") != "1":
        return voice_audio_path
    try:
        total_dur = _get_vid_dur(Path(voice_audio_path))
        if total_dur <= 1.0:
            return voice_audio_path

        enable_quran_sfx = os.getenv("ENABLE_QURAN_SFX", "1") == "1"
        sfx_cache_dir = _cache_root() / f"sfx_{plan['plan_key']}"
        sfx_cache_dir.mkdir(parents=True, exist_ok=True)

        spans: list[dict] = []
        for seg_idx, seg in enumerate(meta.get("segments", [])):
            stype = seg.get("type", "")
            is_card = stype in ("cta", "outro", "hadith", "fiqh", "adhkar", "dua")
            is_quran = (stype == "quran")
            for c_idx, chunk in enumerate(seg.get("chunks", [])):
                c_dur = float(chunk.get("duration", 0))
                if c_dur <= 0:
                    continue
                shots = plan["chunks"].get(f"{seg_idx}_{c_idx}", [])
                if not shots:
                    shots = [{"duration": c_dur, "sfx_type": "none", "prompt_en": "", "_has_real_motion": False}]
                for sh in shots:
                    sd = float(sh.get("duration", c_dur / len(shots)))
                    has_motion = bool(sh.get("_has_real_motion", True))
                    if is_card or (is_quran and not enable_quran_sfx) or (not has_motion):
                        ap = "none"
                    else:
                        ap = _normalize_sfx_profile(str(sh.get("sfx_type") or "none"), sh.get("mood", ""))
                    vol = 0.12 if is_quran else 0.09
                    if spans and spans[-1]["ap"] == ap and abs(spans[-1]["vol"] - vol) < 0.01 and (spans[-1]["dur"] + sd) <= 28.0:
                        spans[-1]["dur"] += sd
                    else:
                        spans.append({"ap": ap, "dur": sd, "vol": vol, "brief": str(sh.get("prompt_en", ""))[:120]})

        if not spans:
            return voice_audio_path

        diff_t = total_dur - sum(sp["dur"] for sp in spans)
        if spans:
            spans[-1]["dur"] = max(0.3, spans[-1]["dur"] + diff_t)

        wavs: list[Path] = []
        active_spans = 0
        with _SFX_LOCK:
            for i, sp in enumerate(spans):
                dur, ap, vol = sp["dur"], sp["ap"], sp["vol"]
                out_w = work_dir / f"sfx_span_{i}.wav"
                smp = _fetch_sfx_sample(ap, sp["brief"], work_dir, sfx_cache_dir) if ap != "none" else None
                if smp and smp.exists():
                    active_spans += 1
                    gain = SFX_PROFILES[ap].get("gain", 1.0) * vol
                    _render_seamless_sfx_span(smp, dur, gain, out_w)
                else:
                    subprocess.run(
                        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono:d={dur:.3f}", str(out_w)],
                        check=True, capture_output=True, timeout=20,
                    )
                wavs.append(out_w)

        if active_spans == 0:
            print("   🔇 لا توجد مشاهد بصوت نشط — الحفاظ على الصوت الصافي.", flush=True)
            return voice_audio_path

        full_sfx = work_dir / "halal_natural_sfx_full.wav"
        concat_txt = work_dir / "sfx_concat.txt"
        concat_txt.write_text("\n".join(f"file '{w.resolve()}'" for w in wavs), encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-t", f"{total_dur:.3f}", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(full_sfx)],
            check=True, capture_output=True, timeout=60,
        )

        mixed_wav = work_dir / "voice_plus_natural_sfx.wav"
        fc = (
            "[0:a]loudnorm=I=-16:TP=-2.0:LRA=11,aresample=24000,aformat=channel_layouts=mono[v];"
            "[1:a]highpass=f=100,lowpass=f=4800,equalizer=f=2000:t=q:w=1.2:g=-4.5,aresample=24000,aformat=channel_layouts=mono[s];"
            "[v][s]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_audio_path), "-i", str(full_sfx), "-filter_complex", fc, "-map", "[aout]", "-t", f"{total_dur:.3f}", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(mixed_wav)],
            check=True, capture_output=True, timeout=120,
        )
        if mixed_wav.exists() and mixed_wav.stat().st_size > 15000:
            print(f"   🔊✅ تم مزج المؤثرات الطبيعية الخفيفة بنجاح ({active_spans}/{len(spans)} مقطعاً نشطاً).", flush=True)
            return str(mixed_wav)
    except Exception as e:
        print(f"   ⚠️ تعذر خلط المؤثر الطبيعي (سيبقى الصوت الصافي): {str(e)[:90]}", flush=True)
    return voice_audio_path
