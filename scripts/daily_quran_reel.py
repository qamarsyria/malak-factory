أبشر يا أخي، إليك ملف **`scripts/daily_quran_reel.py`** كاملاً ومضغوطاً برمجياً دون حذف أي ميزة أو شرط (تفسير ابن كثير والسعدي والبغوي، الفحص البصري المزدوج، الفحص السمعي الطبيعي، وضوابط النهج السلفي) حتى يصلك كاملاً من السطر الأول إلى السطر الأخير بدون أي انقطاع:

```python
#!/usr/bin/env python3
"""scripts/daily_quran_reel.py — محرك الريل القرآني بالنهج السلفي: تفسير ابن كثير والسعدي + رسم مطابق 100% + فحص بصري وسمعي مزدوج."""
from __future__ import annotations

import argparse, base64, datetime, hashlib, html, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))
os.environ.setdefault("HF_HARD_TIMEOUT_SEC", "105")

try:
    import telegram_bank
except Exception:
    telegram_bank = None
try:
    import bank_manifest
except Exception:
    bank_manifest = None
try:
    import api_bank_worker
except Exception:
    api_bank_worker = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY, _CFG_HASHTAGS = "", "", "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/9.5 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لا حول ولا قوة إلا بالله"
_TAFSIR_SURAH_CACHE: dict[tuple[str, int], dict[int, str]] = {}

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة والعذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع والسكينة", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps", "Abdul_Basit_Mujawwad_128kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق والرجاء", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والابتلاء والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {"islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light"}

QURAN_PASSAGES = [
    {"id": r[0], "category": r[1], "surah": r[2], "start": r[3], "max_end": r[4]} for r in [
        ("thunder_13_12", "thunder", 13, 12, 18), ("hellfire_67_6", "hellfire", 67, 6, 14), ("haqqah_69_13", "earthquake", 69, 13, 37),
        ("takwir_81_1", "cosmos", 81, 1, 19), ("infitar_82_1", "cosmos", 82, 1, 19), ("inshiqaq_84_1", "cosmos", 84, 1, 19),
        ("naba_78_17", "hellfire", 78, 17, 30), ("ghashiyah_88_1", "hellfire", 88, 1, 16), ("dukhan_44_43", "hellfire", 44, 43, 56),
        ("saffat_37_62", "hellfire", 37, 62, 74), ("ibrahim_14_42", "hellfire", 14, 42, 52), ("hajj_22_1", "earthquake", 22, 1, 7),
        ("hajj_22_19", "hellfire", 22, 19, 25), ("haqqah_69_4", "wind", 69, 4, 14), ("buruj_85_1", "hellfire", 85, 1, 16),
        ("muddathir_74_26", "hellfire", 74, 26, 38), ("waqiah_56_41", "hellfire", 56, 41, 59), ("maarij_70_8", "cosmos", 70, 8, 21),
        ("mursalat_77_8", "cosmos", 77, 8, 24), ("mursalat_77_29", "hellfire", 77, 29, 40), ("naml_27_87", "earthquake", 27, 87, 93),
        ("fatir_35_36", "hellfire", 35, 36, 41), ("fussilat_41_13", "thunder", 41, 13, 22), ("yasin_36_49", "earthquake", 36, 49, 58),
        ("hud_11_40", "stories", 11, 40, 46), ("qamar_54_11", "rain", 54, 11, 22), ("araf_7_133", "flood", 7, 133, 138),
        ("qasas_28_78", "stories", 28, 78, 84), ("shuara_26_61", "stories", 26, 61, 69), ("anbiya_21_68", "stories", 21, 68, 75),
        ("anbiya_21_83", "stories", 21, 83, 90), ("kahf_18_94", "stories", 18, 94, 102), ("rahman_55_46", "paradise", 55, 46, 61),
        ("insan_76_11", "paradise", 76, 11, 22), ("waqiah_56_10", "paradise", 56, 10, 26), ("hashr_59_21", "paradise", 59, 21, 24),
        ("zumar_39_53", "paradise", 39, 53, 59), ("fajr_89_27", "paradise", 89, 27, 30),
    ]
]

QURAN_CONCEPT_LEXICON: list[tuple[tuple[str, ...], str]] = [
    (("انشق القمر", "قمر", "اقتربت الساعه"), "Bukhari/Muslim: Moon split into two halves above Makkah so Mount Hira summit was seen right between the two halves."),
    (("حطمه", "موصده", "عمد ممدده"), "Al-Hutamah: iron vault gates locked behind glowing red-hot iron pillars over crushing inferno flames."),
    (("سعير", "لظي", "شواظ"), "As-Sa'ir/Laza: roaring dark-crimson and amber flames leaping past obsidian cliffs with castle-sized sparks."),
    (("سقر", "هاويه", "قعر"), "Saqar/Hawiyah: bottomless superheated volcanic chasm with cracked molten basalt walls and fierce firelight."),
    (("جهنم", "جحيم", "نار", "يحموم", "زقوم", "مهل", "قطران", "حميم", "سلاسل", "اغلال"), "Hellfire: burned black yet illuminated by crimson firelight, hideous charred disbelievers in boiling tar garments bound in 70-cubit glowing iron chains, thorny Zaqqum tree with devil-head fruits, boiling Muhl oil, Yahmum smoke."),
    (("فردوس", "جنه", "جنات", "عدن", "نعيم", "ماوي", "كوثر", "تسنيم", "سدره"), "Sahih Paradise: palaces of alternating gold/silver bricks, crystal rivers flowing on emerald surface (no deep ditches) lined with pearls/rubies beneath shade trees; Sidrat al-Muntaha tree — STRICTLY ZERO humans or angels."),
    (("عهن منفوش", "دكت", "نسفت", "سيرت", "زلزل"), "Mountains crumbling into powder/carded wool clouds; earth splitting open."),
    (("ورده كالدهان", "انشقت", "كورت", "انكدرت", "انتثرت"), "Sky splitting like crimson molten oil; sun dimming; stars darkening/scattering."),
    (("اعجاز نخل", "خاويه"), "Uprooted hollow date-palm trunks strewn across storm-swept sand."),
    (("سفينه", "فلك", "موج كالجبال", "الواح ودسر"), "Noah's Ark: huge bare ancient wooden ship of oak planks and nails (ZERO flags/banners) on mountain-high storm waves."),
    (("سدين", "زبر الحديد", "قطرا", "ردم", "ياجوج ومأجوج"), "Dhul-Qarnayn iron-block barrier fused with molten copper between two mountains; Yajuj/Majuj swarming from every slope."),
    (("اثنتا عشره عينا", "تفجرت", "تنبجس", "عين", "عيون", "ينبوع", "مغتسل بارد"), "Pure natural water spring gushing directly out of barren desert rock/sand (ZERO humans)."),
    (("فانفلق", "طود", "يبسا", "البحر", "يم"), "Musa Sea Parting: completely DRY firm corridor (yabasan) between two vertical towering ocean walls — or drowning Pharaoh's armored army."),
    (("بردا وسلاما", "ابراهيم"), "Ibrahim Fire (Ibn Kathir): roaring fire pit cooling into calm harmless cool white mist over grey ashes (NO rose-garden myth, NO humans)."),
    (("كهف", "باسط ذراعيه", "الوصيد"), "Cave Sleepers: sunbeams slanting past rocky desert cave mouth; brown guard dog stretching forelegs flat at threshold; ZERO humans."),
    (("نخله", "سريا", "رطب"), "Maryam Palm: solitary desert date palm dropping fresh ripe dates over a small crystal brook (sariy) beneath its roots; ZERO humans."),
]

_G_CLEAR = "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.01:gamma=1.10:saturation=1.16,vignette=PI/6.0"
_G_LIFT = "unsharp=5:5:0.4:3:3:0.2,eq=contrast=1.04:brightness=0.05:gamma=1.18:saturation=1.10"

AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": {"triggers": "جهنم نار جحيم سعير سقر لظي حطمه زقوم حميم غساق سموم يحموم مهل قطران شواظ وقود شرر تصلي عذاب سلاسل اغلال مقامع شهيق تغيظ تلفح افئده موصده موقد خزنه نحاس تغلي كالحون هاويه".split(), "bank_tags": ["islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_gates_zamharir", "islamic_hellfire_warning", "islamic_okhdood_trench"], "fallback_themes": ["volcano", "earthquake", "thunder"], "stock_queries": ["wildfire smoke", "fire embers dark", "lava eruption"], "required_tags": {"fire", "flame", "flames", "lava", "magma", "inferno", "wildfire", "burning", "ember", "embers", "eruption", "volcano", "smoke"}, "forbidden_tags": {"candle", "birthday", "wedding", "fireplace", "bbq", "kitchen", "stove", "match", "lighter", "abstract", "confetti", "firework", "sparkler", "neon", "lamp", "lantern", "campfire", "bonfire", "fuji", "snow", "winter", "ice", "tourist", "flower", "rose", "garden", "sunrise", "sunset"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["wildfire field recording", "fire crackling natural", "forest fire roar"], "sfx_required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "crackling"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waterfall", "frog", "cricket", "campfire", "bonfire", "fireplace", "kitchen", "candle", "wind", "synth", "drone", "ai"}, "wiki_cats": ["Category:Sounds of burning"], "spectral_mode": "fire_low", "sfx_post_af": "lowpass=f=1800,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=0.05:gs=-0.02:bs=-0.04", "is_wrath": True, "default_sfx": "hellfire"},
    "volcano": {"triggers": "بركان حمم شواظ نحاس".split(), "bank_tags": ["islamic_volcano_eruption", "world_volcano_canyon"], "fallback_themes": ["hellfire", "earthquake"], "stock_queries": ["lava eruption", "molten lava", "volcano eruption"], "required_tags": {"lava", "volcano", "volcanic", "magma", "eruption"}, "forbidden_tags": {"fuji", "snow", "winter", "tourist", "flower"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["volcano eruption real", "lava eruption field recording"], "sfx_required": {"volcano", "volcanic", "lava", "magma", "eruption"}, "sfx_forbidden": {"bird", "birds", "water", "ocean", "rain", "wind", "synth", "drone", "ai"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=700,bass=g=6:f=65", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "volcano"},
    "thunder": {"triggers": "رعد برق صاعق صواعق صيح".split(), "bank_tags": ["islamic_thunderstorm_saiqah", "world_rainy_mist"], "fallback_themes": ["rain", "wind"], "stock_queries": ["lightning storm", "thunderstorm clouds", "lightning night"], "required_tags": {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds"}, "forbidden_tags": {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "particle"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["thunderclap field recording", "thunderstorm natural", "real thunder"], "sfx_required": {"thunder", "thunderclap", "thunderstorm", "lightning"}, "sfx_forbidden": {"bird", "birds", "chirp", "tweet", "gentle", "nature", "forest", "chime", "city", "traffic", "cricket", "frog", "synth", "ai"}, "wiki_cats": ["Category:Audio files of thunder"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1400,bass=g=4:f=80", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "thunder"},
    "rain": {"triggers": "مطر منهمر ودق غمام سيل امطرنا غيث".split(), "bank_tags": ["world_rainy_mist", "islamic_thunderstorm_saiqah"], "fallback_themes": ["thunder", "flood"], "stock_queries": ["heavy rain", "rainstorm forest", "dark rain clouds", "pouring rain"], "required_tags": {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds"}, "forbidden_tags": {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor", "glass"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["heavy rain field recording", "rainstorm outdoor", "pouring rain real"], "sfx_required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, "sfx_forbidden": {"bird", "birds", "chirp", "forest", "morning", "umbrella", "car", "traffic", "indoor", "window", "gentle", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rain"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3800", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "rain"},
    "wind": {"triggers": "ريح صرصر عاتيه عاصف حاصب حجاره سجيل عقيم رماد اعصار هبوب ثلج جراد نخل اعجاز خاويه".split(), "bank_tags": ["islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_hud_wind", "islamic_yajuj_majuj_swarm"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["tornado storm", "sandstorm desert", "palm trees wind"], "required_tags": {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "twister", "palm", "desert"}, "forbidden_tags": {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house", "roof"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["howling wind field recording", "desert wind natural", "strong wind storm"], "sfx_required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "chime", "forest", "pine", "leaves", "synth", "drone", "ai"}, "wiki_cats": ["Category:Recordings of wind"], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=1200", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "wind"},
    "earthquake": {"triggers": "زلزل زلزال دكت دكا رجه رجف بست نسفت سيرت عهن جبال خسف تشقق تصعد مدت قبور بعثرت اثقال قارعه طامه صاخه حاقه تنهار دمار".split(), "bank_tags": ["islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse", "islamic_lut_upside_stones"], "fallback_themes": ["volcano", "thunder"], "stock_queries": ["avalanche mountain", "rockslide cliff", "cracked canyon", "desert rocks dust"], "required_tags": {"avalanche", "rockslide", "landslide", "earthquake", "cracked", "rocks", "mountain", "canyon", "collapse"}, "forbidden_tags": {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "waves", "ocean", "sea", "beach", "surf", "coast", "sailboat"}, "allow_uncategorized_pixabay": True, "sfx_queries": ["rockslide field recording", "avalanche rocks real", "landslide rocks"], "sfx_required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "rumble"}, "sfx_forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "forest", "nature", "splash", "steam", "synth", "drone", "ai", "boom"}, "wiki_cats": [], "spectral_mode": "deep_rumble", "sfx_post_af": "lowpass=f=550,bass=g=6:f=60", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "earthquake"},
    "flood": {"triggers": "بحار بحر سجرت فجرت طوفان موج غرق اغرقنا سفينه جري تبتلع يغيض اليم عرم فرعون".split(), "bank_tags": ["islamic_ark_flood", "islamic_tsunami_boiling_seas", "islamic_pharaoh_army_drowning", "islamic_sea_parting", "islamic_saba_gardens_dam", "world_ocean_night"], "fallback_themes": ["rain", "thunder"], "stock_queries": ["stormy ocean waves", "dark ocean waves", "raging river flood", "tsunami wave"], "required_tags": {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"}, "forbidden_tags": {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["ocean waves field recording", "storm sea waves real"], "sfx_required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood"}, "sfx_forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "rain", "fountain", "stream", "brook", "sink", "toilet", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "ocean_surf", "sfx_post_af": "lowpass=f=2400,bass=g=4:f=90", "grade": f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", "is_wrath": True, "default_sfx": "flood"},
    "water_spring": {"triggers": "عين عيون ينبوع تفجرت انبجست مغتسل سري نبع زمزم نهر كوثر تسنيم سلسبيل".split(), "bank_tags": ["islamic_musa_twelve_springs", "islamic_ayyub_healing_spring", "islamic_desert_spring", "world_desert_oasis", "world_calm_river"], "fallback_themes": ["paradise", "rain"], "stock_queries": ["desert spring water", "flowing stream rocks", "mountain creek"], "required_tags": {"spring", "stream", "creek", "river", "water", "oasis"}, "forbidden_tags": {"city", "pool", "fountain", "sink", "bathtub", "beach", "bikini", "tourist"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water", "forest creek real"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "volcano", "city", "traffic", "crowd", "ocean", "sea", "toilet", "sink", "tap", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "water_spring"},
    "waterfall": {"triggers": "شلال تدفق".split(), "bank_tags": ["world_crystal_waterfall"], "fallback_themes": ["water_spring", "paradise"], "stock_queries": ["waterfall forest", "crystal waterfall"], "required_tags": {"waterfall", "cascade"}, "forbidden_tags": {"city", "park", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["waterfall field recording", "real waterfall nature"], "sfx_required": {"waterfall", "cascade"}, "sfx_forbidden": {"bird", "birds", "chirp", "frog", "cricket", "fire", "city", "traffic", "synth", "ai"}, "wiki_cats": ["Category:Audio files of waterfalls"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3400", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", "is_wrath": False, "default_sfx": "waterfall"},
    "birds": {"triggers": "طير ابابيل هدهد سلوى طيور".split(), "bank_tags": ["islamic_ababil_elephant", "story_hoopoe_flight", "islamic_ibrahim_birds_four_hills"], "fallback_themes": ["wind", "paradise"], "stock_queries": ["flock birds flying sky", "wild birds desert"], "required_tags": {"bird", "birds", "flock", "flying"}, "forbidden_tags": {"cage", "pet", "city", "building"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["birds flock field recording", "wild songbirds outdoor"], "sfx_required": {"bird", "birds", "songbird", "songbirds", "flock"}, "sfx_forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "city", "traffic", "car", "crowd", "synth", "ai"}, "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "birds"},
    "cosmos": {"triggers": "سماء سماوات شمس قمر نجوم كواكب كورت انكدرت انفطرت انتثرت انشقت كشطت طمست فرجت بروج صور نفخ افلاك ليل فلق ظلم فزع".split(), "bank_tags": ["islamic_moon_splitting", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_quran_night_qadr", "world_starry_aurora"], "fallback_themes": ["thunder", "earthquake"], "stock_queries": ["milky way night", "deep space stars", "night mountains moon", "aurora night sky"], "required_tags": {"space", "galaxy", "nebula", "supernova", "asteroid", "meteor", "sun", "planet", "cosmos", "stars", "aurora", "milky", "night", "sky", "moon"}, "forbidden_tags": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "interface", "diagram", "sdo", "nasa", "wavelength", "solar panel", "panel", "photovoltaic", "turbine", "windmill", "building", "city"}, "allow_uncategorized_pixabay": True, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": True, "default_sfx": "none"},
    "stories": {"triggers": "نوح موسي فرعون ابراهيم ايوب يونس قارون ياجوج ماجوج سفينه الحوت السد صالح ثمود يوسف كهف مريم".split(), "bank_tags": ["islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning", "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale_depths", "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth", "islamic_dhul_qarnayn_iron_wall"], "fallback_themes": ["water_spring", "earthquake", "flood"], "stock_queries": ["desert mountains mist", "ancient canyon rocks", "stormy ocean waves"], "required_tags": {"desert", "ocean", "waves", "mountain", "valley", "storm", "river", "nature", "sky", "canyon", "rock", "sand"}, "forbidden_tags": {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"}, "allow_uncategorized_pixabay": False, "sfx_queries": [], "sfx_required": set(), "sfx_forbidden": set(), "wiki_cats": [], "spectral_mode": "broad_clean", "sfx_post_af": "anull", "grade": _G_CLEAR, "is_wrath": False, "default_sfx": "none"},
    "paradise": {"triggers": "جنه جنات انهار نعيم رضي فوز متقين ابرار مغفره رحمه فردوس سندس استبرق فواكه سلام مطمئنه خشع عدن سدره".split(), "bank_tags": ["islamic_paradise_gates", "islamic_angels_light", "world_enchanted_forest", "world_calm_river", "islamic_adam_clay_garden"], "fallback_themes": ["water_spring", "cosmos"], "stock_queries": ["sunbeams forest", "emerald river", "misty green forest"], "required_tags": {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green"}, "forbidden_tags": {"city", "park", "bench", "bridge", "tourist", "road"}, "allow_uncategorized_pixabay": False, "sfx_queries": ["brook stream field recording", "gentle river flowing water"], "sfx_required": {"stream", "brook", "creek", "river", "spring", "water"}, "sfx_forbidden": {"city", "traffic", "crowd", "car", "speech", "voice", "bird", "chirp", "synth", "ai"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "spectral_mode": "broad_clean", "sfx_post_af": "lowpass=f=3200", "grade": "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.18", "is_wrath": False, "default_sfx": "water_spring"},
}

BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier exercise idf war weapon satellite radar map forecast reporter street car city traffic dance wedding fashion office game hand bonfire campfire fireplace hearth candle candles wax wick match matches matchstick lighter sparkler firework fireworks cigarette cigar incense torch bbq grill kitchen stove macro closeup close-up birthday romantic cozy toy miniature model countdown timer number numbers digits clock sdo nasa panel photovoltaic book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine".split())
BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai generated pad drone chord loop vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub glass tram relax sleep meditation cozy asmr morning ambient soundscape cinematic score soundtrack ost bgm theme epic horror spooky meditative healing hz binaural tone chime bell bells gong harp cello string strings brass organ percussion rhythm bpm track album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi chill jingle musical melodic harmonic trailer impact boom sub fx sfx foley simulated digital oscillator".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")
SURAH_FB = {7: "الأعراف", 11: "هود", 13: "الرعد", 14: "إبراهيم", 18: "الكهف", 21: "الأنبياء", 22: "الحج", 26: "الشعراء", 27: "النمل", 28: "القصص", 35: "فاطر", 36: "يس", 37: "الصافات", 39: "الزمر", 41: "فصلت", 44: "الدخان", 54: "القمر", 55: "الرحمن", 56: "الواقعة", 59: "الحشر", 67: "الملك", 69: "الحاقة", 70: "المعارج", 74: "المدثر", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 81: "التكوير", 82: "الانفطار", 84: "الانشقاق", 85: "البروج", 88: "الغاشية", 89: "الفجر"}


class _GeminiPoolClient:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _next_key(self) -> str | None:
        now = time.time()
        for _ in range(len(self.keys)):
            k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
            if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                return k
        return None

    def call_json(self, parts: list[dict]) -> dict | list | None:
        if not self.available():
            return None
        for _ in range(max(len(self.keys), 2)):
            if not (key := self._next_key()):
                break
            for model in self.models:
                if model in self.dead_models:
                    continue
                try:
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"Content-Type": "application/json", "x-goog-api-key": key}, json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=28)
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


def _run(cmd: list[str], timeout: int = 60):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)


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
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    return t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").lower().strip()


def _ar_digits(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {"reciter_idx": d.get("reciter_idx", 0), "used_passages": d.get("used_passages", []), "used_passages_hawqala": d.get("used_passages_hawqala", []), "used_fids": d.get("used_fids", []), "used_hashes": d.get("used_hashes", []), "history": d.get("history", [])}
        except Exception:
            pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "used_fids": [], "used_hashes": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["used_fids"] = list(dict.fromkeys(state.get("used_fids", [])))[-240:]
    state["used_hashes"] = list(dict.fromkeys(state.get("used_hashes", [])))[-300:]
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=12)
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_band_db(path: Path, af: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-t", "8", "-af", f"{af},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=18)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception:
        return -99.0


def _passes_spectral_audit(path: Path, prof: dict) -> bool:
    if _measure_band_db(path, "anull") <= -52.0:
        return False
    m = prof.get("spectral_mode", "broad_clean")
    if m == "deep_rumble" and (_measure_band_db(path, "highpass=f=2200") - _measure_band_db(path, "lowpass=f=480")) > -11.0:
        return False
    if m == "fire_low" and (_measure_band_db(path, "highpass=f=2600") - _measure_band_db(path, "lowpass=f=550")) > -9.0:
        return False
    if m == "ocean_surf" and (_measure_band_db(path, "highpass=f=4200") - _measure_band_db(path, "lowpass=f=600")) > -4.0:
        return False
    return True


def _clean_html_text(txt: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(txt or ""))).strip()


def _fetch_tafsir_book_surah(slug: str, surah: int) -> dict[int, str]:
    key = (slug, surah)
    if key in _TAFSIR_SURAH_CACHE:
        return _TAFSIR_SURAH_CACHE[key]
    out: dict[int, str] = {}
    for base in ("https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir", "https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir"):
        try:
            r = requests.get(f"{base}/{slug}/{surah}.json", headers=UA_HEADER, timeout=15)
            if r.status_code == 200:
                for item in (r.json().get("ayahs") or []):
                    if isinstance(item, dict) and item.get("ayah") and item.get("text"):
                        out[int(item["ayah"])] = _clean_html_text(str(item["text"]))
                if out:
                    break
        except Exception:
            continue
    _TAFSIR_SURAH_CACHE[key] = out
    return out


def _fetch_salafi_tafsir(surah: int, ayah: int) -> str:
    parts = []
    if sd := _fetch_tafsir_book_surah("ar-tafseer-al-saddi", surah).get(ayah, ""):
        parts.append(f"[السعدي]: {sd[:520]}")
    if ik := _fetch_tafsir_book_surah("ar-tafsir-ibn-kathir", surah).get(ayah, ""):
        parts.append(f"[ابن كثير]: {ik[:620]}")
    if not parts and (bg := _fetch_tafsir_book_surah("ar-tafsir-al-baghawi", surah).get(ayah, "")):
        parts.append(f"[البغوي]: {bg[:550]}")
    if not parts:
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar", timeout=10)
            if r.status_code == 200 and (t := (r.json().get("data") or {}).get("text")):
                parts.append(f"[الميسر]: {_clean_html_text(t)[:420]}")
        except Exception:
            pass
    return " | ".join(parts)


def _is_theme_matched_metadata(blob: str, theme: str, extra_forb: set[str] | None = None, strict_req: bool = True) -> bool:
    low = (blob or "").lower()
    if _repo_is_safe_tag and blob:
        try:
            if not _repo_is_safe_tag(blob):
                return False
        except Exception:
            pass
    prof = AYAH_SCENE_PROFILES.get(theme) or AYAH_SCENE_PROFILES["stories"]
    for w in BAD_STOCK_WORDS | prof.get("forbidden_tags", set()) | (extra_forb or set()):
        if re.search(rf"\b{re.escape(w)}\b", low):
            return False
    req = prof.get("required_tags", set())
    return not (strict_req and req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rt in low for rt in req))


def _extract_4_frames_fast(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True); frames = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, ss + grab_dur * frac):.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854", "-q:v", "3", str(fp)], 10)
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
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            if (img := cv2.imread(str(p))) is None:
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
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c):
                    continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES):
                    print(f"   🚫 رُفضت شريحة (OCR: {raw}).", flush=True); return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c):
                    aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2:
                        print(f"   🚫 رُفضت شريحة (OCR متكرر: {raw}).", flush=True); return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1:
                    print(f"   🚫 رُفضت شريحة (OCR سطر: {t1['raw']}).", flush=True); return True
    except Exception:
        pass
    return False


def _frames_pass_motion_and_visibility(frames: list[Path], is_wrath: bool) -> bool:
    if len(frames) < 2:
        return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        if (sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)) < 0.9:
            return False
        avg_b, avg_std = sum(float(np.mean(a)) for a in arrs) / len(arrs), sum(float(np.std(a)) for a in arrs) / len(arrs)
        if avg_b < 16.0 or avg_std < 9.0 or (is_wrath and avg_b > 190.0):
            return False
    except Exception:
        pass
    return True


def _gemini_vision_inspect_frames(frames: list[Path], literal_desc: str, allow_torment: bool, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available() or not frames:
        return True
    try:
        from PIL import Image
        if len(frames) == 1:
            with Image.open(frames[0]) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((720, 1280), Image.Resampling.BILINEAR)
                buf = io.BytesIO(); rgb.save(buf, "JPEG", quality=84)
        else:
            grid = Image.new("RGB", (540, 960), (0, 0, 0))
            for i, p in enumerate(frames[:4]):
                with Image.open(p) as im:
                    grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
            buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)

        h_rule = "Torment/wicked enemies ONLY: hideous agonized disbelievers/wicked armies allowed; REJECT any prophet, angel, winged being, or calm modern people." if allow_torment else "has_humans_or_faces MUST be true if ANY human, face, silhouette, hand, angel, winged figure, or statue appears."
        res = gemini.call_json([
            {"text": f"Strict Salafi Sharia & Literal Visual QA for Quran scene.\nRequired literal scene: {literal_desc[:400]}\nCHECKS:\n1. has_books_or_writing: true if ANY book, notebook, paper, scroll, text, numbers, watermark, logo.\n2. has_humans_or_faces: {h_rule}\n3. is_unfitting_or_dark: true if pitch-black solid darkness, deformed objects, solar panels, turbines, modern cities, cars, candles.\n4. matches_scene: true ONLY if it literally depicts the required Quranic elements.\nJSON: {{\"has_books_or_writing\": false, \"has_humans_or_faces\": false, \"is_unfitting_or_dark\": false, \"matches_scene\": true, \"reason\": \"short\"}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and (res.get("has_books_or_writing") or res.get("is_unfitting_or_dark") or res.get("has_humans_or_faces") or (res.get("matches_scene") is False)):
            print(f"   👁️🚫 رُفضت بصرياً: {res.get('reason', res)}", flush=True); return False
    except Exception:
        pass
    return True


def _batch_prescreen_thumbnails(candidates: list[dict], tafsir_brief: str, gemini: _GeminiPoolClient | None) -> list[dict]:
    if not candidates or not gemini or not gemini.available():
        return candidates
    batch = [c for c in candidates if c.get("thumb")][:9]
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
        sheet = Image.new("RGB", (cols * 240, math.ceil(len(valid) / cols) * 240), (15, 15, 15)); draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.load_default(size=26)
        except Exception:
            font = ImageFont.load_default()
        for idx, (_, raw_b) in enumerate(valid):
            with Image.open(io.BytesIO(raw_b)) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((240, 240), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 240, (idx // cols) * 240
                sheet.paste(rgb, (x0 + (240 - rgb.width) // 2, y0 + (240 - rgb.height) // 2))
                draw.rectangle([x0 + 5, y0 + 5, x0 + 38, y0 + 36], fill=(0, 0, 0)); draw.text((x0 + 13, y0 + 7), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=76)
        res = gemini.call_json([
            {"text": f"Pre-screen {len(valid)} numbered thumbnails for ({tafsir_brief}). Keep ONLY clearly-visible numbers with NO books/notebooks/text/watermarks, NO people/hands/angels/solar panels/cities/candles/beaches, matching the literal scene. JSON: {{\"approved\": [1, 3]}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ])
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز الصور] قُبل {len(kept)} من {len(valid)} قبل التحميل.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception:
        pass
    return candidates


def _gemini_audio_is_pure_sfx(audio_path: Path, sfx_profile: str, visual_brief: str, gemini: _GeminiPoolClient | None) -> bool:
    if not gemini or not gemini.available():
        return False
    tmp_mp3 = audio_path.with_suffix(".gchk.mp3")
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], 20)
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
            return False
        res = gemini.call_json([
            {"text": f"Listen to this audio clip intended ONLY as authentic nature SFX '{sfx_profile}' for visual: {visual_brief[:140]}.\nSTRICT:\n- has_music: true if ANY music, instrument, melody, singing, chime, bell, drum.\n- has_speech: true if ANY voice/speech.\n- is_artificial_or_ai: true if synthesized, AI-generated, trailer boom, sci-fi synth pad, drone, or studio artificial sound instead of real outdoor field recording.\n- has_birds, has_water, has_fire: true if heard.\n- matches_scene: true ONLY if real field recording strictly matching '{sfx_profile}' (water_spring=gentle spring/stream NOT loud waterfall/ocean).\nJSON: {{\"has_music\": true, \"has_speech\": false, \"is_artificial_or_ai\": true, \"has_birds\": false, \"has_water\": false, \"has_fire\": false, \"matches_scene\": false, \"heard\": \"short\"}}"},
            {"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")}},
        ])
        if not isinstance(res, dict) or res.get("has_music") is not False or res.get("has_speech") is not False or res.get("is_artificial_or_ai") is not False or res.get("matches_scene") is not True:
            print(f"   🚫🎵 رُفض صوت ({sfx_profile}): {res.get('heard', res) if isinstance(res, dict) else 'invalid'}", flush=True); return False
        if (sfx_profile != "birds" and res.get("has_birds") is not False) or (sfx_profile in ("hellfire", "volcano", "earthquake", "thunder", "wind") and res.get("has_water") is not False) or (sfx_profile in ("flood", "rain", "water_spring", "waterfall") and res.get("has_fire") is not False):
            print(f"   🚫🔊 رُفض صوت متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True); return False
        print(f"   ✅🔊 صوت طبيعي نقي مطابق ({sfx_profile}): {res.get('heard', '')}", flush=True); return True
    except Exception:
        return False
    finally:
        tmp_mp3.unlink(missing_ok=True)


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=15)
        if r.status_code == 200 and r.json().get("code") == 200:
            d = r.json()["data"]; nm = SURAH_FB.get(surah) or str(d.get("name") or "").replace("سُورَةُ ", "").strip() or str(surah)
            return f"سُورَةُ {nm}", int(d.get("numberOfAyahs") or 286)
    except Exception:
        pass
    return f"سُورَةُ {SURAH_FB.get(surah, surah)}", 286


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


def _download_ayah_audio_for_reciter(surah: int, ayah: int, rec_cfg: dict, out_mp3: Path) -> bool:
    for folder in rec_cfg.get("folders", []):
        if _dl_file(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", out_mp3, 25):
            return True
    if q_id := rec_cfg.get("quran_com_id"):
        try:
            r = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=15)
            files = (r.json().get("audio_files") or []) if r.status_code == 200 else []
            if files and _dl_file(files[0]["url"] if files[0]["url"].startswith("http") else "https://verses.quran.com/" + files[0]["url"].lstrip("/"), out_mp3, 25):
                return True
        except Exception:
            pass
    if aq := rec_cfg.get("alquran_cloud"):
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq}", timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (u := (r.json().get("data") or {}).get("audio")) and _dl_file(u, out_mp3, 25):
                return True
        except Exception:
            pass
    return False


def _render_pango(text: str, font_desc: str, wrap_w: int, max_w: int, out_png: Path, margin: int = 24) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"):
        return False
    _run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_w}", f"--margin={margin}", f"--text={text}", f"--output={out_png}"], 18)
    if not out_png.exists() or out_png.stat().st_size < 150:
        return False
    im = Image.open(out_png).convert("RGBA")
    if bbox := im.getbbox():
        im = im.crop(bbox)
    if im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * (max_w / float(im.width))))), Image.Resampling.LANCZOS)
    if im.height > 440:
        im = im.resize((max(1, int(im.width * (440.0 / float(im.height)))), 440), Image.Resampling.LANCZOS)
    im.save(out_png, "PNG"); return True


def _build_brand_logo_png(brand_mode: str, out_png: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        mask_p = out_png.with_suffix(".mask.png")
        if not _render_pango(CHANNEL_NAME_AR if brand_mode == "malak" else HAWQALA_TEXT_AR, f"Amiri Bold {22 if brand_mode == 'malak' else 19}", 360, 260 if brand_mode == "malak" else 340, mask_p, 18):
            return False
        m = Image.open(mask_p).convert("RGBA"); tw, th = m.size; icon_sz, pad = 26, 10; w, h = tw + icon_sz + pad * 3, max(th, icon_sz) + pad * 2
        am = Image.new("L", (w, h), 0); am.paste(m.split()[3], (pad, (h - th) // 2))
        ia = Image.new("L", (w, h), 0); sd = ImageDraw.Draw(ia); cx, cy = w - pad - icon_sz // 2, h // 2
        if brand_mode == "malak":
            r = icon_sz * 0.34; rr = r * 1.414
            sd.polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)], outline=255, width=2)
            sd.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], outline=255, width=2); sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1; sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255); sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)
        comb = Image.fromarray(np.maximum(np.asarray(am), np.asarray(ia)), mode="L")
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sh.putalpha(comb.filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.88)))
        ga = np.zeros((h, w, 4), dtype=np.uint8); yg = np.linspace(0.0, 1.0, h)[:, None]
        ga[:, :, 0], ga[:, :, 1], ga[:, :, 2], ga[:, :, 3] = 255, (240 - 42 * yg).astype(np.uint8), (175 - 88 * yg).astype(np.uint8), (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)
        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0)); badge.paste(sh, (1, 2)); badge = Image.alpha_composite(badge, Image.fromarray(ga, "RGBA"))
        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); canvas.paste(badge, (24, 28), badge); canvas.save(out_png, "PNG"); mask_p.unlink(missing_ok=True)
        return out_png.exists()
    except Exception:
        return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(f"{surah_name} • القارئ {reciter_name}", "Amiri Bold 21", 580, 620, mp, 22):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, 112
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    r, g, b, a = m.split(); canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _split_long_ayah_visuals(raw_text: str, ayah_num: int, st: float, en: float) -> list[dict]:
    ar = _ar_digits(ayah_num)
    if len(raw_text) <= 155:
        return [{"text": f"﴿ {raw_text} ﴾ ({ar})", "start": st, "end": en}]
    words = raw_text.split(); pc = max(1, math.ceil(len(words) / (2 if len(raw_text) <= 290 else 3)))
    chunks = [" ".join(words[i:i + pc]) for i in range(0, len(words), pc)]
    tc, td, out, cur = max(1, sum(len(c) for c in chunks)), max(0.5, en - st), [], st
    for i, ch in enumerate(chunks):
        cd = td * (len(ch) / tc) if i < len(chunks) - 1 else max(0.2, en - cur)
        out.append({"text": f"﴿ {ch}" if i == 0 else (f"{ch} ﴾ ({ar})" if i == len(chunks) - 1 else ch), "start": cur, "end": min(en, cur + cd)}); cur += cd
    return out


def _render_ayah_subtitle_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(text, f"Amiri Bold {29 if len(text) <= 75 else (26 if len(text) <= 130 else 23)}", 540, 600, mp, 28):
        return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle((max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18), radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    canvas.paste(m, (tx, ty), m); canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _classify_ayah_theme(txt: str, default_theme: str = "hellfire") -> str:
    norm = _norm_ar(txt)
    scores = {th: sc for th, cfg in AYAH_SCENE_PROFILES.items() if (sc := sum(3 if len(_norm_ar(t)) >= 4 else 1 for t in cfg["triggers"] if _norm_ar(t) in norm)) > 0}
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _extract_quranic_visual_hints(raw_text: str) -> str:
    norm = _norm_ar(raw_text)
    return " | ".join([desc for keys, desc in QURAN_CONCEPT_LEXICON if any(_norm_ar(k) in norm for k in keys)][:3])


def _choose_reciter_via_gemini(passage: dict, previews: list[str], gemini: _GeminiPoolClient | None, fallback: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        return "dussary" if cat in ("hellfire", "earthquake", "thunder", "cosmos") else (random.choice(["abdulbasit", "sudais"]) if cat == "paradise" else random.choice(["qatami", "muaiqly"]))
    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items())
    res = gemini.call_json([{"text": f"أنت خبير قرآن. اختر أنسب قارئ لطبقة صوت هذه الآيات (سورة {SURAH_FB.get(passage['surah'], passage['surah'])}):\n{rec_desc}\n\n" + "\n".join(previews[:4]) + '\nJSON: {"reciter": "dussary|abdulbasit|sudais|qatami|muaiqly", "reason": "مختصر"}'}])
    if isinstance(res, dict) and res.get("reciter") in RECITERS:
        print(f"   🤖 [Gemini القارئ] اختار {RECITERS[res['reciter']]['name_ar']} ({res.get('reason', '')})", flush=True); return res["reciter"]
    return fallback


def _is_sharia_safe_prompt(prompt_en: str, allow_torment: bool) -> bool:
    cleaned = re.sub(r"\b(no|zero|without|never)\s+[a-zA-Z0-9_\-\s]{2,28}", "", (prompt_en or "").lower())
    if any(b in cleaned for b in ("allah", "god face", "angel", "wings", "gabriel", "prophet", "messenger", "muhammad", "companion", "musa face", "ibrahim face", "isa face", "bikini", "nude", "book", "notebook", "diary")):
        return False
    return allow_torment or not any(hw in cleaned for hw in ("naked", "sexy", "girlfriend", "boyfriend"))


def _register_gemini_catalog_item(item: dict):
    data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                data = d
        except Exception:
            pass
    if all(it.get("tag") != item["tag"] for it in data["items"]):
        data["items"].append(item); GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if bank_manifest is not None:
            try:
                bank_manifest.build_manifest()
            except Exception:
                pass


def _meta_audio_ok(blob: str, prof: dict) -> bool:
    low = (blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())):
        return False
    req = prof.get("sfx_required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _fetch_sfx_sample(sfx_profile: str, visual_brief: str, work_dir: Path, cache: dict[str, Path | None], gemini: _GeminiPoolClient | None) -> Path | None:
    if not sfx_profile or sfx_profile == "none" or sfx_profile not in AYAH_SCENE_PROFILES:
        return None
    if sfx_profile in cache:
        return cache[sfx_profile]
    prof = AYAH_SCENE_PROFILES[sfx_profile]; paf = prof.get("sfx_post_af", "anull")
    if (fs := (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()) and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "fields": "id,name,previews,tags,description", "page_size": 25, "token": fs}, timeout=15)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if _meta_audio_ok(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof) and (pv := (s.get("previews") or {}).get("preview-hq-mp3", "")):
                        rm, cw = work_dir / f"fs_{sfx_profile}_{s['id']}.mp3", work_dir / f"sfx_{sfx_profile}.wav"
                        if _dl_file(pv, rm, 20, 25000) and _get_dur(rm) >= 3.5 and _passes_spectral_audit(rm, prof) and _gemini_audio_is_pure_sfx(rm, sfx_profile, visual_brief, gemini):
                            _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(rm), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 30)
                            rm.unlink(missing_ok=True)
                            if cw.exists() and cw.stat().st_size > 20000:
                                cache[sfx_profile] = cw; return cw
                        rm.unlink(missing_ok=True)
            except Exception:
                continue
    cands = []
    for cat in prof.get("wiki_cats", []):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=15)
            for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                if _meta_audio_ok(f"{pg.get('title', '')} {cats_t}", prof) and str(ii.get("mime") or "").startswith("audio/") and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                    cands.append(ii["url"])
        except Exception:
            pass
    random.shuffle(cands)
    for idx, url in enumerate(cands[:5]):
        ra, cw = work_dir / f"wk_{sfx_profile}_{idx}", work_dir / f"sfx_{sfx_profile}.wav"
        try:
            if _dl_file(url, ra, 25, 25000) and _get_dur(ra) >= 4.0 and _passes_spectral_audit(ra, prof) and _gemini_audio_is_pure_sfx(ra, sfx_profile, visual_brief, gemini):
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ra), "-af", f"{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11", str(cw)], 35)
                ra.unlink(missing_ok=True)
                if cw.exists() and cw.stat().st_size > 20000:
                    cache[sfx_profile] = cw; return cw
        except Exception:
            pass
        ra.unlink(missing_ok=True)
    cache[sfx_profile] = None; return None


def _store_clip_in_bank(clip_p: Path, tag: str, scope: str, sfx_profile: str, visual_brief: str, source: str, stock_id: str, used_fids: set[str], bank_state: dict, work_dir: Path, sfx_cache: dict, gemini: _GeminiPoolClient | None, custom_item: dict | None = None):
    if telegram_bank is None or not clip_p.exists() or clip_p.stat().st_size < 15000:
        return
    upload_p, tmp_av, sfx_ok = clip_p, work_dir / f"av_{tag}_{random.randint(100,999)}.mp4", False
    try:
        if custom_item:
            _register_gemini_catalog_item(custom_item)
        if sfx_profile and sfx_profile != "none":
            if smp := _fetch_sfx_sample(sfx_profile, visual_brief, work_dir, sfx_cache, gemini):
                cdur = _get_dur(clip_p)
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(clip_p), "-stream_loop", "-1", "-i", str(smp), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"afade=t=in:st=0:d=0.25:curve=hsin,afade=t=out:st={max(0.0, cdur - 0.55):.3f}:d=0.55:curve=hsin", "-t", f"{cdur:.3f}", "-movflags", "+faststart", str(tmp_av)], 45)
                if tmp_av.exists() and tmp_av.stat().st_size > 20000:
                    upload_p, sfx_ok = tmp_av, True
        before = {e.get("file_id") for e in (bank_state.get("clips", {}).get(tag) or []) if isinstance(e, dict)}
        if telegram_bank.upload_clip_to_bank(upload_p, tag=tag, scope=scope, kind="world", duration=round(_get_dur(upload_p), 1), source=source, save_state=True, replace=False, stock_id=stock_id, audio_profile=sfx_profile or "none"):
            bank_state["clips"] = telegram_bank.load_bank_state().get("clips", {})
            for e in (bank_state["clips"].get(tag) or []):
                if isinstance(e, dict) and e.get("file_id") and e["file_id"] not in before:
                    used_fids.add(e["file_id"])
            print(f"   ☁️💾 خُزّنت بالبنك #{tag} ({source} | {'🔊 طبيعي مفحوص' if sfx_ok else '🔇 صامت نقي'})", flush=True)
    except Exception as e:
        print(f"   ⚠️ تعذر التخزين (#{tag}): {e}", flush=True)
    finally:
        tmp_av.unlink(missing_ok=True)


def _encode_visible_hd(src_mp4: Path, out_mp4: Path) -> bool:
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,setsar=1,format=yuv420p", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], 90)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception:
        return False


def _try_ai_draw_for_ayah(plan: dict, work_dir: Path, ai_ctx: dict, used_fids: set[str], used_hashes: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None) -> tuple[Path, str] | None:
    ds = plan.get("draw_scene")
    if not isinstance(ds, dict) or api_bank_worker is None or not ai_ctx.get("enabled"):
        return None
    if ai_ctx["drawn"] >= ai_ctx["max_draws"] or (time.time() - ai_ctx["t0"]) > 1200 or (not ai_ctx["deapi_key"] and len(ai_ctx["exhausted_tokens"]) >= len(ai_ctx["hf_tokens"])):
        return None
    raw_tag = re.sub(r"[^a-z0-9_]", "_", str(ds.get("tag") or "").lower()).strip("_")
    if len(raw_tag) < 6 or raw_tag.startswith(("asma_", "nabawi_")):
        raw_tag = f"islamic_q_s{plan['surah']}_a{plan['ayah']}"
    if not raw_tag.startswith(("islamic_", "world_")):
        raw_tag = f"islamic_q_{raw_tag}"
    prompt_en, allow_t = str(ds.get("prompt_en") or "").strip(), bool(ds.get("allow_disbelievers_torment", False))
    if len(prompt_en) < 20 or not _is_sharia_safe_prompt(prompt_en, allow_t):
        return None
    hint = plan.get("lexicon_hint", "")
    lit_prompt = f"{prompt_en}. {f'Verified Tafsir/Sunnah physical details: {hint}. ' if hint else ''}Dramatic clear volumetric lighting revealing foreground and background cleanly (never pitch-black darkness), zero books, zero text."
    scope = "shared" if str(ds.get("scope")) == "shared" else "islamic"
    is_wrath = bool(ds.get("is_wrath", AYAH_SCENE_PROFILES[plan["theme"]].get("is_wrath", False)))
    ap = plan["audio_profile"]
    task = {"tag": raw_tag, "scope": scope, "kind": "world", "strict_islamic": (scope == "islamic"), "allow_disbelievers_torment": allow_t, "is_wrath": is_wrath, "prefer_ai": True, "audio_profile": ap, "keywords_ar": str(ds.get("keywords_ar") or plan["theme"]).strip(), "prompt_en": lit_prompt, "motion_prompt_en": str(ds.get("motion_prompt_en") or "").strip(), "requested_for": f"surah_{plan['surah']}_ayah_{plan['ayah']}"}
    raw_mp4, hd_mp4 = work_dir / f"ai_raw_{raw_tag}.mp4", work_dir / f"ai_hd_{raw_tag}.mp4"
    ok, src_used = False, ""
    print(f"   🎨 [الأولوية 1: الرسم المطابق للتفسير] آية {plan['ayah']} ({plan.get('literal_meaning_ar', '')[:36]}) -> #{raw_tag}", flush=True)
    if ai_ctx["deapi_key"]:
        ok, res_msg = api_bank_worker._generate_via_deapi(task, ai_ctx["deapi_key"], raw_mp4)
        if ok:
            src_used = "deapi_ltx25"
        elif any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")):
            ai_ctx["deapi_key"] = ""
    if not ok and len(ai_ctx["exhausted_tokens"]) < len(ai_ctx["hf_tokens"]):
        ok, res_msg = api_bank_worker._generate_via_hf_zerogpu(task, ai_ctx["hf_tokens"], ai_ctx["exhausted_tokens"], ai_ctx["dead_spaces"], raw_mp4)
        if ok:
            src_used = res_msg
    if not ok or not raw_mp4.exists():
        _register_gemini_catalog_item(task); return None
    mot_ok, _ = api_bank_worker._verify_video_motion(raw_mp4, is_overlay=False)
    if not mot_ok or not _encode_visible_hd(raw_mp4, hd_mp4):
        raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); return None
    raw_mp4.unlink(missing_ok=True)
    fdir = work_dir / f"ai_chk_{raw_tag}"; frames = _extract_4_frames_fast(hd_mp4, 0.2, min(4.0, _get_dur(hd_mp4) - 0.3), fdir)
    lit_check = f"{plan['tafsir_brief']} | Required elements: {prompt_en[:280]}"
    bad = _frames_have_burned_text(frames) or (not allow_t and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, lit_check, allow_t, gemini)
    shutil.rmtree(fdir, ignore_errors=True)
    if bad:
        hd_mp4.unlink(missing_ok=True); return None
    ai_ctx["drawn"] += 1; used_hashes.add(_file_md5(hd_mp4))
    _store_clip_in_bank(hd_mp4, raw_tag, scope, ap, plan["tafsir_brief"], src_used or "ai_draw", "", used_fids, bank_state, work_dir, sfx_cache, gemini, custom_item=task)
    return hd_mp4, f"ai:{raw_tag}"


def _compute_subscene_durations(raw_text: str, total_dur: float, subscenes: list[dict]) -> list[float]:
    n = len(subscenes)
    if n <= 1:
        return [total_dur]
    norm_full = _norm_ar(raw_text); full_len = max(1, len(norm_full)); fracs = [0.0]
    for i in range(1, n):
        anc = _norm_ar(str(subscenes[i].get("anchor_phrase") or ""))
        pos = norm_full.find(anc) if anc else -1
        if pos < 0 and len(anc.split()) >= 2:
            pos = norm_full.find(" ".join(anc.split()[:2]))
        f = (pos / full_len) if pos > 0 else (i / n)
        fracs.append(max(fracs[-1] + 0.22, min(1.0 - 0.22 * (n - i), f)))
    fracs.append(1.0)
    return [max(2.4, total_dur * (fracs[i + 1] - fracs[i])) for i in range(n)]


def _plan_scenes_via_gemini(surah: int, surah_name: str, ayah_segments: list[dict], bank_state: dict, gemini: _GeminiPoolClient | None) -> list[list[dict]]:
    avail_tags = set((bank_state.get("clips") or {}).keys())
    manifest_items = telegram_bank._load_manifest_items() if telegram_bank else []
    known_tags = avail_tags | {str(it.get("tag") or "") for it in manifest_items}
    catalog_lines = [f"- {it['tag']}: {it.get('keywords_ar', '')}" for it in manifest_items if str(it.get("tag") or "") in avail_tags and it.get("kind") not in ("overlay", "char_portrait", "char_action")]

    start_ay = ayah_segments[0]["ayah"]
    prev_ctx = []
    for pa in range(max(1, start_ay - 2), start_ay):
        try:
            prev_ctx.append(f"آية {pa}: {_fetch_ayah_exact_quran_text(surah, pa)} | {_fetch_salafi_tafsir(surah, pa)[:260]}")
        except Exception:
            pass

    if gemini and gemini.available():
        ayah_lines = []
        for s in ayah_segments:
            h = _extract_quranic_visual_hints(s["raw_text"])
            tf = _fetch_salafi_tafsir(surah, s["ayah"])
            ayah_lines.append(f"### آية {s['ayah']} ({s['dur']:.1f}ث): {s['raw_text']}\n   التفسير السلفي: {tf or 'اعتمد ظاهر القرآن وتفسير السلف'}" + (f"\n   ضابط السنة والتفسير: {h}" if h else ""))
        valid_ap = "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none"
        valid_th = "hellfire|volcano|thunder|rain|wind|earthquake|flood|water_spring|waterfall|birds|cosmos|stories|paradise"
        prompt = (
            f"أنت عالم تفسير سلفي (على منهج ابن كثير والسعدي والبغوي) ومخرج سينمائي للقرآن ومهندس برومبتات IMAX.\n"
            f"الضوابط الشرعية القطعية:\n"
            f"1) الممنوع نهائياً: لا تجسيد للذات الإلهية، لا ملائكة (لا أجنحة ولا هيئات)، لا أنبياء ولا صحابة ولا مؤمنين ولا أهل جنة ولا أيدي/وجوه بشرية، ولا كتب أو دفاتر أو أوراق أو كتابات، ولا إسرائيليات أو أساطير (مثلاً: نار إبراهيم برداً وسلاماً لا وروداً حمراء! وانشقاق القمر فوق جبل حراء بحيث يُرى الجبل بين الفلقتين! وطريق البحر يبس جاف!).\n"
            f"2) الاستثناء الوحيد للتجسيد: الكفار المعذبون في النار وهلاك فرعون وقارون ويأجوج ومأجوج بأبشع صورة منفرة مع ستر العورة، وتعيين allow_disbelievers_torment=true.\n"
            f"3) الفهم الحرفي 100%: استنبط الحدث المادي الحرفي من التفسير المرفق لكل آية في literal_meaning_ar قبل كتابة prompt_en واضح بإضاءة كاشفة للتفاصيل (لا ظلام أسود أعمى!).\n"
            f"4) الصوت الطبيعي الحقيقي: حدد audio_profile بدقة للمشهد البصري من ({valid_ap})، واختر 'none' إذا كان المشهد صامتاً (سماء/قمر/نجوم/صحراء ساكنة). لا ماء لنار ولا شلال لنبع صغير!\n"
            f"5) للآيات >= 8.5ث التي بها تحوّل بصري قسّمها إلى 2 subscenes مع anchor_phrase (أول 3 كلمات عربية).\n\n"
            f"سياق ما قبل المقطع:\n" + ("\n".join(prev_ctx) or "(بداية المقطع)") + "\n\n"
            f"لكل آية في {surah_name} أرجع JSON List:\n"
            f'[{{"ayah": {start_ay}, "subscenes": [{{"anchor_phrase": "أول 3 كلمات", "literal_meaning_ar": "المعنى المادي الحرفي", "theme": "{valid_th}", "audio_profile": "{valid_ap}", "bank_tags": [], "stock_tag": "islamic_...", "tafsir_brief": "English literal visual elements", "stock_queries": ["2 words", "2 words"], "forbidden_words": [], "draw_scene": {{"tag": "islamic_q_s{surah}_a{start_ay}", "scope": "islamic|shared", "keywords_ar": "كلمات", "prompt_en": "Photorealistic literal IMAX 9:16 scene...", "motion_prompt_en": "...", "allow_disbelievers_torment": false, "is_wrath": true}}}}]}}]\n\n'
            f"وسوم المخزن ({len(known_tags)}):\n" + ("\n".join(catalog_lines[:120]) or "(فارغ)") + "\n\nالآيات والتفاسير:\n" + "\n".join(ayah_lines)
        )
        res = gemini.call_json([{"text": prompt}])
        if isinstance(res, list) and len(res) >= len(ayah_segments):
            by_ay = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            all_plans = []
            for seg in ayah_segments:
                it = by_ay.get(seg["ayah"], {})
                raw_subs = ([sb for sb in (it.get("subscenes") or []) if isinstance(sb, dict)] or [it])[:2 if seg["dur"] >= 8.5 else 1]
                durs = _compute_subscene_durations(seg["raw_text"], seg["dur"], raw_subs)
                hint = _extract_quranic_visual_hints(seg["raw_text"])
                sub_plans = []
                for sb, sd in zip(raw_subs, durs):
                    th = sb.get("theme") if sb.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                    ap = str(sb.get("audio_profile") or "").strip().lower()
                    if ap not in AYAH_SCENE_PROFILES and ap != "none":
                        ap = AYAH_SCENE_PROFILES[th].get("default_sfx", "none")
                    st_tag = re.sub(r"[^a-z0-9_]", "_", str(sb.get("stock_tag") or "").lower()).strip("_")
                    if len(st_tag) < 5:
                        st_tag = AYAH_SCENE_PROFILES[th]["bank_tags"][0]
                    sub_plans.append({"surah": surah, "ayah": seg["ayah"], "theme": th, "audio_profile": ap, "dur": sd, "lexicon_hint": hint, "literal_meaning_ar": str(sb.get("literal_meaning_ar") or "")[:140], "anchor_phrase": str(sb.get("anchor_phrase") or "")[:60], "bank_tags": [t for t in (sb.get("bank_tags") or []) if t in avail_tags], "stock_tag": st_tag, "tafsir_brief": str(sb.get("tafsir_brief") or f"Literal well-lit {th} scene")[:260], "stock_queries": [str(q).strip() for q in (sb.get("stock_queries") or []) if str(q).strip()] or AYAH_SCENE_PROFILES[th]["stock_queries"], "forbidden_words": {str(w).strip().lower() for w in (sb.get("forbidden_words") or []) if str(w).strip()}, "draw_scene": sb.get("draw_scene"), "gemini_planned_bank": True})
                all_plans.append(sub_plans)
            print("   🤖 [Gemini التفسير والمخرج] تم استنباط المشاهد حرفياً من تفسير ابن كثير والسعدي.", flush=True)
            return all_plans

    return [[{"surah": surah, "ayah": s["ayah"], "theme": s["theme"], "audio_profile": AYAH_SCENE_PROFILES[s["theme"]].get("default_sfx", "none"), "dur": s["dur"], "lexicon_hint": _extract_quranic_visual_hints(s["raw_text"]), "literal_meaning_ar": "", "anchor_phrase": "", "bank_tags": [t for t in AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"] if t in avail_tags], "stock_tag": AYAH_SCENE_PROFILES[s["theme"]]["bank_tags"][0], "tafsir_brief": f"Dramatic well-lit {s['theme']} scene", "stock_queries": AYAH_SCENE_PROFILES[s["theme"]]["stock_queries"], "forbidden_words": set(), "draw_scene": None, "gemini_planned_bank": False}] for s in ayah_segments]


def _download_clean_stock_clip(url: str, out_mp4: Path, theme: str, tafsir_brief: str, gemini: _GeminiPoolClient | None, target_dur: float = 7.0, used_hashes: set[str] | None = None, bank_md5s: set[str] | None = None) -> bool:
    tmp_dl, fdir = out_mp4.with_suffix(".rawdl"), out_mp4.parent / f"insp_{out_mp4.stem}"
    is_wrath = bool(AYAH_SCENE_PROFILES.get(theme, {}).get("is_wrath", True))
    try:
        if not _dl_file(url, tmp_dl, 40, 70000):
            return False
        raw_hash = _file_md5(tmp_dl)
        if (used_hashes and raw_hash in used_hashes) or (bank_md5s and raw_hash in bank_md5s):
            return False
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=12).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720:
            return False
        ss = 0.8 if dur >= (target_dur + 1.4) else (0.3 if dur >= (target_dur + 0.5) else 0.0)
        gd = min(target_dur, max(3.8, dur - ss - (0.3 if dur - ss > 4.5 else 0.0)))
        frames = _extract_4_frames_fast(tmp_dl, ss, gd, fdir)
        if len(frames) < 2 or not _frames_pass_motion_and_visibility(frames, is_wrath) or _frames_have_human_or_face(frames) or _frames_have_burned_text(frames) or not _gemini_vision_inspect_frames(frames, tafsir_brief, False, gemini):
            return False
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{gd:.2f}", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4)], 55)
        if out_mp4.exists() and out_mp4.stat().st_size >= 30000:
            if used_hashes is not None:
                used_hashes.add(raw_hash)
            if bank_md5s is not None:
                bank_md5s.add(raw_hash)
            return True
    except Exception:
        pass
    finally:
        tmp_dl.unlink(missing_ok=True); shutil.rmtree(fdir, ignore_errors=True)
    out_mp4.unlink(missing_ok=True); return False


def _fetch_unique_clips_for_ayah(plan: dict, needed: int, work_dir: Path, used_urls: set[str], used_stock_ids: set[str], used_bank_fids: set[str], used_hashes: set[str], bank_md5s: set[str], bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, use_bank: bool = True, allow_ai: bool = True, target_clip_dur: float = 7.0) -> list[tuple[Path, str]]:
    theme, prof, tafsir_brief, extra_forb = plan["theme"], AYAH_SCENE_PROFILES[plan["theme"]], plan["tafsir_brief"], plan["forbidden_words"]
    found, bank_clips, t_start, dl_tries = [], bank_state.get("clips", {}), time.time(), 0

    if allow_ai and len(found) < needed:
        if drawn := _try_ai_draw_for_ayah(plan, work_dir, ai_ctx, used_bank_fids, used_hashes, bank_state, sfx_cache, gemini):
            found.append(drawn)

    if use_bank and telegram_bank and bank_clips and len(found) < needed:
        cand_tags = list(dict.fromkeys(plan.get("bank_tags") or []))
        if not cand_tags and not plan.get("gemini_planned_bank"):
            cand_tags = list(prof["bank_tags"])
        for tg in cand_tags:
            if len(found) >= needed or tg not in bank_clips:
                continue
            entries = bank_clips[tg] if isinstance(bank_clips[tg], list) else [bank_clips[tg]]
            fresh = [e["file_id"] for e in entries if e.get("file_id") and e["file_id"] not in used_bank_fids]
            if not fresh:
                continue
            random.shuffle(fresh); used_bank_fids.add(fresh[0])
            out_p = work_dir / f"bk_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
            if telegram_bank.download_file_id(fresh[0], out_p) and out_p.exists() and out_p.stat().st_size > 15000:
                if (h := _file_md5(out_p)) in used_hashes:
                    out_p.unlink(missing_ok=True); continue
                allow_h = (tg in TORMENT_BANK_TAGS) or ("hellfire" in tg) or ("yajuj" in tg)
                idir = work_dir / f"bki_{out_p.stem}"; frames = _extract_4_frames_fast(out_p, 0.2, min(4.0, _get_dur(out_p) - 0.3), idir)
                bad = _frames_have_burned_text(frames) or (not allow_h and _frames_have_human_or_face(frames)) or not _gemini_vision_inspect_frames(frames, tafsir_brief, allow_h, gemini)
                shutil.rmtree(idir, ignore_errors=True)
                if bad:
                    out_p.unlink(missing_ok=True); continue
                used_hashes.add(h); found.append((out_p, f"bank:{tg}"))
                print(f"   🎞️ [آية {plan['ayah']} | {theme}] من المخزن (مفحوصة للتفسير): #{tg}", flush=True)

    queries = list(dict.fromkeys((plan.get("stock_queries") or []) + prof["stock_queries"]))[:4]
    store_tag = plan.get("stock_tag") or prof["bank_tags"][0]; store_scope = "shared" if store_tag.startswith("world_") else "islamic"
    ap = plan.get("audio_profile") or prof.get("default_sfx", "none")

    if (px_k := (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()) and len(found) < needed:
        for orient in ("portrait", None):
            for page in (1, 2):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 10 or (time.time() - t_start) > 85:
                        break
                    try:
                        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": px_k}, params={"query": q, "per_page": 15, "page": page} | ({"orientation": orient} if orient else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        cands = []
                        for v in r.json().get("videos", []):
                            vk = f"pexels:{v.get('id')}"
                            if vk in used_stock_ids or float(v.get("duration") or 0) < 4.0 or not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forb, False):
                                continue
                            fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: (0 if int(x.get("height") or 0) >= int(x.get("width") or 0) else 1, abs(int(x.get("height") or 0) - 1280)))
                            if fs and (u := fs[0].get("link")) and u not in used_urls:
                                pics = v.get("video_pictures") or []
                                cands.append({"vk": vk, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or "", "id": v.get("id", 0)})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 10:
                                break
                            dl_tries += 1; out_p = work_dir / f"pxl_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pexels (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pexels_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue

    if (pb_k := (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()) and len(found) < needed:
        for page in (1, 2):
            for cat in (["nature", None] if prof.get("allow_uncategorized_pixabay") else ["nature"]):
                for q in queries:
                    if len(found) >= needed or dl_tries >= 12 or (time.time() - t_start) > 95:
                        break
                    try:
                        r = requests.get("https://pixabay.com/api/videos/", params={"key": pb_k, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 20, "page": page, "min_width": 720, "min_height": 720} | ({"category": cat} if cat else {}), timeout=15)
                        if r.status_code != 200:
                            continue
                        hits = sorted(r.json().get("hits", []), key=lambda h: (1 if int(h.get("videos", {}).get("medium", {}).get("height", 0)) > int(h.get("videos", {}).get("medium", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
                        cands = []
                        for hit in hits:
                            hk, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                            if hk in used_stock_ids or dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(str(hit.get("tags") or ""), theme, extra_forb, True):
                                continue
                            vs = hit.get("videos", {}); med, lrg = vs.get("medium") or {}, vs.get("large") or {}
                            cv = med if max(int(med.get("width") or 0), int(med.get("height") or 0)) >= 720 and med.get("url") else lrg
                            if (u := cv.get("url")) and u not in used_urls:
                                cands.append({"vk": hk, "url": u, "thumb": cv.get("thumbnail") or (vs.get("tiny") or {}).get("thumbnail") or "", "id": hit["id"]})
                        for c in _batch_prescreen_thumbnails(cands, tafsir_brief, gemini):
                            if len(found) >= needed or dl_tries >= 12:
                                break
                            dl_tries += 1; out_p = work_dir / f"px_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                            if _download_clean_stock_clip(c["url"], out_p, theme, tafsir_brief, gemini, target_clip_dur, used_hashes, bank_md5s):
                                used_urls.add(c["url"]); used_stock_ids.add(c["vk"]); found.append((out_p, c["vk"]))
                                print(f"   🎥 [آية {plan['ayah']} | {theme}] شريحة Pixabay (p{page})", flush=True)
                                _store_clip_in_bank(out_p, store_tag, store_scope, ap, tafsir_brief, "stock:pixabay_hd", c["vk"], used_bank_fids, bank_state, work_dir, sfx_cache, gemini)
                    except Exception:
                        continue
    return found


def _build_timeline_sfx(timeline: list[dict], total_dur: float, work_dir: Path, cache: dict, gemini: _GeminiPoolClient | None, tag: str) -> Path | None:
    wavs, any_real, cur = [], False, 0.0
    for i, ts in enumerate(timeline):
        dur = max(0.3, (total_dur - cur) if i == len(timeline) - 1 else ts["dur"]); cur += dur
        sfx_p = ts.get("audio_profile") or "none"
        smp = _fetch_sfx_sample(sfx_p, ts.get("brief", ""), work_dir, cache, gemini) if sfx_p != "none" else None
        out = work_dir / f"{tag}_sfx_{i}.wav"
        if smp and smp.exists():
            any_real = True; _run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(smp), "-t", f"{dur:.3f}", "-af", f"afade=t=in:st=0:d=0.30:curve=hsin,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35:curve=hsin", str(out)], 30)
        else:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(out)], 20)
        wavs.append(out)
    if not any_real:
        return None
    full = work_dir / f"{tag}_full_sfx.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for p in wavs for a in ("-i", str(p))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(full)], 60)
    return full if (full.exists() and _measure_band_db(full, "anull") > -58.0) else None


def _pick_passage(args, state: dict, slot_key: str, excl_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {"id": f"custom_{args.surah}_{args.start_ayah}", "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire", "surah": int(args.surah), "start": int(args.start_ayah), "max_end": int(args.start_ayah) + 25}
    excl = (excl_ids or set()) | {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    pool = ([p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES) or QURAN_PASSAGES
    fresh = [p for p in pool if p["id"] not in set(state.get(slot_key, [])) and p["id"] not in excl]
    if not fresh:
        pids = {p["id"] for p in pool}; state[slot_key] = [pid for pid in state[slot_key] if pid not in pids]
        fresh = [p for p in pool if p["id"] not in (excl_ids or set())] or pool
    ch = random.choice(fresh)
    if ch["id"] not in state[slot_key]:
        state[slot_key].append(ch["id"])
    return ch


def _prepare_ayahs(surah: int, start_ay: int, max_end: int, rec_k: str, target_dur: float, work_dir: Path, def_th: str, strict_rec: bool, tag: str) -> tuple[list[dict], str]:
    _, total_ay = _fetch_surah_info(surah)
    rcfg, urec, segs, cur_t, min_acc, max_cap = RECITERS[rec_k], rec_k, [], 0.0, max(36.0, target_dur * 0.65), max(target_dur + 20.0, 82.0)
    for ay in range(start_ay, min(total_ay, max(max_end, start_ay + 25)) + 1):
        mp3, wc, ws = work_dir / f"{tag}_{surah}_{ay}.mp3", work_dir / f"{tag}_{surah}_{ay}.wav", work_dir / f"{tag}_{surah}_{ay}_s.wav"
        ok = _download_ayah_audio_for_reciter(surah, ay, rcfg, mp3)
        if not ok and not segs and not strict_rec:
            for fb in RECITER_ROTATION_ORDER:
                if fb != urec and _download_ayah_audio_for_reciter(surah, ay, RECITERS[fb], mp3):
                    urec, rcfg, ok = fb, RECITERS[fb], True; break
        if not ok:
            if segs:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {urec} للآية {surah}:{ay}")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", "silenceremove=start_periods=1:start_silence=0.06:start_threshold=-56dB,areverse,silenceremove=start_periods=1:start_silence=0.45:start_threshold=-58dB,areverse,aresample=44100", str(wc)], 60)
        dur = _get_dur(wc)
        if segs and cur_t >= min_acc and ((cur_t + dur) > max_cap or abs(target_dur - cur_t) <= abs(target_dur - (cur_t + dur))):
            wc.unlink(missing_ok=True); mp3.unlink(missing_ok=True); break
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wc), "-af", f"afade=t=in:st=0:d=0.03:curve=hsin,afade=t=out:st={max(0.0, dur - 0.12):.3f}:d=0.12:curve=hsin", str(ws)], 30)
        wc.unlink(missing_ok=True); ws.rename(wc); dur = _get_dur(wc)
        txt = _fetch_ayah_exact_quran_text(surah, ay)
        segs.append({"ayah": ay, "raw_text": txt, "start": cur_t, "end": cur_t + dur, "dur": dur, "wav": wc, "theme": _classify_ayah_theme(txt, def_th)})
        cur_t += dur; print(f"   📖 [{tag}] الآية {surah}:{ay} ({dur:.1f}ث)", flush=True)
        if cur_t >= target_dur - 4.0 and ay >= max_end:
            break
    return segs, urec


def _send_telegram(video_path: Path, caption: str):
    tok, cid = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not tok or not cid:
        return
    with open(video_path, "rb") as vf:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"}, files={"video": vf}, timeout=150)
    print(f"{'✅ تم إرسال' if (r.status_code == 200 and r.json().get('ok')) else '⚠️ تعذر إرسال'} {video_path.name}", flush=True)


def _assemble_variant(bmode: str, blbl: str, passage: dict, rec_k: str, auto_pick: bool, strict_rec: bool, args, work_dir: Path, out_mp4: Path, bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, u_urls: set, u_ids: set, u_fids: set, u_hashes: set, bank_md5s: set, state: dict, slot_k: str, excl_ids: set) -> dict:
    chosen, segs, final_rec = passage, [], rec_k
    for att in range(3):
        surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); active_rec = rec_k
        if auto_pick:
            prevs = []
            for a_i in range(chosen["start"], min(chosen["start"] + 3, chosen["max_end"] + 1)):
                try:
                    prevs.append(_fetch_ayah_exact_quran_text(surah, a_i))
                except Exception:
                    break
            active_rec = _choose_reciter_via_gemini(chosen, prevs, gemini, rec_k)
        print(f"\n🕌 [{blbl}] {s_name} (من الآية {chosen['start']}) | القارئ: {RECITERS[active_rec]['name_ar']}", flush=True)
        segs, final_rec = _prepare_ayahs(surah, chosen["start"], chosen["max_end"], active_rec, args.target_dur, work_dir, chosen["category"], strict_rec, bmode)
        if args.surah or segs[-1]["end"] >= 36.0 or att == 2:
            break
        chosen = _pick_passage(args, state, slot_k, excl_ids | {chosen["id"]}); _save_daily_state(state)

    surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); end_ay, tail_pad = segs[-1]["ayah"], 1.1
    total_dur = segs[-1]["end"] + tail_pad
    all_sub_plans = _plan_scenes_via_gemini(surah, s_name, segs, bank_state, gemini)
    for sg, sps in zip(segs, all_sub_plans):
        sg["theme"] = sps[0]["theme"]

    rec_wav = work_dir / f"{bmode}_rec.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for s in segs for a in ("-i", str(s["wav"]))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1,apad=pad_dur={tail_pad:.1f}[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(rec_wav)], 60)

    timeline = []
    for s_idx, (sg, sub_list) in enumerate(zip(segs, all_sub_plans)):
        for sub_idx, pl in enumerate(sub_list):
            is_very_last = (s_idx == len(segs) - 1) and (sub_idx == len(sub_list) - 1)
            th, sdur = pl["theme"], pl["dur"] + (tail_pad if is_very_last else 0.0)
            nc = max(1, min(2, math.ceil(sdur / 7.2)))
            gt = min(7.4, max(4.8, (sdur / nc) + 0.5))
            clips = _fetch_unique_clips_for_ayah(pl, nc, work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, True, gt)
            fb_used = th
            if len(clips) < nc:
                for fb in AYAH_SCENE_PROFILES[th].get("fallback_themes", []):
                    if fb != th:
                        got = _fetch_unique_clips_for_ayah({"ayah": pl["ayah"], "theme": fb, "audio_profile": pl["audio_profile"], "bank_tags": [], "stock_tag": AYAH_SCENE_PROFILES[fb]["bank_tags"][0], "gemini_planned_bank": True, "tafsir_brief": pl["tafsir_brief"], "stock_queries": AYAH_SCENE_PROFILES[fb]["stock_queries"], "forbidden_words": pl["forbidden_words"]}, nc - len(clips), work_dir, u_urls, u_ids, u_fids, u_hashes, bank_md5s, bank_state, sfx_cache, gemini, ai_ctx, not args.skip_bank, False, gt)
                        if got:
                            clips.extend(got); fb_used = fb
                        if len(clips) >= nc:
                            break
            if not clips:
                raise RuntimeError(f"تعذر توفير شرائح مطابقة للآية {surah}:{sg['ayah']} وفق الضوابط.")
            for cp, cs in clips:
                eff_th = fb_used if (not str(cs).startswith("ai:") and fb_used != th and len(clips) > 1) else th
                timeline.append({"path": cp, "dur": sdur / len(clips), "theme": eff_th, "audio_profile": pl.get("audio_profile") or AYAH_SCENE_PROFILES[eff_th].get("default_sfx", "none"), "brief": pl["tafsir_brief"], "src": cs})

    sfx_wav = _build_timeline_sfx(timeline, total_dur, work_dir, sfx_cache, gemini, bmode) if args.sfx_vol > 0 else None
    hdr_png, logo_png = work_dir / f"{bmode}_hdr.png", work_dir / f"{bmode}_logo.png"
    has_hdr = _render_header_png(f"{s_name} ({_ar_digits(chosen['start'])}-{_ar_digits(end_ay)})", RECITERS[final_rec]["name_ar"], hdr_png)
    has_logo = _build_brand_logo_png(bmode, logo_png)
    cards = [c for sg in segs for c in _split_long_ayah_visuals(sg["raw_text"], sg["ayah"], sg["start"], sg["end"])]

    inputs, next_i, sfx_i = ["-i", str(rec_wav)], 1, -1
    if sfx_wav and sfx_wav.exists():
        inputs.extend(["-i", str(sfx_wav)]); sfx_i = next_i; next_i += 1
    xf_d = min(0.35, min(t["dur"] for t in timeline) * 0.25) if len(timeline) > 1 else 0.0
    fc, vlbls = [], []
    for ti, ts in enumerate(timeline):
        ini, nd, cd = next_i, ts["dur"] + (0.0 if ti == len(timeline) - 1 else xf_d), _get_dur(ts["path"]); next_i += 1
        sf, iopt = ("", ["-t", f"{nd + 0.15:.3f}"]) if cd >= nd + 0.05 else ((f"setpts={(nd + 0.08) / max(0.5, cd):.4f}*PTS,", []) if nd <= cd * 1.65 else ("", ["-stream_loop", "-1", "-t", f"{nd + 0.15:.3f}"]))
        inputs.extend([*iopt, "-i", str(ts["path"])])
        grade = _G_LIFT if str(ts["src"]).startswith(("ai:", "bank:")) else AYAH_SCENE_PROFILES[ts["theme"]]["grade"]
        fc.append(f"[{ini}:v]{sf}trim=0:{nd:.3f},setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,{grade},fps=24,settb=AVTB,setsar=1,format=yuv420p[v{ti}];")
        vlbls.append(f"v{ti}")
    cur_v = vlbls[0]
    if len(vlbls) > 1:
        off = timeline[0]["dur"]
        for k in range(1, len(vlbls)):
            ol = "rawv" if k == len(vlbls) - 1 else f"xf{k}"
            fc.append(f"[{cur_v}][{vlbls[k]}]xfade=transition=fade:duration={xf_d:.3f}:offset={off:.3f}[{ol}];"); cur_v, off = ol, off + timeline[k]["dur"]
    for ok_f, op, ol in ((has_hdr, hdr_png, "vhdr"), (has_logo, logo_png, "vlog")):
        if ok_f:
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(op)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:shortest=1[{ol}];"); cur_v = ol; next_i += 1
    for ci, cd in enumerate(cards):
        sp = work_dir / f"{bmode}_sub_{ci}.png"
        if _render_ayah_subtitle_png(cd["text"], sp):
            inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sp)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:enable='between(t,{cd['start']:.3f},{cd['end']:.3f})':shortest=1[vs{ci}];"); cur_v = f"vs{ci}"; next_i += 1

    sv = max(0.0, min(0.45, args.sfx_vol))
    fade_a_st = max(0.0, total_dur - 1.25)
    fade_v_st = max(0.0, total_dur - 0.55)
    if sfx_i >= 0 and sv > 0:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];[{sfx_i}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sv:.2f}[sfx];[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    else:
        fc.append(f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.95,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    fc.append(f"[{cur_v}]fade=t=out:st={fade_v_st:.3f}:d=0.55,format=yuv420p[vout]")

    print(f"🎬 [{blbl}] جاري المونتاج ({len(timeline)} مشهد متطابق مع التفسير والتلاوة)...", flush=True)
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", "".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", str(out_mp4)], 360)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    cap = f"📖 {s_name} (الآيات {chosen['start']}–{end_ay})\n🎙️ بصوت القارئ: {RECITERS[final_rec]['name_ar']}\n🏷️ الشعار: {blbl}\n⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline)} مشهد متطابق للتفسير | 📦 {mb:.1f} MB\n{'🔊 مؤثرات طبيعية نقية 10%' if sfx_wav else '🔇 تلاوة صافية خشوعاً'} | 🔥 {' • '.join(dict.fromkeys(s['theme'] for s in segs))}\n\n{_CFG_HASHTAGS}"
    print(f"✅ تم إنتاج [{blbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_telegram(out_mp4, cap)
    return {"date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "variant": bmode, "passage_id": chosen["id"], "surah": surah, "ayahs": f"{chosen['start']}-{end_ay}", "reciter": final_rec, "clips_count": len(timeline), "duration": round(total_dur, 1)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="auto"); p.add_argument("--reciter", default="auto"); p.add_argument("--surah", type=int, default=0); p.add_argument("--start-ayah", type=int, default=0)
    p.add_argument("--target-dur", type=float, default=60.0); p.add_argument("--sfx-vol", type=float, default=0.10); p.add_argument("--skip-bank", action="store_true")
    p.add_argument("--out-prefix", default="daily_quran_reel"); p.add_argument("--out", default=""); args = p.parse_args()

    state, gemini = _load_daily_state(), _GeminiPoolClient()
    deapi_k = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
    hf_toks = api_bank_worker._parse_hf_tokens() if api_bank_worker else []
    ai_ctx = {"enabled": bool(api_bank_worker and (deapi_k or hf_toks)), "deapi_key": deapi_k, "hf_tokens": hf_toks, "exhausted_tokens": set(), "dead_spaces": set(), "drawn": 0, "max_draws": 12, "t0": time.time()}
    print(f"🤖 مفاتيح Gemini: {len(gemini.keys)} | 🎨 الرسم: {'مفعل' if ai_ctx['enabled'] else 'معطل'} (deAPI={bool(deapi_k)}, HF×{len(hf_toks)}) | 🔊 نسبة المؤثرات: {int(args.sfx_vol*100)}%", flush=True)

    auto_rec = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_rec:
        malak_rec = args.reciter
    else:
        ri = int(state.get("reciter_idx", 0)) % len(RECITER_ROTATION_ORDER); malak_rec = RECITER_ROTATION_ORDER[ri]; state["reciter_idx"] = (ri + 1) % len(RECITER_ROTATION_ORDER)
    pm = _pick_passage(args, state, "used_passages")
    ph = _pick_passage(args, state, "used_passages_hawqala", {pm["id"]})
    _save_daily_state(state)

    bank_state, bank_md5s, bank_stock_ids = {"clips": {}}, set(), set()
    if not args.skip_bank and telegram_bank is not None:
        try:
            telegram_bank.sync_from_bot_updates(prune_deleted=True); bank_state = telegram_bank.load_bank_state()
            _, bank_md5s, bank_stock_ids = telegram_bank.get_used_media_fingerprints()
            print(f"📦 بنك تلجرام: {len(bank_state.get('clips', {}))} وسم | {len(bank_md5s)} بصمة مخزنة.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر مزامنة البنك: {e}", flush=True)

    prefix, out_dir, work_dir = (Path(args.out).stem if args.out else args.out_prefix), (Path(args.out).parent if args.out else Path(".")), Path(tempfile.mkdtemp(prefix="quran_daily_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        uu, ui = set(), set(bank_stock_ids)
        uf, uh, sc = set(state.get("used_fids", [])), set(state.get("used_hashes", [])), {}
        h1 = _assemble_variant("malak", CHANNEL_NAME_AR, pm, malak_rec, auto_rec, False, args, work_dir, out_dir / f"{prefix}_malak.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages", set())
        h2 = _assemble_variant("hawqala", f"{HAWQALA_TEXT_AR} 🌖", ph, "muaiqly", False, True, args, work_dir, out_dir / f"{prefix}_hawqala.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, uf, uh, bank_md5s, state, "used_passages_hawqala", {h1["passage_id"]})
        st = _load_daily_state()
        st["history"] = (st["history"] + [h1, h2])[-80:]
        st["used_fids"] = (st.get("used_fids", []) + sorted(uf))[-240:]
        st["used_hashes"] = (st.get("used_hashes", []) + sorted(uh))[-300:]
        _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if api_bank_worker is not None:
            shutil.rmtree(api_bank_worker.WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
```

✅ **اكتمل ملف `scripts/daily_quran_reel.py` بنجاح (نهاية الملف عند `main()`).**  
إذا احتجت أي تعديل أو تجربة لاحقاً أنا جاهز بإذن الله.
