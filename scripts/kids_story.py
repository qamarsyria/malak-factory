#!/usr/bin/env python3
"""
scripts/kids_story.py
=====================
مولد قصص الأطفال الإسلامية الحوارية + الصوت متعدد الشخصيات (النسخة المحدثة - حلقة كل 48 ساعة):
- الشخصيات: طفل (Puck) + طفلة محجبة (Leda) + طفلة عراقية محجبة بلهجة خفيفة جداً (Zephyr / ar-IQ-RanaNeural) + الحكواتي (Charon).
- الأسلوب البصري: 80% طبيعي سينمائي واقعي + 20% لمسة فنية مستوحاة من عالم أفاتار الخيالي (بدون كرتون بيكسار وبدون مسام جلد قاسية).
- يربط كل مشهد بأحداث القصة الحقيقية مباشرة مع التركيز على لقطات فردية للشخصيات لثبات ملامحها من assets/characters/.
- لغة حوار بسيطة وعفوية خالية من التكلف البلاغي ومن ذكر أسماء الشخصيات في البداية أو النهاية.
- يدعم 65 حلقة موثوقة (من القرآن والصحيحين والسيرة) بطول ~3 دقائق (20 مشهداً).
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = _REPO_ROOT / "out" / "kids"
STATE_FILE = _REPO_ROOT / "state" / "kids_state.json"

BOY_NAME = os.getenv("KIDS_BOY_NAME", "زَيْد").strip() or "زَيْد"
GIRL_NAME = os.getenv("KIDS_GIRL_NAME", "نُور").strip() or "نُور"
MAYAR_NAME = os.getenv("KIDS_MAYAR_NAME", "مَيَّار").strip() or "مَيَّار"

# 20 مشهداً (~13-17 كلمة لكل مشهد ≈ 7-8.5 ثوانٍ) + البطاقة الختامية = ~160-180 ثانية (~3 دقائق)
NUM_SEGMENTS = max(4, min(28, int(os.getenv("KIDS_NUM_SEGMENTS", "20"))))
INTER_PAUSE_SEC = max(0.0, min(0.6, float(os.getenv("KIDS_PAUSE_SEC", "0.18"))))
FORCED_TOPIC_ID = os.getenv("KIDS_TOPIC_ID", "").strip()

_DEAD_KEYS: set[str] = set()

BOY_CHARACTER_DNA = (
    "a natural 7-year-old Middle Eastern boy (80% realistic live-action human child look with 20% smooth painterly Avatar fantasy art polish), "
    "clean-shaven smooth youthful child face with zero facial hair, warm light-olive skin with soft cinematic glow, "
    "neat thick dark hair, expressive dark brown eyes, gentle friendly smile, "
    "wearing a clean modest long-sleeved ivory-white embroidered linen tunic shirt and full-length dark trousers"
)

GIRL_CHARACTER_DNA = (
    "a natural 6-year-old Middle Eastern girl (80% realistic live-action human child look with 20% smooth painterly Avatar fantasy art polish), "
    "soft rosy-cheeked luminous skin, sweet innocent dark brown eyes, warm gentle smile, "
    "wearing a neat modest ivory-white hijab headscarf completely covering all her hair and neck, "
    "and a cozy modest long-sleeved cream-white embroidered dress"
)

MAYAR_CHARACTER_DNA = (
    "an adorable natural 6-year-old Middle Eastern girl (female, 80% realistic live-action human child look with 20% smooth painterly Avatar fantasy art polish), "
    "soft warm ivory luminous skin, gentle rosy cheeks, sweet dimples on both cheeks when smiling, "
    "big sparkling dark brown eyes with long eyelashes, wearing a neat modest pastel teal-and-ivory hijab headscarf "
    "completely covering all her hair and neck, and a modest long-sleeved cream-white embroidered tunic dress"
)

# ملاحظة: أبقينا الحلقات الـ 15 الأولى بنفس المعرفات والترتيب لضمان استمرارية state/kids_state.json
KIDS_STORY_TOPICS = [
    # --- المجموعة الأساسية المحفوظة (k01 - k15) ---
    {
        "id": "k01_ant", "series": "حيوانات القرآن", "title": "النملة الذكية وسليمان",
        "lesson": "حب الخير للناس والتنبيه على الخطر بأسلوب لطيف",
        "plot_hint": "نملة صغيرة تحذر أخواتها النملات من جيش سليمان وتقول ادخلوا مساكنكم، فيسمعها نبي الله سليمان ويتبسم ويشكر الله على نعمه.",
        "setting": "enchanted sunlit green valley with glowing bioluminescent flowers, floating golden pollen and sparkling morning dew", "fb_query": "green meadow flowers",
    },
    {
        "id": "k02_hoopoe", "series": "حيوانات القرآن", "title": "الهدهد الأمين",
        "lesson": "الصدق في نقل الخبر والهمة العالية في طاعة الله",
        "plot_hint": "تأخر الهدهد ثم جاء بخبر صادق لنبي الله سليمان عن أهل سبأ الذين كانوا يعبدون الشمس، وحمل رسالة الهداية بذكاء وأمانة.",
        "setting": "magical sunny desert oasis with glowing palm trees, crystal turquoise spring waterfalls and ancient golden arches", "fb_query": "desert oasis palm trees",
    },
    {
        "id": "k03_whale", "series": "قصص الأنبياء", "title": "تسبيح يونس في الأعماق",
        "lesson": "الاستغفار واللجوء إلى الله وقت الضيق وعدم اليأس أبداً",
        "plot_hint": "ابتلع الحوت العظيم نبي الله يونس في ظلمات البحر، فنادى يونس ربه بالتسبيح لا إله إلا أنت سبحانك إني كنت من الظالمين فنجّاه الله.",
        "setting": "dreamy moonlit ocean shore with glowing bioluminescent turquoise waves and starry aurora sky", "fb_query": "moonlit ocean waves",
    },
    {
        "id": "k04_elephant", "series": "قصص القرآن", "title": "أصحاب الفيل وحماية البيت",
        "lesson": "الله يحمي بيته الحرام ولا يغلب قدرة الله شيء",
        "plot_hint": "جاء أبرهة بفيل ضخم لهدم الكعبة فبرك الفيل ورفض التقدم، وأرسل الله طيراً أبابيل حمت بيت الله الحرام.",
        "setting": "warm golden desert valley beneath dramatic luminous sunlit clouds and floating light particles", "fb_query": "golden desert clouds",
    },
    {
        "id": "k05_crow", "series": "قصص القرآن", "title": "الغراب الذي علّم الإنسان",
        "lesson": "التأمل في مخلوقات الله والرحمة والتعلم",
        "plot_hint": "أرسل الله غراباً يبحث في الأرض ليعلم الإنسان كيف يدفن أخاه احتراماً وتقديراً، مع التحذير من الغضب والندم.",
        "setting": "peaceful emerald rocky hillside with cascading luminous waterfall under soft blue morning sky", "fb_query": "morning mountains sky",
    },
    {
        "id": "k06_cave", "series": "قصص القرآن", "part": 1, "total_parts": 2, "title": "فتية الكهف والكلب الوفي",
        "lesson": "الثبات على الإيمان وحفظ الله لمن يتوكل عليه",
        "plot_hint": "الجزء الأول: فتية مؤمنون تركوا مدينتهم هرباً بدينهم ومعهم كلبهم الوفي، فلجأوا إلى كهف وناموا بحفظ الله مئات السنين.",
        "setting": "sunlit rocky crystal cave entrance surrounded by glowing emerald vines and golden morning mist", "fb_query": "sunlit forest cave",
    },
    {
        "id": "k07_two_gardens", "series": "قصص القرآن", "title": "صاحب الجنتين والشكر",
        "lesson": "شكر الله على النعم وعدم الغرور بالمال",
        "plot_hint": "رجل رزقه الله بستانين جميلين من العنب والنخيل فافتخر وتكبر ولم يقل ما شاء الله، فخسر بستانه ليعتبر أن النعم بيد الله.",
        "setting": "vibrant enchanted paradise orchard full of grapevines, date palms, glowing blossoms and a crystal stream", "fb_query": "fruit orchard stream",
    },
    {
        "id": "k08_honesty", "series": "روائع السيرة والتابعين", "title": "أمانة بائع اللبن",
        "lesson": "مراقبة الله في السر والعلن حتى لو لم يرنا أحد",
        "plot_hint": "في عهد عمر بن الخطاب، طلبت أم من ابنتها خلط اللبن بالماء ليلاً فرفضت الابنة وقالت إن كان عمر لا يرانا فإن رب عمر يرانا.",
        "setting": "cozy traditional Middle Eastern stone courtyard with glowing jasmine flowers and warm golden floating lanterns", "fb_query": "traditional courtyard lantern",
    },
    {
        "id": "k09_parents", "series": "آداب وأخلاق", "title": "أجمل هدية لماما وبابا",
        "lesson": "بر الوالدين والكلمة الحلوة والدعاء لهما",
        "plot_hint": "الأطفال يتنافسون على إسعاد والديهم بمساعدة بسيطة وكلمة طيبة والدعاء لهما رب ارحمهما كما ربياني صغيرا.",
        "setting": "warm sunlit stone veranda overlooking a glowing blooming paradise fantasy garden with butterflies", "fb_query": "sunny cozy window garden",
    },
    {
        "id": "k10_sharing", "series": "آداب وأخلاق", "title": "سر السعادة في العطاء",
        "lesson": "الصدقة ومشاركة الألعاب والطعام تزيد البركة",
        "plot_hint": "الأطفال يشاركون طعامهم وألعابهم مع صديق محتاج ويكتشفون حديث ما نقص مال من صدقة.",
        "setting": "sunny enchanted fantasy garden park under blooming pink crystal trees and golden sunbeams", "fb_query": "sunny park blooming trees",
    },
    {
        "id": "k11_bismillah", "series": "آداب وأخلاق", "title": "قوة كلمة بسم الله",
        "lesson": "التسمية قبل الأكل واللعب والخروج تحفظنا بالبركة",
        "plot_hint": "يتعلم الأطفال كيف تحفظنا كلمة بسم الله وتبارك في طعامنا ويومنا وكيف نذكر الله عند الدخول والخروج.",
        "setting": "bright sunlit enchanted garden wooden table with fresh glowing fruit and warm golden sunrays", "fb_query": "fresh fruit sunlit table",
    },
    {
        "id": "k12_kindness_animals", "series": "قصص الصحيحين", "title": "الرفق بالقطة والعصفور",
        "lesson": "الرحمة بالحيوان تدخل الجنة",
        "plot_hint": "حكاية من السنة عن أهمية إطعام الحيوانات وسقيها وعدم حبسها أو إيذائها أبداً لأن في كل كبد رطبة أجراً.",
        "setting": "cozy sunlit stone garden alley with a cute fluffy kitten near a glowing crystal water fountain", "fb_query": "cute kitten garden",
    },
    {
        "id": "k13_truth", "series": "آداب وأخلاق", "title": "الصدق ينجّي دائماً",
        "lesson": "قول الحقيقة بشجاعة مهما كان الموقف صعباً",
        "plot_hint": "موقف كُسر فيه إناء بالخطأ فيختار الطفل قول الصدق امتثالاً لحديث إن الصدق يهدي إلى البر.",
        "setting": "bright sunlit fairytale wooden library room overlooking glowing flowers and warm golden light", "fb_query": "storybook wooden desk",
    },
    {
        "id": "k14_harm_removal", "series": "قصص الصحيحين", "title": "الحجر الذي في الطريق",
        "lesson": "إماطة الأذى عن الطريق صدقة يحبها الله",
        "plot_hint": "قصة الرجل الذي رأى غصن شوك في طريق الناس فأزاحه كي لا يؤذي المارة فشكر الله له وغفر له.",
        "setting": "clean cobblestone enchanted garden path beside a glowing turquoise stream and blooming flowers", "fb_query": "garden flower path",
    },
    {
        "id": "k15_dua_night", "series": "آداب وأخلاق", "title": "دعاء قبل النوم والأحلام الجميلة",
        "lesson": "الأذكار قبل النوم تحمينا وتملأ قلبنا سكينة",
        "plot_hint": "يتعلم الأطفال قراءة آية الكرسي والمعوذات ودعاء باسمك ربي وضعت جنبي قبل النوم.",
        "setting": "cozy traditional balcony overlooking a dreamy starry sky, glowing crescent moon and fireflies", "fb_query": "starry night crescent moon",
    },

    # --- التوسعة الضخمة (k16 - k65): روائع الصحيحين + قصص الأنبياء بأجزاء + أشبال الصحابة + العقيدة ---
    {
        "id": "k16_gold_jar", "series": "قصص الصحيحين", "title": "جرة الذهب والأمانة العجيبة",
        "lesson": "الورع والأمانة وألا نأخذ ما ليس لنا",
        "plot_hint": "من صحيح البخاري: رجل اشترى أرضاً فوجد فيها جرة ذهب فأصر على إرجاعها للبائع، والبائع رفض أخذها، فحكم بينهما مصلح حكيم بالمشاركة والخير.",
        "setting": "sunlit ancient fantasy farmland with shimmering golden wheat and lush green olive trees", "fb_query": "golden wheat field",
    },
    {
        "id": "k17_cave_p2", "series": "قصص القرآن", "part": 2, "total_parts": 2, "title": "استيقاظ فتية الكهف بعد ثلاثمئة عام",
        "lesson": "قدرة الله على حفظ المؤمنين وتدبير أمورهم",
        "plot_hint": "الجزء الثاني: استيقظ فتية الكهف فظنوا أنهم ناموا يوماً أو بعض يوم، ولما ذهب أحدهم بنقودهم القديمة إلى المدينة عرف الناس معجزة الله فيهم.",
        "setting": "golden sunlit hillside village gate with warm morning light, blooming arches and lush trees", "fb_query": "ancient sunlit village",
    },
    {
        "id": "k18_anas_secret", "series": "أشبال حول الرسول", "title": "أنس بن مالك وكتم السر",
        "lesson": "حفظ الأسرار أمانة عظيمة حتى مع أقرب الناس",
        "plot_hint": "أرسل النبي صلى الله عليه وسلم أنساً وهو صغير في حاجة، فتأخر عن أمه، وعندما سألته عن السبب قال إنه سر لرسول الله، فشجعته أمه على حفظ السر.",
        "setting": "peaceful sunlit palm courtyard with gentle golden breeze, glowing blossoms and warm sand pathway", "fb_query": "sunny palm courtyard",
    },
    {
        "id": "k19_yusuf_p1", "series": "قصة نبي الله يوسف", "part": 1, "total_parts": 4, "title": "حلم يوسف والكواكب الأحد عشر",
        "lesson": "الاعتماد على الله والحذر من الغيرة والحسد بين الإخوة",
        "plot_hint": "الجزء الأول: رأى يوسف الصغير في منامه أحد عشر كوكباً والشمس والقمر ساجدة له، فنصحه أبوه يعقوب ألا يقص الرؤيا على إخوته خشية الحسد.",
        "setting": "dreamy starry night sky above a peaceful shepherd hill with glowing silver moonlight and auroras", "fb_query": "starry sky hills",
    },
    {
        "id": "k20_yusuf_p2", "series": "قصة نبي الله يوسف", "part": 2, "total_parts": 4, "title": "يوسف في البئر وصبره الجميل",
        "lesson": "الله يحفظنا في أصعب اللحظات ولا يضيع الصابرين",
        "plot_hint": "الجزء الثاني: ألقى الإخوة يوسف في بئر عميقة، لكن الله طمأن قلبه وحفظه، ثم مرت قافلة مسافرة فأنقذته من البئر.",
        "setting": "sunlit desert oasis well surrounded by glowing wildflowers, warm golden rocks and shimmering light", "fb_query": "desert stone well",
    },
    {
        "id": "k21_yusuf_p3", "series": "قصة نبي الله يوسف", "part": 3, "total_parts": 4, "title": "حلم السبع بقرات والسنابل الخضراء",
        "lesson": "العلم والحكمة والتخطيط للأزمات تنقذ الناس",
        "plot_hint": "الجزء الثالث: فسّر يوسف رؤية الملك عن سبع بقرات سمان وسبع عجاف، ووضع خطة ذكية لتخزين القمح لسبع سنوات فأنقذ الناس من الجوع.",
        "setting": "golden sunlit wheat fields beside a majestic calm shimmering river and emerald palm trees", "fb_query": "wheat fields river",
    },
    {
        "id": "k22_yusuf_p4", "series": "قصة نبي الله يوسف", "part": 4, "total_parts": 4, "title": "لقاء يوسف بإخوته وعفوه الكريم",
        "lesson": "العفو عند المقدرة وجمع شمل العائلة بالمحبة",
        "plot_hint": "الجزء الرابع: جاء إخوة يوسف يطلبون الطعام، فعرفهم يوسف وأكرمهم وعفا عنهم قائلاً لا تثريب عليكم اليوم، وعاد أبوه يعقوب سعيداً مبصراً.",
        "setting": "radiant sunlit palace garden courtyard with crystal fountains and blooming white jasmine", "fb_query": "palace garden fountain",
    },
    {
        "id": "k23_three_cave_p1", "series": "قصص الصحيحين", "part": 1, "total_parts": 2, "title": "الصخرة التي أغلقت باب الغار",
        "lesson": "الدعاء بالأعمال الصالحة وقت الشدائد وبر الوالدين",
        "plot_hint": "الجزء الأول من الصحيحين: ثلاثة رجال دخلوا غاراً من المطر فسقطت صخرة أغلقت الباب، فدعا الأول ببره بوالديه وانتظاره لهما بالحليب حتى الصباح فتحركت الصخرة قليلاً.",
        "setting": "luminous rainy mountain forest clearing with glowing raindrops and misty emerald rocks", "fb_query": "rainy misty mountain",
    },
    {
        "id": "k24_three_cave_p2", "series": "قصص الصحيحين", "part": 2, "total_parts": 2, "title": "أمانة الأجير وانفراج الصخرة",
        "lesson": "إعطاء كل ذي حق حقه والأمانة تفرج الكروب",
        "plot_hint": "الجزء الثاني من الصحيحين: دعا الثاني بعفته وخوفه من الله، ودعا الثالث بتثمير أجر أجير غائب حتى صار وادياً من الإبل والبقر وأعطاه إياه كاملاً، فانفرجت الصخرة وخرجوا.",
        "setting": "golden sunlight breaking through luminous clouds over a lush green fantasy valley after rain", "fb_query": "sunlight after rain valley",
    },
    {
        "id": "k25_nugair", "series": "أشبال حول الرسول", "title": "أبو عمير والعصفور الصغير",
        "lesson": "جبر الخواطر ومواساة الأصدقاء الحزانى بكلمة لطيفة",
        "plot_hint": "كان لطفل صغير اسمه أبو عمير عصفور اسمه النغير فمات وحزن الطفل، فكان النبي صلى الله عليه وسلم يمازحه بلطف ويواسيه قائلاً يا أبا عمير ما فعل النغير.",
        "setting": "bright sunlit enchanted flower garden with colorful fluttering songbirds and soft golden breeze", "fb_query": "little songbird garden",
    },
    {
        "id": "k26_cloud_garden", "series": "قصص الصحيحين", "title": "السحابة التي سقت بستان الصدقة",
        "lesson": "الإنفاق على الفقراء والعائلة يجلب البركة والرزق",
        "plot_hint": "من صحيح مسلم: سمع رجل صوتاً في سحابة يأمرها اسقِ حديقة فلان، فتبعها ووجد مزارعاً يقسم محصوله ثلاثة أثلاث للفقراء ولعياله ولزراعة البستان.",
        "setting": "lush green fruit orchard under dramatic luminous rain clouds and a glowing pastel rainbow", "fb_query": "rainbow green orchard",
    },
    {
        "id": "k27_ibrahim_p1", "series": "قصة نبي الله إبراهيم", "part": 1, "total_parts": 3, "title": "إبراهيم وتأمل النجوم والقمر",
        "lesson": "استخدام العقل والتفكر في الكون لنعرف عظمة الله",
        "plot_hint": "الجزء الأول: تأمل إبراهيم النجم ثم القمر ثم الشمس فلما غابت كلها عرف أن الخالق الدائم الذي لا يغيب هو الله وحده.",
        "setting": "clear twilight sky with bright glowing crescent moon, twinkling stars and aurora horizon", "fb_query": "twilight starry sky",
    },
    {
        "id": "k28_ibrahim_p2", "series": "قصة نبي الله إبراهيم", "part": 2, "total_parts": 3, "title": "النار تصبح برداً وسلاماً",
        "lesson": "قول الحق بشجاعة واليقين بأن الله يحفظ أولياءه",
        "plot_hint": "الجزء الثاني: أُشعلت نار عظيمة لإيذاء إبراهيم لأنه دعا لعبادة الله وحده، فدعا حسبنا الله ونعم الوكيل، فأمر الله النار كوني برداً وسلاماً على إبراهيم.",
        "setting": "lush glowing enchanted rose garden sparkling with warm golden fireflies at sunset", "fb_query": "glowing rose garden",
    },
    {
        "id": "k29_ibrahim_p3", "series": "قصة نبي الله إبراهيم", "part": 3, "total_parts": 3, "title": "زمزم وبناء الكعبة المشرفة",
        "lesson": "التوكل على الله في السعي والتعاون في طاعة الله",
        "plot_hint": "الجزء الثالث: سعت السيدة هاجر بين الصفا والمروة ففجّر الله ماء زمزم لولدها إسماعيل، ثم كبر إسماعيل وتعاون مع أبيه إبراهيم في بناء الكعبة.",
        "setting": "golden sunlit valley with crystal sparkling spring water and luminous sky", "fb_query": "desert spring water",
    },
    {
        "id": "k30_wood_sea", "series": "قصص الصحيحين", "title": "أمانة الخشبة في عرض البحر",
        "lesson": "التوكل على الله مع الحرص الشديد على رد الأمانات",
        "plot_hint": "من صحيح البخاري: رجل استدان ألف دينار وتوكل على الله كفيلاً، وعند السداد لم يجد سفينة فوضع المال في خشبة مجوفة وألقاها في البحر داعياً الله، فوصلت لأهلها تماماً.",
        "setting": "sparkling turquoise seashore with glowing gentle waves and golden morning light", "fb_query": "sunny seashore waves",
    },
    {
        "id": "k31_eating_adab", "series": "أشبال حول الرسول", "title": "الدرس الذهبي على مائدة الطعام",
        "lesson": "التسمية والأكل باليمين ومن أمامنا دون إزعاج",
        "plot_hint": "كانت يد الغلام عمر بن أبي سلمة تطيش في الصحفة، فعلمه النبي صلى الله عليه وسلم بلطف: يا غلام سم الله وكل بيمينك وكل مما يليك.",
        "setting": "warm cozy enchanted garden picnic mat with dates, figs and glowing fresh fruit under olive trees", "fb_query": "garden fruit picnic",
    },
    {
        "id": "k32_musa_p1", "series": "قصة نبي الله موسى", "part": 1, "total_parts": 4, "title": "صندوق موسى في نهر النيل",
        "lesson": "حفظ الله وعنايته لا يعجزهما شيء مهما بدا الخطر كبيراً",
        "plot_hint": "الجزء الأول: وضعت أم موسى رضيعها في صندوق في النهر بأمر الله، فحمله الماء بأمان إلى قصر فرعون وعاد موسى إلى حضن أمه ليرضع.",
        "setting": "calm shimmering blue fantasy river lined with lush emerald reeds and glowing golden lotus flowers", "fb_query": "calm blue river reeds",
    },
    {
        "id": "k33_musa_p2", "series": "قصة نبي الله موسى", "part": 2, "total_parts": 4, "title": "موسى ومساعدة الفتاتين عند البئر",
        "lesson": "المروءة ومساعدة الضعفاء دون انتظار مقابل",
        "plot_hint": "الجزء الثاني: وصل موسى إلى ماء مدين ورأى فتاتين تنتظران لسقي أغنامهما فسقى لهما بشهامة وأدب ثم دعا ربي إني لما أنزلت إلي من خير فقير.",
        "setting": "peaceful emerald pasture near a crystal stone water fountain with fluffy white sheep and blooming trees", "fb_query": "meadow sheep water",
    },
    {
        "id": "k34_musa_p3", "series": "قصة نبي الله موسى", "part": 3, "total_parts": 4, "title": "العصا والبحر المنشق باليقين",
        "lesson": "الثقة التامة بنصر الله حتى لو أُغلقت كل الأبواب",
        "plot_hint": "الجزء الثالث: وقف قوم موسى أمام البحر وخلفهم جيش فرعون، فقال موسى بيقين كلا إن معي ربي سيهدين، فضرب البحر بعصاه فانشق طريقاً يبساً.",
        "setting": "dramatic sunlit ocean shoreline with luminous glowing turquoise waves and golden mist", "fb_query": "ocean shoreline sunlight",
    },
    {
        "id": "k35_musa_p4", "series": "قصة نبي الله موسى", "part": 4, "total_parts": 4, "title": "موسى والخضر وتواضع المتعلم",
        "lesson": "طلب العلم والتواضع والصبر على فهم حكمة الله",
        "plot_hint": "الجزء الرابع: سافر نبي الله موسى ليتعلم من الخضر، ورأى كيف يخرق السفينة ويبني الجدار ليتيمين ليعلم أن أقدار الله كلها رحمة وحكمة خفية.",
        "setting": "serene coastal harbor with wooden boats floating on shimmering turquoise sea under golden sky", "fb_query": "wooden boats calm sea",
    },
    {
        "id": "k36_three_tested", "series": "قصص الصحيحين", "title": "شكر النعمة في قصة الثلاثة",
        "lesson": "الاعتراف بفضل الله ومساعدة المحتاجين بعد الغنى",
        "plot_hint": "من الصحيحين: ثلاثة ابتلاهم الله فشفاهم وأغناهم بالإبل والبقر والغنم، ثم امتحنهم مَلَك بزي سائل فقير، فبخل الأولان وشكر الثالث وتصدق فأبقى الله نعمته.",
        "setting": "rolling emerald pastures with flocks of gentle fluffy sheep under bright luminous sky", "fb_query": "green pasture sheep",
    },
    {
        "id": "k37_ibn_abbas", "series": "أشبال حول الرسول", "title": "احفظ الله يحفظك",
        "lesson": "التوكل على الله والاستعانة به في كل أمورنا",
        "plot_hint": "وصية النبي صلى الله عليه وسلم لعبد الله بن عباس وهو صغير: يا غلام احفظ الله يحفظك، احفظ الله تجده تجاهك، إذا سألت فاسأل الله.",
        "setting": "serene sunlit oasis trail with tall palm trees, glowing flowers and golden horizon", "fb_query": "sunny palm trail",
    },
    {
        "id": "k38_burnt_garden", "series": "قصص القرآن", "title": "أصحاب البستان وحق المسكين",
        "lesson": "البركة في مشاركة الفقراء وليس في البخل والمنع",
        "plot_hint": "أصحاب بستان قرروا قطف الثمار سراً في الصباح كي لا يعطوا الفقراء شيئاً، ففقدوا الثمار ليتوبوا ويستغفروا ويعلموا أن العطاء يزيد الرزق.",
        "setting": "morning misty enchanted fruit garden with golden sunbeams filtering through glowing leaves", "fb_query": "misty morning garden",
    },
    {
        "id": "k39_luqman_p1", "series": "وصايا لقمان الحكيم", "part": 1, "total_parts": 3, "title": "الله يرى حبة الخردل في الصخرة",
        "lesson": "مراقبة الله في السر والعلن لأن علمه محيط بكل شيء",
        "plot_hint": "وصية لقمان لابنه: أن حبة صغيرة لو كانت داخل صخرة أو في السماوات أو الأرض يأت بها الله، لذا نحسن أفعالنا دائماً.",
        "setting": "luminous enchanted meadow blossoms with tiny golden dewdrops sparkling in warm sunlight", "fb_query": "sparkling meadow seeds",
    },
    {
        "id": "k40_luqman_p2", "series": "وصايا لقمان الحكيم", "part": 2, "total_parts": 3, "title": "الصلاة والصبر والأمر بالمعروف",
        "lesson": "المحافظة على الصلاة والصبر على ما يصيبنا",
        "plot_hint": "وصية لقمان لابنه: أقم الصلاة وأمر بالمعروف وانه عن المنكر واصبر على ما أصابك إن ذلك من عزم الأمور.",
        "setting": "bright sunlit enchanted garden courtyard with clean stone archways and glowing blooming flowers", "fb_query": "peaceful sunny courtyard",
    },
    {
        "id": "k41_luqman_p3", "series": "وصايا لقمان الحكيم", "part": 3, "total_parts": 3, "title": "اقصد في مشيك واغضض من صوتك",
        "lesson": "التواضع وخفض الصوت والابتسامة اللطيفة للناس",
        "plot_hint": "وصية لقمان لابنه في الأدب الاجتماعي: لا تصعر خدك للناس ولا تمش متكبراً واخفض صوتك عند الكلام لأن التواضع يجمّل الأخلاق.",
        "setting": "clean cobblestone fantasy park walkway lined with glowing flowering trees and colorful birds", "fb_query": "flowering park path",
    },
    {
        "id": "k42_nuh_p1", "series": "قصص الأنبياء", "part": 1, "total_parts": 2, "title": "صبر نوح وبناء السفينة",
        "lesson": "الصبر على السخرية والعمل الجاد بأمر الله",
        "plot_hint": "الجزء الأول: دعا نوح قومه مئات السنين بصبر، ولما أمره الله ببناء سفينة كبيرة على اليابسة عمل بإتقان ولم يلتفت لاستهزاء القوم.",
        "setting": "sunlit emerald forest valley with lush trees, glowing mist and golden sky", "fb_query": "forest valley sunlight",
    },
    {
        "id": "k43_nuh_p2", "series": "قصص الأنبياء", "part": 2, "total_parts": 2, "title": "الحيوانات في سفينة النجاة",
        "lesson": "حفظ الله للمؤمنين والرحمة بجميع المخلوقات",
        "plot_hint": "الجزء الثاني: ركب المؤمنون وزوجان من كل الحيوانات والطيور في السفينة التي جرت بهم في موج كالجبال حتى هدأت المياه واستقرت بسلام.",
        "setting": "calm glowing ocean beneath a bright pastel rainbow and clear blue sky after rain", "fb_query": "ocean rainbow clear sky",
    },
    {
        "id": "k44_dog_water", "series": "قصص الصحيحين", "title": "الرجل الذي سقى الكلب العطشان",
        "lesson": "الرحمة بالحيوان سبب لمغفرة الذنوب ودخول الجنة",
        "plot_hint": "من الصحيحين: رجل اشتد به العطش فنزل بئراً وشرب، ثم رأى كلباً يلهث يأكل الثرى من العطش فنزل ثانية وملأ خفه بالماء وسقى الكلب فشكر الله له.",
        "setting": "warm desert oasis beside an enchanted stone well with cool sparkling turquoise water", "fb_query": "oasis stone well",
    },
    {
        "id": "k45_hasan_dates", "series": "أشبال حول الرسول", "title": "الحسن الصغير وتمرة الصدقة",
        "lesson": "الالتزام بالحلال والأمانة منذ الصغر",
        "plot_hint": "أخذ الحسن بن علي وهو طفل صغير تمرة من تمر الصدقة فوضعها في فمه، فقال له النبي صلى الله عليه وسلم بلطف كخ كخ ارم بها إنا لا نأكل الصدقة.",
        "setting": "sunny enchanted date palm grove with baskets of golden ripe dates under warm sunbeams", "fb_query": "date palm grove",
    },
    {
        "id": "k46_sulaiman_hoopoe", "series": "قصص الأنبياء", "title": "سليمان والطيور والريح المسخرة",
        "lesson": "شكر الله على النعم والعلم النافع",
        "plot_hint": "علّم الله نبي الله سليمان منطق الطير وسخر له الريح، ومع كل هذا الملك العظيم كان متواضعاً يشكر الله قائلاً هذا من فضل ربي.",
        "setting": "breezy emerald mountain meadow with colorful exotic birds soaring in golden luminous sky", "fb_query": "birds soaring green mountains",
    },
    {
        "id": "k47_dhulqarnain_p1", "series": "قصص القرآن", "part": 1, "total_parts": 2, "title": "رحلات ذي القرنين العادل",
        "lesson": "استخدام القوة في العدل ونصرة المظلومين",
        "plot_hint": "الجزء الأول: ملك صالح آتاه الله أسباب القوة فطاف الأرض شرقاً وغرباً يحكم بالعدل ويكرم الصالحين ولا يظلم أحداً.",
        "setting": "dramatic sunlit mountain pass overlooking shimmering crystal lakes at golden sunset", "fb_query": "sunset mountain pass",
    },
    {
        "id": "k48_dhulqarnain_p2", "series": "قصص القرآن", "part": 2, "total_parts": 2, "title": "التعاون في بناء السد العظيم",
        "lesson": "العمل الجماعي والإتقان وإرجاع الفضل لله",
        "plot_hint": "الجزء الثاني: طلب قوم مظلومون من ذي القرنين الحماية فرفض أخذ مالهم وقال أعينوني بقوة وبنوا معاً سداً متيناً، ثم قال هذا رحمة من ربي.",
        "setting": "majestic twin mountain cliffs bathed in warm golden light, floating mist and clear sky", "fb_query": "majestic mountain cliffs",
    },
    {
        "id": "k49_salih_camel", "series": "قصص الأنبياء", "title": "ناقة صالح وتقاسم الماء بعدل",
        "lesson": "احترام آيات الله والعدل والوفاء بالوعد",
        "plot_hint": "أخرج الله لقوم ثمود ناقة معجزة تشرب يوماً ويشربون يوماً، ونهاهم نبيهم صالح عن إيذائها ليعتبروا بقدرة الله.",
        "setting": "warm sandstone canyon with glowing desert wildflowers and clear luminous blue sky", "fb_query": "sandstone canyon desert",
    },
    {
        "id": "k50_dawud", "series": "قصص الأنبياء", "title": "الفتى الشجاع داود وجالوت",
        "lesson": "الشجاعة بالإيمان لا بحجم الجسم ولا كثرة العدد",
        "plot_hint": "وقف الفتى المؤمن داود أمام جالوت المتكبر بقوة الإيمان بالله لا بالكثرة، فنصره الله وآتاه الملك والحكمة، وكانت الجبال تسبح معه.",
        "setting": "echoing emerald fantasy valley surrounded by glowing sunlit mountain peaks", "fb_query": "green valley mountains",
    },
    {
        "id": "k51_mosque_woman", "series": "قصص الصحيحين", "title": "شرف تنظيف المسجد والاهتمام بالآخرين",
        "lesson": "نظافة المساجد وتفقّد أصدقائنا إذا غابوا",
        "plot_hint": "من الصحيحين: كانت امرأة تنظف المسجد النبوي ليحبها الناس وتخدم بيت الله، فلما غابت سأل عنها النبي صلى الله عليه وسلم وفاءً وتقديراً لعملها.",
        "setting": "serene sunlit stone courtyard archways with glowing marble floors and soft morning breeze", "fb_query": "sunlit courtyard arches",
    },
    {
        "id": "k52_amru_imam", "series": "أشبال حول الرسول", "title": "عمرو بن سلمة الإمام الصغير",
        "lesson": "حفظ القرآن يرفع صاحبه ولو كان صغيراً في السن",
        "plot_hint": "في صحيح البخاري: حفظ عمرو بن سلمة وهو طفل صغير سوراً كثيرة من القرآن لأنه كان يتعلم من المسافرين، فاختاره قومه إماماً لهم.",
        "setting": "peaceful starry desert oasis garden lit by warm golden floating lanterns", "fb_query": "lanterns starry oasis",
    },
    {
        "id": "k53_abu_talha", "series": "أشبال حول الرسول", "title": "إيثار الضيف في ليلة المطر",
        "lesson": "إكرام الضيف وإيثار الآخرين على أنفسنا",
        "plot_hint": "من الصحيحين: استضاف أبو طلحة وأم سليم ضيفاً ولم يكن عندهما إلا طعام الصغار، فنوّما الأولاد وأطفآ السراج ليأكل الضيف ويشبع، فأكرمهما الله وعجب لفعلهما.",
        "setting": "cozy traditional courtyard veranda with warm lantern glow and blooming white jasmine", "fb_query": "warm lantern home",
    },
    {
        "id": "k54_tolerant_merchant", "series": "قصص الصحيحين", "title": "التاجر السهل المتسامح",
        "lesson": "السماحة في البيع والشراء ومساعدة المتعثرين",
        "plot_hint": "من الصحيحين: كان تاجر أمين يقول لعماله تجاوزوا عن المعسر لعل الله أن يتجاوز عنا، فغفر الله له برحمته بالناس.",
        "setting": "bright cheerful enchanted garden market with baskets of fresh fruit and warm golden sunlight", "fb_query": "fruit baskets market",
    },
    {
        "id": "k55_palm_trunk", "series": "قصص الصحيحين", "title": "بكاء جذع النخلة شوقاً للنبي",
        "lesson": "محبة النبي صلى الله عليه وسلم تملأ القلوب بالخير",
        "plot_hint": "من صحيح البخاري: كان للنبي صلى الله عليه وسلم جذع نخلة يخطب عنده، فلما صُنع منبر جديد حنّ الجذع وبكى كالطفل، فنزل النبي واحتضنه حتى هدأ.",
        "setting": "warm golden palm grove filled with glowing sunbeams, fireflies and peaceful stillness", "fb_query": "golden palm grove",
    },
    {
        "id": "k56_boy_ditch", "series": "قصص الصحيحين", "title": "شجاعة الغلام المؤمن",
        "lesson": "الثبات على التوحيد واليقين بأن الله يحمي الحق",
        "plot_hint": "من صحيح مسلم: غلام ذكي تعلّم التوحيد ودعا الله فشفى الناس بإذن الله وعلّم أهل مدينته الإيمان بالله وحده بشجاعة عجيبة.",
        "setting": "sunlit emerald mountain cliff overlooking calm turquoise sea and bright glowing clouds", "fb_query": "cliff overlooking sea",
    },
    {
        "id": "k57_cow_israel", "series": "قصص القرآن", "title": "البقرة والبر بالوالدين",
        "lesson": "طاعة أوامر الله بسرعة وفضل البر بالأم",
        "plot_hint": "أمر الله القوم بذبح بقرة فكثر سؤالهم وتعجيزهم، ووجدوا البقرة المطلوبة عند شاب بار بأمه فأكرمه الله برزق وفير لبره بأمه.",
        "setting": "lush sunlit green pasture with glowing golden wildflowers and gentle morning mist", "fb_query": "green pasture flowers",
    },
    {
        "id": "k58_qarun", "series": "قصص القرآن", "title": "قارون وكنوز الأرض",
        "lesson": "المال أمانة من الله فلا نتكبر به على أصدقائنا",
        "plot_hint": "رزق الله قارون كنوزاً كثيرة فنصحه الصالحون ألا يفرح متكبراً وأن يحسن للناس كما أحسن الله إليه، فلما تكبر زالت نعمته ليتعلم الناس التواضع.",
        "setting": "peaceful sunlit hillside garden overlooking sparkling crystal clear springs", "fb_query": "hillside garden spring",
    },
    {
        "id": "k59_uzair", "series": "قصص القرآن", "title": "القرية التي عادت للحياة",
        "lesson": "تأمل قدرة الله في إحياء الأرض والنبات والطعام",
        "plot_hint": "مر رجل صالح بقرية خاوية وتعجب كيف يحييها الله، فأماته الله مئة عام ثم بعثه فرأى طعامه لم يتغير ونظر كيف تحيا العظام والأرض بقدرة الله.",
        "setting": "blooming ancient stone garden ruins overgrown with glowing emerald bioluminescent vines", "fb_query": "vine covered garden ruins",
    },
    {
        "id": "k60_ayyub", "series": "قصص الأنبياء", "title": "صبر أيوب وعين الشفاء",
        "lesson": "الصبر الجميل وقت المرض والدعاء بالشفاء",
        "plot_hint": "صبر نبي الله أيوب على المرض سنوات طويلة ولسانه يذكر الله ويشكره، ثم دعا ربي إني مسني الضر وأنت أرحم الراحمين فأخرج الله له عين ماء باردة شفته.",
        "setting": "crystal clear glowing mountain spring bubbling beside lush green ferns in warm sunlight", "fb_query": "mountain spring ferns",
    },
    {
        "id": "k61_abubakr_umar", "series": "أشبال حول الرسول", "title": "سباق أبي بكر وعمر في الخير",
        "lesson": "التنافس الجميل في مساعدة الناس والصدقة",
        "plot_hint": "تنافس الصحابة الكرام في إطعام الفقراء وزيارة المرضى والإنفاق في الخير، نتعلم منه كيف نتسابق في الأعمال الصالحة بحب بدون غيرة.",
        "setting": "bright sunlit enchanted garden pavilion with baskets of dates, figs and glowing flowers", "fb_query": "garden pavilion dates",
    },
    {
        "id": "k62_wudu_light", "series": "العبادات والعقيدة", "title": "نور الوضوء والنظافة",
        "lesson": "الوضوء ينظف جسمنا وينير وجهنا يوم القيامة",
        "plot_hint": "يتعلم الأطفال سنن الوضوء بترتيب ممتع واقتصاد في الماء، وكيف يُعرف المسلمون بنور الوضوء والنظافة الدائمة.",
        "setting": "crystal clear enchanted garden fountain sparkling with pure glowing morning water droplets", "fb_query": "crystal water fountain",
    },
    {
        "id": "k63_where_allah", "series": "العبادات والعقيدة", "title": "الله يرانا ويسمعنا في كل مكان",
        "lesson": "معرفة الله وأسمائه الحسنى السميع البصير اللطيف",
        "plot_hint": "حوار لطيف بين الأطفال وهم يتأملون السماء والطيور عن عظمة الله سبحانه الذي خلقنا ويرانا ويسمع دعاءنا في أي وقت.",
        "setting": "magical twilight garden hill beneath glowing stars and colorful pastel aurora mist", "fb_query": "twilight hill stars",
    },
    {
        "id": "k64_good_word", "series": "آداب وأخلاق", "title": "الكلمة الطيبة مثل الشجرة المثمرة",
        "lesson": "الابتسامة والكلمة الحلوة صدقة تزرع المحبة",
        "plot_hint": "تطبيق عملي لآية الكلمة الطيبة كشجرة طيبة وحديث الكلمة الطيبة صدقة، وكيف نبتعد عن السخرية والألقاب السيئة.",
        "setting": "majestic blooming enchanted fruit tree bathed in warm golden sunbeams and glowing butterflies", "fb_query": "blooming tree butterflies",
    },
    {
        "id": "k65_permission", "series": "آداب وأخلاق", "title": "أدب الاستئذان واحترام الخصوصية",
        "lesson": "طرق الباب بلطف ثلاثاً قبل دخول أي غرفة",
        "plot_hint": "يتعلم الأطفال أدب الاستئذان في القرآن والسنة وطرق الباب بلطف وعدم أخذ أغراض الآخرين إلا بإذنهم.",
        "setting": "cozy sunlit wooden fairytale garden house porch with hanging glowing flower baskets", "fb_query": "wooden porch flowers",
    },
]

_FORBIDDEN_ACTION_RE = re.compile(
    r"\b(?:prophet|sulayman|solomon|yunus|jonah|musa|moses|ibrahim|abraham|adam|nuh|noah|"
    r"yusuf|joseph|dawud|david|isa|jesus|maryam|mary|ayyub|job|salih|hud|luqman|khidr|uzair|"
    r"pharaoh|goliath|jalut|abraha|qarun|angel|angels|gabriel|companion|companions|sahabi|"
    r"abu bakr|umar|omar|uthman|ali|anas|ibn abbas|hasan|husayn|asma|khadija|aisha|fatima|"
    r"woman|women|lady|mother|father|parent|parents|king|queen|man|men|adult|adults|"
    r"elder|elderly|sheikh|warrior|soldier|soldiers|army|merchant|crowd|crowds|"
    r"magic|magical\s*spell|spell|witch|witchcraft|wizard|sorcery|sorcerer|idol|statue|"
    r"cross|crucifix|church|temple|pagan|alcohol|wine|beer|bar|dancing|dance|music|"
    r"musical\s*instrument|immodest|bikini|swimsuit|sleeveless|short\s*skirt|shorts|"
    r"crop\s*top|kiss|romance|dating|devil|demon|horror|blood|weapon|sword|pig|pork)\b",
    re.IGNORECASE,
)


def _get_gemini_keys() -> list[str]:
    raw = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    return [
        k.strip() for k in re.split(r"[\s,;]+", raw.strip())
        if len(k.strip()) > 20 and k.strip() not in _DEAD_KEYS
    ]


def _enforce_malak(text: str) -> str:
    return re.sub(
        r"(?<![\u0621-\u064A])م[\u064B-\u065F]*ل[\u064B-\u065F]*ا[\u064B-\u065F]*ك([\u064B-\u065F]*)"
        r"\s+ال[\u064B-\u065F]*م[\u064B-\u065F]*ع[\u064B-\u065F]*ر[\u064B-\u065F]*ف[\u064B-\u065F]*ة([\u064B-\u065F]*)",
        lambda m: f"مَلَاك{m.group(1) or 'ُ'} المَعْرِفَة{m.group(2) or 'ِ'}",
        text or "",
    )


def _clean_tts_text(text: str) -> str:
    t = (text or "").replace("ﷺ", "صلى الله عليه وسلم")
    t = re.sub(r"[()\[\]﴿﴾«»\"'`*#@_•/\\|~=+—–\-]", " ", t)
    t = re.sub(r"[a-zA-Z]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return _enforce_malak(t)


def _strip_character_names(text: str) -> str:
    """يزيل أسماء الشخصيات إذا تسربت إلى النص المنطوق في البداية أو النهاية."""
    out = text or ""
    for nm in (BOY_NAME, GIRL_NAME, MAYAR_NAME, "زيد", "نور", "ميار"):
        if nm:
            out = re.sub(rf"(?:يا\s+)?{re.escape(nm)}[،,!؟.\s]*", " ", out)
    return re.sub(r"\s+", " ", out).strip()


def _extract_json_object(txt: str) -> dict | None:
    cleaned = (txt or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    s, e = cleaned.find("{"), cleaned.rfind("}")
    if s == -1 or e <= s:
        return None
    snippet = cleaned[s : e + 1]
    try:
        return json.loads(snippet)
    except json.JSONDecodeError:
        snippet_fixed = re.sub(r",\s*([}\]])", r"\1", snippet)
        try:
            return json.loads(snippet_fixed)
        except Exception:
            return None


def _discover_text_models(keys: list[str]) -> list[str]:
    defaults = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]
    for k in keys[:3]:
        try:
            r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=12)
            if r.status_code in (401, 403):
                _DEAD_KEYS.add(k)
                continue
            if r.status_code == 200:
                found = []
                for m in r.json().get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    nl = name.lower()
                    if "generateContent" not in m.get("supportedGenerationMethods", []):
                        continue
                    if any(b in nl for b in ("tts", "image", "imagen", "veo", "embedding", "gemma", "live", "gemini-1.", "gemini-2.0")):
                        continue
                    if any(tag in nl for tag in ("gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite")):
                        found.append(name)
                if found:
                    for d in defaults:
                        if d not in found:
                            found.append(d)
                    return found[:6]
        except Exception:
            continue
    return defaults


def _call_gemini_json(prompt: str) -> dict | None:
    keys = _get_gemini_keys()
    if not keys:
        raise RuntimeError("❌ GEMINI_API_KEYS غير موجود أو كل المفاتيح معطلة.")

    models = _discover_text_models(keys)
    print(f"🤖 موديلات النص المتاحة: {models[:3]}", flush=True)

    for model in models:
        use_temperature = True
        tries_503 = 0
        for k in list(_get_gemini_keys()):
            if k in _DEAD_KEYS:
                continue
            try:
                gen_cfg: dict = {
                    "maxOutputTokens": 6144,
                    "responseMimeType": "application/json",
                }
                if use_temperature:
                    gen_cfg["temperature"] = 0.65
                if "gemini-3" in model.lower():
                    gen_cfg["thinkingConfig"] = {"thinkingLevel": "low"}

                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg},
                    timeout=(10, 45),
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                    parsed = _extract_json_object(txt)
                    if parsed and isinstance(parsed.get("segments"), list) and len(parsed["segments"]) >= 4:
                        print(f"   ✅ تم تأليف القصة عبر {model}", flush=True)
                        return parsed
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    _DEAD_KEYS.add(k)
                    continue
                elif r.status_code == 400 and ("temperature" in r.text.lower() or "thinking" in r.text.lower()):
                    use_temperature = False
                    r2 = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                        json={
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"maxOutputTokens": 6144, "responseMimeType": "application/json"},
                        },
                        timeout=(10, 45),
                    )
                    if r2.status_code == 200:
                        parts = (r2.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                        txt = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                        parsed = _extract_json_object(txt)
                        if parsed and isinstance(parsed.get("segments"), list) and len(parsed["segments"]) >= 4:
                            return parsed
                elif r.status_code == 429:
                    time.sleep(1.0)
                    continue
                elif r.status_code == 503:
                    tries_503 += 1
                    if tries_503 >= 3:
                        print(f"   ⏭️ {model}: مزدحم (503) — الانتقال للموديل التالي", flush=True)
                        break
                    time.sleep(1.5)
                    continue
                elif r.status_code == 404:
                    break
            except Exception as e:
                print(f"   ⚠️ {model}: {str(e)[:75]}", flush=True)
                continue
    return None


def _ensure_parselmouth():
    try:
        import parselmouth
        return parselmouth
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "praat-parselmouth"], check=False, timeout=90)
            import parselmouth
            return parselmouth
        except Exception:
            return None


def _pad_silence_tail(wav_path: Path, pause_sec: float):
    """يضيف وقفة صمت قصيرة في نهاية المقطع قبل قياس ffprobe لضمان بقاء التزامن 100%."""
    if pause_sec <= 0.01 or not wav_path.exists():
        return
    tmp_pad = wav_path.with_suffix(".pad.wav")
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path),
                "-af", f"apad=pad_dur={pause_sec:.3f}",
                "-ar", "24000", "-ac", "1", str(tmp_pad),
            ],
            check=True, timeout=20,
        )
        if tmp_pad.exists() and tmp_pad.stat().st_size > 4000:
            shutil.move(str(tmp_pad), str(wav_path))
    except Exception:
        pass
    finally:
        tmp_pad.unlink(missing_ok=True)


def _apply_child_voice_fx(raw_wav: Path, out_wav: Path, speaker: str):
    if speaker == "narrator":
        shutil.copy2(raw_wav, out_wav)
        _pad_silence_tail(out_wav, INTER_PAUSE_SEC)
        return

    cfg = {
        "boy":   (75.0, 450.0, 1.15, 224.0),
        "girl":  (100.0, 550.0, 1.10, 256.0),
        "mayar": (100.0, 550.0, 1.12, 266.0),
    }.get(speaker)

    if not cfg:
        shutil.copy2(raw_wav, out_wav)
        _pad_silence_tail(out_wav, INTER_PAUSE_SEC)
        return

    pm = _ensure_parselmouth()
    if pm is not None:
        try:
            min_p, max_p, formant_r, target_hz = cfg
            snd = pm.Sound(str(raw_wav))
            shifted = pm.praat.call(snd, "Change gender", min_p, max_p, formant_r, target_hz, 1.0, 1.0)
            tmp_pm = out_wav.with_suffix(".pm.wav")
            shifted.save(str(tmp_pm), "WAV")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_pm),
                    "-af", "highpass=f=90,lowpass=f=9500",
                    "-ar", "24000", "-ac", "1", str(out_wav),
                ],
                check=True, timeout=30,
            )
            tmp_pm.unlink(missing_ok=True)
            if out_wav.exists() and out_wav.stat().st_size > 4000:
                _pad_silence_tail(out_wav, INTER_PAUSE_SEC)
                return
        except Exception as e:
            print(f"   ⚠️ Parselmouth فشل ({speaker}): {str(e)[:70]}", flush=True)

    gentle = {"boy": 1.14, "girl": 1.10, "mayar": 1.12}.get(speaker, 1.0)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_wav),
                "-af", f"asetrate=24000*{gentle},aresample=24000,atempo={1.0/gentle:.4f}",
                "-ar", "24000", "-ac", "1", str(out_wav),
            ],
            check=True, timeout=30,
        )
    except Exception:
        shutil.copy2(raw_wav, out_wav)

    _pad_silence_tail(out_wav, INTER_PAUSE_SEC)


def _edge_tts_fallback(clean: str, voice: str, out_wav: Path) -> bool:
    try:
        import edge_tts
    except ImportError:
        return False

    edge_map = {
        "Leda":   ("ar-SY-AmanyNeural", "+4Hz"),
        "Zephyr": ("ar-IQ-RanaNeural",  "+6Hz"),
        "Puck":   ("ar-SY-LaithNeural", "+6Hz"),
        "Charon": ("ar-SA-HamedNeural", "+0Hz"),
    }
    e_voice, pitch = edge_map.get(voice, ("ar-SA-HamedNeural", "+0Hz"))
    tmp_mp3 = out_wav.with_suffix(".edge.mp3")
    try:
        async def _run():
            comm = edge_tts.Communicate(clean, e_voice, rate="-2%", pitch=pitch)
            await comm.save(str(tmp_mp3))
        asyncio.run(_run())
        if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1000:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_mp3), "-ar", "24000", "-ac", "1", str(out_wav)],
                check=True, timeout=45,
            )
            return out_wav.exists() and out_wav.stat().st_size > 4000
    except Exception as e:
        print(f"   ⚠️ Edge TTS فشل: {str(e)[:80]}", flush=True)
    finally:
        tmp_mp3.unlink(missing_ok=True)
    return False


def _tts_segment(text: str, voice: str, out_wav: Path, speaker: str = "narrator") -> bool:
    clean = _clean_tts_text(text)
    if not clean:
        return False

    dry_wav = out_wav.with_suffix(".dry.wav")
    generated = False

    for model in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"):
        if generated:
            break
        for k in list(_get_gemini_keys()):
            if k in _DEAD_KEYS:
                continue
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json={
                        "contents": [{"parts": [{"text": clean}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                            },
                        },
                    },
                    timeout=(10, 40),
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    for p in parts:
                        inline = p.get("inlineData") or p.get("inline_data")
                        if inline and inline.get("data"):
                            raw = base64.b64decode(inline["data"])
                            mime = (inline.get("mimeType") or inline.get("mime_type") or "").lower()
                            tmp = out_wav.with_suffix(".raw_audio")
                            tmp.write_bytes(raw)
                            try:
                                if "wav" in mime:
                                    subprocess.run(
                                        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-ar", "24000", "-ac", "1", str(dry_wav)],
                                        check=True, timeout=45,
                                    )
                                else:
                                    subprocess.run(
                                        ["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(tmp), str(dry_wav)],
                                        check=True, timeout=45,
                                    )
                            finally:
                                tmp.unlink(missing_ok=True)
                            if dry_wav.exists() and dry_wav.stat().st_size > 4000:
                                generated = True
                                break
                    if generated:
                        break
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    _DEAD_KEYS.add(k)
                    continue
                elif r.status_code == 429:
                    time.sleep(1.0)
                    continue
                elif r.status_code == 404:
                    break
            except Exception:
                continue

    if not generated:
        print(f"   ℹ️ التبديل لصوت Edge TTS الاحتياطي ({voice})...", flush=True)
        if not _edge_tts_fallback(clean, voice, dry_wav):
            return False

    try:
        _apply_child_voice_fx(dry_wav, out_wav, speaker)
    finally:
        dry_wav.unlink(missing_ok=True)

    return out_wav.exists() and out_wav.stat().st_size > 4000


def _pick_topic(state: dict) -> dict:
    if FORCED_TOPIC_ID:
        for t in KIDS_STORY_TOPICS:
            if t["id"] == FORCED_TOPIC_ID:
                print(f"🎯 اختيار الحلقة المطلوبة: {t['id']} — {t['title']}", flush=True)
                return t
        print(f"⚠️ المعرف '{FORCED_TOPIC_ID}' غير موجود؛ سيتم الاختيار التلقائي.", flush=True)

    topic = KIDS_STORY_TOPICS[state["idx"] % len(KIDS_STORY_TOPICS)]
    state["idx"] += 1
    return topic


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

    state = {"idx": 0, "ep_count": 0}
    if STATE_FILE.exists():
        try:
            state.update(json.loads(STATE_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass

    topic = _pick_topic(state)
    state["ep_count"] += 1

    part_note = ""
    if topic.get("part") and topic.get("total_parts"):
        part_note = f"\n- تنبيه السلسلة: هذه الحلقة هي الجزء {topic['part']} من {topic['total_parts']}؛ أشر لذلك بلطف في البداية، وإذا لم يكن الجزء الأخير اختم الحوار بسؤال تشويقي للحلقة القادمة."

    prompt = f"""أنت مخرج ومؤلف قصص أطفال إسلامية تكتب حواراً دافئاً وبسيطاً جداً وسلساً وموثوقاً شرعياً للأطفال.

السلسلة: «{topic.get('series', 'حكايات هادفة')}»
القصة المطلوبة: «{topic['title']}»
ملخص الأحداث الصحيحة الملتزم بها (لا تضف روايات ضعيفة أو خرافات): {topic.get('plot_hint', topic['lesson'])}
الدرس المستفاد: {topic['lesson']}
البيئة الخيالية: {topic['setting']}{part_note}

الشخصيات المشاركة في الحوار (دون ذكر أسمائها في الكلام إطلاقاً):
1) الطفل الذكر (`boy`): ولد عمره 7 سنوات، فضولي وطيب، يتكلم بعربية بسيطة وطبيعية جداً.
2) الطفلة المحجبة الأولى (`girl`): بنت عمرها 6 سنوات ترتدي الحجاب، لطيفة وتطرح أسئلة ذكية بعربية بسيطة وعفوية.
3) الطفلة المحجبة الثانية (`mayar`): بنت صغيرة مرحة عمرها 6 سنوات ترتدي الحجاب (تذكّر: هي أنثى مؤنثة في كل الأفعال). تتحدث بعربية بسيطة جداً مع **لمسة عراقية خفيفة ولطيفة فقط** (كلمة خفيفة من حين لآخر مثل: صدق، كلش حلو، يا سلام، خوش) — **ممنوع المبالغة باللهجة أو استخدام كلمات موصلية صعبة أو ثقيلة!** يجب أن تظهر من 4 إلى 6 مرات موزعة على بداية ووسط ونهاية الحلقة.
4) الراوي (`narrator`): يسرد الأحداث بأسلوب حكواتي حنون وبسيط ومفهوم للطفل الصغير.

ضوابط إلزامية للأسلوب واللغة (مهم جداً):
- **البساطة والعفوية**: اكتب كل الحوارات والسرد بأسلوب سهل ومباشر وقريب من حديث الأطفال اليومي المهذب. **تجنب تماماً الفصحى البلاغية الثقيلة أو التراكيب المعقدة!**
- **تخفيف التشكيل**: لا تضع تشكيلاً كاملاً على كل الحروف، ضع فقط حركة خفيفة عند الضرورة لمنع التباس المعنى.
- **منع ذكر الأسماء**: يُمنع منعاً باتاً ذكر أي اسم للشخصيات الثلاث (زيد، نور، ميار) داخل `text` لا في بداية الحلقة ولا في وسطها ولا في نهايتها!

ضوابط إلزامية للآداب الإسلامية وترابط الصور مع القصة (مهم جداً!):
- **ترابط كل مشهد مع القصة**: في مشاهد الراوي (`narrator`) اجعل `who_visible` = `"nature_only"` غالباً ليرسم المشهد **أحداث القصة الحقيقية نفسها** (مثل: نملة صغيرة فوق ورقة شجر، هدهد يطير نحو واحة، حوت في بحر مضيء، قافلة في الصحراء، صخرة عند باب غار، قطة عند نبع ماء...) أو اجعل `who_visible` = `"boy"` أو `"girl"` أو `"mayar"` (شخصية واحدة فقط) لكي تطابق صور الشخصيات الأصلية! **تجنب استخدام `"all"` في كل مشاهد الراوي لأنها ترسم وجوهاً عشوائية!**
- **الآداب الإسلامية**: الفتاتان ترتديان حجاباً محتشماً ولباساً طويلاً محتشماً، والطفل بلباس محتشم. يُمنع منعاً باتاً تجسيد الأنبياء أو الملائكة أو الصحابة أو البالغين، ويُمنع أي ذكر للسحر أو الشعوذة أو التماثيل أو الصلبان أو المعازف أو الرقص أو أي مشهد مخل بالآداب الإسلامية.
- **الطول (~3 دقائق)**: قسّم القصة إلى {NUM_SEGMENTS} مشهداً مترابطاً، كل جملة بين 13 إلى 17 كلمة (~7 إلى 8 ثوانٍ للمشهد) ليصل مجموع الحلقة لحوالي 3 دقائق.
- لتطابق الشفاه: عندما يكون `speaker` هو `boy` اجعل `who_visible` = `"boy"`، وعندما يكون `girl` اجعل `who_visible` = `"girl"`، وعندما يكون `mayar` اجعل `who_visible` = `"mayar"`.
- لا تضع أقواس () أو رموز أو أرقاماً رقمية (اكتب الأعداد بالحروف) أو إيموجي داخل `text`.
- في كل مشهد اكتب `scene_action_en` بالإنكليزية يصف بدقة **الحدث الفعلي للجملة** أو ردة فعل الشخصية داخل القصة (وتأكد أن تشير للمتكلمة بـ `she / her` مع ذكر حجابها ولباسها المحتشم).

أعد JSON فقط:
{{
  "title": "عنوان جذاب ومختصر للأطفال (3-5 كلمات)",
  "moral_card": "درس القصة في جملة واحدة بسيطة ومبهجة للأطفال",
  "segments": [
    {{
      "speaker": "narrator|boy|girl|mayar",
      "text": "النص المنطوق البسيط هنا بدون أسماء شخصيات...",
      "who_visible": "boy|girl|mayar|nature_only|girls|boy_girl|boy_mayar|all",
      "scene_action_en": "specific 14-word scene action directly illustrating this exact story event inside {topic['setting']}"
    }}
  ]
}}"""

    res = _call_gemini_json(prompt)
    if not res or not res.get("segments"):
        raise RuntimeError("❌ تعذر توليد قصة الأطفال من Gemini.")

    voice_map = {
        "boy": "Puck",
        "girl": "Leda",
        "mayar": "Zephyr",
        "narrator": "Charon",
    }
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    work = Path(tempfile.mkdtemp(prefix="kids_tts_"))

    title_clean = _clean_tts_text(res.get("title") or topic["title"])
    moral_clean = _strip_character_names(_clean_tts_text(res.get("moral_card") or topic["lesson"]))

    raw_segments = list(res["segments"][:NUM_SEGMENTS])
    if not any(s.get("speaker") == "mayar" for s in raw_segments):
        print("   ⚠️ تنبيه: لم تظهر ميار في الحوار المولّد.", flush=True)

    raw_segments.append({
        "type": "moral",
        "speaker": "narrator",
        "text": f"وحكمة قصتنا اليوم يا أصدقاء: {moral_clean}. نلقاكم قريبا في حكاية جديدة ومفيدة بإذن الله.",
        "who_visible": "nature_only",
        "scene_action_en": "enchanted glowing fantasy garden bathed in warm golden sunbeams and floating fireflies",
    })

    wav_files = []
    built_segs = []
    cursor = 0.0

    try:
        for idx, seg in enumerate(raw_segments):
            sp = seg.get("speaker", "narrator")
            if sp not in voice_map:
                sp = "narrator"
            voice = voice_map[sp]
            txt = _strip_character_names(_clean_tts_text(seg.get("text") or ""))
            if not txt:
                continue

            wav_p = work / f"seg_{idx}.wav"
            if not _tts_segment(txt, voice, wav_p, speaker=sp):
                raise RuntimeError(f"❌ فشل توليد صوت المقطع {idx}")

            dur_s = float(
                subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(wav_p)],
                    capture_output=True, text=True,
                ).stdout.strip() or 6.5
            )

            who = seg.get("who_visible", "nature_only")
            if sp in ("boy", "girl", "mayar") and seg.get("type") != "moral":
                who = sp

            act = _FORBIDDEN_ACTION_RE.sub("nature", str(seg.get("scene_action_en", topic["setting"])))
            if who == "boy":
                char_desc = BOY_CHARACTER_DNA
            elif who == "girl":
                char_desc = GIRL_CHARACTER_DNA
            elif who == "mayar":
                char_desc = MAYAR_CHARACTER_DNA
            elif who == "girls":
                char_desc = f"{GIRL_CHARACTER_DNA}, standing happily beside {MAYAR_CHARACTER_DNA}"
            elif who == "boy_girl":
                char_desc = f"{BOY_CHARACTER_DNA}, standing happily next to {GIRL_CHARACTER_DNA}"
            elif who == "boy_mayar":
                char_desc = f"{BOY_CHARACTER_DNA}, standing happily next to {MAYAR_CHARACTER_DNA}"
            elif who in ("all", "both"):
                char_desc = f"{BOY_CHARACTER_DNA}, {GIRL_CHARACTER_DNA}, and {MAYAR_CHARACTER_DNA} standing happily together as friends in modest attire"
            else:
                char_desc = "uninhabited luminous enchanted fantasy nature story scenery, no human faces"

            full_scene_en = (
                "Cinematic live-action fantasy film still with 80% natural realism and 20% painterly Avatar Pandora digital art polish, "
                f"{char_desc}, {act}, {topic['setting']}, "
                "lush bioluminescent Pandora-style glowing flora, floating golden fireflies, sparkling crystal mist, "
                "soft luminous cinematic glow (no harsh pores or blemishes), modest Islamic attire, "
                "vertical 9:16 portrait composition, no Pixar cartoon, no 3D plastic toy look, no flat 2D animation, no text, no watermark"
            )

            built_segs.append({
                "type": seg.get("type", "dialogue"),
                "speaker": sp,
                "voice": voice,
                "who_visible": who,
                "text": txt,
                "start_sec": round(cursor, 3),
                "end_sec": round(cursor + dur_s, 3),
                "duration": round(dur_s, 3),
                "scene_prompt_en": full_scene_en,
                "fallback_query": topic.get("fb_query", "sunny nature meadow"),
            })
            cursor += dur_s
            wav_files.append(wav_p)

        concat_txt = work / "audio_list.txt"
        concat_txt.write_text("\n".join(f"file '{w.resolve()}'" for w in wav_files), encoding="utf-8")
        audio_mp3 = OUT_DIR / f"kids_{state['ep_count']:03d}_{ts}.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "libmp3lame", "-b:a", "96k", str(audio_mp3)],
            check=True, timeout=90,
        )

        ep_json = OUT_DIR / f"kids_{state['ep_count']:03d}_{ts}.json"
        ep_data = {
            "episode_number": state["ep_count"],
            "topic_id": topic["id"],
            "series": topic.get("series", "حكايات هادفة"),
            "part": topic.get("part"),
            "total_parts": topic.get("total_parts"),
            "title": title_clean,
            "moral_card": moral_clean,
            "total_duration": round(cursor, 3),
            "audio_path": str(audio_mp3),
            "segments": built_segs,
        }
        ep_json.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT_DIR / "latest_kids_ep.txt").write_text(str(ep_json), encoding="utf-8")

        STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ تم تأليف قصة الأطفال وصوتها: {ep_json.name} ({cursor:.1f} ث | {len(built_segs)} مشاهد)", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
