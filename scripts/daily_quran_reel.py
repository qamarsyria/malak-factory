#!/usr/bin/env python3
"""
scripts/daily_quran_reel.py
===========================
المصنع الذكي السريع للريلز القرآني (ملاك المعرفة + الحوقلة):
- يقرأ Gemini تفسير كل آية ويطابقها أولاً مع مخزن تلجرام، وإن لم يجد مشهداً مطابقاً يتخيل مشهداً جديداً
  وفق الضوابط الشرعية (دون تجسيد للذات الإلهية أو الملائكة أو الأنبياء أو الصحابة، مع إباحة تجسيد عذاب الكفار والشر)
  ويرسله عبر state/gemini_bank_catalog.json إلى مصنع الشرائح لبنائه وتخزينه للأبد.
- فرز سريع للصور المصغرة وفحص 4 إطارات مباشرة قبل أي تشفير FFmpeg لإنجاز الريلز في دقائق.
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import io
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

try:
    import telegram_bank
except Exception:
    telegram_bank = None

try:
    import bank_manifest
except Exception:
    bank_manifest = None

try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY = ""
    _CFG_FREESOUND_KEY = ""
    _CFG_HASHTAGS = "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"

try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/7.2 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لاحول ولاقوة الا بالله"

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة وآيات العذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {
    "islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss",
    "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir",
    "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light",
}

QURAN_PASSAGES: list[dict] = [
    {"id": "thunder_13_12", "category": "thunder", "surah": 13, "start": 12, "max_end": 18},
    {"id": "hellfire_67_6", "category": "hellfire", "surah": 67, "start": 6, "max_end": 14},
    {"id": "haqqah_69_13", "category": "earthquake", "surah": 69, "start": 13, "max_end": 37},
    {"id": "takwir_81_1", "category": "cosmos", "surah": 81, "start": 1, "max_end": 19},
    {"id": "infitar_82_1", "category": "cosmos", "surah": 82, "start": 1, "max_end": 19},
    {"id": "inshiqaq_84_1", "category": "cosmos", "surah": 84, "start": 1, "max_end": 19},
    {"id": "naba_78_17", "category": "hellfire", "surah": 78, "start": 17, "max_end": 30},
    {"id": "ghashiyah_88_1", "category": "hellfire", "surah": 88, "start": 1, "max_end": 16},
    {"id": "dukhan_44_43", "category": "hellfire", "surah": 44, "start": 43, "max_end": 56},
    {"id": "saffat_37_62", "category": "hellfire", "surah": 37, "start": 62, "max_end": 74},
    {"id": "ibrahim_14_42", "category": "hellfire", "surah": 14, "start": 42, "max_end": 52},
    {"id": "hajj_22_1", "category": "earthquake", "surah": 22, "start": 1, "max_end": 7},
    {"id": "hajj_22_19", "category": "hellfire", "surah": 22, "start": 19, "max_end": 25},
    {"id": "haqqah_69_4", "category": "wind", "surah": 69, "start": 4, "max_end": 14},
    {"id": "buruj_85_1", "category": "hellfire", "surah": 85, "start": 1, "max_end": 16},
    {"id": "muddathir_74_26", "category": "hellfire", "surah": 74, "start": 26, "max_end": 38},
    {"id": "waqiah_56_41", "category": "hellfire", "surah": 56, "start": 41, "max_end": 59},
    {"id": "maarij_70_8", "category": "cosmos", "surah": 70, "start": 8, "max_end": 21},
    {"id": "mursalat_77_8", "category": "cosmos", "surah": 77, "start": 8, "max_end": 24},
    {"id": "mursalat_77_29", "category": "hellfire", "surah": 77, "start": 29, "max_end": 40},
    {"id": "naml_27_87", "category": "earthquake", "surah": 27, "start": 87, "max_end": 93},
    {"id": "fatir_35_36", "category": "hellfire", "surah": 35, "start": 36, "max_end": 41},
    {"id": "fussilat_41_13", "category": "thunder", "surah": 41, "start": 13, "max_end": 22},
    {"id": "yasin_36_49", "category": "earthquake", "surah": 36, "start": 49, "max_end": 58},
    {"id": "hud_11_40", "category": "stories", "surah": 11, "start": 40, "max_end": 46},
    {"id": "qamar_54_11", "category": "rain", "surah": 54, "start": 11, "max_end": 22},
    {"id": "araf_7_133", "category": "flood", "surah": 7, "start": 133, "max_end": 138},
    {"id": "qasas_28_78", "category": "stories", "surah": 28, "start": 78, "max_end": 84},
    {"id": "shuara_26_61", "category": "stories", "surah": 26, "start": 61, "max_end": 69},
    {"id": "anbiya_21_68", "category": "stories", "surah": 21, "start": 68, "max_end": 75},
    {"id": "anbiya_21_83", "category": "stories", "surah": 21, "start": 83, "max_end": 90},
    {"id": "kahf_18_94", "category": "stories", "surah": 18, "start": 94, "max_end": 102},
    {"id": "rahman_55_46", "category": "paradise", "surah": 55, "start": 46, "max_end": 61},
    {"id": "insan_76_11", "category": "paradise", "surah": 76, "start": 11, "max_end": 22},
    {"id": "waqiah_56_10", "category": "paradise", "surah": 56, "start": 10, "max_end": 26},
    {"id": "hashr_59_21", "category": "paradise", "surah": 59, "start": 21, "max_end": 24},
    {"id": "zumar_39_53", "category": "paradise", "surah": 39, "start": 53, "max_end": 59},
    {"id": "fajr_89_27", "category": "paradise", "surah": 89, "start": 27, "max_end": 30},
]

AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": {
        "triggers": ["جهنم", "نار", "نارا", "جحيم", "سعير", "سقر", "لظي", "حطمه", "زقوم", "حميم", "غساق", "سموم", "يحموم", "مهل", "قطران", "شواظ", "وقود", "شرر", "تصلي", "يصلي", "عذاب", "سلاسل", "اغلال", "مقامع", "انكال", "شهيق", "تغيظ", "تلفح", "افئده", "موصده", "موقد", "خزنه", "نحاس", "اصحاب الشمال", "تغلي", "كالحون"],
        "bank_tags": ["islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_hellfire_warning", "islamic_okhdood_trench", "islamic_volcano_eruption", "world_volcano_canyon"],
        "fallback_themes": ["earthquake", "thunder", "cosmos"],
        "stock_queries": ["volcano lava", "molten lava", "wildfire smoke", "fire embers dark"],
        "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption", "volcano", "smoke"},
        "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern", "campfire", "bonfire", "fuji", "snow", "snowy", "glacier", "winter", "ice", "tourist", "hiking", "flower", "rose", "roses", "garden", "sunrise", "sunset"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["wildfire", "fire roar", "flames burning"], "sfx_required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning"},
        "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "nature", "forest", "woods", "water", "river", "stream", "creek", "brook", "rain", "ocean", "sea", "wave", "waterfall", "pond", "lake", "frog", "cricket", "campfire", "bonfire", "fireplace", "bbq", "kitchen", "stove", "candle", "wind"},
        "wiki_cats": ["Category:Sounds of burning"], "spectral_mode": "fire_low", "sfx_post_af": "lowpass=f=1800,bass=g=5:f=80",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.24:brightness=-0.09:saturation=1.20,colorbalance=rs=0.06:gs=-0.03:bs=-0.06,vignette=PI/3.6", "is_wrath": True,
    },
    "thunder": {
        "triggers": ["رعد", "برق", "صاعق", "صواعق", "صيح", "يسبح الرعد", "خوفا وطمعا", "السحاب الثقال"],
        "bank_tags": ["islamic_thunderstorm_saiqah", "islamic_super_tornado_hurricane", "world_rainy_mist"],
        "fallback_themes": ["rain", "wind", "hellfire"],
        "stock_queries": ["lightning storm", "thunderstorm clouds", "dark storm sky", "lightning night"],
        "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds", "dark"},
        "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["thunderclap", "thunderstorm", "thunder"], "sfx_required": {"thunder", "thunderclap", "thunderstorm", "lightning"},
        "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "city", "traffic", "cricket", "frog"},
        "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1400,bass=g=5:f=80",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.24:brightness=-0.10:saturation=1.15,colorbalance=rs=-0.05:gs=0.00:bs=0.06,vignette=PI/3.6", "is_wrath": True,
    },
    "rain": {
        "triggers": ["مطر", "ماء منهمر", "سحاب", "ودق", "غمام", "ابواب السماء بماء", "سيل", "امطرنا", "غيث"],
        "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah", "islamic_ark_flood"],
        "fallback_themes": ["thunder", "flood", "wind"],
        "stock_queries": ["heavy rain", "rainstorm forest", "dark rain clouds", "pouring rain"],
        "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds"},
        "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["heavy rain", "rainstorm", "pouring rain"], "sfx_required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"},
        "sfx_forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle"},
        "wiki_cats": ["Category:Sounds of rain"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3800",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.20:brightness=-0.09:saturation=1.10,colorbalance=rs=-0.04:gs=0.01:bs=0.05,vignette=PI/3.6", "is_wrath": True,
    },
    "wind": {
        "triggers": ["ريح", "صرصر", "عاتيه", "عاصف", "حاصب", "حجاره", "سجيل", "طير", "ابابيل", "عقيم", "اعجاز نخل", "رماد", "اعصار", "هبوب", "ثلج", "جراد", "ياجوج", "ماجوج", "ينسلون"],
        "bank_tags": ["islamic_yajuj_majuj_swarm", "islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_lut_upside_stones", "islamic_ababil_elephant", "islamic_hud_wind"],
        "fallback_themes": ["thunder", "earthquake", "cosmos"],
        "stock_queries": ["tornado storm", "hurricane clouds", "sandstorm desert", "dust storm"],
        "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister"},
        "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["howling wind", "strong wind", "wind storm"], "sfx_required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"},
        "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves"},
        "wiki_cats": ["Category:Recordings of wind"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1200",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.08:saturation=1.12,vignette=PI/3.6", "is_wrath": True,
    },
    "earthquake": {
        "triggers": ["زلزل", "زلزال", "دكت", "دكا", "رجه", "رجف", "بست", "نسفت", "سيرت", "عهن", "جبال", "خسف", "تشقق", "تصعد", "مدت", "القت ما فيها", "قبور", "بعثرت", "اثقال", "قارعه", "طامه", "صاخه", "حاقه", "تنهار", "دمار"],
        "bank_tags": ["islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse", "islamic_sirat_bridge_light", "islamic_volcano_eruption"],
        "fallback_themes": ["hellfire", "thunder", "cosmos"],
        "stock_queries": ["volcano eruption", "mountain fog dark", "canyon desert rocks", "avalanche mountain"],
        "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "volcano", "eruption", "cracked", "rocks", "mountain", "canyon", "collapse"},
        "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "waves", "ocean", "sea", "beach", "surf", "coast", "sailboat"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["earthquake", "avalanche", "rockslide", "landslide"], "sfx_required": {"earthquake", "avalanche", "rockslide", "landslide", "tremor", "volcano", "eruption"},
        "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "splash", "steam"},
        "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=550,bass=g=8:f=60",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.08:saturation=1.10,colorbalance=rs=0.03:gs=0.00:bs=-0.03,vignette=PI/3.6", "is_wrath": True,
    },
    "flood": {
        "triggers": ["بحار", "بحر", "سجرت", "فجرت", "طوفان", "موج", "غرق", "اغرقنا", "عيونا", "سفينه", "جري", "تبتلع", "يغيض", "اليم", "نهر", "عرم", "فرعون"],
        "bank_tags": ["islamic_ark_flood", "islamic_tsunami_boiling_seas", "islamic_pharaoh_army_drowning", "islamic_sea_parting", "islamic_saba_gardens_dam", "world_ocean_night"],
        "fallback_themes": ["rain", "thunder", "wind"],
        "stock_queries": ["stormy ocean waves", "dark ocean waves", "raging river flood", "tsunami wave"],
        "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"},
        "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["ocean waves", "sea waves", "storm waves"], "sfx_required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"},
        "sfx_forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "rain", "fountain", "stream", "brook", "sink", "toilet"},
        "wiki_cats": [], "spectral_mode": "ocean_surf", "sfx_post_af": "lowpass=f=2400,bass=g=4:f=90",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.09:saturation=1.16,colorbalance=rs=-0.05:gs=0.00:bs=0.06,vignette=PI/3.6", "is_wrath": True,
    },
    "cosmos": {
        "triggers": ["سماء", "سماوات", "شمس", "قمر", "نجوم", "كواكب", "كورت", "انكدرت", "انفطرت", "انتثرت", "انشقت", "كشطت", "طمست", "فرجت", "ورده كالدهان", "بروج", "صور", "نفخ", "افلاك", "ليل", "فلق", "ظلم", "فزع"],
        "bank_tags": ["islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_moon_splitting", "islamic_quran_night_qadr", "world_starry_aurora"],
        "fallback_themes": ["thunder", "earthquake", "paradise"],
        "stock_queries": ["galaxy nebula", "deep space stars", "milky way night", "aurora night sky", "dramatic clouds sky"],
        "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "planet", "cosmos", "stars", "aurora", "milky", "night", "sky", "clouds"},
        "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength", "solar panel", "panel", "photovoltaic", "turbine", "windmill", "building", "city"},
        "allow_uncategorized_pixabay": True, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [],
        "spectral_mode": "broad_clean", "sfx_post_af": "anull",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.20:brightness=-0.07:saturation=1.18,vignette=PI/3.6", "is_wrath": True,
    },
    "stories": {
        "triggers": ["نوح", "موسي", "فرعون", "ابراهيم", "ايوب", "يونس", "قارون", "ياجوج", "ماجوج", "سفينه", "الحوت", "البحر", "اليم", "السد", "النبي"],
        "bank_tags": ["islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning", "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale", "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth", "islamic_dhul_qarnayn_iron_wall"],
        "fallback_themes": ["earthquake", "flood", "cosmos"],
        "stock_queries": ["dark mountain canyon", "stormy ocean waves", "desert mountains mist", "volcano molten lava"],
        "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky", "canyon", "volcano", "lava"},
        "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["strong wind", "ocean waves"], "sfx_required": {"wind", "ocean", "wave", "waves", "sea"},
        "sfx_forbidden": {"bird", "chirp", "city", "traffic", "music", "speech"}, "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=2200",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.15:brightness=-0.04:saturation=1.15,vignette=PI/4.0", "is_wrath": False,
    },
    "paradise": {
        "triggers": ["جنه", "جنات", "انهار", "نعيم", "رضي", "فوز", "متقين", "ابرار", "مغفره", "رحمه", "فردوس", "سندس", "استبرق", "عيون", "فواكه", "سلام", "مطمئنه", "خشع"],
        "bank_tags": ["islamic_paradise_gates", "islamic_angels_light", "world_crystal_waterfall", "world_enchanted_forest", "world_calm_river", "islamic_adam_clay_garden"],
        "fallback_themes": ["cosmos", "stories", "rain"],
        "stock_queries": ["waterfall forest", "sunbeams forest", "emerald river", "misty green forest"],
        "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green"},
        "forbidden_tags": {"city", "park", "bench", "bridge", "tourist", "road"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["waterfall", "flowing river", "river stream"], "sfx_required": {"waterfall", "river", "stream"},
        "sfx_forbidden": {"city", "traffic", "crowd", "car", "speech", "voice", "bird", "chirp"},
        "wiki_cats": ["Category:Audio files of waterfalls", "Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3400",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.00:saturation=1.18", "is_wrath": False,
    },
}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news", "graphic", "chart", "infographic", "lower third", "banner", "template",
    "promo", "typography", "letter", "word", "alphabet", "font", "subtitle", "caption", "sign", "neon sign", "billboard", "screen", "laptop", "phone",
    "animation", "cartoon", "3d", "render", "briefing", "interview", "press", "military", "army", "soldier", "exercise", "idf", "war", "weapon",
    "satellite", "radar", "map", "forecast", "reporter", "street", "car", "city", "traffic", "dance", "wedding", "fashion", "office", "game", "hand",
    "bonfire", "campfire", "fireplace", "hearth", "candle", "candles", "wax", "wick", "match", "matches", "matchstick", "lighter", "sparkler", "firework", "fireworks",
    "cigarette", "cigar", "incense", "torch", "bbq", "grill", "kitchen", "stove", "macro", "closeup", "close-up", "birthday", "romantic", "cozy",
    "toy", "miniature", "model", "countdown", "timer", "number", "numbers", "digits", "clock", "sdo", "nasa", "solar panel", "photovoltaic",
}
BAD_AUDIO_GLOBAL = {
    "music", "song", "singing", "melody", "guitar", "piano", "synth", "beat", "drum", "bass", "chord", "loop", "vocal", "speech", "talking", "voice", "choir",
    "violin", "flute", "orchestra", "instrumental", "spoken", "pronunciation", "wiktionary", "narrator", "narration", "announcer", "woman", "female", "male",
    "girl", "boy", "man", "child", "baby", "laugh", "scream", "crowd", "people", "en-us-", "en-uk-", "en-gb-", "de-", "fr-", "es-", "ll-q", "tts", "reading",
    "alarm", "siren", "kitchen", "sink", "toilet", "bathtub", "glass", "tram", "relax", "sleep", "meditation", "cozy", "asmr", "morning",
}
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")

ARABIC_SURAH_FALLBACK = {
    1: "الفاتحة", 2: "البقرة", 3: "آل عمران", 4: "النساء", 5: "المائدة", 6: "الأنعام", 7: "الأعراف", 8: "الأنفال", 9: "التوبة", 10: "يونس",
    11: "هود", 12: "يوسف", 13: "الرعد", 14: "إبراهيم", 15: "الحجر", 16: "النحل", 17: "الإسراء", 18: "الكهف", 19: "مريم", 20: "طه",
    21: "الأنبياء", 22: "الحج", 23: "المؤمنون", 24: "النور", 25: "الفرقان", 26: "الشعراء", 27: "النمل", 28: "القصص", 29: "العنكبوت", 30: "الروم",
    31: "لقمان", 32: "السجدة", 33: "الأحزاب", 34: "سبأ", 35: "فاطر", 36: "يس", 37: "الصافات", 38: "ص", 39: "الزمر", 40: "غافر",
    41: "فصلت", 42: "الشورى", 43: "الزخرف", 44: "الدخان", 45: "الجاثية", 46: "الأحقاف", 47: "محمد", 48: "الفتح", 49: "الحجرات", 50: "ق",
    51: "الذاريات", 52: "الطور", 53: "النجم", 54: "القمر", 55: "الرحمن", 56: "الواقعة", 57: "الحديد", 58: "المجادلة", 59: "الحشر", 60: "الممتحنة",
    61: "الصف", 62: "الجمعة", 63: "المنافقون", 64: "التغابن", 65: "الطلاق", 66: "التحريم", 67: "الملك", 68: "القلم", 69: "الحاقة", 70: "المعارج",
    71: "نوح", 72: "الجن", 73: "المزمل", 74: "المدثر", 75: "القيامة", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 79: "النازعات", 80: "عبس",
    81: "التكوير", 82: "الانفطار", 83: "المطففين", 84: "الانشقاق", 85: "البروج", 86: "الطارق", 87: "الأعلى", 88: "الغاشية", 89: "الفجر", 90: "البلد",
    91: "الشمس", 92: "الليل", 93: "الضحى", 94: "الشرح", 95: "التين", 96: "العلق", 97: "القدر", 98: "البينة", 99: "الزلزلة", 100: "العاديات",
    101: "القارعة", 102: "التكاثر", 103: "العصر", 104: "الهمزة", 105: "الفيل", 106: "قريش", 107: "الماعون", 108: "الكوثر", 109: "الكافرون", 110: "النصر",
    111: "المسد", 112: "الإخلاص", 113: "الفلق", 114: "الناس",
}


class _GeminiPoolClient:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _next_key(self) -> str | None:
        now = time.time()
        for _ in range(len(self.keys)):
            k = self.keys[self.idx]
            self.idx = (self.idx + 1) % len(self.keys)
            if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                return k
        return None

    def call_json(self, parts: list[dict], temperature: float = 0.15) -> dict | list | None:
        if not self.available():
            return None
        for _ in range(max(len(self.keys), 2)):
            key = self._next_key()
            if not key:
                break
            for model in self.models:
                if model in self.dead_models:
                    continue
                try:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        headers={"Content-Type": "application/json", "x-goog-api-key": key},
                        json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"}},
                        timeout=18,
                    )
                    if r.status_code in (401, 403):
                        self.dead.add(key); break
                    if r.status_code == 404:
                        self.dead_models.add(model); continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0; break
                    if r.status_code != 200:
                        continue
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()
                    if txt:
                        return json.loads(re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip())
                except Exception:
                    continue
        return None


def _dl_file(url: str, dest: Path, timeout: int = 30, min_bytes: int = 2500) -> bool:
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=timeout, stream=True)
        if r.status_code != 200:
            return False
        with open(dest, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        return dest.exists() and dest.stat().st_size >= min_bytes
    except Exception:
        return False


def _norm_ar(text: str) -> str:
    text = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    return text.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").lower().strip()


def _ar_digits(num: int) -> str:
    return str(num).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {"reciter_idx": d.get("reciter_idx", 0), "used_passages": d.get("used_passages", []), "used_passages_hawqala": d.get("used_passages_hawqala", []), "history": d.get("history", [])}
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=12)
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_db(path: Path, af_filter: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=18)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception:
        return -99.0


def _passes_spectral_audit(media_path: Path, prof: dict) -> bool:
    if _measure_band_db(media_path, "anull") <= -52.0:
        return False
    mode = prof.get("spectral_mode", "broad_clean")
    if mode == "deep_rumble" and (_measure_band_db(media_path, "highpass=f=2200") - _measure_band_db(media_path, "lowpass=f=480")) > -11.0:
        return False
    if mode == "fire_low" and (_measure_band_db(media_path, "highpass=f=2600") - _measure_band_db(media_path, "lowpass=f=550")) > -9.0:
        return False
    if mode == "ocean_surf" and (_measure_band_db(media_path, "highpass=f=4200") - _measure_band_db(media_path, "lowpass=f=600")) > -4.0:
        return False
    return True


def _is_theme_matched_metadata(text_blob: str, theme: str, extra_forbidden: set[str] | None = None, strict_required: bool = True) -> bool:
    low = (text_blob or "").lower()
    if _repo_is_safe_tag and text_blob:
        try:
            if not _repo_is_safe_tag(text_blob):
                return False
        except Exception:
            pass
    prof = AYAH_SCENE_PROFILES[theme]
    for w in BAD_STOCK_WORDS | prof.get("forbidden_tags", set()) | (extra_forbidden or set()):
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False
    if strict_required:
        req = prof.get("required_tags", set())
        if req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rt in low for rt in req):
            return False
    return True


def _extract_4_frames_fast(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, ss + grab_dur * frac):.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854", "-q:v", "3", str(fp)], check=True, timeout=10)
            if fp.exists() and fp.stat().st_size > 1200:
                frames.append(fp)
        except Exception:
            continue
    return frames


def _frames_have_human_or_face(frames: list[Path]) -> bool:
    try:
        import cv2
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            img = cv2.imread(str(p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            bodies, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(bodies) > 0 and any(float(w) > 0.72 for w in weights):
                return True
    except Exception:
        pass
    return False


def _frames_have_burned_text(frames: list[Path]) -> bool:
    if not shutil.which("tesseract") or not frames:
        return False
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang = "eng+ara" if "ara" in langs else "eng"
        cross: dict[str, set[int]] = {}
        for f_idx, img_p in enumerate(frames[:3]):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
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
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES):
                    print(f"   🚫 رُفضت شريحة (OCR: {raw}).", flush=True)
                    return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c):
                    aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {raw}).", flush=True)
                        return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1:
                    print(f"   🚫 رُفضت شريحة (OCR سطر: {t1['raw']}).", flush=True)
                    return True
    except Exception:
        pass
    return False


def _frames_pass_motion_and_wrath(frames: list[Path], is_wrath: bool) -> bool:
    if len(frames) < 2:
        return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        if (sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)) < 0.9:
            return False
        if is_wrath and ((sum(float(np.mean(a)) for a in arrs) / len(arrs)) > 188.0 or (sum(float(np.std(a)) for a in arrs) / len(arrs)) < 8.5):
            return False
    except Exception:
        pass
    return True


def _gemini_vision_inspect_frames(frames: list[Path], tafsir_brief: str, allow_humans: bool, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available() or len(frames) < 2:
        return True
    try:
        from PIL import Image
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        for i, p in enumerate(frames[:4]):
            with Image.open(p) as im:
                grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
        buf = io.BytesIO()
        grid.save(buf, "JPEG", quality=80)
        h_rule = "Ignore distant silhouettes if torment scene; reject close-up modern portraits." if allow_humans else "has_humans_or_faces MUST be true if ANY person, face, hand, or silhouette appears prominently."
        prompt = (
            f"Inspect this 2x2 grid from a stock nature/atmospheric video for a Quran Reel. Target atmosphere: {tafsir_brief}\n"
            f"Accept cinematic nature/cosmos/mountains/fire/storm representing the verse mood.\n"
            f"1. has_text_or_numbers: true if ANY text, numbers, logo, watermark, or subtitle appears.\n"
            f"2. has_humans_or_faces: {h_rule}\n"
            f"3. is_unfitting: true if solar panels, wind turbines, cities, cars, modern walls, candles/lighters, reptiles/snakes, or sunny beaches.\n"
            f"4. matches_scene: true if visuals fit or symbolize the target Quranic atmosphere.\n"
            f'JSON only: {{"has_text_or_numbers": false, "has_humans_or_faces": false, "is_unfitting": false, "matches_scene": true, "reason": "short"}}'
        )
        res = gemini.call_json([{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}}], temperature=0.05)
        if isinstance(res, dict) and (res.get("has_text_or_numbers") or res.get("is_unfitting") or (not allow_humans and res.get("has_humans_or_faces")) or (res.get("matches_scene") is False)):
            print(f"   👁️🚫 رُفضت بصرياً عبر Gemini Vision: {res.get('reason', res)}", flush=True)
            return False
    except Exception:
        pass
    return True


def _batch_prescreen_thumbnails(candidates: list[dict], tafsir_brief: str, gemini: _GeminiPoolClient | None) -> list[dict]:
    if not candidates or not gemini or not gemini.available():
        return candidates
    batch = [c for c in candidates if c.get("thumb")][:6]
    if len(batch) < 2:
        return candidates

    def _dl_t(it: dict):
        try:
            r = requests.get(it["thumb"], headers=UA_HEADER, timeout=7)
            return (it, r.content) if (r.status_code == 200 and len(r.content) > 1500) else (it, None)
        except Exception:
            return it, None

    with ThreadPoolExecutor(max_workers=6) as ex:
        valid = [(it, raw) for it, raw in ex.map(_dl_t, batch) if raw]
    if len(valid) < 2:
        return candidates
    try:
        from PIL import Image, ImageDraw, ImageFont
        cols = 3 if len(valid) >= 3 else 2
        sheet = Image.new("RGB", (cols * 260, math.ceil(len(valid) / cols) * 260), (15, 15, 15))
        draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=28)
        except Exception:
            font = ImageFont.load_default()
        for idx, (_, raw_bytes) in enumerate(valid):
            with Image.open(io.BytesIO(raw_bytes)) as im:
                rgb = im.convert("RGB")
                rgb.thumbnail((260, 260), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 260, (idx // cols) * 260
                sheet.paste(rgb, (x0 + (260 - rgb.width) // 2, y0 + (260 - rgb.height) // 2))
                draw.rectangle([x0 + 6, y0 + 6, x0 + 42, y0 + 40], fill=(0, 0, 0))
                draw.text((x0 + 15, y0 + 9), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO()
        sheet.save(buf, "JPEG", quality=78)
        res = gemini.call_json([
            {"text": f"Pre-screen {len(valid)} numbered stock thumbnails for Quran Reel ({tafsir_brief}). Keep ONLY numbers with NO scene text/watermarks, NO people/faces/animals/snakes/solar panels/cities/cars/candles/beaches, and matching dramatic nature. JSON: {{\"approved\": [1, 3]}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ], temperature=0.05)
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز الصور المصغرة] قُبل {len(kept)} من {len(valid)} قبل تحميل أي فيديو.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception:
        pass
    return candidates


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=15)
        if r.status_code == 200 and r.json().get("code") == 200:
            cnt = int(r.json()["data"].get("numberOfAyahs") or 0)
            if cnt > 0:
                return f"سُورَةُ {ARABIC_SURAH_FALLBACK.get(surah, surah)}", cnt
    except Exception:
        pass
    return f"سُورَةُ {ARABIC_SURAH_FALLBACK.get(surah, surah)}", 286


def _fetch_ayah_exact_quran_text(surah: int, ayah: int) -> str:
    for url in (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple"):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (txt := str(r.json()["data"]["text"]).strip()):
                return txt
        except Exception:
            pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=15)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses and verses[0].get("text_imlaei"):
        return verses[0]["text_imlaei"].strip()
    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _download_ayah_audio_for_reciter(surah: int, ayah: int, reciter_cfg: dict, out_mp3: Path) -> bool:
    for folder in reciter_cfg.get("folders", []):
        if _dl_file(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", out_mp3, 25):
            return True
    if q_id := reciter_cfg.get("quran_com_id"):
        try:
            r = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=15)
            files = (r.json().get("audio_files") or []) if r.status_code == 200 else []
            if files:
                u = files[0]["url"]
                if _dl_file(u if u.startswith("http") else "https://verses.quran.com/" + u.lstrip("/"), out_mp3, 25):
                    return True
        except Exception:
            pass
    if aq_ed := reciter_cfg.get("alquran_cloud"):
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq_ed}", timeout=15)
            aud_url = ((r.json().get("data") or {}).get("audio")) if (r.status_code == 200 and r.json().get("code") == 200) else ""
            if aud_url and _dl_file(aud_url, out_mp3, 25):
                return True
        except Exception:
            pass
    return False


def _render_pango_trimmed(text: str, font_desc: str, wrap_width: int, max_fit_width: int, out_png: Path, margin_px: int = 28) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"):
        return False
    subprocess.run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_width}", f"--margin={margin_px}", f"--text={text}", f"--output={out_png}"], check=True, capture_output=True, timeout=18)
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False
    im = Image.open(out_png).convert("RGBA")
    if bbox := im.getbbox():
        im = im.crop(bbox)
    if im.width > max_fit_width:
        im = im.resize((max_fit_width, max(1, int(im.height * (max_fit_width / float(im.width))))), Image.Resampling.LANCZOS)
    if im.height > 440:
        im = im.resize((max(1, int(im.width * (440.0 / float(im.height)))), 440), Image.Resampling.LANCZOS)
    im.save(out_png, "PNG")
    return True


def _build_brand_logo_png(brand_mode: str, out_png: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        label_text = CHANNEL_NAME_AR if brand_mode == "malak" else HAWQALA_TEXT_AR
        txt_mask = out_png.with_suffix(".mask.png")
        if not _render_pango_trimmed(label_text, f"Amiri Bold {22 if brand_mode == 'malak' else 19}", 360, 260 if brand_mode == "malak" else 340, txt_mask, 18):
            return False
        m = Image.open(txt_mask).convert("RGBA")
        tw, th = m.size
        icon_sz, pad = 26, 10
        w, h = tw + icon_sz + pad * 3, max(th, icon_sz) + pad * 2
        alpha_m = Image.new("L", (w, h), 0)
        alpha_m.paste(m.split()[3], (pad, (h - th) // 2))
        icon_alpha = Image.new("L", (w, h), 0)
        sd = ImageDraw.Draw(icon_alpha)
        cx, cy = w - pad - icon_sz // 2, h // 2
        if brand_mode == "malak":
            r_sq = icon_sz * 0.34
            r_rot = r_sq * 1.414
            sd.polygon([(cx - r_sq, cy - r_sq), (cx + r_sq, cy - r_sq), (cx + r_sq, cy + r_sq), (cx - r_sq, cy + r_sq)], outline=255, width=2)
            sd.polygon([(cx, cy - r_rot), (cx + r_rot, cy), (cx, cy + r_rot), (cx - r_rot, cy)], outline=255, width=2)
            sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1
            sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255)
            sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)
        comb = Image.fromarray(np.maximum(np.asarray(alpha_m), np.asarray(icon_alpha)), mode="L")
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow.putalpha(comb.filter(ImageFilter.GaussianBlur(radius=4)).point(lambda p: int(p * 0.88)))
        g_arr = np.zeros((h, w, 4), dtype=np.uint8)
        y_g = np.linspace(0.0, 1.0, h)[:, None]
        g_arr[:, :, 0], g_arr[:, :, 1], g_arr[:, :, 2] = 255, (240 - 42 * y_g).astype(np.uint8), (175 - 88 * y_g).astype(np.uint8)
        g_arr[:, :, 3] = (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)
        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        badge.paste(shadow, (1, 2))
        badge = Image.alpha_composite(badge, Image.fromarray(g_arr, "RGBA"))
        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
        canvas.paste(badge, (24, 28), badge)
        canvas.save(out_png, "PNG")
        txt_mask.unlink(missing_ok=True)
        return out_png.exists()
    except Exception:
        return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter
    tmp_mask = out_png.with_suffix(".mask.png")
    if not _render_pango_trimmed(f"{surah_name} • القارئ {reciter_name}", "Amiri Bold 21", 580, 620, tmp_mask, 22):
        return False
    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    tx, ty = (720 - m.width) // 2, 112
    glow = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(radius=4)).point(lambda p: int(p * 0.85)))
    canvas.paste(glow, (tx, ty + 2), glow)
    r, g, b, a = m.split()
    canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


def _split_long_ayah_visuals(raw_text: str, ayah_num: int, start_t: float, end_t: float) -> list[dict]:
    ar_num = _ar_digits(ayah_num)
    if len(raw_text) <= 155:
        return [{"text": f"﴿ {raw_text} ﴾ ({ar_num})", "start": start_t, "end": end_t}]
    words = raw_text.split()
    per_chunk = max(1, math.ceil(len(words) / (2 if len(raw_text) <= 290 else 3)))
    chunks = [" ".join(words[i:i + per_chunk]) for i in range(0, len(words), per_chunk)]
    total_chars, total_dur = max(1, sum(len(c) for c in chunks)), max(0.5, end_t - start_t)
    out, cur = [], start_t
    for idx, ch in enumerate(chunks):
        cdur = total_dur * (len(ch) / total_chars) if idx < len(chunks) - 1 else max(0.2, end_t - cur)
        disp = f"﴿ {ch}" if idx == 0 else (f"{ch} ﴾ ({ar_num})" if idx == len(chunks) - 1 else ch)
        out.append({"text": disp, "start": cur, "end": min(end_t, cur + cdur)})
        cur += cdur
    return out


def _render_ayah_subtitle_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter
    tmp_mask = out_png.with_suffix(".mask.png")
    fsize = 29 if len(text) <= 75 else (26 if len(text) <= 130 else 23)
    if not _render_pango_trimmed(text, f"Amiri Bold {fsize}", 540, 600, tmp_mask, 28):
        return False
    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle((max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18), radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    glow = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(radius=4)).point(lambda p: int(p * 0.85)))
    canvas.paste(glow, (tx, ty + 2), glow)
    canvas.paste(m, (tx, ty), m)
    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


def _classify_ayah_theme(ayah_text: str, default_theme: str = "hellfire") -> str:
    norm = _norm_ar(ayah_text)
    scores = {th: sc for th, cfg in AYAH_SCENE_PROFILES.items() if (sc := sum(3 if len(_norm_ar(t)) >= 4 else 1 for t in cfg["triggers"] if _norm_ar(t) in norm)) > 0}
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _choose_reciter_via_gemini(passage: dict, preview_ayahs: list[str], gemini: _GeminiPoolClient | None, fallback: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        return "dussary" if cat in ("hellfire", "earthquake", "thunder", "cosmos") else (random.choice(["abdulbasit", "sudais"]) if cat == "paradise" else random.choice(["qatami", "muaiqly"]))
    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items())
    res = gemini.call_json([{"text": f"أنت خبير قرآن. اختر أنسب قارئ من القائمة الخمسة لطبقة صوت هذه الآيات (سورة {ARABIC_SURAH_FALLBACK.get(passage['surah'], passage['surah'])}):\n{rec_desc}\n\n" + "\n".join(preview_ayahs[:4]) + '\nJSON: {"reciter": "dussary|abdulbasit|sudais|qatami|muaiqly", "reason": "مختصر"}'}], temperature=0.2)
    if isinstance(res, dict) and res.get("reciter") in RECITERS:
        print(f"   🤖 [Gemini القارئ] اختار {RECITERS[res['reciter']]['name_ar']} ({res.get('reason', '')})", flush=True)
        return res["reciter"]
    return fallback


def _is_sharia_safe_prompt(prompt_en: str, allow_torment: bool) -> bool:
    cleaned = re.sub(r"\b(no|zero|without)\s+[a-zA-Z0-9_\-\s]{2,25}", "", (prompt_en or "").lower())
    for bad in ("allah", "god face", "angel wings", "gabriel", "prophet", "messenger", "muhammad", "companion", "musa face", "ibrahim face", "isa face", "bikini", "nude"):
        if bad in cleaned:
            return False
    if not allow_torment and any(hw in cleaned for hw in ("naked", "sexy", "girlfriend", "boyfriend")):
        return False
    return True


def _save_gemini_scene_requests(plans: list[dict], known_tags: set[str]):
    """يحفظ تخيلات Gemini للمشاهد الناقصة في state/gemini_bank_catalog.json لتصنيعها في المصنع وخدمة كل المشاريع."""
    existing_data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                existing_data = d
        except Exception:
            pass
    cat_tags = {it.get("tag") for it in existing_data["items"] if it.get("tag")}
    added = []
    for pl in plans:
        ns = pl.get("new_bank_scene")
        if not isinstance(ns, dict):
            continue
        raw_tag = re.sub(r"[^a-z0-9_]", "_", str(ns.get("tag") or "").lower()).strip("_")
        if len(raw_tag) < 6 or raw_tag.startswith(("asma_", "nabawi_")):
            continue
        if not raw_tag.startswith(("islamic_", "world_")):
            raw_tag = f"islamic_q_{raw_tag}"
        if raw_tag in known_tags or raw_tag in cat_tags:
            continue
        prompt_en = str(ns.get("prompt_en") or "").strip()
        allow_torment = bool(ns.get("allow_disbelievers_torment", False))
        if len(prompt_en) < 25 or not _is_sharia_safe_prompt(prompt_en, allow_torment):
            continue
        scope = "shared" if str(ns.get("scope")) == "shared" else "islamic"
        audio_p = str(ns.get("audio_profile") or "").strip().lower()
        item = {
            "tag": raw_tag,
            "scope": scope,
            "kind": "world",
            "strict_islamic": (scope == "islamic"),
            "allow_disbelievers_torment": allow_torment,
            "is_wrath": bool(ns.get("is_wrath", AYAH_SCENE_PROFILES[pl["theme"]].get("is_wrath", False))),
            "prefer_ai": True,
            "audio_profile": audio_p if audio_p in ("hellfire", "volcano", "earthquake", "thunder", "rain", "wind", "flood", "water_stream", "birds") else "",
            "keywords_ar": str(ns.get("keywords_ar") or pl["theme"]).strip(),
            "prompt_en": prompt_en,
            "motion_prompt_en": str(ns.get("motion_prompt_en") or "").strip(),
            "requested_for": f"surah_{pl.get('surah', 0)}_ayah_{pl.get('ayah', 0)}",
        }
        existing_data["items"].append(item)
        cat_tags.add(raw_tag)
        added.append(raw_tag)
        if len(added) >= 4:
            break
    if added:
        GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(existing_data, ensure_ascii=False, indent=2), encoding="utf-8")
        if bank_manifest is not None:
            try:
                bank_manifest.build_manifest()
            except Exception:
                pass
        print(f"   🧠✨ [تخيّل Gemini للمصنع] تم تسجيل {len(added)} مشهد جديد لتصنيعه: {added}", flush=True)


def _plan_scenes_via_gemini(surah: int, surah_name: str, ayah_segments: list[dict], bank_state: dict, gemini: _GeminiPoolClient | None) -> list[dict]:
    avail_tags = set((bank_state.get("clips") or {}).keys())
    manifest_items = []
    if telegram_bank is not None:
        try:
            manifest_items = telegram_bank._load_manifest_items()
        except Exception:
            pass
    known_tags = avail_tags | {str(it.get("tag") or "") for it in manifest_items}
    catalog_lines = [f"- {it['tag']}: {it.get('keywords_ar', '')}" for it in manifest_items if str(it.get("tag") or "") in avail_tags and it.get("kind") not in ("overlay", "char_portrait", "char_action")]

    if gemini and gemini.available():
        prompt = (
            f"أنت مفسر ومخرج مشاهد قرآنية للريلز ومهندس برومبتات لمصنع الذكاء الاصطناعي.\n"
            f"الضوابط الشرعية الصارمة:\n"
            f"- ممنوع منعاً باتاً تجسيد الذات الإلهية أو الملائكة أو الأنبياء أو الرسل أو الصحابة أو أي بشر في الجنة/الأسماء الحسنى (في قصص الأنبياء صوّر المعجزة والمكان فقط مثل السد أو البحر المنشق أو السفينة بلا أشخاص).\n"
            f"- في آيات الكفار والظالمين والعذاب ويأجوج ومأجوج فقط، مسموح تجسيد الكفار المعذبين وجيوش الشر بأبشع وأرهب صورة سوداوية للشر والعذاب (allow_disbelievers_torment=true).\n\n"
            f"اقرأ تفسير آيات {surah_name}، ولكل آية:\n"
            f"1) bank_tags: من 1-3 وسوم مطابقة 100% من (الوسوم المتاحة في المخزن الآن) أدناه، أو [] إذا لم يوجد وسم دقيق.\n"
            f"2) theme: من [{', '.join(AYAH_SCENE_PROFILES.keys())}]\n"
            f"3) tafsir_brief: وصف بصري إنجليزي واقعي لفرز مقاطع الستوك اليوم.\n"
            f"4) stock_queries: 3 عبارات بحث إنجليزية من كلمتين ('volcano eruption', 'galaxy nebula', 'dark mountains', 'stormy ocean').\n"
            f"5) forbidden_words: كلمات إنجليزية ممنوعة.\n"
            f"6) new_bank_scene: فقط إذا لا يوجد وسم مطابق في المخزن المتاح ولا في قائمة المعروفة ({len(known_tags)} وسم)، تخيل مشهداً جديداً ليُصنع في المصنع ويخدم كل المشاريع مستقبلاً بصيغة:\n"
            f'   {{"tag": "islamic_q_...", "scope": "islamic|shared", "keywords_ar": "كلمات، عربية، مفتاحية", "prompt_en": "vertical 9:16 IMAX cinema scene...", "motion_prompt_en": "...", "allow_disbelievers_torment": false, "is_wrath": true, "audio_profile": "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_stream|birds|none"}} أو null إذا وجدت وسماً مناسباً.\n\n'
            f"الوسوم المتاحة فعلياً بالمخزن الآن:\n" + ("\n".join(catalog_lines[:65]) or "(فارغ)")
            + "\n\nالآيات:\n" + "\n".join(f"{s['ayah']}: {s['raw_text']}" for s in ayah_segments)
            + '\n\nJSON Array بنفس الترتيب: [{"ayah": 1, "bank_tags": [], "theme": "hellfire", "tafsir_brief": "...", "stock_queries": ["..."], "forbidden_words": ["..."], "new_bank_scene": null}]'
        )
        res = gemini.call_json([{"text": prompt}], temperature=0.15)
        if isinstance(res, list) and len(res) >= len(ayah_segments):
            by_ay = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            plans = []
            for seg in ayah_segments:
                it = by_ay.get(seg["ayah"], {})
                th = it.get("theme") if it.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                plans.append({
                    "surah": surah, "ayah": seg["ayah"], "theme": th,
                    "bank_tags": [t for t in (it.get("bank_tags") or []) if t in avail_tags],
                    "tafsir_brief": str(it.get("tafsir_brief") or f"Dramatic {th} nature scene")[:180],
                    "stock_queries": [str(q).strip() for q in (it.get("stock_queries") or []) if str(q).strip()] or AYAH_SCENE_PROFILES[th]["stock_queries"],
                    "forbidden_words": {str(w).strip().lower() for w in (it.get("forbidden_words") or []) if str(w).strip()},
                    "new_bank_scene": it.get("new_bank_scene"),
                    "gemini_planned_bank": True,
                })
            print("   🤖 [Gemini التفسير والتخيل] تم تخطيط مشاهد كل آية وفحص المخزن.", flush=True)
            _save_gemini_scene_requests(plans, known_tags)
            return plans
    return [{"surah": surah, "ayah": s["ayah"], "theme": s["theme"], "bank_tags": [t for t in AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"] if t in avail_tags], "tafsir_brief": f"Dramatic {s['theme']} nature scene", "stock_queries": AYAH_SCENE_PROFILES[s["theme"]]["stock_queries"], "forbidden_words": set(), "new_bank_scene": None, "gemini_planned_bank": False} for s in ayah_segments]


def _download_clean_stock_clip(url: str, out_mp4: Path, theme: str, tafsir_brief: str, gemini: _GeminiPoolClient | None, target_dur: float = 7.0, used_hashes: set[str] | None = None) -> bool:
    tmp_dl, frames_dir = out_mp4.with_suffix(".rawdl"), out_mp4.parent / f"insp_{out_mp4.stem}"
    is_wrath = bool(AYAH_SCENE_PROFILES[theme].get("is_wrath", True))
    try:
        if not _dl_file(url, tmp_dl, timeout=45, min_bytes=70000):
            return False
        raw_hash = _file_md5(tmp_dl)
        if used_hashes is not None and raw_hash in used_hashes:
            return False
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=12)
        info = json.loads(pr.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        st0 = (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720:
            return False
        ss = 0.8 if dur >= (target_dur + 1.4) else (0.3 if dur >= (target_dur + 0.5) else 0.0)
        grab_dur = min(target_dur, max(3.8, dur - ss - (0.3 if dur - ss > 4.5 else 0.0)))
        frames = _extract_4_frames_fast(tmp_dl, ss, grab_dur, frames_dir)
        if len(frames) < 2 or not _frames_pass_motion_and_wrath(frames, is_wrath) or _frames_have_human_or_face(frames) or _frames_have_burned_text(frames) or not _gemini_vision_inspect_frames(frames, tafsir_brief, False, gemini):
            return False
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{grab_dur:.2f}", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4)], check=True, timeout=55)
        if out_mp4.exists() and out_mp4.stat().st_size >= 30000:
            if used_hashes is not None:
                used_hashes.add(raw_hash)
            return True
    except Exception:
        pass
    finally:
        tmp_dl.unlink(missing_ok=True)
        shutil.rmtree(frames_dir, ignore_errors=True)
    out_mp4.unlink(missing_ok=True)
    return False


def _fetch_unique_clips_for_ayah(plan: dict, needed: int, work_dir: Path, used_urls: set[str], used_stock_ids: set[str], used_bank_fids: set[str], used_hashes: set[str], bank_state: dict, gemini: _GeminiPoolClient | None, use_bank: bool = True, target_clip_dur: float = 7.0) -> list[tuple[Path, str]]:
    theme, prof, tafsir_brief, extra_forb = plan["theme"], AYAH_SCENE_PROFILES[plan["theme"]], plan["tafsir_brief"], plan["forbidden_words"]
    found: list[tuple[Path, str]] = []
    bank_clips = bank_state.get("clips", {})

    if use_bank and telegram_bank is not None and bank_clips:
        raw_tags = (plan.get("bank_tags") or []) if plan.get("gemini_planned_bank") else prof["bank_tags"]
        for tg in dict.fromkeys(raw_tags):
            if len(found) >= needed or tg not in bank_clips:
                continue
            entries = bank_clips[tg] if isinstance(bank_clips[tg], list) else [bank_clips[tg]]
            fresh_fids = [e["file_id"] for e in entries if e.get("file_id") and e["file_id"] not in used_bank_fids]
            if not fresh_fids:
                continue
            random.shuffle(fresh_fids)
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            used_bank_fids.add(fresh_fids[0])
            if telegram_bank.download_file_id(fresh_fids[0], out_p) and out_p.exists() and out_p.stat().st_size > 15000:
                h = _file_md5(out_p)
                if h in used_hashes:
                    out_p.unlink(missing_ok=True); continue
                allow_h = (tg in TORMENT_BANK_TAGS) or ("hellfire" in tg) or ("yajuj" in tg)
                insp_dir = work_dir / f"bkinsp_{out_p.stem}"
                frames = _extract_4_frames_fast(out_p, 0.2, min(4.0, _get_dur(out_p) - 0.3), insp_dir)
                bad = _frames_have_burned_text(frames) or (not allow_h and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, tafsir_brief, allow_h, gemini)
                shutil.rmtree(insp_dir, ignore_errors=True)
                if bad:
                    out_p.unlink(missing_ok=True); continue
                used_hashes.add(h)
                found.append((out_p, f"bank:{tg}"))
                print(f"   🎞️ [آية {plan['ayah']} | {theme}] من المخزن: #{tg}", flush=True)

    queries = list(dict.fromkeys((plan.get("stock_queries") or []) + prof["stock_queries"]))[:4]

    if (pexels_key := (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()) and len(found) < needed:
        for orient in ("portrait", None):
            for page in (1, 2):
                for q in queries:
                    if len(found) >= needed:
                        break
                    try:
                        p_params = {"query": q, "per_page": 15, "page": page}
                        if orient:
                            p_params["orientation"] = orient
                        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": pexels_key}, params=p_params, timeout=15)
                        if r.status_code != 200:
                            continue
                        cands = []
                        for v in r.json().get("videos", []):
                            vid_key = f"pexels:{v.get('id')}"
                            if vid_key in used_stock_ids or float(v.get("duration") or 0) < 4.0 or not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forb, False):
                                continue
                            files = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: (0 if int(x.get("height") or 0) >= int(x.get("width") or 0) else 1, abs(int(x.get("height") or 0) - 1280)))
                            if files and (u := files[0].get("link")) and u not in used_urls:
                                pics = v.get("video_pictures") or []
                                cands.append({"vid_key": vid_key, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or "", "id": v.get("id", 0)})
                        for cand in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed:
                                break
                            out_p = work_dir / f"pxl_{theme}_{len(found)}_{cand['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(cand["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes):
                                used_urls.add(cand["url"]); used_stock_ids.add(cand["vid_key"])
                                found.append((out_p, cand["vid_key"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة HD من Pexels (p{page})", flush=True)
                    except Exception:
                        continue

    if (pixabay_key := (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()) and len(found) < needed:
        cat_modes = ["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]
        for page in (1, 2):
            for cat in cat_modes:
                for q in queries:
                    if len(found) >= needed:
                        break
                    try:
                        params = {"key": pixabay_key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 720, "min_height": 720}
                        if cat:
                            params["category"] = cat
                        r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=15)
                        if r.status_code != 200:
                            continue
                        hits = sorted(r.json().get("hits", []), key=lambda h: (1 if int(h.get("videos", {}).get("medium", {}).get("height", 0)) > int(h.get("videos", {}).get("medium", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
                        cands = []
                        for hit in hits:
                            hit_key, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                            if hit_key in used_stock_ids or dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(str(hit.get("tags") or ""), theme, extra_forb, True):
                                continue
                            vids = hit.get("videos", {})
                            med, lrg = vids.get("medium") or {}, vids.get("large") or {}
                            chosen_v = med if max(int(med.get("width") or 0), int(med.get("height") or 0)) >= 720 and med.get("url") else lrg
                            if (u := chosen_v.get("url")) and u not in used_urls:
                                cands.append({"vid_key": hit_key, "url": u, "thumb": chosen_v.get("thumbnail") or (vids.get("tiny") or {}).get("thumbnail") or "", "id": hit["id"]})
                        for cand in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed:
                                break
                            out_p = work_dir / f"px_{theme}_{len(found)}_{cand['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(cand["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes):
                                used_urls.add(cand["url"]); used_stock_ids.add(cand["vid_key"])
                                found.append((out_p, cand["vid_key"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة HD من Pixabay (p{page})", flush=True)
                    except Exception:
                        continue
    return found


def _meta_matches_audio_profile(meta_blob: str, prof: dict) -> bool:
    low = (meta_blob or "").lower()
    if any(bw in low for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())):
        return False
    req = prof.get("sfx_required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _fetch_sfx_sample_for_theme(theme: str, work_dir: Path, cache: dict[str, Path | None]) -> Path | None:
    if theme in cache:
        return cache[theme]
    prof = AYAH_SCENE_PROFILES[theme]
    post_af = prof.get("sfx_post_af", "anull")
    if (fs_key := (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()) and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "fields": "id,name,previews,tags,description", "page_size": 20, "token": fs_key}, timeout=15)
                if r.status_code != 200:
                    continue
                for s in (r.json().get("results") or []):
                    if not _meta_matches_audio_profile(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof):
                        continue
                    if not (preview := (s.get("previews") or {}).get("preview-hq-mp3", "")):
                        continue
                    raw_mp3, clean_wav = work_dir / f"fs_{theme}_{s['id']}.mp3", work_dir / f"sfx_{theme}.wav"
                    if _dl_file(preview, raw_mp3, 20, 25000) and _get_dur(raw_mp3) >= 3.5 and _passes_spectral_audit(raw_mp3, prof):
                        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp3), "-af", f"{post_af},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(clean_wav)], check=True, timeout=30)
                        raw_mp3.unlink(missing_ok=True)
                        if clean_wav.exists() and clean_wav.stat().st_size > 20000:
                            cache[theme] = clean_wav; return clean_wav
                    raw_mp3.unlink(missing_ok=True)
            except Exception:
                continue

    cands = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo", "iiprop": "url|mime|size", "format": "json"}, timeout=15)
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if _meta_matches_audio_profile(str(pg.get("title") or ""), prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                        cands.append(ii["url"])
        except Exception:
            pass
    random.shuffle(cands)
    for idx, url in enumerate(cands[:5]):
        raw_aud, clean_wav = work_dir / f"wk_{theme}_{idx}", work_dir / f"sfx_{theme}.wav"
        try:
            if _dl_file(url, raw_aud, 25, 25000) and _get_dur(raw_aud) >= 4.0 and _passes_spectral_audit(raw_aud, prof):
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_aud), "-af", f"{post_af},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(clean_wav)], check=True, timeout=35)
                raw_aud.unlink(missing_ok=True)
                if clean_wav.exists() and clean_wav.stat().st_size > 20000:
                    cache[theme] = clean_wav; return clean_wav
        except Exception:
            pass
        raw_aud.unlink(missing_ok=True)
    cache[theme] = None
    return None


def _build_per_ayah_sfx_track(ayah_segments: list[dict], total_dur: float, work_dir: Path, sfx_cache: dict[str, Path | None], tag: str) -> Path | None:
    seg_wavs, any_real = [], False
    for i, seg in enumerate(ayah_segments):
        dur = max(0.3, (total_dur - seg["start"]) if i == len(ayah_segments) - 1 else (seg["end"] - seg["start"]))
        sample, seg_out = _fetch_sfx_sample_for_theme(seg["theme"], work_dir, sfx_cache), work_dir / f"{tag}_sfx_{i}.wav"
        if sample and sample.exists():
            any_real = True
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(sample), "-t", f"{dur:.3f}", "-af", f"afade=t=in:st=0:d=0.30,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35", str(seg_out)], check=True, timeout=30)
        else:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(seg_out)], check=True, timeout=20)
        seg_wavs.append(seg_out)
    if not any_real:
        return None
    full_sfx = work_dir / f"{tag}_full_sfx.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *[a for p in seg_wavs for a in ("-i", str(p))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(seg_wavs))) + f"concat=n={len(seg_wavs)}:v=0:a=1[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(full_sfx)], check=True, timeout=60)
    return full_sfx if (full_sfx.exists() and _measure_band_db(full_sfx, "anull") > -58.0) else None


def _pick_passage_for_slot(args, state: dict, slot_key: str, exclude_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {"id": f"custom_{args.surah}_{args.start_ayah}", "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire", "surah": int(args.surah), "start": int(args.start_ayah), "max_end": int(args.start_ayah) + 25}
    excl = (exclude_ids or set()) | {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    pool = ([p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES) or QURAN_PASSAGES
    fresh = [p for p in pool if p["id"] not in set(state.get(slot_key, [])) and p["id"] not in excl]
    if not fresh:
        pool_ids = {p["id"] for p in pool}
        state[slot_key] = [pid for pid in state[slot_key] if pid not in pool_ids]
        fresh = [p for p in pool if p["id"] not in (exclude_ids or set())] or pool
    chosen = random.choice(fresh)
    if chosen["id"] not in state[slot_key]:
        state[slot_key].append(chosen["id"])
    return chosen


def _prepare_dynamic_ayahs(surah: int, start_ayah: int, max_end: int, reciter_key: str, target_dur: float, work_dir: Path, default_theme: str, strict_reciter: bool, tag: str) -> tuple[list[dict], str]:
    _, total_ay = _fetch_surah_info(surah)
    reciter_cfg, used_rec = RECITERS[reciter_key], reciter_key
    segments, cur_t, min_acc, max_cap = [], 0.0, max(36.0, target_dur * 0.65), max(target_dur + 20.0, 82.0)
    for ay in range(start_ayah, min(total_ay, max(max_end, start_ayah + 25)) + 1):
        mp3_raw, wav_clean, wav_sm = work_dir / f"{tag}_ay_{surah}_{ay}.mp3", work_dir / f"{tag}_ay_{surah}_{ay}.wav", work_dir / f"{tag}_ay_{surah}_{ay}_s.wav"
        ok = _download_ayah_audio_for_reciter(surah, ay, reciter_cfg, mp3_raw)
        if not ok and not segments and not strict_reciter:
            for fb in RECITER_ROTATION_ORDER:
                if fb != used_rec and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb], mp3_raw):
                    used_rec, reciter_cfg, ok = fb, RECITERS[fb], True; break
        if not ok:
            if segments:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {used_rec} للآية {surah}:{ay}")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_raw), "-af", "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,areverse,silenceremove=start_periods=1:start_silence=0.22:start_threshold=-56dB,areverse,aresample=44100", str(wav_clean)], check=True, timeout=60)
        dur = _get_dur(wav_clean)
        if segments and cur_t >= min_acc and ((cur_t + dur) > max_cap or abs(target_dur - cur_t) <= abs(target_dur - (cur_t + dur))):
            wav_clean.unlink(missing_ok=True); mp3_raw.unlink(missing_ok=True); break
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_clean), "-af", f"afade=t=in:st=0:d=0.025,afade=t=out:st={max(0.0, dur - 0.04):.3f}:d=0.04", str(wav_sm)], check=True, timeout=30)
        wav_clean.unlink(missing_ok=True); wav_sm.rename(wav_clean); dur = _get_dur(wav_clean)
        txt = _fetch_ayah_exact_quran_text(surah, ay)
        segments.append({"ayah": ay, "raw_text": txt, "start": cur_t, "end": cur_t + dur, "dur": dur, "wav": wav_clean, "theme": _classify_ayah_theme(txt, default_theme)})
        cur_t += dur
        print(f"   📖 [{tag}] الآية {surah}:{ay} ({dur:.1f}ث)", flush=True)
        if cur_t >= target_dur - 4.0 and ay >= max_end:
            break
    return segments, used_rec


def _send_reel_to_telegram(video_path: Path, caption: str):
    bot_tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not bot_tok or not cid:
        return
    with open(video_path, "rb") as vf:
        r = requests.post(f"https://api.telegram.org/bot{bot_tok}/sendVideo", data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"}, files={"video": vf}, timeout=150)
    print(f"{'✅ تم إرسال' if (r.status_code == 200 and r.json().get('ok')) else '⚠️ تعذر إرسال'} {video_path.name}", flush=True)


def _assemble_single_reel_variant(brand_mode: str, brand_lbl: str, passage: dict, reciter_key: str, auto_pick: bool, strict_rec: bool, args, work_dir: Path, out_mp4: Path, bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, used_urls: set[str], used_stock_ids: set[str], used_bank_fids: set[str], used_hashes: set[str], state: dict, slot_key: str, exclude_ids: set[str]) -> dict:
    chosen, ayah_segments, final_rec = passage, [], reciter_key
    for attempt in range(3):
        surah = chosen["surah"]
        surah_name, _ = _fetch_surah_info(surah)
        active_rec = reciter_key
        if auto_pick:
            previews = []
            for a_i in range(chosen["start"], min(chosen["start"] + 3, chosen["max_end"] + 1)):
                try:
                    previews.append(_fetch_ayah_exact_quran_text(surah, a_i))
                except Exception:
                    break
            active_rec = _choose_reciter_via_gemini(chosen, previews, gemini, reciter_key)
        print(f"\n🕌 [{brand_lbl}] المقطع: {surah_name} (من الآية {chosen['start']}) | القارئ: {RECITERS[active_rec]['name_ar']}", flush=True)
        ayah_segments, final_rec = _prepare_dynamic_ayahs(surah, chosen["start"], chosen["max_end"], active_rec, args.target_dur, work_dir, chosen["category"], strict_rec, brand_mode)
        if args.surah or ayah_segments[-1]["end"] >= 36.0 or attempt == 2:
            break
        chosen = _pick_passage_for_slot(args, state, slot_key, exclude_ids | {chosen["id"]})
        _save_daily_state(state)

    surah = chosen["surah"]
    surah_name, _ = _fetch_surah_info(surah)
    end_ayah, total_dur = ayah_segments[-1]["ayah"], ayah_segments[-1]["end"] + 0.6
    scene_plans = _plan_scenes_via_gemini(surah, surah_name, ayah_segments, bank_state, gemini)
    for seg, pl in zip(ayah_segments, scene_plans):
        seg["theme"] = pl["theme"]

    recitation_wav = work_dir / f"{brand_mode}_recitation.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *[a for s in ayah_segments for a in ("-i", str(s["wav"]))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(ayah_segments))) + f"concat=n={len(ayah_segments)}:v=0:a=1,apad=pad_dur=0.6[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(recitation_wav)], check=True, timeout=60)

    timeline: list[dict] = []
    for s_idx, (seg, plan) in enumerate(zip(ayah_segments, scene_plans)):
        theme, seg_dur = plan["theme"], seg["dur"] + (0.6 if s_idx == len(ayah_segments) - 1 else 0.0)
        n_clips = max(1, min(3, math.ceil(seg_dur / 6.8)))
        if n_clips > 1 and (seg_dur / n_clips) < 2.8:
            n_clips = max(1, int(seg_dur // 3.0))
        grab_t = min(7.4, max(5.2, (seg_dur / n_clips) + 0.5))
        clips = _fetch_unique_clips_for_ayah(plan, n_clips, work_dir, used_urls, used_stock_ids, used_bank_fids, used_hashes, bank_state, gemini, not args.skip_bank, grab_t)
        if len(clips) < n_clips:
            for fb_t in dict.fromkeys(AYAH_SCENE_PROFILES[theme].get("fallback_themes", []) + ["cosmos", "earthquake", "thunder", "hellfire"]):
                if fb_t != theme:
                    clips.extend(_fetch_unique_clips_for_ayah({"ayah": plan["ayah"], "theme": fb_t, "bank_tags": [], "gemini_planned_bank": True, "tafsir_brief": plan["tafsir_brief"], "stock_queries": AYAH_SCENE_PROFILES[fb_t]["stock_queries"], "forbidden_words": plan["forbidden_words"]}, n_clips - len(clips), work_dir, used_urls, used_stock_ids, used_bank_fids, used_hashes, bank_state, gemini, not args.skip_bank, grab_t))
                    if len(clips) >= n_clips:
                        break
        if not clips:
            raise RuntimeError(f"تعذر توفير شرائح للآية {surah}:{seg['ayah']}.")
        for cp, cs in clips:
            timeline.append({"path": cp, "dur": seg_dur / len(clips), "theme": theme, "src": cs})

    sfx_wav = _build_per_ayah_sfx_track(ayah_segments, total_dur, work_dir, sfx_cache, brand_mode) if args.sfx_vol > 0 else None
    header_png, logo_png = work_dir / f"{brand_mode}_hdr.png", work_dir / f"{brand_mode}_logo.png"
    has_header = _render_header_png(f"{surah_name} ({_ar_digits(chosen['start'])}-{_ar_digits(end_ayah)})", RECITERS[final_rec]["name_ar"], header_png)
    has_logo = _build_brand_logo_png(brand_mode, logo_png)
    visual_cards = [c for seg in ayah_segments for c in _split_long_ayah_visuals(seg["raw_text"], seg["ayah"], seg["start"], seg["end"])]

    inputs, next_idx, sfx_in_idx = ["-i", str(recitation_wav)], 1, -1
    if sfx_wav and sfx_wav.exists():
        inputs.extend(["-i", str(sfx_wav)]); sfx_in_idx = next_idx; next_idx += 1

    xf_d = min(0.35, min(t["dur"] for t in timeline) * 0.25) if len(timeline) > 1 else 0.0
    fc_parts, v_labels = [], []
    for t_i, tseg in enumerate(timeline):
        in_i, need_d, clip_dur = next_idx, tseg["dur"] + (0.0 if t_i == len(timeline) - 1 else xf_d), _get_dur(tseg["path"])
        next_idx += 1
        if clip_dur >= need_d + 0.05:
            sf, iopt = "", ["-t", f"{need_d + 0.15:.3f}"]
        elif need_d <= clip_dur * 1.65:
            sf, iopt = f"setpts={(need_d + 0.08) / max(0.5, clip_dur):.4f}*PTS,", []
        else:
            sf, iopt = "", ["-stream_loop", "-1", "-t", f"{need_d + 0.15:.3f}"]
        inputs.extend([*iopt, "-i", str(tseg["path"])])
        fc_parts.append(f"[{in_i}:v]{sf}trim=0:{need_d:.3f},setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{AYAH_SCENE_PROFILES[tseg['theme']]['grade']},fps=24,settb=AVTB,setsar=1,format=yuv420p[v{t_i}];")
        v_labels.append(f"v{t_i}")

    cur_v = v_labels[0]
    if len(v_labels) > 1:
        offset = timeline[0]["dur"]
        for k in range(1, len(v_labels)):
            out_lbl = "rawv" if k == len(v_labels) - 1 else f"xf{k}"
            fc_parts.append(f"[{cur_v}][{v_labels[k]}]xfade=transition=fade:duration={xf_d:.3f}:offset={offset:.3f}[{out_lbl}];")
            cur_v, offset = out_lbl, offset + timeline[k]["dur"]

    for ok_flag, ov_p, ov_lbl in ((has_header, header_png, "vhdr"), (has_logo, logo_png, "vlog")):
        if ok_flag:
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(ov_p)])
            fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:shortest=1[{ov_lbl}];")
            cur_v = ov_lbl; next_idx += 1

    for c_i, card in enumerate(visual_cards):
        sub_png = work_dir / f"{brand_mode}_sub_{c_i}.png"
        if _render_ayah_subtitle_png(card["text"], sub_png):
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sub_png)])
            fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:enable='between(t,{card['start']:.3f},{card['end']:.3f})':shortest=1[vs{c_i}];")
            cur_v = f"vs{c_i}"; next_idx += 1

    sfx_v = max(0.0, min(0.45, args.sfx_vol))
    if sfx_in_idx >= 0 and sfx_v > 0:
        fc_parts.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];[{sfx_in_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sfx_v:.2f}[sfx];[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout];")
    else:
        fc_parts.append("[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95[aout];")
    fc_parts.append(f"[{cur_v}]format=yuv420p[vout]")

    print(f"🎬 [{brand_lbl}] جاري المونتاج ({len(timeline)} شريحة فريدة)...", flush=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", "".join(fc_parts), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", str(out_mp4)], check=True, timeout=360)

    mb = out_mp4.stat().st_size / (1024 * 1024)
    caption = (
        f"📖 {surah_name} (الآيات {chosen['start']}–{end_ayah})\n"
        f"🎙️ بصوت القارئ: {RECITERS[final_rec]['name_ar']}\n🏷️ الشعار: {brand_lbl}\n"
        f"⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline)} مشهد فريد | 📦 {mb:.1f} MB\n"
        f"{'🔊 مؤثرات طبيعية متطابقة' if sfx_wav else '🔇 تلاوة صافية خشوعاً'} | 🔥 {' • '.join(dict.fromkeys(s['theme'] for s in ayah_segments))}\n\n{_CFG_HASHTAGS}"
    )
    print(f"✅ تم إنتاج [{brand_lbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_reel_to_telegram(out_mp4, caption)
    return {"date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "variant": brand_mode, "passage_id": chosen["id"], "surah": surah, "ayahs": f"{chosen['start']}-{end_ayah}", "reciter": final_rec, "clips_count": len(timeline), "duration": round(total_dur, 1)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="auto")
    p.add_argument("--reciter", default="auto")
    p.add_argument("--surah", type=int, default=0)
    p.add_argument("--start-ayah", type=int, default=0)
    p.add_argument("--target-dur", type=float, default=60.0)
    p.add_argument("--sfx-vol", type=float, default=0.25)
    p.add_argument("--skip-bank", action="store_true")
    p.add_argument("--out-prefix", default="daily_quran_reel")
    p.add_argument("--out", default="")
    args = p.parse_args()

    state, gemini = _load_daily_state(), _GeminiPoolClient()
    print(f"🤖 مفاتيح Gemini النشطة: {len(gemini.keys)}", flush=True)

    auto_rec = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_rec:
        malak_rec = args.reciter
    else:
        r_idx = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER)
        malak_rec = RECITER_ROTATION_ORDER[r_idx]
        state["reciter_idx"] = (r_idx + 1) % len(RECITER_ROTATION_ORDER)

    p_malak = _pick_passage_for_slot(args, state, "used_passages")
    p_hawqala = _pick_passage_for_slot(args, state, "used_passages_hawqala", {p_malak["id"]})
    _save_daily_state(state)

    bank_state: dict = {"clips": {}}
    if not args.skip_bank and telegram_bank is not None:
        try:
            telegram_bank.sync_from_bot_updates(prune_deleted=True)
            bank_state = telegram_bank.load_bank_state()
            print(f"📦 بنك تلجرام جاهز: {len(bank_state.get('clips', {}))} وسم متاح.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر مزامنة البنك: {e}", flush=True)

    prefix = Path(args.out).stem if args.out else args.out_prefix
    out_dir = Path(args.out).parent if args.out else Path(".")
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="quran_daily_"))
    try:
        u_urls, u_ids, u_fids, u_hashes, sfx_cache = set(), set(), set(), set(), {}
        h1 = _assemble_single_reel_variant("malak", CHANNEL_NAME_AR, p_malak, malak_rec, auto_rec, False, args, work_dir, out_dir / f"{prefix}_malak.mp4", bank_state, sfx_cache, gemini, u_urls, u_ids, u_fids, u_hashes, state, "used_passages", set())
        h2 = _assemble_single_reel_variant("hawqala", f"{HAWQALA_TEXT_AR} 🌖", p_hawqala, "muaiqly", False, True, args, work_dir, out_dir / f"{prefix}_hawqala.mp4", bank_state, sfx_cache, gemini, u_urls, u_ids, u_fids, u_hashes, state, "used_passages_hawqala", {h1["passage_id"]})
        st = _load_daily_state()
        st["history"] = (st["history"] + [h1, h2])[-80:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
