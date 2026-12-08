#!/usr/bin/env python3
"""
scripts/daily_quran_reel.py
===========================
المصنع اليومي الأوتوماتيكي للريلز القرآني المهيب لـ «ملاك المعرفة» (جودة 1080p HD):
- ينتج نسختين من كل ريلز:
  1) بشعار «ملاك المعرفة»
  2) بشعار «لاحول ولاقوة الا بالله 🌖»
- مدة ديناميكية بمتوسط دقيقة (~60 ثانية) بدون قطع أي آية مطلقاً.
- وصل صوتي سلس بدون بتر (عتبة -56dB تحفظ صدى صوت القارئ ونفسه الطبيعي).
- أولوية للمقاطع الطولية عالية الدقة (Pexels Portrait HD -> NASA -> Pixabay Large Top-Popular)
  ورفض أي مقطع ضعيف الدقة أو به كتابة عربية/أجنبية أو وجوه أو تكرار.
- مؤثرات طبيعية متوافقة مع كل آية في مكانها الدقيق (رعد مع الرعد، مطر مع المطر، ريح مع الريح، نار مع النار - بدون موسيقى أو أصوات بشرية).
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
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

UA_HEADER = {"User-Agent": "MalakAlMarifa/3.1 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لاحول ولاقوة الا بالله"

# =====================================================================
# 1) القراء العشرة (مجلدات EveryAyah الدقيقة + بدائل احتياطية)
# =====================================================================
RECITERS: dict[str, dict] = {
    "dussary": {
        "name_ar": "ياسر الدوسري",
        "folders": ["Yasser_Ad-Dussary_128kbps"],
        "quran_com_id": 97,
    },
    "abdulbasit": {
        "name_ar": "عبد الباسط عبد الصمد",
        "folders": ["Abdul_Basit_Mujawwad_128kbps", "Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps"],
        "quran_com_id": 1,
    },
    "ghamdi": {
        "name_ar": "سعد الغامدي",
        "folders": ["Ghamadi_40kbps"],
        "quran_com_id": None,
    },
    "ibrahim": {
        "name_ar": "إبراهيم الأخضر",
        "folders": ["Ibrahim_Akhdar_32kbps", "Ibrahim_Akhdar_64kbps"],
        "quran_com_id": None,
    },
    "qatami": {
        "name_ar": "ناصر القطامي",
        "folders": ["Nasser_Alqatami_128kbps"],
        "quran_com_id": None,
    },
    "afasy": {
        "name_ar": "مشاري راشد العفاسي",
        "folders": ["Alafasy_128kbps", "Alafasy_64kbps"],
        "quran_com_id": 7,
    },
    "sudais": {
        "name_ar": "عبد الرحمن السديس",
        "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"],
        "quran_com_id": 3,
    },
    "husary": {
        "name_ar": "محمود خليل الحصري",
        "folders": ["Husary_128kbps_Mujawwad", "Husary_128kbps", "Husary_64kbps"],
        "quran_com_id": 6,
    },
    "tablawi": {
        "name_ar": "محمد محمود الطبلاوي",
        "folders": ["Mohammad_al_Tablaway_128kbps", "Mohammad_al_Tablaway_64kbps"],
        "quran_com_id": None,
    },
    "muaiqly": {
        "name_ar": "ماهر المعيقلي",
        "folders": ["MaherAlMuaiqly128kbps", "Maher_AlMuaiqly_64kbps"],
        "quran_com_id": None,
    },
}

RECITER_ROTATION_ORDER = [
    "dussary", "qatami", "abdulbasit", "afasy", "sudais",
    "ghamdi", "muaiqly", "tablawi", "husary", "ibrahim",
]

# =====================================================================
# 2) مكتبة المقاطع القرآنية المهيبة والمرعبة (33 مقطعاً متنوعاً)
# =====================================================================
QURAN_PASSAGES: list[dict] = [
    {"id": "thunder_13_12", "category": "thunder", "surah": 13, "start": 12, "max_end": 16, "title": "الرعد والبرق والصواعق"},
    {"id": "hellfire_67_6", "category": "hellfire", "surah": 67, "start": 6, "max_end": 11, "title": "شهيق جهنم وغيظها"},
    {"id": "haqqah_69_13", "category": "earthquake", "surah": 69, "start": 13, "max_end": 37, "title": "النفخة ودك الأرض والسلاسل"},
    {"id": "zalzalah_99_1", "category": "earthquake", "surah": 99, "start": 1, "max_end": 8, "title": "إذا زلزلت الأرض زلزالها"},
    {"id": "qariah_101_1", "category": "hellfire", "surah": 101, "start": 1, "max_end": 11, "title": "القارعة والنار الحامية"},
    {"id": "takwir_81_1", "category": "cosmos", "surah": 81, "start": 1, "max_end": 14, "title": "تكوير الشمس وانكدار النجوم"},
    {"id": "infitar_82_1", "category": "cosmos", "surah": 82, "start": 1, "max_end": 19, "title": "انفطار السماء وتفجير البحار"},
    {"id": "inshiqaq_84_1", "category": "cosmos", "surah": 84, "start": 1, "max_end": 15, "title": "انشقاق السماء ومد الأرض"},
    {"id": "naba_78_17", "category": "hellfire", "surah": 78, "start": 17, "max_end": 30, "title": "إن جهنم كانت مرصاداً"},
    {"id": "ghashiyah_88_1", "category": "hellfire", "surah": 88, "start": 1, "max_end": 7, "title": "تصلى ناراً حامية"},
    {"id": "dukhan_44_43", "category": "hellfire", "surah": 44, "start": 43, "max_end": 50, "title": "شجرة الزقوم وغليان الحميم"},
    {"id": "saffat_37_62", "category": "hellfire", "surah": 37, "start": 62, "max_end": 68, "title": "شجرة تخرج في أصل الجحيم"},
    {"id": "ibrahim_14_42", "category": "hellfire", "surah": 14, "start": 42, "max_end": 52, "title": "يوم تشخص فيه الأبصار"},
    {"id": "hajj_22_1", "category": "earthquake", "surah": 22, "start": 1, "max_end": 4, "title": "إن زلزلة الساعة شيء عظيم"},
    {"id": "hajj_22_19", "category": "hellfire", "surah": 22, "start": 19, "max_end": 22, "title": "ثياب من نار ومقامع من حديد"},
    {"id": "hud_11_40", "category": "flood", "surah": 11, "start": 40, "max_end": 44, "title": "طوفان نوح وموج كالجبال"},
    {"id": "qamar_54_11", "category": "rain", "surah": 54, "start": 11, "max_end": 22, "title": "أبواب السماء بماء منهمر والريح الصرصر"},
    {"id": "haqqah_69_4", "category": "wind", "surah": 69, "start": 4, "max_end": 10, "title": "هلاك عاد بالريح الصرصر العاتية"},
    {"id": "araf_7_133", "category": "flood", "surah": 7, "start": 133, "max_end": 136, "title": "الطوفان وإغراق آل فرعون"},
    {"id": "qasas_28_78", "category": "earthquake", "surah": 28, "start": 78, "max_end": 82, "title": "الخسف بقارون وداره"},
    {"id": "buruj_85_1", "category": "hellfire", "surah": 85, "start": 1, "max_end": 12, "title": "النار ذات الوقود وبطش ربك"},
    {"id": "humazah_104_1", "category": "hellfire", "surah": 104, "start": 1, "max_end": 9, "title": "نار الله الموقدة الحطمة"},
    {"id": "muddathir_74_26", "category": "hellfire", "surah": 74, "start": 26, "max_end": 31, "title": "سقر لا تبقي ولا تذر"},
    {"id": "waqiah_56_41", "category": "hellfire", "surah": 56, "start": 41, "max_end": 56, "title": "سموم وحميم وظل من يحموم"},
    {"id": "maarij_70_8", "category": "cosmos", "surah": 70, "start": 8, "max_end": 18, "title": "السماء كالمهل والجبال كالعهن"},
    {"id": "mursalat_77_8", "category": "cosmos", "surah": 77, "start": 8, "max_end": 15, "title": "طمس النجوم ونسف الجبال"},
    {"id": "mursalat_77_29", "category": "hellfire", "surah": 77, "start": 29, "max_end": 37, "title": "شرر كالقصر كأنه جمالت صفر"},
    {"id": "rahman_55_31", "category": "cosmos", "surah": 55, "start": 31, "max_end": 44, "title": "شواظ من نار والسماء وردة كالدهان"},
    {"id": "naml_27_87", "category": "earthquake", "surah": 27, "start": 87, "max_end": 90, "title": "النفخ في الصور وفزع السماوات والأرض"},
    {"id": "fatir_35_36", "category": "hellfire", "surah": 35, "start": 36, "max_end": 38, "title": "صراخ أهل النار لا يقضى عليهم"},
    {"id": "fussilat_41_13", "category": "thunder", "surah": 41, "start": 13, "max_end": 17, "title": "صاعقة عاد وثمود والريح الصرصر"},
    {"id": "yasin_36_49", "category": "earthquake", "surah": 36, "start": 49, "max_end": 54, "title": "صيحة واحدة تأخذهم وهم يخصمون"},
    {"id": "fil_105_1", "category": "wind", "surah": 105, "start": 1, "max_end": 5, "title": "طير أبابيل وحجارة من سجيل"},
]

# =====================================================================
# 3) محرك ربط كل آية بأقوى المشاهد والمؤثرات المطابقة تماماً لمعناها
# =====================================================================
AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": {
        "triggers": [
            "جهنم", "نار", "نارا", "جحيم", "سعير", "سقر", "لظي", "حطمه", "زقوم", "حميم",
            "غساق", "سموم", "يحموم", "مهل", "قطران", "شواظ", "وقود", "شرر", "تصلي", "يصلي",
            "عذاب", "سلاسل", "اغلال", "مقامع", "انكال", "شهيق", "تغيظ", "تلفح", "افئده",
            "موصده", "موقد", "خزنه", "نحاس", "اصحاب الشمال", "اصحاب المشامه", "فوه", "تغلي",
        ],
        "bank_tags": [
            "islamic_hellfire_chains_abyss", "islamic_hellfire_zaqqum_boiling",
            "islamic_hellfire_warning", "islamic_okhdood_trench", "islamic_volcano_eruption",
        ],
        "stock_queries": [
            "volcano lava", "lava eruption", "fire flames", "wildfire fire", "burning embers",
        ],
        "required_tags": {"fire", "flame", "flames", "lava", "volcano", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption"},
        "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["wildfire roaring flames", "crackling fire inferno"],
        "wiki_cats": ["Category:Audio files of fire"],
        "grade": "unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.30:brightness=-0.11:saturation=1.25,colorbalance=rs=0.08:gs=-0.04:bs=-0.07,vignette=PI/3.6",
        "is_wrath": True,
    },
    "thunder": {
        "triggers": [
            "رعد", "برق", "صاعق", "صواعق", "صيح", "يسبح الرعد", "خوفا وطمعا", "السحاب الثقال",
        ],
        "bank_tags": ["islamic_thunderstorm_saiqah"],
        "stock_queries": [
            "lightning storm", "thunderstorm lightning", "lightning bolt", "storm lightning",
        ],
        "required_tags": {"lightning", "thunder", "thunderstorm", "bolt"},
        "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["thunderstorm thunderclap rain", "thunder storm lightning"],
        "wiki_cats": ["Category:Audio files of thunder"],
        "grade": "unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.30:brightness=-0.12:saturation=1.15,colorbalance=rs=-0.05:gs=0.00:bs=0.07,vignette=PI/3.6",
        "is_wrath": True,
    },
    "rain": {
        "triggers": [
            "مطر", "ماء منهمر", "سحاب", "ودق", "غمام", "ابواب السماء بماء", "سيل", "امطرنا", "غيث",
        ],
        "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah"],
        "stock_queries": [
            "heavy rain", "rainstorm forest", "rain storm", "pouring rain",
        ],
        "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm"},
        "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["heavy rain storm", "pouring rain nature"],
        "wiki_cats": ["Category:Sounds of rain"],
        "grade": "unsharp=5:5:0.6:3:3:0.2,eq=contrast=1.26:brightness=-0.11:saturation=1.10,colorbalance=rs=-0.04:gs=0.01:bs=0.06,vignette=PI/3.6",
        "is_wrath": True,
    },
    "wind": {
        "triggers": [
            "ريح", "صرصر", "عاتيه", "عاصف", "حاصب", "حجاره", "سجيل", "طير", "ابابيل",
            "عقيم", "اعجاز نخل", "رماد", "اعصار", "هبوب", "ثلج", "برد", "جراد",
        ],
        "bank_tags": [
            "islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar",
            "islamic_blizzard_hailstorm", "islamic_lut_upside_stones", "islamic_ababil_elephant",
        ],
        "stock_queries": [
            "tornado storm", "hurricane storm", "sandstorm desert", "blizzard snow", "birds storm",
        ],
        "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister", "flock", "birds"},
        "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["strong howling wind", "wind storm gale"],
        "wiki_cats": ["Category:Audio files of wind"],
        "grade": "unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.28:brightness=-0.10:saturation=1.12,vignette=PI/3.6",
        "is_wrath": True,
    },
    "earthquake": {
        "triggers": [
            "زلزل", "زلزال", "دكت", "دكا", "رجه", "رجف", "بست", "نسفت", "سيرت", "عهن",
            "جبال", "خسف", "تشقق", "تصعد", "مدت", "القت ما فيها", "قبور", "بعثرت",
            "اثقال", "قارعه", "طامه", "صاخه", "حاقه", "واقف", "تنهار", "دمار",
        ],
        "bank_tags": [
            "islamic_mountains_crumbling", "islamic_earthquake_earth_split",
            "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse",
        ],
        "stock_queries": [
            "avalanche mountain", "rockslide cliff", "volcano ash", "cracked earth", "landslide rocks",
        ],
        "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "volcano", "eruption", "ash", "cracked", "cliff", "rocks", "collapse"},
        "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["earthquake rumble", "rockslide avalanche rumble"],
        "wiki_cats": [],
        "grade": "unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.28:brightness=-0.10:saturation=1.10,colorbalance=rs=0.03:gs=0.00:bs=-0.03,vignette=PI/3.6",
        "is_wrath": True,
    },
    "flood": {
        "triggers": [
            "بحار", "بحر", "سجرت", "فجرت", "طوفان", "موج", "غرق", "اغرقنا",
            "عيونا", "سفينه", "جري", "تبتلع", "يغيض", "اليم", "نهر", "عرم",
        ],
        "bank_tags": [
            "islamic_tsunami_boiling_seas", "islamic_ark_flood",
            "islamic_saba_gardens_dam", "world_ocean_night",
        ],
        "stock_queries": [
            "tsunami wave", "ocean storm", "stormy waves", "flood water",
        ],
        "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm"},
        "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["ocean storm waves", "crashing waves sea"],
        "wiki_cats": ["Category:Sounds of ocean waves", "Category:Audio files of water"],
        "grade": "unsharp=5:5:0.7:3:3:0.3,eq=contrast=1.28:brightness=-0.11:saturation=1.16,colorbalance=rs=-0.06:gs=0.00:bs=0.07,vignette=PI/3.6",
        "is_wrath": True,
    },
    "cosmos": {
        "triggers": [
            "سماء", "سماوات", "شمس", "قمر", "نجوم", "كواكب", "كورت", "انكدرت", "انفطرت",
            "انتثرت", "انشقت", "كشطت", "طمست", "فرجت", "ورده كالدهان", "بروج",
            "صور", "نفخ", "افلاك", "ليل", "فلق", "ظلم", "فزع",
        ],
        "bank_tags": [
            "islamic_cosmic_explosion", "islamic_stars_planets_collision",
            "islamic_solar_flare_collapse", "islamic_moon_splitting",
        ],
        "stock_queries": [
            "supernova space", "meteor asteroid", "solar flare", "galaxy nebula",
        ],
        "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "solar", "planet", "cosmos", "stars", "eclipse"},
        "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram"},
        "nasa_queries": ["supernova nebula", "solar flare sdo", "asteroid collision"],
        "allow_uncategorized_pixabay": True,
        "sfx_queries": ["deep wind rumble", "thunder storm rumble"],
        "wiki_cats": ["Category:Audio files of thunder"],
        "grade": "unsharp=5:5:0.6:3:3:0.2,eq=contrast=1.26:brightness=-0.08:saturation=1.20,vignette=PI/3.6",
        "is_wrath": True,
    },
    "paradise": {
        "triggers": [
            "جنه", "جنات", "انهار", "نعيم", "رضي", "فوز", "متقين", "ابرار", "مغفره",
            "رحمه", "فردوس", "سندس", "استبرق", "عيون", "فواكه", "سلام",
        ],
        "bank_tags": [
            "islamic_paradise_gates", "islamic_angels_light",
            "world_crystal_waterfall", "world_enchanted_forest",
        ],
        "stock_queries": [
            "waterfall forest", "sunbeams forest", "emerald river",
        ],
        "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature"},
        "forbidden_tags": {"city", "park", "bench", "bridge", "tourist"},
        "nasa_queries": [],
        "allow_uncategorized_pixabay": False,
        "sfx_queries": ["waterfall stream nature", "forest river flowing"],
        "wiki_cats": ["Category:Audio files of water"],
        "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.00:saturation=1.18",
        "is_wrath": False,
    },
}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news",
    "graphic", "chart", "infographic", "banner", "template", "promo", "typography",
    "letter", "word", "caption", "sign", "animation", "cartoon", "briefing",
    "interview", "woman", "girl", "man", "boy", "child", "kid", "bikini", "people",
    "person", "human", "face", "portrait", "crowd", "party", "military", "army",
    "soldier", "exercise", "idf", "war", "weapon", "silhouette", "couple", "radar",
    "satellite", "map", "forecast", "reporter", "street", "car", "city", "traffic",
    "dance", "wedding", "fashion", "office", "phone", "laptop", "game", "hand",
    "bonfire", "campfire", "fireplace", "candle", "bbq", "grill", "toy", "miniature", "model",
}

BAD_AUDIO_WORDS = {
    "music", "song", "singing", "melody", "guitar", "piano", "synth", "beat",
    "drum", "bass", "chord", "loop", "vocal", "speech", "talking", "voice", "choir",
    "violin", "flute", "orchestra", "instrumental", "rap", "hiphop", "spoken",
    "pronunciation", "wiktionary", "narrator", "narration", "announcer", "woman",
    "female", "male", "girl", "boy", "man", "child", "baby", "laugh", "scream",
    "crowd", "people", "interview", "radio", "podcast", "audiobook", "en-us-",
    "en-uk-", "en-gb-", "de-", "fr-", "es-", "ll-q", "tts", "word", "reading",
}

ARABIC_SURAH_FALLBACK = {
    1: "الفاتحة", 2: "البقرة", 3: "آل عمران", 4: "النساء", 5: "المائدة",
    6: "الأنعام", 7: "الأعراف", 8: "الأنفال", 9: "التوبة", 10: "يونس",
    11: "هود", 12: "يوسف", 13: "الرعد", 14: "إبراهيم", 15: "الحجر",
    16: "النحل", 17: "الإسراء", 18: "الكهف", 19: "مريم", 20: "طه",
    21: "الأنبياء", 22: "الحج", 23: "المؤمنون", 24: "النور", 25: "الفرقان",
    26: "الشعراء", 27: "النمل", 28: "القصص", 29: "العنكبوت", 30: "الروم",
    31: "لقمان", 32: "السجدة", 33: "الأحزاب", 34: "سبأ", 35: "فاطر",
    36: "يس", 37: "الصافات", 38: "ص", 39: "الزمر", 40: "غافر",
    41: "فصلت", 42: "الشورى", 43: "الزخرف", 44: "الدخان", 45: "الجاثية",
    46: "الأحقاف", 47: "محمد", 48: "الفتح", 49: "الحجرات", 50: "ق",
    51: "الذاريات", 52: "الطور", 53: "النجم", 54: "القمر", 55: "الرحمن",
    56: "الواقعة", 57: "الحديد", 58: "المجادلة", 59: "الحشر", 60: "الممتحنة",
    61: "الصف", 62: "الجمعة", 63: "المنافقون", 64: "التغابن", 65: "الطلاق",
    66: "التحريم", 67: "الملك", 68: "القلم", 69: "الحاقة", 70: "المعارج",
    71: "نوح", 72: "الجن", 73: "المزمل", 74: "المدثر", 75: "القيامة",
    76: "الإنسان", 77: "المرسلات", 78: "النبأ", 79: "النازعات", 80: "عبس",
    81: "التكوير", 82: "الانفطار", 83: "المطففين", 84: "الانشقاق", 85: "البروج",
    86: "الطارق", 87: "الأعلى", 88: "الغاشية", 89: "الفجر", 90: "البلد",
    91: "الشمس", 92: "الليل", 93: "الضحى", 94: "الشرح", 95: "التين",
    96: "العلق", 97: "القدر", 98: "البينة", 99: "الزلزلة", 100: "العاديات",
    101: "القارعة", 102: "التكاثر", 103: "العصر", 104: "الهمزة", 105: "الفيل",
    106: "قريش", 107: "الماعون", 108: "الكوثر", 109: "الكافرون", 110: "النصر",
    111: "المسد", 112: "الإخلاص", 113: "الفلق", 114: "الناس",
}


def _normalize_for_matching(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text)
    text = text.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    return text.lower().strip()


def _to_arabic_digits(num: int) -> str:
    return str(num).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                d.setdefault("reciter_idx", 0)
                d.setdefault("used_passages", [])
                d.setdefault("history", [])
                return d
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, timeout=15,
    )
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _has_audible_track(path: Path) -> bool:
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(path), "-t", "5", "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, timeout=20,
        )
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return bool(m and float(m.group(1)) > -52.0)
    except Exception:
        return False


def _is_theme_matched_metadata(text_blob: str, theme: str) -> bool:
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
    for fw in prof.get("forbidden_tags", set()):
        if re.search(rf"\b{re.escape(fw)}\b", low):
            return False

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
            if len(bodies) > 0 and any(float(w) > 0.58 for w in weights):
                return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _contains_burned_text(mp4_path: Path) -> bool:
    if not shutil.which("tesseract"):
        return False

    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=0.7,scale=720:-1", "-frames:v", "3",
                str(tmp_dir / "t_%02d.png"),
            ],
            check=True, timeout=25,
        )
        langs_out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10).stdout or ""
        ocr_lang = "eng+ara" if "ara" in langs_out else "eng"
        from PIL import Image, ImageOps

        for img_p in sorted(tmp_dir.glob("t_*.png")):
            variants = [img_p]
            try:
                im = Image.open(img_p).convert("L")
                hi_p = img_p.with_suffix(".hi.png")
                ImageOps.autocontrast(im).save(hi_p)
                variants.append(hi_p)
            except Exception:
                pass

            for vp in variants:
                res = subprocess.run(
                    ["tesseract", str(vp), "stdout", "-l", ocr_lang, "--psm", "11"],
                    capture_output=True, text=True, timeout=15,
                )
                txt = res.stdout or ""
                en_words = re.findall(r"[A-Za-z]{3,}", txt)
                ar_words = re.findall(r"[\u0600-\u06FF]{2,}", txt)
                if len(en_words) >= 1 or len(ar_words) >= 1:
                    sample_found = " ".join((en_words + ar_words)[:3])
                    print(f"   🚫 رُفضت شريحة لوجود كتابة مطبوعة ({sample_found}).", flush=True)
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
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=160:284", "-frames:v", "3",
                str(tmp_dir / "d_%02d.png"),
            ],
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
        mean_luma = sum(vals) / len(vals)
        mean_std = sum(stds) / len(stds)
        if mean_luma > 175.0 or mean_std < 18.0:
            print(f"   🚫 رُفضت شريحة غضب لضعف الرهبة/التباين (luma={mean_luma:.0f}, std={mean_std:.0f}).", flush=True)
            return False
        return True
    except Exception:
        return True


def _verify_video_motion(mp4_path: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image

        tmp_frames = mp4_path.parent / f"mot_{mp4_path.stem}"
        tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=96:160", "-frames:v", "4",
                str(tmp_frames / "f_%02d.png"),
            ],
            check=True, timeout=20,
        )
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3:
            shutil.rmtree(tmp_frames, ignore_errors=True)
            return False
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        diffs = [float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)]
        shutil.rmtree(tmp_frames, ignore_errors=True)
        return (sum(diffs) / max(1, len(diffs))) >= 1.5
    except Exception:
        return True


# =====================================================================
# 4) جلب نص القرآن الكريم الصافي الموثق 100%
# =====================================================================
def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=20)
        if r.status_code == 200 and r.json().get("code") == 200:
            data = r.json()["data"]
            count = int(data.get("numberOfAyahs") or 0)
            name_clean = ARABIC_SURAH_FALLBACK.get(surah)
            if name_clean and count > 0:
                return f"سُورَةُ {name_clean}", count
    except Exception:
        pass
    try:
        r2 = requests.get(f"https://api.quran.com/api/v4/chapters/{surah}?language=ar", timeout=20)
        if r2.status_code == 200:
            ch = r2.json().get("chapter") or {}
            count = int(ch.get("verses_count") or 0)
            name = ch.get("name_arabic", ARABIC_SURAH_FALLBACK.get(surah, str(surah)))
            if count > 0:
                return f"سُورَةُ {name}".strip(), count
    except Exception:
        pass
    return f"سُورَةُ {ARABIC_SURAH_FALLBACK.get(surah, surah)}", 286


def _fetch_ayah_exact_quran_text(surah: int, ayah: int) -> str:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", timeout=20)
        if r.status_code == 200 and r.json().get("code") == 200:
            txt = r.json()["data"]["text"].strip()
            if txt:
                return txt
    except Exception:
        pass

    try:
        r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=20)
        verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
        if verses and verses[0].get("text_imlaei"):
            return verses[0]["text_imlaei"].strip()
    except Exception:
        pass

    try:
        r3 = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple", timeout=20)
        if r3.status_code == 200 and r3.json().get("code") == 200:
            txt = r3.json()["data"]["text"].strip()
            if txt:
                return txt
    except Exception:
        pass

    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _download_ayah_audio_for_reciter(surah: int, ayah: int, reciter_cfg: dict, out_mp3: Path) -> bool:
    for folder in reciter_cfg.get("folders", []):
        url = f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3"
        try:
            r = requests.get(url, headers=UA_HEADER, timeout=30, stream=True)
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
                if not u.startswith("http"):
                    u = "https://verses.quran.com/" + u.lstrip("/")
                dl = requests.get(u, headers=UA_HEADER, timeout=30, stream=True)
                if dl.status_code == 200:
                    with open(out_mp3, "wb") as f:
                        for ch in dl.iter_content(32768):
                            f.write(ch)
                    return out_mp3.exists() and out_mp3.stat().st_size > 2500
        except Exception:
            pass
    return False


# =====================================================================
# 5) تصميم الشعارين («ملاك المعرفة» و «لاحول ولاقوة الا بالله 🌖») والخط الآمن
# =====================================================================
def _render_pango_trimmed(text: str, font_desc: str, wrap_width: int, max_fit_width: int, out_png: Path, margin_px: int = 28) -> bool:
    from PIL import Image

    if not shutil.which("pango-view"):
        return False

    subprocess.run(
        [
            "pango-view", "--no-display",
            "--background=transparent",
            "--foreground=#FFFFFF",
            f"--font={font_desc}",
            "--align=center",
            f"--width={wrap_width}",
            f"--margin={margin_px}",
            f"--text={text}",
            f"--output={out_png}",
        ],
        check=True, capture_output=True, timeout=20,
    )
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False

    im = Image.open(out_png).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)

    if im.width > max_fit_width:
        scale = max_fit_width / float(im.width)
        im = im.resize((max_fit_width, max(1, int(im.height * scale))), Image.Resampling.LANCZOS)

    if im.height > 440:
        scale = 440.0 / float(im.height)
        im = im.resize((max(1, int(im.width * scale)), 440), Image.Resampling.LANCZOS)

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
        icon_sz = 26
        pad = 10
        w = tw + icon_sz + pad * 3
        h = max(th, icon_sz) + pad * 2

        alpha_m = Image.new("L", (w, h), 0)
        alpha_m.paste(m.split()[3], (pad, (h - th) // 2))

        icon_alpha = Image.new("L", (w, h), 0)
        sd = ImageDraw.Draw(icon_alpha)
        cx = w - pad - icon_sz // 2
        cy = h // 2

        if brand_mode == "malak":
            r_sq = icon_sz * 0.34
            pts1 = [(cx - r_sq, cy - r_sq), (cx + r_sq, cy - r_sq), (cx + r_sq, cy + r_sq), (cx - r_sq, cy + r_sq)]
            r_rot = r_sq * 1.414
            pts2 = [(cx, cy - r_rot), (cx + r_rot, cy), (cx, cy + r_rot), (cx - r_rot, cy)]
            sd.polygon(pts1, outline=255, width=2)
            sd.polygon(pts2, outline=255, width=2)
            sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1
            sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255)
            sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)

        combined_alpha = Image.fromarray(
            np.maximum(np.asarray(alpha_m), np.asarray(icon_alpha)), mode="L"
        )

        shadow_a = combined_alpha.filter(ImageFilter.GaussianBlur(radius=4))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow.putalpha(shadow_a.point(lambda p: int(p * 0.88)))

        g_arr = np.zeros((h, w, 4), dtype=np.uint8)
        y_g = np.linspace(0.0, 1.0, h)[:, None]
        g_arr[:, :, 0] = 255
        g_arr[:, :, 1] = (240 - 42 * y_g).astype(np.uint8)
        g_arr[:, :, 2] = (175 - 88 * y_g).astype(np.uint8)
        g_arr[:, :, 3] = (np.asarray(combined_alpha, dtype=np.float32) * 0.92).astype(np.uint8)
        gold_fg = Image.fromarray(g_arr, "RGBA")

        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_shift.paste(shadow, (1, 2))
        badge = Image.alpha_composite(badge, sh_shift)
        badge = Image.alpha_composite(badge, gold_fg)

        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
        canvas.paste(badge, (24, 28), badge)
        canvas.save(out_png, "PNG")
        txt_mask.unlink(missing_ok=True)
        return out_png.exists()
    except Exception as e:
        print(f"⚠️ تعذر بناء الشعار ({brand_mode}): {e}", flush=True)
        return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter

    W, H = 720, 1280
    tmp_mask = out_png.with_suffix(".mask.png")
    title_txt = f"{surah_name} • القارئ {reciter_name}"
    if not _render_pango_trimmed(title_txt, "Amiri Bold 21", 580, 620, tmp_mask, margin_px=22):
        return False

    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tx = (W - m.width) // 2
    ty = 110

    glow = m.split()[3].filter(ImageFilter.GaussianBlur(radius=4))
    glow_img = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow_img.putalpha(glow.point(lambda p: int(p * 0.85)))
    canvas.paste(glow_img, (tx, ty + 2), glow_img)

    r, g, b, a = m.split()
    gold = Image.merge("RGBA", (
        r.point(lambda _: 255),
        g.point(lambda _: 225),
        b.point(lambda _: 135),
        a.point(lambda p: int(p * 0.94)),
    ))
    canvas.paste(gold, (tx, ty), gold)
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

    out = []
    cur = start_t
    for idx, ch in enumerate(chunks):
        frac = len(ch) / total_chars
        cdur = total_dur * frac if idx < len(chunks) - 1 else max(0.2, end_t - cur)
        if idx == 0:
            disp = f"﴿ {ch}"
        elif idx == len(chunks) - 1:
            disp = f"{ch} ﴾ ({ar_num})"
        else:
            disp = ch
        out.append({
            "text": disp,
            "start": cur,
            "end": min(end_t, cur + cdur),
        })
        cur += cdur
    return out


def _render_ayah_subtitle_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter

    W, H = 720, 1280
    tmp_mask = out_png.with_suffix(".mask.png")

    tlen = len(text)
    fsize = 29 if tlen <= 75 else (26 if tlen <= 130 else 23)
    if not _render_pango_trimmed(text, f"Amiri Bold {fsize}", 540, 600, tmp_mask, margin_px=28):
        return False

    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")

    tx = (W - m.width) // 2
    ty = max(230, H - m.height - 200)

    pad_x, pad_y = 26, 18
    box = (max(26, tx - pad_x), ty - pad_y, min(W - 26, tx + m.width + pad_x), ty + m.height + pad_y)
    draw.rounded_rectangle(box, radius=22, fill=(0, 0, 0, 155), outline=(255, 215, 110, 95), width=2)

    glow = m.split()[3].filter(ImageFilter.GaussianBlur(radius=4))
    glow_img = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow_img.putalpha(glow.point(lambda p: int(p * 0.85)))
    canvas.paste(glow_img, (tx, ty + 2), glow_img)
    canvas.paste(m, (tx, ty), m)

    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


# =====================================================================
# 6) تحليل كل آية وجلب مشاهد 1080p مطابقة بدقة + مؤثرات صوتية نقية > 10ث
# =====================================================================
def _classify_ayah_theme(ayah_text: str, default_theme: str = "hellfire") -> str:
    norm = _normalize_for_matching(ayah_text)
    scores: dict[str, int] = {}
    for theme, cfg in AYAH_SCENE_PROFILES.items():
        sc = 0
        for trig in cfg["triggers"]:
            nt = _normalize_for_matching(trig)
            if nt and nt in norm:
                sc += 3 if len(nt) >= 4 else 1
        if sc > 0:
            scores[theme] = sc

    if not scores:
        return default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire"
    return max(scores.items(), key=lambda kv: kv[1])[0]


def _download_clean_stock_clip(url: str, out_mp4: Path, is_wrath: bool = True, target_dur: float = 5.0) -> bool:
    tmp_dl = out_mp4.with_suffix(".rawdl")
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 70000:
            return False

        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height:format=duration", "-of", "json", str(tmp_dl)],
            capture_output=True, text=True, timeout=15,
        )
        info = json.loads(pr.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        h = int(((info.get("streams") or [{}])[0]).get("height") or 0)
        if dur < 3.5 or (h > 0 and h < 700):
            return False

        if _contains_human_or_face(tmp_dl):
            print("   🚫 رُفض مقطع لوجود شخص/وجه.", flush=True)
            return False
        if _contains_burned_text(tmp_dl):
            return False
        if not _verify_video_motion(tmp_dl):
            print("   🚫 رُفض مقطع لأنه ضعيف الحركة أو ثابت.", flush=True)
            return False
        if is_wrath and not _is_intense_wrath_clip(tmp_dl):
            return False

        ss = 0.7 if dur > (target_dur + 0.7) else 0.0
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{target_dur:.2f}",
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an",
                str(out_mp4),
            ],
            check=True, timeout=60,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 35000
    except Exception:
        return False
    finally:
        tmp_dl.unlink(missing_ok=True)


def _fetch_unique_clips_for_theme(
    theme: str,
    needed: int,
    work_dir: Path,
    used_urls: set[str],
    used_bank_fids: set[str],
    bank_available_tags: set[str],
    use_bank: bool = True,
) -> list[tuple[Path, str]]:
    prof = AYAH_SCENE_PROFILES[theme]
    is_wrath = bool(prof.get("is_wrath", True))
    found: list[tuple[Path, str]] = []

    # 1) شرائح بنك تلجرام الموثقة (عند تفعيل البنك)
    if use_bank and telegram_bank is not None:
        for tg in prof["bank_tags"]:
            if len(found) >= needed:
                break
            if tg not in bank_available_tags:
                continue
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            before = len(used_bank_fids)
            res = telegram_bank.fetch_clip_by_tag(tg, out_p, used_file_ids=used_bank_fids)
            if res and res.exists() and len(used_bank_fids) > before:
                if _contains_human_or_face(res) or _contains_burned_text(res) or (is_wrath and not _is_intense_wrath_clip(res)):
                    res.unlink(missing_ok=True)
                    continue
                found.append((res, f"bank:{tg}"))
                print(f"   🎞️ [{theme}] شريحة موثقة من البنك: #{tg}", flush=True)

    # 2) NASA للآيات الكونية
    if len(found) < needed and prof.get("nasa_queries"):
        for nq in prof["nasa_queries"]:
            if len(found) >= needed:
                break
            try:
                r = requests.get("https://images-api.nasa.gov/search", params={"q": nq, "media_type": "video"}, timeout=20)
                if r.status_code != 200:
                    continue
                items = (r.json().get("collection") or {}).get("items") or []
                for item in items[:14]:
                    if len(found) >= needed:
                        break
                    d0 = (item.get("data") or [{}])[0]
                    meta = f"{d0.get('title', '')} {' '.join(d0.get('keywords') or [])}"
                    if not _is_theme_matched_metadata(meta, theme):
                        continue
                    href = item.get("href")
                    if not href:
                        continue
                    ar = requests.get(href, timeout=15)
                    if ar.status_code != 200:
                        continue
                    urls = ar.json() if isinstance(ar.json(), list) else []
                    mp4s = [u for u in urls if isinstance(u, str) and u.lower().endswith(".mp4") and ("orig" in u or "medium" in u)]
                    for u in mp4s[:2]:
                        if u in used_urls:
                            continue
                        out_p = work_dir / f"nasa_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
                        if _download_clean_stock_clip(u, out_p, is_wrath=is_wrath):
                            used_urls.add(u)
                            found.append((out_p, "nasa"))
                            print(f"   🌌 [{theme}] شريحة كونية من NASA", flush=True)
                            break
            except Exception:
                continue

    # 3) Pexels Portrait HD (أولوية للمقاطع الطولية الاحترافية 1080x1920)
    pexels_key = (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()
    if pexels_key and len(found) < needed:
        for page in (1, 2):
            if len(found) >= needed:
                break
            for q in prof["stock_queries"]:
                if len(found) >= needed:
                    break
                try:
                    r = requests.get(
                        "https://api.pexels.com/videos/search",
                        headers={"Authorization": pexels_key},
                        params={"query": q, "orientation": "portrait", "per_page": 20, "page": page},
                        timeout=20,
                    )
                    if r.status_code != 200:
                        continue
                    vids = r.json().get("videos", [])
                    for v in vids:
                        if len(found) >= needed:
                            break
                        if not _is_theme_matched_metadata(v.get("url", ""), theme):
                            continue
                        files = [f for f in (v.get("video_files") or []) if int(f.get("height") or 0) >= 1000]
                        files.sort(key=lambda x: abs(int(x.get("width") or 0) - 1080))
                        for vf in files:
                            u = vf.get("link")
                            if not u or u in used_urls:
                                continue
                            out_p = work_dir / f"pxl_{theme}_{len(found)}_{v.get('id', 0)}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(u, out_p, is_wrath=is_wrath):
                                used_urls.add(u)
                                found.append((out_p, f"pexels_hd:{v.get('id')}"))
                                print(f"   🎥 [{theme}] شريحة طولية HD من Pexels", flush=True)
                            break
                except Exception:
                    continue

    # 4) Pixabay Large (1080p) Top-Popular بدون خلط عشوائي يرمي أفضل النتائج
    pixabay_key = (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()
    if pixabay_key and len(found) < needed:
        cat_modes = ["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]
        for page in (1, 2):
            if len(found) >= needed:
                break
            for cat in cat_modes:
                for q in prof["stock_queries"]:
                    if len(found) >= needed:
                        break
                    try:
                        params = {
                            "key": pixabay_key,
                            "q": q,
                            "video_type": "film",
                            "order": "popular",
                            "safesearch": "true",
                            "per_page": 25,
                            "page": page,
                            "min_width": 1080,
                            "min_height": 720,
                        }
                        if cat:
                            params["category"] = cat
                        r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=20)
                        if r.status_code != 200:
                            continue
                        hits = r.json().get("hits", [])
                        hits.sort(
                            key=lambda h: (
                                1 if int(h.get("videos", {}).get("large", {}).get("height", 0)) > int(h.get("videos", {}).get("large", {}).get("width", 0)) else 0,
                                int(h.get("likes") or 0) + int(h.get("views") or 0) // 100,
                            ),
                            reverse=True,
                        )
                        for hit in hits:
                            if len(found) >= needed:
                                break
                            dur = float(hit.get("duration") or 0)
                            tags_str = str(hit.get("tags") or "")
                            if dur < 4 or dur > 45 or not _is_theme_matched_metadata(tags_str, theme):
                                continue
                            vids = hit.get("videos", {})
                            url = vids.get("large", {}).get("url") or vids.get("medium", {}).get("url")
                            if not url or url in used_urls:
                                continue
                            out_p = work_dir / f"px_{theme}_{len(found)}_{hit['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(url, out_p, is_wrath=is_wrath):
                                used_urls.add(url)
                                found.append((out_p, f"pixabay_hd:{hit['id']}"))
                                print(f"   🎥 [{theme}] شريحة عالية الدقة من Pixabay ({tags_str[:38]})", flush=True)
                    except Exception:
                        continue

    return found


def _is_clean_audio_meta(meta_blob: str) -> bool:
    low = (meta_blob or "").lower()
    for bw in BAD_AUDIO_WORDS:
        if bw in low:
            return False
    return True


def _fetch_sfx_sample_for_theme(theme: str, work_dir: Path, cache: dict[str, Path | None]) -> Path | None:
    if theme in cache:
        return cache[theme]

    prof = AYAH_SCENE_PROFILES[theme]
    fs_key = (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()

    if fs_key:
        for q in prof["sfx_queries"]:
            try:
                r = requests.get(
                    "https://freesound.org/apiv2/search/text/",
                    params={
                        "query": q,
                        "filter": "duration:[12 TO 180]",
                        "fields": "id,name,previews,tags,description,duration",
                        "page_size": 20,
                        "token": fs_key,
                    },
                    timeout=20,
                )
                if r.status_code != 200:
                    continue
                results = r.json().get("results") or []
                random.shuffle(results)
                for s in results:
                    meta = f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}"
                    if not _is_clean_audio_meta(meta):
                        continue
                    preview = (s.get("previews") or {}).get("preview-hq-mp3", "")
                    if not preview:
                        continue
                    raw_mp3 = work_dir / f"fs_{theme}_{s['id']}.mp3"
                    clean_wav = work_dir / f"sfx_{theme}.wav"
                    dl = requests.get(preview, timeout=25, stream=True)
                    if dl.status_code == 200:
                        with open(raw_mp3, "wb") as f:
                            for ch in dl.iter_content(32768):
                                f.write(ch)
                        if not raw_mp3.exists() or raw_mp3.stat().st_size < 120_000 or _get_dur(raw_mp3) < 10.0:
                            raw_mp3.unlink(missing_ok=True)
                            continue
                        subprocess.run(
                            [
                                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_mp3),
                                "-af", "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11",
                                str(clean_wav),
                            ],
                            check=True, timeout=30,
                        )
                        raw_mp3.unlink(missing_ok=True)
                        if clean_wav.exists() and _has_audible_track(clean_wav):
                            print(f"   🔊 [{theme}] مؤثر طبيعي نقي من Freesound: {str(s.get('name', ''))[:40]}", flush=True)
                            cache[theme] = clean_wav
                            return clean_wav
            except Exception:
                continue

    candidates: list[tuple[str, str]] = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA_HEADER,
                params={
                    "action": "query", "generator": "categorymembers", "gcmtitle": cat,
                    "gcmtype": "file", "gcmlimit": "25", "prop": "imageinfo",
                    "iiprop": "url|mime|size", "format": "json",
                },
                timeout=20,
            )
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    title = str(pg.get("title") or "")
                    if not _is_clean_audio_meta(title):
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    if str(ii.get("mime") or "").startswith("audio/") and 120_000 <= int(ii.get("size") or 0) <= 12_000_000:
                        candidates.append((ii["url"], title))
        except Exception:
            pass

    random.shuffle(candidates)
    for idx, (url, title) in enumerate(candidates[:8]):
        raw_aud = work_dir / f"wk_{theme}_{idx}"
        clean_wav = work_dir / f"sfx_{theme}.wav"
        try:
            dl = requests.get(url, headers=UA_HEADER, timeout=30, stream=True)
            if dl.status_code != 200:
                continue
            with open(raw_aud, "wb") as f:
                for ch in dl.iter_content(32768):
                    f.write(ch)
            if not raw_aud.exists() or raw_aud.stat().st_size < 120_000 or _get_dur(raw_aud) < 10.0:
                raw_aud.unlink(missing_ok=True)
                continue
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_aud),
                    "-af", "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11",
                    str(clean_wav),
                ],
                check=True, timeout=35,
            )
            raw_aud.unlink(missing_ok=True)
            if clean_wav.exists() and _has_audible_track(clean_wav):
                print(f"   🔊 [{theme}] مؤثر طبيعي نقي من Wikimedia: {title[:45]}", flush=True)
                cache[theme] = clean_wav
                return clean_wav
        except Exception:
            raw_aud.unlink(missing_ok=True)
            continue

    cache[theme] = None
    return None


def _build_per_ayah_sfx_track(ayah_segments: list[dict], total_dur: float, work_dir: Path) -> Path | None:
    sfx_cache: dict[str, Path | None] = {}
    seg_wavs: list[Path] = []
    any_real_sfx = False

    theme_fallbacks = {
        "thunder": ("thunder", "rain", "wind"),
        "rain": ("rain", "thunder", "flood"),
        "wind": ("wind", "thunder", "earthquake"),
        "hellfire": ("hellfire", "earthquake", "thunder"),
        "earthquake": ("earthquake", "hellfire", "thunder"),
        "flood": ("flood", "rain", "thunder"),
        "cosmos": ("cosmos", "thunder", "earthquake"),
        "paradise": ("paradise", "rain"),
    }

    for i, seg in enumerate(ayah_segments):
        theme = seg["theme"]
        dur = max(0.3, seg["end"] - seg["start"])
        if i == len(ayah_segments) - 1:
            dur = max(dur, total_dur - seg["start"])

        sample = None
        for cand_t in theme_fallbacks.get(theme, (theme, "thunder")):
            sample = _fetch_sfx_sample_for_theme(cand_t, work_dir, sfx_cache)
            if sample:
                break

        seg_out = work_dir / f"sfx_seg_{i}.wav"
        fade_out_st = max(0.0, dur - 0.25)
        if sample and sample.exists():
            any_real_sfx = True
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-stream_loop", "-1", "-i", str(sample),
                    "-t", f"{dur:.3f}",
                    "-af", f"afade=t=in:st=0:d=0.20,afade=t=out:st={fade_out_st:.3f}:d=0.25",
                    str(seg_out),
                ],
                check=True, timeout=30,
            )
        else:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}",
                    str(seg_out),
                ],
                check=True, timeout=20,
            )
        seg_wavs.append(seg_out)

    if not any_real_sfx:
        return None

    full_sfx = work_dir / "full_sfx.wav"
    inputs = []
    for p in seg_wavs:
        inputs.extend(["-i", str(p)])
    fc = "".join(f"[{i}:a]" for i in range(len(seg_wavs))) + f"concat=n={len(seg_wavs)}:v=0:a=1[a]"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[a]", "-t", f"{total_dur:.3f}", str(full_sfx)],
        check=True, timeout=60,
    )
    return full_sfx if full_sfx.exists() and _has_audible_track(full_sfx) else None


# =====================================================================
# 7) اختيار المقطع والقارئ والمدة الديناميكية + وصل الصوت السلس
# =====================================================================
def _pick_passage_and_reciter(args) -> tuple[dict, str]:
    state = _load_daily_state()

    if args.reciter and args.reciter != "auto" and args.reciter in RECITERS:
        reciter_key = args.reciter
    else:
        r_idx = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER)
        reciter_key = RECITER_ROTATION_ORDER[r_idx]
        state["reciter_idx"] = (r_idx + 1) % len(RECITER_ROTATION_ORDER)

    if args.surah and args.start_ayah:
        passage = {
            "id": f"custom_{args.surah}_{args.start_ayah}",
            "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire",
            "surah": int(args.surah),
            "start": int(args.start_ayah),
            "max_end": int(args.start_ayah) + 25,
            "title": "تلاوة خاشعة مهيبة",
        }
        _save_daily_state(state)
        return passage, reciter_key

    used = set(state.get("used_passages", []))
    pool = QURAN_PASSAGES

    if args.preset and args.preset not in ("auto", "random"):
        filtered = [p for p in QURAN_PASSAGES if p["category"] == args.preset]
        if filtered:
            pool = filtered

    fresh = [p for p in pool if p["id"] not in used]
    if not fresh:
        if pool is QURAN_PASSAGES:
            state["used_passages"] = []
        fresh = pool

    chosen = random.choice(fresh) if args.preset == "random" else fresh[0]
    if chosen["id"] not in state["used_passages"]:
        state["used_passages"].append(chosen["id"])

    _save_daily_state(state)
    return chosen, reciter_key


def _prepare_dynamic_ayahs(
    surah: int,
    start_ayah: int,
    max_end_ayah: int,
    reciter_key: str,
    target_dur: float,
    work_dir: Path,
    default_theme: str,
) -> tuple[list[dict], str]:
    _, surah_total_ayahs = _fetch_surah_info(surah)
    hard_max_ayah = min(surah_total_ayahs, max(max_end_ayah, start_ayah + 25))

    reciter_cfg = RECITERS[reciter_key]
    used_reciter_key = reciter_key
    segments: list[dict] = []
    cur_t = 0.0
    min_acceptable = max(32.0, target_dur * 0.62)
    max_cap = max(target_dur + 20.0, 82.0)

    for ay in range(start_ayah, hard_max_ayah + 1):
        mp3_raw = work_dir / f"ay_{surah}_{ay}.mp3"
        wav_clean = work_dir / f"ay_{surah}_{ay}_clean.wav"
        wav_smooth = work_dir / f"ay_{surah}_{ay}_smooth.wav"

        ok = _download_ayah_audio_for_reciter(surah, ay, reciter_cfg, mp3_raw)
        if not ok and len(segments) == 0:
            for fb_key in ("dussary", "afasy", "husary"):
                if fb_key != used_reciter_key and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb_key], mp3_raw):
                    used_reciter_key = fb_key
                    reciter_cfg = RECITERS[fb_key]
                    ok = True
                    print(f"⚠️ تعذر تحميل صوت القارئ الأول، تم التحويل لـ {reciter_cfg['name_ar']}", flush=True)
                    break
        if not ok:
            if segments:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {surah}:{ay}")

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_raw),
                "-af", (
                    "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,"
                    "areverse,"
                    "silenceremove=start_periods=1:start_silence=0.24:start_threshold=-56dB,"
                    "areverse,"
                    "aresample=44100"
                ),
                str(wav_clean),
            ],
            check=True, timeout=60,
        )
        dur = _get_dur(wav_clean)

        if len(segments) >= 1:
            projected = cur_t + dur
            if cur_t >= min_acceptable:
                if projected > max_cap:
                    wav_clean.unlink(missing_ok=True)
                    mp3_raw.unlink(missing_ok=True)
                    break
                if abs(target_dur - cur_t) <= abs(target_dur - projected):
                    wav_clean.unlink(missing_ok=True)
                    mp3_raw.unlink(missing_ok=True)
                    break

        fade_out_st = max(0.0, dur - 0.04)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_clean),
                "-af", f"afade=t=in:st=0:d=0.025,afade=t=out:st={fade_out_st:.3f}:d=0.04",
                str(wav_smooth),
            ],
            check=True, timeout=30,
        )
        wav_clean.unlink(missing_ok=True)
        wav_smooth.rename(wav_clean)
        dur = _get_dur(wav_clean)

        txt = _fetch_ayah_exact_quran_text(surah, ay)
        theme = _classify_ayah_theme(txt, default_theme=default_theme)

        segments.append({
            "ayah": ay,
            "raw_text": txt,
            "start": cur_t,
            "end": cur_t + dur,
            "dur": dur,
            "wav": wav_clean,
            "theme": theme,
        })
        cur_t += dur
        print(f"   📖 الآية {surah}:{ay} ({dur:.1f}ث | ثيم: {theme})", flush=True)

        if cur_t >= target_dur - 4.0 and ay >= max_end_ayah:
            break

    return segments, used_reciter_key


def _send_reel_to_telegram(video_path: Path, caption: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    if not bot_tok or not cid:
        print(f"💾 حُفظ الفيديو محلياً فقط في: {video_path}", flush=True)
        return
    with open(video_path, "rb") as vf:
        r = requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendVideo",
            data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"},
            files={"video": vf},
            timeout=150,
        )
    if r.status_code == 200 and r.json().get("ok"):
        print(f"✅ تم إرسال ({video_path.name}) لتلجرام بنجاح!", flush=True)
    else:
        print(f"⚠️ تعذر إرسال {video_path.name} لتلجرام: {r.text[:220]}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", default="auto", help="auto | random | hellfire | thunder | rain | wind | earthquake | flood | cosmos")
    parser.add_argument("--reciter", default="auto", help=f"auto أو أحد: {', '.join(RECITERS.keys())}")
    parser.add_argument("--surah", type=int, default=0, help="رقم سورة مخصص (اختياري)")
    parser.add_argument("--start-ayah", type=int, default=0, help="آية البداية المخصصة (اختياري)")
    parser.add_argument("--target-dur", type=float, default=60.0, help="المدة المستهدفة بالثواني بدون قطع أي آية")
    parser.add_argument("--sfx-vol", type=float, default=0.30, help="مستوى صوت المؤثرات الطبيعية أسفل التلاوة")
    parser.add_argument("--skip-bank", action="store_true", help="سحب شرائح جديدة مباشرة بدون بنك تلجرام")
    parser.add_argument("--out-prefix", default="daily_quran_reel", help="بادئة اسم ملفي الإخراج (ينتج نسختين)")
    parser.add_argument("--out", default="", help="(للتوافق القديم) مسار إخراج مخصص")
    args = parser.parse_args()

    passage, chosen_reciter = _pick_passage_and_reciter(args)
    surah = passage["surah"]
    surah_name, _ = _fetch_surah_info(surah)

    work_dir = Path(tempfile.mkdtemp(prefix="quran_daily_"))
    try:
        print(
            f"🕌 المقطع المختار: {surah_name} (من الآية {passage['start']}) | القارئ: {RECITERS[chosen_reciter]['name_ar']}",
            flush=True,
        )

        ayah_segments, final_reciter = _prepare_dynamic_ayahs(
            surah=surah,
            start_ayah=passage["start"],
            max_end_ayah=passage["max_end"],
            reciter_key=chosen_reciter,
            target_dur=args.target_dur,
            work_dir=work_dir,
            default_theme=passage["category"],
        )
        reciter_name_ar = RECITERS[final_reciter]["name_ar"]
        end_ayah = ayah_segments[-1]["ayah"]
        total_dur = ayah_segments[-1]["end"] + 0.6

        recitation_wav = work_dir / "full_recitation.wav"
        aud_inputs = []
        for seg in ayah_segments:
            aud_inputs.extend(["-i", str(seg["wav"])])
        fc_aud = "".join(f"[{i}:a]" for i in range(len(ayah_segments))) + f"concat=n={len(ayah_segments)}:v=0:a=1,apad=pad_dur=0.6[a]"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", *aud_inputs, "-filter_complex", fc_aud, "-map", "[a]", "-t", f"{total_dur:.3f}", str(recitation_wav)],
            check=True, timeout=60,
        )

        bank_available_tags: set[str] = set()
        if not args.skip_bank and telegram_bank is not None:
            try:
                telegram_bank.sync_from_bot_updates()
                bank_available_tags = set(telegram_bank.load_bank_state().get("clips", {}).keys())
            except Exception:
                bank_available_tags = set()

        used_urls: set[str] = set()
        used_bank_fids: set[str] = set()
        used_clip_paths: set[str] = set()
        theme_unused_queue: dict[str, list[tuple[Path, str]]] = {}
        fallback_archive: list[tuple[Path, str]] = []
        timeline_segments: list[dict] = []

        for s_idx, seg in enumerate(ayah_segments):
            theme = seg["theme"]
            seg_dur = seg["dur"] + (0.6 if s_idx == len(ayah_segments) - 1 else 0.0)
            n_clips = max(1, round(seg_dur / 4.8))
            sub_dur = seg_dur / n_clips

            queue = theme_unused_queue.setdefault(theme, [])
            if len(queue) < n_clips:
                fetched = _fetch_unique_clips_for_theme(
                    theme=theme,
                    needed=(n_clips - len(queue) + 2),
                    work_dir=work_dir,
                    used_urls=used_urls,
                    used_bank_fids=used_bank_fids,
                    bank_available_tags=bank_available_tags,
                    use_bank=(not args.skip_bank),
                )
                queue.extend(fetched)

            if len(queue) < n_clips:
                for fb_t in ("hellfire", "thunder", "rain", "wind", "earthquake", "flood", "cosmos"):
                    if fb_t == theme:
                        continue
                    more = _fetch_unique_clips_for_theme(
                        theme=fb_t,
                        needed=(n_clips - len(queue)),
                        work_dir=work_dir,
                        used_urls=used_urls,
                        used_bank_fids=used_bank_fids,
                        bank_available_tags=bank_available_tags,
                        use_bank=(not args.skip_bank),
                    )
                    queue.extend(more)
                    if len(queue) >= n_clips:
                        break

            for _ in range(n_clips):
                chosen_pair = None
                while queue:
                    cand = queue.pop(0)
                    if str(cand[0]) not in used_clip_paths:
                        chosen_pair = cand
                        break

                if chosen_pair is None:
                    if not fallback_archive:
                        raise RuntimeError("لم تتوفر أي شرائح فيديو مطابقة من المصادر.")
                    chosen_pair = fallback_archive[len(timeline_segments) % len(fallback_archive)]
                    flip = True
                else:
                    used_clip_paths.add(str(chosen_pair[0]))
                    fallback_archive.append(chosen_pair)
                    flip = False

                timeline_segments.append({
                    "path": chosen_pair[0],
                    "dur": sub_dur,
                    "theme": theme,
                    "flip": flip,
                })

        sfx_wav = _build_per_ayah_sfx_track(ayah_segments, total_dur, work_dir) if args.sfx_vol > 0 else None

        header_png = work_dir / "header.png"
        ayah_range_lbl = f"{_to_arabic_digits(passage['start'])}-{_to_arabic_digits(end_ayah)}"
        has_header = _render_header_png(f"{surah_name} ({ayah_range_lbl})", reciter_name_ar, header_png)

        visual_cards: list[dict] = []
        for seg in ayah_segments:
            visual_cards.extend(_split_long_ayah_visuals(seg["raw_text"], seg["ayah"], seg["start"], seg["end"]))

        inputs: list[str] = ["-i", str(recitation_wav)]
        next_idx = 1

        if sfx_wav and sfx_wav.exists():
            inputs.extend(["-i", str(sfx_wav)])
            sfx_in_idx = next_idx
            next_idx += 1
        else:
            sfx_in_idx = -1

        fc_parts: list[str] = []
        v_concat_labels: list[str] = []

        for t_i, tseg in enumerate(timeline_segments):
            in_i = next_idx
            next_idx += 1
            seg_d = tseg["dur"]
            inputs.extend(["-stream_loop", "-1", "-t", f"{seg_d + 0.15:.3f}", "-i", str(tseg["path"])])
            flip_f = ",hflip" if tseg["flip"] else ""
            grade_f = AYAH_SCENE_PROFILES[tseg["theme"]]["grade"]
            fc_parts.append(
                f"[{in_i}:v]trim=0:{seg_d:.3f},setpts=PTS-STARTPTS,"
                f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280{flip_f},"
                f"{grade_f},fps=24,setsar=1,format=yuv420p[v{t_i}];"
            )
            v_concat_labels.append(f"[v{t_i}]")

        fc_parts.append("".join(v_concat_labels) + f"concat=n={len(timeline_segments)}:v=1:a=0[rawv];")
        cur_v = "rawv"

        if has_header:
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(header_png)])
            fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:shortest=1[vhdr];")
            cur_v = "vhdr"
            next_idx += 1

        for c_i, card in enumerate(visual_cards):
            sub_png = work_dir / f"sub_{c_i}.png"
            if _render_ayah_subtitle_png(card["text"], sub_png):
                inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sub_png)])
                en_expr = f"between(t,{card['start']:.3f},{card['end']:.3f})"
                out_lbl = f"vs{c_i}"
                fc_parts.append(f"[{cur_v}][{next_idx}:v]overlay=0:0:enable='{en_expr}':shortest=1[{out_lbl}];")
                cur_v = out_lbl
                next_idx += 1

        sfx_v = max(0.0, min(0.45, args.sfx_vol))
        if sfx_in_idx >= 0 and sfx_v > 0:
            fc_parts.append(
                f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];"
                f"[{sfx_in_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sfx_v:.2f}[sfx];"
                "[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout];"
            )
        else:
            fc_parts.append("[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95[aout];")

        fc_parts.append(f"[{cur_v}]format=yuv420p[vout]")

        base_mp4 = work_dir / "base_clean.mp4"
        print(f"🎬 جاري المونتاج الأساسي ({len(used_clip_paths)} شريحة فريدة غير مكررة)...", flush=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", "".join(fc_parts),
                "-map", "[vout]", "-map", "[aout]",
                "-t", f"{total_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-fps_mode", "cfr",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                str(base_mp4),
            ],
            check=True, timeout=300,
        )

        prefix = Path(args.out).stem if args.out else args.out_prefix
        out_dir = Path(args.out).parent if args.out else Path(".")
        variants = [
            ("malak", CHANNEL_NAME_AR, out_dir / f"{prefix}_malak.mp4"),
            ("hawqala", f"{HAWQALA_TEXT_AR} 🌖", out_dir / f"{prefix}_hawqala.mp4"),
        ]

        themes_used = " • ".join(dict.fromkeys(s["theme"] for s in ayah_segments))
        sfx_badge = "🔊 مؤثرات طبيعية متطابقة لكل آية" if sfx_wav else "🔇 تلاوة صافية"

        for mode_key, brand_lbl, out_mp4 in variants:
            logo_png = work_dir / f"logo_{mode_key}.png"
            has_logo = _build_brand_logo_png(mode_key, logo_png)
            if has_logo:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(base_mp4),
                        "-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(logo_png),
                        "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
                        "-map", "[v]", "-map", "0:a",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "22",
                        "-maxrate", "2400k", "-bufsize", "4800k", "-movflags", "+faststart", "-fps_mode", "cfr",
                        "-c:a", "copy",
                        str(out_mp4),
                    ],
                    check=True, timeout=180,
                )
            else:
                shutil.copy2(base_mp4, out_mp4)

            mb = out_mp4.stat().st_size / (1024 * 1024)
            caption = (
                f"📖 {surah_name} (الآيات {passage['start']}–{end_ayah})\n"
                f"🎙️ بصوت القارئ: {reciter_name_ar}\n"
                f"🏷️ الشعار: {brand_lbl}\n"
                f"⏱ المدة: {total_dur:.1f}ث (آيات مكتملة) | 🎞️ {len(used_clip_paths)} مشهد فريد | 📦 {mb:.1f} MB\n"
                f"{sfx_badge} | 🔥 {themes_used}\n\n"
                f"{_CFG_HASHTAGS}"
            )
            print(f"✅ تم إنتاج النسخة [{brand_lbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
            _send_reel_to_telegram(out_mp4, caption)

        st = _load_daily_state()
        st["history"].append({
            "date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"),
            "passage_id": passage["id"],
            "surah": surah,
            "ayahs": f"{passage['start']}-{end_ayah}",
            "reciter": final_reciter,
            "duration": round(total_dur, 1),
        })
        st["history"] = st["history"][-60:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
