"""
test_director_imagination.py — ملف محاكاة مستقل (بدون صوت وبدون فيديو)
يختبر كيف يفهم السكربت القصة + الآيات العشوائية غير المتتالية مع تفاسيرها،
وكيف يبني خيال الشرائح البصرية وتوزيعها الزمني والمؤثرات الصوتية بدقة.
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


# ==============================================================================
# 1) حلقة اختبار متعمدة: فقرات سرد متباعدة + آيات عشوائية غير متتالية مختلفة المعاني
# ==============================================================================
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


# ==============================================================================
# 2) جلب نص الآية + التفسير الميسّر الحقيقي
# ==============================================================================
def fetch_ayah_and_tafsir(surah: int, ayah: int) -> tuple[str, str]:
    ayah_txt = ""
    tafsir_txt = ""

    # المحاولة 1: api.alquran.cloud (النص الإملائي + التفسير الميسر)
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
                tafsir_txt = (data[1].get("text") or "").strip()
    except Exception:
        pass

    # المحاولة 2 (احتياطي للتفسير): api.quran.com التفسير الميسر (id=16)
    if not tafsir_txt:
        try:
            r = requests.get(f"https://api.quran.com/api/v4/tafsirs/16/by_ayah/{surah}:{ayah}", timeout=15)
            if r.status_code == 200:
                raw_t = ((r.json().get("tafsir") or {}).get("text") or "").strip()
                tafsir_txt = re.sub(r"<[^>]+>", " ", raw_t)
                tafsir_txt = re.sub(r"\s+", " ", tafsir_txt).strip()
        except Exception:
            pass

    return ayah_txt, tafsir_txt


# ==============================================================================
# 3) استدعاء Gemini JSON
# ==============================================================================
def call_gemini_json(prompt: str, timeout: int = 60) -> dict | None:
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
                    "temperature": 0.15,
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


# ==============================================================================
# 4) محاكاة عقل المخرج الجديد: جمع القصة + الآيات + التفاسير + بناء خيال كل شريحة باستقلالية
# ==============================================================================
DIRECTOR_SIM_PROMPT = """أنت داعية إسلامي سلفي ومخرج وثائقيات سينمائية محترف.
أمامك حلقة كاملة تحتوي على فقرات سرد وآيات قرآنية (قد تكون متباعدة في المعنى أو عشوائية).
مهمتك: **فهم المعنى الدقيق لكل فقرة ولكل آية استناداً إلى التفسير المرفق، ثم تخيل الشرائح البصرية المنطقية المتطابقة تماماً مع كل كلمة.**

المعطيات الكاملة للحلقة (السرد + الآيات + تفاسيرها):
{episode_context_json}

القواعد الإلزامية لبناء الخيال البصري (صارمة جداً):
1. **استقلالية كل مشهد عن غيره:**
   - لا تخلط عناصر متناقضة أبداً من فقرات أخرى! (ممنوع تماماً وضع عمود نار وسط شلال ماء، أو دمج قافلة صحراوية في بحر، أو حشر كل الحلقة في ديكور واحد!).
   - كل فقرة أو آية لها عالمها المادي المستقل المنسجم 100% مع معناها وتفسيرها فقط.

2. **الفهم السلفي للغيبيات (مثل خلق الجن، النار، الجنة، يوم القيامة):**
   - **ممنوع تماماً** تجسيد الجن أو الملائكة أو الله أو عرش الله أو الجنة أو النار ككائنات أو وحوش أو أشباح أو انفجارات سحرية أو أجنحة أو دوامات طاقة (`vortex`, `mushroom cloud`, `energy beam`, `magic`, `creature`).
   - عند ذكر الغيبيات (مثل خلق الجن من "نار السموم" = الريح/النار الحارة النافذة بلا دخان): تخيل **مشاهد أرضية طبيعية واقعية رصينة ترمز للمعنى بدون خرافات** (مثلاً: صحراء صخرية سوداء قاحلة متوهجة بالحرارة، أو شقوق بركانية صخرية داكنة مع ضباب رماد خفيف وسراب حرّ شديد — بدون ماء وبدون وحوش وبدون انفجار فطري!).
   - وعند ذكر "أنهار الجنة" (47:15): تخيل نهراً أرضياً صافياً رقراقاً وسط طبيعة خضراء هادئة كدلالة طبيعية تأملية، بدون ادعاء تصوير الجنة نفسها وبدون أشخاص.

3. **ضوابط البشر والنساء:**
   - **ممنوع النساء نهائياً** في أي لقطة.
   - `allow_humans = true` مسموح **فقط** لرجال تاريخيين عاديين بلباس محتشم في فقرات السرد الدنيوي (مثل قافلة التجار)، و**ممنوع تماماً** في القرآن والغيبيات والأنبياء والملائكة والجن وذكر النساء أو العبادات الخاصة الحساسة.

4. **توزيع الشرائح الفرعية بالكلمة (`sub_shots`):**
   - للمقاطع التي مدتها >= 11 ثانية، قسّمها إلى 2–3 لقطات فرعية تتبع تطور المعنى داخل النص نفسه!
   - اكتب `anchor_phrase` = أول 2-4 كلمات عربية بالضبط من الفقرة/الآية تبدأ عندها اللقطة (أولى اللقطات تبدأ من بداية النص).

5. **المؤثر الصوتي المطابق (`sfx_type`):**
   - اختر واحداً فقط يطابق هذه اللقطة المحددة: `wind | rain | thunder | flood | water_spring | waterfall | hellfire | volcano | earthquake | none`.

أعد JSON فقط بهذا الشكل الدقيق:
{{
  "holistic_understanding_ar": "ملخص فهمك للحلقة كاملة وكيف ستتعامل مع الغيبيات وتنوع الآيات دون خلط",
  "segments_plan": [
    {{
      "seg_idx": 0,
      "type": "narration|quran",
      "meaning_and_tafsir_summary_ar": "ماذا فهمت من النص/الآية وتفسيرها كلمة بكلمة",
      "visual_logic_ar": "لماذا اخترت هذا المشهد البصري وكيف تجنبت الخلط أو الخرافات",
      "allow_humans": false,
      "sub_shots": [
        {{
          "sub_idx": 0,
          "anchor_phrase": "أول 3 كلمات عند الانتقال",
          "mood": "cosmic_awe|ancient_civilization|storm_trial|serenity_quran|sacred_heritage|wrath_torment",
          "sfx_type": "wind|rain|thunder|flood|water_spring|waterfall|hellfire|volcano|earthquake|none",
          "scene_description_ar": "وصف دقيق باللغة العربية لما سيظهر في هذه اللقطة فقط",
          "prompt_en": "realistic grounded documentary visual prompt in English (no vortex, no wings, no monsters, no contradictory water+fire)"
        }}
      ]
    }}
  ]
}}"""


def run_simulation():
    print("=" * 80, flush=True)
    print("🧠 بدء محاكاة خيال المخرج البصري (بدون صوت وبدون فيديو)", flush=True)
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
            ayah_txt, tafsir_txt = fetch_ayah_and_tafsir(s, a)
            item["surah"] = s
            item["ayah"] = a
            item["surah_name"] = seg.get("surah_name", "")
            item["text"] = ayah_txt or f"سورة {seg.get('surah_name')} آية {a}"
            item["tafsir_muyassar"] = tafsir_txt or "(تعذر جلب التفسير من API — اعتمد على التفسير السلفي الموثوق للآية)"
        else:
            item["text"] = seg["text"]
            item["tafsir_muyassar"] = ""
        enriched_segments.append(item)

    payload_ctx = {
        "story_id": MOCK_EPISODE["story_id"],
        "title": MOCK_EPISODE["title"],
        "segments": enriched_segments,
    }
    ctx_json = json.dumps(payload_ctx, ensure_ascii=False, indent=2)

    print("\n📖 النصوص والتفاسير المُغذّاة للمخرج:\n", flush=True)
    for it in enriched_segments:
        print(f"  [{it['seg_idx']}] ({it['type']} | {it['duration_sec']}s): {it['text']}", flush=True)
        if it["tafsir_muyassar"]:
            print(f"      📘 التفسير: {it['tafsir_muyassar'][:180]}...", flush=True)

    print("\n⏳ جاري تشغيل عقل المخرج لتحليل الحلقة وتخيل الشرائح...", flush=True)
    res = call_gemini_json(DIRECTOR_SIM_PROMPT.format(episode_context_json=ctx_json), timeout=70)

    if not res:
        print("❌ تعذر الحصول على رد من Gemini (تحقق من GEMINI_API_KEYS).", flush=True)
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
            print(f"   📘 التفسير المعتمد: {orig.get('tafsir_muyassar')}", flush=True)
        print(f"   💡 فهم المعنى: {sp.get('meaning_and_tafsir_summary_ar', '')}", flush=True)
        print(f"   🎬 المنطق البصري: {sp.get('visual_logic_ar', '')}", flush=True)
        print(f"   👤 ظهور رجال عاديين؟: {'نعم' if sp.get('allow_humans') else 'لا (طبيعة صافية فقط)'}", flush=True)

        shots = sp.get("sub_shots") or []
        for sh in shots:
            print(f"     ├── 🎞️ لقطة {sh.get('sub_idx')} | الانتقال عند: «{sh.get('anchor_phrase', '')}»", flush=True)
            print(f"     │    • المزاج: {sh.get('mood')} | المؤثر الصوتي: 🔊 {sh.get('sfx_type')}", flush=True)
            print(f"     │    • المشهد بالعربي: {sh.get('scene_description_ar', '')}", flush=True)
            print(f"     │    • البرومبت الإنكليزي: {sh.get('prompt_en', '')}", flush=True)

    print("\n✅ انتهت المحاكاة بنجاح!", flush=True)


if __name__ == "__main__":
    run_simulation()
