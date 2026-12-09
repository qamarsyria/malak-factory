#!/usr/bin/env python3
"""
scripts/daily_quran_reel.py
===========================
المصنع الذكي للريلز القرآني (مدعوم بتفسير ورؤية Gemini + بنك تلجرام + 5 قراء مختارين):
1) نسخة «ملاك المعرفة»: يختار Gemini القارئ الأنسب لطبقة الآيات من بين (الدوسري، المعيقلي، السديس، عبد الباسط، القطامي).
2) نسخة «لاحول ولاقوة الا بالله 🌖»: متفردة كلياً بصوت الشيخ ماهر المعيقلي ومقطع منفصل وشرائح مستقلة.
3) يقرأ Gemini تفسير كل آية ويطابقها مع وسوم المخزن أو استعلامات المواقع، ثم يفحص الشرائح بصرياً
   (Gemini Vision + Tesseract) لمنع أي كتابة أو أرقام أو مشاهد غير مطابقة، بضغط مثالي (~5-7 MB).
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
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

UA_HEADER = {"User-Agent": "MalakAlMarifa/6.0 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لاحول ولاقوة الا بالله"

# القراء الخمسة المعتمدون فقط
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
        "folders": ["MaherAlMuaiqly128kbps", "Maher_AlMuaiqly_64kbps"],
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
    # رعد وعذاب وكوارث وقيامة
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
    # سير الأنبياء والقصص القرآنية
    {"id": "hud_11_40", "category": "stories", "surah": 11, "start": 40, "max_end": 46},
    {"id": "qamar_54_11", "category": "rain", "surah": 54, "start": 11, "max_end": 22},
    {"id": "araf_7_133", "category": "flood", "surah": 7, "start": 133, "max_end": 138},
    {"id": "qasas_28_78", "category": "stories", "surah": 28, "start": 78, "max_end": 84},
    {"id": "shuara_26_61", "category": "stories", "surah": 26, "start": 61, "max_end": 69},
    {"id": "anbiya_21_68", "category": "stories", "surah": 21, "start": 68, "max_end": 75},
    {"id": "anbiya_21_83", "category": "stories", "surah": 21, "start": 83, "max_end": 90},
    {"id": "kahf_18_94", "category": "stories", "surah": 18, "start": 94, "max_end": 102},
    # آيات مطمئنة والجنة والرحمة وعظمة الخالق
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
        "stock_queries": ["lava eruption", "molten lava", "wildfire forest", "volcano eruption lava"],
        "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption"},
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
        "stock_queries": ["lightning storm", "thunderstorm lightning", "lightning bolt", "storm lightning"],
        "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds"},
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
        "stock_queries": ["heavy rain", "rainstorm forest", "pouring rain", "dark rain clouds"],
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
        "stock_queries": ["tornado storm", "hurricane storm", "sandstorm desert", "dust storm desert"],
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
        "stock_queries": ["avalanche mountain", "rockslide cliff", "landslide rocks", "cracked earth canyon"],
        "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "volcano", "eruption", "cracked", "cliff", "rocks", "collapse"},
        "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist"},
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
        "stock_queries": ["tsunami wave", "stormy ocean waves", "raging flood water", "dark ocean waves"],
        "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm"},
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
        "fallback_themes": ["thunder", "hellfire", "earthquake"],
        "stock_queries": ["galaxy nebula", "deep space stars", "milky way night", "solar eclipse", "aurora night sky"],
        "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "solar", "planet", "cosmos", "stars", "eclipse", "aurora", "milky", "night"},
        "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength"},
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
        "fallback_themes": ["flood", "cosmos", "paradise"],
        "stock_queries": ["desert dunes sunset", "stormy ocean waves", "ancient desert mountains", "misty mountain valley"],
        "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky"},
        "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini"},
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
    """مجمع مفاتيح Gemini متعدد لتفسير الآيات واختيار القارئ والفحص البصري السريع."""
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
        self.models = ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash"]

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
        for _ in range(max(len(self.keys), 3)):
            key = self._next_key()
            if not key:
                break
            for model in self.models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                try:
                    r = requests.post(
                        url,
                        headers={"Content-Type": "application/json", "x-goog-api-key": key},
                        json={
                            "contents": [{"role": "user", "parts": parts}],
                            "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
                        },
                        timeout=30,
                    )
                    if r.status_code in (401, 403):
                        self.dead.add(key)
                        break
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 35.0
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
        capture_output=True, text=True, timeout=15,
    )
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_stats(path: Path, af_filter: str) -> tuple[float, float]:
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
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
        tokens.append({"raw": raw, "clean": clean, "conf": conf, "x": x_px, "yc": y_px + h_px / 2.0, "w": w_px, "h": h_px})
    return tokens


def _check_tokens_for_real_text(tokens: list[dict], edge_strip: bool = False, giant_mode: bool = False) -> list[str]:
    strong_hits, aligned_candidates, spaced_chars, giant_letters = [], [], [], []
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
        row = [t1] + [t2 for j, t2 in enumerate(aligned_candidates) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7]
        if len(row) >= 2:
            return [r["raw"] for r in row[:4]]

    for i, s1 in enumerate(spaced_chars):
        row = [s1] + [
            s2 for j, s2 in enumerate(spaced_chars)
            if i != j and abs(s1["yc"] - s2["yc"]) <= max(s1["h"], s2["h"]) * 0.6 and 0.5 <= (min(s1["h"], s2["h"]) / max(s1["h"], s2["h"]))
        ]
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
                print(f"   🚫 رُفضت شريحة (OCR: {' '.join(hits[:4])}).", flush=True)
                return True
            for tk in tokens:
                c = tk["clean"].lower()
                if len(c) >= 3 and not _is_stroke_noise(tk["clean"]) and tk["conf"] >= 66.0:
                    cross_frame_counts.setdefault(c, set()).add(f_idx)
                    if len(cross_frame_counts[c]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {tk['raw']}).", flush=True)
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
                if _check_tokens_for_real_text(_extract_ocr_tokens(sm_p, "eng", psm="11"), edge_strip=False, giant_mode=True):
                    print("   🚫 رُفضت شريحة (OCR حروف عملاقة).", flush=True)
                    return True
                _, bright_mask = cv2.threshold(gray, 222, 255, cv2.THRESH_BINARY_INV)
                bm_p = tmp_dir / f"{img_p.stem}_bm.png"
                cv2.imwrite(str(bm_p), bright_mask)
                if _check_tokens_for_real_text(_extract_ocr_tokens(bm_p, ocr_lang, psm="11"), edge_strip=False):
                    print("   🚫 رُفضت شريحة (OCR نص أبيض ساطع).", flush=True)
                    return True
                strip_h = max(72, int(h_im * 0.18))
                for s_name, crop_arr in (("top", gray[:strip_h, :]), ("bot", gray[h_im - strip_h:, :])):
                    up = cv2.resize(crop_arr, (int(w_im * 1.5), int(strip_h * 1.5)), interpolation=cv2.INTER_CUBIC)
                    sp = tmp_dir / f"{img_p.stem}_{s_name}.png"
                    cv2.imwrite(str(sp), up)
                    if _check_tokens_for_real_text(_extract_ocr_tokens(sp, ocr_lang, psm="11"), edge_strip=True):
                        print(f"   🚫 رُفضت شريحة (OCR هامش {s_name}).", flush=True)
                        return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _gemini_vision_inspect_clip(mp4_path: Path, tafsir_brief: str, allow_humans: bool, gemini: _GeminiPoolClient | None) -> bool:
    """يرسل شبكة 2x2 (4 إطارات) لـ Gemini Vision للتحقق من خلو الشريحة تماماً من الكتابة/الأرقام ومطابقتها للتفسير."""
    if not gemini or not gemini.available():
        return True
    tmp_dir = mp4_path.parent / f"gv_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=0.9,scale=270:480:force_original_aspect_ratio=increase,crop=270:480", "-frames:v", "4", str(tmp_dir / "g_%02d.jpg")],
            check=True, timeout=20,
        )
        imgs = sorted(tmp_dir.glob("g_*.jpg"))
        if len(imgs) < 2:
            return True
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        positions = [(0, 0), (270, 0), (0, 480), (270, 480)]
        for i, p in enumerate(imgs[:4]):
            with Image.open(p) as im:
                grid.paste(im.convert("RGB"), positions[i])
        grid_p = tmp_dir / "grid.jpg"
        grid.save(grid_p, "JPEG", quality=82)
        b64 = base64.b64encode(grid_p.read_bytes()).decode("ascii")

        human_rule = "Ignore distant silhouettes if torment scene; reject close-up modern portraits." if allow_humans else "has_humans_or_faces MUST be true if ANY person, face, hand, or body appears."
        prompt = (
            f"Inspect this 2x2 grid of 4 frames from a background video clip for a Quran recitation Reel.\n"
            f"Intended Quranic Tafsir scene: {tafsir_brief}\n"
            f"Rules:\n"
            f"1. has_text_or_numbers: true if ANY text, letters, numbers, digits, channel logo, watermark, timestamp, subtitle, or floating letters appear anywhere (even faint/stylized/corner).\n"
            f"2. has_humans_or_faces: {human_rule}\n"
            f"3. is_unfitting: true if it is a small candle, matchstick, lighter, campfire, snowy tourist mountain (for fire/hell), bright happy flowers/beach (for punishment/hell), or irrelevant city/indoor scene.\n"
            f"4. matches_scene: true ONLY if the visuals genuinely fit the intended Quranic scene.\n"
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
        return not ((sum(vals) / len(vals)) > 185.0 or (sum(stds) / len(stds)) < 9.0)
    except Exception:
        return True


def _verify_video_motion(mp4_path: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image
        tmp_frames = mp4_path.parent / f"mot_{mp4_path.stem}"
        tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=96:160", "-frames:v", "4", str(tmp_frames / "f_%02d.png")], check=True, timeout=20)
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3:
            shutil.rmtree(tmp_frames, ignore_errors=True)
            return False
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        diffs = [float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)]
        shutil.rmtree(tmp_frames, ignore_errors=True)
        return (sum(diffs) / max(1, len(diffs))) >= 1.0
    except Exception:
        return True


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=20)
        if r.status_code == 200 and r.json().get("code") == 200:
            cnt = int(r.json()["data"].get("numberOfAyahs") or 0)
            if cnt > 0:
                return f"سُورَةُ {ARABIC_SURAH_FALLBACK.get(surah, surah)}", cnt
    except Exception:
        pass
    return f"سُورَةُ {ARABIC_SURAH_FALLBACK.get(surah, surah)}", 286


def _fetch_ayah_exact_quran_text(surah: int, ayah: int) -> str:
    for url, path_keys in (
        (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", ("data", "text")),
        (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple", ("data", "text")),
    ):
        try:
            r = requests.get(url, timeout=20)
            if r.status_code == 200 and r.json().get("code") == 200:
                txt = str(r.json()[path_keys[0]][path_keys[1]]).strip()
                if txt:
                    return txt
        except Exception:
            pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=20)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses and verses[0].get("text_imlaei"):
        return verses[0]["text_imlaei"].strip()
    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _download_ayah_audio_for_reciter(surah: int, ayah: int, reciter_cfg: dict, out_mp3: Path) -> bool:
    for folder in reciter_cfg.get("folders", []):
        try:
            r = requests.get(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", headers=UA_HEADER, timeout=30, stream=True)
            if r.status_code == 200:
                with open(out_mp3, "wb") as f:
                    for ch in r.iter_content(32768):
                        f.write(ch)
                if out_mp3.exists() and out_mp3.stat().st_size > 2500:
                    return True
        except Exception:
            pass
    q_id = reciter_cfg.get("quran_com_id")
    if q_id:
        try:
            r2 = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=20)
            files = (r2.json().get("audio_files") or []) if r2.status_code == 200 else []
            if files:
                u = files[0]["url"]
                u = u if u.startswith("http") else "https://verses.quran.com/" + u.lstrip("/")
                dl = requests.get(u, headers=UA_HEADER, timeout=30, stream=True)
                if dl.status_code == 200:
                    with open(out_mp3, "wb") as f:
                        for ch in dl.iter_content(32768):
                            f.write(ch)
                    if out_mp3.exists() and out_mp3.stat().st_size > 2500:
                        return True
        except Exception:
            pass
    aq_ed = reciter_cfg.get("alquran_cloud")
    if aq_ed:
        try:
            r3 = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq_ed}", timeout=20)
            if r3.status_code == 200 and r3.json().get("code") == 200:
                aud_url = (r3.json().get("data") or {}).get("audio")
                if aud_url:
                    dl = requests.get(aud_url, headers=UA_HEADER, timeout=30, stream=True)
                    if dl.status_code == 200:
                        with open(out_mp3, "wb") as f:
                            for ch in dl.iter_content(32768):
                                f.write(ch)
                        if out_mp3.exists() and out_mp3.stat().st_size > 2500:
                            return True
        except Exception:
            pass
    return False


def _render_pango_trimmed(text: str, font_desc: str, wrap_width: int, max_fit_width: int, out_png: Path, margin_px: int = 28) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"):
        return False
    subprocess.run(
        ["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_width}", f"--margin={margin_px}", f"--text={text}", f"--output={out_png}"],
        check=True, capture_output=True, timeout=20,
    )
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False
    im = Image.open(out_png).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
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
        font_sz = 22 if brand_mode == "malak" else 19
        max_fit = 260 if brand_mode == "malak" else 340
        txt_mask = out_png.with_suffix(".mask.png")
        if not _render_pango_trimmed(label_text, f"Amiri Bold {font_sz}", 360, max_fit, txt_mask, margin_px=18):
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
        g_arr[:, :, 0] = 255
        g_arr[:, :, 1] = (240 - 42 * y_g).astype(np.uint8)
        g_arr[:, :, 2] = (175 - 88 * y_g).astype(np.uint8)
        g_arr[:, :, 3] = (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)

        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift.paste(shadow, (1, 2))
        badge = Image.alpha_composite(badge, sh_shift)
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
    if not _render_pango_trimmed(f"{surah_name} • القارئ {reciter_name}", "Amiri Bold 21", 580, 620, tmp_mask, margin_px=22):
        return False
    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    tx, ty = (720 - m.width) // 2, 112
    glow_img = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow_img.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(radius=4)).point(lambda p: int(p * 0.85)))
    canvas.paste(glow_img, (tx, ty + 2), glow_img)
    r, g, b, a = m.split()
    canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


def _split_long_ayah_visuals(raw_text: str, ayah_num: int, start_t: float, end_t: float) -> list[dict]:
    ar_num = _to_arabic_digits(ayah_num)
    if len(raw_text) <= 155:
        return [{"text": f"﴿ {raw_text} ﴾ ({ar_num})", "start": start_t, "end": end_t}]
    words = raw_text.split()
    n_chunks = 2 if len(raw_text) <= 290 else 3
    per_chunk = max(1, math.ceil(len(words) / n_chunks))
    chunks = [" ".join(words[i:i + per_chunk]) for i in range(0, len(words), per_chunk)]
    total_chars = max(1, sum(len(c) for c in chunks))
    total_dur = max(0.5, end_t - start_t)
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
    if not _render_pango_trimmed(text, f"Amiri Bold {fsize}", 540, 600, tmp_mask, margin_px=28):
        return False
    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    box = (max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18)
    draw.rounded_rectangle(box, radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    glow_img = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow_img.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(radius=4)).point(lambda p: int(p * 0.85)))
    canvas.paste(glow_img, (tx, ty + 2), glow_img)
    canvas.paste(m, (tx, ty), m)
    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


def _classify_ayah_theme(ayah_text: str, default_theme: str = "hellfire") -> str:
    norm = _normalize_for_matching(ayah_text)
    scores = {}
    for theme, cfg in AYAH_SCENE_PROFILES.items():
        sc = sum(3 if len(_normalize_for_matching(t)) >= 4 else 1 for t in cfg["triggers"] if _normalize_for_matching(t) in norm)
        if sc > 0:
            scores[theme] = sc
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _choose_reciter_via_gemini(passage: dict, preview_ayahs: list[str], gemini: _GeminiPoolClient | None, fallback_reciter: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        if cat in ("hellfire", "earthquake", "thunder", "cosmos"):
            return "dussary"
        if cat == "paradise":
            return random.choice(["abdulbasit", "sudais"])
        return random.choice(["qatami", "muaiqly"])

    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items())
    ayahs_txt = "\n".join(preview_ayahs[:4])
    prompt = (
        f"أنت خبير قرآن وتلاوة. اختر أنسب قارئ من القائمة الخمسة فقط لطبقة صوت هذه الآيات ومعناها:\n"
        f"{rec_desc}\n\n"
        f"الآيات (سورة {ARABIC_SURAH_FALLBACK.get(passage['surah'], passage['surah'])}):\n{ayahs_txt}\n\n"
        f'أجب بصيغة JSON فقط: {{"reciter": "dussary|abdulbasit|sudais|qatami|muaiqly", "reason": "جملة مختصرة"}}'
    )
    res = gemini.call_json([{"text": prompt}], temperature=0.2)
    if isinstance(res, dict) and res.get("reciter") in RECITERS:
        chosen = res["reciter"]
        print(f"   🤖 [Gemini القارئ] اختار {RECITERS[chosen]['name_ar']} ({res.get('reason', '')})", flush=True)
        return chosen
    return fallback_reciter


def _plan_scenes_via_gemini(
    surah_name: str,
    ayah_segments: list[dict],
    bank_state: dict,
    gemini: _GeminiPoolClient | None,
) -> list[dict]:
    """يقرأ Gemini تفسير كل آية ويحدد لها أدق وسم من مخزن تلجرام + استعلامات بديلة للمواقع."""
    bank_clips = bank_state.get("clips", {})
    avail_tags = set(bank_clips.keys())

    catalog_lines = []
    if avail_tags and telegram_bank is not None:
        try:
            for it in telegram_bank._load_manifest_items():
                tg = str(it.get("tag") or "")
                if tg in avail_tags and it.get("kind") not in ("overlay", "char_portrait", "char_action"):
                    catalog_lines.append(f"- {tg}: {it.get('keywords_ar', '')} ({it.get('prompt_en', '')[:70]})")
        except Exception:
            pass

    if gemini and gemini.available():
        ayahs_block = "\n".join(f"{seg['ayah']}: {seg['raw_text']}" for seg in ayah_segments)
        bank_block = "\n".join(catalog_lines[:60]) if catalog_lines else "(المخزن فارغ حالياً)"
        valid_themes = ", ".join(AYAH_SCENE_PROFILES.keys())
        prompt = (
            f"أنت مفسر ومخرج مشاهد قرآنية للريلز (بدون أي بشر أو نساء أو وجوه إلا في مشاهد العذاب، وبدون أي كتابات).\n"
            f"اقرأ تفسير الآيات التالية من {surah_name}، واختر لكل آية بدقة:\n"
            f"1) bank_tags: قائمة من 1 إلى 3 وسوم مطابقة 100% لتفسير الآية من الوسوم المتاحة بالمخزن أدناه (أو [] إذا لا يوجد وسم مناسب تماماً! لا تختر وروداً لجهنم ولا شتاءً لنار جهنم!).\n"
            f"2) theme: الثيم الأنسب من: [{valid_themes}]\n"
            f"3) tafsir_brief: وصف بصري مختصر جداً للتفسير (سطر واحد).\n"
            f"4) stock_queries: 2 إلى 3 عبارات بحث إنجليزية دقيقة لمقاطع فيديو طبيعية ضخمة مطابقة للتفسير (بدون أي بشر أو شموع أو مدن).\n"
            f"5) forbidden_words: كلمات إنجليزية ممنوعة لهذه الآية.\n\n"
            f"الوسوم المتاحة فعلياً في المخزن الآن:\n{bank_block}\n\n"
            f"الآيات:\n{ayahs_block}\n\n"
            f'أجب بصيغة JSON Array بنفس الترتيب:\n[{{"ayah": 1, "bank_tags": [], "theme": "hellfire", "tafsir_brief": "...", "stock_queries": ["...", "..."], "forbidden_words": ["..."]}}]'
        )
        res = gemini.call_json([{"text": prompt}], temperature=0.1)
        if isinstance(res, list) and len(res) >= len(ayah_segments):
            by_ayah = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            plans = []
            for seg in ayah_segments:
                item = by_ayah.get(seg["ayah"], {})
                th = item.get("theme") if item.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                b_tags = [t for t in (item.get("bank_tags") or []) if t in avail_tags]
                s_qs = [str(q).strip() for q in (item.get("stock_queries") or []) if str(q).strip()]
                f_ws = {str(w).strip().lower() for w in (item.get("forbidden_words") or []) if str(w).strip()}
                plans.append({
                    "ayah": seg["ayah"],
                    "theme": th,
                    "bank_tags": b_tags,
                    "tafsir_brief": str(item.get("tafsir_brief") or seg["raw_text"])[:160],
                    "stock_queries": s_qs or AYAH_SCENE_PROFILES[th]["stock_queries"],
                    "forbidden_words": f_ws,
                })
            print("   🤖 [Gemini التفسير] تم تخطيط مشاهد كل آية حسب التفسير ووسوم المخزن.", flush=True)
            return plans

    # خطة احتياطية عند غياب Gemini
    return [
        {
            "ayah": seg["ayah"],
            "theme": seg["theme"],
            "bank_tags": [t for t in AYAH_SCENE_PROFILES[seg["theme"]]["bank_tags"] if t in avail_tags],
            "tafsir_brief": seg["raw_text"][:140],
            "stock_queries": AYAH_SCENE_PROFILES[seg["theme"]]["stock_queries"],
            "forbidden_words": set(),
        }
        for seg in ayah_segments
    ]


def _download_clean_stock_clip(
    url: str,
    out_mp4: Path,
    theme: str,
    tafsir_brief: str,
    gemini: _GeminiPoolClient | None,
    trim_start: float = 1.0,
    target_dur: float = 5.4,
    min_dur: float = 3.8,
    used_hashes: set[str] | None = None,
) -> bool:
    tmp_dl = out_mp4.with_suffix(".rawdl")
    is_wrath = bool(AYAH_SCENE_PROFILES[theme].get("is_wrath", True))
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 70000:
            return False
        raw_hash = _file_md5(tmp_dl)
        if used_hashes is not None and raw_hash in used_hashes:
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
        grab_dur = min(target_dur, max(3.8, dur - ss - (0.4 if dur - ss > 4.6 else 0.0)))
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl),
                "-t", f"{grab_dur:.2f}",
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4),
            ],
            check=True, timeout=65,
        )
        if not out_mp4.exists() or out_mp4.stat().st_size < 30000:
            return False
        if _contains_human_or_face(out_mp4) or _contains_burned_text(out_mp4) or not _verify_video_motion(out_mp4):
            out_mp4.unlink(missing_ok=True)
            return False
        if is_wrath and not _is_intense_wrath_clip(out_mp4):
            out_mp4.unlink(missing_ok=True)
            return False
        if not _gemini_vision_inspect_clip(out_mp4, tafsir_brief, allow_humans=False, gemini=gemini):
            out_mp4.unlink(missing_ok=True)
            return False
        if used_hashes is not None:
            used_hashes.add(raw_hash)
        return True
    except Exception:
        return False
    finally:
        tmp_dl.unlink(missing_ok=True)


def _fetch_unique_clips_for_ayah(
    plan: dict,
    needed: int,
    work_dir: Path,
    used_urls: set[str],
    used_stock_ids: set[str],
    used_bank_fids: set[str],
    used_hashes: set[str],
    bank_state: dict,
    gemini: _GeminiPoolClient | None,
    use_bank: bool = True,
) -> list[tuple[Path, str]]:
    theme = plan["theme"]
    prof = AYAH_SCENE_PROFILES[theme]
    tafsir_brief = plan["tafsir_brief"]
    extra_forb = plan["forbidden_words"]
    found: list[tuple[Path, str]] = []
    bank_clips = bank_state.get("clips", {})

    # 1) الأولوية لبنك تلجرام أولاً بالوسوم التي اختارها Gemini حسب التفسير
    if use_bank and telegram_bank is not None and bank_clips:
        candidate_tags = list(dict.fromkeys((plan.get("bank_tags") or []) + prof["bank_tags"]))
        for tg in candidate_tags:
            if len(found) >= needed or tg not in bank_clips:
                continue
            entries = bank_clips.get(tg)
            if isinstance(entries, dict):
                entries = [entries]
            if not entries:
                continue
            fresh_fids = [e["file_id"] for e in entries if e.get("file_id") and e["file_id"] not in used_bank_fids]
            if not fresh_fids:
                continue
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            chosen_fid = fresh_fids[0]
            if telegram_bank.download_file_id(chosen_fid, out_p) and out_p.exists() and out_p.stat().st_size > 15000:
                used_bank_fids.add(chosen_fid)
                h = _file_md5(out_p)
                if h in used_hashes:
                    out_p.unlink(missing_ok=True)
                    continue
                allow_h = tg in TORMENT_BANK_TAGS
                if _contains_burned_text(out_p) or (not allow_h and _contains_human_or_face(out_p)):
                    out_p.unlink(missing_ok=True)
                    continue
                if not _gemini_vision_inspect_clip(out_p, tafsir_brief, allow_humans=allow_h, gemini=gemini):
                    out_p.unlink(missing_ok=True)
                    continue
                used_hashes.add(h)
                found.append((out_p, f"bank:{tg}"))
                print(f"   🎞️ [آية {plan['ayah']} | {theme}] من المخزن: #{tg}", flush=True)

    # 2) المواقع الخارجية كبديل فقط عند النقص (Pexels ثم Pixabay)
    queries = list(dict.fromkeys((plan.get("stock_queries") or []) + prof["stock_queries"]))

    pexels_key = (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()
    if pexels_key and len(found) < needed:
        for page in range(1, 6):
            if len(found) >= needed:
                break
            for q in queries:
                if len(found) >= needed:
                    break
                try:
                    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": pexels_key}, params={"query": q, "orientation": "portrait", "per_page": 20, "page": page}, timeout=20)
                    if r.status_code != 200:
                        continue
                    for v in r.json().get("videos", []):
                        if len(found) >= needed:
                            break
                        vid_key = f"pexels:{v.get('id')}"
                        if vid_key in used_stock_ids:
                            continue
                        if not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forbidden=extra_forb, strict_required=False):
                            continue
                        files = sorted([f for f in (v.get("video_files") or []) if int(f.get("height") or 0) >= 960], key=lambda x: abs(int(x.get("width") or 0) - 1080))
                        for vf in files:
                            u = vf.get("link")
                            if u and u not in used_urls:
                                out_p = work_dir / f"pxl_{theme}_{len(found)}_{v.get('id', 0)}_{random.randint(10,99)}.mp4"
                                if _download_clean_stock_clip(u, out_p, theme, tafsir_brief, gemini, used_hashes=used_hashes):
                                    used_urls.add(u)
                                    used_stock_ids.add(vid_key)
                                    found.append((out_p, vid_key))
                                    print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة HD من Pexels (p{page})", flush=True)
                                break
                except Exception:
                    continue

    pixabay_key = (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()
    if pixabay_key and len(found) < needed:
        cat_modes = ["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]
        for page in range(1, 6):
            if len(found) >= needed:
                break
            for cat in cat_modes:
                if len(found) >= needed:
                    break
                for q in queries:
                    if len(found) >= needed:
                        break
                    try:
                        params = {"key": pixabay_key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 25, "page": page, "min_width": 1080, "min_height": 720}
                        if cat:
                            params["category"] = cat
                        r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=20)
                        if r.status_code != 200:
                            continue
                        hits = r.json().get("hits", [])
                        hits.sort(
                            key=lambda h: (1 if int(h.get("videos", {}).get("large", {}).get("height", 0)) > int(h.get("videos", {}).get("large", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100),
                            reverse=True,
                        )
                        for hit in hits:
                            if len(found) >= needed:
                                break
                            hit_key = f"pixabay:{hit.get('id')}"
                            if hit_key in used_stock_ids:
                                continue
                            dur, tags_str = float(hit.get("duration") or 0), str(hit.get("tags") or "")
                            if dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(tags_str, theme, extra_forbidden=extra_forb, strict_required=True):
                                continue
                            vids = hit.get("videos", {})
                            url = vids.get("large", {}).get("url") or vids.get("medium", {}).get("url")
                            if not url or url in used_urls:
                                continue
                            out_p = work_dir / f"px_{theme}_{len(found)}_{hit['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(url, out_p, theme, tafsir_brief, gemini, used_hashes=used_hashes):
                                used_urls.add(url)
                                used_stock_ids.add(hit_key)
                                found.append((out_p, hit_key))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة HD من Pixabay (p{page})", flush=True)
                    except Exception:
                        continue
    return found


def _meta_matches_audio_profile(meta_blob: str, prof: dict) -> bool:
    low = (meta_blob or "").lower()
    if any(bw in low for bw in BAD_AUDIO_GLOBAL):
        return False
    if any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())):
        return False
    req = prof.get("sfx_required", set())
    if req and not any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req):
        return False
    return True


def _fetch_sfx_sample_for_theme(theme: str, work_dir: Path, cache: dict[str, Path | None]) -> Path | None:
    if theme in cache:
        return cache[theme]
    prof = AYAH_SCENE_PROFILES[theme]
    if not prof.get("sfx_queries") and not prof.get("wiki_cats"):
        cache[theme] = None
        return None

    post_af = prof.get("sfx_post_af", "anull")
    fs_key = (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()
    if fs_key and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "fields": "id,name,previews,tags,description", "page_size": 20, "token": fs_key}, timeout=20)
                if r.status_code != 200:
                    continue
                for s in (r.json().get("results") or []):
                    if not _meta_matches_audio_profile(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof):
                        continue
                    preview = (s.get("previews") or {}).get("preview-hq-mp3", "")
                    if not preview:
                        continue
                    raw_mp3, clean_wav = work_dir / f"fs_{theme}_{s['id']}.mp3", work_dir / f"sfx_{theme}.wav"
                    dl = requests.get(preview, timeout=25, stream=True)
                    if dl.status_code == 200:
                        with open(raw_mp3, "wb") as f:
                            for ch in dl.iter_content(32768):
                                f.write(ch)
                        if raw_mp3.exists() and raw_mp3.stat().st_size >= 25_000 and _get_dur(raw_mp3) >= 3.5 and _passes_spectral_audit(raw_mp3, prof):
                            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp3), "-af", f"{post_af},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(clean_wav)], check=True, timeout=30)
                            raw_mp3.unlink(missing_ok=True)
                            if clean_wav.exists() and clean_wav.stat().st_size > 20000:
                                cache[theme] = clean_wav
                                return clean_wav
                        raw_mp3.unlink(missing_ok=True)
            except Exception:
                continue

    candidates: list[tuple[str, str]] = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo", "iiprop": "url|mime|size", "format": "json"}, timeout=20)
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "")
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if _meta_matches_audio_profile(title, prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                        candidates.append((ii["url"], title))
        except Exception:
            pass
    random.shuffle(candidates)
    for idx, (url, _) in enumerate(candidates[:5]):
        raw_aud, clean_wav = work_dir / f"wk_{theme}_{idx}", work_dir / f"sfx_{theme}.wav"
        try:
            dl = requests.get(url, headers=UA_HEADER, timeout=30, stream=True)
            if dl.status_code != 200:
                continue
            with open(raw_aud, "wb") as f:
                for ch in dl.iter_content(32768):
                    f.write(ch)
            if raw_aud.exists() and raw_aud.stat().st_size >= 25_000 and _get_dur(raw_aud) >= 4.0 and _passes_spectral_audit(raw_aud, prof):
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_aud), "-af", f"{post_af},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(clean_wav)], check=True, timeout=35)
                raw_aud.unlink(missing_ok=True)
                if clean_wav.exists() and clean_wav.stat().st_size > 20000:
                    cache[theme] = clean_wav
                    return clean_wav
            raw_aud.unlink(missing_ok=True)
        except Exception:
            raw_aud.unlink(missing_ok=True)
    cache[theme] = None
    return None


def _build_per_ayah_sfx_track(ayah_segments: list[dict], total_dur: float, work_dir: Path, sfx_cache: dict[str, Path | None], tag_prefix: str) -> Path | None:
    seg_wavs: list[Path] = []
    any_real_sfx = False
    for i, seg in enumerate(ayah_segments):
        dur = max(0.3, (total_dur - seg["start"]) if i == len(ayah_segments) - 1 else (seg["end"] - seg["start"]))
        sample = _fetch_sfx_sample_for_theme(seg["theme"], work_dir, sfx_cache)
        seg_out = work_dir / f"{tag_prefix}_sfx_seg_{i}.wav"
        if sample and sample.exists():
            any_real_sfx = True
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(sample), "-t", f"{dur:.3f}", "-af", f"afade=t=in:st=0:d=0.30,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35", str(seg_out)], check=True, timeout=30)
        else:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(seg_out)], check=True, timeout=20)
        seg_wavs.append(seg_out)
    if not any_real_sfx:
        return None
    full_sfx = work_dir / f"{tag_prefix}_full_sfx.wav"
    inputs = [arg for p in seg_wavs for arg in ("-i", str(p))]
    fc = "".join(f"[{i}:a]" for i in range(len(seg_wavs))) + f"concat=n={len(seg_wavs)}:v=0:a=1[a]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[a]", "-t", f"{total_dur:.3f}", str(full_sfx)], check=True, timeout=60)
    mean_db, _ = _measure_band_stats(full_sfx, "anull")
    return full_sfx if (full_sfx.exists() and mean_db > -58.0) else None


def _pick_passage_for_slot(args, state: dict, slot_key: str, exclude_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {
            "id": f"custom_{args.surah}_{args.start_ayah}",
            "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire",
            "surah": int(args.surah),
            "start": int(args.start_ayah),
            "max_end": int(args.start_ayah) + 25,
        }

    recent_history_ids = {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    excl = (exclude_ids or set()) | recent_history_ids
    used = set(state.get(slot_key, []))

    pool = [p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES
    pool = pool or QURAN_PASSAGES

    fresh = [p for p in pool if p["id"] not in used and p["id"] not in excl]
    if not fresh:
        pool_ids = {p["id"] for p in pool}
        state[slot_key] = [pid for pid in state[slot_key] if pid not in pool_ids]
        fresh = [p for p in pool if p["id"] not in (exclude_ids or set()) and p["id"] not in {h.get("passage_id") for h in (state.get("history") or [])[-2:]}]
    if not fresh:
        fresh = [p for p in pool if p["id"] not in (exclude_ids or set())] or pool

    chosen = random.choice(fresh)
    if chosen["id"] not in state[slot_key]:
        state[slot_key].append(chosen["id"])
    return chosen


def _prepare_dynamic_ayahs(
    surah: int,
    start_ayah: int,
    max_end_ayah: int,
    reciter_key: str,
    target_dur: float,
    work_dir: Path,
    default_theme: str,
    strict_reciter: bool = False,
    tag_prefix: str = "v1",
) -> tuple[list[dict], str]:
    _, surah_total_ayahs = _fetch_surah_info(surah)
    hard_max_ayah = min(surah_total_ayahs, max(max_end_ayah, start_ayah + 25))
    reciter_cfg, used_reciter_key = RECITERS[reciter_key], reciter_key
    segments, cur_t = [], 0.0
    min_acceptable, max_cap = max(36.0, target_dur * 0.65), max(target_dur + 20.0, 82.0)

    for ay in range(start_ayah, hard_max_ayah + 1):
        mp3_raw = work_dir / f"{tag_prefix}_ay_{surah}_{ay}.mp3"
        wav_clean = work_dir / f"{tag_prefix}_ay_{surah}_{ay}_clean.wav"
        wav_smooth = work_dir / f"{tag_prefix}_ay_{surah}_{ay}_smooth.wav"

        ok = _download_ayah_audio_for_reciter(surah, ay, reciter_cfg, mp3_raw)
        if not ok and not segments and not strict_reciter:
            for fb_key in RECITER_ROTATION_ORDER:
                if fb_key != used_reciter_key and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb_key], mp3_raw):
                    used_reciter_key, reciter_cfg, ok = fb_key, RECITERS[fb_key], True
                    break
        if not ok:
            if segments:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {used_reciter_key} للآية {surah}:{ay}")

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_raw), "-af", "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,areverse,silenceremove=start_periods=1:start_silence=0.22:start_threshold=-56dB,areverse,aresample=44100", str(wav_clean)],
            check=True, timeout=60,
        )
        dur = _get_dur(wav_clean)
        if len(segments) >= 1 and cur_t >= min_acceptable and ((cur_t + dur) > max_cap or abs(target_dur - cur_t) <= abs(target_dur - (cur_t + dur))):
            wav_clean.unlink(missing_ok=True)
            mp3_raw.unlink(missing_ok=True)
            break

        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_clean), "-af", f"afade=t=in:st=0:d=0.025,afade=t=out:st={max(0.0, dur - 0.04):.3f}:d=0.04", str(wav_smooth)], check=True, timeout=30)
        wav_clean.unlink(missing_ok=True)
        wav_smooth.rename(wav_clean)
        dur = _get_dur(wav_clean)

        txt = _fetch_ayah_exact_quran_text(surah, ay)
        theme = _classify_ayah_theme(txt, default_theme=default_theme)
        segments.append({"ayah": ay, "raw_text": txt, "start": cur_t, "end": cur_t + dur, "dur": dur, "wav": wav_clean, "theme": theme})
        cur_t += dur
        print(f"   📖 [{tag_prefix}] الآية {surah}:{ay} ({dur:.1f}ث)", flush=True)
        if cur_t >= target_dur - 4.0 and ay >= max_end_ayah:
            break
    return segments, used_reciter_key


def _send_reel_to_telegram(video_path: Path, caption: str):
    bot_tok = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not bot_tok or not cid:
        return
    with open(video_path, "rb") as vf:
        r = requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendVideo",
            data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"},
            files={"video": vf},
            timeout=150,
        )
    print(f"{'✅ تم إرسال' if (r.status_code == 200 and r.json().get('ok')) else '⚠️ تعذر إرسال'} {video_path.name}", flush=True)


def _assemble_single_reel_variant(
    brand_mode: str,
    brand_lbl: str,
    passage: dict,
    reciter_key: str,
    auto_pick_reciter: bool,
    strict_reciter: bool,
    args,
    work_dir: Path,
    out_mp4: Path,
    bank_state: dict,
    sfx_cache: dict[str, Path | None],
    gemini: _GeminiPoolClient | None,
    used_urls: set[str],
    used_stock_ids: set[str],
    used_bank_fids: set[str],
    used_hashes: set[str],
    state: dict | None = None,
    slot_key: str = "",
    exclude_ids: set[str] | None = None,
) -> dict:
    chosen_passage = passage
    ayah_segments: list[dict] = []
    final_reciter = reciter_key

    for attempt in range(3):
        surah = chosen_passage["surah"]
        surah_name, _ = _fetch_surah_info(surah)

        # إذا كان القارئ تلقائياً، نستشعر معنى أول 3 آيات ونختار أنسب قارئ من الخمسة
        active_rec = reciter_key
        if auto_pick_reciter:
            preview_txts = []
            for a_i in range(chosen_passage["start"], min(chosen_passage["start"] + 3, chosen_passage["max_end"] + 1)):
                try:
                    preview_txts.append(_fetch_ayah_exact_quran_text(surah, a_i))
                except Exception:
                    break
            active_rec = _choose_reciter_via_gemini(chosen_passage, preview_txts, gemini, reciter_key)

        print(f"\n🕌 [{brand_lbl}] المقطع: {surah_name} (من الآية {chosen_passage['start']}) | القارئ: {RECITERS[active_rec]['name_ar']}", flush=True)

        ayah_segments, final_reciter = _prepare_dynamic_ayahs(
            surah=surah,
            start_ayah=chosen_passage["start"],
            max_end_ayah=chosen_passage["max_end"],
            reciter_key=active_rec,
            target_dur=args.target_dur,
            work_dir=work_dir,
            default_theme=chosen_passage["category"],
            strict_reciter=strict_reciter,
            tag_prefix=brand_mode,
        )
        if args.surah or ayah_segments[-1]["end"] >= 36.0 or attempt == 2 or state is None:
            break
        print(f"   ⏱️ المقطع قصير ({ayah_segments[-1]['end']:.1f}ث)، جاري اختيار مقطع أطول...", flush=True)
        excl = set(exclude_ids or set())
        excl.add(chosen_passage["id"])
        chosen_passage = _pick_passage_for_slot(args, state, slot_key, exclude_ids=excl)
        _save_daily_state(state)

    surah = chosen_passage["surah"]
    surah_name, _ = _fetch_surah_info(surah)
    reciter_name_ar = RECITERS[final_reciter]["name_ar"]
    end_ayah = ayah_segments[-1]["ayah"]
    total_dur = ayah_segments[-1]["end"] + 0.6

    # تخطيط المشاهد عبر تفسير Gemini لكل آية
    scene_plans = _plan_scenes_via_gemini(surah_name, ayah_segments, bank_state, gemini)
    for seg, pl in zip(ayah_segments, scene_plans):
        seg["theme"] = pl["theme"]

    recitation_wav = work_dir / f"{brand_mode}_recitation.wav"
    aud_inputs = [arg for seg in ayah_segments for arg in ("-i", str(seg["wav"]))]
    fc_aud = "".join(f"[{i}:a]" for i in range(len(ayah_segments))) + f"concat=n={len(ayah_segments)}:v=0:a=1,apad=pad_dur=0.6[a]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *aud_inputs, "-filter_complex", fc_aud, "-map", "[a]", "-t", f"{total_dur:.3f}", str(recitation_wav)], check=True, timeout=60)

    timeline_segments: list[dict] = []
    for s_idx, (seg, plan) in enumerate(zip(ayah_segments, scene_plans)):
        theme = plan["theme"]
        seg_dur = seg["dur"] + (0.6 if s_idx == len(ayah_segments) - 1 else 0.0)
        n_clips = max(1, math.ceil(seg_dur / 5.2))
        if n_clips > 1 and (seg_dur / n_clips) < 2.6:
            n_clips = max(1, int(seg_dur // 2.8))
        sub_dur = seg_dur / n_clips

        clips_for_ayah = _fetch_unique_clips_for_ayah(
            plan=plan, needed=n_clips, work_dir=work_dir,
            used_urls=used_urls, used_stock_ids=used_stock_ids,
            used_bank_fids=used_bank_fids, used_hashes=used_hashes,
            bank_state=bank_state, gemini=gemini, use_bank=not args.skip_bank,
        )

        if len(clips_for_ayah) < n_clips:
            for fb_t in AYAH_SCENE_PROFILES[theme].get("fallback_themes", []) + ["hellfire", "thunder", "earthquake", "flood", "cosmos", "paradise"]:
                if fb_t == theme:
                    continue
                fb_plan = {
                    "ayah": plan["ayah"],
                    "theme": fb_t,
                    "bank_tags": [],
                    "tafsir_brief": plan["tafsir_brief"],
                    "stock_queries": AYAH_SCENE_PROFILES[fb_t]["stock_queries"],
                    "forbidden_words": plan["forbidden_words"],
                }
                clips_for_ayah.extend(
                    _fetch_unique_clips_for_ayah(
                        plan=fb_plan, needed=n_clips - len(clips_for_ayah), work_dir=work_dir,
                        used_urls=used_urls, used_stock_ids=used_stock_ids,
                        used_bank_fids=used_bank_fids, used_hashes=used_hashes,
                        bank_state=bank_state, gemini=gemini, use_bank=not args.skip_bank,
                    )
                )
                if len(clips_for_ayah) >= n_clips:
                    break

        if len(clips_for_ayah) < n_clips:
            raise RuntimeError(f"تعذر توفير شرائح فيديو مطابقة بدون تكرار للآية {surah}:{seg['ayah']} (متوفر {len(clips_for_ayah)} من {n_clips}).")

        for clip_p, clip_src in clips_for_ayah[:n_clips]:
            timeline_segments.append({"path": clip_p, "dur": sub_dur, "theme": theme, "src": clip_src})

    sfx_wav = _build_per_ayah_sfx_track(ayah_segments, total_dur, work_dir, sfx_cache, brand_mode) if args.sfx_vol > 0 else None
    header_png = work_dir / f"{brand_mode}_header.png"
    has_header = _render_header_png(f"{surah_name} ({_to_arabic_digits(chosen_passage['start'])}-{_to_arabic_digits(end_ayah)})", reciter_name_ar, header_png)
    logo_png = work_dir / f"{brand_mode}_logo.png"
    has_logo = _build_brand_logo_png(brand_mode, logo_png)
    visual_cards = [card for seg in ayah_segments for card in _split_long_ayah_visuals(seg["raw_text"], seg["ayah"], seg["start"], seg["end"])]

    inputs, next_idx = ["-i", str(recitation_wav)], 1
    sfx_in_idx = -1
    if sfx_wav and sfx_wav.exists():
        inputs.extend(["-i", str(sfx_wav)])
        sfx_in_idx = next_idx
        next_idx += 1

    min_seg_d = min(t["dur"] for t in timeline_segments)
    xf_d = min(0.35, min_seg_d * 0.25) if len(timeline_segments) > 1 else 0.0

    fc_parts: list[str] = []
    v_labels: list[str] = []
    for t_i, tseg in enumerate(timeline_segments):
        in_i = next_idx
        next_idx += 1
        is_last = (t_i == len(timeline_segments) - 1)
        need_d = tseg["dur"] + (0.0 if is_last else xf_d)
        clip_dur = _get_dur(tseg["path"])

        if clip_dur >= need_d + 0.05:
            speed_f, in_opts = "", ["-t", f"{need_d + 0.15:.3f}"]
        elif need_d <= clip_dur * 1.45:
            pts_factor = (need_d + 0.08) / max(0.5, clip_dur)
            speed_f, in_opts = f"setpts={pts_factor:.4f}*PTS,", []
        else:
            speed_f, in_opts = "", ["-stream_loop", "-1", "-t", f"{need_d + 0.15:.3f}"]

        inputs.extend([*in_opts, "-i", str(tseg["path"])])
        grade_f = AYAH_SCENE_PROFILES[tseg["theme"]]["grade"]
        fc_parts.append(
            f"[{in_i}:v]{speed_f}trim=0:{need_d:.3f},setpts=PTS-STARTPTS,"
            f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{grade_f},"
            f"fps=24,settb=AVTB,setsar=1,format=yuv420p[v{t_i}];"
        )
        v_labels.append(f"[v{t_i}]")

    if len(v_labels) == 1:
        cur_v = "v0"
    else:
        cur_v = v_labels[0].strip("[]")
        offset = timeline_segments[0]["dur"]
        for k in range(1, len(v_labels)):
            nxt = v_labels[k].strip("[]")
            out_lbl = "rawv" if k == len(v_labels) - 1 else f"xf{k}"
            fc_parts.append(f"[{cur_v}][{nxt}]xfade=transition=fade:duration={xf_d:.3f}:offset={offset:.3f}[{out_lbl}];")
            cur_v = out_lbl
            offset += timeline_segments[k]["dur"]

    if has_header:
        inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(header_png)])
        fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:shortest=1[vhdr];")
        cur_v = "vhdr"
        next_idx += 1

    if has_logo:
        inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(logo_png)])
        fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:shortest=1[vlog];")
        cur_v = "vlog"
        next_idx += 1

    for c_i, card in enumerate(visual_cards):
        sub_png = work_dir / f"{brand_mode}_sub_{c_i}.png"
        if _render_ayah_subtitle_png(card["text"], sub_png):
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sub_png)])
            fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:enable='between(t,{card['start']:.3f},{card['end']:.3f})':shortest=1[vs{c_i}];")
            cur_v = f"vs{c_i}"
            next_idx += 1

    sfx_v = max(0.0, min(0.45, args.sfx_vol))
    if sfx_in_idx >= 0 and sfx_v > 0:
        fc_parts.append(
            f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];"
            f"[{sfx_in_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sfx_v:.2f}[sfx];"
            f"[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout];"
        )
    else:
        fc_parts.append("[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95[aout];")

    fc_parts.append(f"[{cur_v}]format=yuv420p[vout]")

    print(f"🎬 [{brand_lbl}] جاري المونتاج بحجم مضغوط مثالي ({len(timeline_segments)} شريحة فريدة)...", flush=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", *inputs,
            "-filter_complex", "".join(fc_parts),
            "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "25",
            "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart",
            "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "96k", "-ar", "44100",
            str(out_mp4),
        ],
        check=True, timeout=360,
    )

    mb = out_mp4.stat().st_size / (1024 * 1024)
    themes_used = " • ".join(dict.fromkeys(s["theme"] for s in ayah_segments))
    sfx_badge = "🔊 مؤثرات طبيعية متطابقة" if sfx_wav else "🔇 تلاوة صافية خشوعاً"
    caption = (
        f"📖 {surah_name} (الآيات {chosen_passage['start']}–{end_ayah})\n"
        f"🎙️ بصوت القارئ: {reciter_name_ar}\n"
        f"🏷️ الشعار: {brand_lbl}\n"
        f"⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline_segments)} مشهد فريد | 📦 {mb:.1f} MB\n"
        f"{sfx_badge} | 🔥 {themes_used}\n\n{_CFG_HASHTAGS}"
    )
    print(f"✅ تم إنتاج [{brand_lbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_reel_to_telegram(out_mp4, caption)

    return {
        "date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
        "variant": brand_mode,
        "passage_id": chosen_passage["id"],
        "surah": surah,
        "ayahs": f"{chosen_passage['start']}-{end_ayah}",
        "reciter": final_reciter,
        "clips_count": len(timeline_segments),
        "duration": round(total_dur, 1),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", default="auto")
    parser.add_argument("--reciter", default="auto")
    parser.add_argument("--surah", type=int, default=0)
    parser.add_argument("--start-ayah", type=int, default=0)
    parser.add_argument("--target-dur", type=float, default=60.0)
    parser.add_argument("--sfx-vol", type=float, default=0.25)
    parser.add_argument("--skip-bank", action="store_true")
    parser.add_argument("--out-prefix", default="daily_quran_reel")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    state = _load_daily_state()
    gemini = _GeminiPoolClient()
    print(f"🤖 مفاتيح Gemini النشطة: {len(gemini.keys)}", flush=True)

    auto_reciter = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_reciter:
        malak_reciter = args.reciter
    else:
        r_idx = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER)
        malak_reciter = RECITER_ROTATION_ORDER[r_idx]
        state["reciter_idx"] = (r_idx + 1) % len(RECITER_ROTATION_ORDER)

    passage_malak = _pick_passage_for_slot(args, state, "used_passages")
    passage_hawqala = _pick_passage_for_slot(args, state, "used_passages_hawqala", exclude_ids={passage_malak["id"]})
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
        used_urls: set[str] = set()
        used_stock_ids: set[str] = set()
        used_bank_fids: set[str] = set()
        used_hashes: set[str] = set()
        sfx_cache: dict[str, Path | None] = {}

        hist_1 = _assemble_single_reel_variant(
            brand_mode="malak",
            brand_lbl=CHANNEL_NAME_AR,
            passage=passage_malak,
            reciter_key=malak_reciter,
            auto_pick_reciter=auto_reciter,
            strict_reciter=False,
            args=args,
            work_dir=work_dir,
            out_mp4=out_dir / f"{prefix}_malak.mp4",
            bank_state=bank_state,
            sfx_cache=sfx_cache,
            gemini=gemini,
            used_urls=used_urls,
            used_stock_ids=used_stock_ids,
            used_bank_fids=used_bank_fids,
            used_hashes=used_hashes,
            state=state,
            slot_key="used_passages",
            exclude_ids=set(),
        )

        hist_2 = _assemble_single_reel_variant(
            brand_mode="hawqala",
            brand_lbl=f"{HAWQALA_TEXT_AR} 🌖",
            passage=passage_hawqala,
            reciter_key="muaiqly",
            auto_pick_reciter=False,
            strict_reciter=True,
            args=args,
            work_dir=work_dir,
            out_mp4=out_dir / f"{prefix}_hawqala.mp4",
            bank_state=bank_state,
            sfx_cache=sfx_cache,
            gemini=gemini,
            used_urls=used_urls,
            used_stock_ids=used_stock_ids,
            used_bank_fids=used_bank_fids,
            used_hashes=used_hashes,
            state=state,
            slot_key="used_passages_hawqala",
            exclude_ids={hist_1["passage_id"]},
        )

        st = _load_daily_state()
        st["history"].extend([hist_1, hist_2])
        st["history"] = st["history"][-80:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
