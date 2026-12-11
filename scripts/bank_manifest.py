#!/usr/bin/env python3
"""
scripts/bank_manifest.py
========================
الماسح الشامل وباني كتالوج «بنك الشرائح الموحّد» المنضبط حرفياً بالقرآن وتفسير السلف (ابن كثير والسعدي والبغوي):
- منع تجسيد الذات الإلهية والملائكة والأنبياء والصحابة وأهل الجنة، ومنع التبرج.
- إباحة تجسيد عذاب الكفار والطواغيت وهلاكهم بأبشع صورة منفرة مع ستر العورة.
- تدقيق كل قصة ومعجزة قرآنية لتطابق النص الشرعي حرفياً بدون إسرائيليات أو تخيلات قصاصين.
- منع الكتب والدفاتر والأوراق والكتابات العشوائية في الشرائح.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"

NATURAL_BOY = "a real-life natural 7-year-old Middle Eastern boy with smooth clean-shaven child face, neat dark hair, realistic expressive dark brown eyes, wearing a modest long-sleeved ivory linen tunic shirt and dark full trousers"
NATURAL_NOUR = "a real-life natural 6-year-old Middle Eastern girl wearing a neat modest ivory-white hijab headscarf completely covering all her hair and neck and a modest long-sleeved cream embroidered dress"
NATURAL_MAYAR = "a real-life natural 6-year-old Middle Eastern girl with sweet dimples and bright dark eyes, wearing a neat modest pastel teal-and-ivory hijab headscarf completely covering all her hair and neck and a modest long-sleeved cream dress"

EPIC_CINEMA_TAIL = "shot on IMAX 70mm film ARRI Alexa 65 lens, real-world monumental physical realism, clear natural lighting and rich visible details, vertical 9:16 portrait composition, no humans, no faces, no angels, no winged beings, no books, no notebooks, no writing, no cartoon, no 3D render look, no text, no watermark"
WRATH_CINEMA_TAIL = "shot on IMAX 70mm film ARRI Alexa 65 low-angle monumental camera, terrifying apocalyptic physical realism, well-exposed dramatic rim lighting from fire and lightning so every rock, flame and foreground detail is clearly visible (never pitch-black solid darkness), vertical 9:16 portrait composition, no books, no notebooks, no cartoon, no bright cheerful colors, no text, no watermark"
CHAR_CINEMA_TAIL = "raw live-action ARRI Alexa 50mm cinema footage, gentle natural breathing and subtle fabric motion in breeze, 100% natural photorealistic skin and modest linen fabric textures, warm real sunlight, vertical 9:16 portrait composition, no books, no notebooks, no cartoon, no CGI, no text, no watermark"

SHARED_WORLDS = [
    {"tag": "world_enchanted_forest", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "غابة، أشجار، وادي، خضراء، أوراق، زهور، طبيعة، بستان", "prompt_en": f"Colossal ancient emerald forest valley with towering canopy trees swaying in breeze, wild forest blossoms and volumetric morning sunbeams piercing deep misty woods, uninhabited nature, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_crystal_waterfall", "scope": "shared", "kind": "world", "audio_profile": "waterfall", "keywords_ar": "شلال، ماء، نهر، جدول، عين، ينبوع، صفاء", "prompt_en": f"Monumental towering crystal-clear waterfall plunging forcefully from mossy emerald basalt cliffs into a deep turquoise gorge framed by swaying ferns, drifting mist spray and golden morning sunrays, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_desert_oasis", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "واحة، صحراء، نخيل، رمال، تمر، قافلة، مدين، مكة", "prompt_en": f"Expansive golden Arabian desert oasis with tall date palm trees swaying in desert wind over rippling clear natural spring pools, towering natural sandstone cliffs, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_desert_sunrise", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "فجر، شروق، صحراء، جبال، رحلة، سفر، أفق", "prompt_en": f"Vast endless desert sand dunes and majestic towering canyon peaks bathed in dramatic sunrise light, fine sand blowing across sharp dune ridges in desert wind, sweeping aerial glide, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_ocean_day", "scope": "shared", "kind": "world", "audio_profile": "flood", "keywords_ar": "بحر، شاطئ، أمواج، ساحل، نهار", "prompt_en": f"Vast radiant deep turquoise ocean coastline with rolling white-capped waves crashing onto pristine wild rocks and sunlit sand, drifting ocean spray, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_ocean_night", "scope": "shared", "kind": "world", "audio_profile": "flood", "keywords_ar": "بحر، ليل، قمر، ظلمات، حوت، أمواج، يونس", "prompt_en": f"Breathtaking deep dark moonlit ocean horizon under a vast starry night sky with swelling dark sapphire waves and clear silver moonlight reflections moving across deep sea, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_starry_aurora", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "نجوم، سماء، ليل، قمر، هلال، دعاء، نوم، تفكر", "prompt_en": f"Infinite deep night cosmos sky filled with sharp Milky Way stars, glowing crescent moon and shimmering emerald aurora curtains flowing above dark jagged mountain peaks, smooth camera pan, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_mosque_courtyard", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "مسجد، فقه، حديث، صلاة، وضوء، علم، خشوع، رواق، إسلام", "prompt_en": f"Grand serene historic Islamic marble courtyard with carved limestone arches, rippling stone water basin and golden morning sunlight streaming across tall pillars with floating dust motes, smooth camera glide, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_tasbih_beads", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "مسبحة، تسبيح، ذكر، دعاء، استغفار", "prompt_en": f"Macro close-up tracking shot of polished dark amber prayer beads (Tasbih) resting gently on carved white mosque marble beside warm morning sunlight shafts and floating dust motes, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_lantern_courtyard", "scope": "shared", "kind": "world", "audio_profile": "none", "keywords_ar": "فانوس، بيت، ليل، أمانة، بر، عائلة", "prompt_en": f"Historic Middle Eastern limestone courtyard veranda at twilight with warm glowing ornate brass lanterns swaying gently, white jasmine vines moving in evening breeze under starry sky, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_fruit_orchard", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "بستان، جنة، عنب، تين، رمان، فاكهة، رزق", "prompt_en": f"Vast lush orchard overflowing with sunlit grapevines, date palms, ripe pomegranate trees swaying in warm breeze beside clear flowing stone brooks and golden light motes, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_golden_wheat", "scope": "shared", "kind": "world", "audio_profile": "wind", "keywords_ar": "قمح، سنابل، مزرعة، أرض، حصاد، خير، بركة", "prompt_en": f"Infinite rolling waves of golden wheat fields rippling continuously in warm sunset wind toward sunlit mountains with ancient olive trees, low sweeping camera shot, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_rainy_mist", "scope": "shared", "kind": "world", "audio_profile": "rain", "keywords_ar": "مطر، سحاب، غيث، رحمة، صبر، فرج، غار", "prompt_en": f"Heavy silver rainstorms pouring forcefully through storm clouds over vast misty mountain cliffs and glistening wet dark forests, clearly lit by overcast storm daylight, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_calm_river", "scope": "shared", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "نهر، نيل، ضفاف، قصب، ماء، هدوء، لوتس", "prompt_en": f"Wide majestic river flowing steadily through lush emerald reed beds swaying in dawn wind and blooming lotus blossoms under drifting morning mist, aerial glide, {EPIC_CINEMA_TAIL}"},
    {"tag": "world_volcano_canyon", "scope": "shared", "kind": "world", "audio_profile": "volcano", "keywords_ar": "بركان، نار، صخور، قوة، عبرة، وادي، جبال", "prompt_en": f"Terrifying volcanic basalt canyon at night lit brightly by violent rivers of glowing orange-crimson molten magma surging below, shooting glowing sparks and dense ash smoke past sheer jagged volcanic cliffs, {WRATH_CINEMA_TAIL}"},
]

SHARED_FX_OVERLAYS = [
    {"tag": "fx_butterflies_glass", "scope": "shared", "kind": "overlay", "keywords_ar": "فراشات، أجنحة زجاجية، أزهار", "prompt_en": "Photorealistic shimmering translucent butterflies fluttering gracefully across the frame trailing fine golden pollen dust, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_golden_fireflies", "scope": "shared", "kind": "overlay", "keywords_ar": "يراعات، نور، ذهب، ليل، غابة، سكينة", "prompt_en": "Luminous warm golden dust motes and gentle fireflies drifting upward in depth-of-field bokeh arcs, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_flower_petals", "scope": "shared", "kind": "overlay", "keywords_ar": "بتلات، ورد، أزهار، ربيع", "prompt_en": "Delicate photorealistic ivory and rose petals drifting gently across frame in light breeze, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_sunbeams_dust", "scope": "shared", "kind": "overlay", "keywords_ar": "أشعة، شمس، نور، فجر، هدوء، مسجد", "prompt_en": "Dramatic volumetric golden sunlight shafts slanting diagonally with microscopic dust motes floating actively in air, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_stardust_shimmer", "scope": "shared", "kind": "overlay", "keywords_ar": "نجوم، لمعان، سماء، ليل", "prompt_en": "Twinkling delicate silver and gold stardust sparkles swirling slowly across the frame, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_soft_mist", "scope": "shared", "kind": "overlay", "keywords_ar": "ضباب، غيم، سحاب، صباح، جبال", "prompt_en": "Silky translucent silver-grey storm mist wisps drifting across the frame, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_fire_embers_sparks", "scope": "shared", "kind": "overlay", "keywords_ar": "نار، شرار، أخدود، بركان، جحيم", "prompt_en": "Intense furious glowing crimson-orange fire embers and blazing hot ash sparks swirling violently upward in storm wind, isolated on a pure solid pitch black background, cinema VFX overlay"},
]

ISLAMIC_ARCHIVE_WORLDS = [
    # الجنة بناءً على السنة الصحيحة: لبنة ذهب ولبنة فضة، أنهار تجري في غير أخدود، حصباء اللؤلؤ والياقوت، بدون أي بشر أو ملائكة
    {"tag": "islamic_paradise_gates", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "جنة، نعيم، أنهار، ثواب، فردوس", "prompt_en": f"Monumental luminous Paradise palaces and wide open gates built of alternating gleaming gold and silver bricks, crystal-clear luminous rivers flowing smoothly across the surface of lush emerald ground (not deep ditches) lined with pearls and rubies beneath soaring shade trees laden with fruit, bathed in serene golden light, {EPIC_CINEMA_TAIL}"},
    # الوحي والتنزيل: أنوار طبيعية في السماء والغمام فقط بدون أي ملائكة أو أجنحة أو هيئات
    {"tag": "islamic_angels_light", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "وحي، نور، سماء، رحمة، سكينة، تنزل", "prompt_en": f"Awe-inspiring natural shafts of bright white-gold sunlight piercing dynamically through fast-parting storm clouds toward silent desert mountain peaks, pure natural sky and cloud majesty with strictly zero human figures and zero winged creatures, {EPIC_CINEMA_TAIL}"},
    # النار السوداء المظلمة مع توهج الجمر والشرر لإبراز التفاصيل
    {"tag": "islamic_hellfire_warning", "scope": "islamic", "kind": "world", "audio_profile": "hellfire", "keywords_ar": "نار، جهنم، عذاب، قيامة، إنذار، جحيم، سعير", "prompt_en": f"Terrifying bottomless chasm of Hellfire burned black for thousands of years, roaring pitch-black cored flames rimmed with intense deep-crimson and molten amber ember light leaping 400 feet upward past jagged obsidian cliffs, thick billowing black Yahmum smoke lit vividly from below, zero humans, {WRATH_CINEMA_TAIL}"},
    # أصحاب الأخدود (سورة البروج + صحيح مسلم): شق عميق في الأرض أُضرمت فيه نار ذات وقود شديد
    {"tag": "islamic_okhdood_trench", "scope": "islamic", "kind": "world", "audio_profile": "hellfire", "keywords_ar": "أصحاب الأخدود، أخدود، نار، ثبات", "prompt_en": f"Deep wide rectangular trench dug into dark desert earth filled completely with towering roaring walls of furious orange-crimson flames and thick black smoke billowing into the night sky, intense glowing firelight illuminating the rocky trench edges clearly, strictly zero people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_battle_horizon", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "معركة، غزوة، بدر، أحد، خندق، فتح", "prompt_en": f"Wide barren desert canyon horizon at orange dawn with thick swirling windblown dust clouds and weathered dark cloth standards snapping fiercely in desert wind, strictly zero human figures or faces, {WRATH_CINEMA_TAIL}"},
    # الشهداء (صحيح مسلم): أرواحهم في جوف طير خضر تسرح في الجنة وتأوي إلى قناديل معلقة تحت العرش (نصور فقط الطيور الخضر والقناديل في الجنة بلا أي بشر)
    {"tag": "islamic_martyrs_ascension", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "شهداء، طير أخضر، جنة، قناديل", "prompt_en": f"Serene majestic emerald Paradise valley bathed in radiant golden light where vibrant emerald-green birds fly freely among lush fruit trees and crystal rivers beside warm glowing golden lanterns suspended high above in pure light, strictly zero human figures, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_pharaoh_palace", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "فرعون، مصر، قصر، ظلم، طغيان، أهرام", "prompt_en": f"Colossal ancient Egyptian sandstone palace colonnade beside the dark Nile under ominous thunderclouds and swirling desert dust storms, clearly visible carved stone columns, strictly no idols, no people, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_nimrod_babylon", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "النمرود، بابل، طغيان، ملك، برج", "prompt_en": f"Towering ancient Babylonian mudbrick and stone fortress rising starkly into dark rolling storm clouds lit by fierce torch fires along the battlements across windswept desert plains, no people, {WRATH_CINEMA_TAIL}"},
    # صرح سليمان لبلقيس (سورة النمل 44): صرح ممرد من قوارير (زجاج صافٍ شفاف يجري الماء تحته فتظنه لجة)
    {"tag": "islamic_bilqis_sheba", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "بلقيس، سبأ، سليمان، صرح، مملكة", "prompt_en": f"Magnificent sunlit royal stone palace terrace floored completely with crystal-clear polished transparent glass panels revealing deep shimmering water flowing directly underneath towering carved limestone arches, no people, {EPIC_CINEMA_TAIL}"},
    # أصحاب الفيل (سورة الفيل): طير أبابيل ترمي بحجارة من سجيل، وفيل ضخم بارك متوقف في وادي محسر الصحراوي
    {"tag": "islamic_ababil_elephant", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "أصحاب الفيل، أبابيل، كعبة، أبرهة، مكة", "prompt_en": f"Apocalyptic darkened Makkah desert canyon sky filled with immense swarms of swift dark birds diving rapidly through turbulent crimson-lit dust clouds raining small blazing baked-clay stones down upon barren shattered desert ground, no people, {WRATH_CINEMA_TAIL}"},
    # أهل الكهف (سورة الكهف 17-18): الشمس تزاور ذات اليمين وتقرض ذات الشمال، وكلب باسط ذراعيه بالوصيد (بفناء/عتبة الكهف)، ولا يظهر الفتية مطلقاً
    {"tag": "islamic_cave_sleepers", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "أهل الكهف، كهف، كلب، شمس، غار", "prompt_en": f"Massive ancient rocky mountain cave opening in rugged sunlit desert cliffs as warm golden sunbeams slant obliquely past the rocky mouth without penetrating deep into the dark interior, a calm loyal brown guard dog lying flat with its forelegs stretched out forward at the cave threshold (al-wasid), strictly zero humans, {EPIC_CINEMA_TAIL}"},
    # انشقاق البحر لموسى (طه 77 + الشعراء 63): فكان كل فرق كالطود العظيم، وبينهما طريق يَبَساً (جافاً صلباً تماماً لا ماء فيه!)
    {"tag": "islamic_sea_parting", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "موسى، بحر، انشقاق، يقين، نجاة، فرعون", "prompt_en": f"Terrifying awe-inspiring low-angle view looking straight down a wide completely DRY firm sandy seabed corridor (yabasan) split cleanly between two colossal 200-foot vertical towering mountain-like walls of roaring churning ocean water held back on left and right beneath dramatic storm clouds, strictly no people, {WRATH_CINEMA_TAIL}"},
    # سفينة نوح (القمر 13 + هود 42): ذات ألواح ودسر (ألواح خشبية عظيمة ومسامير)، بدون أي أعلام أو رايات أو شعارات، وسط موج كالجبال وعيون الأرض وأمطار السماء
    {"tag": "islamic_ark_flood", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "نوح، سفينة، طوفان، موج، قيامة", "prompt_en": f"Colossal monumental city-sized ancient wooden Ark built visibly of massive dark hand-hewn oak planks and iron nails (alwah wa dusur) riding over mountain-high 150-foot raging black storm waves illuminated vividly by bright jagged silver lightning bolts and torrential deluge rain, strictly bare monumental wooden ship hull with ZERO flags, ZERO banners, ZERO sails with symbols, no rainbow, no people, {WRATH_CINEMA_TAIL}"},
    # عين زمزم (صحيح البخاري): عين ماء تتفجر من رمال وحصى وادي مكة غير ذي زرع محاط بجبال صخرية جرداء
    {"tag": "islamic_desert_spring", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "زمزم، نبع، عين ماء، شفاء، سعي", "prompt_en": f"Pure crystal-clear sparkling natural spring water gushing forcefully upward directly out of dry barren desert sand and dark pebbles in an arid leafless valley surrounded by rugged barren Makkah granite mountains, no grass or forest, no people, {EPIC_CINEMA_TAIL}"},
    # نار إبراهيم (الأنبياء 69): كوني برداً وسلاماً — حطب ملتهب ينطفئ ويصبح آمناً بارداً بضباب أبيض لطيف بارد وهواء هادئ (بدون أسطورة الورود الحمراء!)
    {"tag": "islamic_fire_to_roses", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إبراهيم، بردا وسلاما، نار، سلام، طمأنينة", "prompt_en": f"Dramatic peaceful scene of a vast pit of dark charred embers where roaring fierce flames suddenly die down and turn completely cool, harmless and serene, replaced by gentle cool silver mist and calm refreshing morning light floating softly over harmless grey ashes, strictly zero people, {EPIC_CINEMA_TAIL}"},
    # جب يوسف (يوسف 10-15): بئر صحراوية قديمة عميقة في أرض قفر بعيدة على طريق القوافل
    {"tag": "islamic_stone_well", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "يوسف، بئر، جب، صحراء، صبر", "prompt_en": f"Deep ancient weathered desert stone well opening surrounded by barren windswept sand dunes and rocky desert ridges beneath dramatic twilight clouds, ominous lonely depth, no people, {EPIC_CINEMA_TAIL}"},
    # تابوت موسى في اليم (طه 39): صندوق خشبي مقير محكم يجري بهدوء في مياه النيل المحاطة بالقصب فجراً
    {"tag": "islamic_river_basket", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "موسى، تابوت، صندوق، نيل، نهر، حفظ", "prompt_en": f"Small sealed woven reed chest drifting steadily along a wide calm misty Nile river between tall swaying riverbank reeds at early blue dawn, no people, {EPIC_CINEMA_TAIL}"},
]

ISLAMIC_COSMIC_WRATH_HELLFIRE = [
    {"tag": "islamic_hellfire_black_darkness", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "جهنم، سوداء مظلمة، شهيق، زفير، تغيظ، تفور، قعر، هاوية، سقر", "prompt_en": f"Nightmarish bottomless abyss of Hellfire burned black with monstrous roaring walls of blackened dark-crimson flame and intensely glowing molten ember fissures boiling like a raging beast, fiery rim-lighting revealing jagged obsidian rock and thick ash smoke clearly, zero people, {WRATH_CINEMA_TAIL}"},
    # المرسلات 32-33: إنها ترمي بشرر كالقصر كأنه جمالت صفر + الواقعة 43: وظل من يحموم
    {"tag": "islamic_hellfire_sparks_smoke", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "شرر كالقصر، جمالت صفر، ظل ذي ثلاث شعب، يحموم، دخان، لهب، مرسلات، واقعة", "prompt_en": f"Terrifying apocalyptic inferno sky choked by a colossal pitch-black three-branched storm column of suffocating scalding Yahmum smoke while castle-sized glowing tawny-amber fire sparks erupt upward like herds of giant dark-yellow sparks from the roaring fiery chasm below, clearly visible fiery contrast, zero people, {WRATH_CINEMA_TAIL}"},
    # الحاقة 30-32: خذوه فغلوه ثم الجحيم صلوه ثم في سلسلة ذرعها سبعون ذراعاً فاسلكوه
    {"tag": "islamic_hellfire_chains_abyss", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "عذاب النار، جهنم، سلاسل، أغلال، سبعون ذراعا، جحيم، سقر، هاوية، معذبين", "prompt_en": f"Horrifying terrifying pit of Hellfire where hideous charred disfigured condemned disbelievers in tattered blackened tar garments are bound in colossal 70-cubit red-hot glowing iron chains and heavy iron neck collars, dragged in agony across scorched rocks beneath roaring walls of black-crimson inferno fire and choking ash smoke, intense glowing firelight illuminating the horror clearly, {WRATH_CINEMA_TAIL}"},
    # المؤمنون 104: تلفح وجوههم النار وهم فيها كالحون + إبراهيم 50: سرابيلهم من قطران وتغشى وجوههم النار + الحج 21: ولهم مقامع من حديد
    {"tag": "islamic_hellfire_faces_tar", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "تلفح وجوههم النار، كالحون، سرابيلهم من قطران، حميم، مقامع، حديد، عذاب الكفار", "prompt_en": f"Terrifying horror inside Hellfire depicting hideous scorched condemned disbelievers clad completely in boiling black liquid pitch and tar garments with blackened grimacing agonized faces seared by blasts of crimson inferno fire, scalding boiling liquid pouring amidst massive glowing iron maces and flying sparks, vivid horror visibility, {WRATH_CINEMA_TAIL}"},
    # الصافات 64-66 + الدخان 43-46: شجرة الزقوم تخرج في أصل الجحيم طلعها كأنه رؤوس الشياطين + كالمهل يغلي في البطون
    {"tag": "islamic_hellfire_zaqqum_boiling", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "زقوم، شجرة الزقوم، حميم، مهل، غليان، نار، جحيم، عذاب", "prompt_en": f"Nightmarish chasm at the very bottom root of Hellfire lit by fierce crimson lava glow where the horrifying gnarled charred-black thorny Zaqqum tree grows with grotesque monstrous devil-head fruits glowing with embers beside violently boiling rivers of molten black Muhl oil and scalding steam, {WRATH_CINEMA_TAIL}"},
    # الهمزة 8-9: إنها عليهم مؤصدة في عمد ممددة + غساق وزمهرير
    {"tag": "islamic_hellfire_gates_zamharir", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "أبواب جهنم، مؤصدة، عمد ممددة، زمهرير، غساق، همزة، حطمة", "prompt_en": f"Colossal terrifying black iron-forged vault gates of Hellfire slamming shut forever locked behind towering pillars of glowing red-hot iron over roaring crushing flames and swirling freezing black ash mist, fiery glow illuminating iron details clearly, {WRATH_CINEMA_TAIL}"},
    # الأنبياء 96 + الكهف 98: فُتحت يأجوج ومأجوج وهم من كل حدب ينسلون بعد اندكاك الردم
    {"tag": "islamic_yajuj_majuj_swarm", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "wind", "keywords_ar": "يأجوج ومأجوج، السد، من كل حدب ينسلون، ردم، كفار، شر، خراب", "prompt_en": f"Apocalyptic terrifying horde of grotesque hideous wicked corrupted legions swarming down relentlessly from every high jagged mountain slope in endless dark silhouettes beneath storm-lit crimson clouds after a colossal breached iron-and-copper barrier wall crumbles into dust, {WRATH_CINEMA_TAIL}"},
    # الأعراف / يونس 90: انطباق البحر على فرعون وجنوده المدججين بالحديد في قاع البحر
    {"tag": "islamic_pharaoh_army_drowning", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "flood", "keywords_ar": "فرعون، جنود فرعون، غرق، يم، طاغية، كفار، موسى", "prompt_en": f"Cataclysmic terrifying ocean collapse as two 200-foot vertical black walls of raging sea water crash together violently over Pharaoh's panicked war chariots and armored evil army in the deep seabed abyss amidst blinding lightning bolts and roaring white sea foam, {WRATH_CINEMA_TAIL}"},
    # الرحمن 37 + الانشقاق: فإذا انشقت السماء فكانت وردة كالدهان
    {"tag": "islamic_cosmic_explosion", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "انفجار كوني، يوم القيامة، انشقاق السماء، وردة كالدهان، مجرة، نفخ في الصور", "prompt_en": f"Apocalyptic cosmic cataclysm tearing the sky wide apart like swirling crimson molten red oil (wardatan ka-dihan), colossal crimson and molten-gold cosmic shockwaves ripping open dark heavens amidst shattering stars and blazing plasma arcs, {WRATH_CINEMA_TAIL}"},
    # التكوير 2 + الانفطار 2: وإذا النجوم انكدرت وإذا الكواكب انتثرت
    {"tag": "islamic_stars_planets_collision", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "تصادم النجوم، تصادم الكواكب، انكدرت، انتثرت، نيازك، شهب، قيامة", "prompt_en": f"Terrifying cosmic end-of-days cataclysm where dying stars darken and fall scattering wildly like dispersed beads across pitch-black space, raining blazing meteor fireballs downward toward a storm-lit earth horizon, {WRATH_CINEMA_TAIL}"},
    # التكوير 1: إذا الشمس كورت (تلف وتظلم ويذهب ضوؤها)
    {"tag": "islamic_solar_flare_collapse", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "تكوير الشمس، شمس، لهب كوني، قيامة", "prompt_en": f"Terrifying view of a colossal dying sun collapsing inward, rolling up and dimming rapidly as violent crimson plasma flares fade into dark ash across cosmic space, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_volcano_eruption", "scope": "islamic", "kind": "world", "audio_profile": "volcano", "keywords_ar": "براكين، بركان، حمم، نار، سُجرت، غضب، عذاب، زلزال", "prompt_en": f"Cataclysmic supervolcano explosion blowing apart a jagged mountain peak, shooting thousand-foot fountains of bright orange molten magma into towering ash plumes struck repeatedly by bright volcanic lightning bolts, {WRATH_CINEMA_TAIL}"},
    # الزلزلة 1-2: إذا زلزلت الأرض زلزالها وأخرجت الأرض أثقالها
    {"tag": "islamic_earthquake_earth_split", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "زلزال، زلازل، انشقاق الأرض، خسف، زلزلت الأرض، أخرجت أثقالها، قيامة", "prompt_en": f"Terrifying mega-earthquake violently shaking and ripping barren rocky ground wide open into a smoking bottomless glowing fissure chasm as colossal stone cliffs and rock slabs heave upward and plunge into roaring dust clouds under storm clouds, strictly no modern cities or highways, {WRATH_CINEMA_TAIL}"},
    # القارعة 5 + الواقعة 5-6: وتكون الجبال كالعهن المنفوش، وبست الجبال بساً فكانت هباءً منبثاً
    {"tag": "islamic_mountains_crumbling", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "دك الجبال، جبال تدك دكا، العهن المنفوش، بس، نسفت، هباء منبثا، قيامة", "prompt_en": f"Colossal towering granite mountain range violently crumbling into powder and blowing away like weightless carded colored wool (al-'ihn al-manfush) into drifting billowing dust clouds and scattered ash against a dramatic storm-lit sky, {WRATH_CINEMA_TAIL}"},
    # التكوير 6 + الانفطار 3: وإذا البحار سجرت وإذا البحار فجرت
    {"tag": "islamic_tsunami_boiling_seas", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "تسونامي، بحار، موج كالجبال، تفجير البحار، تسجير، فيضان، غرق", "prompt_en": f"Terrifying monstrous 300-foot dark ocean tsunami wave mountain-high crashing down with apocalyptic force across boiling fiery seas erupting with blinding jagged lightning bolts and roaring horizon steam and fire, {WRATH_CINEMA_TAIL}"},
    # الحاقة 6-7 + الذاريات 41: ريح صرصر عاتية + الريح العقيم + النخل الخاوية
    {"tag": "islamic_super_tornado_hurricane", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "أعاصير، إعصار، ريح عقيم، عاد، عاصفة، دمار، صرصر", "prompt_en": f"Colossal mile-wide dark supercell windstorm vortex tearing violently from menacing storm clouds across shattered desert plains, uprooting boulders and ancient hollow fallen date-palm trunks (a'jaz nakhl khawiyah) with bright lightning flashing inside the funnel, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_thunderstorm_saiqah", "scope": "islamic", "kind": "world", "audio_profile": "thunder", "keywords_ar": "عاصفة رعدية، صاعقة، برق، رعد، صيحة، ثمود، مدين، إنذار", "prompt_en": f"Violent terrifying supercell thunderstorm with blinding jagged fork lightning bolts striking jagged rocky desert cliffs repeatedly amidst torrential windblown rain and churning dark storm clouds, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_blizzard_hailstorm", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "عواصف ثلجية، ثلج، برد، زمهرير، رياح عاتية، شتاء، خندق", "prompt_en": f"Fierce howling frozen blizzard hurricane blasting blinding freezing snow squalls violently sideways across jagged icy obsidian cliffs under storm-lit skies, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_sandstorm_sarsar", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "عاصفة رملية، صرصر، ريح عاتية، غبار، صحراء، عاد، هلاك", "prompt_en": f"Towering apocalyptic thousand-foot wall of amber-dark desert sandstorm haboob swallowing daylight as violent howling gale winds rip across barren desert canyons and uprooted hollow palm trunks, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_kingdom_ruins_collapse", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "انهيار مدن، ممالك، إرم، دمار، آثار، عاقبة الظالمين، قرية", "prompt_en": f"Cataclysmic earthquake collapsing monumental ancient carved stone city pillars and palaces crashing down in blinding clouds of dust amidst storm lightning and collapsing desert cliffs, {WRATH_CINEMA_TAIL}"},
]

ISLAMIC_PROPHETS_QURAN_CONQUESTS = [
    # القمر 1 + صحيح البخاري: انشق القمر فرقتين فرأوا حراء بينهما (نصف عن يمين جبل حراء ونصف عن يساره فوق مكة ليلاً)
    {"tag": "islamic_moon_splitting", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "انشقاق القمر، القمر، معجزة، محمد، مكة، سماء، ليل، حراء", "prompt_en": f"Dramatic clear starry night sky above the dark jagged rocky summit of Mount Hira in Makkah: the luminous silver full moon directly behind and above the mountain peak splits cleanly into two distinct halves with the rocky peak of Mount Hira clearly seen standing right between the two halves (one half on the left of the peak, one half on the right), silver moonlight illuminating barren desert mountains below, {EPIC_CINEMA_TAIL}"},
    # الحجر 26 + الصافات 11: طين لازب وصلصال من حمأ مسنون
    {"tag": "islamic_adam_clay_garden", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "آدم، خلق، طين، صلصال، بداية الخلق", "prompt_en": f"Pure primeval valley where soft morning sunlight rays fall gently onto glistening dark wet molded river clay and dark earthen soil beside clear flowing springs and ancient trees, strictly zero human figures or hands, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_idris_celestial_wisdom", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إدريس، مكانا عليا، فلك، نجوم، سماء", "prompt_en": f"Soaring aerial view high above sunlit silver clouds ascending toward deep starry heavens, {EPIC_CINEMA_TAIL}"},
    # الفجر 6-8: إرم ذات العماد (أعمدة حجرية عظيمة وسط رياح وعواصف رملية في الأحقاف)
    {"tag": "islamic_hud_wind_columns", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "هود، عاد، إرم ذات العماد، عماد، ريح، أحقاف", "prompt_en": f"Colossal ancient towering carved sandstone pillars of Iram standing starkly in a darkened red desert canyon as ferocious howling desert sandstorms tear violently between the mighty columns, {WRATH_CINEMA_TAIL}"},
    # الأعراف 73-74: ثمود ينحتون من الجبال بيوتاً (مدائن الحجر)، وصخرة تنفلق وناقة تشرب من الماء (بلا أي بشر)
    {"tag": "islamic_salih_stone_camel", "scope": "islamic", "kind": "world", "audio_profile": "earthquake", "keywords_ar": "صالح، ثمود، الحجر، صخرة، ناقة، جبل، بيوت منحوتة", "prompt_en": f"Monumental ancient rock-cut facades carved into towering weathered Hegra sandstone cliffs under dramatic storm clouds beside a massive split desert boulder and a clear desert spring where a solitary natural Arabian she-camel drinks calmly, {EPIC_CINEMA_TAIL}"},
    # هود 82: جعلنا عاليها سافلها وأمطرنا عليها حجارة من سجيل منضود مسومة
    {"tag": "islamic_lut_upside_stones", "scope": "islamic", "audio_profile": "earthquake", "keywords_ar": "لوط، سجيل، حجارة، سدوم، عذاب، فجر", "prompt_en": f"Ominous dawn storm sky raining blazing meteors and marked baked-clay fire-stones streaking violently down onto desolate upturned shattered stone ruins turned upside down beside a dead dark sea, clearly visible firelight, {WRATH_CINEMA_TAIL}"},
    # الأنعام 76-78: جن عليه الليل فرأى كوكباً ثم القمر بازغاً ثم الشمس بازغة — تأمل إبراهيم في أفول الأجرام السماوية
    {"tag": "islamic_ibrahim_stars_moon_sun", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "إبراهيم، كوكب، قمر، شمس، أفول، تفكر، توحيد", "prompt_en": f"Dramatic silent desert mountain horizon at twilight showing a brilliant star fading, a setting silver moon, and a rising golden sun over rugged barren valleys, {EPIC_CINEMA_TAIL}"},
    # البقرة 260: فصرهن إليك ثم اجعل على كل جبل منهن جزءاً ثم ادعهن يأتينك سعياً
    {"tag": "islamic_ibrahim_birds_four_hills", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "إبراهيم، طيور، أربعة، جبال، إحياء، يقين", "prompt_en": f"Four towering misty barren mountain peaks separated by deep valleys as four birds fly swiftly in straight flight through golden morning sunbeams over the mountain ridges, {EPIC_CINEMA_TAIL}"},
    # يوسف 4: إني رأيت أحد عشر كوكباً والشمس والقمر
    {"tag": "islamic_yusuf_dream_stars", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "يوسف، رؤيا، أحد عشر كوكبا، شمس، قمر، سماء", "prompt_en": f"Deep cosmic night sky where eleven luminous glowing celestial planets, a silver crescent moon and a radiant golden sun align in deep space above dark desert mountains, {EPIC_CINEMA_TAIL}"},
    # يوسف 47-55: سبع سنبلات خضر وخزائن مصر والقمح
    {"tag": "islamic_yusuf_egypt_granaries", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "يوسف، مصر، سنابل، خزائن الأرض، قمح، سبع سنين", "prompt_en": f"Grand ancient stone courtyard storehouses overflowing with golden sheaves of ripe wheat and seven lush green wheat stalks swaying beside Nile canals and sunlit green fields, {EPIC_CINEMA_TAIL}"},
    # ص 42: اركض برجلك هذا مغتسل بارد وشراب (نبع ماء بارد صافي من الصخر في صحراء جرداء)
    {"tag": "islamic_ayyub_healing_spring", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "أيوب، صبر، مغتسل بارد، شراب، شفاء، عين ماء، رحمة", "prompt_en": f"Pure crystal-clear icy turquoise spring water gushing up fresh directly from dark desert bedrock surrounded by cool morning mist and wild desert rocks, {EPIC_CINEMA_TAIL}"},
    # طه 10-12 + ابن كثير: شجرة خضراء تتوهج فيها نار ساطعة في وادي طوى عند جبل الطور ليلاً، كلما زادت النار عظمة زادت الشجرة خضرة
    {"tag": "islamic_musa_burning_bush_tur", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "موسى، طور، طوى، شجرة، نار، نور، وحي", "prompt_en": f"Silent rocky valley at Mount Sinai at cold night where a solitary lush vibrant green desert bush glows intensely with bright pure golden-white firelight without burning or scorching a single green leaf, awe-inspiring silence, {EPIC_CINEMA_TAIL}"},
    # طه 66 + الأعراف 107: ثعبان عظيم مبين يلقف ما يأفكون من الحبال والعصي الخشبية الملقاة على أرض البلاط الفرعوني
    {"tag": "islamic_musa_staff_serpent", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "موسى، عصا، حية، ثعبان، سحرة، برهان، معجزة", "prompt_en": f"Grand ancient Egyptian stone palace courtyard floor lit by dramatic sunbeams as a colossal real giant golden-scaled serpent slithers swiftly across the stone floor swallowing scattered wooden rods and ropes amidst rising dust, strictly zero human faces or bodies, {WRATH_CINEMA_TAIL}"},
    # البقرة 60 + الأعراف 160: فانفجرت منه اثنتا عشرة عينا (12 نبعاً صافياً يتفجر من صخرة حجرية واحدة في الصحراء)
    {"tag": "islamic_musa_twelve_springs", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "موسى، اثنتا عشرة عينا، حجر، ماء، نبع، صحراء، سقيا", "prompt_en": f"Massive desert granite boulder splitting cleanly as twelve distinct crystal-clear water springs gush forcefully out from twelve fissures in the rock and flow into twelve bright sparkling streams across warm Sinai desert sands, {EPIC_CINEMA_TAIL}"},
    # البقرة 57 + الصحيحين: تظليل الغمام ونزول المن (ندى أبيض حلو على الحجارة والنبات فجراً) والسلوى (طيور السمان)
    {"tag": "islamic_musa_manna_salwa", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "من وسلوى، طيور، ندى، رزق، غمام", "prompt_en": f"Tranquil barren Sinai desert valley shaded from above by soft white drifting clouds at dawn while pure white glistening morning manna dew coats desert shrubs and flocks of gentle quail birds glide low over the desert floor, {EPIC_CINEMA_TAIL}"},
    # الكهف 60-65: مجمع البحرين + حوت يتخذ سبيله في البحر سرباً + سفينة خشبية بسيطة بدون أعلام
    {"tag": "islamic_khidr_two_seas", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "الخضر، موسى، مجمع البحرين، بحران، سفينة", "prompt_en": f"Aerial breathtaking shot of two vast oceans meeting cleanly side by side—one deep dark sapphire and one emerald turquoise—with a small weathered bare wooden boat gliding along the clear dividing current line between them, strictly zero flags, {EPIC_CINEMA_TAIL}"},
    # سبأ 10 + الأنبياء 80: الجبال تسبح والطيور أوّبي، وألان له الحديد يلين ويتشكل دون نار، ودروع سابغات
    {"tag": "islamic_dawud_iron_mountains", "scope": "islamic", "kind": "world", "audio_profile": "birds", "keywords_ar": "داود، تسبيح الجبال، أوبي، طير، حديد", "prompt_en": f"Majestic towering granite mountain peaks glowing in dawn light surrounded by circling flocks of birds over echoing canyon valleys, while glistening pliable dark metal chains and interwoven iron mail links rest cleanly on a rocky stone ledge below without fire or hands, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sulaiman_glass_palace", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "سليمان، صرح ممرد، قوارير، زجاج، سمك، ماء", "prompt_en": f"Monumental royal stone palace hall floored completely with crystal-clear polished glass panels revealing deep ocean water and swimming fish flowing underneath towering stone arches, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_sulaiman_ant_valley", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "سليمان، وادي النمل، نملة، مساكن", "prompt_en": f"Wild sunlit canyon valley floor seen from a dramatic low macro perspective showing natural earthen ant-hill paths and shimmering morning dew on tall wild grass swaying in wind, {EPIC_CINEMA_TAIL}"},
    # الصافات 142 + الأنبياء 87: ظلمات ثلاث (ظلمة الليل وظلمة البحر وظلمة بطن الحوت)
    {"tag": "islamic_yunus_whale_depths", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "يونس، ذو النون، حوت، ظلمات ثلاث، بحر", "prompt_en": f"Deep terrifying stormy sapphire ocean abyss at night pierced by a silver moonlight shaft illuminating a colossal dark leviathan whale swimming through deep turbulent underwater currents beneath crashing surface waves, {WRATH_CINEMA_TAIL}"},
    # البقرة 259: قرية خاوية على عروشها (سقوفها مهدمة تحت جدرانها) ثم تنبت الحياة والمطر حولها
    {"tag": "islamic_uzair_hundred_years", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "عزير، مائة عام، قرية خاوية، تين، عنب", "prompt_en": f"Ancient ruined stone village whose fallen roofs lie collapsed beneath crumbling walls overgrown with silent vines, gradually illuminated by golden sunrise mist as green fig branches sway in dawn wind, {EPIC_CINEMA_TAIL}"},
    # آل عمران 37: كلما دخل عليها زكريا المحراب وجد عندها رزقاً (فاكهة الشتاء والصيف)
    {"tag": "islamic_zakariya_mihrab_light", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "زكريا، محراب، رزق، فاكهة، رمان، تين", "prompt_en": f"Tranquil sunlit carved limestone temple sanctuary alcove (mihrab) bathed in golden morning light shafts with woven baskets of fresh figs, pomegranates and grapes resting on clean stone steps, {EPIC_CINEMA_TAIL}"},
    # مريم 23-25: جذع النخلة + السري (جدول ماء عذب يجري تحتها) + تساقط الرطب الجني
    {"tag": "islamic_maryam_palm_dates", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "مريم، نخلة، رطب جني، سري، عيسى", "prompt_en": f"Tall solitary desert date palm tree in a silent barren valley gently swaying in morning breeze dropping fresh ripe golden dates downward above a pure crystal-clear narrow brook (sariy) flowing directly beneath its roots, {EPIC_CINEMA_TAIL}"},
    # المائدة 112-115: مائدة من السماء عليها طعام طاهر في أرض زيتون مفتوحة بلا أي صلبان أو رموز مسيحية
    {"tag": "islamic_isa_table_heaven", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "عيسى، مائدة من السماء، نور، بركة", "prompt_en": f"Serene ancient olive grove terrace at dawn bathed in warm golden sunlight descending through parted clouds over a clean bare wooden and stone table with fresh flatbread, fish and figs, strictly zero religious symbols or crosses, {EPIC_CINEMA_TAIL}"},
    # الكهف 96: بين الصدفين (جبلين متقابلين) زبر الحديد المرصوصة وعليها النحاس المذاب (القطر)
    {"tag": "islamic_dhul_qarnayn_iron_wall", "scope": "islamic", "kind": "world", "audio_profile": "volcano", "keywords_ar": "ذو القرنين، السدين، يأجوج ومأجوج، زبر الحديد، نحاس، ردم", "prompt_en": f"Colossal monumental barrier wall completely sealing a narrow mountain pass between two towering steep sheer granite mountain cliffs, constructed visibly from giant dark stacked iron blocks fused together by glowing streams of poured molten copper (qitr), beneath ominous storm clouds, {WRATH_CINEMA_TAIL}"},
    # سبأ 15-16: سد مأرب ينهار بسيل العرم فيدمر الجنتين إلى أثل وخمط وسدر قليل
    {"tag": "islamic_saba_gardens_dam", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "سبأ، سد مأرب، سيل العرم، جنتين، فيضان", "prompt_en": f"Massive ancient stone mountain dam bursting open under dark storm clouds as ferocious muddy torrential floodwaters roar violently down a rocky canyon valley sweeping away terraced orchards, {WRATH_CINEMA_TAIL}"},
    # الأعراف 163: قرية حاضرة البحر تأتيهم حيتانهم يوم سبتهم شرعاً (تطفو ظاهرة قريبة من الساحل)
    {"tag": "islamic_sabbath_fishers", "scope": "islamic", "kind": "world", "audio_profile": "flood", "keywords_ar": "أصحاب السبت، صيد، سمك، حيتان، بحر", "prompt_en": f"Rocky coastal sea cove under ominous dawn clouds where dark ocean waves crash against ancient stone seawalls teeming near the surface with countless leaping large silver fish, {EPIC_CINEMA_TAIL}"},
    # القصص 81: فخسفنا به وبداره الأرض — قصر وكنوز ذهبية ثقيلة تهوي في خسف وانشقاق أرضي مريع
    {"tag": "islamic_qarun_swallowed_earth", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "earthquake", "keywords_ar": "قارون، كنوز، مفاتيح، خسف، أرض، غرور", "prompt_en": f"Opulent ancient stone palace piled with overflowing heavy golden treasure chests violently splitting apart and plunging straight down into a smoking bottomless earthquake chasm tearing the earth open amidst falling masonry and blinding dust clouds, {WRATH_CINEMA_TAIL}"},
    # الكهف 40-42: حسبان من السماء (صواعق وعاصفة تترك البستان صعيداً زلقاً خاوياً على عروشه)
    {"tag": "islamic_owner_two_gardens", "scope": "islamic", "kind": "world", "audio_profile": "thunder", "keywords_ar": "صاحب الجنتين، عنب، نخيل، حسبان، بستان", "prompt_en": f"Lush vineyard orchard suddenly struck by ferocious black storm winds and blinding lightning bolts leaving flattened trellises and barren slippery muddy soil on the horizon, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_badr_angel_aid", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة بدر، بدر، نصر، مدد، فرقان", "prompt_en": f"Sweeping desert plain of Badr at breaking dawn as bright pillars of natural morning light pierce parted clouds amidst windblown sand and fluttering green-ivory cloth banners, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_uhud_mountain_archers", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة أحد، جبل أحد، ثبات", "prompt_en": f"Majestic towering rose-red Mount Uhud rising starkly over Madinah desert plains bathed in dusty dawn light with swirling windblown sand, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_khandaq_trench_storm", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "غزوة الخندق، الأحزاب، خندق، ريح، حصار", "prompt_en": f"Deep rocky defensive trench cut across volcanic basalt ground at night as violent freezing gale winds scatter blazing embers from deserted campfires beneath stormy skies, {WRATH_CINEMA_TAIL}"},
    {"tag": "islamic_hudaybiyyah_tree_oath", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "الحديبية، شجرة، صلح، سكينة", "prompt_en": f"Ancient solitary acacia tree in a serene sun-drenched desert plain bathed in calm golden afternoon light shafts with gentle dust motes, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_fath_makkah_banners", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "فتح مكة، مكة، مشاعل، نصر", "prompt_en": f"Breathtaking night panorama of rugged dark mountain ridges around Makkah glowing with thousands of distant warm torch fires under starry sky toward dawn, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_qadisiyyah_yarmouk_conquests", "scope": "islamic", "kind": "world", "audio_profile": "wind", "keywords_ar": "الفتوحات، اليرموك، القادسية، رايات، عدل", "prompt_en": f"Vast sweeping plains and canyon valley at fiery sunrise with tall dark-emerald and ivory silk banners fluttering in gale wind over swirling horizon dust, {EPIC_CINEMA_TAIL}"},
    # الإسراء: ساحة المسجد الأقصى والصخرة العتيقة ليلاً تحت السماء الصافية بدون معالم محدثة وبلا أي دابة/براق مجسدة
    {"tag": "islamic_isra_buraq_jerusalem", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "الإسراء والمعراج، المسجد الأقصى، قدس، سماء", "prompt_en": f"Breathtaking serene moonlit aerial view of the ancient carved limestone terrace and rugged sacred bedrock plateau of Al-Aqsa Sanctuary in historic Jerusalem shining peacefully under a deep starry night sky, strictly zero winged creatures, {EPIC_CINEMA_TAIL}"},
    # سدرة المنتهى (النجم 14-16 + الصحيحين): شجرة سدر عظيمة فوق السماء السابعة يغشاها من نور الجلال وألوان لا توصف (بدون أي ملائكة أو وجوه)
    {"tag": "islamic_sidrat_al_muntaha", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "سدرة المنتهى، سماء سابعة، جنة المأوى، لؤلؤ", "prompt_en": f"Transcendent breathtaking cosmic canopy of an immense radiant sidr (lote) tree high above sunlit celestial clouds shrouded in shimmering iridescent golden, emerald and pearl light rays beneath infinite stars, strictly zero human figures or winged beings, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_quran_night_qadr", "scope": "islamic", "kind": "world", "audio_profile": "none", "keywords_ar": "ليلة القدر، سلام، فجر، قرآن، رمضان، رحمة", "prompt_en": f"Ultra-serene luminous crystal-clear night sky pouring gentle silver starlight down upon tranquil olive groves and calm waters until serene golden dawn breaks on the horizon, {EPIC_CINEMA_TAIL}"},
    {"tag": "islamic_grave_garden_light", "scope": "islamic", "kind": "world", "audio_profile": "water_spring", "keywords_ar": "القبر، روضة من رياض الجنة، برزخ، نور", "prompt_en": f"Dark silent stone chamber opening onto an infinite glowing green valley filled with flowing clear spring water and radiant golden sunlight beams, {EPIC_CINEMA_TAIL}"},
    # الصراط (الصحيحين): جسر أدق من الشعر وأحد من السيف ممدود على متن جهنم، وعليه كلاليب حديدية متوهجة كشوك السعدان
    {"tag": "islamic_sirat_bridge_light", "scope": "islamic", "kind": "world", "allow_disbelievers_torment": True, "audio_profile": "hellfire", "keywords_ar": "الصراط، يوم القيامة، حشر، جهنم", "prompt_en": f"Terrifying razor-thin luminous metallic bridge spanning straight across a bottomless fiery chasm of Hellfire filled with black swirling smoke, massive jagged red-hot iron hooks (kalalib) jutting along the sides over roaring crimson inferno sparks surging from below, clearly lit by fireglow, strictly zero righteous figures, {WRATH_CINEMA_TAIL}"},
]

ROMANCE_DAMASCUS_SCENES = [
    {"tag": "romance_damascus_rain_alley", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "دمشق القديمة، حارة، مطر، ياسمين، فوانيس", "prompt_en": f"Poetic Old Damascus cobblestone alley during real evening rain, historic limestone arches and wooden Mashrabiya windows glowing with warm brass lanterns, wet white jasmine and crimson Damask roses swaying in rain with rippling puddles, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_damascus_courtyard", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "أرض الديار، دمشق، بحرة، ياسمين، نارنج، مطر", "prompt_en": f"Historic Old Damascus courtyard house at twilight under falling rain, octagonal marble fountain rippling actively with raindrops, swaying bitter-orange trees and jasmine vines beside glowing lanterns reflecting on wet stone tiles, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_rose_arch_rain", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "ورود، أزهار، مطر، قوس، ربيع", "prompt_en": f"Ancient stone garden archway draped in thousands of crimson Damask roses and ivory jasmine blossoms swaying in falling evening rain, warm lantern bokeh lights shimmering through mist, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_puddle_lanterns", "scope": "romance", "kind": "world", "audio_profile": "rain", "keywords_ar": "قطرات، مطر، انعكاس، أضواء، ليل", "prompt_en": f"Low-angle real macro cinema shot of silver raindrops splashing and creating concentric ripples in a wet Old Damascus stone puddle reflecting warm golden lanterns and drifting crimson rose petals, {EPIC_CINEMA_TAIL}"},
    {"tag": "romance_love_fairies_garden", "scope": "romance", "kind": "world", "audio_profile": "none", "keywords_ar": "حديقة، أزهار، ليل، ياسمين، سحر", "prompt_en": f"Mesmerizing twilight rose garden where tiny glowing golden fireflies dance gently amidst swaying Damask roses and drifting petals in soft mist, {EPIC_CINEMA_TAIL}"},
    {"tag": "fx_butterflies_colorful", "scope": "romance", "kind": "overlay", "keywords_ar": "فراشات ملونة، ألوان، أجنحة", "prompt_en": "Multicolored iridescent butterflies in sapphire blue, emerald and gold fluttering actively across the frame trailing fine sparkling dust, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_fairy_lights_dance", "scope": "romance", "kind": "overlay", "keywords_ar": "أضواء سحرية، لمعان، نور", "prompt_en": "Graceful tiny glowing golden light-wisps dancing softly in spiral trails, isolated on a pure solid pitch black background, cinema VFX overlay"},
    {"tag": "fx_romantic_rain_bokeh", "scope": "romance", "kind": "overlay", "keywords_ar": "مطر، أضواء، دمشق، ليل", "prompt_en": "Fine shimmering silver evening rain streaks falling fast illuminated by warm amber floating bokeh droplets, isolated on a pure solid pitch black background, cinema VFX overlay"},
]

KIDS_STORY_ELEMENTS = [
    {"tag": "story_ant_leaf", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "نملة، سليمان، وادي، حشرة، تحذير", "prompt_en": f"Hyper-detailed real macro documentary shot of a glistening brown ant walking steadily along a swaying emerald leaf covered in sparkling morning dewdrops against a sunlit wildflower valley, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_hoopoe_flight", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "هدهد، طير، طيور، سليمان، سبأ، طيران", "prompt_en": f"Photorealistic hoopoe bird with feathered crest flapping its wings and soaring swiftly across a golden sunlit desert oasis and flowing waterfalls, camera tracking flight, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_whale_ocean", "scope": "kids", "kind": "story_elem", "audio_profile": "flood", "keywords_ar": "حوت، يونس، أعماق، تسبيح، بحر", "prompt_en": f"Real colossal gentle whale swimming gracefully through deep luminous turquoise ocean waters pierced by shimmering silver light shafts and drifting underwater bubbles, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_elephants_valley", "scope": "kids", "kind": "story_elem", "audio_profile": "wind", "keywords_ar": "فيل، أبرهة، طير أبابيل، كعبة، حماية", "prompt_en": f"Real majestic elephant walking slowly and pausing in a vast golden desert canyon beneath moving sunlit clouds and flocks of birds soaring high above, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_crow_hillside", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "غراب، تعلم، تراب، جبل، صخور", "prompt_en": f"Real sleek black crow landing softly and hopping on rocky hillside moss overlooking a misty mountain valley and flowing waterfall at dawn, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_kitten_fountain", "scope": "kids", "kind": "story_elem", "audio_profile": "water_spring", "keywords_ar": "قطة، هرة، رفق، حيوان", "prompt_en": f"Real fluffy tabby kitten lapping water gently beside a rippling carved stone courtyard fountain surrounded by swaying jasmine in warm golden sunbeams, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_songbirds_garden", "scope": "kids", "kind": "story_elem", "audio_profile": "birds", "keywords_ar": "عصفور، نغير، طيور، حديقة، مواساة", "prompt_en": f"Real colorful delicate songbirds hopping and fluttering wings on a sunlit blooming almond branch in a lush flower garden with drifting petals, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_dog_oasis", "scope": "kids", "kind": "story_elem", "audio_profile": "water_spring", "keywords_ar": "كلب، عطشان، بئر، سقيا، كهف، وفي", "prompt_en": f"Real gentle loyal brown dog drinking water beside a cool crystal oasis stone basin shaded by swaying palm trees in warm golden light, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_sheep_meadow", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "غنم، أغنام، بقرة، مرعى، مدين، رعي", "prompt_en": f"Real flock of fluffy white sheep walking and grazing across sunlit emerald hills dotted with swaying wildflowers beneath sweeping mountain peaks, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_camel_canyon", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "ناقة، إبل، جمل، صالح، ثمود، ماء", "prompt_en": f"Real majestic gentle camel walking calmly beside a rippling desert canyon spring pool bathed in warm sunset light, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_wooden_boat", "scope": "kids", "kind": "story_elem", "audio_profile": "flood", "keywords_ar": "قارب، سفينة، خشبة، بحر، الخضر، سفر", "prompt_en": f"Real full-sized weathered bare wooden dhow sailboat gliding smoothly across rippling turquoise ocean waves toward a glowing golden horizon, zero flags, {EPIC_CINEMA_TAIL}"},
    {"tag": "story_fruit_picnic", "scope": "kids", "kind": "story_elem", "audio_profile": "none", "keywords_ar": "طعام، تمر، فاكهة، بسم الله، صدقة، إيثار", "prompt_en": f"Woven baskets overflowing with glistening ripe dates, figs, pomegranates and fresh fruit on a sunlit garden mat beneath swaying olive tree shadows and drifting sunlight motes, {EPIC_CINEMA_TAIL}"},
]

KIDS_CHARACTER_ACTIONS = [
    {"tag": "char_zayd_hook_base", "scope": "kids", "kind": "char_portrait", "role": "boy", "keywords_ar": "زيد، ترويسة، بورتريه، كلام", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_BOY}, blinking naturally and looking warmly at the camera with a gentle natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_nour_hook_base", "scope": "kids", "kind": "char_portrait", "role": "girl", "keywords_ar": "نور، ترويسة، بورتريه، كلام، محجبة", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_NOUR}, blinking naturally and looking warmly at the camera with a sweet natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_hook_base", "scope": "kids", "kind": "char_portrait", "role": "mayar", "keywords_ar": "ميار، ترويسة، بورتريه، كلام، محجبة", "prompt_en": f"Close-up chest-up front-facing live-action cinema portrait of {NATURAL_MAYAR}, blinking naturally and looking warmly at the camera with a cheerful natural smile, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_seashore_play", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "بحر، شاطئ، لعب، رحلة، أمواج، ماء", "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} walking joyfully along a sunlit turquoise seashore beside rolling gentle waves and glowing sunset sky, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_boat_ride", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "قارب، بحر، نهر، رحلة، سفينة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} sitting safely in a wooden boat gliding forward across rippling sunlit turquoise water framed by lush green islands, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_garden_walk", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "مشي، حديقة، بستان، غابة، طريق", "prompt_en": f"Medium wide live-action shot of {NATURAL_BOY}, {NATURAL_NOUR}, and {NATURAL_MAYAR} walking happily along a stone path through a sunlit green forest garden with drifting golden fireflies, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_stargazing_wonder", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "نجوم، سماء، ليل، قمر، تأمل، دهشة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} and {NATURAL_MAYAR} standing on a stone balcony glowing with warm brass lanterns looking up in wonder at a starry night sky, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_sharing_courtyard", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "عطاء، صدقة، مشاركة، بيت، بر، طعام، فاكهة", "prompt_en": f"Warm medium live-action shot of {NATURAL_NOUR} and {NATURAL_MAYAR} happily handing ripe dates and apples to {NATURAL_BOY} in a sunlit blooming stone courtyard, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_zayd_pointing_wonder", "scope": "kids", "kind": "char_action", "role": "boy", "keywords_ar": "زيد، دهشة، إشارة، تأمل، حديقة", "prompt_en": f"Medium live-action shot of {NATURAL_BOY} standing in a sunlit wildflower valley pointing up in wonder toward colorful birds flying beneath cascading waterfalls, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_butterfly_finger", "scope": "kids", "kind": "char_action", "role": "mayar", "keywords_ar": "ميار، فراشة، إصبع، زهور، حديقة، يد", "prompt_en": f"Close-up medium live-action shot of {NATURAL_MAYAR} smiling with pure joy as a shimmering butterfly lands delicately on her outstretched fingertip amidst blooming garden flowers, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_kids_playing_birds", "scope": "kids", "kind": "char_action", "role": "all", "keywords_ar": "طيور، عصافير، لعب، يد، حديقة، رفق", "prompt_en": f"Heartwarming medium live-action shot of {NATURAL_BOY} and {NATURAL_NOUR} gently extending their hands in a sunlit flower meadow as colorful little songbirds flutter joyfully around their fingers, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_mayar_react_garden", "scope": "kids", "kind": "char_action", "role": "mayar", "keywords_ar": "ميار، ابتسامة، زهور، فراشات، حديقة", "prompt_en": f"Medium live-action shot of {NATURAL_MAYAR} smiling joyfully while watching shimmering butterflies flutter around blooming garden flowers in golden sunbeams, {CHAR_CINEMA_TAIL}"},
    {"tag": "char_nour_courtyard_bloom", "scope": "kids", "kind": "char_action", "role": "girl", "keywords_ar": "نور، تأمل، حديقة، بستان، هدوء", "prompt_en": f"Medium live-action shot of {NATURAL_NOUR} sitting gracefully on a sunlit wooden bench overlooking a blooming green orchard and clear brook, {CHAR_CINEMA_TAIL}"},
]


def _load_gemini_catalog_items() -> list[dict]:
    if not GEMINI_CATALOG_FILE.exists():
        return []
    try:
        data = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
        items = data.get("items", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        return [it for it in items if isinstance(it, dict) and it.get("tag") and it.get("prompt_en")]
    except Exception:
        return []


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
        str(topic.get("series", "")), str(topic.get("title", "")),
        str(topic.get("lesson", "")), str(topic.get("plot_hint", "")), str(topic.get("setting", "")),
    ]).lower()
    matched = []
    for item in all_items:
        if item.get("scope") == "romance" or item.get("kind") == "char_portrait":
            continue
        kws = [k.strip().lower() for k in re.split(r"[،,]+", item.get("keywords_ar", "")) if k.strip()]
        if any(kw in text_blob for kw in kws):
            matched.append(item["tag"])
    return matched[:6] if matched else ["world_enchanted_forest"]


def build_manifest() -> dict:
    all_items = (
        SHARED_WORLDS + SHARED_FX_OVERLAYS + ISLAMIC_ARCHIVE_WORLDS + ISLAMIC_COSMIC_WRATH_HELLFIRE
        + ISLAMIC_PROPHETS_QURAN_CONQUESTS + ROMANCE_DAMASCUS_SCENES + KIDS_STORY_ELEMENTS + KIDS_CHARACTER_ACTIONS
    )
    seen_tags = {it["tag"] for it in all_items}
    gemini_items = _load_gemini_catalog_items()
    for g_it in gemini_items:
        if g_it["tag"] not in seen_tags:
            all_items.append(g_it)
            seen_tags.add(g_it["tag"])

    topic_coverage = {t["id"]: {"title": t.get("title", ""), "recommended_tags": _map_topic_to_tags(t, all_items)} for t in _load_kids_topics()}
    existing_bank = {}
    if BANK_STATE_FILE.exists():
        try:
            existing_bank = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8")).get("clips", {})
        except Exception:
            existing_bank = {}
    pending = [it["tag"] for it in all_items if it["tag"] not in existing_bank]

    manifest = {
        "version": 11,
        "total_clips": len(all_items),
        "gemini_custom_count": len(gemini_items),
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
    print(f"✅ تم تدقيق وفحص {len(m['kids_65_coverage'])} قصة + الأرشيف الإسلامي + {m['gemini_custom_count']} مشهد مخصص!", flush=True)
    print(f"📦 إجمالي الشرائح المطلوبة: {m['total_clips']} | المخزّن: {m['existing_in_telegram']} | المتبقي: {m['pending_count']}", flush=True)


if __name__ == "__main__":
    main()
