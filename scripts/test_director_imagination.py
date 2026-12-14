"""
test_director_imagination.py — ملف محاكاة مستقل (بدون صوت وبدون فيديو)
يختبر جلب الآيات العشوائية + التفسير الميسر + تفسير ابن كثير،
وفهم المعنى المادي الحقيقي (بدون ترجمة حرفية مضللة للتشبيهات مثل العهن المنفوش).
"""

import os
import re
import sys
import json
import time
from pathlib import Path
import requests

_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR))

try:
    from gemini_tts_pool import get_pool
    from model_discovery import discover_and_cache
    from utilities import get_breaker
    HAS_POOL = True
except Exception:
    HAS_POOL = False


MOCK_EPISODE = {
    "story_id": "creation-jinn-test",
    "title": "اختبار تزامن الخيال البصري والتفسير",
    "segments": [
        {
            "type": "narration",
            "duration": 10.0,
            "text": "قبل أن يخلق الله آدم عليه السلام، خلق الله تعالى الجانّ في هذه الأرض، وجعلهم أمماً يسكنونها في عالم خفي لا تراه أعيننا.",
        },
        {
            "type": "quran",
            "surah": 15,
            "ayah": 27,
            "surah_name": "الحجر",
            "duration": 9.5,
        },
        {
            "type": "narration",
            "duration": 14.0,
            "text": "وفي مشهد آخر من التاريخ، انطلقت قافلة التجار فجراً عبر رمال الصحراء الممتدة نحو بلاد الشام، والرجال يشدون رحالهم في طلب الرزق الحلال ثم يستريحون عند واحة هادئة.",
        },
        {
            "type": "quran",
            "surah": 31,
            "ayah": 32,
            "surah_name": "لقمان",
            "duration": 16.0,
        },
        {
            "type": "narration",
            "duration": 11.0,
            "text": "وفي جوف الليل الساكن تحت النجوم، يقوم العبد الصالح فيتوضأ بماء بارد نقي ويقف في محرابه خاشعاً بين يدي ربه.",
        },
        {
            "type": "quran",
            "surah": 47,
            "ayah": 15,
            "surah_name": "محمد",
            "duration": 18.0,
        },
        {
            "type": "quran",
            "surah": 101,
            "ayah": 5,
            "surah_name": "القارعة",
            "duration": 8.0,
        },
    ],
}


def fetch_ayah_and_tafsirs(surah: int, ayah: int) -> tuple[str, str, str]:
    """يجلب النص الإملائي + التفسير الميسر + خلاصة تفسير ابن كثير."""
    ayah_txt = ""
    muyassar = ""
    ibn_kathir = ""

    try:
        r = requests.get(
            f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/editions/quran-simple-clean,ar.muyassar",
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json().get("data") or []
            if len(data) >= 1:
                ayah_txt = (data[0].get("text") or "").strip()
            if len(data) >= 2:
                muyassar = (data[1].get("text") or "").strip()
    except Exception:
        pass

    if not muyassar:
        try:
            r = requests.get(f"https://api.quran.com/api/v4/tafsirs/16/by_ayah/{surah}:{ayah}", timeout=15)
            if r.status_code == 200:
                raw_t = ((r.json().get("tafsir") or {}).get("text") or "").strip()
                muyassar = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_t)).strip()
        except Exception:
            pass

    try:
        r = requests.get(f"https://api.quran.com/api/v4/tafsirs/14/by_ayah/{surah}:{ayah}", timeout=15)
        if r.status_code == 200:
            raw_ik = ((r.json().get("tafsir") or {}).get("text") or "").strip()
            clean_ik = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw_ik)).strip()
            ibn_kathir = clean_ik[:650]
    except Exception:
        pass

    return ayah_txt, muyassar, ibn_kathir


def call_gemini_json(prompt: str, timeout: int = 65) -> dict | None:
    if HAS_POOL:
        pool = get_pool()
        breaker = get_breaker()
        raw_models = discover_and_cache(force=False) or []
        models = [m.removeprefix("models/").strip() for m in raw_models if "tts" not in m.lower() and "image" not in m.lower()]
        for fb in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            if fb not in models:
                models.append(fb)
        models = models[:6]
    else:
        pool = None
        breaker = None
        models = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]

    raw_keys = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    fallback_keys = [k.strip() for k in re.split(r"[\s,;]+", raw_keys.strip()) if len(k.strip()) > 20]

    for model in models:
        if breaker and breaker.is_open(f"sim:{model}"):
            continue
        for attempt in range(4):
            key = pool.get_current() if pool else (fallback_keys[attempt % len(fallback_keys)] if fallback_keys else None)
            if not key:
                return None
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.12,
                    "maxOutputTokens": 6144,
                    "responseMimeType": "application/json",
                },
            }
            try:
                r = requests.post(url, json=body, timeout=(15, timeout))
                if r.status_code == 200:
                    cparts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    txts = [p.get("text", "") for p in cparts if not p.get("thought") and p.get("text")]
                    raw = "\n".join(txts) if txts else (cparts[-1].get("text", "") if cparts else "")
                    s, e = raw.find("{"), raw.rfind("}")
                    if s != -1 and e > s:
                        if pool and hasattr(pool, "_advance"):
                            pool._advance()
                        return json.loads(raw[s:e + 1])
                    break
                elif r.status_code in (401, 403):
                    if pool:
                        pool.mark_dead(f"HTTP {r.status_code}")
                    continue
                elif r.status_code == 429:
                    if pool:
                        pool.mark_failed(45)
                    time.sleep(1.5)
                    continue
                else:
                    break
            except Exception:
                continue
    return None


DIRECTOR_SIM_PROMPT = """أنت عالم تفسير سلفي ومخرج أفلام وثائقية إسلامية من الطراز الأول.
أمامك حلقة تحتوي على فقرات سرد وآيات قرآنية (بعضها غير مترابط أو متباعد المعنى) مع **التفسير الميسر وتفسير ابن كثير**.

المعطيات الكاملة للحلقة:
{episode_context_json}

القواعد الإلزامية لبناء الخيال البصري (اقرأها بعناية فائقة):
1. **تعدد البيئات واستقلالية كل لقطة:**
   - لا تخلط مشاهد متناقضة أبداً! كل فقرة أو آية (وكل لقطة فرعية داخلها) تعيش في بيئتها المادية المنطقية المستقلة فقط (لا نار مع شلال ماء، ولا دمج لقافلة في بحر).

2. **حظر الترجمة الحرفية للتشبيهات القرآنية والغيبيات (نقطة حاسمة جداً!):**
   - في القرآن الكريم تشبيهات بلاغية يلتقطها مولّد الصور بشكل خاطئ لو تُرجمت حرفياً!
   - مثال (1): **{{"وتكون الجبال كالعهن المنفوش"}}** — المعنى في تفسير ابن كثير والسعدي هو: تفقد الجبال الصمّ صلابتها فتتفتت وتتمزق وتصير هباءً ضعيفاً تذروه الرياح. وألوان الجبال في القرآن (`بيض وحمر مختلف ألوانها وغرابيب سود`) هي ألوان صخور الأرض الواقعية (بازلت داكن، صخر رملي أحمر، جير أبيض/رمادي). **ممنوع تماماً** كتابة كلمات مثل `colorful` أو `rainbow` أو `wool` في البرومبت لأن الذكاء الاصطناعي سيتخيل ألواناً عشوائية زاهية! اكتب وصفاً جيولوجياً واقعياً لجبال صخرية ضخمة (من الحجر الرملي الداكن والأحمر والرمادي) تتشقق وتنهار وتتفتت إلى غبار وركام يذروه الهواء.
   - مثال (2): **{{"نار السموم"}}** — لا تكتب `invisible` (غير مرئي) لأن الكاميرا لا تصوّر شيئاً غير مرئي! بل صوّر بيئة مرئية دالة على الحرّ القاتل: صحراء بازلتية سوداء قاحلة تشعّ حرارة حمراء متوهجة من الشقوق مع تموّج السراب الحار في الهواء (بدون دخان كثيف، وبدون ماء، ومزاجها `wrath_torment` أو `ancient_civilization` وليس `cosmic_awe`!).
   - مثال (3): **الغيبيات (خلق الجن، الملائكة، الجنة، النار):** ممنوع تجسيد كائنات أو أجنحة أو وحوش أو انفجار سحري (`vortex`, `mushroom cloud`, `wings`, `eyes`). استخدم فقط بيئات أرضية طبيعية واقعية رصينة ترمز للمعنى.

3. **ضوابط البشر واللقطات المتحركة:**
   - **ممنوع النساء نهائياً**.
   - `allow_humans = true` مسموح **فقط** لرجال تاريخيين عاديين بمسافة بعيدة أو متوسطة في السرد الدنيوي غير التعبدي (مثل قافلة التجار)، ويُمنع تماماً في القرآن والغيبيات والعبادات.
   - كل لقطة يجب أن تكون **متحركة** (ممنوع كتابة "لقطة ثابتة" أو `static`)!

4. **تطابق المزاج والمؤثر الصوتي (`mood` & `sfx_type`) بدقة:**
   - اختر `mood` من: `cosmic_awe | ancient_civilization | storm_trial | serenity_quran | sacred_heritage | wrath_torment` بحيث يطابق البيئة فعلاً (صحراء/حرارة = `ancient_civilization` أو `wrath_torment` وليس `cosmic_awe`!).
   - اختر `sfx_type` من: `wind | rain | thunder | flood | water_spring | waterfall | hellfire | volcano | earthquake | none` بحيث يطابق اللقطة (النهر الهادئ = `water_spring` وليس `waterfall`!).

5. **توزيع الشرائح بالكلمة (`sub_shots`):**
   - للمقاطع التي مدتها >= 11 ثانية، قسّمها إلى 2–3 لقطات فرعية تتبع تغيّر المعنى داخل الآية/الفقرة مع `anchor_phrase` من 2-4 كلمات عربية مطابقة تماماً للنص.

أعد JSON فقط بهذا الشكل:
{{
  "holistic_understanding_ar": "ملخص فهمك للحلقة ومنهجك في التفريق بين البيئات وتفادي الترجمة الحرفية للتشبيهات",
  "segments_plan": [
    {{
      "seg_idx": 0,
      "type": "narration|quran",
      "meaning_and_tafsir_summary_ar": "خلاصة المعنى الصحيح من التفسير الميسر وابن كثير",
      "visual_logic_ar": "كيف ترجمتَ المعنى إلى مشهد واقعي رصين بدون خرافة وبدون تشويه للألوان أو العناصر",
      "allow_humans": false,
      "sub_shots": [
        {{
          "sub_idx": 0,
          "anchor_phrase": "أول 3 كلمات عند الانتقال",
          "mood": "cosmic_awe|ancient_civilization|storm_trial|serenity_quran|sacred_heritage|wrath_torment",
          "sfx_type": "wind|rain|thunder|flood|water_spring|waterfall|hellfire|volcano|earthquake|none",
          "scene_description_ar": "وصف دقيق باللغة العربية لما سيظهر في هذه اللقطة المتحركة",
          "prompt_en": "realistic grounded moving documentary prompt in English (no colorful, no wool, no invisible, no static, no vortex, no wings, no monsters)"
        }}
      ]
    }}
  ]
}}"""


def run_simulation():
    print("=" * 80, flush=True)
    print("🧠 بدء محاكاة خيال المخرج (التفسير الميسر + ابن كثير + فلترة التشبيهات)", flush=True)
    print("=" * 80, flush=True)

    enriched_segments = []
    for idx, seg in enumerate(MOCK_EPISODE["segments"]):
        item = {
            "seg_idx": idx,
            "type": seg["type"],
            "duration_sec": seg["duration"],
            "n_recommended_shots": 2 if seg["duration"] >= 11.0 else 1,
        }
        if seg["type"] == "quran":
            s, a = seg["surah"], seg["ayah"]
            ayah_txt, muyassar, ibn_kathir = fetch_ayah_and_tafsirs(s, a)
            item["surah"] = s
            item["ayah"] = a
            item["surah_name"] = seg.get("surah_name", "")
            item["text"] = ayah_txt or f"سورة {seg.get('surah_name')} آية {a}"
            item["tafsir_muyassar"] = muyassar
            item["tafsir_ibn_kathir"] = ibn_kathir
        else:
            item["text"] = seg["text"]
            item["tafsir_muyassar"] = ""
            item["tafsir_ibn_kathir"] = ""
        enriched_segments.append(item)

    payload_ctx = {
        "story_id": MOCK_EPISODE["story_id"],
        "title": MOCK_EPISODE["title"],
        "segments": enriched_segments,
    }
    ctx_json = json.dumps(payload_ctx, ensure_ascii=False, indent=2)

    print("\n⏳ جاري تحليل النصوص والتفاسير وبناء الخيال البصري...", flush=True)
    res = call_gemini_json(DIRECTOR_SIM_PROMPT.format(episode_context_json=ctx_json), timeout=75)

    if not res:
        print("❌ تعذر الحصول على رد من Gemini.", flush=True)
        sys.exit(1)

    print("\n" + "=" * 80, flush=True)
    print("🎯 الفهم الشامل للحلقة:", flush=True)
    print("  ", res.get("holistic_understanding_ar", ""), flush=True)
    print("=" * 80, flush=True)

    for sp in res.get("segments_plan", []):
        idx = sp.get("seg_idx")
        orig = enriched_segments[idx] if isinstance(idx, int) and idx < len(enriched_segments) else {}
        print(f"\n📌 الفقرة [{idx}] ({sp.get('type')}) — المدة: {orig.get('duration_sec', '?')}s", flush=True)
        print(f"   📝 النص: {orig.get('text', '')}", flush=True)
        if orig.get("tafsir_muyassar"):
            print(f"   📘 الميسر: {orig.get('tafsir_muyassar')}", flush=True)
        if orig.get("tafsir_ibn_kathir"):
            print(f"   📗 ابن كثير: {orig.get('tafsir_ibn_kathir')[:260]}...", flush=True)
        print(f"   💡 فهم المعنى: {sp.get('meaning_and_tafsir_summary_ar', '')}", flush=True)
        print(f"   🎬 المنطق البصري: {sp.get('visual_logic_ar', '')}", flush=True)
        print(f"   👤 ظهور رجال عاديين؟: {'نعم' if sp.get('allow_humans') else 'لا (طبيعة صافية فقط)'}", flush=True)

        for sh in (sp.get("sub_shots") or []):
            print(f"     ├── 🎞️ لقطة {sh.get('sub_idx')} | الانتقال عند: «{sh.get('anchor_phrase', '')}»", flush=True)
            print(f"     │    • المزاج: {sh.get('mood')} | المؤثر الصوتي: 🔊 {sh.get('sfx_type')}", flush=True)
            print(f"     │    • المشهد بالعربي: {sh.get('scene_description_ar', '')}", flush=True)
            print(f"     │    • البرومبت الإنكليزي: {sh.get('prompt_en', '')}", flush=True)

    print("\n✅ انتهت المحاكاة بنجاح!", flush=True)


if __name__ == "__main__":
    run_simulation()
