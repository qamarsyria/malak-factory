#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» في تلجرام لجميع المشاريع:
- shared: عوالم طبيعية + مؤثرات شفافة على خلفية سوداء تخدم كل المشاريع (والحديث والفقه وعدول)
- islamic: قصص الأنبياء، الصحابة، الملائكة، الجنة والنار، المعارك والغزوات، الشهداء، فرعون، النمرود، بلقيس، الأخدود، الفيل، الكهف، الطوفان
- romance: دمشق القديمة، المطر، الياسمين، اليدينات والفراشات على الإصبع والوجه، اللعب مع الطيور، جنيات الحب، القلوب المتلألئة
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
    "raw real-life 35mm National Geographic documentary film footage, continuous smooth gimbal camera push-in, "
    "active natural physical motion in flowing water, swaying foliage, drifting mist and natural sunlight rays, "
    "authentic real-world textures, photorealistic optics, vertical 9:16 portrait composition, "
    "no cartoon, no CGI, no 3D render, no plastic look, no painting, no static image, no text, no watermark"
)

CHAR_CINEMA_TAIL = (
    "raw live-action ARRI Alexa 50mm cinema footage, gentle natural breathing, blinking and subtle hair and fabric motion in breeze, "
    "100% natural photorealistic human skin and linen fabric textures, warm real sunlight, "
    "vertical 9:16 portrait composition, no cartoon, no CGI, no 3D plastic look, no painting, no text, no watermark"
)

# 1) العوالم المشتركة (الحديث والفقه وعدول والأنبياء والأطفال — بدون بشر)
SHARED_WORLDS = [
    {
        "tag": "world_enchanted_forest",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان",
        "prompt_en": f"Colossal ancient emerald forest valley with towering canopy trees swaying in gentle wind, crystal wildflowers, floating golden pollen motes and volumetric morning sunbeams piercing deep misty woods, uninhabited nature, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_crystal_waterfall",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء",
        "prompt_en": f"Monumental towering crystal-clear waterfalls plunging rapidly from misty emerald cliffs into a rippling turquoise lagoon framed by swaying ferns, drifting mist spray and golden morning sunrays, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_oasis",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة",
        "prompt_en": f"Expansive golden desert oasis with tall palm trees swaying in desert breeze over shimmering rippling turquoise spring pools, natural sandstone arches and drifting golden horizon mist, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_desert_sunrise",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق",
        "prompt_en": f"Vast endless golden desert dunes and majestic towering canyon peaks bathed in warm sunrise light, fine sand blowing across dune ridges in desert wind, sweeping aerial glide, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_day",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، شاطئ، أمواج، ساحل، قارب، نهار",
        "prompt_en": f"Vast radiant crystal-turquoise ocean coastline with rolling translucent white-capped waves washing continuously onto pristine sunlit sand, drifting sunlit clouds and sparkling sunlight on water, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_ocean_night",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس",
        "prompt_en": f"Breathtaking deep moonlit ocean horizon under a vast Milky Way starry sky with rolling dark sapphire waves and shimmering silver moonlight reflections moving across the water, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_starry_aurora",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر",
        "prompt_en": f"Infinite real night cosmos sky filled with sharp stars, glowing crescent moon and rippling emerald-gold aurora curtains moving slowly above misty mountain peaks, smooth camera pan, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_mosque_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام",
        "prompt_en": f"Grand serene historic Islamic marble courtyard with carved stone arches, rippling water fountain and golden morning sunlight streaming across pillars with floating dust motes, smooth camera glide, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_tasbih_beads",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "مسبحة، تسبيح، ذكر، مسبح، دعاء، قرآن، استغفار، فقه",
        "prompt_en": f"Macro close-up tracking shot of polished amber prayer beads (Tasbih) resting beside an open ornate wooden book stand as pages rustle gently in warm breeze and golden dust motes drift through mosque sunbeams, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_lantern_courtyard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، إيثار، استئذان، عائلة، عدول",
        "prompt_en": f"Warm Middle Eastern limestone courtyard veranda at twilight with flickering ornate brass lanterns swaying gently, white jasmine vines moving in evening breeze under starry sky, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_fruit_orchard",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، صدقة، عطاء، رزق",
        "prompt_en": f"Vast lush real orchard overflowing with sunlit grapevines, date palms, ripe pomegranate trees swaying in warm breeze beside sparkling flowing stone brooks, no people, {EPIC_CINEMA_TAIL}",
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
        "prompt_en": f"Real silver raindrops falling actively through golden sunbeams breaking over vast misty emerald forest valleys and glistening wet mountain cliffs, no people, {EPIC_CINEMA_TAIL}",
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
        "prompt_en": f"Awe-inspiring volcanic mountain canyon at twilight with flowing glowing molten lava rivers deep below, rising glowing sparks and billowing smoke past dark basalt cliffs, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "world_library_sunlit",
        "scope": "shared",
        "kind": "world",
        "keywords_ar": "علم، كتاب، صدق، حكمة، فقه، تعلم، تلاوة",
        "prompt_en": f"Grand sunlit wooden scholar veranda overlooking an endless green mountain valley, open book pages fluttering continuously in warm breeze amidst drifting golden dust motes, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 2) طبقات المؤثرات المشتركة على خلفية سوداء تماماً (screen blend)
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
        "prompt_en": "Silky translucent silver-gold morning mist wisps drifting smoothly across the lower frame, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
    {
        "tag": "fx_fire_embers_sparks",
        "scope": "shared",
        "kind": "overlay",
        "keywords_ar": "نار، شرار، معركة، غزوة، أخدود، بركان، جحيم",
        "prompt_en": "Dramatic glowing golden-crimson fire sparks and hot embers swirling actively upward in dark atmospheric haze, isolated on a pure solid pitch black background, cinema VFX overlay",
    },
]

# 3) الأرشيف الإسلامي الكامل (الأنبياء، الصحابة، الملائكة، الجنة، النار، الغزوات، الشهداء، فرعون، النمرود، بلقيس، الأخدود...)
# ملتزم 100% بعدم تجسيد أي نبي أو صحابي أو مَلَك ببشر؛ يعتمد على النور المهيب والعوالم والرموز التاريخية!
ISLAMIC_ARCHIVE_WORLDS = [
    {
        "tag": "islamic_paradise_gates",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "جنة، مبشرين بالجنة، نعيم، أنهار، ثواب، فردوس، صحابة",
        "prompt_en": f"Radiant white-marble and gold garden arches opening onto endless lush valleys with clear turquoise rivers flowing rapidly beneath lush emerald trees, majestic sunbeams and drifting golden particles, no human figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_angels_light",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "ملائكة، جبريل، وحي، نور، نزول، سماء، رحمة، سكينة",
        "prompt_en": f"Majestic awe-inspiring pillars of pure radiant white-gold sunlight descending dynamically through fast-parting luminous silver clouds toward tranquil desert hills with shimmering floating light motes, pure light symbolism with zero human or winged figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_hellfire_warning",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "نار، جهنم، عذاب، قيامة، إنذار، جحيم",
        "prompt_en": f"Terrifying awe-inspiring volcanic abyss of roaring subterranean crimson flames leaping upward past dark obsidian cliffs beneath swirling stormy ash clouds and rising fiery embers, no figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_okhdood_trench",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أصحاب الأخدود، أخدود، غلام، ثبات، إيمان، نار",
        "prompt_en": f"Dramatic ancient rocky desert canyon split open by a long deep trench of roaring flickering amber flames and rising golden sparks under a dark starry twilight sky, slow forward tracking shot, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_battle_horizon",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "معركة، غزوة، بدر، أحد، خندق، فتح، جهاد، فرسان، خيل",
        "prompt_en": f"Wide desert horizon at fiery golden dawn with swirling windblown sand clouds, distant medieval cloth banners snapping strongly in wind against bright sunrise and ancient wooden shields resting on sand, zero visible human faces, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_martyrs_ascension",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "شهداء، شهيد، طير أخضر، جنة، شهادة، قناديل",
        "prompt_en": f"Serene luminous emerald valley bathed in radiant golden morning rays where graceful emerald-green birds fly swiftly upward toward glowing sunlit clouds and gently swaying warm lanterns, no human figures, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_pharaoh_palace",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "فرعون، مصر، قصر، ظلم، طغيان، موسى، أهرام",
        "prompt_en": f"Colossal ancient Egyptian sandstone temple colonnade with towering carved obelisks beside the flowing Nile under fast-moving ominous crimson-gold storm clouds and blowing desert dust, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_nimrod_babylon",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "النمرود، بابل، إبراهيم، طغيان، ملك، برج",
        "prompt_en": f"Towering ancient Babylonian stepped stone ziggurat palace rising into fast-drifting dark twilight storm clouds lit by flickering torch flames over windswept desert plains, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_bilqis_sheba",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "بلقيس، سبأ، سليمان، عرش، صرح، مملكة، هدهد",
        "prompt_en": f"Magnificent sunlit ancient Sabaean royal palace terrace built of polished gleaming marble and water channels with cascading waterfalls and swaying tropical gardens, smooth camera push-in, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ababil_elephant",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أصحاب الفيل، أبابيل، كعبة، أبرهة، مكة، فيل",
        "prompt_en": f"Dramatic sunlit golden desert valley beneath rolling amber clouds filled with colossal sweeping flocks of swift dark birds flying dynamically across the bright horizon, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_cave_sleepers",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "أهل الكهف، فتية الكهف، كهف، كلب، شمس، غار",
        "prompt_en": f"Serene ancient rocky cave sanctuary framed by lush green vines swaying in breeze with golden sunlight beams shifting gently across the entrance and a loyal brown dog breathing calmly at the threshold, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_sea_parting",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة",
        "prompt_en": f"Colossal sunlit ocean waves parting dynamically into towering churning walls of crystal turquoise water with sea spray mist revealing a clean dry sunlit sandy path between them, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_ark_flood",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "نوح، سفينة، طوفان، موج، نجاة، قوس قزح",
        "prompt_en": f"Colossal ancient handcrafted wooden ark pitching and gliding steadily across towering foaming ocean waves beneath parting storm clouds and a vibrant rainbow at golden dawn, no human figures visible, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_desert_spring",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "زمزم، إبراهيم، أيوب، عين ماء، شفاء، سعي",
        "prompt_en": f"Pure crystal-clear sparkling spring water gushing forcefully out of warm golden desert stone into a fast-flowing oasis stream framed by sunlit cliffs, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_fire_to_roses",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "إبراهيم، بردا وسلاما، نار، ورد، سلام",
        "prompt_en": f"Vast sunlit garden blooming with thousands of fresh dewy crimson and ivory roses swaying gently in cool morning breeze with drifting petals and golden sunbeams, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_stone_well",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "يوسف، بئر، صحراء، صبر، أمانة، سقيا",
        "prompt_en": f"Ancient carved stone oasis water well surrounded by swaying desert wildflowers and palm trees casting moving shadows beneath golden sunset clouds, no people, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "islamic_river_basket",
        "scope": "islamic",
        "kind": "world",
        "keywords_ar": "موسى، صندوق، نيل، نهر، حفظ",
        "prompt_en": f"Small handcrafted woven wooden basket floating and bobbing gently down a wide shimmering turquoise river lined with swaying emerald reeds and blooming lotus flowers at dawn, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 4) قسم الرومانسية ودمشق القديمة + اليدينات والفراشات على الإصبع والوجه واللعب مع الطيور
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

# 5) حيوانات ومجسمات قصص الأطفال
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
        "prompt_en": f"Real handcrafted wooden sailboat gliding smoothly across rippling diamond-sparkling turquoise ocean waves toward a glowing golden horizon, {EPIC_CINEMA_TAIL}",
    },
    {
        "tag": "story_fruit_picnic",
        "scope": "kids",
        "kind": "story_elem",
        "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار",
        "prompt_en": f"Woven baskets overflowing with glistening ripe dates, figs, pomegranates and fresh fruit on a sunlit garden mat beneath swaying olive tree shadows and drifting sunlight motes, no people, {EPIC_CINEMA_TAIL}",
    },
]

# 6) مشاهد شخصيات الأطفال (طبيعية 100% — مع الحجاب الكامل لميار ونور، وزيد طفل بدون لحية)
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
        "version": 5,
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

    print(f"✅ تم فحص {len(m['kids_65_coverage'])} قصة + الأرشيف الإسلامي الكامل + الرومانسية ودمشق!", flush=True)
    print(f"📦 إجمالي الشرائح المطلوبة في البنك الموحّد: {m['total_clips']} شريحة", flush=True)
    for sc, cnt in by_scope.items():
        print(f"   - {sc}: {cnt} شريحة", flush=True)
    print(f"☁️ المخزّن حالياً في تلجرام: {m['existing_in_telegram']} | المتبقي للتوليد: {m['pending_count']}", flush=True)


if __name__ == "__main__":
    main()
