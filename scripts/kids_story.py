#!/usr/bin/env python3
"""
scripts/kids_story.py
=====================
مولد قصص الأطفال الإسلامية الحوارية + الصوت متعدد الشخصيات (النسخة السينمائية المربوطة ببنك تلجرام):
- الشخصيات: طفل طبيعي 100% (Puck) + طفلتان محجبتان طبيعيتان 100% (Leda / Zephyr) + الحكواتي (Charon).
- لغة الأطفال: لهجة شامية واضحة ولطيفة مائلة للفصحى المبسطة (بدون أي لهجة عراقية).
- لغة الحكواتي: فصحى مبسطة مضبوطة بالتشكيل الكامل الصحيح نحوياً وصرفياً وإعرابياً لمنع أي خطأ نطق أو هلوسة.
- إخراج سينمائي (Hook + B-Roll): يحدد 3-5 لقطات ترويسة ناطقة (lipsync_hook) وبقية المشاهد من بنك تلجرام (cinema_broll).
- يدعم 65 حلقة موثوقة بطول ~2.5-3 دقائق (20 مشهداً).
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
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"

BOY_NAME = os.getenv("KIDS_BOY_NAME", "زَيْد").strip() or "زَيْد"
GIRL_NAME = os.getenv("KIDS_GIRL_NAME", "نُور").strip() or "نُور"
MAYAR_NAME = os.getenv("KIDS_MAYAR_NAME", "مَيَّار").strip() or "مَيَّار"

NUM_SEGMENTS = max(4, min(28, int(os.getenv("KIDS_NUM_SEGMENTS", "20"))))
INTER_PAUSE_SEC = max(0.0, min(0.6, float(os.getenv("KIDS_PAUSE_SEC", "0.18"))))
FORCED_TOPIC_ID = os.getenv("KIDS_TOPIC_ID", "").strip()

_DEAD_KEYS: set[str] = set()

BOY_CHARACTER_DNA = (
    "a real-life natural 7-year-old Middle Eastern boy with smooth clean-shaven youthful child skin and zero facial hair, "
    "warm light-olive skin, neat thick dark hair, realistic expressive dark brown eyes, gentle friendly smile, "
    "wearing a clean modest long-sleeved ivory-white embroidered linen tunic shirt and dark full-length trousers"
)

GIRL_CHARACTER_DNA = (
    "a real-life natural 6-year-old Middle Eastern girl with fair rosy-cheeked skin, "
    "sweet innocent dark brown eyes, warm gentle smile, wearing a neat modest ivory-white hijab headscarf "
    "completely covering all her hair and neck, and a cozy modest long-sleeved cream-white embroidered dress"
)

MAYAR_CHARACTER_DNA = (
    "an adorable real-life natural 6-year-old Middle Eastern girl (female) with soft warm ivory skin, "
    "gentle rosy cheeks, sweet dimples on both cheeks when smiling, big sparkling dark brown eyes with long eyelashes, "
    "wearing a neat modest pastel teal-and-ivory hijab headscarf completely covering all her hair and neck, "
    "and a modest long-sleeved cream-white embroidered tunic dress"
)

KIDS_STORY_TOPICS = [
    {"id": "k01_ant", "series": "حيوانات القرآن", "title": "النملة الذكية وسليمان", "lesson": "حب الخير للناس والتنبيه على الخطر بأسلوب لطيف", "plot_hint": "نملة صغيرة تحذر أخواتها النملات من جيش سليمان وتقول ادخلوا مساكنكم، فيسمعها نبي الله سليمان ويتبسم ويشكر الله على نعمه.", "setting": "sunlit emerald valley with wildflowers and morning dew", "fb_query": "green meadow flowers"},
    {"id": "k02_hoopoe", "series": "حيوانات القرآن", "title": "الهدهد الأمين", "lesson": "الصدق في نقل الخبر والهمة العالية في طاعة الله", "plot_hint": "تأخر الهدهد ثم جاء بخبر صادق لنبي الله سليمان عن أهل سبأ الذين كانوا يعبدون الشمس، وحمل رسالة الهداية بذكاء وأمانة.", "setting": "sunny desert oasis with palm trees and turquoise spring water", "fb_query": "desert oasis palm trees"},
    {"id": "k03_whale", "series": "قصص الأنبياء", "title": "تسبيح يونس في الأعماق", "lesson": "الاستغفار واللجوء إلى الله وقت الضيق وعدم اليأس أبداً", "plot_hint": "ابتلع الحوت العظيم نبي الله يونس في ظلمات البحر، فنادى يونس ربه بالتسبيح لا إله إلا أنت سبحانك إني كنت من الظالمين فنجّاه الله.", "setting": "calm moonlit ocean shore with glowing turquoise waves", "fb_query": "moonlit ocean waves"},
    {"id": "k04_elephant", "series": "قصص القرآن", "title": "أصحاب الفيل وحماية البيت", "lesson": "الله يحمي بيته الحرام ولا يغلب قدرة الله شيء", "plot_hint": "جاء أبرهة بفيل ضخم لهدم الكعبة فبرك الفيل ورفض التقدم، وأرسل الله طيراً أبابيل حمت بيت الله الحرام.", "setting": "golden desert valley beneath dramatic sunlit clouds", "fb_query": "golden desert clouds"},
    {"id": "k05_crow", "series": "قصص القرآن", "title": "الغراب الذي علّم الإنسان", "lesson": "التأمل في مخلوقات الله والرحمة والتعلم", "plot_hint": "أرسل الله غراباً يبحث في الأرض ليعلم الإنسان كيف يدفن أخاه احتراماً وتقديراً، مع التحذير من الغضب والندم.", "setting": "peaceful emerald hillside with waterfall under morning sky", "fb_query": "morning mountains sky"},
    {"id": "k06_cave", "series": "قصص القرآن", "part": 1, "total_parts": 2, "title": "فتية الكهف والكلب الوفي", "lesson": "الثبات على الإيمان وحفظ الله لمن يتوكل عليه", "plot_hint": "الجزء الأول: فتية مؤمنون تركوا مدينتهم هرباً بدينهم ومعهم كلبهم الوفي، فلجأوا إلى كهف وناموا بحفظ الله مئات السنين.", "setting": "sunlit rocky cave entrance with green vines and morning mist", "fb_query": "sunlit forest cave"},
    {"id": "k07_two_gardens", "series": "قصص القرآن", "title": "صاحب الجنتين والشكر", "lesson": "شكر الله على النعم وعدم الغرور بالمال", "plot_hint": "رجل رزقه الله بستانين جميلين من العنب والنخيل فافتخر وتكبر ولم يقل ما شاء الله، فخسر بستانه ليعتبر أن النعم بيد الله.", "setting": "lush paradise orchard full of grapevines, date palms and stream", "fb_query": "fruit orchard stream"},
    {"id": "k08_honesty", "series": "روائع السيرة والتابعين", "title": "أمانة بائع اللبن", "lesson": "مراقبة الله في السر والعلن حتى لو لم يرنا أحد", "plot_hint": "في عهد عمر بن الخطاب، طلبت أم من ابنتها خلط اللبن بالماء ليلاً فرفضت الابنة وقالت إن كان عمر لا يرانا فإن رب عمر يرانا.", "setting": "traditional Middle Eastern stone courtyard with jasmine and warm lanterns", "fb_query": "traditional courtyard lantern"},
    {"id": "k09_parents", "series": "آداب وأخلاق", "title": "أجمل هدية لماما وبابا", "lesson": "بر الوالدين والكلمة الحلوة والدعاء لهما", "plot_hint": "الأطفال يتنافسون على إسعاد والديهم بمساعدة بسيطة وكلمة طيبة والدعاء لهما رب ارحمهما كما ربياني صغيرا.", "setting": "warm sunlit stone veranda overlooking a blooming garden", "fb_query": "sunny cozy window garden"},
    {"id": "k10_sharing", "series": "آداب وأخلاق", "title": "سر السعادة في العطاء", "lesson": "الصدقة ومشاركة الألعاب والطعام تزيد البركة", "plot_hint": "الأطفال يشاركون طعامهم وألعابهم مع صديق محتاج ويكتشفون حديث ما نقص مال من صدقة.", "setting": "sunny enchanted garden park under blooming trees and golden sunbeams", "fb_query": "sunny park blooming trees"},
    {"id": "k11_bismillah", "series": "آداب وأخلاق", "title": "قوة كلمة بسم الله", "lesson": "التسمية قبل الأكل واللعب والخروج تحفظنا بالبركة", "plot_hint": "يتعلم الأطفال كيف تحفظنا كلمة بسم الله وتبارك في طعامنا ويومنا وكيف نذكر الله عند الدخول والخروج.", "setting": "sunlit garden wooden table with fresh fruit and golden light", "fb_query": "fresh fruit sunlit table"},
    {"id": "k12_kindness_animals", "series": "قصص الصحيحين", "title": "الرفق بالقطة والعصفور", "lesson": "الرحمة بالحيوان تدخل الجنة", "plot_hint": "حكاية من السنة عن أهمية إطعام الحيوانات وسقيها وعدم حبسها أو إيذائها أبداً لأن في كل كبد رطبة أجراً.", "setting": "sunlit stone garden alley with a fluffy kitten near a fountain", "fb_query": "cute kitten garden"},
    {"id": "k13_truth", "series": "آداب وأخلاق", "title": "الصدق ينجّي دائماً", "lesson": "قول الحقيقة بشجاعة مهما كان الموقف صعباً", "plot_hint": "موقف كُسر فيه إناء بالخطأ فيختار الطفل قول الصدق امتثالاً لحديث إن الصدق يهدي إلى البر.", "setting": "sunlit wooden library veranda overlooking blooming flowers", "fb_query": "storybook wooden desk"},
    {"id": "k14_harm_removal", "series": "قصص الصحيحين", "title": "الحجر الذي في الطريق", "lesson": "إماطة الأذى عن الطريق صدقة يحبها الله", "plot_hint": "قصة الرجل الذي رأى غصن شوك في طريق الناس فأزاحه كي لا يؤذي المارة فشكر الله له وغفر له.", "setting": "cobblestone garden path beside a turquoise stream and flowers", "fb_query": "garden flower path"},
    {"id": "k15_dua_night", "series": "آداب وأخلاق", "title": "دعاء قبل النوم والأحلام الجميلة", "lesson": "الأذكار قبل النوم تحمينا وتملأ قلبنا سكينة", "plot_hint": "يتعلم الأطفال قراءة آية الكرسي والمعوذات ودعاء باسمك ربي وضعت جنبي قبل النوم.", "setting": "traditional balcony overlooking a starry crescent moon night sky", "fb_query": "starry night crescent moon"},
    {"id": "k16_gold_jar", "series": "قصص الصحيحين", "title": "جرة الذهب والأمانة العجيبة", "lesson": "الورع والأمانة وألا نأخذ ما ليس لنا", "plot_hint": "من صحيح البخاري: رجل اشترى أرضاً فوجد فيها جرة ذهب فأصر على إرجاعها للبائع، والبائع رفض أخذها، فحكم بينهما مصلح حكيم بالمشاركة والخير.", "setting": "sunlit farmland with golden wheat and green olive trees", "fb_query": "golden wheat field"},
    {"id": "k17_cave_p2", "series": "قصص القرآن", "part": 2, "total_parts": 2, "title": "استيقاظ فتية الكهف بعد ثلاثمئة عام", "lesson": "قدرة الله على حفظ المؤمنين وتدبير أمورهم", "plot_hint": "الجزء الثاني: استيقظ فتية الكهف فظنوا أنهم ناموا يوماً أو بعض يوم، ولما ذهب أحدهم بنقودهم القديمة إلى المدينة عرف الناس معجزة الله فيهم.", "setting": "golden sunlit hillside village gate with warm morning light", "fb_query": "ancient sunlit village"},
    {"id": "k18_anas_secret", "series": "أشبال حول الرسول", "title": "أنس بن مالك وكتم السر", "lesson": "حفظ الأسرار أمانة عظيمة حتى مع أقرب الناس", "plot_hint": "أرسل النبي صلى الله عليه وسلم الصحابي الجليل أنس بن مالك وهو صغير في حاجة، فتأخر عن أمه، وعندما سألته عن السبب قال إنه سر لرسول الله، فشجعته أمه على حفظ السر.", "setting": "peaceful sunlit palm courtyard with warm sand pathway", "fb_query": "sunny palm courtyard"},
    {"id": "k19_yusuf_p1", "series": "قصة نبي الله يوسف", "part": 1, "total_parts": 4, "title": "حلم يوسف والكواكب الأحد عشر", "lesson": "الاعتماد على الله والحذر من الغيرة والحسد بين الإخوة", "plot_hint": "الجزء الأول: رأى يوسف الصغير في منامه أحد عشر كوكباً والشمس والقمر ساجدة له، فنصحه أبوه يعقوب ألا يقص الرؤيا على إخوته خشية الحسد.", "setting": "starry night sky above a peaceful hill with silver moonlight", "fb_query": "starry sky hills"},
    {"id": "k20_yusuf_p2", "series": "قصة نبي الله يوسف", "part": 2, "total_parts": 4, "title": "يوسف في البئر وصبره الجميل", "lesson": "الله يحفظنا في أصعب اللحظات ولا يضيع الصابرين", "plot_hint": "الجزء الثاني: ألقى الإخوة يوسف في بئر عميقة، لكن الله طمأن قلبه وحفظه، ثم مرت قافلة مسافرة فأنقذته من البئر.", "setting": "sunlit desert oasis stone well surrounded by wildflowers", "fb_query": "desert stone well"},
    {"id": "k21_yusuf_p3", "series": "قصة نبي الله يوسف", "part": 3, "total_parts": 4, "title": "حلم السبع بقرات والسنابل الخضراء", "lesson": "العلم والحكمة والتخطيط للأزمات تنقذ الناس", "plot_hint": "الجزء الثالث: فسّر يوسف رؤية الملك عن سبع بقرات سمان وسبع عجاف، ووضع خطة ذكية لتخزين القمح لسبع سنوات فأنقذ الناس من الجوع.", "setting": "golden sunlit wheat fields beside a calm river and palm trees", "fb_query": "wheat fields river"},
    {"id": "k22_yusuf_p4", "series": "قصة نبي الله يوسف", "part": 4, "total_parts": 4, "title": "لقاء يوسف بإخوته وعفوه الكريم", "lesson": "العفو عند المقدرة وجمع شمل العائلة بالمحبة", "plot_hint": "الجزء الرابع: جاء إخوة يوسف يطلبون الطعام، فعرفهم يوسف وأكرمهم وعفا عنهم قائلاً لا تثريب عليكم اليوم، وعاد أبوه يعقوب سعيداً مبصراً.", "setting": "sunlit palace garden courtyard with fountains and white jasmine", "fb_query": "palace garden fountain"},
    {"id": "k23_three_cave_p1", "series": "قصص الصحيحين", "part": 1, "total_parts": 2, "title": "الصخرة التي أغلقت باب الغار", "lesson": "الدعاء بالأعمال الصالحة وقت الشدائد وبر الوالدين", "plot_hint": "الجزء الأول من الصحيحين: ثلاثة رجال دخلوا غاراً من المطر فسقطت صخرة أغلقت الباب، فدعا الأول ببره بوالديه وانتظاره لهما بالحليب حتى الصباح فتحركت الصخرة قليلاً.", "setting": "rainy mountain forest clearing with misty green rocks", "fb_query": "rainy misty mountain"},
    {"id": "k24_three_cave_p2", "series": "قصص الصحيحين", "part": 2, "total_parts": 2, "title": "أمانة الأجير وانفراج الصخرة", "lesson": "إعطاء كل ذي حق حقه والأمانة تفرج الكروب", "plot_hint": "الجزء الثاني من الصحيحين: دعا الثاني بعفته وخوفه من الله، ودعا الثالث بتثمير أجر أجير غائب حتى صار وادياً من الإبل والبقر وأعطاه إياه كاملاً، فانفرجت الصخرة وخرجوا.", "setting": "sunlight breaking through clouds over a lush green valley", "fb_query": "sunlight after rain valley"},
    {"id": "k25_nugair", "series": "أشبال حول الرسول", "title": "أبو عمير والعصفور الصغير", "lesson": "جبر الخواطر ومواساة الأصدقاء الحزانى بكلمة لطيفة", "plot_hint": "كان لطفل صغير اسمه أبو عمير عصفور اسمه النغير فمات وحزن الطفل، فكان النبي صلى الله عليه وسلم يمازحه بلطف ويواسيه قائلاً يا أبا عمير ما فعل النغير.", "setting": "sunlit flower garden with colorful fluttering songbirds", "fb_query": "little songbird garden"},
    {"id": "k26_cloud_garden", "series": "قصص الصحيحين", "title": "السحابة التي سقت بستان الصدقة", "lesson": "الإنفاق على الفقراء والعائلة يجلب البركة والرزق", "plot_hint": "من صحيح مسلم: سمع رجل صوتاً في سحابة يأمرها اسقِ حديقة فلان، فتبعها ووجد مزارعاً يقسم محصوله ثلاثة أثلاث للفقراء ولعياله ولزراعة البستان.", "setting": "lush green fruit orchard under rain clouds and rainbow", "fb_query": "rainbow green orchard"},
    {"id": "k27_ibrahim_p1", "series": "قصة نبي الله إبراهيم", "part": 1, "total_parts": 3, "title": "إبراهيم وتأمل النجوم والقمر", "lesson": "استخدام العقل والتفكر في الكون لنعرف عظمة الله", "plot_hint": "الجزء الأول: تأمل إبراهيم النجم ثم القمر ثم الشمس فلما غابت كلها عرف أن الخالق الدائم الذي لا يغيب هو الله وحده.", "setting": "clear twilight sky with crescent moon, stars and aurora", "fb_query": "twilight starry sky"},
    {"id": "k28_ibrahim_p2", "series": "قصة نبي الله إبراهيم", "part": 2, "total_parts": 3, "title": "النار تصبح برداً وسلاماً", "lesson": "قول الحق بشجاعة واليقين بأن الله يحفظ أولياءه", "plot_hint": "الجزء الثاني: أُشعلت نار عظيمة لإيذاء إبراهيم لأنه دعا لعبادة الله وحده، فدعا حسبنا الله ونعم الوكيل، فأمر الله النار كوني برداً وسلاماً على إبراهيم.", "setting": "glowing rose garden sparkling with warm golden fireflies", "fb_query": "glowing rose garden"},
    {"id": "k29_ibrahim_p3", "series": "قصة نبي الله إبراهيم", "part": 3, "total_parts": 3, "title": "زمزم وبناء الكعبة المشرفة", "lesson": "التوكل على الله في السعي والتعاون في طاعة الله", "plot_hint": "الجزء الثالث: سعت السيدة هاجر بين الصفا والمروة ففجّر الله ماء زمزم لولدها إسماعيل، ثم كبر إسماعيل وتعاون مع أبيه إبراهيم في بناء الكعبة.", "setting": "golden desert valley with crystal sparkling spring water", "fb_query": "desert spring water"},
    {"id": "k30_wood_sea", "series": "قصص الصحيحين", "title": "أمانة الخشبة في عرض البحر", "lesson": "التوكل على الله مع الحرص الشديد على رد الأمانات", "plot_hint": "من صحيح البخاري: رجل استدان ألف دينار وتوكل على الله كفيلاً، وعند السداد لم يجد سفينة فوضع المال في خشبة مجوفة وألقاها في البحر داعياً الله، فوصلت لأهلها تماماً.", "setting": "sparkling turquoise seashore with gentle waves", "fb_query": "sunny seashore waves"},
    {"id": "k31_eating_adab", "series": "أشبال حول الرسول", "title": "الدرس الذهبي على مائدة الطعام", "lesson": "التسمية والأكل باليمين ومن أمامنا دون إزعاج", "plot_hint": "كانت يد الغلام عمر بن أبي سلمة تطيش في الصحفة، فعلمه النبي صلى الله عليه وسلم بلطف: يا غلام سم الله وكل بيمينك وكل مما يليك.", "setting": "cozy garden picnic mat with dates, figs and fresh fruit", "fb_query": "garden fruit picnic"},
    {"id": "k32_musa_p1", "series": "قصة نبي الله موسى", "part": 1, "total_parts": 4, "title": "صندوق موسى في نهر النيل", "lesson": "حفظ الله وعنايته لا يعجزهما شيء مهما بدا الخطر كبيراً", "plot_hint": "الجزء الأول: وضعت أم موسى رضيعها في صندوق في النهر بأمر الله، فحمله الماء بأمان إلى قصر فرعون وعاد موسى إلى حضن أمه ليرضع.", "setting": "calm shimmering blue river lined with lush green reeds", "fb_query": "calm blue river reeds"},
    {"id": "k33_musa_p2", "series": "قصة نبي الله موسى", "part": 2, "total_parts": 4, "title": "موسى ومساعدة الفتاتين عند البئر", "lesson": "المروءة ومساعدة الضعفاء دون انتظار مقابل", "plot_hint": "الجزء الثاني: وصل موسى إلى ماء مدين ورأى فتاتين تنتظران لسقي أغنامهما فسقى لهما بشهامة وأدب ثم دعا ربي إني لما أنزلت إلي من خير فقير.", "setting": "peaceful pasture near a stone water well with white sheep", "fb_query": "meadow sheep water"},
    {"id": "k34_musa_p3", "series": "قصة نبي الله موسى", "part": 3, "total_parts": 4, "title": "العصا والبحر المنشق باليقين", "lesson": "الثقة التامة بنصر الله حتى لو أُغلقت كل الأبواب", "plot_hint": "الجزء الثالث: وقف قوم موسى أمام البحر وخلفهم جيش فرعون، فقال موسى بيقين كلا إن معي ربي سيهدين، فضرب البحر بعصاه فانشق طريقاً يبساً.", "setting": "dramatic sunlit ocean shoreline with parting turquoise waves", "fb_query": "ocean shoreline sunlight"},
    {"id": "k35_musa_p4", "series": "قصة نبي الله موسى", "part": 4, "total_parts": 4, "title": "موسى والخضر وتواضع المتعلم", "lesson": "طلب العلم والتواضع والصبر على فهم حكمة الله", "plot_hint": "الجزء الرابع: سافر نبي الله موسى ليتعلم من الخضر، ورأى كيف يخرق السفينة ويبني الجدار ليتيمين ليعلم أن أقدار الله كلها رحمة وحكمة خفية.", "setting": "serene coastal harbor with wooden boats under golden sky", "fb_query": "wooden boats calm sea"},
    {"id": "k36_three_tested", "series": "قصص الصحيحين", "title": "شكر النعمة في قصة الثلاثة", "lesson": "الاعتراف بفضل الله ومساعدة المحتاجين بعد الغنى", "plot_hint": "من الصحيحين: ثلاثة ابتلاهم الله فشفاهم وأغناهم بالإبل والبقر والغنم، ثم امتحنهم مَلَك بزي سائل فقير، فبخل الأولان وشكر الثالث وتصدق فأبقى الله نعمته.", "setting": "rolling green pastures with flocks of sheep under blue sky", "fb_query": "green pasture sheep"},
    {"id": "k37_ibn_abbas", "series": "أشبال حول الرسول", "title": "احفظ الله يحفظك", "lesson": "التوكل على الله والاستعانة به في كل أمورنا", "plot_hint": "وصية النبي صلى الله عليه وسلم لعبد الله بن عباس وهو صغير: يا غلام احفظ الله يحفظك، احفظ الله تجده تجاهك، إذا سألت فاسأل الله.", "setting": "serene sunlit desert trail with tall date palms", "fb_query": "sunny palm trail"},
    {"id": "k38_burnt_garden", "series": "قصص القرآن", "title": "أصحاب البستان وحق المسكين", "lesson": "البركة في مشاركة الفقراء وليس في البخل والمنع", "plot_hint": "أصحاب بستان قرروا قطف الثمار سراً في الصباح كي لا يعطوا الفقراء شيئاً، ففقدوا الثمار ليتوبوا ويستغفروا ويعلموا أن العطاء يزيد الرزق.", "setting": "morning misty fruit garden with golden sunbeams", "fb_query": "misty morning garden"},
    {"id": "k39_luqman_p1", "series": "وصايا لقمان الحكيم", "part": 1, "total_parts": 3, "title": "الله يرى حبة الخردل في الصخرة", "lesson": "مراقبة الله في السر والعلن لأن علمه محيط بكل شيء", "plot_hint": "وصية لقمان لابنه: أن حبة صغيرة لو كانت داخل صخرة أو في السماوات أو الأرض يأت بها الله، لذا نحسن أفعالنا دائماً.", "setting": "luminous meadow blossoms with tiny golden dewdrops", "fb_query": "sparkling meadow seeds"},
    {"id": "k40_luqman_p2", "series": "وصايا لقمان الحكيم", "part": 2, "total_parts": 3, "title": "الصلاة والصبر والأمر بالمعروف", "lesson": "المحافظة على الصلاة والصبر على ما يصيبنا", "plot_hint": "وصية لقمان لابنه: أقم الصلاة وأمر بالمعروف وانه عن المنكر واصبر على ما أصابك إن ذلك من عزم الأمور.", "setting": "bright sunlit Islamic courtyard with blooming flowers", "fb_query": "peaceful sunny courtyard"},
    {"id": "k41_luqman_p3", "series": "وصايا لقمان الحكيم", "part": 3, "total_parts": 3, "title": "اقصد في مشيك واغضض من صوتك", "lesson": "التواضع وخفض الصوت والابتسامة اللطيفة للناس", "plot_hint": "وصية لقمان لابنه في الأدب الاجتماعي: لا تصعر خدك للناس ولا تمش متكبراً واخفض صوتك عند الكلام لأن التواضع يجمّل الأخلاق.", "setting": "clean cobblestone park walkway lined with flowering trees", "fb_query": "flowering park path"},
    {"id": "k42_nuh_p1", "series": "قصص الأنبياء", "part": 1, "total_parts": 2, "title": "صبر نوح وبناء السفينة", "lesson": "الصبر على السخرية والعمل الجاد بأمر الله", "plot_hint": "الجزء الأول: دعا نوح قومه مئات السنين بصبر، ولما أمره الله ببناء سفينة كبيرة على اليابسة عمل بإتقان ولم يلتفت لاستهزاء القوم.", "setting": "sunlit forest valley with lush trees and golden sky", "fb_query": "forest valley sunlight"},
    {"id": "k43_nuh_p2", "series": "قصص الأنبياء", "part": 2, "total_parts": 2, "title": "الحيوانات في سفينة النجاة", "lesson": "حفظ الله للمؤمنين والرحمة بجميع المخلوقات", "plot_hint": "الجزء الثاني: ركب المؤمنون وزوجان من كل الحيوانات والطيور في السفينة التي جرت بهم في موج كالجبال حتى هدأت المياه واستقرت بسلام.", "setting": "calm ocean beneath a bright rainbow and clear sky", "fb_query": "ocean rainbow clear sky"},
    {"id": "k44_dog_water", "series": "قصص الصحيحين", "title": "الرجل الذي سقى الكلب العطشان", "lesson": "الرحمة بالحيوان سبب لمغفرة الذنوب ودخول الجنة", "plot_hint": "من الصحيحين: رجل اشتد به العطش فنزل بئراً وشرب، ثم رأى كلباً يلهث يأكل الثرى من العطش فنزل ثانية وملأ خفه بالماء وسقى الكلب فشكر الله له.", "setting": "warm desert oasis beside a stone well with cool water", "fb_query": "oasis stone well"},
    {"id": "k45_hasan_dates", "series": "أشبال حول الرسول", "title": "الحسن الصغير وتمرة الصدقة", "lesson": "الالتزام بالحلال والأمانة منذ الصغر", "plot_hint": "أخذ الحسن بن علي وهو طفل صغير تمرة من تمر الصدقة فوضعها في فمه، فقال له النبي صلى الله عليه وسلم بلطف كخ كخ ارم بها إنا لا نأكل الصدقة.", "setting": "sunny date palm grove with baskets of golden ripe dates", "fb_query": "date palm grove"},
    {"id": "k46_sulaiman_hoopoe", "series": "قصص الأنبياء", "title": "سليمان والطيور والريح المسخرة", "lesson": "شكر الله على النعم والعلم النافع", "plot_hint": "علّم الله نبي الله سليمان منطق الطير وسخر له الريح، ومع كل هذا الملك العظيم كان متواضعاً يشكر الله قائلاً هذا من فضل ربي.", "setting": "breezy emerald mountain meadow with soaring birds", "fb_query": "birds soaring green mountains"},
    {"id": "k47_dhulqarnain_p1", "series": "قصص القرآن", "part": 1, "total_parts": 2, "title": "رحلات ذي القرنين العادل", "lesson": "استخدام القوة في العدل ونصرة المظلومين", "plot_hint": "الجزء الأول: ملك صالح آتاه الله أسباب القوة فطاف الأرض شرقاً وغرباً يحكم بالعدل ويكرم الصالحين ولا يظلم أحداً.", "setting": "sunlit mountain pass overlooking shimmering lakes at sunset", "fb_query": "sunset mountain pass"},
    {"id": "k48_dhulqarnain_p2", "series": "قصص القرآن", "part": 2, "total_parts": 2, "title": "التعاون في بناء السد العظيم", "lesson": "العمل الجماعي والإتقان وإرجاع الفضل لله", "plot_hint": "الجزء الثاني: طلب قوم مظلومون من ذي القرنين الحماية فرفض أخذ مالهم وقال أعينوني بقوة وبنوا معاً سداً متيناً، ثم قال هذا رحمة من ربي.", "setting": "majestic twin mountain cliffs bathed in warm golden light", "fb_query": "majestic mountain cliffs"},
    {"id": "k49_salih_camel", "series": "قصص الأنبياء", "title": "ناقة صالح وتقاسم الماء بعدل", "lesson": "احترام آيات الله والعدل والوفاء بالوعد", "plot_hint": "أخرج الله لقوم ثمود ناقة معجزة تشرب يوماً ويشربون يوماً، ونهاهم نبيهم صالح عن إيذائها ليعتبروا بقدرة الله.", "setting": "warm sandstone desert canyon with wildflowers and spring", "fb_query": "sandstone canyon desert"},
    {"id": "k50_dawud", "series": "قصص الأنبياء", "title": "الفتى الشجاع داود وجالوت", "lesson": "الشجاعة بالإيمان لا بحجم الجسم ولا كثرة العدد", "plot_hint": "وقف الفتى المؤمن داود أمام جالوت المتكبر بقوة الإيمان بالله لا بالكثرة، فنصره الله وآتاه الملك والحكمة، وكانت الجبال تسبح معه.", "setting": "green valley surrounded by sunlit mountain peaks", "fb_query": "green valley mountains"},
    {"id": "k51_mosque_woman", "series": "قصص الصحيحين", "title": "شرف تنظيف المسجد والاهتمام بالآخرين", "lesson": "نظافة المساجد وتفقّد أصدقائنا إذا غابوا", "plot_hint": "من الصحيحين: كانت امرأة تنظف المسجد النبوي ليحبها الناس وتخدم بيت الله، فلما غابت سأل عنها النبي صلى الله عليه وسلم وفاءً وتقديراً لعملها.", "setting": "serene sunlit Islamic marble courtyard archways", "fb_query": "sunlit courtyard arches"},
    {"id": "k52_amru_imam", "series": "أشبال حول الرسول", "title": "عمرو بن سلمة الإمام الصغير", "lesson": "حفظ القرآن يرفع صاحبه ولو كان صغيراً في السن", "plot_hint": "في صحيح البخاري: حفظ عمرو بن سلمة وهو طفل صغير سوراً كثيرة من القرآن لأنه كان يتعلم من المسافرين، فاختاره قومه إماماً لهم.", "setting": "peaceful starry desert oasis lit by warm golden lanterns", "fb_query": "lanterns starry oasis"},
    {"id": "k53_abu_talha", "series": "أشبال حول الرسول", "title": "إيثار الضيف في ليلة المطر", "lesson": "إكرام الضيف وإيثار الآخرين على أنفسنا", "plot_hint": "من الصحيحين: استضاف أبو طلحة وأم سليم ضيفاً ولم يكن عندهما إلا طعام الصغار، فنوّما الأولاد وأطفآ السراج ليأكل الضيف ويشبع، فأكرمهما الله وعجب لفعلهما.", "setting": "cozy traditional home courtyard with warm lantern glow", "fb_query": "warm lantern home"},
    {"id": "k54_tolerant_merchant", "series": "قصص الصحيحين", "title": "التاجر السهل المتسامح", "lesson": "السماحة في البيع والشراء ومساعدة المتعثرين", "plot_hint": "من الصحيحين: كان تاجر أمين يقول لعماله تجاوزوا عن المعسر لعل الله أن يتجاوز عنا، فغفر الله له برحمته بالناس.", "setting": "bright cheerful orchard garden with baskets of fresh fruit", "fb_query": "fruit baskets market"},
    {"id": "k55_palm_trunk", "series": "قصص الصحيحين", "title": "بكاء جذع النخلة شوقاً للنبي", "lesson": "محبة النبي صلى الله عليه وسلم تملأ القلوب بالخير", "plot_hint": "من صحيح البخاري: كان للنبي صلى الله عليه وسلم جذع نخلة يخطب عنده، فلما صُنع منبر جديد حنّ الجذع وبكى كالطفل، فنزل النبي واحتضنه حتى هدأ.", "setting": "warm golden palm grove filled with sunbeams and stillness", "fb_query": "golden palm grove"},
    {"id": "k56_boy_ditch", "series": "قصص الصحيحين", "title": "شجاعة الغلام المؤمن", "lesson": "الثبات على التوحيد واليقين بأن الله يحمي الحق", "plot_hint": "من صحيح مسلم: غلام ذكي تعلّم التوحيد ودعا الله فشفى الناس بإذن الله وعلّم أهل مدينته الإيمان بالله وحده بشجاعة عجيبة.", "setting": "sunlit mountain cliff overlooking calm turquoise sea", "fb_query": "cliff overlooking sea"},
    {"id": "k57_cow_israel", "series": "قصص القرآن", "title": "البقرة والبر بالوالدين", "lesson": "طاعة أوامر الله بسرعة وفضل البر بالأم", "plot_hint": "أمر الله القوم بذبح بقرة فكثر سؤالهم وتعجيزهم، ووجدوا البقرة المطلوبة عند شاب بار بأمه فأكرمه الله برزق وفير لبره بأمه.", "setting": "lush sunlit green pasture with wildflowers and morning mist", "fb_query": "green pasture flowers"},
    {"id": "k58_qarun", "series": "قصص القرآن", "title": "قارون وكنوز الأرض", "lesson": "المال أمانة من الله فلا نتكبر به على أصدقائنا", "plot_hint": "رزق الله قارون كنوزاً كثيرة فنصحه الصالحون ألا يفرح متكبراً وأن يحسن للناس كما أحسن الله إليه، فلما تكبر زالت نعمته ليتعلم الناس التواضع.", "setting": "peaceful sunlit hillside garden overlooking clear springs", "fb_query": "hillside garden spring"},
    {"id": "k59_uzair", "series": "قصص القرآن", "title": "القرية التي عادت للحياة", "lesson": "تأمل قدرة الله في إحياء الأرض والنبات والطعام", "plot_hint": "مر رجل صالح بقرية خاوية وتعجب كيف يحييها الله، فأماته الله مئة عام ثم بعثه فرأى طعامه لم يتغير ونظر كيف تحيا العظام والأرض بقدرة الله.", "setting": "blooming ancient stone garden overgrown with emerald vines", "fb_query": "vine covered garden ruins"},
    {"id": "k60_ayyub", "series": "قصص الأنبياء", "title": "صبر أيوب وعين الشفاء", "lesson": "الصبر الجميل وقت المرض والدعاء بالشفاء", "plot_hint": "صبر نبي الله أيوب على المرض سنوات طويلة ولسانه يذكر الله ويشكره، ثم دعا ربي إني مسني الضر وأنت أرحم الراحمين فأخرج الله له عين ماء باردة شفته.", "setting": "crystal clear mountain spring bubbling beside green ferns", "fb_query": "mountain spring ferns"},
    {"id": "k61_abubakr_umar", "series": "أشبال حول الرسول", "title": "سباق أبي بكر وعمر في الخير", "lesson": "التنافس الجميل في مساعدة الناس والصدقة", "plot_hint": "تنافس الصحابة الكرام في إطعام الفقراء وزيارة المرضى والإنفاق في الخير، نتعلم منه كيف نتسابق في الأعمال الصالحة بحب بدون غيرة.", "setting": "bright sunlit garden pavilion with baskets of dates and figs", "fb_query": "garden pavilion dates"},
    {"id": "k62_wudu_light", "series": "العبادات والعقيدة", "title": "نور الوضوء والنظافة", "lesson": "الوضوء ينظف جسمنا وينير وجهنا يوم القيامة", "plot_hint": "يتعلم الأطفال سنن الوضوء بترتيب ممتع واقتصاد في الماء، وكيف يُعرف المسلمون بنور الوضوء والنظافة الدائمة.", "setting": "crystal clear garden fountain sparkling with morning water droplets", "fb_query": "crystal water fountain"},
    {"id": "k63_where_allah", "series": "العبادات والعقيدة", "title": "الله يرانا ويسمعنا في كل مكان", "lesson": "معرفة الله وأسمائه الحسنى السميع البصير اللطيف", "plot_hint": "حوار لطيف بين الأطفال وهم يتأملون السماء والطيور عن عظمة الله سبحانه الذي خلقنا ويرانا ويسمع دعاءنا في أي وقت.", "setting": "magical twilight hill beneath glowing stars and pastel aurora", "fb_query": "twilight hill stars"},
    {"id": "k64_good_word", "series": "آداب وأخلاق", "title": "الكلمة الطيبة مثل الشجرة المثمرة", "lesson": "الابتسامة والكلمة الحلوة صدقة تزرع المحبة", "plot_hint": "تطبيق عملي لآية الكلمة الطيبة كشجرة طيبة وحديث الكلمة الطيبة صدقة، وكيف نبتعد عن السخرية والألقاب السيئة.", "setting": "majestic blooming fruit tree bathed in warm golden sunbeams", "fb_query": "blooming tree butterflies"},
    {"id": "k65_permission", "series": "آداب وأخلاق", "title": "أدب الاستئذان واحترام الخصوصية", "lesson": "طرق الباب بلطف ثلاثاً قبل دخول أي غرفة", "plot_hint": "يتعلم الأطفال أدب الاستئذان في القرآن والسنة وطرق الباب بلطف وعدم أخذ أغراض الآخرين إلا بإذنهم.", "setting": "cozy sunlit wooden garden porch with hanging flower baskets", "fb_query": "wooden porch flowers"},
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


def _validate_and_fix_arabic_text(text: str) -> str:
    t = (text or "").replace("ﷺ", "صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ")
    t = re.sub(r"[()\[\]﴿﴾«»\"'`*#@_•/\\|~=+—–\-]", " ", t)
    t = re.sub(r"[a-zA-Z]", " ", t)
    t = re.sub(r"س[\u064B-\u065F]*و[\u064B-\u065F]*ر[\u064B-\u065F]*ة[\u064B-\u065F]*\s+ال[\u064B-\u065F]*إ[\u064B-\u065F]*ن[\u064B-\u065F]*س[\u064B-\u065F]*", "سِيرَةِ أَنَسٍ", t)
    t = re.sub(r"س[\u064B-\u065F]*و[\u064B-\u065F]*ر[\u064B-\u065F]*ة[\u064B-\u065F]*\s+ا[\u064B-\u065F]*ل[\u064B-\u065F]*ا[\u064B-\u065F]*ن[\u064B-\u065F]*س[\u064B-\u065F]*", "سِيرَةِ أَنَسٍ", t)
    for nm in (BOY_NAME, GIRL_NAME, MAYAR_NAME, "زَيْد", "نُور", "مَيَّار", "زيد", "نور", "ميار"):
        if nm:
            t = re.sub(rf"(?:يَا\s+|يا\s+)?{re.escape(nm)}[،,!؟.\s]*", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return _enforce_malak(t)


def _load_bank_tags() -> tuple[list[str], list[str]]:
    worlds = [
        "world_enchanted_forest", "world_crystal_waterfall", "world_desert_oasis", "world_desert_sunrise",
        "world_ocean_day", "world_ocean_night", "world_starry_aurora", "world_mosque_courtyard",
        "world_tasbih_beads", "world_lantern_courtyard", "world_fruit_orchard", "world_golden_wheat",
        "world_rainy_mist", "world_calm_river", "world_volcano_canyon", "world_library_sunlit",
        "islamic_ababil_elephant", "islamic_cave_sleepers", "islamic_sea_parting", "islamic_ark_flood",
        "islamic_desert_spring", "islamic_fire_to_roses", "islamic_stone_well", "islamic_river_basket",
        "islamic_bilqis_sheba", "islamic_paradise_gates", "islamic_angels_light",
        "story_ant_leaf", "story_hoopoe_flight", "story_whale_ocean", "story_elephants_valley",
        "story_crow_hillside", "story_kitten_fountain", "story_songbirds_garden", "story_dog_oasis",
        "story_sheep_meadow", "story_camel_canyon", "story_wooden_boat", "story_fruit_picnic",
        "char_kids_seashore_play", "char_kids_boat_ride", "char_kids_garden_walk",
        "char_kids_stargazing_wonder", "char_kids_sharing_courtyard", "char_zayd_pointing_wonder",
        "char_mayar_butterfly_finger", "char_kids_playing_birds", "char_mayar_react_garden",
        "char_nour_reading_courtyard",
    ]
    overlays = [
        "fx_butterflies_glass", "fx_golden_fireflies", "fx_flower_petals",
        "fx_sunbeams_dust", "fx_stardust_shimmer", "fx_soft_mist",
    ]
    if MANIFEST_FILE.exists():
        try:
            items = json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", [])
            w_list = [it["tag"] for it in items if it.get("scope") != "romance" and it.get("kind") not in ("overlay", "char_portrait")]
            o_list = [it["tag"] for it in items if it.get("scope") != "romance" and it.get("kind") == "overlay"]
            if w_list:
                worlds = w_list
            if o_list:
                overlays = o_list
        except Exception:
            pass
    return worlds, overlays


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
                gen_cfg: dict = {"maxOutputTokens": 6144, "responseMimeType": "application/json"}
                if use_temperature:
                    gen_cfg["temperature"] = 0.55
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
                        json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"maxOutputTokens": 6144, "responseMimeType": "application/json"}},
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
    if pause_sec <= 0.01 or not wav_path.exists():
        return
    tmp_pad = wav_path.with_suffix(".pad.wav")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), "-af", f"apad=pad_dur={pause_sec:.3f}", "-ar", "24000", "-ac", "1", str(tmp_pad)],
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
    cfg = {"boy": (75.0, 450.0, 1.15, 224.0), "girl": (100.0, 550.0, 1.10, 256.0), "mayar": (100.0, 550.0, 1.12, 266.0)}.get(speaker)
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
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_pm), "-af", "highpass=f=90,lowpass=f=9500", "-ar", "24000", "-ac", "1", str(out_wav)], check=True, timeout=30)
            tmp_pm.unlink(missing_ok=True)
            if out_wav.exists() and out_wav.stat().st_size > 4000:
                _pad_silence_tail(out_wav, INTER_PAUSE_SEC)
                return
        except Exception as e:
            print(f"   ⚠️ Parselmouth فشل ({speaker}): {str(e)[:70]}", flush=True)

    gentle = {"boy": 1.14, "girl": 1.10, "mayar": 1.12}.get(speaker, 1.0)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_wav), "-af", f"asetrate=24000*{gentle},aresample=24000,atempo={1.0/gentle:.4f}", "-ar", "24000", "-ac", "1", str(out_wav)],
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
    edge_map = {"Leda": ("ar-SY-AmanyNeural", "+4Hz"), "Zephyr": ("ar-SY-AmanyNeural", "+8Hz"), "Puck": ("ar-SY-LaithNeural", "+6Hz"), "Charon": ("ar-SA-HamedNeural", "+0Hz")}
    e_voice, pitch = edge_map.get(voice, ("ar-SA-HamedNeural", "+0Hz"))
    tmp_mp3 = out_wav.with_suffix(".edge.mp3")
    try:
        async def _run():
            await edge_tts.Communicate(clean, e_voice, rate="-2%", pitch=pitch).save(str(tmp_mp3))
        asyncio.run(_run())
        if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1000:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_mp3), "-ar", "24000", "-ac", "1", str(out_wav)], check=True, timeout=45)
            return out_wav.exists() and out_wav.stat().st_size > 4000
    except Exception:
        pass
    finally:
        tmp_mp3.unlink(missing_ok=True)
    return False


def _tts_segment(text: str, voice: str, out_wav: Path, speaker: str = "narrator") -> bool:
    clean = _validate_and_fix_arabic_text(text)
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
                    json={"contents": [{"parts": [{"text": clean}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                    timeout=(10, 40),
                )
                if r.status_code == 200:
                    for p in (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", []):
                        inline = p.get("inlineData") or p.get("inline_data")
                        if inline and inline.get("data"):
                            raw = base64.b64decode(inline["data"])
                            mime = (inline.get("mimeType") or inline.get("mime_type") or "").lower()
                            tmp = out_wav.with_suffix(".raw_audio")
                            tmp.write_bytes(raw)
                            try:
                                if "wav" in mime:
                                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-ar", "24000", "-ac", "1", str(dry_wav)], check=True, timeout=45)
                                else:
                                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(tmp), str(dry_wav)], check=True, timeout=45)
                            finally:
                                tmp.unlink(missing_ok=True)
                            if dry_wav.exists() and dry_wav.stat().st_size > 4000:
                                generated = True
                                break
                    if generated:
                        break
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    _DEAD_KEYS.add(k)
                elif r.status_code == 429:
                    time.sleep(1.0)
                elif r.status_code == 404:
                    break
            except Exception:
                continue
    if not generated:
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
                return t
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
    world_tags, overlay_tags = _load_bank_tags()

    part_note = ""
    if topic.get("part") and topic.get("total_parts"):
        part_note = f"\n- تنبيه السلسلة: هذه الحلقة هي الجزء {topic['part']} من {topic['total_parts']}؛ أشر لذلك بلطف في البداية، وإذا لم يكن الجزء الأخير اختم بسؤال تشويقي للحلقة القادمة."

    prompt = f"""أنت مخرج ومؤلف قصص أطفال إسلامية محترف تلتزم بالدقة الشرعية الكاملة والضبط اللغوي والنحوي والصرفي السليم.

السلسلة: «{topic.get('series', 'حكايات هادفة')}»
القصة المطلوبة: «{topic['title']}»
ملخص الأحداث الصحيحة الملتزم بها حرفياً (ممنوع تأليف أسماء سور أو روايات غير موجودة): {topic.get('plot_hint', topic['lesson'])}
الدرس المستفاد: {topic['lesson']}{part_note}

قواعد اللغة والتشكيل والنحو (إلزامية 100%):
1) **الراوي (`narrator`)**: يتحدث **فصحى مبسطة واضحة للأطفال**، مضبوطة **بالتشكيل الكامل الصحيح نحوياً وصرفياً وإعرابياً** (حركات أواخر الكلمات والهمزات والشدة مضبوطة بدقة) ليقرأها الصوت بنطق سليم مئة بالمئة!
2) **الأطفال (`boy`, `girl`, `mayar`)**: يتحدثون **لهجة شامية واضحة ولطيفة ومهذبة جداً مائلة للفصحى المبسطة** (مثل: «يَا سَلَام، شُو حِلُو، عَنْ جَد، كْتِير جَمِيل، شُو رَأْيَكُن، مَا أَحْلَاهَا») — **يُمنع منعاً باتاً استخدام اللهجة العراقية أو أي مفردات غريبة!** ضع التشكيل الضروري على الكلمات الشامية لتُنطق بنعومة ووضوح.
3) **منع ذكر الأسماء**: يُمنع منعاً باتاً ذكر أسماء الشخصيات الثلاث (زيد، نور، ميار) داخل `text` لا في البداية ولا في الوسط ولا في النهاية.

هندسة الإخراج السينمائي وربط بنك المشاهد:
- قسّم القصة إلى {NUM_SEGMENTS} مشهداً قصيراً (13-17 كلمة للمشهد ≈ 7 ثوانٍ).
- اختر **4 مشاهد فقط** في بداية ووسط ونهاية الحوار بدور `"shot_role": "lipsync_hook"` (ترويسة متكلم قصيرة يظهر فيها الطفل/الطفلة يتكلم جملة مفتاحية مثل: «لَمَّا سَمِعْنَا قِصَّةَ البَحْر...»)، واجعل بقية المشاهد (`~16` مشهداً) بدور `"shot_role": "cinema_broll"` (خيال المشهد الفعلي: أطفال يلعبون/يتأملون/حيوانات القصة/عوالم سحرية!).
- في كل مشهد اختر:
  - `"bank_tag"`: الوسم الأنسب من القائمة التالية: {json.dumps(world_tags, ensure_ascii=False)}
  - `"overlay_tag"`: إما `"none"` أو وسم مؤثر من: {json.dumps(overlay_tags, ensure_ascii=False)}
- التزم بالآداب الإسلامية: الفتاتان محجبتان، وممنوع تجسيد الأنبياء أو الملائكة أو الصحابة أو السحر أو المعازف.

أعد JSON فقط:
{{
  "title": "عنوان جذاب ومختصر للأطفال (3-5 كلمات)",
  "moral_card": "درس القصة في جملة واحدة مضبوطة بالشكل",
  "segments": [
    {{
      "speaker": "narrator|boy|girl|mayar",
      "shot_role": "lipsync_hook|cinema_broll",
      "text": "النص المنطوق هنا مضبوطاً بالشكل...",
      "who_visible": "boy|girl|mayar|nature_only|all",
      "bank_tag": "tag_from_list",
      "overlay_tag": "none|fx_tag_from_list",
      "scene_action_en": "short 12-word realistic cinema description inside {topic['setting']}"
    }}
  ]
}}"""

    res = _call_gemini_json(prompt)
    if not res or not res.get("segments"):
        raise RuntimeError("❌ تعذر توليد قصة الأطفال من Gemini.")

    voice_map = {"boy": "Puck", "girl": "Leda", "mayar": "Zephyr", "narrator": "Charon"}
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    work = Path(tempfile.mkdtemp(prefix="kids_tts_"))

    title_clean = _validate_and_fix_arabic_text(res.get("title") or topic["title"])
    moral_clean = _validate_and_fix_arabic_text(res.get("moral_card") or topic["lesson"])

    raw_segments = list(res["segments"][:NUM_SEGMENTS])
    raw_segments.append({
        "type": "moral",
        "speaker": "narrator",
        "shot_role": "cinema_broll",
        "text": f"وَحِكْمَةُ قِصَّتِنَا اليَوْمَ يَا أَصْدِقَاءُ: {moral_clean}. نَلْقَاكُمْ قَرِيباً فِي حِكَايَةٍ جَدِيدَةٍ وَمُفِيدَةٍ بِإِذْنِ اللَّهِ.",
        "who_visible": "nature_only",
        "bank_tag": "world_enchanted_forest",
        "overlay_tag": "fx_butterflies_glass",
        "scene_action_en": "enchanted sunlit garden with glowing butterflies and golden sunbeams",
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
            txt = _validate_and_fix_arabic_text(seg.get("text") or "")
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
            if sp in ("boy", "girl", "mayar") and seg.get("type") != "moral" and seg.get("shot_role") == "lipsync_hook":
                who = sp

            act = _FORBIDDEN_ACTION_RE.sub("nature", str(seg.get("scene_action_en", topic["setting"])))
            if who == "boy":
                char_desc = BOY_CHARACTER_DNA
            elif who == "girl":
                char_desc = GIRL_CHARACTER_DNA
            elif who == "mayar":
                char_desc = MAYAR_CHARACTER_DNA
            elif who in ("all", "both"):
                char_desc = f"{BOY_CHARACTER_DNA}, {GIRL_CHARACTER_DNA}, and {MAYAR_CHARACTER_DNA} standing happily together"
            else:
                char_desc = "uninhabited luminous nature story scenery, no people"

            full_scene_en = (
                "100% natural photorealistic cinema film still, "
                f"{char_desc}, {act}, {topic['setting']}, "
                "shot on ARRI Alexa 50mm lens, vertical 9:16 portrait, no cartoon, no 3D toy look, no text, no watermark"
            )

            b_tag = seg.get("bank_tag") if seg.get("bank_tag") in world_tags else "world_enchanted_forest"
            o_tag = seg.get("overlay_tag") if seg.get("overlay_tag") in overlay_tags else "none"
            s_role = seg.get("shot_role", "cinema_broll")
            if sp == "narrator":
                s_role = "cinema_broll"

            built_segs.append({
                "type": seg.get("type", "dialogue"),
                "speaker": sp,
                "voice": voice,
                "shot_role": s_role,
                "who_visible": who,
                "bank_tag": b_tag,
                "overlay_tag": o_tag,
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
