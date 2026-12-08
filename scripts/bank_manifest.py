#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» في تلجرام لجميع المشاريع:
- shared: عوالم طبيعية ومشاهد كونية + مؤثرات شفافة على خلفية سوداء تخدم كل المشاريع
- islamic: جهنم السوداء المظلمة وأهوالها، تجسيد عذاب الكفار والظالمين ويأجوج ومأجوج كصورة للشر المطلق،
  كوارث الزلازل وتشقق الأرض وتدمير نهاية العالم بأعلى مستوى سينمائي، وقصص الأنبياء والسيرة والمعجزات
  مع الحفاظ الصارم على حرمة عدم تجسيد الأنبياء أو الصحابة أو الملائكة.
- romance: دمشق القديمة، المطر، الياسمين، اليدينات والفراشات، اللعب مع الطيور، القلوب المتلألئة
- kids: حيوانات قصص الأطفال + شخصيات طبيعية 100% (زيد بدون لحية، ونور وميار بالحجاب الكامل)
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"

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
    "shot on IMAX 70mm film ARRI Alexa 65 anamorphic lens, extreme colossal real-world monumental scale, "
    "hyper-realistic Hollywood Armageddon blockbuster disaster cinematography, real physical simulation of turbulent water, inferno fire, shockwave wind and volumetric rays, "
    "vertical 9:16 portrait composition, no miniature, no toy model, no diorama, no plastic, no cartoon, no 3D render look, no static image, no text, no watermark"
)

WRATH_CINEMA_TAIL = (
    "shot on IMAX 70mm film ARRI Alexa 65 low-angle monumental camera looking up at unimaginable cataclysmic destruction beyond sci-fi disaster films, "
    "oppressive pitch-black chiaroscuro darkness, high-contrast terrifying apocalyptic realism, blinding pyroclastic debris and roaring inferno shockwaves, "
    "vertical 9:16 portrait composition, no miniature, no toy, no model, no bonfire, no cartoon, no bright cheerful colors, no text, no watermark, no logos"
)

CHAR_CINEMA_TAIL = (
    "raw live-action ARRI Alexa 50mm cinema footage, gentle natural breathing, blinking and subtle hair and fabric motion in breeze, "
    "100% natural photorealistic human skin and linen fabric textures, warm real sunlight, "
    "vertical 9:16 portrait composition, no cartoon, no CGI, no 3D plastic look, no painting, no text, no watermark"
)

# 1) العوالم المشتركة (بدون بشر)
SHARED_WORLDS = [
    {
        "tag": "world_enchanted_forest",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان",
        "prompt_en": f"Colossal ancient emerald forest valley with towering canopy trees swaying in wind, wild forest blossoms, iridescent blue Morpho butterflies, floating golden pollen motes and volumetric morning sunbeams piercing deep misty woods, uninhabited nature, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_crystal_waterfall",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء",
        "prompt_en": f"Monumental towering crystal-clear waterfalls plunging forcefully from misty emerald basalt cliffs into a deep turquoise gorge framed by swaying ferns, drifting mist spray and golden morning sunrays, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_oasis",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة",
        "prompt_en": f"Expansive golden Arabian desert oasis with tall date palm trees swaying in desert wind over rippling clear spring pools, towering natural sandstone cliffs and drifting horizon dust, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_sunrise",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق",
        "prompt_en": f"Vast endless desert sand dunes and majestic towering canyon peaks bathed in dramatic sunrise light, fine sand blowing across sharp dune ridges in desert wind, sweeping aerial glide, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_day",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، شاطئ، أمواج، ساحل، قارب، نهار",
        "prompt_en": f"Vast radiant deep turquoise ocean coastline with rolling white-capped waves crashing onto pristine wild rocks and sunlit sand, drifting ocean spray, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_night",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس",
        "prompt_en": f"Breathtaking deep dark moonlit ocean horizon under a vast starry night sky with swelling dark sapphire waves and cold silver moonlight reflections moving across deep sea, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_starry_aurora",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر",
        "prompt_en": f"Infinite deep night cosmos sky filled with sharp Milky Way stars, glowing crescent moon and shimmering emerald aurora curtains flowing above dark jagged mountain peaks, smooth camera pan, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_mosque_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام",
        "prompt_en": f"Grand serene historic Islamic marble courtyard with carved limestone arches, rippling stone water basin and golden morning sunlight streaming across tall pillars with floating dust motes, smooth camera glide, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_tasbih_beads",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسبحة، تسبيح، ذكر، مسبح، دعاء، قرآن، استغفار، فقه",
        "prompt_en": f"Macro close-up tracking shot of polished dark amber prayer beads (Tasbih) resting beside an open carved wooden book stand as pages rustle gently in warm breeze and golden dust motes drift through mosque sunbeams, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_lantern_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، إيثار، استئذان، عائلة، عدول",
        "prompt_en": f"Historic Middle Eastern limestone courtyard veranda at twilight with warm glowing ornate brass lanterns swaying gently, white jasmine vines moving in evening breeze under starry sky, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_fruit_orchard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، صدقة، عطاء، رزق",
        "prompt_en": f"Vast lush paradise orchard overflowing with sunlit grapevines, date palms, ripe pomegranate trees swaying in warm breeze beside sparkling flowing stone brooks and golden light motes, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_golden_wheat",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "قمح، سنابل، مزرعة، أرض، حصاد، خير، بركة",
        "prompt_en": f"Infinite rolling waves of golden wheat fields rippling continuously in warm sunset wind toward sunlit mountains with ancient olive trees, low sweeping camera shot, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_rainy_mist",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مطر، سحاب، غيث، رحمة، صبر، فرج، غار",
        "prompt_en": f"Heavy dark silver rainstorms pouring forcefully through dark storm clouds over vast misty mountain cliffs and glistening wet dark forests, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_calm_river",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نهر، نيل، ضفاف، قصب، ماء، هدوء، لوتس",
        "prompt_en": f"Wide majestic river flowing steadily through lush emerald reed beds swaying in dawn wind and blooming lotus blossoms under drifting morning mist, aerial glide, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_volcano_canyon",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بركان، نار، صخور، قوة، عبرة، وادي، جبال",
        "prompt_en": f"Terrifying volcanic basalt canyon at midnight with violent rivers of glowing molten magma surging below, shooting glowing sparks and dense black ash smoke past sheer dark volcanic cliffs, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "world_library_sunlit",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "علم، كتاب، صدق، حكمة، فقه، تعلم، تلاوة",
        "prompt_en": f"Grand sunlit wooden scholar veranda overlooking an endless green mountain valley, open ancient book pages fluttering continuously in warm breeze amidst drifting golden dust motes, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 2) طبقات المؤثرات المشتركة على خلفية سوداء تماماً
SHARED_FX_OVERLAYS = [
    {
        "tag": "fx_butterflies_glass",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "فراشات، أجنحة زجاجية، غبار طلع، سحر، جمال، أزهار",
        "prompt_en": "Photorealistic shimmering translucent glass-winged butterflies fluttering gracefully across the frame trailing sparkling golden pollen dust and glowing light motes, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_golden_fireflies",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "يراعات، نور، ذهب، ليل، غابة، سكينة",
        "prompt_en": "Hundreds of luminous warm golden fireflies and fine glowing stardust particles drifting upward in graceful depth-of-field bokeh arcs, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_flower_petals",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "بتلات، ورد، أزهار، ربيع، فرح، بركة",
        "prompt_en": "Delicate photorealistic ivory and pastel rose petals drifting and swirling gently across frame in golden light breeze, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_sunbeams_dust",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "أشعة، شمس، نور، فجر، هدوء، مسجد، تلاوة",
        "prompt_en": "Dramatic volumetric golden sunlight shafts slanting diagonally with shimmering microscopic golden dust motes floating actively in air, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_stardust_shimmer",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "نجوم، لمعان، سماء، ليل، دعاء",
        "prompt_en": "Twinkling delicate crystal silver and gold stardust sparkles swirling actively across the frame, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_soft_mist",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "ضباب، غيم، سحاب، صباح، جبال",
        "prompt_en": "Silky translucent silver-grey storm mist wisps drifting violently across the frame, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_fire_embers_sparks",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "نار، شرار، معركة، غزوة، أخدود، بركان، جحيم",
        "prompt_en": "Intense furious glowing crimson-orange fire embers and blazing hot ash sparks swirling violently upward in dark storm wind, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
]

# 3) الأرشيف الإسلامي الأساسي (بما في ذلك سفينة نوح العملاقة بلا أي رايات أو أعلام)
ISLAMIC_ARCHIVE_WORLDS = [
    {
        "tag": "islamic_paradise_gates",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "جنة، مبشرين بالجنة، نعيم، أنهار، ثواب، فردوس، صحابة",
        "prompt_en": f"Monumental luminous white-marble and gold arches opening onto endless lush emerald valleys with crystal rivers flowing beneath soaring sunlit trees, majestic heavenly light beams and drifting golden motes, no human figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_angels_light",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "ملائكة، جبريل، وحي، نور، نزول، سماء، رحمة، سكينة",
        "prompt_en": f"Colossal awe-inspiring shafts of blinding pure white-gold heavenly light piercing dynamically through fast-parting storm clouds toward silent desert peaks, pure light majesty with zero human or winged figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_warning",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "نار، جهنم، عذاب، قيامة، إنذار، جحيم، سعير",
        "prompt_en": f"Terrifying bottomless subterranean chasm of pitch-black Hellfire lit only by dark crimson-black flames roaring 400 feet upward past jagged obsidian volcanic cliffs, choking thick black Yahmum smoke plumes and blinding volcanic lightning, zero human figures, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_okhdood_trench",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أصحاب الأخدود، أخدود، غلام، ثبات، إيمان، نار",
        "prompt_en": f"Deep terrifying canyon trench in pitch-dark desert basalt split open by massive roaring walls of furious high flames and dense black smoke billowing into a dark night sky, oppressive scorching heat haze, zero people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_battle_horizon",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "معركة، غزوة، بدر، أحد، خندق، فتح، جهاد، فرسان، خيل",
        "prompt_en": f"Wide barren desert battlefield horizon at blood-orange dawn with thick swirling windblown dust clouds, torn dark cloth battle standards snapping violently in fierce wind and flickering torches in distant mist, zero human faces, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_martyrs_ascension",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "شهداء، شهيد، طير أخضر، جنة، شهادة، قناديل",
        "prompt_en": f"Serene majestic emerald valley bathed in radiant golden morning shafts where emerald-green birds soar high toward luminous sunlit clouds and warm glowing lanterns sway softly, no human figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_pharaoh_palace",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "فرعون، مصر، قصر، ظلم، طغيان، موسى، أهرام",
        "prompt_en": f"Colossal ancient Egyptian sandstone temple colonnade with towering weathered obelisks beside the dark Nile under ominous crimson-black thunderclouds and swirling desert dust storms, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_nimrod_babylon",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "النمرود، بابل، إبراهيم، طغيان، ملك، برج",
        "prompt_en": f"Towering ancient Babylonian stone ziggurat fortress rising starkly into dark rolling thunderclouds lit by fierce torch fires across windswept night desert plains, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_bilqis_sheba",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "بلقيس، سبأ، سليمان، عرش، صرح، مملكة، هدهد",
        "prompt_en": f"Magnificent sunlit ancient Sabaean royal stone palace terrace built of polished gleaming glass and white marble reflecting roaring waterfalls, towering golden arches, smooth camera push-in, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ababil_elephant",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أصحاب الفيل، أبابيل، كعبة، أبرهة، مكة، فيل",
        "prompt_en": f"Apocalyptic darkened canyon sky filled with immense terrifying black swarms of swift dark birds diving rapidly through turbulent crimson dust clouds raining blazing baked-clay stones down on shattered desert valleys, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_cave_sleepers",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أهل الكهف، فتية الكهف، كهف، كلب، شمس، غار",
        "prompt_en": f"Massive ancient rocky mountain cave mouth in rugged cliffs with dramatic sunbeams shifting slowly across jagged stone and wild desert vines, a calm brown guard dog resting near the shadow, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sea_parting",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة، فرعون",
        "prompt_en": f"Terrifying awe-inspiring low-angle shot walking between two colossal 200-foot vertical towering mountain-like walls of churning dark turquoise ocean water roaring with violent mist spray under dramatic thunderclouds, exposing a dark wet seabed corridor between them, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ark_flood",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "نوح، سفينة، طوفان، موج، نجاة، قيامة",
        "prompt_en": f"Colossal monumental city-sized ancient dark-timber wooden Ark massive enough to hold all earthly creatures rising like an immense wooden fortress amidst mountain-high 150-foot pitch-black raging tsunami storm waves at night, deafening white sea spray crashing against gigantic hand-hewn dark oak hull planks, blinding jagged lightning bolts splitting pitch-black hurricane clouds and torrential deluge rain, strictly bare monumental wooden ship hull with ZERO flags, ZERO banners, ZERO pennants, ZERO sails with symbols, no rainbow, no toy, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_desert_spring",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "زمزم، إبراهيم، إسماعيل، هاجر، عين ماء، شفاء، سعي",
        "prompt_en": f"Pure crystal-clear sparkling spring water gushing forcefully out of barren dark desert stone into a fast-flowing stream framed by rugged sunlit Makkah granite cliffs, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_fire_to_roses",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "إبراهيم، بردا وسلاما، نار، ورد، سلام، منجنيق",
        "prompt_en": f"Dramatic transition from dying dark volcanic smoke into a vast cool dewy field of deep crimson roses swaying in gentle morning wind bathed in serene golden light, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_stone_well",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "يوسف، بئر، جب، صحراء، صبر، أمانة، سقيا",
        "prompt_en": f"Deep ancient weathered desert stone well surrounded by barren windswept sand dunes and rocky ridges beneath dramatic twilight storm clouds, ominous lonely depth, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_river_basket",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، تابوت، صندوق، نيل، نهر، حفظ",
        "prompt_en": f"Small sealed woven reed chest drifting steadily along a wide dark misty Nile river between tall swaying riverbank reeds at early blue dawn, dramatic quiet tension, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 4) جهنم الحقيقية + تجسيد عذاب الكفار والشر المطلق + أهوال نهاية العالم والغضب الإلهي
ISLAMIC_COSMIC_WRATH_HELLFIRE = [
    {
        "tag": "islamic_hellfire_black_darkness",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "جهنم، سوداء مظلمة، شهيق، زفير، تغيظ، تفور، قعر، هاوية، سقر",
        "prompt_en": f"Nightmarish pitch-black abyss of Hellfire burned for three thousand years until its fire turned terrifying pitch-black darkness, monstrous roaring walls of blackened dark-crimson flame seething and boiling like a raging beast, blinding dark volcanic ash storms and deep bottomless gloom, zero bright orange glow, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_sparks_smoke",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "شرر كالقصر، جمالت صفر، ظل ذي ثلاث شعب، يحموم، دخان، لهب، مرسلات، واقعة",
        "prompt_en": f"Terrifying apocalyptic inferno sky choked by a colossal pitch-black three-branched storm column of suffocating scalding Yahmum smoke blocking all light while castle-sized towering dark-yellow fire sparks erupt upward like giant black-and-amber embers from the fiery chasm below, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_chains_abyss",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "عذاب النار، جهنم، سلاسل، أغلال، سبعون ذراعا، جحيم، سقر، هاوية، معذبين",
        "prompt_en": f"Heart-stopping pitch-dark subterranean dungeon of Hellfire where shadowed anguished silhouettes of tormented disbelievers are bound in colossal 70-cubit red-hot iron chains and glowing iron collars around their necks, dragged across scalding boiling dark molten liquid beneath towering walls of roaring black-crimson inferno fire and choking ash smoke, dramatic terrifying shadows, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_faces_tar",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "تلفح وجوههم النار، كالحون، سرابيلهم من قطران، حميم، مقامع، حديد، عذاب الكفار",
        "prompt_en": f"Terrifying dark cinematic horror inside Hellfire depicting tormented condemned souls clad in burning black liquid pitch and molten tar garments, darkened scorched anguished silhouettes amidst roaring black-red fire blasts, scalding boiling Hameem pouring down amidst giant glowing iron maces and blinding flying sparks, oppressive horror, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_zaqqum_boiling",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "زقوم، شجرة الزقوم، حميم، مهل، غليان، نار، جحيم، عذاب",
        "prompt_en": f"Nightmarish pitch-black bottomless chasm at the root of Hellfire where the horrifying gnarled charred-black thorny Zaqqum tree grows with grotesque monstrous devil-head fruits glowing with molten embers beside violently boiling rivers of black molten Muhl oil and scalding steam, zero bright colors, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_gates_zamharir",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "أبواب جهنم، مؤصدة، عمد ممددة، زمهرير، غساق، همزة، حطمة",
        "prompt_en": f"Colossal terrifying black iron-forged gates of Hellfire slamming shut forever between towering pillars of glowing red-hot molten iron, trapped behind thick swirling freezing black Zamharir storm mist and roaring dark inferno cracks beneath, crushing hopelessness and terror, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_yajuj_majuj_swarm",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "يأجوج ومأجوج، السد، من كل حدب ينسلون، ردم، كفار، شر، خراب، فتنة",
        "prompt_en": f"Apocalyptic terrifying night horde of monstrous relentless corrupted evil legions swarming down like black locusts from every jagged dark mountain slope in endless shadowy silhouettes beneath blood-dark storm clouds, shattering a colossal glowing breached iron barrier wall amidst swirling dust and fires, embodiment of pure evil chaos, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_pharaoh_army_drowning",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "فرعون، جنود فرعون، غرق، يم، طاغية، كفار، موسى",
        "prompt_en": f"Cataclysmic terrifying ocean collapse as two 200-foot vertical black walls of raging sea water crash together violently over Pharaoh's fleeing chariots and dark armored evil army in the deep seabed abyss amidst blinding lightning bolts and roaring dark foam, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_cosmic_explosion",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "انفجار كوني، يوم القيامة، انشقاق السماء، كواكب، مجرة، كون، نفخ في الصور",
        "prompt_en": f"Beyond Hollywood Armageddon apocalyptic cataclysm tearing the entire dark universe apart, colossal blood-crimson and molten-gold supernova shockwaves ripping open the black sky like molten metal, shattering worlds and blazing plasma arcs exploding across pitch-black space, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_stars_planets_collision",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "تصادم النجوم، تصادم الكواكب، انكدرت، انتثرت، نيازك، شهب، قيامة",
        "prompt_en": f"Terrifying cosmic end-of-days cataclysm where multiple burning planets and dying stars collide head-on in pitch-black cosmos, shattering into millions of blazing meteor fireballs raining downward toward a burning earth horizon amidst jagged cosmic shockwaves, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_solar_flare_collapse",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "انفجار شمسي، تكوير الشمس، شمس، لهب كوني، نار السماء، قيامة",
        "prompt_en": f"Terrifying close-up of a colossal dying sun collapsing and erupting with supersonic thousand-mile arcs of blinding plasma fire and violent dark sunspots spiraling into pitch-black space, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_volcano_eruption",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "براكين، بركان، حمم، نار، سُجرت، غضب، عذاب، زلزال",
        "prompt_en": f"Cataclysmic supervolcano explosion at midnight blowing apart an entire mountain range, shooting thousand-foot fountains of molten magma into towering black pyroclastic ash plumes struck repeatedly by volcanic lightning bolts, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_earthquake_earth_split",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "زلزال، زلازل، انشقاق الأرض، خسف، زلزلت الأرض، أخرجت أثقالها، قيامة",
        "prompt_en": f"Terrifying Armageddon-scale mega-earthquake violently ripping the entire earth surface wide open into a smoking bottomless glowing black chasm as colossal ground plates heave upward, highways and stone cliffs shatter and plunge into roaring subterranean dust and fire below pitch-black storm clouds, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_mountains_crumbling",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "دك الجبال، جبال تدك دكا، العهن المنفوش، بس، نسفت، قيامة، زلزال",
        "prompt_en": f"Colossal towering granite mountain range violently exploding and crumbling into catastrophic supersonic avalanches of pulverized boulders and blinding black-grey dust clouds dissolving into floating ash in apocalyptic twilight storm sky, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_tsunami_boiling_seas",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "تسونامي، بحار، موج كالجبال، تفجير البحار، تسجير، فيضان، غرق، غضب",
        "prompt_en": f"Terrifying monstrous 300-foot pitch-dark mega-tsunami wall rising above dark storm clouds and crashing down with apocalyptic force across boiling stormy black ocean waters lit by blinding jagged lightning, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_super_tornado_hurricane",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أعاصير، إعصار، ريح عقيم، عاد، عاصفة، دمار، غضب",
        "prompt_en": f"Colossal mile-wide pitch-black F5 supercell tornado vortex tearing violently from menacing black storm clouds across dark shattered plains, uprooting boulders and blinding lightning flashing inside the dark funnel, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_thunderstorm_saiqah",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "عاصفة رعدية، صاعقة، برق، رعد، صيحة، ثمود، مدين، إنذار",
        "prompt_en": f"Violent terrifying midnight supercell thunderstorm with blinding jagged fork lightning bolts striking dark rocky desert cliffs repeatedly amidst torrential windblown rain and churning pitch-black storm clouds, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_blizzard_hailstorm",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "عواصف ثلجية، ثلج، برد، زمهرير، رياح عاتية، شتاء، خندق",
        "prompt_en": f"Fierce howling pitch-dark frozen blizzard hurricane blasting blinding freezing snow squalls violently sideways across jagged obsidian icy cliffs under dark ominous storm skies, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sandstorm_sarsar",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "عاصفة رملية، صرصر، ريح عاتية، غبار، صحراء، عاد، هلاك",
        "prompt_en": f"Towering apocalyptic thousand-foot wall of blood-dark desert sandstorm haboob swallowing daylight completely as violent howling gale winds rip across barren desert canyons, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_kingdom_ruins_collapse",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "انهيار مدن، ممالك، إرم، دمار، آثار، عاقبة الظالمين، قرية",
        "prompt_en": f"Cataclysmic earthquake collapsing monumental ancient carved stone city towers, massive columns and palaces crashing down in blinding clouds of dust amidst fiery sky explosions and dark storm lightning, {WRATH_CINEMA_TAIL}",
    },
]

# 5) موسوعة قصص الأنبياء والقرآن والصحابة والغزوات والفتوحات والملائكة (بلا تجسيد للأنبياء أو الصحابة)
ISLAMIC_PROPHETS_QURAN_CONQUESTS = [
    {
        "tag": "islamic_moon_splitting",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "انشقاق القمر، القمر، معجزة، محمد، مكة، سماء، ليل، حراء",
        "prompt_en": f"Dramatic dark starry night sky above rugged Makkah mountain silhouettes where a colossal luminous silver full moon splits cleanly into two glowing halves separated by a blazing cosmic rift of light and stars, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_adam_clay_garden",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "آدم، خلق، طين، صلصال، سجود، جنة، بداية الخلق، إبليس",
        "prompt_en": f"Pure primeval valley where radiant white-gold light beams descend gently onto glistening dark river clay beside clear springs and ancient primeval trees, zero human figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_idris_celestial_wisdom",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "إدريس، مكانا عليا، فلك، نجوم، حكمة، علم، سماء",
        "prompt_en": f"Soaring aerial view high above sunlit silver clouds ascending toward deep starry heavens and antique brass celestial rings glowing softly in misty light, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hud_wind_columns",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "هود، عاد، إرم ذات العماد، عماد، ريح، أحقاف",
        "prompt_en": f"Colossal ancient towering carved sandstone pillars of Iram standing starkly in a darkened red desert canyon as ferocious howling desert sandstorms tear violently between the mighty columns, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_salih_stone_camel",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "صالح، ثمود، الحجر، صخرة، ناقة، جبل، بيوت منحوتة",
        "prompt_en": f"Monumental ancient rock-cut facades carved into towering weathered Hegra sandstone cliffs under dramatic storm clouds as a massive cliff boulder splits open beside a desert spring, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_lut_upside_stones",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "لوط، سجيل، حجارة، سدوم، عذاب، فجر",
        "prompt_en": f"Pitch-dark ominous dawn storm sky raining blazing meteors and fire-stones streaking violently down onto desolate shattered salt flats and toppled silent stone ruins beside a dead dark sea, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ibrahim_stars_moon_sun",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "إبراهيم، كوكب، قمر، شمس، أفول، تفكر، توحيد",
        "prompt_en": f"Time-lapse cosmic transition over dark rugged desert mountains showing a brilliant night star fading, a glowing silver moon setting, and a radiant golden sun rising majestically over silent valleys, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ibrahim_birds_four_hills",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "إبراهيم، طيور، أربعة، جبال، إحياء، إشارة، يقين",
        "prompt_en": f"Four towering misty mountain peaks separated by deep valleys as four flocks of white doves soar rapidly across dramatic golden sunbeams toward the horizon, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_yusuf_dream_stars",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "يوسف، رؤيا، أحد عشر كوكبا، شمس، قمر، سماء، بشارة",
        "prompt_en": f"Deep cosmic night sky where eleven luminous glowing celestial orbs, a crescent moon and a radiant sun align majestically in deep dark space stardust, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_yusuf_egypt_granaries",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "يوسف، مصر، سنابل، خزائن الأرض، قمح، سبع سنين، عزيز",
        "prompt_en": f"Grand ancient Egyptian stone courtyard granaries overflowing with golden sheaves of wheat beside Nile canals and sunlit green fields stretching to the horizon, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ayyub_healing_spring",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أيوب، صبر، مغتسل بارد، شراب، شفاء، عين ماء، رحمة",
        "prompt_en": f"Pure crystal-clear icy turquoise spring water gushing up fresh from dark desert bedrock surrounded by wild herbs and cool morning mist, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_musa_burning_bush_tur",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، طور، طوى، شجرة، نار، نور، وحي، نداء",
        "prompt_en": f"Sacred silent dark rocky desert valley at night at Mount Sinai where a solitary wild desert bush radiates blinding pure white-gold light without burning its dark green leaves, awe-inspiring silence, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_musa_staff_serpent",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، عصا، حية، ثعبان، سحرة، برهان، معجزة",
        "prompt_en": f"Grand shadowed ancient Egyptian stone temple hall lit by dramatic sunbeams as a colossal dark golden-scaled serpent coils forcefully across the stone floor amidst rising dust, zero human faces, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_musa_twelve_springs",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، اثنتا عشرة عينا، حجر، ماء، صحراء، سقيا",
        "prompt_en": f"Colossal desert granite boulder splitting cleanly as twelve roaring crystal-clear streams burst outward across warm Sinai sands, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_musa_manna_salwa",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "من وسلوى، طيور، ندى، رزق، غمام، تيه",
        "prompt_en": f"Tranquil barren desert valley shaded by soft white drifting clouds at dawn while flocks of gentle quail birds glide low over dewy ground, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_khidr_two_seas",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "الخضر، موسى، مجمع البحرين، بحران، حوت، سفينة، علم لدني",
        "prompt_en": f"Aerial breathtaking shot of two vast oceans meeting cleanly side by side—one deep dark sapphire and one emerald turquoise—with a weathered wooden boat gliding along the turbulent current line between them, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_dawud_iron_mountains",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "داود، تسبيح الجبال، أوبى، طير، حديد، دروع، زبور",
        "prompt_en": f"Majestic towering granite mountain peaks glowing in dawn light surrounded by circling flocks of dark birds while glowing molten iron ribbons bend smoothly in forge light below, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sulaiman_glass_palace",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "سليمان، صرح ممرد، قوارير، زجاج، سمك، ماء، ملك",
        "prompt_en": f"Monumental royal stone palace hall floored completely with crystal-clear polished glass panels revealing deep ocean water and swimming fish flowing underneath towering stone arches, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sulaiman_ant_valley",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "سليمان، وادي النمل، نملة، مساكن، جنود، تبسم",
        "prompt_en": f"Wild sunlit canyon valley floor seen from a dramatic low macro perspective showing natural earthen ant-hill paths and shimmering morning dew on tall wild grass swaying in wind, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_yunus_whale_depths",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "يونس، ذو النون، حوت، ظلمات ثلاث، لا إله إلا أنت، بحر، تسبيح",
        "prompt_en": f"Deep terrifying pitch-dark sapphire ocean abyss pierced by a single narrow cold silver light shaft illuminating a colossal dark leviathan whale swimming through murky underwater depths, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_uzair_hundred_years",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "عزير، مائة عام، قرية خاوية، إحياء، تين، عنب، حمار",
        "prompt_en": f"Ancient ruined stone village overgrown with silent dry vines gradually illuminated by golden sunrise mist as green fig branches sway in dawn wind, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_zakariya_mihrab_light",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "زكريا، مريم، محراب، رزق، فاكهة، دعاء، يحيى",
        "prompt_en": f"Tranquil sunlit carved limestone temple sanctuary alcove (mihrab) bathed in golden morning light shafts with woven baskets of fresh figs and pomegranates on stone steps, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_maryam_palm_dates",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "مريم، نخلة، رطب جني، سري، عيسى، طهارة",
        "prompt_en": f"Tall solitary desert date palm tree in a silent valley gently shaking in morning breeze above a pure crystal stream flowing beneath its roots, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_isa_table_heaven",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "عيسى، حواريون، مائدة من السماء، عيد، نور، بركة",
        "prompt_en": f"Serene ancient olive grove terrace at twilight bathed in pure radiant white-gold light beams descending through parted storm clouds over a clean white stone table, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_dhul_qarnayn_iron_wall",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "ذو القرنين، السدين، يأجوج ومأجوج، زبر الحديد، نحاس، ردم",
        "prompt_en": f"Colossal monumental wall forged of dark iron slabs and glowing molten bronze sealing a narrow pass between two towering sheer dark granite mountain cliffs beneath ominous storm clouds, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_saba_gardens_dam",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "سبأ، سد مأرب، سيل العرم، جنتين، شكر، كفر، فيضان",
        "prompt_en": f"Massive ancient stone mountain dam bursting open under dark storm clouds as ferocious muddy floodwaters roar violently down a rocky canyon valley, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sabbath_fishers",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أصحاب السبت، صيد، سمك، حيتان، ابتلاء، بحر",
        "prompt_en": f"Rocky coastal cove under ominous dawn clouds where dark ocean waves crash against ancient stone sea walls teeming with darting silver fish, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_qarun_swallowed_earth",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "قارون، كنوز، مفاتيح، خسف، أرض، غرور، مال",
        "prompt_en": f"Opulent ancient stone palace piled with overflowing golden treasure chests violently splitting apart and plunging down into a smoking bottomless earthquake chasm tearing the earth open amidst falling masonry and blinding dust clouds, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_owner_two_gardens",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "صاحب الجنتين، كهف، عنب، نخيل، حسبان، بستان، شكر",
        "prompt_en": f"Lush vineyard orchard suddenly struck by ferocious black storm winds and blinding lightning bolts illuminating blackened storm clouds on the horizon, no people, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_badr_angel_aid",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "غزوة بدر، بدر، ملائكة، نصر، مدد، فرقان، صحابة",
        "prompt_en": f"Sweeping dark desert plain of Badr at breaking dawn as blinding pillars of pure white-gold light pierce parted storm clouds amidst windblown sand and fluttering green-gold cloth banners, zero faces, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_uhud_mountain_archers",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "غزوة أحد، جبل أحد، الرماة، ثبات، شهداء، حمزة",
        "prompt_en": f"Majestic towering rose-red Mount Uhud rising starkly over Madinah desert plains bathed in dusty dawn light with swirling windblown sand and fluttering standards, zero faces, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_khandaq_trench_storm",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "غزوة الخندق، الأحزاب، خندق، ريح، حصار، سلمان، مدينة",
        "prompt_en": f"Deep rocky defensive trench cut across pitch-dark volcanic basalt ground outside Madinah at night as violent freezing gale winds scatter blazing embers from campfires beneath stormy skies, zero faces, {WRATH_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hudaybiyyah_tree_oath",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "الحديبية، بيعة الرضوان، شجرة، صلح، فتح مبين، سكينة",
        "prompt_en": f"Ancient solitary acacia tree in a serene sun-drenched desert plain bathed in calm golden afternoon light shafts with gentle dust motes, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_fath_makkah_banners",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "فتح مكة، مكة، مشاعل، نصر، عفو، تلاوة، كعبة",
        "prompt_en": f"Breathtaking night panorama of rugged dark mountain ridges around Makkah glowing with thousands of distant warm torch fires under starry sky toward dawn, zero faces, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_qadisiyyah_yarmouk_conquests",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "الفتوحات، اليرموك، القادسية، خالد، سعد، صحابة، رايات، عدل",
        "prompt_en": f"Vast sweeping plains and canyon valley at fiery sunrise with tall dark-emerald and ivory silk banners fluttering violently in gale wind over swirling horizon dust, zero visible faces, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_isra_buraq_jerusalem",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "الإسراء والمعراج، المسجد الأقصى، قدس، صخرة، معراج، سماء",
        "prompt_en": f"Breathtaking moonlit aerial view of historic Jerusalem Old City and golden Dome of the Rock shining under a deep starry night sky pierced by a radiant vertical beam of white-gold light ascending into cosmos, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sidrat_al_muntaha",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "سدرة المنتهى، معراج، سماء سابعة، نور، جنة المأوى، لؤلؤ",
        "prompt_en": f"Transcendent breathtaking cosmic heavenly canopy of shimmering golden-emerald light, luminous stars and aurora energy radiating profound divine majesty high above dark clouds, no human or winged figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_quran_night_qadr",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "ليلة القدر، تنزل الملائكة، سلام، فجر، قرآن، رمضان، رحمة",
        "prompt_en": f"Ultra-serene luminous crystal-clear night sky pouring gentle silver and golden starlight down upon tranquil olive groves and calm waters until golden dawn breaks on the horizon, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_grave_garden_light",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "القبر، روضة من رياض الجنة، برزخ، ثبات، نور، عمل صالح",
        "prompt_en": f"Dark silent stone chamber opening suddenly into an infinite glowing green valley filled with flowing clear spring water and radiant golden sunlight beams, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sirat_bridge_light",
        "scope": "islamic",
        "kind": "world",
        "allow_disbelievers_torment": True,
        "keywords_ar": "الصراط، يوم القيامة، حشر، نور، عبور، نجاة، جنة",
        "prompt_en": f"Terrifying razor-thin luminous bridge spanning high across a bottomless pitch-black abyss of Hellfire filled with black swirling smoke, massive iron hooks and roaring dark inferno sparks surging from below, {WRATH_CINEMA_TAIL}",
    },
]

# 6) قسم الرومانسية ودمشق القديمة
ROMANCE_DAMASCUS_SCENES = [
    {
        "tag": "romance_damascus_rain_alley",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "دمشق القديمة، حارة، مطر، ياسمين، فوانيس، عشق، رومانسية",
        "prompt_en": f"Poetic Old Damascus cobblestone alley during real evening rain, historic limestone arches and wooden Mashrabiya windows glowing with warm brass lanterns, wet white jasmine and crimson Damask roses swaying in rain with rippling puddles, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "romance_damascus_courtyard",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "أرض الديار، دمشق، بحرة، ياسمين، نارنج، مطر، حب",
        "prompt_en": f"Historic Old Damascus courtyard house at twilight under falling rain, octagonal marble fountain rippling actively with raindrops, swaying bitter-orange trees and jasmine vines beside glowing lanterns reflecting on wet stone tiles, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "romance_rose_arch_rain",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "ورود، أزهار، مطر، قوس، شغف، سحر، ربيع",
        "prompt_en": f"Ancient stone garden archway draped in thousands of crimson Damask roses and ivory jasmine blossoms swaying in falling evening rain, warm lantern bokeh lights shimmering through mist, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "romance_puddle_lanterns",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "قطرات، مطر، انعكاس، أضواء، ليل، غرام",
        "prompt_en": f"Low-angle real macro cinema shot of silver raindrops splashing and creating concentric ripples in a wet Old Damascus stone puddle reflecting warm golden lanterns and drifting crimson rose petals, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "romance_couple_umbrella_rain",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "عشاق، حب، مظلة، مطر، دمشق، مشي، رومانسية",
        "prompt_en": "Poetic live-action wide shot from behind of a romantic couple walking slowly together under a clear umbrella down a glowing lantern-lit Old Damascus rainy cobblestone lane in falling rain and blooming jasmine, shallow depth of field, ARRI Alexa 50mm lens, vertical 9:16, no cartoon, no text",
    },
    {
        "tag": "romance_love_fairies_garden",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "جنيات، حب، سحر، أجنحة، ليل، أزهار، خيال",
        "prompt_en": f"Mesmerizing twilight rose garden where tiny glowing ethereal light-fireflies and luminous butterfly wisps dance actively amidst swaying Damask roses and drifting petals in soft mist, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "romance_hand_butterfly_finger",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "يدين، أصابع، فراشة على الإصبع، أزهار، حديقة، يد، رومانسية",
        "prompt_en": "Intimate live-action macro cinema shot of delicate feminine hands gently outstretched among dewy Damask roses and jasmine in golden hour light, an iridescent butterfly fluttering its wings softly as it lands on her fingertip trailing golden pollen dust, ARRI Alexa 85mm, vertical 9:16, no cartoon, no text",
    },
    {
        "tag": "romance_face_butterfly_touch",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "وجه، فراشة على الوجه، خد، بنت، أزهار، حلم، حب",
        "prompt_en": "Live-action close-up portrait in warm golden twilight amidst swaying jasmine blossoms of a serene young woman smiling softly and blinking naturally as a colorful butterfly flutters gently near her cheek surrounded by drifting rose petals, modest attire, ARRI Alexa 85mm, vertical 9:16, no cartoon, no text",
    },
    {
        "tag": "romance_hands_playing_birds",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "طيور، يدين، عصافير، لعب، أزهار، حديقة، حب",
        "prompt_en": "Live-action sunlit garden close-up of delicate hands gently cupped with ivory flower petals while colorful tiny songbirds flutter actively around her fingers and hop on her palm amidst golden sunlight, ARRI Alexa 50mm lens, vertical 9:16, no cartoon, no text",
    },
    {
        "tag": "romance_girl_garden_butterflies",
        "scope": "romance",
        "kind": "world",
        "keywords_ar": "فراشات، أزهار، دمشق، فرح، دوران، غرام، سحر",
        "prompt_en": "Slow-motion live-action medium shot of a graceful young woman in modest flowing cream silk dress standing amidst blooming Damask roses and Old Damascus courtyard lanterns in soft mist as colorful butterflies flutter actively around her outstretched hands, vertical 9:16, no cartoon, no text",
    },
    {
        "tag": "fx_butterflies_colorful",
        "scope": "romance",
        "kind": "overlay",
        "keywords_ar": "فراشات ملونة، ألوان، أجنحة، سحر، حب، فراشات",
        "prompt_en": "Hundreds of multicolored iridescent butterflies in sapphire blue, emerald, ruby pink and molten gold fluttering actively across the frame trailing sparkling dust, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_sparkling_hearts",
        "scope": "romance",
        "kind": "overlay",
        "keywords_ar": "قلوب متلألئة، قلوب، حب، غرام، بريق، سحر",
        "prompt_en": "Delicate luminous crystalline glass hearts and warm rose-gold glowing bokeh embers floating actively upward with sparkling stardust trails, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_fairy_lights_dance",
        "scope": "romance",
        "kind": "overlay",
        "keywords_ar": "جنيات، أضواء سحرية، خيال، لمعان، حب",
        "prompt_en": "Graceful tiny glowing light-wisps and shimmering pastel rose-gold magic ribbons dancing actively in spiral trails, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_romantic_rain_bokeh",
        "scope": "romance",
        "kind": "overlay",
        "keywords_ar": "مطر رومانسي، مطر، أضواء، دمشق، ليل",
        "prompt_en": "Fine shimmering silver evening rain streaks falling fast illuminated by warm rose-gold and amber floating bokeh droplets, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
]

# 7) حيوانات ومجسمات قصص الأطفال
KIDS_STORY_ELEMENTS = [
    {
        "tag": "story_ant_leaf",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "نملة، سليمان، وادي، حشرة، تحذير",
        "prompt_en": f"Hyper-detailed real macro documentary shot of a glistening brown ant walking steadily along a swaying emerald leaf covered in sparkling morning dewdrops against a sunlit wildflower valley, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_hoopoe_flight",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "هدهد، طير، طيور، سليمان، سبأ، طيران",
        "prompt_en": f"Photorealistic hoopoe bird with feathered crest flapping its wings and soaring swiftly across a golden sunlit desert oasis and flowing waterfalls, camera tracking flight, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_whale_ocean",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "حوت، يونس، أعماق، تسبيح، بحر",
        "prompt_en": f"Real colossal gentle whale swimming gracefully through deep luminous turquoise ocean waters pierced by shimmering silver light shafts and drifting underwater bubbles, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_elephants_valley",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "فيل، أبرهة، طير أبابيل، كعبة، حماية",
        "prompt_en": f"Real majestic elephant walking slowly and pausing in a vast golden desert canyon beneath moving sunlit clouds and flocks of birds soaring high above, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_crow_hillside",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غراب، تعلم، تراب، جبل، صخور",
        "prompt_en": f"Real sleek black crow landing softly and hopping on rocky hillside moss overlooking a misty mountain valley and flowing waterfall at dawn, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_kitten_fountain",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قطة، هرة، رفق، حيوان، عصفور",
        "prompt_en": f"Real fluffy tabby kitten lapping water gently beside a rippling carved stone courtyard fountain surrounded by swaying jasmine in warm golden sunbeams, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_songbirds_garden",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "عصفور، نغير، طيور، حديقة، مواساة",
        "prompt_en": f"Real colorful delicate songbirds hopping and fluttering wings on a sunlit blooming almond branch in a lush flower garden with drifting petals, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_dog_oasis",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "كلب، عطشان، بئر، سقيا، كهف، وفي",
        "prompt_en": f"Real gentle loyal brown dog drinking water and wagging its tail beside a cool crystal oasis stone basin shaded by swaying palm trees in warm golden light, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_sheep_meadow",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "غنم، أغنام، بقرة، مرعى، مدين، رعي",
        "prompt_en": f"Real flock of fluffy white sheep walking and grazing across sunlit emerald hills dotted with swaying wildflowers beneath sweeping mountain peaks, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_camel_canyon",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "ناقة، إبل، جمل، صالح، ثمود، ماء",
        "prompt_en": f"Real majestic gentle camel walking calmly beside a rippling desert canyon spring pool bathed in warm sunset light, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_wooden_boat",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "قارب، سفينة، خشبة، بحر، الخضر، سفر",
        "prompt_en": f"Real full-sized weathered wooden dhow sailboat gliding smoothly across rippling turquoise ocean waves toward a glowing golden horizon, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_fruit_picnic",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار",
        "prompt_en": f"Woven baskets overflowing with glistening ripe dates, figs, pomegranates and fresh fruit on a sunlit garden mat beneath swaying olive tree shadows and drifting sunlight motes, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 8) مشاهد شخصيات الأطفال
KIDS_CHARACTER_ACTIONS = [
    {
        "tag": "char_zayd_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "boy",
        "keywords_ar": "زيد، ترويسة، بورتريه، كلام",
        "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_BOY}, blinking naturally and looking warmly at the camera with a gentle natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "girl",
        "keywords_ar": "نور، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_NOUR}, blinking naturally and looking warmly at the camera with a sweet natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_hook_base",
        "scope": "kids",
        "kind": "char_portrait",
        "role": "mayar",
        "keywords_ar": "ميار، ترويسة، بورتريه، كلام، محجبة",
        "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_MAYAR}, blinking naturally and looking warmly at the camera with a cheerful natural smile, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_seashore_play",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "بحر، شاطئ، لعب، رحلة، أمواج، ماء",
        "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} walking joyfully along a sunlit turquoise seashore beside rolling gentle waves and glowing sunset sky, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_boat_ride",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "قارب، بحر، نهر، رحلة، سفينة",
        "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} sitting safely in a wooden boat gliding forward across rippling sunlit turquoise water framed by lush green islands, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_garden_walk",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "مشي، حديقة، بستان، غابة، طريق، إماطة الأذى",
        "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY}, {NATURAL_NOUR}, and {NATURAL_MAYAR} walking happily along a stone path through a sunlit green forest garden with drifting golden fireflies, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_stargazing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "نجوم، سماء، ليل، قمر، تأمل، دهشة، الله",
        "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} standing on a stone balcony glowing with warm brass lanterns looking up in wonder at a starry night sky, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_sharing_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "عطاء، صدقة، مشاركة، بيت، بر، طعام، فاكهة",
        "prompt_en": f"Warm medium live-action shot of {NATURAL_NOUR} and {NATURAL_MAYAR} happily handing ripe dates and apples to {NATURAL_BOY} in a sunlit blooming stone courtyard, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_zayd_pointing_wonder",
        "scope": "kids",
        "kind": "char_action",
        "role": "boy",
        "keywords_ar": "زيد، دهشة، إشارة، تأمل، حديقة",
        "prompt_en": f"Medium live-action shot of {NATURAL_BOY} standing in a sunlit wildflower valley pointing up in wonder toward colorful birds flying beneath cascading waterfalls, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_butterfly_finger",
        "scope": "kids",
        "kind": "char_action",
        "role": "mayar",
        "keywords_ar": "ميار، فراشة، إصبع، زهور، حديقة، يد",
        "prompt_en": f"Close-up medium live-action shot of {NATURAL_MAYAR} smiling with pure joy as a shimmering butterfly flutters its wings and lands delicately on her outstretched fingertip amidst blooming garden flowers, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_kids_playing_birds",
        "scope": "kids",
        "kind": "char_action",
        "role": "all",
        "keywords_ar": "طيور، عصافير، لعب، يد، حديقة، رفق",
        "prompt_en": f"Heartwarming medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} gently extending their hands in a sunlit flower meadow as colorful little songbirds flutter joyfully around their fingers, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_mayar_react_garden",
        "scope": "kids",
        "kind": "char_action",
        "role": "mayar",
        "keywords_ar": "ميار، ابتسامة، زهور، فراشات، حديقة",
        "prompt_en": f"Medium live-action shot of {NATURAL_MAYAR} smiling joyfully while watching shimmering butterflies flutter around blooming garden flowers in golden sunbeams, {CHAR_CINEMA_TAIL}",
    },
    {
        "tag": "char_nour_reading_courtyard",
        "scope": "kids",
        "kind": "char_action",
        "role": "girl",
        "keywords_ar": "نور، قراءة، كتاب، علم، مكتبة، استماع",
        "prompt_en": f"Medium live-action shot of {NATURAL_NOUR} sitting gracefully on a sunlit wooden bench overlooking a blooming orchard while turning pages of an open storybook, {CHAR_CINEMA_TAIL}",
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
        if item.get("scope") == "romance" or item["kind"] == "char_portrait":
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
        + ISLAMIC_ARCHIVE_WORLDS
        + ISLAMIC_COSMIC_WRATH_HELLFIRE
        + ISLAMIC_PROPHETS_QURAN_CONQUESTS
        + ROMANCE_DAMASCUS_SCENES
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
        "version": 8,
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

    print(f"✅ تم فحص {len(m['kids_65_coverage'])} قصة + الأرشيف الإسلامي الكامل + جهنم والغضب ويأجوج ومأجوج!", flush=True)
    print(f"📦 إجمالي الشرائح المطلوبة في البنك الموحّد: {m['total_clips']} شريحة", flush=True)
    for sc, cnt in by_scope.items():
        print(f"   - {sc}: {cnt} شريحة", flush=True)
    print(f"☁️ المخزّن حالياً في تلجرام: {m['existing_in_telegram']} | المتبقي للتوليد: {m['pending_count']}", flush=True)


if __name__ == "__main__":
    main()
