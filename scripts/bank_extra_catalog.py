#!/usr/bin/env python3
"""
scripts/bank_extra_catalog.py
=============================
كتالوج إضافي فخم ومنضبط شرعياً يدمج تلقائياً مع الكتالوج الأساسي:
1) شرائح أسماء الله الحسنى بطوابع ملكية ونورانية فخمة (بدون وجوه أو تجسيد أو محرمات أو نصوص مشوهة).
2) شرائح النبي محمد صلى الله عليه وسلم والآثار النبوية المباركة بوقار تام وبدون أي تجسيد بشري.
3) شرائح طبيعة خارقة وساحرة وخلفيات كونية ومؤثرات نورانية فاخرة.
"""

from __future__ import annotations

EXTRA_ITEMS: list[dict] = [
    # =========================================================================
    # 1) شرائح أسماء الله الحسنى (14 شريحة بطوابع فخمة جداً - منضبطة شرعياً)
    # =========================================================================
    {
        "tag": "asma_allah_rahman_mercy",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الرحمن، الرحيم، رحمة، الله، فجر، طمأنينة، هداية، نعمة، سكينة",
        "prompt_en": (
            "Ultra-luxury cinematic sacred atmosphere, majestic white marble Andalusian palace arches "
            "overlooking a serene crystal river at golden rose dawn, delicate morning mist, glowing emerald "
            "and 24k gold geometric arabesque inlays, soft volumetric sunbeams of mercy, floating golden dew, "
            "pure architectural and natural majesty, zero humans, zero text, 8k photorealistic film still"
        ),
    },
    {
        "tag": "asma_allah_malik_sovereignty",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الملك، القدوس، مالك الملك، العزيز، الجبار، عظمة، ملكوت، الله",
        "prompt_en": (
            "Grand royal Islamic sanctuary hall built of obsidian black marble and solid 24k gold geometric "
            "muqarnas domes, monumental towering arched gates opening to infinite golden light rays, "
            "intricate symmetric star arabesque carvings, regal dramatic rim lighting, awe-inspiring silence, "
            "no people, no statues, no text, ultra-detailed photorealistic cinema"
        ),
    },
    {
        "tag": "asma_allah_noor_celestial",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "النور، نور السماوات والأرض، ضياء، مشكاة، هدى، يقين، الله",
        "prompt_en": (
            "Breathtaking divine-inspired light prism inside a dark lapis lazuli and gold Islamic dome, "
            "radiant pure white and golden sunbeams piercing through intricate crystal geometric latticework, "
            "suspended glass niche glowing like a brilliant star, shimmering golden dust particles floating in slow motion, "
            "no humans, no text, ethereal luxury cinema"
        ),
    },
    {
        "tag": "asma_allah_khaliq_cosmos",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الخالق، البارئ، المصور، البديع، الكون، السماوات، خلق الله، تفكر",
        "prompt_en": (
            "Epic deep space cosmic creation scene, swirling emerald teal and pure gold nebulae forming "
            "harmonious sacred orbital rings and shimmering star clusters, celestial galaxies reflecting across "
            "an infinite dark sapphire cosmos, awe-inspiring grandeur of creation, zero human figures, zero text, "
            "IMAX 8k hyper-detailed space cinematography"
        ),
    },
    {
        "tag": "asma_allah_salam_serenity",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "السلام، المؤمن، المهيمن، أمان، سلام، سكينة، خشوع، طمأنينة",
        "prompt_en": (
            "Mirror-still alpine sanctuary lake under a peaceful deep indigo starry night sky, glowing golden "
            "crescent moon reflected flawlessly on calm turquoise water, pure white jasmine petals floating gently "
            "above the surface, soft silver-gold mist, absolute serenity and safety, zero humans, zero text"
        ),
    },
    {
        "tag": "asma_allah_razzaq_bounty",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الرزاق، الوهاب، الكريم، الفتاح، رزق، بركة، عطاء، خير، غيث",
        "prompt_en": (
            "Lush paradisiacal valley with crystal clear flowing springs, terraced emerald olive and pomegranate "
            "orchards bathed in warm golden rain light beams breaking through soft clouds, sparkling water droplets "
            "and abundant blossoming greenery, sense of pure divine blessing and provision, no people, no text"
        ),
    },
    {
        "tag": "asma_allah_azim_majesty",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "العظيم، الكبير، العلي، المتعال، الجليل، هيبة، جلال، عظمة",
        "prompt_en": (
            "Colossal snow-capped granite mountain peaks rising far above a sea of golden sunlit clouds, "
            "towering dramatic skyward light shafts piercing through vast atmospheric layers, overwhelming sense "
            "of scale majesty and sublimity, crisp golden hour light, no humans, no text, epic aerial shot"
        ),
    },
    {
        "tag": "asma_allah_latif_sublimity",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "اللطيف، الخبير، الحليم، الرؤوف، لطف، رفق، فرج، يسر",
        "prompt_en": (
            "Delicate translucent ivory silk and fine golden threads drifting gracefully in gentle air over "
            "luxury Damascene mother-of-pearl geometric inlay panels, soft warm pearl lighting, floating white "
            "blossoms and gentle golden shimmer, refined peaceful elegance, no humans, no text"
        ),
    },
    {
        "tag": "asma_allah_badi_wonder",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "البديع، الجميل، المبدع، جمال، إتقان، فن، زخرفة",
        "prompt_en": (
            "Symmetrical upward view of an ornate Islamic sapphire turquoise and 24k gold muqarnas honeycomb "
            "dome with glowing crystal facets catching warm sunrays, breathtaking mathematical geometry and "
            "iridescent reflections, museum-grade architectural luxury, no people, no text"
        ),
    },
    {
        "tag": "asma_allah_ghafur_dawn",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الغفور، الغفار، التواب، العفو، مغفرة، توبة، فجر، أمل، رحمة",
        "prompt_en": (
            "Pure luminous silver-gold dawn breaking swiftly across a dark calm ocean horizon, dark storm clouds "
            "parting gracefully to reveal radiant peaceful amber and pearl sunlight washing over gentle waves, "
            "symbol of renewal forgiveness and pure light, zero humans, zero text"
        ),
    },
    {
        "tag": "asma_allah_wadud_warmth",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الودود، الحبيب، المحبة، مودة، أنس، قلب، حب الله، قرب",
        "prompt_en": (
            "Intimate warm courtyard of polished cream marble and emerald tilework illuminated by ornate "
            "handcrafted brass lanterns casting golden star patterns, gentle fountain ripples in the center, "
            "fragrant white roses along arched alcoves, warm comforting twilight glow, no humans, no text"
        ),
    },
    {
        "tag": "asma_allah_qayyum_eternal",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الحي، القيوم، الأول، الآخر، الباقي، الدائم، ثبات، يقين",
        "prompt_en": (
            "Monumental pillar of eternal golden-white light ascending vertically into deep cosmos through "
            "slowly rotating concentric rings of emerald crystal and brushed gold astrolabe geometry, "
            "timeless stillness and infinite depth, zero humans, zero text, photorealistic luxury render"
        ),
    },
    {
        "tag": "asma_allah_muizz_kiswah",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "المعز، القوي، المتين، الصمد، الوكيل، عزة، كسوة، ذهب",
        "prompt_en": (
            "Extreme macro luxury shot of pitch-black heavy pure silk fabric richly embroidered with raised "
            "24k gold geometric Islamic arabesque borders and octagonal medallions, dramatic warm museum spotlight "
            "gliding across gleaming gold threads in slow motion, royal dignity, no text, no people"
        ),
    },
    {
        "tag": "asma_allah_hakim_astrolabe",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الحكيم، العليم، البصير، السميع، حكمة، علم، تقدير، تدبير",
        "prompt_en": (
            "Antique masterwork solid gold and lapis lazuli celestial astrolabe slowly turning in mid-air "
            "against a velvety deep obsidian starry sky, precise glowing golden geometric orbits and delicate "
            "light particles drifting around it, wisdom and cosmic precision, no humans, no text"
        ),
    },

    # =========================================================================
    # 2) شرائح النبي محمد صلى الله عليه وسلم والبيئة النبوية (10 شرائح وقورة)
    # =========================================================================
    {
        "tag": "nabawi_green_dome_dawn",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "محمد، النبي، رسول الله، القبة الخضراء، المدينة المنورة، المسجد النبوي، صلاة على النبي",
        "prompt_en": (
            "Reverent cinematic shot of the iconic Green Dome and graceful white-and-gold minarets of Al-Masjid "
            "an-Nabawi in Madinah rising above soft golden dawn mist, warm amber sunrise glow touching marble "
            "parapets, peaceful birds soaring far in the morning sky, pure dignity and devotion, zero faces, zero text"
        ),
    },
    {
        "tag": "nabawi_rawdah_pillars",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الروضة الشريفة، المسجد النبوي، النبي محمد، صلوات، محراب، خشوع، مدينة",
        "prompt_en": (
            "Empty tranquil interior view of sacred white marble columns crowned with intricate 24k gold geometric "
            "capitals, emerald green woven luxury carpet, warm glowing chandelier lamps suspended under high "
            "arched ceilings, beams of morning sunlight streaming softly across polished marble, no people, no text"
        ),
    },
    {
        "tag": "nabawi_medina_lanterns",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الرسول، المصطفى، محمد، نور النبوة، قنديل، مشكاة، سراج منير، صلي",
        "prompt_en": (
            "Close-up cinematic shot of majestic ornate golden brass Islamic mosque lanterns hanging in perspective "
            "along carved marble arches, warm candle-like radiant golden glow casting delicate geometric shadows, "
            "fine golden dust motes floating in tranquil air, symbolizing the illuminating lamp, no people, no text"
        ),
    },
    {
        "tag": "nabawi_makkah_kaaba_night",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "مكة، الكعبة، الحرم المكي، النبي، بعثة، قبلة، طواف، شرف",
        "prompt_en": (
            "Majestic night architectural view of the sacred black-and-gold draped Kaaba structure from an elevated "
            "reverent angle surrounded by glowing white marble colonnades under a crystal-clear deep navy sky, "
            "soft ethereal golden aura light, serene atmosphere, no visible faces, no text"
        ),
    },
    {
        "tag": "nabawi_hira_cave_light",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "غار حراء، الوحي، مكة، جبل النور، سيرة، اقرأ، فجر الإسلام، محمد",
        "prompt_en": (
            "View looking outward from inside a rugged natural stone mountain cave high above Makkah desert peaks "
            "at the first radiant moment of golden dawn, brilliant amber sunrays pouring across misty mountain ridges "
            "and valleys below, awe-inspiring silence and revelation atmosphere, zero humans, zero text"
        ),
    },
    {
        "tag": "nabawi_hijrah_moonlight",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الهجرة، النبي، المدينة، صحراء، قمر، بدر، طلع البدر علينا، طريق",
        "prompt_en": (
            "Vast tranquil Arabian desert sand dunes bathed in luminous silver-gold full moonlight under a canopy "
            "of brilliant stars and the Milky Way, gentle wind ripples drifting across fine sand dunes in calm night "
            "stillness, poetic spiritual journey mood, no humans, no text"
        ),
    },
    {
        "tag": "nabawi_quba_white_arches",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "مسجد قباء، المدينة، طيبة، سنة، مسجد، نور، صبح، نقاء",
        "prompt_en": (
            "Pure sunlit white Islamic arches and graceful domes of an ancient white mosque framed by swaying "
            "date palms in bright golden morning light, crisp peaceful shadows on clean white stone courtyard, "
            "serene spiritual purity, no people, no text"
        ),
    },
    {
        "tag": "nabawi_seal_medallion_gold",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "سيدنا محمد، خاتم الأنبياء، حبيب الله، شفيع، صلوات، مدح، شعار، اسم النبي",
        "prompt_en": (
            "Ultra-luxury centered royal Islamic ornamental medallion frame crafted from brushed 24k gold, "
            "deep emerald enamel, and dark carnelian gemstone filigree resting on dark velvet, clean luminous "
            "empty golden inner center glowing softly for title overlay, dramatic rim lights, zero letters, zero text"
        ),
    },
    {
        "tag": "nabawi_madinah_palms_breeze",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "نخيل المدينة، طيبة الطيبة، واحة، بركة، تمر، سيرة نبوية، غروب",
        "prompt_en": (
            "Lush historic date palm oasis in Madinah during golden sunset hour, slender crystal water stream "
            "gliding between mossy stones and towering palm groves, warm amber sunbeams filtering through fronds "
            "with gentle golden mist, timeless peace, no humans, no text"
        ),
    },
    {
        "tag": "nabawi_isra_miraj_sky",
        "scope": "islamic",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "الإسراء والمعراج، سدرة المنتهى، السماء، معجزة، صعود، أقصى، قدس",
        "prompt_en": (
            "Soaring upward cinematic journey above luminous silver-blue clouds toward celestial golden-white "
            "heavenly gates of pure radiant light and shimmering starlight, ethereal atmospheric depth and spiritual "
            "wonder, zero human silhouettes, zero text, 8k film quality"
        ),
    },

    # =========================================================================
    # 3) شرائح خارقة للطبيعة والجمال والسحر البصري (10 شرائح + 2 طبقة مؤثرات)
    # =========================================================================
    {
        "tag": "world_miracle_aurora_waterfall",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "خارق، سحر، جمال، شلال، شفق قطبي، جنة، طبيعة ساحرة، مدهش",
        "prompt_en": (
            "Breathtaking surreal natural wonder, towering turquoise crystal waterfalls cascading down mossy "
            "emerald cliffs beneath vibrant dancing emerald and golden aurora borealis ribbons in a starry night sky, "
            "mist glowing softly with aurora reflections, pure nature wonder, zero people, zero text"
        ),
    },
    {
        "tag": "world_miracle_bioluminescent_canyon",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "نهر مضيء، نجوم، ليل ساحر، وادي، عجائب، لمعان، فيروزي",
        "prompt_en": (
            "Surreal nocturnal canyon where a winding bioluminescent sapphire river glows like liquid starlight "
            "between dark obsidian rock walls and crystalline quartz formations, shimmering blue-gold ripples "
            "reflecting the starry night sky above, magical calm atmosphere, no humans, no text"
        ),
    },
    {
        "tag": "world_miracle_golden_desert_galaxy",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "مجرة، صحراء، مرآة، سماء، نجوم، تأمل، كون، ذهب",
        "prompt_en": (
            "Mind-blowing surreal desert salt flat covered in a thin sheet of crystal water reflecting the entire "
            "golden-violet Milky Way galaxy seamlessly between sky and ground, glowing amber horizon and drifting "
            "silky mist, hyper-realistic dreamlike cinema, no humans, no text"
        ),
    },
    {
        "tag": "world_miracle_crystal_lotus_lake",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "لوتس، كريستال، بحيرة، زهرة، نقاء، ضوء، سكينة، جمال",
        "prompt_en": (
            "Enchanted midnight sanctuary lake where a luminous translucent crystal lotus blossom rests atop mirror "
            "dark water, radiating soft concentric ripples of liquid gold and tiny floating fireflies into mist, "
            "surreal luxury botanical beauty, zero humans, zero text"
        ),
    },
    {
        "tag": "world_miracle_floating_emerald_sanctuary",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "حدائق معلقة، سحاب، جنان، رخام، زمرد، قصر سماوي، جمال خارق",
        "prompt_en": (
            "Dreamlike surreal floating marble and emerald garden terraces suspended high above sunlit white clouds, "
            "slender silver waterfalls pouring into mist below, golden sunlight illuminating lush hanging vines and "
            "white marble arches, ultra-detailed fantasy realism, zero people, zero text"
        ),
    },
    {
        "tag": "world_miracle_time_sand_nebula",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "وقت، زمن، ساعة رملية، ذهب، قدر، عمر، فضاء، تأمل",
        "prompt_en": (
            "Hyper-detailed luxury crystal and 24k gold hourglass floating in deep sapphire space, luminous golden "
            "sand grains pouring downward and dissolving into glowing stardust nebulae, dramatic cinematic rim lighting "
            "and bokeh stars, profound beauty, zero text, zero humans"
        ),
    },
    {
        "tag": "world_miracle_amber_forest_sunbeams",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "غابة ذهبية، أشعة، أوراق، خريف، سحر، هدوء، طبيعة",
        "prompt_en": (
            "Ancient majestic cathedral forest of towering silver-bark trees where shimmering golden leaves drift "
            "in slow motion through dramatic volumetric emerald-and-amber sunbeams piercing soft morning fog, "
            "magical peaceful wonder, zero people, zero text"
        ),
    },
    {
        "tag": "world_miracle_sapphire_ice_palace",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "كهف جليدي، ألماس، ياقوت، ضوء، بلور، شتاء ساحر، نقاء",
        "prompt_en": (
            "Inside a monumental natural sapphire glacier cavern of translucent diamond-clear blue ice arches, "
            "warm golden sunrise rays refracting through faceted ice ceilings creating dazzling prismatic golden sparkles, "
            "crystal silence, no people, no text"
        ),
    },
    {
        "tag": "world_miracle_pearl_ocean_sky",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "محيط، لؤلؤ، موج، قمر، سماء، ليل، سكون، أفق",
        "prompt_en": (
            "Translucent bioluminescent turquoise ocean waves glowing with pearlescent golden sparkles rolling gently "
            "toward dark volcanic glass sands under a luminous giant silver moon and twilight violet-gold clouds, "
            "hypnotic calm beauty, no humans, no text"
        ),
    },
    {
        "tag": "world_miracle_golden_peacock_feather_prism",
        "scope": "shared",
        "kind": "world",
        "strict_islamic": True,
        "keywords_ar": "ريشة، ألوان، بريق، فخامة، زمرد، ذهب، ضوء، إبداع",
        "prompt_en": (
            "Extreme macro surreal luxury visual of shimmering emerald sapphire and 24k gold crystalline feather-like "
            "iridescent petals catching warm sunbeams with tiny floating dew pearls and bokeh light orbs against deep "
            "velvet darkness, mesmerizing optical beauty, no humans, no text"
        ),
    },
    # طبقتا مؤثرات (Overlay) فخمتان للدمج (Screen Blend) فوق شرائح الأسماء الحسنى والسيرة والطبيعة
    {
        "tag": "fx_islamic_golden_noor_dust",
        "scope": "shared",
        "kind": "overlay",
        "strict_islamic": True,
        "keywords_ar": "مؤثرات، نور، ذهب، غبار مضيء، بريق، هالة",
        "prompt_en": (
            "Pure pitch black background #000000, delicate slow-moving glowing 24k golden dust motes and tiny warm "
            "luminous light orbs gently ascending upward with soft optical bokeh shimmer, designed for screen blend "
            "overlay, no ground, no sky, no objects, no text"
        ),
    },
    {
        "tag": "fx_miracle_aurora_sparkles",
        "scope": "shared",
        "kind": "overlay",
        "strict_islamic": True,
        "keywords_ar": "مؤثرات، شرارات، فيروزي، سحر، إضاءة، لمعان",
        "prompt_en": (
            "Pure pitch black background #000000, subtle slow drifting turquoise-emerald and pearl white luminous "
            "sparkles and delicate silky light wisps floating peacefully across frame for screen blend overlay, "
            "no scenery, no landscape, no text"
        ),
    },
]


def get_extra_items() -> list[dict]:
    return [dict(item) for item in EXTRA_ITEMS]
