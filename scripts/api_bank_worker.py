#!/usr/bin/env python3
"""scripts/api_bank_worker.py - مصنع الشرائح الهجين المتكامل (قناة المخزن فقط + صيد H E L I O P + الجحيم والزلازل والقصص)"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import multiprocessing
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

UA_HEADER = {"User-Agent": "MalakAlMarifa/4.0 (https://github.com/qamarsyria/malak-factory)"}
DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(40, int(os.getenv("API_BANK_BATCH_SIZE", "12"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_SACRED = os.getenv("API_REBUILD_SACRED", "0").strip().lower() in ("1", "true", "yes")
REBUILD_WRATH = os.getenv("API_REBUILD_WRATH", "0").strip().lower() in ("1", "true", "yes")
ENABLE_SYNC_AUDIO = os.getenv("API_ENABLE_SYNC_AUDIO", "1").strip().lower() in ("1", "true", "yes")
HF_SPACE_TIMEOUT_SEC = max(60, int(os.getenv("HF_HARD_TIMEOUT_SEC", "95")))
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

HF_I2V_SPACES = [
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "r3gm/wan2-2-fp8da-aoti-preview",
    "Lightricks/LTX-2-3",
    "dream2589632147/Dream-wan2-2-fp8da-aoti-preview-2",
    "multimodalart/wan2-1-fast",
]
HF_T2V_SPACES = ["Lightricks/LTX-2-3"]

# الاستعلامات المفتوحة مقتصرة على الظواهر التي تبدو مهيبة بالطبيعة الحقيقية فقط؛
# أما الزلازل وتشقق الأرض، الجحيم، الكفار، يأجوج ومأجوج، سفينة نوح، والقصص المعجزة فتُترك للذكاء الاصطناعي!
STOCK_QUERY_MAP: dict[str, list[str]] = {
    "islamic_thunderstorm_saiqah": ["lightning storm", "thunderstorm lightning", "lightning bolt"],
    "islamic_volcano_eruption": ["volcano lava", "lava eruption", "molten lava"],
    "islamic_tsunami_boiling_seas": ["tsunami wave", "ocean storm", "stormy waves"],
    "islamic_saba_gardens_dam": ["raging flood", "flood water", "waterfall storm"],
    "islamic_super_tornado_hurricane": ["tornado storm", "hurricane storm"],
    "islamic_sandstorm_sarsar": ["sandstorm desert", "dust storm"],
    "islamic_blizzard_hailstorm": ["blizzard snow", "snowstorm mountains"],
    "islamic_cosmic_explosion": ["supernova space", "galaxy nebula"],
    "islamic_stars_planets_collision": ["asteroid meteor", "meteor space"],
    "islamic_solar_flare_collapse": ["solar flare", "sun space"],
    "islamic_desert_spring": ["desert oasis", "spring water"],
    "islamic_ayyub_healing_spring": ["mountain spring", "forest stream"],
    "islamic_adam_clay_garden": ["forest river", "flowing stream", "misty river"],
    "islamic_ibrahim_stars_moon_sun": ["moonlight desert", "sunrise mountains"],
    "islamic_quran_night_qadr": ["starry night", "milky way"],
    "islamic_yusuf_egypt_granaries": ["golden wheat", "nile river"],
    "islamic_uhud_mountain_archers": ["red mountains", "desert mountains"],
    "islamic_hudaybiyyah_tree_oath": ["acacia tree", "desert tree"],
    "world_enchanted_forest": ["sunbeams forest", "misty forest"],
    "world_crystal_waterfall": ["waterfall forest", "crystal waterfall"],
    "world_desert_oasis": ["desert oasis", "palm oasis"],
    "world_desert_sunrise": ["desert dunes", "sand dunes"],
    "world_ocean_day": ["turquoise ocean", "ocean waves"],
    "world_ocean_night": ["moonlight ocean", "night ocean"],
    "world_starry_aurora": ["aurora lights", "milky way"],
    "world_mosque_courtyard": ["mosque courtyard", "islamic architecture"],
    "world_tasbih_beads": ["prayer beads", "islamic beads"],
    "world_lantern_courtyard": ["islamic lantern", "brass lantern"],
    "world_fruit_orchard": ["grapevine orchard", "pomegranate garden"],
    "world_golden_wheat": ["golden wheat", "wheat sunset"],
    "world_rainy_mist": ["heavy rain", "rainstorm forest"],
    "world_calm_river": ["calm river", "lotus river"],
    "world_volcano_canyon": ["volcano lava", "lava eruption"],
    "world_library_sunlit": ["open book", "antique book"],
    "story_ant_leaf": ["ant leaf", "insect dew"],
    "story_hoopoe_flight": ["bird flying", "colorful bird"],
    "story_whale_ocean": ["whale ocean", "humpback whale"],
    "story_elephants_valley": ["elephant savannah", "wild elephant"],
    "story_crow_hillside": ["black crow", "raven nature"],
    "story_kitten_fountain": ["kitten garden", "tabby kitten"],
    "story_songbirds_garden": ["songbird blossoms", "small bird"],
    "story_dog_oasis": ["brown dog", "dog water"],
    "story_sheep_meadow": ["flock sheep", "sheep meadow"],
    "story_camel_canyon": ["camel desert", "camels dunes"],
    "story_wooden_boat": ["wooden sailboat", "sailboat ocean"],
    "story_fruit_picnic": ["dates figs", "pomegranates fruit"],
    "romance_puddle_lanterns": ["raindrops puddle", "rain night"],
    "romance_rose_arch_rain": ["red roses", "roses raindrops"],
}

NON_NATURE_STOCK_TAGS = {
    "islamic_volcano_eruption", "islamic_cosmic_explosion", "islamic_stars_planets_collision",
    "islamic_solar_flare_collapse", "islamic_super_tornado_hurricane", "world_volcano_canyon",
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
    "city", "traffic", "street", "car", "highway", "skyscraper", "office",
}

BAD_AUDIO_WORDS = {
    "music", "song", "singing", "melody", "guitar", "piano", "synth", "beat",
    "drum", "bass", "chord", "loop", "vocal", "speech", "talking", "voice", "choir",
    "violin", "flute", "orchestra", "instrumental", "spoken", "pronunciation",
    "wiktionary", "narrator", "narration", "announcer", "woman", "female", "male",
    "girl", "boy", "man", "child", "baby", "laugh", "scream", "crowd", "people",
    "en-us-", "en-uk-", "en-gb-", "de-", "fr-", "es-", "ll-q", "tts", "reading",
    "alarm", "siren", "kitchen", "sink", "toilet", "bathtub", "glass", "tram",
}

# الوسوم التي تستحق صوتاً طبيعياً حقيقياً فقط (بقية الشرائح الهادئة/الكونية/الخطية تبقى صامتة نقية!)
SOUND_ENABLED_KEYWORDS = (
    "thunder", "saiqah", "rain", "damascus", "puddle", "hellfire", "zaqqum",
    "okhdood", "volcano", "tsunami", "sea_parting", "ark_flood", "saba_gardens",
    "ocean", "sabbath", "earthquake", "earth_split", "mountains_crumbling",
    "ruins_collapse", "qarun", "tornado", "sandstorm", "hud_wind", "blizzard",
    "khandaq", "waterfall", "spring", "ayyub", "twelve_springs", "river",
    "ababil", "hoopoe", "songbird", "birds", "yajuj", "pharaoh_army",
)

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
    "hud_wind", "yunus_whale", "sirat_bridge", "ababil", "yajuj", "pharaoh_army",
)

ASMA_AR_MAP = {
    "allah": "ٱللَّهُ", "rahman": "ٱلرَّحْمَـٰنُ", "rahim": "ٱلرَّحِيمُ", "malik": "ٱلْمَلِكُ",
    "quddus": "ٱلْقُدُّوسُ", "salam": "ٱلسَّلَامُ", "mumin": "ٱلْمُؤْمِنُ", "muhaymin": "ٱلْمُهَيْمِنُ",
    "aziz": "ٱلْعَزِيزُ", "jabbar": "ٱلْجَبَّارُ", "mutakabbir": "ٱلْمُتَكَبِّرُ", "khaliq": "ٱلْخَالِقُ",
    "bari": "ٱلْبَارِئُ", "musawwir": "ٱلْمُصَوِّرُ", "ghaffar": "ٱلْغَفَّارُ", "qahhar": "ٱلْقَهَّارُ",
    "wahhab": "ٱلْوَهَّابُ", "razzaq": "ٱلرَّزَّاقُ", "fattah": "ٱلْفَتَّاحُ", "alim": "ٱلْعَلِيمُ",
    "qabid": "ٱلْقَابِضُ", "basit": "ٱلْبَاسِطُ", "khafid": "ٱلْخَافِضُ", "rafi": "ٱلرَّافِعُ",
    "muizz": "ٱلْمُعِزُّ", "mudhill": "ٱلْمُذِلُّ", "sami": "ٱلسَّمِيعُ", "basir": "ٱلْبَصِيرُ",
    "hakam": "ٱلْحَكَمُ", "adl": "ٱلْعَدْلُ", "latif": "ٱللَّطِيفُ", "khabir": "ٱلْخَبِيرُ",
    "halim": "ٱلْحَلِيمُ", "azim": "ٱلْعَظِيمُ", "ghafur": "ٱلْغَفُورُ", "shakur": "ٱلشَّكُورُ",
    "ali": "ٱلْعَلِيُّ", "kabir": "ٱلْكَبِيرُ", "hafiz": "ٱلْحَفِيظُ", "muqit": "ٱلْمُقِيتُ",
    "hasib": "ٱلْحَسِيبُ", "jalil": "ٱلْجَلِيلُ", "karim": "ٱلْكَرِيمُ", "raqib": "ٱلرَّقِيبُ",
    "mujib": "ٱلْمُجِيبُ", "wasi": "ٱلْوَاسِعُ", "hakim": "ٱلْحَكِيمُ", "wadud": "ٱلْوَدُودُ",
    "majid": "ٱلْمَجِيدُ", "baith": "ٱلْبَاعِثُ", "shahid": "ٱلشَّهِيدُ", "haqq": "ٱلْحَقُّ",
    "wakil": "ٱلْوَكِيلُ", "qawi": "ٱلْقَوِيُّ", "matin": "ٱلْمَتِينُ", "wali": "ٱلْوَلِيُّ",
    "hamid": "ٱلْحَمِيدُ", "muhsi": "ٱلْمُحْصِي", "mubdi": "ٱلْمُبْدِئُ", "muid": "ٱلْمُعِيدُ",
    "muhyi": "ٱلْمُحْيِي", "mumit": "ٱلْمُمِيتُ", "hayy": "ٱلْحَيُّ", "qayyum": "ٱلْقَيُّومُ",
    "wajid": "ٱلْوَاجِدُ", "wahid": "ٱلْوَاحِدُ", "ahad": "ٱلْأَحَدُ", "samad": "ٱلصَّمَدُ",
    "qadir": "ٱلْقَادِرُ", "muqtadir": "ٱلْمُقْتَدِرُ", "muqaddim": "ٱلْمُقَدِّمُ", "muakhkhir": "ٱلْمُؤَخِّرُ",
    "awwal": "ٱلْأَوَّلُ", "akhir": "ٱلْآخِرُ", "zahir": "ٱلظَّاهِرُ", "batin": "ٱلْبَاطِنُ",
    "mutaali": "ٱلْمُتَعَالِي", "barr": "ٱلْبَرُّ", "tawwab": "ٱلتَّوَّابُ", "muntaqim": "ٱلْمُنْتَقِمُ",
    "afuww": "ٱلْعَفُوُّ", "rauf": "ٱلرَّءُوفُ", "muqsit": "ٱلْمُقْسِطُ", "jami": "ٱلْجَامِعُ",
    "ghani": "ٱلْغَنِيُّ", "mughni": "ٱلْمُغْنِي", "mani": "ٱلْمَانِعُ", "darr": "ٱلضَّارُّ",
    "nafi": "ٱلنَّافِعُ", "noor": "ٱلنُّورُ", "nur": "ٱلنُّورُ", "hadi": "ٱلْهَادِي",
    "badi": "ٱلْبَدِيعُ", "baqi": "ٱلْبَاقِي", "warith": "ٱلْوَارِثُ", "rashid": "ٱلرَّشِيدُ", "sabur": "ٱلصَّبُورُ",
}


def _stable_idx(tag: str, modulo: int) -> int:
    return int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % modulo


def _is_wrath_or_hellfire(tag: str) -> bool:
    return any(k in tag.lower() for k in WRATH_KEYWORDS)


def _clip_needs_sound(task: dict) -> bool:
    """يرفض إضافة صوت رياح أو ضوضاء للشرائح الصامتة منطقياً (الخط القرآني، الكتب، المساجد، الفضاء، الطين...)."""
    if task.get("kind") in ("overlay", "char_portrait"):
        return False
    tag = str(task.get("tag", "")).lower()
    if tag.startswith(("asma_", "nabawi_")):
        return False
    return any(k in tag for k in SOUND_ENABLED_KEYWORDS)


def _is_space_dead_error(err_low: str) -> bool:
    return any(k in err_low for k in ("not found", "404", "sleep", "runtime error", "runtime_error", "invalid state", "build error", "build_error", "paused", "no endpoints"))


def _is_token_quota_error(err_low: str) -> bool:
    return any(k in err_low for k in ("quota", "exceeded", "zerogpu", "429", "401", "unauthorized", "invalid token"))


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    found = re.findall(r"hf_[A-Za-z0-9]+", "\n".join([os.getenv("HF_TOKENS", ""), os.getenv("HF_TOKEN", "")]))
    return list(dict.fromkeys(found))


def _get_pixabay_key() -> str:
    return (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()


def _get_freesound_key() -> str:
    return (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()


def _get_pexels_key() -> str:
    return (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()


def _send_report(text: str):
    """ترسل إشعارات وتقدم المصنع حصرياً لقناة المخزن (TELEGRAM_BANK_CHAT_ID) وليس لقناة ملاك المعرفة الرئيسية."""
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    print(f"📣 {safe_txt}", flush=True)
    if bot_tok and bank_cid:
        try:
            requests.post(f"https://api.telegram.org/bot{bot_tok}/sendMessage", json={"chat_id": bank_cid, "text": safe_txt[:3900], "disable_web_page_preview": True}, timeout=15)
        except Exception:
            pass


def _publish_pinned_index():
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    if not bot_tok or not bank_cid:
        return
    clips = telegram_bank.load_bank_state().get("clips", {})
    records = []
    for tag, entries in clips.items():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_id"):
                records.append({"tag": tag, "file_id": e["file_id"], "msg_id": e.get("msg_id", 0), "duration": e.get("duration", 5.0), "source": e.get("source", "api_bank")})
    if not records:
        return
    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(BANK_INDEX_FILE, "rb") as df:
            r = requests.post(f"https://api.telegram.org/bot{bot_tok}/sendDocument", data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"}, files={"document": df}, timeout=45)
        if r.status_code == 200 and r.json().get("ok"):
            requests.post(f"https://api.telegram.org/bot{bot_tok}/pinChatMessage", data={"chat_id": bank_cid, "message_id": r.json()["result"]["message_id"], "disable_notification": "true"}, timeout=20)
    except Exception:
        pass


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
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")], check=True, timeout=25)
        face_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        prof_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for img_p in sorted(tmp_dir.glob("f_*.jpg")):
            img = cv2.imread(str(img_p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(face_cas.detectMultiScale(gray, 1.15, 4, minSize=(32, 32))) > 0 or len(prof_cas.detectMultiScale(gray, 1.15, 4, minSize=(32, 32))) > 0:
                return True
            bodies, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(bodies) > 0 and any(float(w) > 0.58 for w in weights):
                return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _contains_burned_text(mp4_path: Path) -> bool:
    """كاشف كتابات دقيق عبر Tesseract TSV يصيد الكلمات العادية والحروف المتباعدة مثل H E L I O P."""
    if not shutil.which("tesseract"):
        return False
    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1.0,scale=720:-1", "-frames:v", "5", str(tmp_dir / "t_%02d.png")], check=True, timeout=25)
        langs_out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout or ""
        ocr_lang = "eng+ara" if "ara" in langs_out else "eng"
        for img_p in sorted(tmp_dir.glob("t_*.png")):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=15)
            hi_words, very_hi, spaced_letters = [], [], []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12:
                    continue
                try:
                    conf, w_px, h_px = float(cols[10]), int(cols[8]), int(cols[9])
                except Exception:
                    continue
                word = cols[11].strip()
                if h_px < 10 or w_px < 8:
                    continue
                # صيد الحروف المتباعدة مثل H E L I O P / N A S A
                if conf >= 62.0 and h_px >= 14 and re.fullmatch(r"[A-Z0-9]", word):
                    spaced_letters.append(word)
                if conf >= 76.0 and w_px >= 18:
                    if re.fullmatch(r"[A-Za-z]{2,}", word) or re.fullmatch(r"[\u0600-\u06FF]{2,}", word):
                        hi_words.append(word)
                        if conf >= 85.0 and len(word) >= 3:
                            very_hi.append(word)
            if len(spaced_letters) >= 3 or len(hi_words) >= 2 or len(very_hi) >= 1:
                sample = " ".join((very_hi or hi_words or spaced_letters)[:5])
                print(f"   🚫 رُفضت شريحة لوجود كتابة مطبوعة ({sample}).", flush=True)
                return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _is_intense_wrath_clip(mp4_path: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image
        tmp_dir = mp4_path.parent / f"dark_{mp4_path.stem}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=160:284", "-frames:v", "3", str(tmp_dir / "d_%02d.png")], check=True, timeout=20)
        vals, stds = [], []
        for p in sorted(tmp_dir.glob("d_*.png")):
            arr = np.asarray(Image.open(p).convert("L"), dtype=np.float32)
            vals.append(float(np.mean(arr)))
            stds.append(float(np.std(arr)))
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not vals:
            return True
        if (sum(vals) / len(vals)) > 175.0 or (sum(stds) / len(stds)) < 18.0:
            return False
        return True
    except Exception:
        return True


def _download_valid_stock_mp4(url: str, out_raw: Path, no_people: bool = True, is_wrath: bool = False, trim_start: float = 0.7, target_dur: float = 5.2, min_dur: float = 3.5) -> bool:
    tmp_dl = WORK_DIR / f"dl_{out_raw.stem}.mp4"
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 70000:
            return False
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=15)
        info = json.loads(pr.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        h = int(((info.get("streams") or [{}])[0]).get("height") or 0)
        if dur < min_dur or (h > 0 and h < 700):
            return False

        ss = trim_start if dur > (target_dur + trim_start + 1.0) else 0.0
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{target_dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_raw)], check=True, timeout=60)
        if not out_raw.exists() or out_raw.stat().st_size < 35000:
            return False
        if (no_people and _contains_human_or_face(out_raw)) or _contains_burned_text(out_raw):
            out_raw.unlink(missing_ok=True)
            return False
        if is_wrath and not _is_intense_wrath_clip(out_raw):
            out_raw.unlink(missing_ok=True)
            return False
        return True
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
        for item in ((r.json().get("collection") or {}).get("items") or [])[:12]:
            d0 = (item.get("data") or [{}])[0]
            if not _is_clean_stock_metadata(f"{d0.get('title', '')} {' '.join(d0.get('keywords') or [])}", no_people=True) or not item.get("href"):
                continue
            ar = requests.get(item["href"], timeout=15)
            urls = ar.json() if (ar.status_code == 200 and isinstance(ar.json(), list)) else []
            for u in [u for u in urls if isinstance(u, str) and u.lower().endswith(".mp4") and ("orig" in u or "medium" in u)][:2]:
                # تخطي أول 10 ثوانٍ من فيديوهات NASA دائماً لتجاوز شاشات العناوين مثل HELIOPHYSICS
                if _download_valid_stock_mp4(u, out_raw, no_people=True, is_wrath=_is_wrath_or_hellfire(tag), trim_start=10.5, target_dur=5.2, min_dur=17.0):
                    return True, "stock:nasa"
    except Exception:
        pass
    return False, ""


def _fetch_stock_from_pexels(task: dict, out_raw: Path, used_urls: set[str]) -> tuple[bool, str]:
    key = _get_pexels_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, ""
    no_people = (not task.get("allow_disbelievers_torment")) and (task.get("kind") not in ("char_portrait", "char_action"))
    is_wrath = _is_wrath_or_hellfire(tag)
    for q in queries:
        try:
            r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key}, params={"query": q, "orientation": "portrait", "per_page": 15}, timeout=20)
            if r.status_code != 200:
                continue
            for v in r.json().get("videos", []):
                dur = float(v.get("duration") or 0)
                if dur < 4 or dur > 45 or not _is_clean_stock_metadata(v.get("url", ""), no_people=no_people):
                    continue
                files = sorted([f for f in (v.get("video_files") or []) if int(f.get("height") or 0) >= 1000], key=lambda x: abs(int(x.get("width") or 0) - 1080))
                for vf in files:
                    u = vf.get("link")
                    if u and u not in used_urls:
                        if _download_valid_stock_mp4(u, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=0.7, target_dur=5.2):
                            used_urls.add(u)
                            return True, "stock:pexels_hd"
                        break
        except Exception:
            continue
    return False, ""


def _fetch_stock_from_pixabay(task: dict, out_raw: Path, used_urls: set[str]) -> tuple[bool, str]:
    key = _get_pixabay_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, ""
    no_people = (not task.get("allow_disbelievers_torment")) and (task.get("kind") not in ("char_portrait", "char_action"))
    is_wrath = _is_wrath_or_hellfire(tag)
    for q in queries:
        try:
            params = {"key": key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "min_width": 1080, "min_height": 720}
            if tag not in NON_NATURE_STOCK_TAGS:
                params["category"] = "nature"
            r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=20)
            if r.status_code != 200:
                continue
            hits = r.json().get("hits", [])
            hits.sort(key=lambda h: (1 if int(h.get("videos", {}).get("large", {}).get("height", 0)) > int(h.get("videos", {}).get("large", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
            for hit in hits[:12]:
                dur = float(hit.get("duration") or 0)
                if dur < 4 or dur > 45 or not _is_clean_stock_metadata(hit.get("tags", ""), no_people=no_people):
                    continue
                vids = hit.get("videos", {})
                url = vids.get("large", {}).get("url") or vids.get("medium", {}).get("url")
                if url and url not in used_urls and _download_valid_stock_mp4(url, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=0.7, target_dur=5.2):
                    used_urls.add(url)
                    return True, "stock:pixabay_hd"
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
        ok, src = _fetch_stock_from_pexels(task, out_raw, used_urls)
        if ok:
            return True, src
        ok, src = _fetch_stock_from_pixabay(task, out_raw, used_urls)
        if ok:
            return True, src
    return False, ""


def _resolve_sacred_calligraphy(task: dict) -> tuple[str, str, bool] | None:
    tag = str(task.get("tag", "")).lower()
    if tag.startswith("asma_"):
        for p in [p for p in tag.split("_") if p not in ("asma", "allah", "al", "ar", "as", "ash", "az", "ad", "an", "at")]:
            if p in ASMA_AR_MAP:
                return ASMA_AR_MAP[p], "جَلَّ جَلَالُهُ", True
        for kw in [k.strip() for k in re.split(r"[،,]+", str(task.get("keywords_ar", ""))) if k.strip()]:
            if kw.startswith("ال") and len(kw) <= 16:
                return kw, "جَلَّ جَلَالُهُ", True
        return "ٱللَّهُ جَلَّ جَلَالُهُ", "لَهُ ٱلْأَسْمَاءُ ٱلْحُسْنَىٰ", True
    if tag.startswith("nabawi_"):
        return ("مُحَمَّدٌ ﷺ", "رَحْمَةً لِّلْعَالَمِينَ", False) if ("isra" in tag or "miraj" in tag) else ("مُحَمَّدٌ رَسُولُ ٱللَّهِ", "صَلَّى ٱللَّهُ عَلَيْهِ وَسَلَّمَ", False)
    return None


def _render_mask_with_pango(text: str, font_desc: str, width_px: int, out_png: Path, margin_px: int = 24) -> bool:
    if not shutil.which("pango-view"):
        return False
    try:
        from PIL import Image
        subprocess.run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={width_px}", f"--margin={margin_px}", f"--text={text}", f"--output={out_png}"], check=True, capture_output=True, timeout=20)
        if out_png.exists() and out_png.stat().st_size > 200:
            im = Image.open(out_png).convert("RGBA")
            if im.getbbox():
                im = im.crop(im.getbbox())
            if im.width > 620:
                im = im.resize((620, max(1, int(im.height * (620 / im.width)))), Image.Resampling.LANCZOS)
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
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow.putalpha(alpha_m.filter(ImageFilter.GaussianBlur(radius=3)).point(lambda p: int(p * 0.65)))
        g_arr = np.zeros((h, w, 4), dtype=np.uint8)
        y_g = np.linspace(0.0, 1.0, h)[:, None]
        g_arr[:, :, 0], g_arr[:, :, 1], g_arr[:, :, 2] = 255, (240 - 38 * y_g).astype(np.uint8), (175 - 80 * y_g).astype(np.uint8)
        g_arr[:, :, 3] = (np.asarray(alpha_m, dtype=np.float32) * 0.78).astype(np.uint8)
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift.paste(shadow, (1, 2))
        out = Image.alpha_composite(Image.alpha_composite(out, sh_shift), Image.fromarray(g_arr, "RGBA"))
        out.save(logo_path, "PNG")
        return logo_path
    except Exception:
        return None


def _build_luxury_calligraphy_assets(title_ar: str, subtitle_ar: str, is_asma: bool) -> tuple[Path, Path, Path] | None:
    try:
        import numpy as np
        from PIL import Image, ImageFilter
        W, H = 720, 1280
        m1_path, m2_path = WORK_DIR / "mask_title.png", WORK_DIR / "mask_sub.png"
        if not _render_mask_with_pango(title_ar, f"Amiri Bold {86 if len(title_ar) <= 13 else 64}", 580, m1_path, margin_px=28):
            return None
        _render_mask_with_pango(subtitle_ar, "Amiri Bold 34", 560, m2_path, margin_px=24)
        m1 = Image.open(m1_path).convert("RGBA")
        center_y = int(H * (0.40 if is_asma else 0.30))
        alpha_canvas = Image.new("L", (W, H), 0)
        t_y = center_y - (m1.height // 2) - 20
        alpha_canvas.paste(m1.split()[3], ((W - m1.width) // 2, t_y))
        if m2_path.exists():
            m2 = Image.open(m2_path).convert("RGBA")
            alpha_canvas.paste(m2.split()[3], ((W - m2.width) // 2, t_y + m1.height + 14))
        grad_arr = np.zeros((H, W, 4), dtype=np.uint8)
        y_idx = np.linspace(0.0, 1.0, H)[:, None]
        grad_arr[:, :, 0] = (255 * (1 - 0.12 * np.sin(y_idx * math.pi * 6))).clip(208, 255).astype(np.uint8)
        grad_arr[:, :, 1] = (238 - 54 * np.abs(np.sin(y_idx * math.pi * 5))).clip(160, 250).astype(np.uint8)
        grad_arr[:, :, 2] = (175 - 105 * np.abs(np.sin(y_idx * math.pi * 5))).clip(45, 200).astype(np.uint8)
        grad_arr[:, :, 3] = np.asarray(alpha_canvas, dtype=np.uint8)
        shadow = Image.new("RGBA", (W, H), (18, 8, 0, 0))
        shadow.putalpha(alpha_canvas.filter(ImageFilter.GaussianBlur(radius=6)).point(lambda p: int(p * 0.88)))
        glow_o = Image.new("RGBA", (W, H), (255, 195, 70, 0))
        glow_o.putalpha(alpha_canvas.filter(ImageFilter.GaussianBlur(radius=32)).point(lambda p: int(p * 0.82)))
        glow_i = Image.new("RGBA", (W, H), (255, 235, 165, 0))
        glow_i.putalpha(alpha_canvas.filter(ImageFilter.GaussianBlur(radius=10)).point(lambda p: int(p * 0.65)))
        callig = Image.alpha_composite(Image.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)), glow_o), glow_i)
        sh_shift = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh_shift.paste(shadow, (0, 5))
        callig = Image.alpha_composite(Image.alpha_composite(callig, sh_shift), Image.fromarray(grad_arr, "RGBA"))
        callig_png, stencil_png, glint_png = WORK_DIR / "callig.png", WORK_DIR / "text_stencil.png", WORK_DIR / "glint.png"
        callig.save(callig_png, "PNG")
        st_arr = np.zeros((H, W, 4), dtype=np.uint8)
        st_arr[:, :, 3] = 255 - np.asarray(alpha_canvas, dtype=np.uint8)
        Image.fromarray(st_arr, "RGBA").save(stencil_png, "PNG")
        gw, gh = 320, H
        diag = np.exp(-((np.linspace(-1.0, 1.0, gw)[None, :] + np.linspace(-0.35, 0.35, gh)[:, None]) ** 2) * 8.0)
        gl_arr = np.zeros((gh, gw, 4), dtype=np.uint8)
        gl_arr[:, :, 0], gl_arr[:, :, 1], gl_arr[:, :, 2], gl_arr[:, :, 3] = 255, 250, 225, (diag * 235).clip(0, 235).astype(np.uint8)
        Image.fromarray(gl_arr, "RGBA").save(glint_png, "PNG")
        return callig_png, stencil_png, glint_png
    except Exception:
        return None


def _compose_sacred_calligraphy_video(bg_mp4: Path, title_ar: str, subtitle_ar: str, is_asma: bool, out_mp4: Path) -> bool:
    assets = _build_luxury_calligraphy_assets(title_ar, subtitle_ar, is_asma)
    logo_png = _build_channel_logo_png()
    if not assets:
        return _encode_vertical_hd(bg_mp4, out_mp4, is_overlay=False, add_logo=True)
    callig_png, stencil_png, glint_png = assets
    try:
        gx = "if(lt(t,2.6), -320+(1040)*clip((t-0.4)/2.1,0,1), -320+(1040)*clip((t-2.7)/2.1,0,1))"
        fc = (
            "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,eq=saturation=1.18:contrast=1.06:brightness=-0.04,format=rgba[bg];"
            "[1:v]format=rgba,fade=t=in:st=0:d=0.85:alpha=1[cal];[bg][cal]overlay=0:0:shortest=1[wc];"
            f"color=c=black:s=720x1280:r=24:d=5.0,format=rgba[blk];[blk][2:v]overlay=x='{gx}':y=0:shortest=1[mg];"
            "[mg][3:v]overlay=0:0:shortest=1,format=rgb24[sh];[wc]format=rgb24[br];[br][sh]blend=all_mode=screen:shortest=1"
        )
        ins = ["-i", str(bg_mp4), "-loop", "1", "-t", "5.0", "-i", str(callig_png), "-loop", "1", "-t", "5.0", "-i", str(glint_png), "-loop", "1", "-t", "5.0", "-i", str(stencil_png)]
        if logo_png and logo_png.exists():
            fc += ",format=rgba[sd];[4:v]format=rgba[lg];[sd][lg]overlay=x=24:y=36:shortest=1,format=yuv420p,setsar=1[v]"
            ins += ["-loop", "1", "-t", "5.0", "-i", str(logo_png)]
        else:
            fc += ",format=yuv420p,setsar=1[v]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", fc, "-map", "[v]", "-t", "5.0", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", "2000k", "-bufsize", "4000k", "-movflags", "+faststart", "-fps_mode", "cfr", "-an", str(out_mp4)], check=True, timeout=150)
        return out_mp4.exists() and out_mp4.stat().st_size > 25000
    except Exception:
        return _encode_vertical_hd(bg_mp4, out_mp4, is_overlay=False, add_logo=True)


def _clean_positive_prompt(task: dict) -> str:
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", str(task.get("prompt_en", "")), flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")
    kind, tag = task.get("kind", "world"), str(task.get("tag", ""))
    palette = MAGICAL_PALETTES[_stable_idx(tag, len(MAGICAL_PALETTES))]
    if tag.startswith("nabawi_"):
        return f"Reverent photorealistic cinema scene inspired by: {raw}. Deep royal sapphire night sky with glowing golden crescent moon, shimmering mosque dome reflected on serene blue water, ornate golden Islamic lantern emitting fine golden dust rising into starry sky, zero text."
    if tag.startswith("asma_"):
        return f"Luxury photorealistic sacred architectural and natural scene inspired by: {raw}. Atmosphere: {palette}. Completely free of Arabic or English text."
    if task.get("allow_disbelievers_torment"):
        return f"Beyond Hollywood Armageddon apocalyptic horror cinema on IMAX 70mm film: {raw}. Extreme terrifying pitch-black shadows, pure evil horror atmosphere, strictly realistic dark cinema, zero bright cheerful colors, zero text."
    if _is_wrath_or_hellfire(tag):
        return f"Beyond Hollywood Armageddon cataclysmic IMAX 70mm documentary cinematography: {raw}. Oppressive pitch-dark shadows, monumental real-world disaster scale, roaring inferno shockwaves, thick black ash smoke, storm lightning, uninhabited with zero humans and zero text."
    if kind == "overlay":
        return f"Pure solid pitch-black void background with vibrant luminous particles: {raw}. Zero text."
    if kind in ("char_portrait", "char_action"):
        return f"Live-action natural cinema film: {raw}. 100% realistic human skin and modest linen fabric textures, zero text."
    return f"Monumental awe-inspiring IMAX 70mm live-action cinema: {raw}. Atmosphere: {palette}. Zero text."


def _motion_prompt_for_i2v(task: dict) -> str:
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")):
        return "Terrifying pitch-black hellfire boiling and surging violently upward through thick choking black ash smoke, castle-sized dark sparks blasting upward, agonized shadows writhing in red-hot iron chains beneath molten rain."
    if any(k in tag for k in ("yajuj", "pharaoh_army")):
        return "Endless terrifying dark swarm surging furiously down rocky slopes beneath blood-dark lightning storm clouds or crashing 200-foot black ocean walls swallowing armored evil legions."
    if any(k in tag for k in ("cosmic_explosion", "stars_planets", "solar_flare")):
        return "Beyond Armageddon cosmic shockwave tearing violently across black space, shattering burning planets and fiery meteors blasting outward."
    if "volcano" in tag:
        return "Violent supervolcano explosion blasting thousand-foot fountains of molten magma into black pyroclastic ash plumes struck by lightning."
    if any(k in tag for k in ("earthquake", "earth_split", "qarun", "mountains_crumbling", "ruins_collapse")):
        return "Mega-earthquake ripping the earth surface violently open into a smoking glowing black chasm as towering mountains and stone palaces shatter and plunge into rising dust avalanches."
    if any(k in tag for k in ("tsunami", "saba_gardens_dam")):
        return "Monstrous 300-foot pitch-black tsunami wall crashing down across stormy seas under blinding lightning."
    if "ark_flood" in tag:
        return "Colossal city-sized bare wooden Ark rising over mountain-high 150-foot black raging storm waves illuminated by blinding lightning and torrential deluge rain, zero flags or banners."
    if any(k in tag for k in ("tornado", "hud_wind", "sandstorm")):
        return "Mile-wide pitch-black supercell tornado vortex and towering desert sandstorm tearing violently across dark plains."
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")):
        return "Churning pitch-black storm clouds split repeatedly by blinding jagged lightning bolts striking dark cliffs amidst torrential rain."
    return "Smooth fluid continuous IMAX cinema motion with natural wind, water, and atmospheric depth, ultra-steady stabilized lens."


def _audio_prompt_for_clip(task: dict) -> str:
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")):
        return "thunderstorm thunderclap rain"
    if "volcano" in tag or any(k in tag for k in ("hellfire", "zaqqum", "okhdood")):
        return "wildfire flames roaring burning"
    if any(k in tag for k in ("tsunami", "sea_parting", "ark_flood", "saba_gardens", "ocean", "sabbath", "pharaoh_army")):
        return "ocean storm giant waves"
    if any(k in tag for k in ("earthquake", "earth_split", "mountains_crumbling", "ruins_collapse", "qarun")):
        return "earthquake deep rumble avalanche"
    if any(k in tag for k in ("tornado", "sandstorm", "hud_wind", "blizzard", "khandaq", "yajuj")):
        return "howling strong wind hurricane"
    if any(k in tag for k in ("waterfall", "spring", "ayyub", "twelve_springs", "river")):
        return "waterfall stream nature"
    if any(k in tag for k in ("rain", "damascus", "puddle")):
        return "heavy rain storm pouring"
    if any(k in tag for k in ("ababil", "hoopoe", "songbird", "birds")):
        return "flock birds wings flapping"
    return ""


def _negative_prompt(task: dict) -> str:
    base = "toy, miniature, diorama, plastic model, dollhouse, bathtub, cartoon, anime, CGI toy, cute, bright cheerful rainbow, camera shake, jitter, static frozen frame, text, watermark, subtitle, logo"
    tag = str(task.get("tag", ""))
    if "ark_flood" in tag:
        base += ", flag, flags, banner, banners, pennant, emblem, mast flag, modern ship"
    if task.get("kind") == "overlay":
        return "white background, gray background, landscape, static, frozen, text"
    if task.get("kind") in ("char_portrait", "char_action"):
        return base + ", beard, mustache, uncovered female hair, extra fingers"
    if task.get("allow_disbelievers_torment"):
        return base + ", smiling, happy, bright sunlight, angelic, prophet, Arabic letters"
    if task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith(("asma_", "nabawi_", "world_miracle_")):
        return base + ", human, person, man, woman, child, bodies, statue, idol, alcohol, musical instrument, Arabic letters"
    return base + ", modern cars, ugly face"


def _verify_video_motion(mp4_path: Path, is_overlay: bool = False) -> tuple[bool, float]:
    try:
        import numpy as np
        from PIL import Image
        tmp_frames = WORK_DIR / f"chk_{mp4_path.stem}"
        tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=96:160", "-frames:v", "5", str(tmp_frames / "f_%02d.png")], check=True, timeout=30)
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3:
            shutil.rmtree(tmp_frames, ignore_errors=True)
            return False, 0.0
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        mad = sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / max(1, len(arrs) - 1)
        shutil.rmtree(tmp_frames, ignore_errors=True)
        return (mad >= (0.30 if is_overlay else 1.4)), round(mad, 2)
    except Exception:
        return True, 99.0


def _get_audio_dur(path: Path) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=15)
        return float((r.stdout or "").strip() or 0)
    except Exception:
        return 0.0


def _has_audible_track(media_path: Path) -> bool:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(media_path), "-t", "5", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return bool(m and float(m.group(1)) > -52.0)
    except Exception:
        return False


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path, is_overlay: bool = False, tag: str = "", add_logo: bool = False) -> bool:
    logo_png = _build_channel_logo_png() if (add_logo and not is_overlay) else None
    is_wrath = _is_wrath_or_hellfire(tag)
    eq_expr = "format=rgba" if is_overlay else ("unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.28:brightness=-0.09:saturation=1.18,vignette=PI/3.8,format=rgba" if is_wrath else "unsharp=5:5:0.5:3:3:0.2,eq=saturation=1.16:contrast=1.08,format=rgba")
    try:
        if logo_png and logo_png.exists():
            fc = f"[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{eq_expr}[bg];[1:v]format=rgba[lg];[bg][lg]overlay=x=24:y=36:shortest=1,format=yuv420p,setsar=1[v]"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-loop", "1", "-t", "5.5", "-i", str(logo_png), "-filter_complex", fc, "-map", "[v]", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)]
        else:
            color_fx = eq_expr.replace(",format=rgba", ",format=yuv420p").replace("format=rgba", "format=yuv420p")
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{color_fx},setsar=1", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)]
        subprocess.run(cmd, check=True, timeout=120)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception:
        return False


def _new_gradio_client(space_id: str, hf_token: str):
    from gradio_client import Client
    sig = inspect.signature(Client.__init__)
    kw = {"verbose": False} if "verbose" in sig.parameters else {}
    if "token" in sig.parameters:
        kw["token"] = hf_token or None
    elif "hf_token" in sig.parameters:
        kw["hf_token"] = hf_token or None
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
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-stream_loop", "-1", "-i", str(audio_media), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.15,afade=t=out:st=4.65:d=0.35", "-movflags", "+faststart", "-shortest", str(final_mp4)], check=True, timeout=90)
        return final_mp4.exists() and final_mp4.stat().st_size > 25000
    except Exception:
        return False


def _attach_sfx_from_freesound(video_mp4: Path, task: dict, out_with_audio_mp4: Path) -> bool:
    fs_key = _get_freesound_key()
    q = _audio_prompt_for_clip(task)
    if not fs_key or not q:
        return False
    for lic_filter in ('license:"Creative Commons 0" duration:[8 TO 180]', "duration:[8 TO 180]"):
        try:
            r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": lic_filter, "fields": "id,name,previews,duration,tags,description", "page_size": 15, "token": fs_key}, timeout=20)
            if r.status_code != 200:
                continue
            results = r.json().get("results") or []
            random.shuffle(results)
            for s in results:
                meta_txt = f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}".lower()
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
                    if tmp_mp3.exists() and tmp_mp3.stat().st_size >= 55_000 and _get_audio_dur(tmp_mp3) >= 7.5 and _mux_synced_audio_onto_video(video_mp4, tmp_mp3, out_with_audio_mp4):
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
    elif any(k in tag for k in ("tornado", "wind", "sandstorm", "blizzard", "yajuj")):
        cats = ["Category:Recordings of wind"]
    elif any(k in tag for k in ("ocean", "tsunami", "sea", "ark", "waterfall", "river", "spring", "pharaoh_army")):
        cats = ["Category:Sounds of water", "Category:Audio files of waterfalls"]
    elif any(k in tag for k in ("hellfire", "volcano", "zaqqum", "okhdood")):
        cats = ["Category:Sounds of burning", "Category:Sounds of nature"]
    if not cats:
        return False

    urls: list[str] = []
    for cat in cats:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "25", "prop": "imageinfo", "iiprop": "url|mime|size", "format": "json"}, timeout=20)
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "").lower()
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if not any(bw in title for bw in BAD_AUDIO_WORDS) and str(ii.get("mime") or "").startswith("audio/") and 55_000 <= int(ii.get("size") or 0) <= 12_000_000:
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
            if tmp_aud.exists() and tmp_aud.stat().st_size >= 55_000 and _get_audio_dur(tmp_aud) >= 8.0 and _mux_synced_audio_onto_video(video_mp4, tmp_aud, out_with_audio_mp4):
                return True
        except Exception:
            pass
        finally:
            tmp_aud.unlink(missing_ok=True)
    return False


def _attach_synth_natural_audio(video_mp4: Path, task: dict, out_with_audio_mp4: Path) -> bool:
    """احتياطي صوتي فيزيائي فقط للشرائح التي لها صوت طبيعي حقيقي (نار/زلزال/عاصفة/رعد/بحر)."""
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("hellfire", "volcano", "zaqqum", "okhdood")):
        filt = "anoisesrc=color=brown:r=44100:a=0.48,lowpass=f=680,highpass=f=50,tremolo=f=7.5:d=0.45,aformat=channel_layouts=stereo"
    elif any(k in tag for k in ("earthquake", "mountains", "qarun", "ruins", "sirat")):
        filt = "anoisesrc=color=brown:r=44100:a=0.62,lowpass=f=135,highpass=f=26,tremolo=f=2.2:d=0.58,aformat=channel_layouts=stereo"
    elif any(k in tag for k in ("tornado", "wind", "sandstorm", "blizzard", "yajuj")):
        filt = "anoisesrc=color=pink:r=44100:a=0.35,bandpass=f=380:w=220,tremolo=f=0.45:d=0.65,aformat=channel_layouts=stereo"
    elif any(k in tag for k in ("thunder", "saiqah")):
        filt = "anoisesrc=color=brown:r=44100:a=0.55,lowpass=f=240,highpass=f=32,tremolo=f=1.2:d=0.75,aformat=channel_layouts=stereo"
    elif any(k in tag for k in ("rain", "damascus", "puddle")):
        filt = "anoisesrc=color=pink:r=44100:a=0.28,lowpass=f=2600,highpass=f=320,aformat=channel_layouts=stereo"
    elif any(k in tag for k in ("ocean", "tsunami", "sea", "ark", "saba", "waterfall", "river", "spring", "pharaoh_army")):
        filt = "anoisesrc=color=brown:r=44100:a=0.45,lowpass=f=900,highpass=f=60,tremolo=f=0.28:d=0.60,aformat=channel_layouts=stereo"
    else:
        return False

    tmp_wav = WORK_DIR / f"synth_{task['tag']}.wav"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", "6", "-i", filt, "-af", "loudnorm=I=-18:TP=-2:LRA=9", str(tmp_wav)], check=True, timeout=20)
        return _mux_synced_audio_onto_video(video_mp4, tmp_wav, out_with_audio_mp4)
    except Exception:
        return False
    finally:
        tmp_wav.unlink(missing_ok=True)


def _make_keyframe_image(task: dict, hf_tokens: list[str], out_jpg: Path) -> bool:
    prompt = _clean_positive_prompt(task)
    from huggingface_hub import InferenceClient
    for tok in hf_tokens[:4]:
        try:
            img = InferenceClient(token=tok or None, timeout=25).text_to_image(prompt=prompt, model="black-forest-labs/FLUX.1-schnell", width=768, height=1344, num_inference_steps=4)
            img.save(out_jpg, "JPEG", quality=94)
            if out_jpg.exists() and out_jpg.stat().st_size > 15000:
                return True
        except Exception:
            pass
    try:
        res = _new_gradio_client("black-forest-labs/FLUX.1-schnell", hf_tokens[0] if hf_tokens else "").predict(prompt=prompt, seed=1000 + _stable_idx(task["tag"], 90000), randomize_seed=False, width=768, height=1344, num_inference_steps=4, api_name="/infer")
        img_path = res[0] if isinstance(res, (list, tuple)) else res
        if img_path and Path(str(img_path)).exists():
            shutil.copy2(str(img_path), out_jpg)
            return True
    except Exception:
        pass
    return False


def _animate_flux_image_to_cinema(kf_jpg: Path, out_raw: Path) -> bool:
    if not kf_jpg.exists():
        return False
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "5.0", "-i", str(kf_jpg), "-vf", "scale=1440:2560:flags=lanczos,zoompan=z='min(zoom+0.0015,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=120:s=720x1280:fps=24,format=yuv420p", "-t", "5.0", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-an", str(out_raw)], check=True, timeout=90)
        return out_raw.exists() and out_raw.stat().st_size > 35000
    except Exception:
        return False


def _call_hf_space_dynamic(space_id: str, hf_token: str, prompt: str, neg_prompt: str, img_path: Path | None, out_raw: Path) -> tuple[bool, str, bool]:
    from gradio_client import handle_file
    try:
        client = _new_gradio_client(space_id, hf_token)
        endpoints = (client.view_api(return_format="dict")).get("named_endpoints") or {}
        chosen_ep, chosen_spec = None, None
        for ep_name, ep_spec in endpoints.items():
            pnames = " ".join(str(p.get("parameter_name", "")).lower() for p in (ep_spec.get("parameters") or []))
            if "prompt" in pnames:
                chosen_ep, chosen_spec = ep_name, ep_spec
                if (img_path and any(k in ep_name.lower() for k in ("image_to_video", "i2v", "generate_video"))) or ((not img_path) and "text_to_video" in ep_name.lower()):
                    break
        if not chosen_ep:
            return False, f"no prompt endpoint in {space_id}", False
        target_w, target_h = (512, 896) if "ltx" in space_id.lower() else (480, 832)
        call_kw = {}
        for p in chosen_spec.get("parameters") or []:
            pname, plabel, py_type = str(p.get("parameter_name") or ""), str(p.get("label") or "").lower(), str(p.get("python_type") or "").lower()
            low = pname.lower()
            if "image" in low or "img" in low or "image" in plabel:
                call_kw[pname] = handle_file(str(img_path)) if (img_path and img_path.exists() and "end" not in low and "last" not in low and ("dict" in py_type or "filepath" in py_type or "image" in plabel)) else (p.get("parameter_default") if p.get("parameter_has_default") else None)
            elif low == "mode":
                call_kw[pname] = "image-to-video" if (img_path and img_path.exists()) else "text-to-video"
            elif "negative" in low or "negative" in plabel:
                call_kw[pname] = neg_prompt
            elif "prompt" in low or "prompt" in plabel:
                call_kw[pname] = prompt
            elif "duration" in low or "second" in low:
                call_kw[pname] = 3
            elif "width" in low:
                call_kw[pname] = target_w
            elif "height" in low:
                call_kw[pname] = target_h
            elif "aspect" in low:
                call_kw[pname] = "9:16"
            elif "step" in low:
                ds = p.get("parameter_default")
                call_kw[pname] = max(4, min(6, int(ds))) if isinstance(ds, (int, float)) else 6
            elif "randomize" in low:
                call_kw[pname] = True
            elif p.get("parameter_has_default"):
                call_kw[pname] = p.get("parameter_default")
        vid_file = _extract_media_from_gradio_result(client.predict(**call_kw, api_name=chosen_ep))
        if vid_file and Path(vid_file).exists():
            shutil.copy2(vid_file, out_raw)
            return True, f"hf:{space_id}", False
        return False, f"no video from {space_id}", False
    except Exception as e:
        err = _mask_secrets(str(e))
        return False, f"{space_id}: {err[:200]}", _is_token_quota_error(err.lower())


def _hf_single_space_worker(space_id: str, tok: str, prompt: str, neg: str, kf_str: str, out_raw_str: str, q):
    try:
        ok, msg, is_tok_err = _call_hf_space_dynamic(space_id, tok, prompt, neg, Path(kf_str) if kf_str else None, Path(out_raw_str))
        q.put({"ok": ok, "src": msg, "err": msg, "tok_err": is_tok_err, "dead": _is_space_dead_error(msg.lower()) and not ok})
    except Exception as e:
        q.put({"ok": False, "err": _mask_secrets(str(e)[:180]), "tok_err": False, "dead": False})


def _generate_via_hf_zerogpu(task: dict, hf_tokens: list[str], exhausted_tokens: set[str], dead_spaces: set[str], out_raw: Path) -> tuple[bool, str]:
    kf_jpg = WORK_DIR / f"kf_{task['tag']}.jpg"
    prompt, motion_p, neg = _clean_positive_prompt(task), _motion_prompt_for_i2v(task), _negative_prompt(task)
    has_kf = _make_keyframe_image(task, hf_tokens, kf_jpg)
    ctx, last_err = multiprocessing.get_context("spawn"), "ZeroGPU quota exhausted"
    try:
        active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
        if active_tokens:
            space_jobs = ([(sp, motion_p, str(kf_jpg)) for sp in HF_I2V_SPACES if sp not in dead_spaces] if has_kf else []) + [(sp, prompt, "") for sp in HF_T2V_SPACES if sp not in dead_spaces]
            for sp, sp_prompt, kf_arg in space_jobs[:3]:
                for tok in list(active_tokens):
                    if tok in exhausted_tokens:
                        continue
                    q = ctx.Queue()
                    proc = ctx.Process(target=_hf_single_space_worker, args=(sp, tok, sp_prompt, neg, kf_arg, str(out_raw), q))
                    proc.start()
                    proc.join(timeout=HF_SPACE_TIMEOUT_SEC)
                    if proc.is_alive():
                        proc.terminate(); proc.join(5)
                        if proc.is_alive():
                            proc.kill()
                        last_err = f"{sp} timeout ({HF_SPACE_TIMEOUT_SEC}s)"
                        break
                    try:
                        res = q.get_nowait()
                    except Exception:
                        continue
                    if res.get("dead"):
                        dead_spaces.add(sp); break
                    if res.get("ok") and out_raw.exists() and out_raw.stat().st_size > 20000:
                        return True, str(res.get("src") or f"hf:{sp}")
                    last_err = str(res.get("err") or last_err)
                    if res.get("tok_err"):
                        exhausted_tokens.add(tok); continue
                    break
        if has_kf and _animate_flux_image_to_cinema(kf_jpg, out_raw):
            return True, "flux_cinema_motion"
    finally:
        kf_jpg.unlink(missing_ok=True)
    return False, last_err


def _generate_via_deapi(task: dict, api_key: str, out_raw: Path) -> tuple[bool, str]:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    payload = {"model": DEAPI_MODEL, "prompt": _clean_positive_prompt(task), "width": 768, "height": 1344, "frames": 121, "fps": 24, "seed": 1000 + _stable_idx(task["tag"], 900000)}
    req_id = ""
    for _ in range(3):
        r = requests.post(f"{DEAPI_BASE}/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        if r.status_code == 429:
            time.sleep(65); continue
        if r.status_code not in (200, 201, 202):
            return False, f"HTTP {r.status_code}"
        req_id = (r.json().get("data") or {}).get("request_id") or r.json().get("request_id") or ""
        if req_id:
            break
    if not req_id:
        return False, "no request_id"
    t0 = time.time()
    while (time.time() - t0) < 240:
        time.sleep(6)
        jr = requests.get(f"{DEAPI_BASE}/api/v2/jobs/{req_id}", headers=headers, timeout=30)
        if jr.status_code != 200:
            continue
        jdata = jr.json().get("data") or jr.json()
        status = str(jdata.get("status", "")).lower()
        if status == "done":
            vid_url = jdata.get("result_url") or jdata.get("url") or ""
            dl = requests.get(vid_url, stream=True, timeout=120) if vid_url else None
            if dl and dl.status_code == 200:
                with open(out_raw, "wb") as f:
                    for ch in dl.iter_content(65536):
                        f.write(ch)
                return True, "deapi"
            return False, "download failed"
        if status in ("error", "failed", "canceled"):
            return False, f"deAPI error: {jdata}"
    return False, "deAPI timeout"


def _pick_batch(limit: int, mode: str) -> tuple[list[dict], int, int]:
    items = list(bank_manifest.build_manifest().get("items", []))
    seen = {it.get("tag") for it in items if it.get("tag")}
    if bank_extra_catalog is not None:
        for extra in bank_extra_catalog.get_extra_items():
            if extra.get("tag") and extra["tag"] not in seen:
                items.append(extra); seen.add(extra["tag"])

    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    if REBUILD_SACRED:
        pending = [it for it in items if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    elif REBUILD_WRATH:
        pending = [it for it in items if _is_wrath_or_hellfire(str(it.get("tag", "")))]
    else:
        pending = [it for it in items if it.get("tag") not in existing]
    total_pending = len(pending)

    if mode == "stock":
        pending = [it for it in pending if it.get("tag") in STOCK_QUERY_MAP or it.get("tag") in NASA_QUERY_MAP] or pending
    elif mode == "islamic_sacred":
        pending = [it for it in pending if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))] or pending
    elif mode == "wrath":
        pending = [it for it in pending if _is_wrath_or_hellfire(str(it.get("tag", "")))] or pending
    elif mode == "miracles":
        pending = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")] or pending
    elif mode == "overlay":
        pending = [it for it in pending if it.get("kind") == "overlay"] or pending
    else:
        # أولوية قصوى لشرائح جهنم والغضب والزلازل ويأجوج ومأجوج وسفينة نوح والقصص الدينية والمعجزات أولاً!
        priority_order = [
            "islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss",
            "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke",
            "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir",
            "islamic_earthquake_earth_split", "islamic_mountains_crumbling",
            "islamic_ark_flood", "islamic_sea_parting", "islamic_yajuj_majuj_swarm",
            "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth",
            "islamic_moon_splitting", "islamic_kingdom_ruins_collapse",
            "islamic_volcano_eruption", "islamic_tsunami_boiling_seas",
            "islamic_thunderstorm_saiqah", "islamic_cosmic_explosion",
        ]
        pending.sort(key=lambda x: (
            priority_order.index(x["tag"]) if x["tag"] in priority_order else (
                25 if x.get("scope") == "islamic" else (50 if x.get("kind") == "story_elem" else 80)
            ),
            x["tag"],
        ))
    return pending[:limit], total_pending, len(items)


def main():
    try:
        deapi_key = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
        hf_tokens = _parse_hf_tokens()
        if not deapi_key and not hf_tokens and not (_get_pixabay_key() or _get_pexels_key() or NASA_QUERY_MAP):
            raise RuntimeError("❌ لا توجد مفاتيح مصادر متاحة.")
        sync_added = telegram_bank.sync_from_bot_updates()
        if sync_added:
            _send_report(f"🔄 [المخزن] تمت مزامنة +{sync_added} شريحة.")
        batch, total_pending, total_items = _pick_batch(BATCH_SIZE, BATCH_MODE)
        if not batch:
            _send_report("🎉 [المخزن] كل شرائح الكتالوج مكتملة ومرفوعة بالفعل في تلجرام!")
            return
        _send_report(f"🚀 [{CHANNEL_NAME_AR} | مصنع المخزن] {len(batch)} شريحة | Pexels={bool(_get_pexels_key())} | Pixabay={bool(_get_pixabay_key())} | HF×{len(hf_tokens)}")
        ok_tags, failed, exhausted_tokens, dead_spaces, used_stock_urls = [], [], set(), set(), set()

        for idx, task in enumerate(batch, 1):
            tag, is_overlay = task["tag"], task.get("kind") == "overlay"
            raw_mp4, hd_mp4, hd_audio_mp4 = WORK_DIR / f"raw_{tag}.mp4", WORK_DIR / f"{tag}.mp4", WORK_DIR / f"{tag}_av.mp4"
            t0 = time.time()
            ok, src_used = _fetch_open_stock_clip(task, raw_mp4, used_stock_urls)
            err_msg = ""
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
                failed.append(f"#{tag}: {err_msg or 'غير متاح'}")
                _send_report(f"❌ [{idx}/{len(batch)}] فشل #{tag}: {(err_msg or 'غير متاح')[:220]}")
                continue
            motion_ok, mad = _verify_video_motion(raw_mp4, is_overlay=is_overlay)
            if not motion_ok or (not is_overlay and _contains_burned_text(raw_mp4)):
                failed.append(f"#{tag}: فشل فحص الحركة/الكتابة")
                raw_mp4.unlink(missing_ok=True)
                continue
            sacred_txt = _resolve_sacred_calligraphy(task)
            if sacred_txt:
                encoded_ok = _compose_sacred_calligraphy_video(raw_mp4, *sacred_txt, hd_mp4)
                style_tag = "خط قرآني مهيب"
            else:
                encoded_ok = _encode_vertical_hd(raw_mp4, hd_mp4, is_overlay=is_overlay, tag=tag, add_logo=False)
                style_tag = "كوارث/عذاب مهيب" if _is_wrath_or_hellfire(tag) else "قصة/عالم سينمائي"
            if encoded_ok:
                final_upload = hd_mp4
                needs_sfx = _clip_needs_sound(task)
                audio_badge = "✨ طبقة صامتة" if is_overlay else ("🔇 صامت نقي (بلا ضجيج)" if not needs_sfx else "🔇 صامت")
                if needs_sfx and ENABLE_SYNC_AUDIO:
                    if _attach_sfx_from_freesound(hd_mp4, task, hd_audio_mp4):
                        final_upload, audio_badge = hd_audio_mp4, "🔊 صوت طبيعي (Freesound)"
                    elif _attach_sfx_from_wikimedia(hd_mp4, task, hd_audio_mp4):
                        final_upload, audio_badge = hd_audio_mp4, "🔊 صوت طبيعي (Wikimedia)"
                    elif _attach_synth_natural_audio(hd_mp4, task, hd_audio_mp4):
                        final_upload, audio_badge = hd_audio_mp4, "🔊 صوت طبيعي فيزيائي"
                if telegram_bank.upload_clip_to_bank(final_upload, tag=tag, scope=task.get("scope", "shared"), kind=task.get("kind", "world"), duration=5.0, source=src_used or "api_bank", save_state=True, replace=True):
                    ok_tags.append(tag)
                    _publish_pinned_index()
                    _send_report(f"✅ [{idx}/{len(batch)}] #{tag} ({style_tag} | {src_used} | {audio_badge} | حركة={mad} | {(time.time()-t0):.0f} ث)")
                else:
                    failed.append(f"#{tag}: فشل الرفع للمخزن")
            raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); hd_audio_mp4.unlink(missing_ok=True)

        _send_report(f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {max(0, total_pending - len(ok_tags))}/{total_items}")
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
