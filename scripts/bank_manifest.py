#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» في تلجرام لجميع المشاريع:
- قصص الأطفال (kids)
- قصص الأنبياء (prophets) — طبيعة وآفاق ومجسمات بدون أي تجسيد بشري للأنبياء
- الحديث والفقه ويوميات عدول (shared: خلفيات ومؤثرات فقط بدون شخصيات)

نسخة الخيال الواسع والواقعية السينمائية الفائقة (7 ثوانٍ للشريحة).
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
    "neat dark hair, realistic expressive dark brown eyes, wearing a modest long-sleeved ivory linen tunic shirt and dark full trousers"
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

EPIC_CINEMA_TAIL = (
    "ultra-wide sweeping IMAX 65mm panoramic depth, breathtaking colossal scale, volumetric god rays, "
    "natural photographic water and foliage physics, realistic lighting, ultra-detailed epic fantasy atmosphere, "
    "vertical 9:16 portrait composition, no cartoon, no 3D plastic toy look, no text, no watermark"
)

CHAR_CINEMA_TAIL = (
    "shot on ARRI Alexa 50mm cinema lens, 100% natural photorealistic human skin and fabric textures, "
    "dreamy golden sunbeams and magical glowing forest particles floating in background, "
    "vertical 9:16 portrait composition, no cartoon, no 3D plastic look, no text, no watermark"
)

# 1) العوالم المشتركة (تخدم الحديث والفقه وعدول والأنبياء والأطفال — خيال واسع وواقعية سينمائية)
SHARED_WORLDS = [
    {
        "tag": "world_enchanted_forest",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان",
        "prompt_en": f"Colossal ancient enchanted emerald forest valley with towering bioluminescent canopy trees, glowing crystal wildflowers, floating golden pollen motes and soaring volumetric sunbeams piercing deep misty woods, uninhabited nature, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_crystal_waterfall",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء",
        "prompt_en": f"Monumental towering crystal-clear waterfalls plunging from misty emerald cliffs into a glowing turquoise lagoon framed by luminous ferns, floating rainbow mist and golden morning sunrays, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_oasis",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة",
        "prompt_en": f"Expansive magical golden desert oasis with towering palm trees swaying over mirror-like glowing turquoise spring pools, ancient sandstone arches and radiant golden horizon mist, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_sunrise",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق",
        "prompt_en": f"Vast endless golden desert dunes and majestic towering canyon peaks bathed in breathtaking fiery-gold sunrise light, shimmering sand mist drifting in wind, epic scale, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_day",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، شاطئ، أمواج، ساحل، قارب، نهار",
        "prompt_en": f"Vast radiant crystal-turquoise ocean coastline with gentle translucent waves rolling onto pristine sunlit sand, towering sunlit clouds and shimmering diamond reflections on water, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_night",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس",
        "prompt_en": f"Breathtaking deep moonlit ocean horizon under a vast Milky Way starry sky with glowing bioluminescent sapphire waves and silver moonlight reflections stretching to infinity, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_starry_aurora",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر",
        "prompt_en": f"Infinite breathtaking cosmos sky filled with millions of sharp stars, glowing crescent moon and sweeping emerald-gold aurora ribbons flowing above misty mountain peaks, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_mosque_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام",
        "prompt_en": f"Grand serene historic Islamic marble courtyard with towering carved stone arches, reflective water fountain and magnificent golden morning light beams streaming across pillars, tranquil majesty, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_lantern_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، إيثار، استئذان، عائلة، عدول",
        "prompt_en": f"Magical Middle Eastern limestone courtyard veranda at twilight glowing with dozens of warm ornate brass lanterns, cascading white jasmine blossoms and starry sky overhead, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_fruit_orchard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، صدقة، عطاء، رزق",
        "prompt_en": f"Vast lush paradise orchard overflowing with sunlit grapevines, golden date palms, blooming pomegranate trees, sparkling stone brooks and floating golden light motes, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_golden_wheat",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "قمح، سنابل، مزرعة، أرض، حصاد، خير، بركة",
        "prompt_en": f"Infinite rolling waves of golden wheat fields stretching toward sunlit mountains at sunset with ancient olive trees and warm glowing dust particles in golden breeze, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_rainy_mist",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مطر، سحاب، غيث، رحمة، صبر، فرج، غار",
        "prompt_en": f"Cinematic silver raindrops sparkling through golden sunbeams breaking over vast misty emerald forest valleys and glistening mountain cliffs, breathtaking atmospheric realism, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_mountain_cave",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "كهف، غار، صخرة، جبل، ثبات، حماية",
        "prompt_en": f"Majestic ancient mountain cave opening framed by glowing emerald vines and moss, radiant golden sunbeams cutting through morning mist into the rocky sanctuary, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_calm_river",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نهر، نيل، ضفاف، قصب، ماء، هدوء، لوتس",
        "prompt_en": f"Wide majestic mirror-like river winding through lush emerald reed beds and glowing golden lotus blossoms under a radiant dawn sky with soft drifting mist, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_volcano_canyon",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بركان، نار، صخور، قوة، عبرة، وادي، جبال",
        "prompt_en": f"Epic awe-inspiring volcanic mountain canyon at twilight with glowing molten rivers deep below, rising golden sparks and towering dark basalt cliffs beneath dramatic clouds, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_library_sunlit",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "علم، كتاب، صدق، حكمة، فقه، تعلم، تلاوة",
        "prompt_en": f"Grand sunlit wooden scholar veranda overlooking an endless blooming paradise valley, open ancient book pages fluttering gently in warm breeze amidst floating golden dust motes, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 2) طبقات المؤثرات على خلفية سوداء تماماً (تُدمج بفلتر screen فوق أي عالم فتبدو شفافة!)
SHARED_FX_OVERLAYS = [
    {
        "tag": "fx_butterflies_glass",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "فراشات، أجنحة زجاجية، غبار طلع، سحر، جمال، أزهار",
        "prompt_en": "Photorealistic shimmering translucent glass-winged butterflies fluttering gracefully in slow motion across the frame trailing sparkling golden pollen dust and glowing bioluminescent light motes, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_golden_fireflies",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "يراعات، نور، ذهب، ليل، غابة، سكينة",
        "prompt_en": "Hundreds of luminous warm golden fireflies and fine glowing stardust particles drifting upward in graceful cinematic depth-of-field bokeh arcs, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_flower_petals",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "بتلات، ورد، أزهار، ربيع، فرح، بركة",
        "prompt_en": "Delicate photorealistic glowing ivory and pastel rose petals drifting gently in golden light breeze, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_sunbeams_dust",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "أشعة، شمس، نور، فجر، هدوء، مسجد، تلاوة",
        "prompt_en": "Dramatic volumetric golden sunlight shafts slanting diagonally with shimmering microscopic golden dust motes floating lazily in air, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_stardust_shimmer",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "نجوم، لمعان، سماء، ليل، دعاء",
        "prompt_en": "Twinkling delicate crystal silver and gold stardust sparkles slowly swirling across the frame, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_soft_mist",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "ضباب، غيم، سحاب، صباح، جبال",
        "prompt_en": "Silky translucent silver-gold morning mist wisps drifting smoothly across the lower frame, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
]

# 3) لقطات خاصة بقصص الأنبياء (بلا أي بشر أو أنبياء — معجزات طبيعية وآفاق مهيبة)
PROPHETS_WORLDS = [
    {
        "tag": "prophets_sea_parting",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة",
        "prompt_en": f"Colossal breathtaking sunlit ocean waves parting majestically into towering shimmering walls of crystal turquoise water revealing a clean dry sunlit sandy path between them beneath dramatic golden skies, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "prophets_ark_ocean",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "نوح، سفينة، طوفان، موج، نجاة، قوس قزح",
        "prompt_en": f"Colossal ancient handcrafted wooden ark gliding steadily across vast shimmering ocean waves beneath clearing storm clouds and a radiant giant rainbow at golden dawn, no human figures visible, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "prophets_desert_spring",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "زمزم، إبراهيم، أيوب، عين ماء، شفاء، سعي",
        "prompt_en": f"Pure crystal-clear sparkling spring water gushing joyfully out of warm golden desert stone into an oasis stream framed by sunlit desert cliffs, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "prophets_fire_to_roses",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "إبراهيم، بردا وسلاما، نار، ورد، سلام",
        "prompt_en": f"A vast radiant sanctuary blooming with thousands of fresh dewy crimson and ivory roses bathed in cool golden morning sunbeams and glowing golden light motes, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "prophets_stone_well",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "يوسف، بئر، صحراء، صبر، أمانة، سقيا",
        "prompt_en": f"Ancient carved stone oasis water well surrounded by luminous desert wildflowers and palm trees beneath dramatic golden sunset clouds, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "prophets_river_basket",
        "scope": "prophets",
        "kind": "world",
        "keywords_ar": "موسى، صندوق، نيل، نهر، حفظ",
        "prompt_en": f"A small handcrafted woven wooden basket floating gently down a wide shimmering turquoise river lined with lush emerald reeds and glowing golden lotus flowers at dawn, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 4) حيوانات ومجسمات قصص الأطفال (واقعية سينمائية عالية الدقة + عالم سحري واسع)
KIDS_STORY_ELEMENTS = [
    {
        "tag": "story_ant_leaf",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "نملة، سليمان، وادي، حشرة، تحذير",
        "prompt_en": f"Hyper-detailed macro cinema close-up of a realistic glistening ant standing alert on an emerald leaf covered in sparkling morning dewdrops against a vast glowing sunlit wildflower valley, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_hoopoe_flight",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "هدهد، طير، طيور، سليمان، سبأ، طيران",
        "prompt_en": f"Majestic photorealistic hoopoe bird with feathered crest soaring gracefully across a vast golden sunlit desert oasis and towering waterfalls, slow-motion wingbeats, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_whale_ocean",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "حوت، يونس، أعماق، تسبيح، بحر",
        "prompt_en": f"Colossal gentle whale gliding serenely through deep luminous turquoise ocean waters pierced by majestic silver moonlight shafts and glowing plankton particles, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_elephants_valley",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "فيل، أبرهة، طير أبابيل، كعبة، حماية",
        "prompt_en": f"Majestic peaceful elephant kneeling calmly in a vast golden desert canyon beneath dramatic towering sunlit clouds and distant flocks of birds soaring high above, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_crow_hillside",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غراب، تعلم، تراب، جبل، صخور",
        "prompt_en": f"Photorealistic sleek black crow landing softly on rocky hillside moss overlooking a vast misty mountain valley and cascading waterfall at dawn, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_kitten_fountain",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قطة، هرة، رفق، حيوان، عصفور",
        "prompt_en": f"Adorable fluffy tabby kitten drinking softly beside a sparkling carved stone courtyard fountain surrounded by glowing jasmine and golden sunbeams, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_songbirds_garden",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "عصفور، نغير، طيور، حديقة، مواساة",
        "prompt_en": f"Colorful delicate songbirds perched on a sunlit blooming almond branch in a breathtaking enchanted flower garden filled with drifting petals and golden light, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_dog_oasis",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "كلب، عطشان، بئر، سقيا، كهف، وفي",
        "prompt_en": f"Gentle loyal brown dog resting peacefully beside a cool crystal oasis stone basin shaded by towering palm trees in warm golden light, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_sheep_meadow",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غنم، أغنام، بقرة، مرعى، مدين، رعي",
        "prompt_en": f"Peaceful flock of fluffy white sheep grazing across vast sunlit emerald hills dotted with glowing wildflowers beneath sweeping mountain peaks, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_camel_canyon",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "ناقة، إبل، جمل، صالح، ثمود، ماء",
        "prompt_en": f"Majestic gentle camel standing calmly beside a sparkling desert canyon spring pool bathed in warm fiery-gold sunset light, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_wooden_boat",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قارب، سفينة، خشبة، بحر، الخضر، سفر",
        "prompt_en": f"Charming handcrafted wooden sailboat gliding smoothly across vast diamond-sparkling turquoise ocean waters toward a glowing golden horizon, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_fruit_picnic",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار",
        "prompt_en": f"Woven baskets overflowing with glistening ripe dates, figs, pomegranates and fresh fruit on a sunlit garden mat beneath glowing olive trees, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 5) مشاهد الشخصيات (طبيعية 100% — مع الحجاب الكامل لميار ونور، وزيد طفل بدون لحية)
KIDS_CHARACTER_ACTIONS = [
    {
        "tag": "char_zayd_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "boy",
        "keywords_ar": "زيد، ترويسة، بورتريه، كلام",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_BOY}, looking warmly at the camera with a gentle natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "girl",
        "keywords_ar": "نور، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_NOUR}, looking warmly at the camera with a sweet natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "mayar",
        "keywords_ar": "ميار، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing cinema portrait of {NATURAL_MAYAR}, looking warmly at the camera with a cheerful natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_seashore_play",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "بحر، شاطئ، لعب، رحلة، أمواج، ماء",
        "prompt_en": f"Medium wide shot of {NATURAL_BOY} and {NATURAL_MAYAR} walking joyfully along a vast sunlit turquoise seashore with sparkling gentle waves and glowing sunset sky, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_boat_ride",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "قارب، بحر، نهر، رحلة، سفينة",
        "prompt_en": f"Medium shot of {NATURAL_BOY} and {NATURAL_NOUR} sitting safely in a handcrafted wooden boat gliding across calm sunlit turquoise water framed by lush glowing islands, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_garden_walk",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "مشي، حديقة، بستان، غابة، طريق، إماطة الأذى",
        "prompt_en": f"Medium wide shot of {NATURAL_BOY}, {NATURAL_NOUR}, and {NATURAL_MAYAR} walking happily along a stone path through a vast luminous bioluminescent forest garden with floating golden fireflies, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_stargazing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "نجوم، سماء، ليل، قمر، تأمل، دهشة، الله",
        "prompt_en": f"Medium shot of {NATURAL_BOY} and {NATURAL_MAYAR} standing on a stone balcony glowing with warm brass lanterns looking up in wonder at an immense starry aurora sky, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_sharing_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "عطاء، صدقة، مشاركة، بيت، بر، طعام، فاكهة",
        "prompt_en": f"Warm medium shot of {NATURAL_NOUR} and {NATURAL_MAYAR} happily sharing a basket of ripe dates and apples with {NATURAL_BOY} in a sunlit blooming stone courtyard, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_zayd_pointing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "boy",
        "keywords_ar": "زيد، دهشة، إشارة، تأمل، حديقة",
        "prompt_en": f"Medium shot of {NATURAL_BOY} standing in a vast sunlit enchanted wildflower valley pointing up in wonder toward colorful birds soaring beneath glowing waterfalls, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_react_garden",
        "scope": "kids",
        "kind": "char_action",
        "role": "mayar",
        "keywords_ar": "ميار، ابتسامة، زهور، فراشات، حديقة",
        "prompt_en": f"Medium shot of {NATURAL_MAYAR} smiling joyfully while watching shimmering glass-winged butterflies flutter around luminous blossoms in golden sunbeams, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_reading_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "girl",
        "keywords_ar": "نور، قراءة، كتاب، علم، مكتبة، استماع",
        "prompt_en": f"Medium shot of {NATURAL_NOUR} sitting gracefully on a sunlit wooden bench overlooking a glowing enchanted orchard while looking happily at an open storybook, {CHAR_CINEMA_TAIL}",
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
        "version": 2,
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
    print(f"📦 إجمالي الشرائح المطلوبة في البنك الموحّد: {m['total_clips']} شريحة (طول 7 ثوانٍ)", flush=True)
    for sc, cnt in by_scope.items():
        print(f"   - {sc}: {cnt} شريحة", flush=True)
    print(f"☁️ المخزّن حالياً في تلجرام: {m['existing_in_telegram']} | المتبقي للتوليد: {m['pending_count']}", flush=True)


if __name__ == "__main__":
    main()
