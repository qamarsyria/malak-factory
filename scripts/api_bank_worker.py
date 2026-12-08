#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
المصنع الهجين المتكامل لـ «ملاك المعرفة»:
1) يستورد شرائح طبيعة وكوارث وفضاء قوية خالية تماماً من الكتابات والأشخاص (Pixabay + NASA + Pexels)
   مع فحص OpenCV لمنع أي شخص/وجه + فحص Tesseract/OpenCV لمنع أي نص مطبوع + فحص حدة/ظلام مشاهد الغضب.
2) يولّد المشاهد الإعجازية ومشاهد العذاب والغضب وسفينة نوح وأسماء الله والنبي ﷺ بالخط القرآني المذهّب.
3) يدعم API_REBUILD_WRATH=1 لاستبدال شرائح العذاب والغضب القديمة الضعيفة بشرائح سينمائية مرعبة.
4) يضيف صوتاً طبيعياً نقياً لكل شريحة (بدون موسيقى أو كلام) عبر: MMAudio -> Freesound API -> Wikimedia Audio.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import bank_manifest
import telegram_bank

try:
    import bank_extra_catalog
except Exception:
    bank_extra_catalog = None

try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY
except Exception:
    _CFG_PIXABAY_KEY = ""
    _CFG_FREESOUND_KEY = ""

try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/2.1 (https://github.com/qamarsyria/malak-factory)"}

DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(40, int(os.getenv("API_BANK_BATCH_SIZE", "12"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_SACRED = os.getenv("API_REBUILD_SACRED", "0").strip().lower() in ("1", "true", "yes")
REBUILD_WRATH = os.getenv("API_REBUILD_WRATH", "0").strip().lower() in ("1", "true", "yes")
ENABLE_SYNC_AUDIO = os.getenv("API_ENABLE_SYNC_AUDIO", "1").strip().lower() in ("1", "true", "yes")
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

HF_I2V_SPACES = [
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "dream2589632147/Dream-wan2-2-faster-Pro",
    "multimodalart/wan2-1-fast",
    "KingNish/wan2-2-fast",
]
HF_T2V_SPACES = [
    "OpenKing/wan2-video-generation",
]
HF_V2A_SPACES = [
    "hkchengrex/MMAudio",
    "tencent/HunyuanVideo-Foley",
    "LPDoctor/MMAudio",
]

# استعلامات قوية وحصرية (ممنوع bonfire / campfire التافهة في جهنم والغضب!)
STOCK_QUERY_MAP: dict[str, list[str]] = {
    "islamic_thunderstorm_saiqah": [
        "violent lightning strike dark night",
        "thunderstorm lightning bolt black clouds",
        "deadly storm lightning strike",
    ],
    "islamic_volcano_eruption": [
        "volcano lava eruption night",
        "exploding volcano magma ash",
        "flowing molten lava night dark",
    ],
    "islamic_tsunami_boiling_seas": [
        "giant dark tsunami ocean wave",
        "violent stormy ocean waves night",
        "monstrous sea wave storm",
    ],
    "islamic_saba_gardens_dam": [
        "raging flood water storm canyon",
        "violent flash flood river mud",
    ],
    "islamic_super_tornado_hurricane": [
        "terrifying dark tornado funnel storm",
        "violent hurricane storm vortex",
    ],
    "islamic_sandstorm_sarsar": [
        "apocalyptic desert sandstorm dust",
        "violent desert dust storm wind",
    ],
    "islamic_hud_wind_columns": [
        "desert canyon sandstorm wind",
        "red desert canyon storm rocks",
    ],
    "islamic_blizzard_hailstorm": [
        "violent snow blizzard storm night",
        "fierce winter snowstorm mountains",
    ],
    "islamic_earthquake_earth_split": [
        "mountain rockslide avalanche falling",
        "cracked dry earth canyon rocks",
    ],
    "islamic_mountains_crumbling": [
        "mountain avalanche rockslide dust",
        "falling cliff rocks landslide",
    ],
    "islamic_kingdom_ruins_collapse": [
        "ancient stone ruins storm clouds",
        "desert temple ruins dark sky",
    ],
    "islamic_cosmic_explosion": [
        "supernova explosion deep space",
        "cosmic nebula explosion stars",
    ],
    "islamic_stars_planets_collision": [
        "asteroid meteor impact space fire",
        "meteor shower dark space",
    ],
    "islamic_solar_flare_collapse": [
        "solar flare sun eruption space",
        "sun surface fire space",
    ],
    "islamic_pharaoh_palace": [
        "egypt temple columns sunset",
        "ancient sandstone temple pillars",
    ],
    "islamic_cave_sleepers": [
        "dark rocky mountain cave",
        "mountain cave entrance mist",
    ],
    "islamic_desert_spring": [
        "desert oasis spring water",
        "clear spring stream rocks",
    ],
    "islamic_stone_well": [
        "ancient stone water well desert",
        "desert oasis palm dusk",
    ],
    "islamic_uhud_mountain_archers": [
        "red desert mountains dawn",
        "rocky desert mountain peaks",
    ],
    "islamic_hudaybiyyah_tree_oath": [
        "solitary acacia tree desert",
        "desert tree sunset",
    ],
    "islamic_quran_night_qadr": [
        "starry night sky olive trees",
        "calm starry night milky way",
    ],
    "islamic_yusuf_egypt_granaries": [
        "golden wheat field wind",
        "nile river green reeds",
    ],
    "islamic_ayyub_healing_spring": [
        "mountain crystal spring water",
        "clear forest stream",
    ],
    "islamic_ibrahim_stars_moon_sun": [
        "moonlight starry desert night",
        "sunrise desert mountains",
    ],
    "islamic_ababil_elephant": [
        "dark flock birds storm sky",
        "swarm birds dark sky",
    ],
    "world_enchanted_forest": ["sunbeams green forest", "misty forest stream"],
    "world_crystal_waterfall": ["waterfall forest mist", "crystal waterfall"],
    "world_desert_oasis": ["desert oasis palm", "palm trees spring"],
    "world_desert_sunrise": ["desert dunes sunrise", "sand dunes wind"],
    "world_ocean_day": ["turquoise ocean waves", "crystal sea rocks"],
    "world_ocean_night": ["moonlight ocean night", "dark ocean waves night"],
    "world_starry_aurora": ["aurora northern lights", "milky way mountains"],
    "world_mosque_courtyard": ["mosque courtyard", "islamic architecture"],
    "world_tasbih_beads": ["prayer beads tasbih", "islamic beads"],
    "world_lantern_courtyard": ["islamic lantern night", "brass lantern glow"],
    "world_fruit_orchard": ["grapevine orchard", "pomegranate garden"],
    "world_golden_wheat": ["golden wheat wind", "wheat field sunset"],
    "world_rainy_mist": ["heavy rainstorm dark forest", "pouring rain storm"],
    "world_calm_river": ["calm river sunrise", "lotus flower river"],
    "world_volcano_canyon": ["volcano lava eruption night", "molten lava canyon"],
    "world_library_sunlit": ["open old book", "book pages wind"],
    "story_ant_leaf": ["ant leaf macro", "insect dew leaf"],
    "story_hoopoe_flight": ["bird flying oasis", "colorful bird branch"],
    "story_whale_ocean": ["whale underwater ocean", "humpback whale sea"],
    "story_elephants_valley": ["elephant savannah", "wild elephant"],
    "story_crow_hillside": ["black crow nature", "raven rocks"],
    "story_kitten_fountain": ["kitten garden", "tabby kitten"],
    "story_songbirds_garden": ["songbird blossoms", "small bird garden"],
    "story_dog_oasis": ["brown dog water", "dog nature"],
    "story_sheep_meadow": ["flock sheep meadow", "white sheep hills"],
    "story_camel_canyon": ["camel desert dunes", "camels desert"],
    "story_wooden_boat": ["wooden sailboat sea", "wooden boat water"],
    "story_fruit_picnic": ["dates figs basket", "pomegranates fruit"],
    "romance_puddle_lanterns": ["raindrops puddle night", "rain night lights"],
    "romance_rose_arch_rain": ["red roses raindrops", "blooming roses dew"],
}

# استعلامات تتطلب تصنيفاً عاماً بدل nature فقط (براكين/فضاء/نيران/مباني)
NON_NATURE_STOCK_TAGS = {
    "islamic_volcano_eruption", "islamic_cosmic_explosion",
    "islamic_stars_planets_collision", "islamic_solar_flare_collapse",
    "islamic_pharaoh_palace", "islamic_kingdom_ruins_collapse",
    "islamic_super_tornado_hurricane", "islamic_earthquake_earth_split",
    "islamic_mountains_crumbling", "world_volcano_canyon",
    "world_mosque_courtyard", "world_tasbih_beads", "world_lantern_courtyard",
    "world_library_sunlit", "story_wooden_boat", "story_fruit_picnic",
}

NASA_QUERY_MAP: dict[str, str] = {
    "islamic_cosmic_explosion": "supernova nebula",
    "islamic_stars_planets_collision": "asteroid galaxy collision",
    "islamic_solar_flare_collapse": "solar flare sdo",
    "world_starry_aurora": "aurora borealis space",
}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news",
    "graphic", "chart", "infographic", "lower third", "banner", "template",
    "promo", "typography", "letter", "word", "alphabet", "font", "subtitle",
    "caption", "sign", "neon sign", "billboard", "screen", "laptop", "phone",
    "animation", "cartoon", "3d", "render", "briefing", "interview", "press",
    "military", "army", "soldier", "exercise", "idf", "war", "weapon",
    "satellite", "radar", "map", "forecast", "reporter", "bonfire", "campfire",
    "fireplace", "candle", "bbq", "grill", "toy", "miniature", "model",
}

BAD_AUDIO_WORDS = {
    "music", "song", "singing", "melody", "guitar", "piano", "synth", "beat",
    "drum", "bass", "chord", "loop", "vocal", "speech", "talking", "voice", "choir",
    "violin", "flute", "orchestra", "instrumental",
}

MAGICAL_PALETTES = [
    "deep sapphire midnight sky with glowing golden crescent moon, reflective turquoise water, ornate golden brass lanterns and swirling golden stardust",
    "obsidian pitch-black velvet night with swirling ribbons of liquid metallic gold and silver silk, luminous crystal white blossoms and glittering dust",
    "lush sun-drenched ancient emerald forest stream with cascading crystal waterfalls, radiant sunbeams piercing mossy trees and electric-blue Morpho butterflies",
    "vibrant botanical sanctuary with magenta, coral-pink, amber and ivory blossoms, warm glowing lanterns and flying songbirds",
    "luminous golden-hour sunlit arched sanctuary with warm brass lantern, whirling ribbon of crimson-gold flower petals and glowing sunbeams",
    "iridescent turquoise crystal lagoon beneath shimmering emerald and violet aurora curtains, bioluminescent water ripples and floating lotus blossoms",
]

WRATH_KEYWORDS = (
    "hellfire", "zaqqum", "cosmic_explosion", "stars_planets", "solar_flare",
    "volcano", "earthquake", "mountains_crumbling", "tsunami", "tornado",
    "thunderstorm", "blizzard", "sandstorm", "ruins_collapse", "lut_upside",
    "qarun", "okhdood", "khandaq", "ark_flood", "sea_parting", "saba_gardens",
    "hud_wind", "yunus_whale", "sirat_bridge", "ababil",
)

ASMA_AR_MAP = {
    "allah": "ٱللَّهُ",
    "rahman": "ٱلرَّحْمَـٰنُ",
    "rahim": "ٱلرَّحِيمُ",
    "malik": "ٱلْمَلِكُ",
    "quddus": "ٱلْقُدُّوسُ",
    "salam": "ٱلسَّلَامُ",
    "mumin": "ٱلْمُؤْمِنُ",
    "muhaymin": "ٱلْمُهَيْمِنُ",
    "aziz": "ٱلْعَزِيزُ",
    "jabbar": "ٱلْجَبَّارُ",
    "mutakabbir": "ٱلْمُتَكَبِّرُ",
    "khaliq": "ٱلْخَالِقُ",
    "bari": "ٱلْبَارِئُ",
    "musawwir": "ٱلْمُصَوِّرُ",
    "ghaffar": "ٱلْغَفَّارُ",
    "qahhar": "ٱلْقَهَّارُ",
    "wahhab": "ٱلْوَهَّابُ",
    "razzaq": "ٱلرَّزَّاقُ",
    "fattah": "ٱلْفَتَّاحُ",
    "alim": "ٱلْعَلِيمُ",
    "qabid": "ٱلْقَابِضُ",
    "basit": "ٱلْبَاسِطُ",
    "khafid": "ٱلْخَافِضُ",
    "rafi": "ٱلرَّافِعُ",
    "muizz": "ٱلْمُعِزُّ",
    "mudhill": "ٱلْمُذِلُّ",
    "sami": "ٱلسَّمِيعُ",
    "basir": "ٱلْبَصِيرُ",
    "hakam": "ٱلْحَكَمُ",
    "adl": "ٱلْعَدْلُ",
    "latif": "ٱللَّطِيفُ",
    "khabir": "ٱلْخَبِيرُ",
    "halim": "ٱلْحَلِيمُ",
    "azim": "ٱلْعَظِيمُ",
    "ghafur": "ٱلْغَفُورُ",
    "shakur": "ٱلشَّكُورُ",
    "ali": "ٱلْعَلِيُّ",
    "kabir": "ٱلْكَبِيرُ",
    "hafiz": "ٱلْحَفِيظُ",
    "muqit": "ٱلْمُقِيتُ",
    "hasib": "ٱلْحَسِيبُ",
    "jalil": "ٱلْجَلِيلُ",
    "karim": "ٱلْكَرِيمُ",
    "raqib": "ٱلرَّقِيبُ",
    "mujib": "ٱلْمُجِيبُ",
    "wasi": "ٱلْوَاسِعُ",
    "hakim": "ٱلْحَكِيمُ",
    "wadud": "ٱلْوَدُودُ",
    "majid": "ٱلْمَجِيدُ",
    "baith": "ٱلْبَاعِثُ",
    "shahid": "ٱلشَّهِيدُ",
    "haqq": "ٱلْحَقُّ",
    "wakil": "ٱلْوَكِيلُ",
    "qawi": "ٱلْقَوِيُّ",
    "matin": "ٱلْمَتِينُ",
    "wali": "ٱلْوَلِيُّ",
    "hamid": "ٱلْحَمِيدُ",
    "muhsi": "ٱلْمُحْصِي",
    "mubdi": "ٱلْمُبْدِئُ",
    "muid": "ٱلْمُعِيدُ",
    "muhyi": "ٱلْمُحْيِي",
    "mumit": "ٱلْمُمِيتُ",
    "hayy": "ٱلْحَيُّ",
    "qayyum": "ٱلْقَيُّومُ",
    "wajid": "ٱلْوَاجِدُ",
    "wahid": "ٱلْوَاحِدُ",
    "ahad": "ٱلْأَحَدُ",
    "samad": "ٱلصَّمَدُ",
    "qadir": "ٱلْقَادِرُ",
    "muqtadir": "ٱلْمُقْتَدِرُ",
    "muqaddim": "ٱلْمُقَدِّمُ",
    "muakhkhir": "ٱلْمُؤَخِّرُ",
    "awwal": "ٱلْأَوَّلُ",
    "akhir": "ٱلْآخِرُ",
    "zahir": "ٱلظَّاهِرُ",
    "batin": "ٱلْبَاطِنُ",
    "mutaali": "ٱلْمُتَعَالِي",
    "barr": "ٱلْبَرُّ",
    "tawwab": "ٱلتَّوَّابُ",
    "muntaqim": "ٱلْمُنْتَقِمُ",
    "afuww": "ٱلْعَفُوُّ",
    "rauf": "ٱلرَّءُوفُ",
    "muqsit": "ٱلْمُقْسِطُ",
    "jami": "ٱلْجَامِعُ",
    "ghani": "ٱلْغَنِيُّ",
    "mughni": "ٱلْمُغْنِي",
    "mani": "ٱلْمَانِعُ",
    "darr": "ٱلضَّارُّ",
    "nafi": "ٱلنَّافِعُ",
    "noor": "ٱلنُّورُ",
    "nur": "ٱلنُّورُ",
    "hadi": "ٱلْهَادِي",
    "badi": "ٱلْبَدِيعُ",
    "baqi": "ٱلْبَاقِي",
    "warith": "ٱلْوَارِثُ",
    "rashid": "ٱلرَّشِيدُ",
    "sabur": "ٱلصَّبُورُ",
}


def _stable_idx(tag: str, modulo: int) -> int:
    h = int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16)
    return h % modulo


def _is_wrath_or_hellfire(tag: str) -> bool:
    low = tag.lower()
    return any(k in low for k in WRATH_KEYWORDS)


def _is_space_dead_error(err_low: str) -> bool:
    return any(
        k in err_low
        for k in ("not found", "404", "sleep", "runtime error", "runtime_error", "invalid state", "build error", "build_error", "paused", "no endpoints")
    )


def _is_token_quota_error(err_low: str) -> bool:
    return any(k in err_low for k in ("quota", "exceeded", "zerogpu", "429", "401", "unauthorized", "invalid token"))


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    combined = "\n".join([
        os.getenv("HF_TOKENS", ""),
        os.getenv("HF_TOKEN", ""),
    ])
    found = re.findall(r"hf_[A-Za-z0-9]+", combined)
    return list(dict.fromkeys(found))


def _get_pixabay_key() -> str:
    return (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()


def _get_freesound_key() -> str:
    return (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()


def _get_pexels_key() -> str:
    return (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()


def _send_report(text: str):
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    rep_cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    print(f"📣 {safe_txt}", flush=True)
    if not bot_tok or not rep_cid:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendMessage",
            json={"chat_id": rep_cid, "text": safe_txt[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _publish_pinned_index():
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not bot_tok or not bank_cid:
        return

    clips = telegram_bank.load_bank_state().get("clips", {})
    records = []
    for tag, entries in clips.items():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_id"):
                records.append({
                    "tag": tag,
                    "file_id": e["file_id"],
                    "msg_id": e.get("msg_id", 0),
                    "duration": e.get("duration", 5.0),
                    "source": e.get("source", "api_bank"),
                })
    if not records:
        return

    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(BANK_INDEX_FILE, "rb") as df:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_tok}/sendDocument",
                data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"},
                files={"document": df},
                timeout=45,
            )
        if r.status_code == 200 and r.json().get("ok"):
            mid = r.json()["result"]["message_id"]
            requests.post(
                f"https://api.telegram.org/bot{bot_tok}/pinChatMessage",
                data={"chat_id": bank_cid, "message_id": mid, "disable_notification": "true"},
                timeout=20,
            )
    except Exception as e:
        print(f"⚠️ تعذر تثبيت الفهرس: {str(e)[:80]}", flush=True)


def _is_clean_stock_metadata(text_blob: str, no_people: bool = True) -> bool:
    low = (text_blob or "").lower()
    if _repo_is_safe_tag is not None and text_blob:
        try:
            if not _repo_is_safe_tag(text_blob):
                return False
        except Exception:
            pass
    for bad in BAD_STOCK_WORDS:
        if re.search(rf"\b{re.escape(bad)}\b", low):
            return False
    if no_people:
        for pw in ("woman", "girl", "man", "boy", "child", "kid", "bikini", "model", "selfie", "party", "beer", "wine", "alcohol", "crowd", "concert", "people", "person", "human", "face", "portrait", "couple", "hand", "finger"):
            if re.search(rf"\b{pw}\b", low):
                return False
    return True


def _contains_human_or_face(mp4_path: Path) -> bool:
    try:
        import cv2
    except Exception:
        return False

    tmp_dir = mp4_path.parent / f"cv_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=480:-1", "-frames:v", "4",
                str(tmp_dir / "f_%02d.jpg"),
            ],
            check=True, timeout=25,
        )
        face_xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        prof_xml = Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"
        face_cas = cv2.CascadeClassifier(str(face_xml)) if face_xml.exists() else None
        prof_cas = cv2.CascadeClassifier(str(prof_xml)) if prof_xml.exists() else None

        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

        for img_p in sorted(tmp_dir.glob("f_*.jpg")):
            img = cv2.imread(str(img_p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if face_cas is not None and len(face_cas.detectMultiScale(gray, 1.15, 4, minSize=(32, 32))) > 0:
                return True
            if prof_cas is not None and len(prof_cas.detectMultiScale(gray, 1.15, 4, minSize=(32, 32))) > 0:
                return True
            bodies, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(bodies) > 0 and any(float(w) > 0.60 for w in weights):
                return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _contains_burned_text(mp4_path: Path) -> bool:
    """يكتشف أي كتابة أو عناوين أو علامات مائية مطبوعة داخل إطارات الفيديو."""
    has_tess = bool(shutil.which("tesseract"))
    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=0.6,scale=720:-1", "-frames:v", "3",
                str(tmp_dir / "t_%02d.png"),
            ],
            check=True, timeout=20,
        )
        for img_p in sorted(tmp_dir.glob("t_*.png")):
            if has_tess:
                for lang in ("eng",):
                    res = subprocess.run(
                        ["tesseract", str(img_p), "stdout", "-l", lang, "--psm", "11"],
                        capture_output=True, text=True, timeout=15,
                    )
                    words = re.findall(r"[A-Za-z]{3,}", res.stdout or "")
                    if len(words) >= 2:
                        print(f"   🚫 رُفضت شريحة لوجود نص مطبوع بداخلها ({' '.join(words[:4])}).", flush=True)
                        return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _is_intense_wrath_clip(mp4_path: Path) -> bool:
    """لشرائح الغضب والكوارث: يرفض المقاطع الساطعة/الباهتة أو عديمة التباين."""
    try:
        import numpy as np
        from PIL import Image

        tmp_dir = mp4_path.parent / f"dark_{mp4_path.stem}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=160:284", "-frames:v", "3",
                str(tmp_dir / "d_%02d.png"),
            ],
            check=True, timeout=20,
        )
        vals = []
        stds = []
        for p in sorted(tmp_dir.glob("d_*.png")):
            arr = np.asarray(Image.open(p).convert("L"), dtype=np.float32)
            vals.append(float(np.mean(arr)))
            stds.append(float(np.std(arr)))
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not vals:
            return True
        mean_luma = sum(vals) / len(vals)
        mean_std = sum(stds) / len(stds)
        # نرفض المقاطع شديدة البياض/الإضاءة اللطيفة أو المسطحة عديمة التباين
        if mean_luma > 180.0 or mean_std < 18.0:
            print(f"   🚫 رُفضت شريحة غضب لضعف الرهبة/التباين (luma={mean_luma:.0f}, std={mean_std:.0f}).", flush=True)
            return False
        return True
    except Exception:
        return True


def _download_valid_stock_mp4(url: str, out_raw: Path, no_people: bool = True, is_wrath: bool = False, trim_start: float = 0.7, target_dur: float = 5.2) -> bool:
    tmp_dl = WORK_DIR / f"dl_{out_raw.stem}.mp4"
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 50000:
            return False

        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(tmp_dl)],
            capture_output=True, text=True, timeout=15,
        )
        dur = float((pr.stdout or "").strip() or 0)
        if dur < 3.5:
            return False

        if no_people and _contains_human_or_face(tmp_dl):
            print("   🚫 تم رفض شريحة جاهزة لوجود شخص/وجه بداخلها.", flush=True)
            return False
        if _contains_burned_text(tmp_dl):
            return False
        if is_wrath and not _is_intense_wrath_clip(tmp_dl):
            return False

        ss = trim_start if dur > (target_dur + trim_start) else 0.0
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{target_dur:.2f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
                str(out_raw),
            ],
            check=True, timeout=60,
        )
        return out_raw.exists() and out_raw.stat().st_size > 30000
    except Exception:
        return False
    finally:
        tmp_dl.unlink(missing_ok=True)


def _fetch_stock_from_nasa(task: dict, out_raw: Path) -> tuple[bool, str]:
    tag = str(task.get("tag", ""))
    q = NASA_QUERY_MAP.get(tag)
    if not q:
        return False, ""
    try:
        r = requests.get("https://images-api.nasa.gov/search", params={"q": q, "media_type": "video"}, timeout=20)
        if r.status_code != 200:
            return False, ""
        items = (r.json().get("collection") or {}).get("items") or []
        random.shuffle(items)
        for item in items[:15]:
            data0 = (item.get("data") or [{}])[0]
            meta_txt = f"{data0.get('title', '')} {' '.join(data0.get('keywords') or [])}"
            if not _is_clean_stock_metadata(meta_txt, no_people=True):
                continue
            href = item.get("href")
            if not href:
                continue
            asset_r = requests.get(href, timeout=15)
            if asset_r.status_code != 200:
                continue
            urls = asset_r.json() if isinstance(asset_r.json(), list) else []
            mp4s = [u for u in urls if isinstance(u, str) and u.lower().endswith(".mp4") and ("medium" in u or "orig" in u or "small" in u)]
            for u in mp4s[:2]:
                if _download_valid_stock_mp4(u, out_raw, no_people=True, is_wrath=_is_wrath_or_hellfire(tag), trim_start=1.0, target_dur=5.2):
                    return True, "stock:nasa"
    except Exception:
        pass
    return False, ""


def _fetch_stock_from_pixabay(task: dict, out_raw: Path, used_urls: set[str]) -> tuple[bool, str]:
    key = _get_pixabay_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, ""

    no_people = task.get("kind") not in ("char_portrait", "char_action")
    is_wrath = _is_wrath_or_hellfire(tag)
    for q in queries:
        try:
            params = {
                "key": key,
                "q": q,
                "video_type": "film",
                "safesearch": "true",
                "per_page": 30,
                "min_width": 640,
            }
            if tag not in NON_NATURE_STOCK_TAGS:
                params["category"] = "nature"

            r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=20)
            if r.status_code != 200:
                continue
            hits = r.json().get("hits", [])
            random.shuffle(hits)
            for hit in hits:
                dur = float(hit.get("duration") or 0)
                if dur < 4 or dur > 45:
                    continue
                if not _is_clean_stock_metadata(hit.get("tags", ""), no_people=no_people):
                    continue
                vids = hit.get("videos", {})
                url = vids.get("medium", {}).get("url") or vids.get("large", {}).get("url")
                if not url or url in used_urls:
                    continue
                if _download_valid_stock_mp4(url, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=0.7, target_dur=5.2):
                    used_urls.add(url)
                    return True, "stock:pixabay"
        except Exception:
            continue
    return False, ""


def _fetch_stock_from_pexels(task: dict, out_raw: Path, used_urls: set[str]) -> tuple[bool, str]:
    key = _get_pexels_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, ""

    no_people = task.get("kind") not in ("char_portrait", "char_action")
    is_wrath = _is_wrath_or_hellfire(tag)
    for q in queries:
        try:
            r = requests.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": key},
                params={"query": q, "orientation": "portrait", "per_page": 20},
                timeout=20,
            )
            if r.status_code != 200:
                continue
            vids = r.json().get("videos", [])
            random.shuffle(vids)
            for v in vids:
                dur = float(v.get("duration") or 0)
                if dur < 4 or dur > 45:
                    continue
                if not _is_clean_stock_metadata(v.get("url", ""), no_people=no_people):
                    continue
                files = sorted(v.get("video_files") or [], key=lambda x: abs(int(x.get("width") or 0) - 720))
                for vf in files:
                    u = vf.get("link")
                    if not u or u in used_urls:
                        continue
                    if _download_valid_stock_mp4(u, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=0.7, target_dur=5.2):
                        used_urls.add(u)
                        return True, "stock:pexels"
                    break
        except Exception:
            continue
    return False, ""


def _fetch_open_stock_clip(task: dict, out_raw: Path, used_urls: set[str]) -> tuple[bool, str]:
    tag = str(task.get("tag", ""))
    if tag.startswith(("asma_", "nabawi_")) or task.get("kind") in ("overlay", "char_portrait", "char_action"):
        return False, ""

    if tag in NASA_QUERY_MAP:
        ok, src = _fetch_stock_from_nasa(task, out_raw)
        if ok:
            return True, src

    if tag in STOCK_QUERY_MAP:
        ok, src = _fetch_stock_from_pixabay(task, out_raw, used_urls)
        if ok:
            return True, src
        ok, src = _fetch_stock_from_pexels(task, out_raw, used_urls)
        if ok:
            return True, src

    return False, ""


def _resolve_sacred_calligraphy(task: dict) -> tuple[str, str, bool] | None:
    tag = str(task.get("tag", "")).lower()
    if tag.startswith("asma_"):
        parts = [p for p in tag.split("_") if p not in ("asma", "allah", "al", "ar", "as", "ash", "az", "ad", "an", "at")]
        for p in parts:
            if p in ASMA_AR_MAP:
                return ASMA_AR_MAP[p], "جَلَّ جَلَالُهُ", True
        kws = [k.strip() for k in re.split(r"[،,]+", str(task.get("keywords_ar", ""))) if k.strip()]
        for kw in kws:
            if kw.startswith("ال") and len(kw) <= 16:
                return kw, "جَلَّ جَلَالُهُ", True
        return "ٱللَّهُ جَلَّ جَلَالُهُ", "لَهُ ٱلْأَسْمَاءُ ٱلْحُسْنَىٰ", True

    if tag.startswith("nabawi_"):
        if "isra" in tag or "miraj" in tag:
            return "مُحَمَّدٌ ﷺ", "رَحْمَةً لِّلْعَالَمِينَ", False
        return "مُحَمَّدٌ رَسُولُ ٱللَّهِ", "صَلَّى ٱللَّهُ عَلَيْهِ وَسَلَّمَ", False

    return None


def _render_mask_with_pango(text: str, font_desc: str, width_px: int, out_png: Path, margin_px: int = 24) -> bool:
    if not shutil.which("pango-view"):
        return False
    try:
        from PIL import Image

        subprocess.run(
            [
                "pango-view", "--no-display",
                "--background=transparent",
                "--foreground=#FFFFFF",
                f"--font={font_desc}",
                "--align=center",
                f"--width={width_px}",
                f"--margin={margin_px}",
                f"--text={text}",
                f"--output={out_png}",
            ],
            check=True, capture_output=True, timeout=20,
        )
        if out_png.exists() and out_png.stat().st_size > 200:
            im = Image.open(out_png).convert("RGBA")
            bbox = im.getbbox()
            if bbox:
                im = im.crop(bbox)
            if im.width > 620:
                nh = max(1, int(im.height * (620 / im.width)))
                im = im.resize((620, nh), Image.Resampling.LANCZOS)
            im.save(out_png, "PNG")
            return True
        return False
    except Exception:
        return False


def _build_channel_logo_png() -> Path | None:
    logo_path = WORK_DIR / "brand_logo_clean.png"
    if logo_path.exists():
        return logo_path

    try:
        import numpy as np
        from PIL import Image, ImageFilter

        txt_mask = WORK_DIR / "brand_txt_mask.png"
        if not _render_mask_with_pango(CHANNEL_NAME_AR, "Amiri Bold 23", 240, txt_mask, margin_px=16):
            return None

        m = Image.open(txt_mask).convert("RGBA")
        tw, th = m.size
        pad = 10
        w, h = tw + pad * 2, th + pad * 2
        alpha_m = Image.new("L", (w, h), 0)
        alpha_m.paste(m.split()[3], (pad, pad))

        shadow_a = alpha_m.filter(ImageFilter.GaussianBlur(radius=3))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow.putalpha(shadow_a.point(lambda p: int(p * 0.65)))

        g_arr = np.zeros((h, w, 4), dtype=np.uint8)
        y_g = np.linspace(0.0, 1.0, h)[:, None]
        g_arr[:, :, 0] = 255
        g_arr[:, :, 1] = (240 - 38 * y_g).astype(np.uint8)
        g_arr[:, :, 2] = (175 - 80 * y_g).astype(np.uint8)
        g_arr[:, :, 3] = (np.asarray(alpha_m, dtype=np.float32) * 0.78).astype(np.uint8)
        gold_txt = Image.fromarray(g_arr, "RGBA")

        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift.paste(shadow, (1, 2))
        out = Image.alpha_composite(out, sh_shift)
        out = Image.alpha_composite(out, gold_txt)
        out.save(logo_path, "PNG")
        return logo_path
    except Exception as e:
        print(f"⚠️ تعذر بناء شعار القناة: {e}", flush=True)
        return None


def _build_luxury_calligraphy_assets(title_ar: str, subtitle_ar: str, is_asma: bool) -> tuple[Path, Path, Path] | None:
    try:
        import numpy as np
        from PIL import Image, ImageFilter

        W, H = 720, 1280
        m1_path = WORK_DIR / "mask_title.png"
        m2_path = WORK_DIR / "mask_sub.png"

        title_size = 86 if len(title_ar) <= 13 else 64
        if not _render_mask_with_pango(title_ar, f"Amiri Bold {title_size}", 580, m1_path, margin_px=28):
            return None
        _render_mask_with_pango(subtitle_ar, "Amiri Bold 34", 560, m2_path, margin_px=24)

        m1 = Image.open(m1_path).convert("RGBA")
        center_y = int(H * 0.40) if is_asma else int(H * 0.30)

        alpha_canvas = Image.new("L", (W, H), 0)
        t_x = (W - m1.width) // 2
        t_y = center_y - (m1.height // 2) - 20
        alpha_canvas.paste(m1.split()[3], (t_x, t_y))

        if m2_path.exists():
            m2 = Image.open(m2_path).convert("RGBA")
            s_x = (W - m2.width) // 2
            s_y = t_y + m1.height + 14
            alpha_canvas.paste(m2.split()[3], (s_x, s_y))

        grad_arr = np.zeros((H, W, 4), dtype=np.uint8)
        y_idx = np.linspace(0.0, 1.0, H)[:, None]
        grad_arr[:, :, 0] = (255 * (1 - 0.12 * np.sin(y_idx * math.pi * 6))).clip(208, 255).astype(np.uint8)
        grad_arr[:, :, 1] = (238 - 54 * np.abs(np.sin(y_idx * math.pi * 5))).clip(160, 250).astype(np.uint8)
        grad_arr[:, :, 2] = (175 - 105 * np.abs(np.sin(y_idx * math.pi * 5))).clip(45, 200).astype(np.uint8)
        grad_arr[:, :, 3] = np.asarray(alpha_canvas, dtype=np.uint8)
        gold_text = Image.fromarray(grad_arr, "RGBA")

        shadow_mask = alpha_canvas.filter(ImageFilter.GaussianBlur(radius=6))
        shadow_layer = Image.new("RGBA", (W, H), (18, 8, 0, 0))
        shadow_layer.putalpha(shadow_mask.point(lambda p: int(p * 0.88)))

        glow_mask_outer = alpha_canvas.filter(ImageFilter.GaussianBlur(radius=32))
        glow_outer = Image.new("RGBA", (W, H), (255, 195, 70, 0))
        glow_outer.putalpha(glow_mask_outer.point(lambda p: int(p * 0.82)))

        glow_mask_inner = alpha_canvas.filter(ImageFilter.GaussianBlur(radius=10))
        glow_inner = Image.new("RGBA", (W, H), (255, 235, 165, 0))
        glow_inner.putalpha(glow_mask_inner.point(lambda p: int(p * 0.65)))

        callig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        callig = Image.alpha_composite(callig, glow_outer)
        callig = Image.alpha_composite(callig, glow_inner)
        sh_shift = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh_shift.paste(shadow_layer, (0, 5))
        callig = Image.alpha_composite(callig, sh_shift)
        callig = Image.alpha_composite(callig, gold_text)

        callig_png = WORK_DIR / "callig.png"
        callig.save(callig_png, "PNG")

        stencil_arr = np.zeros((H, W, 4), dtype=np.uint8)
        stencil_arr[:, :, 3] = 255 - np.asarray(alpha_canvas, dtype=np.uint8)
        stencil_png = WORK_DIR / "text_stencil.png"
        Image.fromarray(stencil_arr, "RGBA").save(stencil_png, "PNG")

        gw, gh = 320, H
        gx = np.linspace(-1.0, 1.0, gw)[None, :]
        gy = np.linspace(-0.35, 0.35, gh)[:, None]
        diag = np.exp(-((gx + gy) ** 2) * 8.0)
        glint_arr = np.zeros((gh, gw, 4), dtype=np.uint8)
        glint_arr[:, :, 0] = 255
        glint_arr[:, :, 1] = 250
        glint_arr[:, :, 2] = 225
        glint_arr[:, :, 3] = (diag * 235).clip(0, 235).astype(np.uint8)
        glint_png = WORK_DIR / "glint.png"
        Image.fromarray(glint_arr, "RGBA").save(glint_png, "PNG")

        return callig_png, stencil_png, glint_png
    except Exception as e:
        print(f"⚠️ تعذر رسم الخط العربي الفخم: {e}", flush=True)
        return None


def _compose_sacred_calligraphy_video(bg_mp4: Path, title_ar: str, subtitle_ar: str, is_asma: bool, out_mp4: Path) -> bool:
    assets = _build_luxury_calligraphy_assets(title_ar, subtitle_ar, is_asma)
    logo_png = _build_channel_logo_png()
    if not assets:
        return _encode_vertical_hd(bg_mp4, out_mp4, is_overlay=False, add_logo=True)

    callig_png, stencil_png, glint_png = assets
    try:
        glint_x_expr = "if(lt(t,2.6), -320+(1040)*clip((t-0.4)/2.1,0,1), -320+(1040)*clip((t-2.7)/2.1,0,1))"
        if logo_png and logo_png.exists():
            fc = (
                "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,"
                "eq=saturation=1.18:contrast=1.06:brightness=-0.04,format=rgba[bg];"
                "[1:v]format=rgba,fade=t=in:st=0:d=0.85:alpha=1[cal];"
                "[bg][cal]overlay=x=0:y=0:shortest=1[with_cal];"
                "color=c=black:s=720x1280:r=24:d=5.0,format=rgba[blk];"
                f"[blk][2:v]overlay=x='{glint_x_expr}':y=0:shortest=1[mv_glint];"
                "[mv_glint][3:v]overlay=x=0:y=0:shortest=1,format=rgb24[sheen];"
                "[with_cal]format=rgb24[base_rgb];"
                "[base_rgb][sheen]blend=all_mode=screen:shortest=1,format=rgba[shined];"
                "[4:v]format=rgba[lg];"
                "[shined][lg]overlay=x=24:y=36:shortest=1,format=yuv420p,setsar=1[v]"
            )
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(bg_mp4),
                "-loop", "1", "-t", "5.0", "-i", str(callig_png),
                "-loop", "1", "-t", "5.0", "-i", str(glint_png),
                "-loop", "1", "-t", "5.0", "-i", str(stencil_png),
                "-loop", "1", "-t", "5.0", "-i", str(logo_png),
                "-filter_complex", fc,
                "-map", "[v]", "-t", "5.0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                "-maxrate", "1800k", "-bufsize", "3600k", "-movflags", "+faststart", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ]
        else:
            fc = (
                "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,"
                "eq=saturation=1.18:contrast=1.06:brightness=-0.04,format=rgba[bg];"
                "[1:v]format=rgba,fade=t=in:st=0:d=0.85:alpha=1[cal];"
                "[bg][cal]overlay=x=0:y=0:shortest=1[with_cal];"
                "color=c=black:s=720x1280:r=24:d=5.0,format=rgba[blk];"
                f"[blk][2:v]overlay=x='{glint_x_expr}':y=0:shortest=1[mv_glint];"
                "[mv_glint][3:v]overlay=x=0:y=0:shortest=1,format=rgb24[sheen];"
                "[with_cal]format=rgb24[base_rgb];"
                "[base_rgb][sheen]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            )
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(bg_mp4),
                "-loop", "1", "-t", "5.0", "-i", str(callig_png),
                "-loop", "1", "-t", "5.0", "-i", str(glint_png),
                "-loop", "1", "-t", "5.0", "-i", str(stencil_png),
                "-filter_complex", fc,
                "-map", "[v]", "-t", "5.0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                "-maxrate", "1800k", "-bufsize", "3600k", "-movflags", "+faststart", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ]
        subprocess.run(cmd, check=True, timeout=150)
        return out_mp4.exists() and out_mp4.stat().st_size > 25000
    except Exception as e:
        print(f"⚠️ فشل دمج الخط الفخم ({e})، fallback...", flush=True)
        return _encode_vertical_hd(bg_mp4, out_mp4, is_overlay=False, add_logo=True)


def _clean_positive_prompt(task: dict) -> str:
    raw = str(task.get("prompt_en", ""))
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", raw, flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")

    kind = task.get("kind", "world")
    tag = str(task.get("tag", ""))
    palette = MAGICAL_PALETTES[_stable_idx(tag, len(MAGICAL_PALETTES))]
    is_sacred_name = tag.startswith(("asma_", "nabawi_"))
    is_wrath = _is_wrath_or_hellfire(tag)
    is_sacred_world = bool(task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith("world_miracle_"))

    if is_sacred_name:
        if tag.startswith("nabawi_"):
            return (
                f"Reverent photorealistic cinema scene inspired by: {raw}. "
                "Deep royal sapphire night sky with glowing golden crescent moon, shimmering mosque dome reflected on serene blue water, "
                "ornate golden Islamic lantern emitting fine golden dust rising into starry sky, zero text or letters."
            )
        return (
            f"Luxury photorealistic sacred architectural and natural scene inspired by: {raw}. "
            f"Atmosphere: {palette}. "
            "Clean composition, completely free of Arabic or English text or letters."
        )

    if is_wrath:
        return (
            f"Bone-chilling colossal cataclysmic IMAX 70mm documentary cinematography: {raw}. "
            "Oppressive pitch-dark shadows, monumental real-world disaster scale, violent roaring inferno flames, thick black pyroclastic ash smoke, "
            "storm lightning and real physical chaos, strictly realistic film photography, uninhabited with zero humans and zero text."
        )

    if kind == "overlay":
        return (
            f"Pure solid pitch-black void background with vibrant luminous particles: {raw}. "
            "Drifting across solid pitch black, zero text."
        )
    if kind in ("char_portrait", "char_action"):
        return (
            f"Live-action natural cinema film: {raw}. "
            "100% realistic human skin and modest linen fabric textures, zero text."
        )
    if is_sacred_world:
        return (
            f"Monumental awe-inspiring IMAX 70mm live-action cinema depicting sacred history and miracles: {raw}. "
            "Hyper-detailed photorealistic documentary realism, dramatic volumetric light rays, colossal real-world scale, zero humans."
        )
    return (
        f"Breathtaking live-action IMAX 70mm cinema nature world: {raw}. "
        f"Atmosphere: {palette}."
    )


def _motion_prompt_for_i2v(task: dict) -> str:
    tag = str(task.get("tag", "")).lower()
    kind = task.get("kind", "world")

    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")):
        return (
            "Furious terrifying 300-foot walls of crimson-black hellfire surging violently upward through choking dark ash smoke, "
            "blazing hot sparks and embers blasting upwards, molten glow pulsing, rock-steady cinema lens."
        )
    if any(k in tag for k in ("cosmic_explosion", "stars_planets", "solar_flare")):
        return (
            "Cataclysmic cosmic shockwave tearing violently across black space, shattering asteroids and fiery debris blasting outward, "
            "blazing plasma arcs erupting across pitch-dark cosmos, smooth epic cinema motion."
        )
    if "volcano" in tag:
        return (
            "Violent volcanic explosion blasting towering fountains of molten magma skyward into colossal black ash plumes "
            "illuminated by fierce jagged lightning flashes inside the smoke, steady wide cinema lens."
        )
    if any(k in tag for k in ("earthquake", "earth_split", "qarun", "mountains_crumbling", "ruins_collapse")):
        return (
            "Colossal granite cliffs and monumental stone walls cracking violently apart and collapsing into catastrophic rock avalanches "
            "and billowing blinding dust clouds plunging into deep dark chasms, dramatic steady wide shot."
        )
    if any(k in tag for k in ("tsunami", "saba_gardens_dam")):
        return (
            "Monstrous 150-foot pitch-black tsunami wave surging forward with terrifying force and explosive white sea spray "
            "crashing beneath black lightning storm clouds, steady wide cinema lens."
        )
    if "ark_flood" in tag:
        return (
            "Colossal ancient dark-timber ship battling violently through towering 100-foot black hurricane ocean waves at night "
            "as blinding lightning flashes illuminate torrential rain and explosive sea spray crashing over the dark hull."
        )
    if any(k in tag for k in ("tornado", "hud_wind", "sandstorm")):
        return (
            "Ferocious pitch-black supercell tornado vortex and towering dark sandstorm haboob tearing violently across barren plains "
            "with swirling debris and jagged lightning inside the dark storm."
        )
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")):
        return (
            "Rapidly churning pitch-black storm clouds split repeatedly by blinding jagged lightning bolts striking dark rocky cliffs "
            "amidst torrential windblown rain, dramatic steady cinema shot."
        )
    if any(k in tag for k in ("blizzard", "khandaq")):
        return (
            "Fierce howling dark frozen blizzard winds blasting dense snow squalls violently sideways across jagged black cliffs "
            "under dark stormy skies, steady wide shot."
        )
    if "sea_parting" in tag:
        return (
            "Epic stabilized forward camera glide between two colossal towering walls of churning dark ocean water "
            "with violent mist spray swirling off the waves while the wet sandy seabed path remains open beneath stormy skies."
        )
    if "moon_splitting" in tag:
        return (
            "Steady stabilized cinema lens facing the dark night sky as the luminous silver full moon splits cleanly into two halves "
            "drifting gently apart with shimmering cosmic dust between them."
        )
    if "ababil" in tag:
        return (
            "Steady wide cinema shot as immense dark swarms of swift birds dive dynamically through darkened storm canyon clouds "
            "with windblown desert dust below."
        )
    if "whale_ocean" in tag:
        return (
            "Deep dark underwater cinema glide alongside a colossal dark leviathan whale swimming through murky deep sapphire abyss "
            "pierced by a cold silver shaft of light."
        )
    if kind == "overlay":
        return (
            "Smooth continuous motion across pure solid pitch-black void, glowing sparks and particles drifting actively."
        )
    return (
        "Smooth fluid continuous IMAX cinema motion with natural wind, water, and atmospheric depth, ultra-steady stabilized lens."
    )


def _audio_prompt_for_clip(task: dict) -> str:
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")):
        return "loud thunderclap lightning storm"
    if "volcano" in tag:
        return "volcano eruption lava rumble"
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")):
        return "fierce roaring fire flames inferno"
    if any(k in tag for k in ("tsunami", "sea_parting", "ark_flood", "saba_gardens", "ocean", "sabbath")):
        return "raging ocean storm giant waves"
    if any(k in tag for k in ("earthquake", "earth_split", "mountains_crumbling", "ruins_collapse", "qarun")):
        return "earthquake deep rumble rocks avalanche"
    if any(k in tag for k in ("cosmic_explosion", "stars_planets", "solar_flare")):
        return "deep explosion boom rumble"
    if any(k in tag for k in ("tornado", "sandstorm", "hud_wind", "blizzard", "khandaq")):
        return "violent howling wind hurricane"
    if any(k in tag for k in ("waterfall", "spring", "ayyub", "twelve_springs", "river", "courtyard", "fountain")):
        return "waterfall water stream nature"
    if any(k in tag for k in ("rain", "damascus", "puddle")):
        return "heavy pouring rain storm"
    if any(k in tag for k in ("ababil", "hoopoe", "songbird", "birds", "dawud", "ibrahim_birds")):
        return "flock birds wings flapping"
    if any(k in tag for k in ("battle", "uhud", "fath_makkah", "qadisiyyah")):
        return "strong desert wind fire"
    return "gentle nature wind breeze"


def _negative_prompt(task: dict) -> str:
    base = (
        "toy, miniature, diorama, plastic model, dollhouse, bathtub, cartoon, anime, CGI toy, cute, bright cheerful rainbow, "
        "camera shake, jitter, static frozen frame, still image, blurred details, flat 2D, ugly, deformed, text, watermark, subtitle, logo"
    )
    tag = str(task.get("tag", ""))
    is_sacred = bool(
        task.get("strict_islamic")
        or task.get("scope") == "islamic"
        or tag.startswith(("asma_", "nabawi_", "world_miracle_"))
    )
    if task.get("kind") == "overlay":
        return "white background, gray background, landscape, static, frozen, text"
    if task.get("kind") in ("char_portrait", "char_action"):
        return base + ", beard, mustache, uncovered female hair, extra fingers"
    if is_sacred:
        return base + ", human, person, man, woman, child, bodies, statue, idol, alcohol, musical instrument, Arabic letters, gibberish text"
    return base + ", modern cars, ugly face"


def _verify_video_motion(mp4_path: Path, is_overlay: bool = False) -> tuple[bool, float]:
    try:
        import numpy as np
        from PIL import Image

        tmp_frames = WORK_DIR / f"chk_{mp4_path.stem}"
        tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=96:160", "-frames:v", "5",
                str(tmp_frames / "f_%02d.png"),
            ],
            check=True, timeout=30,
        )
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3:
            shutil.rmtree(tmp_frames, ignore_errors=True)
            return False, 0.0
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        diffs = [float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)]
        mad = sum(diffs) / max(1, len(diffs))
        shutil.rmtree(tmp_frames, ignore_errors=True)
        return (mad >= (0.30 if is_overlay else 1.6)), round(mad, 2)
    except Exception:
        return True, 99.0


def _has_audible_track(media_path: Path) -> bool:
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(media_path), "-t", "5", "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
        )
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return bool(m and float(m.group(1)) > -55.0)
    except Exception:
        return False


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path, is_overlay: bool = False, tag: str = "", add_logo: bool = False) -> bool:
    logo_png = _build_channel_logo_png() if (add_logo and not is_overlay) else None
    is_wrath = _is_wrath_or_hellfire(tag)
    if is_overlay:
        eq_expr = "format=rgba"
    elif is_wrath:
        eq_expr = "eq=contrast=1.24:brightness=-0.08:saturation=1.16,vignette=PI/4,format=rgba"
    else:
        eq_expr = "eq=saturation=1.16:contrast=1.08,format=rgba"

    try:
        if logo_png and logo_png.exists():
            fc = (
                f"[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{eq_expr}[bg];"
                "[1:v]format=rgba[lg];"
                "[bg][lg]overlay=x=24:y=36:shortest=1,format=yuv420p,setsar=1[v]"
            )
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(src_mp4),
                "-loop", "1", "-t", "5.5", "-i", str(logo_png),
                "-filter_complex", fc, "-map", "[v]", "-an",
                "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                "-maxrate", "1800k", "-bufsize", "3600k", "-movflags", "+faststart", "-fps_mode", "cfr",
                str(out_mp4),
            ]
        else:
            color_fx = eq_expr.replace(",format=rgba", ",format=yuv420p").replace("format=rgba", "format=yuv420p")
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4),
                "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{color_fx},setsar=1",
                "-map", "0:v", "-an",
                "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                "-maxrate", "1800k", "-bufsize", "3600k", "-movflags", "+faststart", "-fps_mode", "cfr",
                str(out_mp4),
            ]
        subprocess.run(cmd, check=True, timeout=120)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception as e:
        print(f"⚠️ خطأ ffmpeg: {e}", flush=True)
        return False


def _new_gradio_client(space_id: str, hf_token: str):
    from gradio_client import Client

    sig = inspect.signature(Client.__init__)
    kw = {}
    if "token" in sig.parameters:
        kw["token"] = hf_token or None
    elif "hf_token" in sig.parameters:
        kw["hf_token"] = hf_token or None
    if "verbose" in sig.parameters:
        kw["verbose"] = False
    return Client(space_id, **kw)


def _extract_media_from_gradio_result(res) -> str | None:
    if isinstance(res, str) and Path(res).exists():
        return res
    if isinstance(res, dict):
        for k in ("video", "audio", "value", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).exists():
                return v
            if isinstance(v, dict) and v.get("path") and Path(v["path"]).exists():
                return v["path"]
    if isinstance(res, (list, tuple)):
        for item in res:
            found = _extract_media_from_gradio_result(item)
            if found:
                return found
    return None


def _mux_synced_audio_onto_video(video_mp4: Path, audio_media: Path, final_mp4: Path) -> bool:
    if not _has_audible_track(audio_media):
        return False
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(video_mp4),
                "-stream_loop", "-1", "-i", str(audio_media),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.15,afade=t=out:st=4.65:d=0.35",
                "-movflags", "+faststart", "-shortest",
                str(final_mp4),
            ],
            check=True, timeout=90,
        )
        return final_mp4.exists() and final_mp4.stat().st_size > 25000
    except Exception as e:
        print(f"⚠️ فشل دمج الصوت: {str(e)[:100]}", flush=True)
        return False


def _attach_synced_audio_via_hf(
    video_mp4: Path,
    task: dict,
    hf_tokens: list[str],
    exhausted_tokens: set[str],
    dead_v2a_spaces: set[str],
    out_with_audio_mp4: Path,
) -> bool:
    from gradio_client import handle_file

    audio_prompt = _audio_prompt_for_clip(task)
    audio_neg = "music, song, singing, melody, instruments, guitar, piano, speech, talking, human voice, vocals"
    active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
    if not active_tokens:
        return False

    for tok in active_tokens:
        for sp in HF_V2A_SPACES:
            if sp in dead_v2a_spaces:
                continue
            try:
                client = _new_gradio_client(sp, tok)
                api_dict = client.view_api(return_format="dict")
                endpoints = api_dict.get("named_endpoints") or {}
                if not endpoints:
                    dead_v2a_spaces.add(sp)
                    continue

                chosen_ep = None
                chosen_spec = None
                for ep_name, ep_spec in endpoints.items():
                    params = ep_spec.get("parameters") or []
                    pnames = " ".join(str(p.get("parameter_name", "")).lower() for p in params)
                    if "video" in pnames:
                        chosen_ep = ep_name
                        chosen_spec = ep_spec
                        break

                if not chosen_ep or not chosen_spec:
                    dead_v2a_spaces.add(sp)
                    continue

                call_kw = {}
                for p in chosen_spec.get("parameters") or []:
                    pname = str(p.get("parameter_name") or "")
                    plabel = str(p.get("label") or "").lower()
                    py_type = str(p.get("python_type") or "").lower()
                    low = pname.lower()

                    if "video" in low or "video" in plabel:
                        vf = handle_file(str(video_mp4))
                        call_kw[pname] = {"video": vf} if ("dict" in py_type or "videodata" in py_type) else vf
                    elif "negative" in low or "negative" in plabel:
                        call_kw[pname] = audio_neg
                    elif "prompt" in low or "caption" in low or "text" in low or "prompt" in plabel:
                        call_kw[pname] = audio_prompt
                    elif "duration" in low:
                        call_kw[pname] = 5
                    elif "step" in low:
                        call_kw[pname] = 25
                    elif "cfg" in low or "guidance" in low:
                        call_kw[pname] = 4.5
                    elif "seed" in low:
                        call_kw[pname] = 1000 + _stable_idx(task["tag"], 90000)
                    elif p.get("parameter_has_default"):
                        call_kw[pname] = p.get("parameter_default")

                res = client.predict(**call_kw, api_name=chosen_ep)
                media_file = _extract_media_from_gradio_result(res)
                if media_file and Path(media_file).exists():
                    if _mux_synced_audio_onto_video(video_mp4, Path(media_file), out_with_audio_mp4):
                        return True
            except Exception as e:
                err = _mask_secrets(str(e)).lower()
                if _is_token_quota_error(err):
                    exhausted_tokens.add(tok)
                    break
                if _is_space_dead_error(err):
                    dead_v2a_spaces.add(sp)
                print(f"⚠️ V2A ({sp}): {err[:120]}", flush=True)
    return False


def _attach_sfx_from_freesound(video_mp4: Path, task: dict, out_with_audio_mp4: Path) -> bool:
    fs_key = _get_freesound_key()
    if not fs_key:
        return False

    q = _audio_prompt_for_clip(task)
    for lic_filter in ('license:"Creative Commons 0" duration:[4 TO 90]', "duration:[4 TO 90]"):
        try:
            r = requests.get(
                "https://freesound.org/apiv2/search/text/",
                params={
                    "query": q,
                    "filter": lic_filter,
                    "fields": "id,name,previews,duration,tags",
                    "page_size": 12,
                    "token": fs_key,
                },
                timeout=20,
            )
            if r.status_code != 200:
                continue
            results = r.json().get("results") or []
            random.shuffle(results)
            for s in results:
                meta_txt = f"{s.get('name', '')} {' '.join(s.get('tags') or [])}".lower()
                if any(bw in meta_txt for bw in BAD_AUDIO_WORDS):
                    continue
                preview = (s.get("previews") or {}).get("preview-hq-mp3", "")
                if not preview:
                    continue
                tmp_mp3 = WORK_DIR / f"fs_{s['id']}.mp3"
                try:
                    dl = requests.get(preview, timeout=25, stream=True)
                    if dl.status_code != 200:
                        continue
                    with open(tmp_mp3, "wb") as f:
                        for ch in dl.iter_content(32768):
                            f.write(ch)
                    if _mux_synced_audio_onto_video(video_mp4, tmp_mp3, out_with_audio_mp4):
                        return True
                finally:
                    tmp_mp3.unlink(missing_ok=True)
        except Exception:
            continue
    return False


def _attach_sfx_from_wikimedia(video_mp4: Path, task: dict, out_with_audio_mp4: Path) -> bool:
    tag = str(task.get("tag", "")).lower()
    cats = []
    if any(k in tag for k in ("thunder", "saiqah")):
        cats = ["Category:Audio files of thunder"]
    elif any(k in tag for k in ("rain", "damascus")):
        cats = ["Category:Sounds of rain"]
    elif any(k in tag for k in ("ocean", "tsunami", "sea", "ark", "waterfall", "river", "spring")):
        cats = ["Category:Audio files of water", "Category:Sounds of ocean waves"]

    urls: list[str] = []
    for cat in cats:
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA_HEADER,
                params={
                    "action": "query",
                    "generator": "categorymembers",
                    "gcmtitle": cat,
                    "gcmtype": "file",
                    "gcmlimit": "20",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "format": "json",
                },
                timeout=20,
            )
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "").lower()
                    if any(bw in title for bw in BAD_AUDIO_WORDS):
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if str(ii.get("mime") or "").startswith("audio/") and 40_000 <= int(ii.get("size") or 0) <= 10_000_000:
                        urls.append(ii["url"])
        except Exception:
            pass

    if not urls:
        sq = _audio_prompt_for_clip(task)
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA_HEADER,
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrsearch": f"{sq} filetype:audio",
                    "gsrlimit": "15",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "format": "json",
                },
                timeout=20,
            )
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "").lower()
                    if any(bw in title for bw in BAD_AUDIO_WORDS):
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if str(ii.get("mime") or "").startswith("audio/") and 40_000 <= int(ii.get("size") or 0) <= 10_000_000:
                        urls.append(ii["url"])
        except Exception:
            pass

    random.shuffle(urls)
    for idx, u in enumerate(urls[:5]):
        tmp_aud = WORK_DIR / f"wk_aud_{idx}"
        try:
            dl = requests.get(u, headers=UA_HEADER, timeout=25, stream=True)
            if dl.status_code != 200:
                continue
            with open(tmp_aud, "wb") as f:
                for ch in dl.iter_content(32768):
                    f.write(ch)
            if _mux_synced_audio_onto_video(video_mp4, tmp_aud, out_with_audio_mp4):
                return True
        except Exception:
            pass
        finally:
            tmp_aud.unlink(missing_ok=True)
    return False


def _make_keyframe_image(task: dict, hf_token: str, out_jpg: Path) -> bool:
    prompt = _clean_positive_prompt(task)
    neg = _negative_prompt(task)
    try:
        from huggingface_hub import InferenceClient
        client = InferenceClient(token=hf_token or None)
        for model_id, steps in (("black-forest-labs/FLUX.1-dev", 20), ("black-forest-labs/FLUX.1-schnell", 4)):
            try:
                kw = {"prompt": prompt, "model": model_id, "width": 576, "height": 1024, "num_inference_steps": steps}
                if "dev" in model_id:
                    kw["negative_prompt"] = neg
                img = client.text_to_image(**kw)
                img.save(out_jpg, "JPEG", quality=95)
                if out_jpg.exists() and out_jpg.stat().st_size > 10000:
                    return True
            except Exception:
                continue
    except Exception as e:
        print(f"⚠️ FLUX Inference ({_mask_secrets(str(e)[:100])})، تجربة FLUX Space...", flush=True)

    try:
        c = _new_gradio_client("black-forest-labs/FLUX.1-schnell", hf_token)
        res = c.predict(
            prompt=prompt,
            seed=1000 + _stable_idx(task["tag"], 90000),
            randomize_seed=False,
            width=576,
            height=1024,
            num_inference_steps=4,
            api_name="/infer",
        )
        img_path = res[0] if isinstance(res, (list, tuple)) else res
        if img_path and Path(str(img_path)).exists():
            shutil.copy2(str(img_path), out_jpg)
            return True
    except Exception as e:
        print(f"⚠️ FLUX Space failed: {_mask_secrets(str(e)[:120])}", flush=True)
    return False


def _call_hf_space_dynamic(
    space_id: str,
    hf_token: str,
    prompt: str,
    neg_prompt: str,
    img_path: Path | None,
    out_raw: Path,
) -> tuple[bool, str, bool]:
    from gradio_client import handle_file

    try:
        client = _new_gradio_client(space_id, hf_token)
        api_dict = client.view_api(return_format="dict")
        endpoints = api_dict.get("named_endpoints") or {}
        if not endpoints:
            return False, f"no endpoints in {space_id}", False

        chosen_ep = None
        chosen_spec = None
        for ep_name, ep_spec in endpoints.items():
            params = ep_spec.get("parameters") or []
            pnames = " ".join(str(p.get("parameter_name", "")).lower() for p in params)
            if "prompt" in pnames:
                chosen_ep = ep_name
                chosen_spec = ep_spec
                if "video" in ep_name.lower() or "generate" in ep_name.lower():
                    break

        if not chosen_ep or not chosen_spec:
            return False, f"no prompt endpoint in {space_id}", False

        call_kw = {}
        for p in chosen_spec.get("parameters") or []:
            pname = str(p.get("parameter_name") or "")
            plabel = str(p.get("label") or "").lower()
            low = pname.lower()

            if "image" in low or "img" in low or "image" in plabel:
                if img_path and img_path.exists():
                    call_kw[pname] = handle_file(str(img_path))
                elif p.get("parameter_has_default"):
                    call_kw[pname] = p.get("parameter_default")
                else:
                    call_kw[pname] = None
            elif "negative" in low or "negative" in plabel:
                call_kw[pname] = neg_prompt
            elif "prompt" in low or "prompt" in plabel:
                call_kw[pname] = prompt
            elif "duration" in low or "second" in low:
                call_kw[pname] = 5
            elif "width" in low:
                call_kw[pname] = 480
            elif "height" in low:
                call_kw[pname] = 832
            elif "step" in low:
                default_s = p.get("parameter_default")
                call_kw[pname] = max(6, min(10, int(default_s))) if isinstance(default_s, (int, float)) else 8
            elif "randomize" in low:
                call_kw[pname] = True
            elif p.get("parameter_has_default"):
                call_kw[pname] = p.get("parameter_default")

        res = client.predict(**call_kw, api_name=chosen_ep)
        vid_file = _extract_media_from_gradio_result(res)
        if vid_file and Path(vid_file).exists():
            shutil.copy2(vid_file, out_raw)
            return True, f"hf:{space_id}", False
        return False, f"no video returned from {space_id}", False
    except Exception as e:
        err = _mask_secrets(str(e))
        low_e = err.lower()
        return False, f"{space_id}: {err[:200]}", _is_token_quota_error(low_e)


def _generate_via_hf_zerogpu(
    task: dict,
    hf_tokens: list[str],
    exhausted_tokens: set[str],
    dead_spaces: set[str],
    out_raw: Path,
) -> tuple[bool, str]:
    prompt = _clean_positive_prompt(task)
    motion_p = _motion_prompt_for_i2v(task)
    neg = _negative_prompt(task)
    kf_jpg = WORK_DIR / f"kf_{task['tag']}.jpg"

    active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
    if not active_tokens:
        return False, "ZeroGPU quota exceeded on all HF tokens"

    last_err = "no active HF token"
    for tok_idx, tok in enumerate(active_tokens, 1):
        has_kf = _make_keyframe_image(task, tok, kf_jpg)
        if has_kf:
            for sp in HF_I2V_SPACES:
                if sp in dead_spaces:
                    continue
                ok, msg, is_tok_err = _call_hf_space_dynamic(sp, tok, motion_p, neg, kf_jpg, out_raw)
                if ok:
                    kf_jpg.unlink(missing_ok=True)
                    return True, msg
                last_err = msg
                if is_tok_err:
                    print(f"🔄 التوكن #{tok_idx} وصل للحد أو غير صالح ({msg[:90]})، التبديل للتوكن التالي...", flush=True)
                    exhausted_tokens.add(tok)
                    break
                if _is_space_dead_error(msg.lower()):
                    dead_spaces.add(sp)

        if tok in exhausted_tokens:
            continue

        for sp in HF_T2V_SPACES:
            if sp in dead_spaces:
                continue
            ok, msg, is_tok_err = _call_hf_space_dynamic(sp, tok, prompt, neg, None, out_raw)
            if ok:
                kf_jpg.unlink(missing_ok=True)
                return True, msg
            last_err = msg
            if is_tok_err:
                exhausted_tokens.add(tok)
                break
            if _is_space_dead_error(msg.lower()):
                dead_spaces.add(sp)

    kf_jpg.unlink(missing_ok=True)
    return False, last_err


def _generate_via_deapi(task: dict, api_key: str, out_raw: Path) -> tuple[bool, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {
        "model": DEAPI_MODEL,
        "prompt": _clean_positive_prompt(task),
        "width": 768,
        "height": 1344,
        "frames": 121,
        "fps": 24,
        "seed": 1000 + _stable_idx(task["tag"], 900000),
    }

    req_id = ""
    for _ in range(3):
        r = requests.post(f"{DEAPI_BASE}/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        if r.status_code == 429:
            time.sleep(65)
            continue
        if r.status_code not in (200, 201, 202):
            return False, f"HTTP {r.status_code}: {r.text[:250]}"
        data = r.json()
        req_id = (data.get("data") or {}).get("request_id") or data.get("request_id") or ""
        if req_id:
            break
        return False, f"bad response: {r.text[:220]}"

    if not req_id:
        return False, "no request_id"

    t0 = time.time()
    while (time.time() - t0) < 360:
        time.sleep(6)
        jr = requests.get(f"{DEAPI_BASE}/api/v2/jobs/{req_id}", headers=headers, timeout=30)
        if jr.status_code != 200:
            continue
        jdata = (jr.json().get("data") or jr.json())
        status = str(jdata.get("status", "")).lower()
        if status == "done":
            vid_url = jdata.get("result_url") or jdata.get("url") or ""
            if not vid_url:
                return False, f"done without url: {jdata}"
            dl = requests.get(vid_url, stream=True, timeout=120)
            if dl.status_code != 200:
                return False, f"download failed ({dl.status_code})"
            with open(out_raw, "wb") as f:
                for chunk in dl.iter_content(65536):
                    f.write(chunk)
            return True, "deapi"
        if status in ("error", "failed", "canceled"):
            return False, f"deAPI error: {jdata}"

    return False, "deAPI timeout"


def _pick_batch(limit: int, mode: str) -> tuple[list[dict], int, int]:
    manifest = bank_manifest.build_manifest()
    items = list(manifest.get("items", []))
    seen = {it.get("tag") for it in items if it.get("tag")}

    if bank_extra_catalog is not None:
        for extra in bank_extra_catalog.get_extra_items():
            tg = extra.get("tag")
            if tg and tg not in seen:
                items.append(extra)
                seen.add(tg)

    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    if REBUILD_SACRED:
        pending = [it for it in items if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    elif REBUILD_WRATH:
        pending = [it for it in items if _is_wrath_or_hellfire(str(it.get("tag", "")))]
    else:
        pending = [it for it in items if it.get("tag") not in existing]
    total_pending = len(pending)

    if mode == "stock":
        flt = [it for it in pending if it.get("tag") in STOCK_QUERY_MAP or it.get("tag") in NASA_QUERY_MAP]
        if flt:
            pending = flt
    elif mode == "islamic_sacred":
        flt = [it for it in pending if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
        if flt:
            pending = flt
    elif mode == "wrath":
        flt = [it for it in pending if _is_wrath_or_hellfire(str(it.get("tag", "")))]
        if flt:
            pending = flt
    elif mode == "miracles":
        flt = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")]
        if flt:
            pending = flt
    elif mode == "overlay":
        flt = [it for it in pending if it.get("kind") == "overlay"]
        if flt:
            pending = flt

    if mode != "auto" or REBUILD_SACRED or REBUILD_WRATH:
        return pending[:limit], total_pending, len(items)

    story_iconic_order = [
        "islamic_hellfire_chains_abyss",
        "islamic_hellfire_zaqqum_boiling",
        "islamic_hellfire_warning",
        "islamic_ark_flood",
        "islamic_thunderstorm_saiqah",
        "islamic_volcano_eruption",
        "islamic_tsunami_boiling_seas",
        "islamic_cosmic_explosion",
        "islamic_stars_planets_collision",
        "islamic_solar_flare_collapse",
        "islamic_super_tornado_hurricane",
        "islamic_sandstorm_sarsar",
        "islamic_blizzard_hailstorm",
        "islamic_earthquake_earth_split",
        "islamic_mountains_crumbling",
        "islamic_sea_parting",
        "islamic_moon_splitting",
        "islamic_ababil_elephant",
    ]
    b_stock_wrath, b_ai_stories, b_sacred, b_worlds, b_other = [], [], [], [], []
    for it in pending:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "")
        kd = it.get("kind", "")
        has_stock = (tg in STOCK_QUERY_MAP or tg in NASA_QUERY_MAP)
        if has_stock and _is_wrath_or_hellfire(tg):
            b_stock_wrath.append(it)
        elif tg.startswith(("asma_", "nabawi_")):
            b_sacred.append(it)
        elif tg in story_iconic_order or sc == "islamic" or kd == "story_elem":
            b_ai_stories.append(it)
        elif kd == "world":
            b_worlds.append(it)
        else:
            b_other.append(it)

    for grp in (b_stock_wrath, b_ai_stories):
        grp.sort(key=lambda x: (story_iconic_order.index(x["tag"]) if x["tag"] in story_iconic_order else 99, x["tag"]))

    chosen = []
    buckets = [b_ai_stories, b_stock_wrath, b_sacred, b_worlds, b_other]
    while len(chosen) < limit and any(buckets):
        progressed = False
        for b in buckets:
            if b and len(chosen) < limit:
                item = b.pop(0)
                if item not in chosen:
                    chosen.append(item)
                progressed = True
        if not progressed:
            break

    return chosen[:limit], total_pending, len(items)


def main():
    try:
        deapi_key = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
        hf_tokens = _parse_hf_tokens()
        has_stock_sources = bool(_get_pixabay_key() or _get_pexels_key() or NASA_QUERY_MAP)

        if not deapi_key and not hf_tokens and not has_stock_sources:
            raise RuntimeError("❌ لا توجد مفاتيح مصادر متاحة.")

        sync_added = telegram_bank.sync_from_bot_updates()
        if sync_added:
            _send_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة من الفهرس المثبّت.")

        batch, total_pending, total_items = _pick_batch(BATCH_SIZE, BATCH_MODE)
        if not batch:
            _send_report("🎉 [البنك] كل شرائح الكتالوج مكتملة ومرفوعة بالفعل في تلجرام!")
            return

        _send_report(
            f"🚀 [{CHANNEL_NAME_AR} | المصنع الهجين] {len(batch)} شريحة | rebuild_wrath={REBUILD_WRATH} | Pixabay={bool(_get_pixabay_key())} | HF×{len(hf_tokens)} | المتبقي: {total_pending}/{total_items}"
        )

        ok_tags = []
        failed = []
        exhausted_tokens: set[str] = set()
        dead_spaces: set[str] = set()
        dead_v2a_spaces: set[str] = set()
        used_stock_urls: set[str] = set()

        for idx, task in enumerate(batch, 1):
            tag = task["tag"]
            is_overlay = task.get("kind") == "overlay"
            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            hd_audio_mp4 = WORK_DIR / f"{tag}_av.mp4"
            t0 = time.time()

            ok = False
            src_used = ""
            err_msg = ""

            # 1) استيراد فيديو نظيف خالٍ من الكتابات والأشخاص من المصادر المفتوحة (فقط للوسوم المخصصة لذلك)
            ok, src_used = _fetch_open_stock_clip(task, raw_mp4, used_stock_urls)

            # 2) للمشاهد الإعجازية وجهنم وسفينة نوح والأسماء أو عند عدم توفر شريحة جاهزة: التوليد بالذكاء الاصطناعي
            if not ok and BATCH_MODE != "stock":
                if deapi_key:
                    ok, res_msg = _generate_via_deapi(task, deapi_key, raw_mp4)
                    if ok:
                        src_used = "deapi_ltx25"
                    else:
                        err_msg = res_msg
                        if any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")):
                            deapi_key = ""

                if not ok and hf_tokens:
                    ok, res_msg = _generate_via_hf_zerogpu(task, hf_tokens, exhausted_tokens, dead_spaces, raw_mp4)
                    if ok:
                        src_used = res_msg
                    else:
                        err_msg = res_msg

            if not ok:
                failed.append(f"#{tag}: {err_msg or 'غير متاح بالبحث المفتوح'}")
                _send_report(f"❌ [{idx}/{len(batch)}] فشل #{tag}: {(err_msg or 'غير متاح بالمفتوح')[:240]}")
                continue

            motion_ok, mad = _verify_video_motion(raw_mp4, is_overlay=is_overlay)
            if not motion_ok:
                failed.append(f"#{tag}: فيديو ثابت (mad={mad})")
                _send_report(f"⚠️ [فحص الحركة] رُفض #{tag} لأنه شبه ثابت (mad={mad})")
                raw_mp4.unlink(missing_ok=True)
                continue

            if not is_overlay and _contains_burned_text(raw_mp4):
                failed.append(f"#{tag}: نص مطبوع داخل الفيديو")
                raw_mp4.unlink(missing_ok=True)
                continue

            sacred_txt = _resolve_sacred_calligraphy(task)
            if sacred_txt:
                title_ar, sub_ar, is_asma = sacred_txt
                encoded_ok = _compose_sacred_calligraphy_video(raw_mp4, title_ar, sub_ar, is_asma, hd_mp4)
                style_tag = "خط قرآني مهيب"
            else:
                # شرائح الخلفية والقصص والغضب تبقى صافية بدون لوجو مطبوع فوقها لمنع تكرار الشعار داخل الريلز
                encoded_ok = _encode_vertical_hd(raw_mp4, hd_mp4, is_overlay=is_overlay, tag=tag, add_logo=False)
                style_tag = "كوارث/عذاب مهيب" if _is_wrath_or_hellfire(tag) else "قصة/عالم سينمائي"

            if encoded_ok:
                final_upload = hd_mp4
                audio_badge = "🔇 صامت"
                if is_overlay:
                    audio_badge = "✨ طبقة صامتة"
                elif ENABLE_SYNC_AUDIO:
                    if hf_tokens and (len(exhausted_tokens) < len(hf_tokens)):
                        if _attach_synced_audio_via_hf(hd_mp4, task, hf_tokens, exhausted_tokens, dead_v2a_spaces, hd_audio_mp4):
                            final_upload = hd_audio_mp4
                            audio_badge = "🔊 صوت متزامن (AI)"
                    if final_upload == hd_mp4 and _attach_sfx_from_freesound(hd_mp4, task, hd_audio_mp4):
                        final_upload = hd_audio_mp4
                        audio_badge = "🔊 صوت طبيعي (Freesound)"
                    if final_upload == hd_mp4 and _attach_sfx_from_wikimedia(hd_mp4, task, hd_audio_mp4):
                        final_upload = hd_audio_mp4
                        audio_badge = "🔊 صوت طبيعي (Wikimedia)"

                rec = telegram_bank.upload_clip_to_bank(
                    final_upload,
                    tag=tag,
                    scope=task.get("scope", "shared"),
                    kind=task.get("kind", "world"),
                    duration=5.0,
                    source=src_used or "api_bank",
                    save_state=True,
                    replace=True,
                )
                if rec:
                    ok_tags.append(tag)
                    _publish_pinned_index()
                    _send_report(
                        f"✅ [{idx}/{len(batch)}] #{tag} ({style_tag} | {src_used} | {audio_badge} | حركة={mad} | {(time.time()-t0):.0f} ث)"
                    )
                else:
                    failed.append(f"#{tag}: فشل الرفع لتلجرام")
            else:
                failed.append(f"#{tag}: فشل ffmpeg")

            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
            hd_audio_mp4.unlink(missing_ok=True)

        rem_cnt = max(0, total_pending - len(ok_tags))
        _send_report(
            f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {rem_cnt}/{total_items}"
        )
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
