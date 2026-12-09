#!/usr/bin/env python3
"""
scripts/daily_quran_reel.py
===========================
المصنع الذكي السريع للريلز القرآني (Gemini + بنك تلجرام + 5 قراء مختارين):
1) نسخة «ملاك المعرفة»: يختار Gemini القارئ الأنسب لطبقة الآيات من بين (الدوسري، المعيقلي، السديس، عبد الباسط، القطامي).
2) نسخة «لاحول ولاقوة الا بالله 🌖»: متفردة كلياً بصوت الشيخ ماهر المعيقلي ومقطع منفصل وشرائح مستقلة.
3) فرز ذكي سريع: فحص الصور المصغرة عبر Gemini Vision قبل التحميل، ثم فحص 4 إطارات مباشرة قبل أي تشفير FFmpeg.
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
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY = ""
    _CFG_FREESOUND_KEY = ""
    _CFG_HASHTAGS = "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"

try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/7.0 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لاحول ولاقوة الا بالله"

RECITERS: dict[str, dict] = {
    "dussary": {
        "name_ar": "ياسر الدوسري",
        "voice_style": "للآيات المرعبة وآيات العذاب وجهنم والقيامة والزلازل والصواعق",
        "folders": ["Yasser_Ad-Dussary_128kbps"],
        "quran_com_id": 97,
        "alquran_cloud": "ar.yaseraldossary",
    },
    "abdulbasit": {
        "name_ar": "عبد الباسط عبد الصمد",
        "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة",
        "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"],
        "quran_com_id": 1,
        "alquran_cloud": "ar.abdulbasitmurattal",
    },
    "sudais": {
        "name_ar": "عبد الرحمن السديس",
        "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء",
        "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"],
        "quran_com_id": 3,
        "alquran_cloud": "ar.abdurrahmaansudais",
    },
    "qatami": {
        "name_ar": "ناصر القطامي",
        "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل",
        "folders": ["Nasser_Alqatami_128kbps"],
        "quran_com_id": None,
        "alquran_cloud": None,
    },
    "muaiqly": {
        "name_ar": "ماهر المعيقلي",
        "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة",
        "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"],
        "quran_com_id": None,
        "alquran_cloud": "ar.mahermuaiqly",
    },
}

RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]

TORMENT_BANK_TAGS = {
    "islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke",
    "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar",
    "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir",
    "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning",
    "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light",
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
        "bank_tags": [
            "islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss",
            "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke",
            "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir",
            "islamic_hellfire_warning", "islamic_okhdood_trench",
            "islamic_volcano_eruption", "world_volcano_canyon",
        ],
        "fallback_themes": ["earthquake", "thunder", "cosmos"],
        "stock_queries": ["volcano lava", "molten lava", "wildfire smoke", "fire embers dark"],
        "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption", "volcano", "smoke"},
        "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern", "campfire", "bonfire", "fuji", "snow", "snowy", "glacier", "winter", "ice", "tourist", "hiking", "flower", "rose", "roses", "garden", "sunrise", "sunset"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["wildfire", "fire roar", "flames burning"],
        "sfx_required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning"},
        "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "nature", "forest", "woods", "water", "river", "stream", "creek", "brook", "rain", "ocean", "sea", "wave", "waterfall", "pond", "lake", "frog", "cricket", "campfire", "bonfire", "fireplace", "bbq", "kitchen", "stove", "candle", "wind"},
        "wiki_cats": ["Category:Sounds of burning"],
        "spectral_mode": "fire_low",
        "sfx_post_af": "lowpass=f=1800,bass=g=5:f=80",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.24:brightness=-0.09:saturation=1.20,colorbalance=rs=0.06:gs=-0.03:bs=-0.06,vignette=PI/3.6",
        "is_wrath": True,
    },
    "thunder": {
        "triggers": ["رعد", "برق", "صاعق", "صواعق", "صيح", "يسبح الرعد", "خوفا وطمعا", "السحاب الثقال"],
        "bank_tags": ["islamic_thunderstorm_saiqah", "islamic_super_tornado_hurricane", "world_rainy_mist"],
        "fallback_themes": ["rain", "wind", "hellfire"],
        "stock_queries": ["lightning storm", "thunderstorm clouds", "dark storm sky", "lightning night"],
        "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds", "dark"},
        "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["thunderclap", "thunderstorm", "thunder"],
        "sfx_required": {"thunder", "thunderclap", "thunderstorm", "lightning"},
        "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "city", "traffic", "cricket", "frog"},
        "wiki_cats": ["Category:Audio files of thunder"],
        "spectral_mode": "deep_rumble",
        "sfx_post_af": "lowpass=f=1400,bass=g=5:f=80",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.24:brightness=-0.10:saturation=1.15,colorbalance=rs=-0.05:gs=0.00:bs=0.06,vignette=PI/3.6",
        "is_wrath": True,
    },
    "rain": {
        "triggers": ["مطر", "ماء منهمر", "سحاب", "ودق", "غمام", "ابواب السماء بماء", "سيل", "امطرنا", "غيث"],
        "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah", "islamic_ark_flood"],
        "fallback_themes": ["thunder", "flood", "wind"],
        "stock_queries": ["heavy rain", "rainstorm forest", "dark rain clouds", "pouring rain"],
        "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds"},
        "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["heavy rain", "rainstorm", "pouring rain"],
        "sfx_required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"},
        "sfx_forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle"},
        "wiki_cats": ["Category:Sounds of rain"],
        "spectral_mode": "broad_clean",
        "sfx_post_af": "lowpass=f=3800",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.20:brightness=-0.09:saturation=1.10,colorbalance=rs=-0.04:gs=0.01:bs=0.05,vignette=PI/3.6",
        "is_wrath": True,
    },
    "wind": {
        "triggers": ["ريح", "صرصر", "عاتيه", "عاصف", "حاصب", "حجاره", "سجيل", "طير", "ابابيل", "عقيم", "اعجاز نخل", "رماد", "اعصار", "هبوب", "ثلج", "جراد", "ياجوج", "ماجوج", "ينسلون"],
        "bank_tags": [
            "islamic_yajuj_majuj_swarm", "islamic_super_tornado_hurricane",
            "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm",
            "islamic_lut_upside_stones", "islamic_ababil_elephant", "islamic_hud_wind",
        ],
        "fallback_themes": ["thunder", "earthquake", "cosmos"],
        "stock_queries": ["tornado storm", "hurricane clouds", "sandstorm desert", "dust storm"],
        "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister"},
        "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["howling wind", "strong wind", "wind storm"],
        "sfx_required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"},
        "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves"},
        "wiki_cats": ["Category:Recordings of wind"],
        "spectral_mode": "deep_rumble",
        "sfx_post_af": "lowpass=f=1200",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.08:saturation=1.12,vignette=PI/3.6",
        "is_wrath": True,
    },
    "earthquake": {
        "triggers": ["زلزل", "زلزال", "دكت", "دكا", "رجه", "رجف", "بست", "نسفت", "سيرت", "عهن", "جبال", "خسف", "تشقق", "تصعد", "مدت", "القت ما فيها", "قبور", "بعثرت", "اثقال", "قارعه", "طامه", "صاخه", "حاقه", "تنهار", "دمار"],
        "bank_tags": [
            "islamic_earthquake_earth_split", "islamic_mountains_crumbling",
            "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse",
            "islamic_sirat_bridge_light", "islamic_volcano_eruption",
        ],
        "fallback_themes": ["hellfire", "thunder", "cosmos"],
        "stock_queries": ["volcano eruption", "mountain fog dark", "canyon desert rocks", "avalanche mountain"],
        "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "volcano", "eruption", "cracked", "rocks", "mountain", "canyon", "collapse"},
        "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "waves", "ocean", "sea", "beach", "surf", "coast", "sailboat"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["earthquake", "avalanche", "rockslide", "landslide"],
        "sfx_required": {"earthquake", "avalanche", "rockslide", "landslide", "tremor", "volcano", "eruption"},
        "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "splash", "steam"},
        "wiki_cats": ["Category:Audio files of thunder"],
        "spectral_mode": "deep_rumble",
        "sfx_post_af": "lowpass=f=550,bass=g=8:f=60",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.08:saturation=1.10,colorbalance=rs=0.03:gs=0.00:bs=-0.03,vignette=PI/3.6",
        "is_wrath": True,
    },
    "flood": {
        "triggers": ["بحار", "بحر", "سجرت", "فجرت", "طوفان", "موج", "غرق", "اغرقنا", "عيونا", "سفينه", "جري", "تبتلع", "يغيض", "اليم", "نهر", "عرم", "فرعون"],
        "bank_tags": [
            "islamic_ark_flood", "islamic_tsunami_boiling_seas",
            "islamic_pharaoh_army_drowning", "islamic_sea_parting",
            "islamic_saba_gardens_dam", "world_ocean_night",
        ],
        "fallback_themes": ["rain", "thunder", "wind"],
        "stock_queries": ["stormy ocean waves", "dark ocean waves", "raging river flood", "tsunami wave"],
        "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"},
        "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["ocean waves", "sea waves", "storm waves"],
        "sfx_required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"},
        "sfx_forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "rain", "fountain", "stream", "brook", "sink", "toilet"},
        "wiki_cats": [],
        "spectral_mode": "ocean_surf",
        "sfx_post_af": "lowpass=f=2400,bass=g=4:f=90",
        "grade": "unsharp=5:5:0.6:3:3:0.3,eq=contrast=1.22:brightness=-0.09:saturation=1.16,colorbalance=rs=-0.05:gs=0.00:bs=0.06,vignette=PI/3.6",
        "is_wrath": True,
    },
    "cosmos": {
        "triggers": ["سماء", "سماوات", "شمس", "قمر", "نجوم", "كواكب", "كورت", "انكدرت", "انفطرت", "انتثرت", "انشقت", "كشطت", "طمست", "فرجت", "ورده كالدهان", "بروج", "صور", "نفخ", "افلاك", "ليل", "فلق", "ظلم", "فزع"],
        "bank_tags": [
            "islamic_cosmic_explosion", "islamic_stars_planets_collision",
            "islamic_solar_flare_collapse", "islamic_moon_splitting",
            "islamic_quran_night_qadr", "world_starry_aurora",
        ],
        "fallback_themes": ["thunder", "earthquake", "paradise"],
        "stock_queries": ["galaxy nebula", "deep space stars", "milky way night", "aurora night sky", "dramatic clouds sky"],
        "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "planet", "cosmos", "stars", "aurora", "milky", "night", "sky", "clouds"},
        "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength", "solar panel", "panel", "photovoltaic", "turbine", "windmill", "building", "city"},
        "allow_uncategorized_pixabay": True,
        "sfx_queries": [],
        "sfx_required": set(),
        "sfx_forbidden": set(),
        "wiki_cats": [],
        "spectral_mode": "broad_clean",
        "sfx_post_af": "anull",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.20:brightness=-0.07:saturation=1.18,vignette=PI/3.6",
        "is_wrath": True,
    },
    "stories": {
        "triggers": ["نوح", "موسي", "فرعون", "ابراهيم", "ايوب", "يونس", "قارون", "ياجوج", "ماجوج", "سفينه", "الحوت", "البحر", "اليم", "السد", "النبي"],
        "bank_tags": [
            "islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning",
            "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale",
            "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth",
        ],
        "fallback_themes": ["earthquake", "flood", "cosmos"],
        "stock_queries": ["dark mountain canyon", "stormy ocean waves", "desert mountains mist", "volcano molten lava"],
        "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky", "canyon", "volcano", "lava"},
        "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["strong wind", "ocean waves"],
        "sfx_required": {"wind", "ocean", "wave", "waves", "sea"},
        "sfx_forbidden": {"bird", "chirp", "city", "traffic", "music", "speech"},
        "wiki_cats": [],
        "spectral_mode": "broad_clean",
        "sfx_post_af": "lowpass=f=2200",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.15:brightness=-0.04:saturation=1.15,vignette=PI/4.0",
        "is_wrath": False,
    },
    "paradise": {
        "triggers": ["جنه", "جنات", "انهار", "نعيم", "رضي", "فوز", "متقين", "ابرار", "مغفره", "رحمه", "فردوس", "سندس", "استبرق", "عيون", "فواكه", "سلام", "مطمئنه", "خشع"],
        "bank_tags": [
            "islamic_paradise_gates", "islamic_angels_light",
            "world_crystal_waterfall", "world_enchanted_forest",
            "world_calm_river", "islamic_adam_clay_garden",
        ],
        "fallback_themes": ["cosmos", "stories", "rain"],
        "stock_queries": ["waterfall forest", "sunbeams forest", "emerald river", "misty green forest"],
        "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green"},
        "forbidden_tags": {"city", "park", "bench", "bridge", "tourist", "road"},
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["waterfall", "flowing river", "river stream"],
        "sfx_required": {"waterfall", "river", "stream"},
        "sfx_forbidden": {"city", "traffic", "crowd", "car", "speech", "voice", "bird", "chirp"},
        "wiki_cats": ["Category:Audio files of waterfalls", "Category:Sounds of rivers and streams"],
        "spectral_mode": "broad_clean",
        "sfx_post_af": "lowpass=f=3400",
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.00:saturation=1.18",
        "is_wrath": False,
    },
}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news",
    "graphic", "chart", "infographic", "lower third", "banner", "template",
    "promo", "typography", "letter", "word", "alphabet", "font", "subtitle",
    "caption", "sign", "neon sign", "billboard", "screen", "laptop", "phone",
    "animation", "cartoon", "3d", "render", "briefing", "interview", "press",
    "military", "army", "soldier", "exercise", "idf", "war", "weapon",
    "satellite", "radar", "map", "forecast", "reporter", "street", "car", "city", "traffic",
    "dance", "wedding", "fashion", "office", "game", "hand",
    "bonfire", "campfire", "fireplace", "hearth", "candle", "candles", "wax", "wick",
    "match", "matches", "matchstick", "lighter", "sparkler", "firework", "fireworks",
    "cigarette", "cigar", "incense", "torch", "bbq", "grill", "kitchen", "stove",
    "macro", "closeup", "close-up", "birthday", "romantic", "cozy",
    "toy", "miniature", "model",
    "countdown", "timer", "number", "numbers", "digits", "clock", "sdo", "nasa",
    "solar panel", "photovoltaic",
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

ARABIC_SURAH_FALLBACK = {
    1: "الفاتحة", 2: "البقرة", 3: "آل عمران", 4: "النساء", 5: "المائدة", 6: "الأنعام", 7: "الأعراف", 8: "الأنفال",
    9: "التوبة", 10: "يونس", 11: "هود", 12: "يوسف", 13: "الرعد", 14: "إبراهيم", 15: "الحجر", 16: "النحل",
    17: "الإسراء", 18: "الكهف", 19: "مريم", 20: "طه", 21: "الأنبياء", 22: "الحج", 23: "المؤمنون", 24: "النور",
    25: "الفرقان", 26: "الشعراء", 27: "النمل", 28: "القصص", 29: "العنكبوت", 30: "الروم", 31: "لقمان", 32: "السجدة",
    33: "الأحزاب", 34: "سبأ", 35: "فاطر", 36: "يس", 37: "الصافات", 38: "ص", 39: "الزمر", 40: "غافر",
    41: "فصلت", 42: "الشورى", 43: "الزخرف", 44: "الدخان", 45: "الجاثية", 46: "الأحقاف", 47: "محمد", 48: "الفتح",
    49: "الحجرات", 50: "ق", 51: "الذاريات", 52: "الطور", 53: "النجم", 54: "القمر", 55: "الرحمن", 56: "الواقعة",
    57: "الحديد", 58: "المجادلة", 59: "الحشر", 60: "الممتحنة", 61: "الصف", 62: "الجمعة", 63: "المنافقون", 64: "التغابن",
    65: "الطلاق", 66: "التحريم", 67: "الملك", 68: "القلم", 69: "الحاقة", 70: "المعارج", 71: "نوح", 72: "الجن",
    73: "المزمل", 74: "المدثر", 75: "القيامة", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 79: "النازعات", 80: "عبس",
    81: "التكوير", 82: "الانفطار", 83: "المطففين", 84: "الانشقاق", 85: "البروج", 86: "الطارق", 87: "الأعلى", 88: "الغاشية",
    89: "الفجر", 90: "البلد", 91: "الشمس", 92: "الليل", 93: "الضحى", 94: "الشرح", 95: "التين", 96: "العلق",
    97: "القدر", 98: "البينة", 99: "الزلزلة", 100: "العاديات", 101: "القارعة", 102: "التكاثر", 103: "العصر", 104: "الهمزة",
    105: "الفيل", 106: "قريش", 107: "الماعون", 108: "الكوثر", 109: "الكافرون", 110: "النصر", 111: "المسد", 112: "الإخلاص",
    113: "الفلق", 114: "الناس",
}


class _GeminiPoolClient:
    """مجمع مفاتيح Gemini متعدد سريع مع تخطي تلقائي للنماذج غير المدعومة."""
    def __init__(self):
        raw = "\n".join([
            os.getenv("GEMINI_API_KEYS", ""),
            os.getenv("GEMINI_API_KEY", ""),
            os.getenv("GOOGLE_API_KEY", ""),
        ])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx = 0
        self.cooldowns: dict[str, float] = {}
        self.dead: set[str] = set()
        self.dead_models: set[str] = set()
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
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                try:
                    r = requests.post(
                        url,
                        headers={"Content-Type": "application/json", "x-goog-api-key": key},
                        json={
                            "contents": [{"role": "user", "parts": parts}],
                            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
                        },
                        timeout=18,
                    )
                    if r.status_code in (401, 403):
                        self.dead.add(key)
                        break
                    if r.status_code == 404:
                        self.dead_models.add(model)
                        continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0
                        break
                    if r.status_code != 200:
                        continue
                    txt = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()
                    if not txt:
                        continue
                    txt = re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip()
                    return json.loads(txt)
                except Exception:
                    continue
        return None


def _normalize_for_matching(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text)
    return (
        text.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا")
        .replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
        .replace("ؤ", "و").replace("ئ", "ي").lower().strip()
    )


def _to_arabic_digits(num: int) -> str:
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
                d.setdefault("reciter_idx", 0)
                d.setdefault("used_passages", [])
                d.setdefault("used_passages_hawqala", [])
                d.setdefault("history", [])
                return d
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, timeout=12,
    )
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_stats(path: Path, af_filter: str) -> tuple[float, float]:
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=18,
        )
        err = r.stderr or ""
        m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", err)
        m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", err)
        return (float(m_mean.group(1)) if m_mean else -99.0), (float(m_max.group(1)) if m_max else -99.0)
    except Exception:
        return -99.0, -99.0


def _passes_spectral_audit(media_path: Path, prof: dict) -> bool:
    mean_all, _ = _measure_band_stats(media_path, "anull")
    if mean_all <= -52.0:
        return False
    mode = prof.get("spectral_mode", "broad_clean")
    if mode == "deep_rumble":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=480")
        high_mean, _ = _measure_band_stats(media_path, "highpass=f=2200")
        if (high_mean - low_mean) > -11.0:
            return False
    elif mode == "fire_low":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=550")
        bird_mean, _ = _measure_band_stats(media_path, "highpass=f=2600")
        if (bird_mean - low_mean) > -9.0:
            return False
    elif mode == "ocean_surf":
        low_mean, _ = _measure_band_stats(media_path, "lowpass=f=600")
        shrill_mean, _ = _measure_band_stats(media_path, "highpass=f=4200")
        if (shrill_mean - low_mean) > -4.0:
            return False
    return True


def _is_theme_matched_metadata(text_blob: str, theme: str, extra_forbidden: set[str] | None = None, strict_required: bool = True) -> bool:
    low = (text_blob or "").lower()
    if _repo_is_safe_tag is not None and text_blob:
        try:
            if not _repo_is_safe_tag(text_blob):
                return False
        except Exception:
            pass
    for w in BAD_STOCK_WORDS:
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False
    prof = AYAH_SCENE_PROFILES[theme]
    for fw in prof.get("forbidden_tags", set()) | (extra_forbidden or set()):
        if re.search(rf"\b{re.escape(fw)}\b", low):
            return False
    if strict_required:
        req = prof.get("required_tags", set())
        if req:
            tokens = set(re.findall(r"[a-z]+", low))
            if not (tokens & req) and not any(rt in low for rt in req):
                return False
    return True


def _extract_4_frames_fast(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    """يستخرج 4 إطارات بسرعة خاطفة عبر القفز المباشر دون فك تشفير كامل الفيديو."""
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        ts = max(0.0, ss + grab_dur * frac)
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-ss", f"{ts:.2f}", "-i", str(video_path),
                    "-frames:v", "1",
                    "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854",
                    "-q:v", "3", str(fp),
                ],
                check=True, timeout=10,
            )
            if fp.exists() and fp.stat().st_size > 1200:
                frames.append(fp)
        except Exception:
            continue
    return frames


def _frames_have_human_or_face(frame_paths: list[Path]) -> bool:
    try:
        import cv2
    except Exception:
        return False
    try:
        face_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        prof_cas = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for img_p in frame_paths:
            img = cv2.imread(str(img_p))
            if img is None:
                continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(face_cas.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0 or len(prof_cas.detectMultiScale(gray, 1.15, 5, minSize=(36, 36))) > 0:
                return True
            bodies, weights = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(bodies) > 0 and any(float(w) > 0.72 for w in weights):
                return True
        return False
    except Exception:
        return False


def _is_stroke_noise(clean: str) -> bool:
    return bool(clean) and all(ch in STROKE_NOISE_CHARS for ch in clean)


def _extract_ocr_tokens(img_path: Path, ocr_lang: str, psm: str = "11") -> list[dict]:
    res = subprocess.run(
        ["tesseract", str(img_path), "stdout", "-l", ocr_lang, "--psm", psm, "tsv"],
        capture_output=True, text=True, timeout=12,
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
        if not clean or h_px < 12 or w_px < 8:
            continue
        tokens.append({"raw": raw, "clean": clean, "conf": conf, "x": x_px, "yc": y_px + h_px / 2.0, "w": w_px, "h": h_px})
    return tokens


def _check_tokens_for_real_text(tokens: list[dict]) -> list[str]:
    """فحص صارم للنصوص الحقيقية فقط (دون أوهام الأرقام من خانتين في أمواج البحر)."""
    strong_hits, aligned_candidates = [], []
    for tk in tokens:
        c, conf = tk["clean"], tk["conf"]
        is_noise = _is_stroke_noise(c)
        if len(c) < 2:
            continue
        is_alpha_word = bool(re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c))
        is_long_digits = bool(re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c))
        is_badge = c.upper() in KNOWN_2CHAR_BADGES
        if conf >= 86.0 and tk["w"] >= 20 and not is_noise:
            if is_alpha_word or is_long_digits or is_badge:
                strong_hits.append(tk["raw"])
                continue
        if conf >= 76.0 and tk["w"] >= 16 and not is_noise and bool(re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c)):
            aligned_candidates.append(tk)

    if strong_hits:
        return strong_hits

    for i, t1 in enumerate(aligned_candidates):
        row = [t1] + [t2 for j, t2 in enumerate(aligned_candidates) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7]
        if len(row) >= 2:
            return [r["raw"] for r in row[:4]]
    return []


def _frames_have_burned_text(frame_paths: list[Path]) -> bool:
    """فحص سريع للنص المحروق في 3 إطارات فقط."""
    if not shutil.which("tesseract") or not frame_paths:
        return False
    try:
        langs_out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang = "eng+ara" if "ara" in langs_out else "eng"
        cross_frame_counts: dict[str, set[int]] = {}
        for f_idx, img_p in enumerate(frame_paths[:3]):
            tokens = _extract_ocr_tokens(img_p, ocr_lang, psm="11")
            hits = _check_tokens_for_real_text(tokens)
            if hits:
                print(f"   🚫 رُفضت شريحة (OCR: {' '.join(hits[:4])}).", flush=True)
                return True
            for tk in tokens:
                c = tk["clean"].lower()
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c) and tk["conf"] >= 74.0:
                    cross_frame_counts.setdefault(c, set()).add(f_idx)
                    if len(cross_frame_counts[c]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {tk['raw']}).", flush=True)
                        return True
        return False
    except Exception:
        return False


def _frames_pass_motion_and_wrath(frame_paths: list[Path], is_wrath: bool) -> bool:
    if len(frame_paths) < 2:
        return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frame_paths]
        diffs = [float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)]
        if (sum(diffs) / len(diffs)) < 0.9:
            return False
        if is_wrath:
            means = [float(np.mean(a)) for a in arrs]
            stds = [float(np.std(a)) for a in arrs]
            if (sum(means) / len(means)) > 188.0 or (sum(stds) / len(stds)) < 8.5:
                return False
        return True
    except Exception:
        return True


def _gemini_vision_inspect_frames(frame_paths: list[Path], tafsir_brief: str, allow_humans: bool, gemini: _GeminiPoolClient | None) -> bool:
    """فحص بصري لشبكة 2x2 عبر Gemini Vision لمنع النصوص والأرقام والأشخاص والمشاهد المتناقضة."""
    if not gemini or not gemini.available() or len(frame_paths) < 2:
        return True
    try:
        from PIL import Image
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        positions = [(0, 0), (270, 0), (0, 480), (270, 480)]
        for i, p in enumerate(frame_paths[:4]):
            with Image.open(p) as im:
                grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), positions[i])
        buf = io.BytesIO()
        grid.save(buf, "JPEG", quality=80)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        human_rule = (
            "Ignore distant silhouettes/crowds if torment scene; reject close-up modern portraits."
            if allow_humans else
            "has_humans_or_faces MUST be true if ANY person, face, hand, or silhouette appears prominently."
        )
        prompt = (
            f"Inspect this 2x2 grid of 4 frames from a real-world nature/atmospheric stock video used as background for a Quran Reel.\n"
            f"Target visual atmosphere/theme: {tafsir_brief}\n"
            f"Important: Real stock websites do not have literal CGI of historical dams or divine concepts—accept awe-inspiring cinematic nature/cosmos/mountain/fire/storm visuals matching the mood/elements.\n"
            f"Rules:\n"
            f"1. has_text_or_numbers: true if ANY text, letters, numbers, digits, watermark, logo, timestamp, or subtitle appears anywhere.\n"
            f"2. has_humans_or_faces: {human_rule}\n"
            f"3. is_unfitting: true if it shows modern industrial objects (solar panels, wind turbines, cities, cars, modern walls), small fires (candles, lighters, campfires), reptiles/snakes/insects, or cheerful beaches/resorts.\n"
            f"4. matches_scene: true if the visual atmosphere reasonably fits or symbolizes the target Quranic scene.\n"
            f'Return STRICT JSON: {{"has_text_or_numbers": false, "has_humans_or_faces": false, "is_unfitting": false, "matches_scene": true, "reason": "short"}}'
        )
        res = gemini.call_json([{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": b64}}], temperature=0.05)
        if not isinstance(res, dict):
            return True
        if res.get("has_text_or_numbers") or res.get("is_unfitting") or (not allow_humans and res.get("has_humans_or_faces")) or (res.get("matches_scene") is False):
            print(f"   👁️🚫 رُفضت بصرياً عبر Gemini Vision: {res.get('reason', res)}", flush=True)
            return False
        return True
    except Exception:
        return True
