#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» في تلجرام لجميع المشاريع:
- قصص الأطفال (kids)
- قصص الأنبياء (prophets) — طبيعة وآفاق ومجسمات بدون أي تجسيد بشري للأنبياء
- الحديث والفقه ويوميات عدول (hadith_fiqh / adul) — خلفيات ومؤثرات فقط بدون شخصيات متكلمة

يفحص تلقائياً الـ 65 قصة في scripts/kids_story.py + احتياجات المشاريع الأخرى
ويُخرج ملف state/bank_manifest.json مع مقارنة ما هو مخزّن فعلاً في state/telegram_bank.json.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"

# ثوابت المظهر الطبيعي 100% للشخصيات (تُستخدم فقط في لقطات قصص الأطفال)
NATURAL_BOY = (
    "a real-life natural 7-year-old Middle Eastern boy with smooth clean-shaven child face, "
    "neat dark hair, wearing a modest long-sleeved ivory linen tunic shirt and dark full trousers"
)
NATURAL_NOUR = (
    "a real-life natural 6-year-old Middle Eastern girl wearing a neat modest ivory-white hijab headscarf "
    "completely covering all her hair and neck and a modest long-sleeved cream embroidered dress"
)
NATURAL_MAYAR = (
    "a real-life natural 6-year-old Middle Eastern girl with sweet dimples and bright dark eyes, "
    "wearing a neat modest pastel teal-and-ivory hijab headscarf completely covering all her hair and neck "
    "and a modest long-sleeved cream dress"
)

CINEMA_TAIL = (
    "shot on 35mm cinema lens, natural realistic lighting, ultra-smooth 24fps film motion, "
    "vertical 9:16 portrait composition, no cartoon, no 3D toy look, no text, no watermark"
)

# 1) العوالم المشتركة: تخدم الحديث والفقه ويوميات عدول + قصص الأنبياء + قصص الأطفال (بدون أي بشر)
SHARED_WORLDS = [
    {
        "tag": "world_enchanted_forest",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان",
        "prompt_en": f"Lush sunlit magical emerald forest valley with glowing wildflower meadows, gentle wind swaying leaves, golden sunbeams filtering through tall trees, uninhabited nature, {CINEMA_TAIL}",
    },
    {
        "tag": "world_crystal_waterfall",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء",
        "prompt_en": f"Crystal clear mountain waterfall cascading into a turquoise lagoon surrounded by mossy rocks and ferns in golden morning light, slow smooth water motion, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_oasis",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة",
        "prompt_en": f"Peaceful golden desert oasis with tall date palm trees swaying gently beside a sparkling turquoise spring pool under warm morning sunlight, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_sunrise",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق",
        "prompt_en": f"Majestic golden desert dunes and distant rocky mountains at warm sunrise, drifting fine golden sand mist, peaceful atmospheric cinema shot, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_day",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، شاطئ، أمواج، ساحل، قارب، نهار",
        "prompt_en": f"Calm sparkling turquoise ocean shoreline with gentle rolling waves kissing clean golden sand under bright sunlit clouds, soothing natural motion, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_night",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس",
        "prompt_en": f"Serene moonlit ocean at night with shimmering silver reflections and subtle bioluminescent turquoise ripples under a starry sky, calm cinematic shot, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_starry_aurora",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر",
        "prompt_en": f"Clear deep twilight night sky filled with twinkling stars, glowing silver crescent moon and subtle emerald-gold aurora mist over silent hills, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_mosque_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام",
        "prompt_en": f"Serene historic Islamic stone courtyard archways and clean marble floor bathed in warm golden morning sunbeams, gentle breeze, tranquil spiritual atmosphere, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_lantern_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، إيثار، استئذان، عائلة، عدول",
        "prompt_en": f"Cozy traditional Middle Eastern stone courtyard veranda at dusk with warm glowing brass lanterns and blooming white jasmine vines swaying gently, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_fruit_orchard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، صدقة، عطاء، رزق",
        "prompt_en": f"Vibrant sunlit paradise orchard with lush grapevines, ripe fruit trees and a clear stone stream shimmering in golden afternoon rays, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_golden_wheat",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "قمح، سنابل، مزرعة، أرض، حصاد، خير، بركة",
        "prompt_en": f"Rolling golden wheat fields swaying smoothly like waves in a warm sunset breeze beside olive trees, tranquil rural cinema vista, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_rainy_mist",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مطر، سحاب، غيث، رحمة، صبر، فرج، غار",
        "prompt_en": f"Soft gentle raindrops falling over lush green leaves and misty emerald mountain cliffs with soft diffused sunlight breaking through clouds, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_mountain_cave",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "كهف، غار، صخرة، جبل، ثبات، حماية",
        "prompt_en": f"Sunlight streaming through golden morning mist into an ancient rocky mountain cave entrance framed by glowing green ivy vines, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_calm_river",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نهر، نيل، ضفاف، قصب، ماء، هدوء، لوتس",
        "prompt_en": f"Calm wide shimmering blue river lined with lush green reeds and floating water lilies gliding gently in warm morning light, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_volcano_canyon",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بركان، نار، صخور، قوة، عبرة، وادي، جبال",
        "prompt_en": f"Dramatic distant glowing volcanic mountain ridge at twilight with slow rising warm embers and misty red-gold clouds over dark basalt cliffs, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "world_library_sunlit",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "علم، كتاب، صدق، حكمة، فقه، تعلم، تلاوة",
        "prompt_en": f"Warm sunlit traditional wooden study table with an open leather-bound book pages fluttering softly in a gentle window breeze overlooking a blooming garden, no people, {CINEMA_TAIL}",
    },
]

# 2) طبقات المؤثرات على خلفية سوداء تماماً (تُدمج فوق أي خلفية بفلتر screen فتبدو شفافة!)
SHARED_FX_OVERLAYS = [
    {
        "tag": "fx_butterflies_glass",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "فراشات، أجنحة زجاجية، غبار طلع، سحر، جمال، أزهار",
        "prompt_en": "Luminous translucent glass-winged butterflies fluttering gracefully across the frame trailing sparkling golden pollen dust and tiny glowing light motes, isolated on a pure solid pitch black background, high contrast overlay VFX, 24fps",
    },
    {
        "tag": "fx_golden_fireflies",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "يراعات، نور، ذهب، ليل، غابة، سكينة",
        "prompt_en": "Soft glowing warm golden fireflies and shimmering fairy dust particles drifting slowly upward in gentle swirling arcs, isolated on a pure solid pitch black background, cinema overlay VFX, 24fps",
    },
    {
        "tag": "fx_flower_petals",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "بتلات، ورد، أزهار، ربيع، فرح، بركة",
        "prompt_en": "Delicate luminous ivory and pastel pink flower petals floating gently downward through soft warm light beams, isolated on a pure solid pitch black background, cinema overlay VFX, 24fps",
    },
    {
        "tag": "fx_sunbeams_dust",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "أشعة، شمس، نور، فجر، هدوء، مسجد، تلاوة",
        "prompt_en": "Volumetric golden sunlight rays slanting diagonally with tiny sparkling floating dust motes drifting slowly in air, isolated on a pure solid pitch black background, cinema overlay VFX, 24fps",
    },
    {
        "tag": "fx_stardust_shimmer",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "نجوم، لمعان، سماء، ليل، دعاء",
        "prompt_en": "Twinkling delicate silver and gold stardust sparkles slowly drifting across the frame, isolated on a pure solid pitch black background, cinema overlay VFX, 24fps",
    },
    {
        "tag": "fx_soft_mist",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "ضباب، غيم، سحاب، صباح، جبال",
        "prompt_en": "Smooth wispy translucent morning mist and silver clouds drifting horizontally across the lower frame, isolated on a pure solid pitch black background, cinema overlay VFX, 24fps",
    },
]

# 3) لقطات خاصة بقصص الأنبياء (بلا أي بشر أو أنبياء — معجزات طبيعية وآفاق مهيبة فقط)
PROPHETS_WORLDS = [
    {
        "tag": "prophets_sea_parting",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة",
        "prompt_en": f"Dramatic sunlit ocean waves parting majestically into towering walls of glowing turquoise water revealing a clean dry sandy path between them under dramatic golden clouds, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "prophets_ark_ocean",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "نوح، سفينة، طوفان، موج، نجاة، قوس قزح",
        "prompt_en": f"Massive ancient handcrafted wooden ark sailing steadily over calm shimmering ocean waves beneath clearing storm clouds and a soft rainbow at dawn, no human figures visible, {CINEMA_TAIL}",
    },
    {
        "tag": "prophets_desert_spring",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "زمزم، إبراهيم، أيوب، عين ماء، شفاء، سعي",
        "prompt_en": f"Pure crystal clear spring water bubbling and gushing joyfully out of warm golden desert sand surrounded by sunlit rocks under bright blue sky, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "prophets_fire_to_roses",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "إبراهيم، بردا وسلاما، نار، ورد، سلام",
        "prompt_en": f"A radiant glowing sanctuary blooming with thousands of fresh red and white roses bathed in cool peaceful golden morning light and floating embers turning into flower petals, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "prophets_stone_well",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "يوسف، بئر، صحراء، صبر، أمانة، سقيا",
        "prompt_en": f"Ancient sunlit stone water well standing peacefully in a flowering desert oasis beneath warm golden afternoon clouds, gentle breeze, no people, {CINEMA_TAIL}",
    },
    {
        "tag": "prophets_river_basket",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "موسى، صندوق، نيل، نهر، حفظ",
        "prompt_en": f"A small handcrafted woven wooden basket floating gently and safely down a calm shimmering blue river lined with lush green reeds and golden lotus flowers, no people, {CINEMA_TAIL}",
    },
]

# 4) حيوانات ومجسمات قصص الأطفال (تستخرج مع التحقق من الـ 65 قصة)
KIDS_STORY_ELEMENTS = [
    {
        "tag": "story_ant_leaf",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "نملة، سليمان، وادي، حشرة، تحذير",
        "prompt_en": f"Extreme macro cinema close-up of a tiny realistic ant standing alert on a vibrant dewy green leaf surrounded by sunlit wildflowers and golden morning sunbeams, {CINEMA_TAIL}",
    },
    {
        "tag": "story_hoopoe_flight",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "هدهد، طير، طيور، سليمان، سبأ، طيران",
        "prompt_en": f"A majestic colorful hoopoe bird with its distinctive feathered crest soaring gracefully over a sunlit desert oasis and palm trees in golden light, {CINEMA_TAIL}",
    },
    {
        "tag": "story_whale_ocean",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "حوت، يونس، أعماق، تسبيح، بحر",
        "prompt_en": f"A gentle giant whale gliding slowly through luminous deep turquoise ocean water with beams of silver moonlight piercing down from the surface, {CINEMA_TAIL}",
    },
    {
        "tag": "story_elephants_valley",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "فيل، أبرهة، طير أبابيل، كعبة، حماية",
        "prompt_en": f"A large peaceful elephant kneeling calmly in a warm golden desert valley beneath dramatic sunlit clouds as flocks of birds soar high in the bright sky above, {CINEMA_TAIL}",
    },
    {
        "tag": "story_crow_hillside",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غراب، تعلم، تراب، جبل، صخور",
        "prompt_en": f"A realistic black crow landing softly on clean rocky soil beside green grass and a gentle mountain stream in soft morning sunlight, {CINEMA_TAIL}",
    },
    {
        "tag": "story_kitten_fountain",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قطة، هرة، رفق، حيوان، عصفور",
        "prompt_en": f"An adorable fluffy tabby kitten drinking calmly beside a clean stone garden fountain surrounded by blooming flowers in warm sunlight, {CINEMA_TAIL}",
    },
    {
        "tag": "story_songbirds_garden",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "عصفور، نغير، طيور، حديقة، مواساة",
        "prompt_en": f"Colorful little songbirds chirping happily on a flowering almond tree branch bathed in warm golden sunbeams and drifting blossoms, {CINEMA_TAIL}",
    },
    {
        "tag": "story_dog_oasis",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "كلب، عطشان، بئر، سقيا، كهف، وفي",
        "prompt_en": f"A friendly loyal brown dog resting calmly beside a cool stone oasis water bowl under shady palm trees in warm daylight, {CINEMA_TAIL}",
    },
    {
        "tag": "story_sheep_meadow",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غنم، أغنام، بقرة، مرعى، مدين، رعي",
        "prompt_en": f"A peaceful flock of fluffy white sheep grazing calmly on lush emerald green pastures with wildflowers under bright blue sky, {CINEMA_TAIL}",
    },
    {
        "tag": "story_camel_canyon",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "ناقة، إبل، جمل، صالح، ثمود، ماء",
        "prompt_en": f"A majestic gentle camel standing peacefully beside a clear desert canyon spring at golden sunset, calm natural motion, {CINEMA_TAIL}",
    },
    {
        "tag": "story_wooden_boat",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قارب، سفينة، خشبة، بحر، الخضر، سفر",
        "prompt_en": f"A charming handcrafted wooden sailboat gliding smoothly across calm sparkling turquoise sea waves under golden morning sunlight, {CINEMA_TAIL}",
    },
    {
        "tag": "story_fruit_picnic",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار",
        "prompt_en": f"Baskets of ripe golden dates, figs, pomegranates and fresh fruit arranged neatly on a woven mat in a sunlit olive garden, no people, {CINEMA_TAIL}",
    },
]

# 5) مشاهد الحركة والتمثيل للشخصيات (طبيعية 100% — مع الحجاب الكامل لميار ونور، وزيد طفل بدون لحية)
KIDS_CHARACTER_ACTIONS = [
    {
        "tag": "char_zayd_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "boy",
        "keywords_ar": "زيد، ترويسة، بورتريه، كلام",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_BOY}, looking calmly at the camera with a gentle friendly smile in a sunlit green garden background, {CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "girl",
        "keywords_ar": "نور، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_NOUR}, looking calmly at the camera with a warm innocent smile in a sunlit blooming garden background, {CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "mayar",
        "keywords_ar": "ميار، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_MAYAR}, looking calmly at the camera with a cheerful gentle smile in a sunlit blooming garden background, {CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_seashore_play",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "بحر، شاطئ، لعب، رحلة، أمواج، ماء",
        "prompt_en": f"Medium wide shot of {NATURAL_BOY} and {NATURAL_MAYAR} walking and playing joyfully along a sunlit clean golden seashore as gentle turquoise waves lap the sand, {CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_boat_ride",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "قارب، بحر، نهر، رحلة، سفينة",
        "prompt_en": f"Medium shot of {NATURAL_BOY} and {NATURAL_NOUR} sitting safely together in a wooden boat gliding smoothly over calm sunlit turquoise water, looking around in happy wonder, {CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_garden_walk",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "مشي، حديقة، بستان، غابة، طريق، إماطة الأذى",
        "prompt_en": f"Medium wide shot of {NATURAL_BOY}, {NATURAL_NOUR}, and {NATURAL_MAYAR} walking happily together down a sunlit flower-lined garden stone path, talking warmly and smiling, {CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_stargazing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "نجوم، سماء، ليل، قمر، تأمل، دهشة، الله",
        "prompt_en": f"Medium shot of {NATURAL_BOY} and {NATURAL_MAYAR} standing on a cozy terrace looking up in gentle awe and wonder at a starry night sky illuminated by soft warm lantern glow, {CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_sharing_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "عطاء، صدقة، مشاركة، بيت، بر، طعام، فاكهة",
        "prompt_en": f"Warm medium shot of {NATURAL_NOUR} and {NATURAL_MAYAR} happily sharing a basket of fresh dates and apples with {NATURAL_BOY} in a sunlit stone garden courtyard, {CINEMA_TAIL}",
    },
    {
        "tag": "char_zayd_pointing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "boy",
        "keywords_ar": "زيد، دهشة، إشارة، تأمل، حديقة",
        "prompt_en": f"Medium shot of {NATURAL_BOY} standing in a sunlit green meadow pointing gently toward colorful birds flying in the distance with a bright curious smile, {CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_react_garden",
        "scope": "kids",
        "kind": "char_action",
        "role": "mayar",
        "keywords_ar": "ميار، ابتسامة، زهور، فراشات، حديقة",
        "prompt_en": f"Medium shot of {NATURAL_MAYAR} smiling joyfully while watching butterflies flutter near blooming flowers in a sunny golden garden, {CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_reading_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "girl",
        "keywords_ar": "نور، قراءة، كتاب، علم، مكتبة، استماع",
        "prompt_en": f"Medium shot of {NATURAL_NOUR} sitting gracefully on a sunlit wooden bench in a blooming courtyard looking thoughtfully at an illustrated storybook with a gentle smile, {CINEMA_TAIL}",
    },
]


def _load_kids_topics() -> list[dict]:
    ks_path = _REPO_ROOT / "scripts" / "kids_story.py"
    if not ks_path.exists():
        return []
    spec = importlib.util.spec_from_file_location("kids_story_scan", str(ks_path))
    if not spec or not spec.loader:
        return []
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        return list(getattr(mod, "KIDS_STORY_TOPICS", []))
    except Exception:
        return []


def _map_topic_to_tags(topic: dict, all_items: list[dict]) -> list[str]:
    text_blob = " ".join([
        str(topic.get("series", "")),
        str(topic.get("title", "")),
        str(topic.get("lesson", "")),
        str(topic.get("plot_hint", "")),
        str(topic.get("setting", "")),
    ]).lower()

    matched: list[str] = []
    for item in all_items:
        if item["kind"] == "char_portrait":
            continue
        kws = [k.strip().lower() for k in re.split(r"[،,]+", item.get("keywords_ar", "")) if k.strip()]
        if any(kw in text_blob for kw in kws):
            matched.append(item["tag"])
    if not matched:
        matched.append("world_enchanted_forest")
    return matched[:6]


def build_manifest() -> dict:
    all_items = (
        SHARED_WORLDS
        + SHARED_FX_OVERLAYS
        + PROPHETS_WORLDS
        + KIDS_STORY_ELEMENTS
        + KIDS_CHARACTER_ACTIONS
    )

    topics = _load_kids_topics()
    topic_coverage = {}
    for t in topics:
        topic_coverage[t["id"]] = {
            "title": t.get("title", ""),
            "recommended_tags": _map_topic_to_tags(t, all_items),
        }

    existing_bank = {}
    if BANK_STATE_FILE.exists():
        try:
            existing_bank = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8")).get("clips", {})
        except Exception:
            existing_bank = {}

    pending = [it["tag"] for it in all_items if it["tag"] not in existing_bank]

    manifest = {
        "version": 1,
        "total_clips": len(all_items),
        "existing_in_telegram": len(existing_bank),
        "pending_count": len(pending),
        "pending_tags": pending,
        "items": all_items,
        "kids_65_coverage": topic_coverage,
    }

    MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_FILE.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main():
    m = build_manifest()
    by_scope: dict[str, int] = {}
    for it in m["items"]:
        by_scope[it["scope"]] = by_scope.get(it["scope"], 0) + 1

    print(f"✅ تم فحص {len(m['kids_65_coverage'])} قصة + احتياجات المشاريع الأخرى بنجاح!", flush=True)
    print(f"📦 إجمالي الشرائح المطلوبة في البنك الموحّد: {m['total_clips']} شريحة", flush=True)
    for sc, cnt in by_scope.items():
        print(f"   - {sc}: {cnt} شريحة", flush=True)
    print(f"☁️ المخزّن حالياً في تلجرام: {m['existing_in_telegram']} | المتبقي للتوليد: {m['pending_count']}", flush=True)
    print(f"📄 حُفظ الكتالوج في: {MANIFEST_FILE}", flush=True)


if __name__ == "__main__":
    main()
