#!/usr/bin/env python3
"""
scripts/bank_extra_catalog.py
=============================
كتالوج إضافي لمشاهد الطبيعة الخارقة ومؤثرات الإضاءة الشفافة (بدون شرائح أسماء الجلالة أو النبويات).
"""

from __future__ import annotations

EXTRA_ITEMS: list[dict] = [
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
