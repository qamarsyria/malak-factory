#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
مصنع الشرائح الهجين لمخزن تلجرام:
- المواقع الخارجية (Pexels / Pixabay): مخصصة حصراً لظواهر الطبيعة المهولة والكون والقصص،
  مع اشتراط كلمات الكوارث الضخمة ومنع تام للشموع وأعواد الثقاب والمشاهد المصغّرة.
- شرائح جهنم القرآنية وتجسيد الكفار المعذبين ويأجوج ومأجوج وسفينة نوح: للذكاء الاصطناعي (HF / deAPI / Kaggle).
- فحص صوتي منطقي وطيفي دقيق + منع التكرار بالبصمات + كاشف النصوص والأرقام والأشخاص.
"""
from __future__ import annotations

import hashlib
import inspect
import json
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

UA_HEADER = {"User-Agent": "MalakAlMarifa/5.4 (https://github.com/qamarsyria/malak-factory)"}
DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(40, int(os.getenv("API_BANK_BATCH_SIZE", "12"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_WRATH = os.getenv("API_REBUILD_WRATH", "0").strip().lower() in ("1", "true", "yes")
ENABLE_SYNC_AUDIO = os.getenv("API_ENABLE_SYNC_AUDIO", "1").strip().lower() in ("1", "true", "yes")
RESET_BANK = os.getenv("API_RESET_BANK", "0").strip().lower() in ("1", "true", "yes")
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

# شرائح المواقع الخارجية: فقط الكوارث الطبيعية الكبرى والعوالم الحقيقية (بلا شموع أو أعواد ثقاب)
# أما جهنم القرآنية والكفار المعذبون ويأجوج ومأجوج وسفينة نوح فتُترك للذكاء الاصطناعي (Kaggle / HF)
STOCK_QUERY_MAP: dict[str, list[str]] = {
    "islamic_volcano_eruption": ["lava eruption", "molten lava", "volcano eruption"],
    "world_volcano_canyon": ["lava eruption", "molten lava", "volcano eruption"],
    "islamic_hellfire_warning": ["wildfire forest", "forest wildfire", "lava eruption"],
    "islamic_okhdood_trench": ["wildfire forest", "lava eruption", "molten lava"],
    "islamic_earthquake_earth_split": ["cracked dry earth", "volcanic fissure", "cracked canyon"],
    "islamic_mountains_crumbling": ["avalanche mountain", "rockslide cliff", "landslide rocks"],
    "islamic_lut_upside_stones": ["avalanche rocks", "volcanic ash eruption"],
    "islamic_kingdom_ruins_collapse": ["ancient desert ruins", "ruins sandstorm"],
    "islamic_thunderstorm_saiqah": ["lightning storm", "thunderstorm lightning", "lightning bolt"],
    "islamic_tsunami_boiling_seas": ["tsunami wave", "stormy ocean waves", "giant ocean wave"],
    "islamic_sea_parting": ["stormy ocean waves", "crashing ocean waves"],
    "islamic_saba_gardens_dam": ["raging flood", "flood water", "waterfall storm"],
    "islamic_super_tornado_hurricane": ["tornado storm", "hurricane storm"],
    "islamic_sandstorm_sarsar": ["sandstorm desert", "dust storm"],
    "islamic_hud_wind": ["sandstorm desert", "desert dust storm"],
    "islamic_blizzard_hailstorm": ["blizzard snow", "snowstorm mountains"],
    "islamic_cosmic_explosion": ["galaxy nebula", "supernova space"],
    "islamic_stars_planets_collision": ["asteroid meteor", "deep space stars"],
    "islamic_solar_flare_collapse": ["solar eclipse", "sun space"],
    "islamic_moon_splitting": ["lunar eclipse", "blood moon night", "full moon dark clouds"],
    "islamic_fire_to_roses": ["red roses garden", "blooming roses"],
    "islamic_paradise_gates": ["emerald waterfall forest", "sunbeams forest stream"],
    "islamic_angels_light": ["sunbeams clouds sky", "golden light rays"],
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

# كلمات مطلوبة إلزامياً لكل وسم كارثي لمنع دخول لقطات مصغرة أو لا علاقة لها بالحجم الكوني/الطبيعي
TAG_REQUIRED_WORDS: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "world_volcano_canyon": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "islamic_hellfire_warning": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption", "bushfire"},
    "islamic_okhdood_trench": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption"},
    "islamic_earthquake_earth_split": {"earthquake", "cracked", "fissure", "canyon", "desert", "dry", "ground"},
    "islamic_mountains_crumbling": {"avalanche", "rockslide", "landslide", "rocks", "cliff", "mountain"},
    "islamic_lut_upside_stones": {"avalanche", "rockslide", "rocks", "volcano", "ash", "eruption"},
    "islamic_thunderstorm_saiqah": {"lightning", "thunder", "thunderstorm", "bolt", "storm"},
    "islamic_tsunami_boiling_seas": {"tsunami", "wave", "waves", "ocean", "sea", "storm"},
    "islamic_sea_parting": {"wave", "waves", "ocean", "sea", "storm"},
    "islamic_saba_gardens_dam": {"flood", "waterfall", "raging", "river", "storm", "water"},
    "islamic_super_tornado_hurricane": {"tornado", "hurricane", "cyclone", "twister", "storm"},
    "islamic_sandstorm_sarsar": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_hud_wind": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_blizzard_hailstorm": {"blizzard", "snowstorm", "snow", "storm"},
    "islamic_cosmic_explosion": {"space", "galaxy", "nebula", "supernova", "cosmos", "stars"},
    "islamic_stars_planets_collision": {"space", "asteroid", "meteor", "stars", "galaxy", "planet"},
    "islamic_solar_flare_collapse": {"eclipse", "sun", "solar", "space"},
    "islamic_moon_splitting": {"moon", "lunar", "eclipse"},
}

NON_NATURE_STOCK_TAGS = {
    "islamic_volcano_eruption", "islamic_cosmic_explosion", "islamic_stars_planets_collision",
    "islamic_solar_flare_collapse", "islamic_super_tornado_hurricane", "world_volcano_canyon",
    "world_mosque_courtyard", "world_tasbih_beads", "world_lantern_courtyard",
    "world_library_sunlit", "story_wooden_boat", "story_fruit_picnic",
    "islamic_okhdood_trench", "islamic_kingdom_ruins_collapse", "islamic_moon_splitting",
}

TAG_EXTRA_FORBIDDEN: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"fuji", "snow", "snowy", "glacier", "winter", "ice", "tourist", "hiking"},
    "world_volcano_canyon": {"fuji", "snow", "snowy", "glacier", "winter", "ice", "tourist", "hiking"},
    "islamic_hellfire_warning": {"fuji", "snow", "flower", "rose", "sunset", "sunrise"},
    "islamic_okhdood_trench": {"fuji", "snow", "flower", "rose"},
    "islamic_earthquake_earth_split": {"excavator", "construction", "road", "car", "farm", "tractor"},
    "islamic_mountains_crumbling": {"ski", "snowboard", "climber", "hiker", "tourist", "fuji"},
    "islamic_tsunami_boiling_seas": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool", "calm"},
    "islamic_sea_parting": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool"},
    "islamic_thunderstorm_saiqah": {"city", "skyline", "building", "traffic", "highway", "neon"},
    "islamic_cosmic_explosion": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa", "hud"},
    "islamic_stars_planets_collision": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa"},
    "islamic_solar_flare_collapse": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sdo", "nasa", "wavelength"},
    "islamic_moon_splitting": {"astronaut", "rocket", "satellite", "telescope", "city", "skyline"},
}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news",
    "graphic", "chart", "infographic", "lower third", "banner", "template",
    "promo", "typography", "letter", "word", "alphabet", "font", "subtitle",
    "caption", "sign", "neon sign", "billboard", "screen", "laptop", "phone",
    "animation", "cartoon", "3d", "render", "briefing", "interview", "press",
    "military", "army", "soldier", "exercise", "idf", "war", "weapon",
    "satellite", "radar", "map", "forecast", "reporter",
    "bonfire", "campfire", "fireplace", "hearth", "candle", "candles", "wax", "wick",
    "match", "matches", "matchstick", "lighter", "sparkler", "firework", "fireworks",
    "cigarette", "cigar", "incense", "torch", "bbq", "grill", "kitchen", "stove",
    "macro", "closeup", "close-up", "birthday", "romantic", "cozy",
    "toy", "miniature", "model",
    "city", "traffic", "street", "car", "highway", "skyscraper", "office",
    "countdown", "timer", "number", "numbers", "digits", "clock", "sdo", "nasa",
}

BAD_AUDIO_GLOBAL = {
    "music", "song", "singing", "melody", "guitar", "piano", "synth", "beat",
    "drum", "bass", "chord", "loop", "vocal", "speech", "talking", "voice", "choir",
    "violin", "flute", "orchestra", "instrumental", "spoken", "pronunciation",
    "wiktionary", "narrator", "narration", "announcer", "woman", "female", "male",
    "girl", "boy", "man", "child", "baby", "laugh", "scream", "crowd", "people",
    "en-us-", "en-uk-", "en-gb-", "de-", "fr-", "es-", "ll-q", "tts", "reading",
    "alarm", "siren", "kitchen", "sink", "toilet", "bathtub", "glass", "tram",
    "relax", "sleep", "meditation", "cozy", "asmr", "morning",
}

KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")

# استعلامات صوتية قصيرة (1-2 كلمة) لأن Freesound يعتمد AND، مع مدة 3–180ث وفحص طيفي متوازن
AUDIO_PROFILES: dict[str, dict] = {
    "hellfire": {
        "queries": ["wildfire", "fire roar", "flames burning", "fire crackling"],
        "required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning"},
        "forbidden": {"bird", "birds", "chirp", "tweet", "nature", "forest", "woods", "woodland", "water", "river", "stream", "creek", "brook", "rain", "ocean", "sea", "wave", "waterfall", "pond", "lake", "frog", "cricket", "insect", "splash", "bubble", "bubbling", "gurgle", "wind", "candle", "match", "lighter", "kitchen", "stove"},
        "wiki_cats": ["Category:Sounds of burning"],
        "spectral_mode": "fire_low",
        "post_af": "lowpass=f=1800,bass=g=5:f=80",
    },
    "volcano": {
        "queries": ["volcano", "eruption", "lava", "volcanic"],
        "required": {"volcano", "volcanic", "lava", "magma", "eruption"},
        "forbidden": {"bird", "birds", "chirp", "tweet", "water", "ocean", "wave", "river", "stream", "creek", "brook", "waterfall", "rain", "forest", "woods", "nature", "splash", "steam", "bubble", "bubbling", "gurgle", "kettle", "fountain", "pond", "lake", "frog", "cricket", "wind"},
        "wiki_cats": [],
        "spectral_mode": "deep_rumble",
        "post_af": "lowpass=f=700,bass=g=8:f=65",
    },
    "earthquake": {
        "queries": ["earthquake", "avalanche", "rockslide", "landslide"],
        "required": {"earthquake", "avalanche", "rockslide", "landslide", "tremor"},
        "forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "car", "train", "traffic", "wind"},
        "wiki_cats": [],
        "spectral_mode": "deep_rumble",
        "post_af": "lowpass=f=550,bass=g=8:f=58",
    },
    "thunder": {
        "queries": ["thunderclap", "thunderstorm", "thunder"],
        "required": {"thunder", "thunderstorm", "thunderclap", "lightning"},
        "forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "cricket", "frog", "city", "traffic"},
        "wiki_cats": ["Category:Audio files of thunder"],
        "spectral_mode": "deep_rumble",
        "post_af": "lowpass=f=1500,bass=g=5:f=80",
    },
    "rain": {
        "queries": ["heavy rain", "rainstorm", "pouring rain"],
        "required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"},
        "forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle"},
        "wiki_cats": ["Category:Sounds of rain"],
        "spectral_mode": "broad_clean",
        "post_af": "lowpass=f=3800",
    },
    "wind": {
        "queries": ["howling wind", "strong wind", "wind storm"],
        "required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"},
        "forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves", "cricket"},
        "wiki_cats": ["Category:Recordings of wind"],
        "spectral_mode": "deep_rumble",
        "post_af": "lowpass=f=1400",
    },
    "flood": {
        "queries": ["ocean waves", "sea waves", "storm waves"],
        "required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"},
        "forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "fountain", "stream", "creek", "brook", "trickle", "dripping", "tap", "sink", "toilet"},
        "wiki_cats": [],
        "spectral_mode": "ocean_surf",
        "post_af": "lowpass=f=2800,bass=g=4:f=90",
    },
    "water_stream": {
        "queries": ["waterfall", "flowing river", "river stream"],
        "required": {"waterfall", "river", "stream"},
        "forbidden": {"bird", "birds", "chirp", "frog", "cricket", "insect", "fire", "volcano", "city", "traffic", "crowd"},
        "wiki_cats": ["Category:Audio files of waterfalls", "Category:Sounds of rivers and streams"],
        "spectral_mode": "broad_clean",
        "post_af": "lowpass=f=3400",
    },
    "birds": {
        "queries": ["birds", "songbirds"],
        "required": {"bird", "birds", "songbird", "songbirds", "flock"},
        "forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "city", "traffic", "car", "crowd"},
        "wiki_cats": [],
        "spectral_mode": "broad_clean",
        "post_af": "anull",
    },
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
    "hud_wind", "yunus_whale", "sirat_bridge", "ababil", "yajuj", "pharaoh_army",
)


def _stable_idx(tag: str, modulo: int) -> int:
    return int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % modulo


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_wrath_or_hellfire(tag: str) -> bool:
    return any(k in tag.lower() for k in WRATH_KEYWORDS)


def _audio_profile_for_task(task: dict) -> str | None:
    if task.get("kind") in ("overlay", "char_portrait"):
        return None
    tag = str(task.get("tag", "")).lower()
    if "volcano" in tag:
        return "volcano"
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")):
        return "hellfire"
    if any(k in tag for k in ("earthquake", "earth_split", "mountains_crumbling", "ruins_collapse", "qarun", "sirat", "lut_upside")):
        return "earthquake"
    if any(k in tag for k in ("thunder", "saiqah", "owner_two_gardens")):
        return "thunder"
    if any(k in tag for k in ("rain", "damascus", "puddle")):
        return "rain"
    if any(k in tag for k in ("tornado", "sandstorm", "hud_wind", "blizzard", "khandaq", "yajuj")):
        return "wind"
    if any(k in tag for k in ("tsunami", "sea_parting", "ark_flood", "saba_gardens", "ocean", "sabbath", "pharaoh_army")):
        return "flood"
    if any(k in tag for k in ("waterfall", "spring", "ayyub", "twelve_springs", "calm_river", "paradise_gates")):
        return "water_stream"
    if any(k in tag for k in ("ababil", "hoopoe", "songbird")):
        return "birds"
    return None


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
    """إرسال جميع تقارير المصنع حصرياً لقناة المخزن (TELEGRAM_BANK_CHAT_ID)."""
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    print(f"📣 {safe_txt}", flush=True)
    if bot_tok and bank_cid:
        try:
            requests.post(
                f"https://api.telegram.org/bot{bot_tok}/sendMessage",
                json={"chat_id": bank_cid, "text": safe_txt[:3900], "disable_web_page_preview": True},
                timeout=15,
            )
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
        if str(tag).startswith(("asma_", "nabawi_")):
            continue
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_id"):
                records.append({
                    "tag": tag,
                    "file_id": e["file_id"],
                    "file_unique_id": e.get("file_unique_id", ""),
                    "md5": e.get("md5", ""),
                    "stock_id": e.get("stock_id", ""),
                    "msg_id": e.get("msg_id", 0),
                    "duration": e.get("duration", 5.0),
                    "source": e.get("source", "api_bank"),
                })
    if not records:
        return
    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(3):
            with open(BANK_INDEX_FILE, "rb") as df:
                r = requests.post(
                    f"https://api.telegram.org/bot{bot_tok}/sendDocument",
                    data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"},
                    files={"document": df},
                    timeout=45,
                )
            if r.status_code == 429 and attempt < 2:
                wait_s = min(20, int((r.json().get("parameters") or {}).get("retry_after", 4)))
                time.sleep(wait_s)
                continue
            if r.status_code == 200 and r.json().get("ok"):
                requests.post(
                    f"https://api.telegram.org/bot{bot_tok}/pinChatMessage",
                    data={"chat_id": bank_cid, "message_id": r.json()["result"]["message_id"], "disable_notification": "true"},
                    timeout=20,
                )
            break
    except Exception:
        pass


def _purge_removed_sacred_tags():
    state = telegram_bank.load_bank_state()
    clips = state.get("clips", {})
    removed = [tg for tg in list(clips.keys()) if str(tg).startswith(("asma_", "nabawi_"))]
    if removed:
        for tg in removed:
            del clips[tg]
        telegram_bank.save_bank_state(state)
        print(f"🧹 تم مسح {len(removed)} وسم ملغى (asma_/nabawi_) من سجل المخزن.", flush=True)


def _is_clean_stock_metadata(text_blob: str, tag: str = "", no_people: bool = True) -> bool:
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
    for extra_bad in TAG_EXTRA_FORBIDDEN.get(tag, set()):
        if re.search(rf"\b{re.escape(extra_bad)}\b", low):
            return False
    req = TAG_REQUIRED_WORDS.get(tag)
    if req:
        tokens = set(re.findall(r"[a-z]+", low))
        if not (tokens & req) and not any(rw in low for rw in req):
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
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")],
            check=True, timeout=25,
        )
        face_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        prof_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for img_p in sorted(tmp_dir.glob("f_*.jpg")):
            img = cv2.imread(str(img_p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(face_cas.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0 or len(prof_cas.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            bodies, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(bodies) > 0 and any(float(w) > 0.65 for w in weights):
                return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _is_stroke_noise(clean: str) -> bool:
    return bool(clean) and all(ch in STROKE_NOISE_CHARS for ch in clean)


def _extract_ocr_tokens(img_path: Path, ocr_lang: str, psm: str = "11") -> list[dict]:
    res = subprocess.run(
        ["tesseract", str(img_path), "stdout", "-l", ocr_lang, "--psm", psm, "tsv"],
        capture_output=True, text=True, timeout=15,
    )
    tokens: list[dict] = []
    for line in (res.stdout or "").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        try:
            conf = float(cols[10])
            x_px, y_px, w_px, h_px = int(cols[6]), int(cols[7]), int(cols[8]), int(cols[9])
        except Exception:
            continue
        raw = cols[11].strip()
        clean = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
        if not clean or h_px < 11 or w_px < 6:
            continue
        tokens.append({
            "raw": raw, "clean": clean, "conf": conf,
            "x": x_px, "yc": y_px + h_px / 2.0, "w": w_px, "h": h_px,
        })
    return tokens


def _check_tokens_for_real_text(tokens: list[dict], edge_strip: bool = False, giant_mode: bool = False) -> list[str]:
    strong_hits: list[str] = []
    aligned_candidates: list[dict] = []
    spaced_chars: list[dict] = []
    giant_letters: list[dict] = []

    single_conf_min = 78.0 if edge_strip else 83.0
    line_conf_min = 68.0 if edge_strip else 71.0

    for tk in tokens:
        c, conf = tk["clean"], tk["conf"]
        is_noise = _is_stroke_noise(c)

        if giant_mode and tk["h"] >= 38 and conf >= 58.0 and re.fullmatch(r"[A-Za-z0-9]", c):
            giant_letters.append(tk)

        if len(c) == 1:
            if conf >= 64.0 and tk["h"] >= 14 and not is_noise:
                spaced_chars.append(tk)
            elif conf >= 72.0 and tk["h"] >= 15 and re.fullmatch(r"[A-Z0-9]", c):
                spaced_chars.append(tk)
            continue

        is_multi_digit = bool(re.fullmatch(r"[0-9\u0660-\u0669]{2,}", c)) and not re.fullmatch(r"[1١]+", c)
        is_badge = c.upper() in KNOWN_2CHAR_BADGES
        if conf >= single_conf_min and tk["w"] >= 16:
            if (len(c) >= 3 and not is_noise) or is_multi_digit or is_badge:
                strong_hits.append(tk["raw"])
                continue

        if conf >= line_conf_min and tk["w"] >= 14 and (not is_noise or len(c) >= 3):
            aligned_candidates.append(tk)

    if strong_hits:
        return strong_hits
    if len(giant_letters) >= 2:
        return [g["raw"] for g in giant_letters[:5]]

    for i, t1 in enumerate(aligned_candidates):
        row = [t1]
        for j, t2 in enumerate(aligned_candidates):
            if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7:
                row.append(t2)
        if len(row) >= 2:
            return [r["raw"] for r in row[:4]]

    for i, s1 in enumerate(spaced_chars):
        row = [s1]
        for j, s2 in enumerate(spaced_chars):
            if i != j and abs(s1["yc"] - s2["yc"]) <= max(s1["h"], s2["h"]) * 0.6 and 0.5 <= (min(s1["h"], s2["h"]) / max(s1["h"], s2["h"])):
                row.append(s2)
        if len(row) >= 3:
            row.sort(key=lambda t: t["x"])
            return [r["raw"] for r in row[:6]]

    return []


def _contains_burned_text(mp4_path: Path) -> bool:
    if not shutil.which("tesseract"):
        return False
    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1.2,scale=720:-1", "-frames:v", "6", str(tmp_dir / "t_%02d.png")],
            check=True, timeout=28,
        )
        langs_out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout or ""
        ocr_lang = "eng+ara" if "ara" in langs_out else "eng"
        try:
            import cv2
            has_cv2 = True
        except Exception:
            has_cv2 = False

        cross_frame_counts: dict[str, set[int]] = {}
        for f_idx, img_p in enumerate(sorted(tmp_dir.glob("t_*.png"))):
            tokens = _extract_ocr_tokens(img_p, ocr_lang, psm="11")
            hits = _check_tokens_for_real_text(tokens, edge_strip=False)
            if hits:
                print(f"   🚫 رُفضت شريحة لوجود كتابة/أرقام ({' '.join(hits[:5])}).", flush=True)
                return True

            for tk in tokens:
                c = tk["clean"].lower()
                if len(c) >= 3 and not _is_stroke_noise(tk["clean"]) and tk["conf"] >= 66.0:
                    cross_frame_counts.setdefault(c, set()).add(f_idx)
                    if len(cross_frame_counts[c]) >= 2:
                        print(f"   🚫 رُفضت شريحة لوجود نص/رقم متكرر ({tk['raw']}).", flush=True)
                        return True

            if has_cv2:
                img = cv2.imread(str(img_p))
                if img is None:
                    continue
                h_im, w_im = img.shape[:2]
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

                small = cv2.resize(gray, (360, max(1, int(h_im * 360 / w_im))), interpolation=cv2.INTER_AREA)
                small_inv = 255 - cv2.normalize(small, None, 0, 255, cv2.NORM_MINMAX)
                sm_p = tmp_dir / f"{img_p.stem}_sm.png"
                cv2.imwrite(str(sm_p), small_inv)
                sm_hits = _check_tokens_for_real_text(_extract_ocr_tokens(sm_p, "eng", psm="11"), edge_strip=False, giant_mode=True)
                if sm_hits:
                    print(f"   🚫 رُفضت شريحة لوجود حروف عملاقة/خافتة ({' '.join(sm_hits[:5])}).", flush=True)
                    return True

                _, bright_mask = cv2.threshold(gray, 222, 255, cv2.THRESH_BINARY_INV)
                bm_p = tmp_dir / f"{img_p.stem}_bm.png"
                cv2.imwrite(str(bm_p), bright_mask)
                bm_hits = _check_tokens_for_real_text(_extract_ocr_tokens(bm_p, ocr_lang, psm="11"), edge_strip=False)
                if bm_hits:
                    print(f"   🚫 رُفضت شريحة لوجود نص أبيض ساطع ({' '.join(bm_hits[:5])}).", flush=True)
                    return True

                strip_h = max(72, int(h_im * 0.18))
                for s_name, crop_arr in (("top", gray[:strip_h, :]), ("bot", gray[h_im - strip_h:, :])):
                    up = cv2.resize(crop_arr, (int(w_im * 1.5), int(strip_h * 1.5)), interpolation=cv2.INTER_CUBIC)
                    sp = tmp_dir / f"{img_p.stem}_{s_name}.png"
                    cv2.imwrite(str(sp), up)
                    s_hits = _check_tokens_for_real_text(_extract_ocr_tokens(sp, ocr_lang, psm="11"), edge_strip=True)
                    if s_hits:
                        print(f"   🚫 رُفضت شريحة لوجود نص/رقم بالهامش ({s_name}: {' '.join(s_hits[:5])}).", flush=True)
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
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=160:284", "-frames:v", "3", str(tmp_dir / "d_%02d.png")],
            check=True, timeout=20,
        )
        vals, stds = [], []
        for p in sorted(tmp_dir.glob("d_*.png")):
            arr = np.asarray(Image.open(p).convert("L"), dtype=np.float32)
            vals.append(float(np.mean(arr)))
            stds.append(float(np.std(arr)))
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not vals:
            return True
        if (sum(vals) / len(vals)) > 185.0 or (sum(stds) / len(stds)) < 9.0:
            return False
        return True
    except Exception:
        return True


def _download_valid_stock_mp4(
    url: str,
    out_raw: Path,
    no_people: bool = True,
    is_wrath: bool = False,
    trim_start: float = 1.0,
    target_dur: float = 5.2,
    min_dur: float = 3.8,
    used_md5s: set[str] | None = None,
) -> bool:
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
        dl_md5 = _file_md5(tmp_dl)
        if used_md5s is not None and dl_md5 in used_md5s:
            return False

        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height:format=duration", "-of", "json", str(tmp_dl)],
            capture_output=True, text=True, timeout=15,
        )
        info = json.loads(pr.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        h = int(((info.get("streams") or [{}])[0]).get("height") or 0)
        if dur < min_dur or (h > 0 and h < 700):
            return False

        ss = trim_start if dur >= (target_dur + trim_start + 0.8) else (0.4 if dur >= (target_dur + 0.6) else 0.0)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{target_dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_raw)],
            check=True, timeout=60,
        )
        if not out_raw.exists() or out_raw.stat().st_size < 35000:
            return False
        if (no_people and _contains_human_or_face(out_raw)) or _contains_burned_text(out_raw):
            out_raw.unlink(missing_ok=True)
            return False
        if is_wrath and not _is_intense_wrath_clip(out_raw):
            out_raw.unlink(missing_ok=True)
            return False
        if used_md5s is not None:
            used_md5s.add(dl_md5)
        return True
    except Exception:
        return False
    finally:
        tmp_dl.unlink(missing_ok=True)


def _fetch_stock_from_pexels(task: dict, out_raw: Path, used_urls: set[str], used_stock_ids: set[str], used_md5s: set[str]) -> tuple[bool, str, str]:
    key = _get_pexels_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, "", ""
    no_people = (not task.get("allow_disbelievers_torment")) and (task.get("kind") not in ("char_portrait", "char_action"))
    is_wrath = _is_wrath_or_hellfire(tag)
    for page in range(1, 5):
        for q in queries:
            try:
                r = requests.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": key},
                    params={"query": q, "orientation": "portrait", "per_page": 15, "page": page},
                    timeout=20,
                )
                if r.status_code != 200:
                    continue
                for v in r.json().get("videos", []):
                    sid = f"pexels:{v.get('id')}"
                    if sid in used_stock_ids:
                        continue
                    dur = float(v.get("duration") or 0)
                    if dur < 4 or dur > 45 or not _is_clean_stock_metadata(v.get("url", ""), tag=tag, no_people=no_people):
                        continue
                    files = sorted([f for f in (v.get("video_files") or []) if int(f.get("height") or 0) >= 960], key=lambda x: abs(int(x.get("width") or 0) - 1080))
                    for vf in files:
                        u = vf.get("link")
                        if u and u not in used_urls:
                            if _download_valid_stock_mp4(u, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=1.0, target_dur=5.2, used_md5s=used_md5s):
                                used_urls.add(u)
                                used_stock_ids.add(sid)
                                return True, "stock:pexels_hd", sid
                            break
            except Exception:
                continue
    return False, "", ""


def _fetch_stock_from_pixabay(task: dict, out_raw: Path, used_urls: set[str], used_stock_ids: set[str], used_md5s: set[str]) -> tuple[bool, str, str]:
    key = _get_pixabay_key()
    tag = str(task.get("tag", ""))
    queries = STOCK_QUERY_MAP.get(tag)
    if not key or not queries:
        return False, "", ""
    no_people = (not task.get("allow_disbelievers_torment")) and (task.get("kind") not in ("char_portrait", "char_action"))
    is_wrath = _is_wrath_or_hellfire(tag)
    for page in range(1, 5):
        for q in queries:
            try:
                params = {"key": key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 1080, "min_height": 720}
                if tag not in NON_NATURE_STOCK_TAGS:
                    params["category"] = "nature"
                r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=20)
                if r.status_code != 200:
                    continue
                hits = r.json().get("hits", [])
                hits.sort(
                    key=lambda h: (1 if int(h.get("videos", {}).get("large", {}).get("height", 0)) > int(h.get("videos", {}).get("large", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100),
                    reverse=True,
                )
                for hit in hits[:15]:
                    sid = f"pixabay:{hit.get('id')}"
                    if sid in used_stock_ids:
                        continue
                    dur = float(hit.get("duration") or 0)
                    if dur < 4 or dur > 45 or not _is_clean_stock_metadata(hit.get("tags", ""), tag=tag, no_people=no_people):
                        continue
                    vids = hit.get("videos", {})
                    url = vids.get("large", {}).get("url") or vids.get("medium", {}).get("url")
                    if url and url not in used_urls and _download_valid_stock_mp4(url, out_raw, no_people=no_people, is_wrath=is_wrath, trim_start=1.0, target_dur=5.2, used_md5s=used_md5s):
                        used_urls.add(url)
                        used_stock_ids.add(sid)
                        return True, "stock:pixabay_hd", sid
            except Exception:
                continue
    return False, "", ""


def _fetch_open_stock_clip(task: dict, out_raw: Path, used_urls: set[str], used_stock_ids: set[str], used_md5s: set[str]) -> tuple[bool, str, str]:
    tag = str(task.get("tag", ""))
    if task.get("kind") in ("overlay", "char_portrait", "char_action"):
        return False, "", ""
    if tag in STOCK_QUERY_MAP:
        ok, src, sid = _fetch_stock_from_pexels(task, out_raw, used_urls, used_stock_ids, used_md5s)
        if ok:
            return True, src, sid
        ok, src, sid = _fetch_stock_from_pixabay(task, out_raw, used_urls, used_stock_ids, used_md5s)
        if ok:
            return True, src, sid
    return False, "", ""


def _clean_positive_prompt(task: dict) -> str:
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", str(task.get("prompt_en", "")), flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")
    kind, tag = task.get("kind", "world"), str(task.get("tag", ""))
    palette = MAGICAL_PALETTES[_stable_idx(tag, len(MAGICAL_PALETTES))]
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
    if task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith("world_miracle_"):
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
        return (mad >= (0.30 if is_overlay else 1.1)), round(mad, 2)
    except Exception:
        return True, 99.0


def _get_audio_dur(path: Path) -> float:
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=15)
        return float((r.stdout or "").strip() or 0)
    except Exception:
        return 0.0


def _measure_band_stats(media_path: Path, af_filter: str) -> tuple[float, float]:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(media_path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
        err = r.stderr or ""
        m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", err)
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", err)
        return (float(m_mean.group(1)) if m_mean else -99.0), (float(m_max.group(1)) if m_max else -99.0)
    except Exception:
        return -99.0, -99.0


def _passes_spectral_audit(media_path: Path, profile_cfg: dict) -> bool:
    overall_mean, _ = _measure_band_stats(media_path, "anull")
    if overall_mean <= -52.0:
        return False
    mode = profile_cfg.get("spectral_mode", "broad_clean")
    if mode == "deep_rumble":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=480")
        high_mean, _ = _measure_band_stats(media_path, "highpass=f=2200")
        if (high_mean - low_mean) > -11.0:
            print(f"   🚫 رُفض صوت لترددات حادة (high={high_mean:.1f}dB vs low={low_mean:.1f}dB).", flush=True)
            return False
    elif mode == "fire_low":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=550")
        bird_mean, _ = _measure_band_stats(media_path, "highpass=f=2600")
        if (bird_mean - low_mean) > -9.0:
            print(f"   🚫 رُفض صوت نار لترددات طيور/ماء عالية (high={bird_mean:.1f}dB vs low={low_mean:.1f}dB).", flush=True)
            return False
    elif mode == "ocean_surf":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=600")
        shrill_mean, _ = _measure_band_stats(media_path, "highpass=f=4200")
        if (shrill_mean - low_mean) > -4.0:
            print(f"   🚫 رُفض صوت بحر لترددات صاخبة/نوارس (shrill={shrill_mean:.1f}dB vs low={low_mean:.1f}dB).", flush=True)
            return False
    return True


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path, is_overlay: bool = False, tag: str = "") -> bool:
    is_wrath = _is_wrath_or_hellfire(tag)
    color_fx = (
        "format=yuv420p" if is_overlay
        else ("unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.28:brightness=-0.09:saturation=1.18,vignette=PI/3.8,format=yuv420p" if is_wrath
              else "unsharp=5:5:0.5:3:3:0.2,eq=saturation=1.16:contrast=1.08,format=yuv420p")
    )
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{color_fx},setsar=1", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)],
            check=True, timeout=120,
        )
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


def _mux_synced_audio_onto_video(video_mp4: Path, audio_media: Path, final_mp4: Path, profile_cfg: dict) -> bool:
    if not _passes_spectral_audit(audio_media, profile_cfg):
        return False
    post_af = profile_cfg.get("post_af", "anull")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-stream_loop", "-1", "-i", str(audio_media), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"{post_af},loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.15,afade=t=out:st=4.65:d=0.35", "-movflags", "+faststart", "-shortest", str(final_mp4)],
            check=True, timeout=90,
        )
        return final_mp4.exists() and final_mp4.stat().st_size > 25000
    except Exception:
        return False


def _meta_matches_audio_profile(meta_blob: str, prof: dict) -> bool:
    low = (meta_blob or "").lower()
    if any(bw in low for bw in BAD_AUDIO_GLOBAL):
        return False
    if any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("forbidden", set())):
        return False
    req = prof.get("required", set())
    if req and not any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req):
        return False
    return True


def _attach_sfx_from_freesound(video_mp4: Path, prof_name: str, out_with_audio_mp4: Path) -> bool:
    fs_key = _get_freesound_key()
    prof = AUDIO_PROFILES[prof_name]
    if not fs_key or not prof.get("queries"):
        return False
    for lic_filter in ('license:"Creative Commons 0" duration:[3 TO 180]', "duration:[3 TO 180]"):
        for q in prof["queries"]:
            try:
                r = requests.get(
                    "https://freesound.org/apiv2/search/text/",
                    params={"query": q, "filter": lic_filter, "fields": "id,name,previews,duration,tags,description", "page_size": 25, "token": fs_key},
                    timeout=20,
                )
                if r.status_code != 200:
                    print(f"   ⚠️ Freesound ({q}): HTTP {r.status_code}", flush=True)
                    continue
                results = r.json().get("results") or []
                for s in results:
                    meta_txt = f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}"
                    if not _meta_matches_audio_profile(meta_txt, prof):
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
                        if tmp_mp3.exists() and tmp_mp3.stat().st_size >= 20_000 and _get_audio_dur(tmp_mp3) >= 3.0:
                            if _mux_synced_audio_onto_video(video_mp4, tmp_mp3, out_with_audio_mp4, prof):
                                print(f"   🔊 [{prof_name}] صوت مطابق (Freesound): {str(s.get('name', ''))[:38]}", flush=True)
                                return True
                    finally:
                        tmp_mp3.unlink(missing_ok=True)
            except Exception:
                continue
    return False


def _attach_sfx_from_wikimedia(video_mp4: Path, prof_name: str, out_with_audio_mp4: Path) -> bool:
    prof = AUDIO_PROFILES[prof_name]
    cats = prof.get("wiki_cats") or []
    if not cats:
        return False
    urls: list[tuple[str, str]] = []
    for cat in cats:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "25", "prop": "imageinfo", "iiprop": "url|mime|size", "format": "json"}, timeout=20)
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "")
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if _meta_matches_audio_profile(title, prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                        urls.append((ii["url"], title))
        except Exception:
            pass
    random.shuffle(urls)
    for idx, (u, title) in enumerate(urls[:6]):
        tmp_aud = WORK_DIR / f"wk_aud_{idx}"
        try:
            dl = requests.get(u, headers=UA_HEADER, timeout=25, stream=True)
            if dl.status_code != 200:
                continue
            with open(tmp_aud, "wb") as f:
                for ch in dl.iter_content(32768):
                    f.write(ch)
            if tmp_aud.exists() and tmp_aud.stat().st_size >= 25_000 and _get_audio_dur(tmp_aud) >= 3.5:
                if _mux_synced_audio_onto_video(video_mp4, tmp_aud, out_with_audio_mp4, prof):
                    print(f"   🔊 [{prof_name}] صوت مطابق (Wikimedia): {title[:38]}", flush=True)
                    return True
        except Exception:
            pass
        finally:
            tmp_aud.unlink(missing_ok=True)
    return False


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


def _build_pending_lists(mode: str) -> tuple[list[dict], list[dict], int]:
    items = [it for it in bank_manifest.build_manifest().get("items", []) if not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    seen = {it.get("tag") for it in items if it.get("tag")}
    if bank_extra_catalog is not None:
        for extra in bank_extra_catalog.get_extra_items():
            tg = str(extra.get("tag", ""))
            if tg and not tg.startswith(("asma_", "nabawi_")) and tg not in seen:
                items.append(extra); seen.add(tg)

    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    if REBUILD_WRATH:
        pending = [it for it in items if _is_wrath_or_hellfire(str(it.get("tag", "")))]
    else:
        pending = [it for it in items if it.get("tag") not in existing]

    if mode == "stock":
        pending = [it for it in pending if it.get("tag") in STOCK_QUERY_MAP] or pending
    elif mode == "wrath":
        pending = [it for it in pending if _is_wrath_or_hellfire(str(it.get("tag", "")))] or pending
    elif mode == "miracles":
        pending = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")] or pending
    elif mode == "overlay":
        pending = [it for it in pending if it.get("kind") == "overlay"] or pending
    else:
        priority_order = [
            "islamic_volcano_eruption", "islamic_hellfire_warning",
            "islamic_okhdood_trench", "islamic_earthquake_earth_split",
            "islamic_mountains_crumbling", "islamic_thunderstorm_saiqah",
            "islamic_tsunami_boiling_seas", "islamic_super_tornado_hurricane",
            "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm",
            "islamic_cosmic_explosion", "islamic_stars_planets_collision",
            "islamic_solar_flare_collapse", "islamic_moon_splitting",
            "islamic_sea_parting", "islamic_saba_gardens_dam",
            "islamic_kingdom_ruins_collapse",
            "islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke",
            "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_chains_abyss",
            "islamic_hellfire_faces_tar", "islamic_hellfire_gates_zamharir",
            "islamic_ark_flood", "islamic_yajuj_majuj_swarm",
            "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth",
        ]
        pending.sort(key=lambda x: (
            priority_order.index(x["tag"]) if x["tag"] in priority_order else (
                30 if (x.get("scope") == "islamic" and x["tag"] in STOCK_QUERY_MAP) else (
                    45 if x["tag"] in STOCK_QUERY_MAP else (
                        60 if x.get("scope") == "islamic" else 80
                    )
                )
            ),
            x["tag"],
        ))

    stock_pool = [it for it in pending if it.get("tag") in STOCK_QUERY_MAP]
    return pending, stock_pool, len(items)


def main():
    try:
        deapi_key = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
        hf_tokens = _parse_hf_tokens()
        has_stock_keys = bool(_get_pixabay_key() or _get_pexels_key())
        if not deapi_key and not hf_tokens and not has_stock_keys:
            raise RuntimeError("❌ لا توجد مفاتيح مصادر متاحة.")

        if RESET_BANK:
            telegram_bank.reset_bank_state()
            _send_report("🧹 [المخزن] تم تصفير فهرس البنك المحلي للبدء النظيف.")
        else:
            _purge_removed_sacred_tags()
            sync_added = telegram_bank.sync_from_bot_updates(prune_deleted=True)
            if sync_added:
                _send_report(f"🔄 [المخزن] تمت مزامنة +{sync_added} شريحة من القناة.")

        pending_all, stock_pool, total_items = _build_pending_lists(BATCH_MODE)
        if not pending_all:
            _send_report("🎉 [المخزن] كل شرائح الكتالوج مكتملة ومرفوعة بالفعل في تلجرام!")
            return

        has_ai = bool(deapi_key or hf_tokens)
        work_queue = (list(pending_all) if (has_ai and BATCH_MODE != "stock") else list(stock_pool))
        if not work_queue:
            _send_report("ℹ️ [المخزن] لا توجد شرائح مناسبة للمحركات المتاحة حالياً.")
            return

        _, used_md5s, used_stock_ids = telegram_bank.get_used_media_fingerprints()
        used_stock_urls: set[str] = set()
        exhausted_tokens: set[str] = set()
        dead_spaces: set[str] = set()

        _send_report(
            f"🚀 [{CHANNEL_NAME_AR} | مصنع المخزن] دفعة حتى {BATCH_SIZE} شريحة | "
            f"صوت={'مفعل' if ENABLE_SYNC_AUDIO else 'معطل'} | Freesound={bool(_get_freesound_key())} | "
            f"Pexels={bool(_get_pexels_key())} | Pixabay={bool(_get_pixabay_key())} | "
            f"بصمات مخزنة={len(used_stock_ids)} | HF×{len(hf_tokens)}"
        )

        ok_tags, failed = [], []
        attempted_tags: set[str] = set()
        ai_exhausted_notified = False
        idx = 0

        while work_queue and len(ok_tags) < BATCH_SIZE and idx < BATCH_SIZE * 2:
            ai_available = bool(deapi_key) or (len(exhausted_tokens) < len(hf_tokens))
            task = work_queue.pop(0)
            tag = task["tag"]
            if tag in attempted_tags:
                continue

            if (not ai_available or BATCH_MODE == "stock") and tag not in STOCK_QUERY_MAP:
                if not ai_exhausted_notified and has_ai and BATCH_MODE != "stock":
                    _send_report("⚠️ [المخزن] نفدت حصة توكنات HF/deAPI — تحويل تلقائي لاستكمال الدفعة من المواقع الخارجية (Pexels/Pixabay)!")
                    ai_exhausted_notified = True
                replacement = next((it for it in stock_pool if it["tag"] not in attempted_tags), None)
                if replacement:
                    task = replacement
                    tag = task["tag"]
                else:
                    continue

            attempted_tags.add(tag)
            idx += 1
            is_overlay = task.get("kind") == "overlay"
            raw_mp4, hd_mp4, hd_audio_mp4 = WORK_DIR / f"raw_{tag}.mp4", WORK_DIR / f"{tag}.mp4", WORK_DIR / f"{tag}_av.mp4"
            t0 = time.time()

            ok, src_used, stock_id = _fetch_open_stock_clip(task, raw_mp4, used_stock_urls, used_stock_ids, used_md5s)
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
                if not ok and len(exhausted_tokens) < len(hf_tokens):
                    ok, res_msg = _generate_via_hf_zerogpu(task, hf_tokens, exhausted_tokens, dead_spaces, raw_mp4)
                    if ok:
                        src_used = res_msg
                    else:
                        err_msg = res_msg

            if not ok:
                failed.append(f"#{tag}: {err_msg or 'غير متاح'}")
                _send_report(f"❌ [{idx}] فشل #{tag}: {(err_msg or 'غير متاح')[:180]}")
                if not (bool(deapi_key) or len(exhausted_tokens) < len(hf_tokens)):
                    for st_it in stock_pool:
                        if st_it["tag"] not in attempted_tags and all(w["tag"] != st_it["tag"] for w in work_queue):
                            work_queue.append(st_it)
                continue

            motion_ok, mad = _verify_video_motion(raw_mp4, is_overlay=is_overlay)
            if not motion_ok or (not is_overlay and _contains_burned_text(raw_mp4)):
                failed.append(f"#{tag}: فشل فحص الحركة/الكتابة")
                raw_mp4.unlink(missing_ok=True)
                continue

            encoded_ok = _encode_vertical_hd(raw_mp4, hd_mp4, is_overlay=is_overlay, tag=tag)
            style_tag = "كوارث/عذاب مهيب" if _is_wrath_or_hellfire(tag) else "قصة/عالم سينمائي"
            if encoded_ok:
                final_upload = hd_mp4
                prof_name = _audio_profile_for_task(task)
                audio_badge = "✨ طبقة صامتة" if is_overlay else ("🔇 صامت نقي (بلا ضجيج)" if not prof_name else "🔇 صامت نقي (لا يوجد صوت مطابق)")
                if prof_name and ENABLE_SYNC_AUDIO:
                    if _attach_sfx_from_freesound(hd_mp4, prof_name, hd_audio_mp4):
                        final_upload, audio_badge = hd_audio_mp4, "🔊 صوت مفحوص (Freesound)"
                    elif _attach_sfx_from_wikimedia(hd_mp4, prof_name, hd_audio_mp4):
                        final_upload, audio_badge = hd_audio_mp4, "🔊 صوت مفحوص (Wikimedia)"

                if telegram_bank.upload_clip_to_bank(
                    final_upload,
                    tag=tag,
                    scope=task.get("scope", "shared"),
                    kind=task.get("kind", "world"),
                    duration=5.0,
                    source=src_used or "api_bank",
                    save_state=True,
                    replace=True,
                    stock_id=stock_id,
                ):
                    ok_tags.append(tag)
                    _send_report(f"✅ [{len(ok_tags)}/{BATCH_SIZE}] #{tag} ({style_tag} | {src_used} | {audio_badge} | حركة={mad} | {(time.time()-t0):.0f} ث)")
                else:
                    failed.append(f"#{tag}: فشل الرفع للمخزن")

            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)
            hd_audio_mp4.unlink(missing_ok=True)

        if ok_tags:
            _publish_pinned_index()

        _send_report(f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {max(0, len(pending_all) - len(ok_tags))}/{total_items}")
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
