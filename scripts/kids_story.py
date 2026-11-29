#!/usr/bin/env python3
"""
scripts/kids_story.py
=====================
مولد قصص الأطفال الإسلامية الحوارية + الصوت متعدد الشخصيات:
- الشخصيات: زَيْد (طفل ذكر - Puck) + نُور (طفلة أنثى - Leda) + مَيَّار (طفلة أنثى موصلية تحاكي صورتها الحقيقية - Zephyr / ar-IQ-RanaNeural) + الحكواتي (Charon).
- يعالج أصوات الأطفال عبر خوارزمية PSOLA (praat-parselmouth) للحصول على نبرة أطفال طبيعية دافئة بدون أي صوت روبوتي.
- يولّد أوصافاً سينمائية واقعية (Live-Action Hollywood Fantasy / Avatar Pandora) مطابقة لملامح ميار وزيد.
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

_DEAD_KEYS: set[str] = set()

BOY_CHARACTER_DNA = (
    "a real-life 7-year-old Middle Eastern boy child actor named Zayd with clean-shaven smooth child skin and zero facial hair, "
    "warm light-olive skin, thick neat jet-black hair, defined dark eyebrows, expressive dark brown eyes, gentle friendly smile, "
    "wearing a clean crisp ivory-white embroidered linen tunic shirt and dark modest trousers"
)

GIRL_CHARACTER_DNA = (
    "a real-life 6-year-old Middle Eastern girl child actress named Nour with fair rosy-cheeked skin, "
    "sweet innocent dark brown eyes, warm gentle smile, wearing a delicate ivory-white modest headscarf "
    "and a cozy cream-white embroidered modest jacket"
)

MAYAR_CHARACTER_DNA = (
    "a real-life adorable 6-year-old Middle Eastern girl child actress named Mayar (female) with fair warm ivory skin, "
    "soft rosy cheeks, sweet dimples on both cheeks when smiling, big sparkling dark brown eyes with long thick eyelashes, "
    "dark brown hair tied in a loose low ponytail with soft wispy bangs framing her forehead, tiny stud earrings, "
    "wearing a modest cream-white textured puff-sleeve lace summer dress"
)

KIDS_STORY_TOPICS = [
    {"id": "k01_ant", "title": "النملة الذكية وسليمان", "lesson": "حب الخير للناس والتنبيه على الخطر بأسلوب لطيف", "setting": "lush sunlit green valley with glowing bioluminescent flowers and sparkling morning dew", "fb_query": "green meadow flowers"},
    {"id": "k02_hoopoe", "title": "الهدهد الأمين", "lesson": "الصدق في نقل الخبر والهمة العالية في طاعة الله", "setting": "sunny desert oasis with palm trees, turquoise spring water and ancient golden stone arches", "fb_query": "desert oasis palm trees"},
    {"id": "k03_whale", "title": "تسبيح يونس في الأعماق", "lesson": "الاستغفار واللجوء إلى الله وقت الضيق وعدم اليأس أبداً", "setting": "calm moonlit ocean shore with glowing bioluminescent turquoise waves", "fb_query": "moonlit ocean waves"},
    {"id": "k04_elephant", "title": "أصحاب الفيل وحماية البيت", "lesson": "الله يحمي بيته الحرام ولا يغلب قدرة الله شيء", "setting": "warm golden desert valley beneath dramatic sunlit clouds", "fb_query": "golden desert clouds"},
    {"id": "k05_crow", "title": "الغراب الذي علّم الإنسان", "lesson": "التأمل في مخلوقات الله والرحمة والتعلم", "setting": "peaceful rocky hillside with cascading waterfall under soft blue morning sky", "fb_query": "morning mountains sky"},
    {"id": "k06_cave", "title": "فتية الكهف والكلب الوفي", "lesson": "الثبات على الإيمان وحفظ الله لمن يتوكل عليه", "setting": "sunlit rocky cave entrance surrounded by glowing green vines and golden morning mist", "fb_query": "sunlit forest cave"},
    {"id": "k07_two_gardens", "title": "صاحب الجنتين والشكر", "lesson": "شكر الله على النعم وعدم الغرور بالمال", "setting": "vibrant paradise orchard full of grapevines, date palms, glowing blossoms and a crystal stream", "fb_query": "fruit orchard stream"},
    {"id": "k08_honesty", "title": "أمانة بائع اللبن", "lesson": "مراقبة الله في السر والعلن حتى لو لم يرنا أحد", "setting": "cozy traditional Middle Eastern stone home courtyard with jasmine flowers lit by warm brass lanterns", "fb_query": "traditional courtyard lantern"},
    {"id": "k09_parents", "title": "أجمل هدية لماما وبابا", "lesson": "بر الوالدين والكلمة الحلوة والدعاء لهما", "setting": "warm sunlit stone veranda overlooking a glowing blooming paradise garden", "fb_query": "sunny cozy window garden"},
    {"id": "k10_sharing", "title": "سر السعادة في العطاء", "lesson": "الصدقة ومشاركة الألعاب والطعام تزيد البركة", "setting": "sunny enchanted garden park under blooming pink trees and golden sunbeams", "fb_query": "sunny park blooming trees"},
    {"id": "k11_bismillah", "title": "قوة كلمة بسم الله", "lesson": "التسمية قبل الأكل واللعب والخروج تحفظنا بالبركة", "setting": "bright sunlit garden wooden table with fresh fruit and glowing golden light", "fb_query": "fresh fruit sunlit table"},
    {"id": "k12_kindness_animals", "title": "الرفق بالقطة والعصفور", "lesson": "الرحمة بالحيوان تدخل الجنة", "setting": "cozy sunlit stone garden alley with a small fluffy kitten near a stone fountain", "fb_query": "cute kitten garden"},
    {"id": "k13_truth", "title": "الصدق ينجّي دائماً", "lesson": "قول الحقيقة بشجاعة مهما كان الموقف صعباً", "setting": "bright sunlit library room with wooden bookshelves and warm golden rays", "fb_query": "storybook wooden desk"},
    {"id": "k14_harm_removal", "title": "الحجر الذي في الطريق", "lesson": "إماطة الأذى عن الطريق صدقة يحبها الله", "setting": "clean cobblestone garden path beside a turquoise stream and blooming flowers", "fb_query": "garden flower path"},
    {"id": "k15_dua_night", "title": "دعاء قبل النوم والأحلام الجميلة", "lesson": "الأذكار قبل النوم تحمينا وتملأ قلبنا سكينة", "setting": "cozy traditional bedroom balcony overlooking a starry crescent moon night sky", "fb_query": "starry night crescent moon"},
]

_FORBIDDEN_ACTION_RE = re.compile(
    r"\b(?:prophet|sulayman|solomon|yunus|jonah|musa|moses|ibrahim|abraham|adam|nuh|noah|"
    r"angel|angels|gabriel|companion|sahabi|woman|women|lady|mother|king|queen|man|men)\b",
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


def _discover_text_models(keys: list[str]) -> list[str]:
    defaults = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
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
                    "maxOutputTokens": 4096,
                    "responseMimeType": "application/json",
                }
                if use_temperature:
                    gen_cfg["temperature"] = 0.65
                if "gemini-3" in model.lower():
                    gen_cfg["thinkingConfig"] = {"thinkingLevel": "low"}

                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg},
                    timeout=(10, 35),
                )
                if r.status_code == 200:
                    parts = (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                    s, e = txt.find("{"), txt.rfind("}")
                    if s != -1 and e > s:
                        print(f"   ✅ تم تأليف القصة عبر {model}", flush=True)
                        return json.loads(txt[s : e + 1])
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    _DEAD_KEYS.add(k)
                    continue
                elif r.status_code == 400 and ("temperature" in r.text.lower() or "thinking" in r.text.lower()):
                    use_temperature = False
                    r2 = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={k}",
                        json={
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"maxOutputTokens": 4096, "responseMimeType": "application/json"},
                        },
                        timeout=(10, 35),
                    )
                    if r2.status_code == 200:
                        parts = (r2.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                        txt = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                        s, e = txt.find("{"), txt.rfind("}")
                        if s != -1 and e > s:
                            return json.loads(txt[s : e + 1])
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


def _apply_child_voice_fx(raw_wav: Path, out_wav: Path, speaker: str):
    """
    يحوّل صوت Gemini إلى نبرة طفل حقيقية دافئة بدون أي صوت روبوتي باستخدام PSOLA (Praat Parselmouth):
    - يحافظ على نغمة الكلام الطبيعية وسرعته الأصلية.
    - يرفع الحنجرة والـ Formant بحدود آمنة تماماً (1.10 – 1.16) لمنع أي تشويه معدني.
    """
    if speaker == "narrator":
        shutil.copy2(raw_wav, out_wav)
        return

    # (min_pitch, max_pitch, formant_shift_ratio, target_median_hz)
    cfg = {
        "boy":   (75.0, 450.0, 1.15, 224.0),   # زيد (7 سنوات): صوت ولد طبيعي
        "girl":  (100.0, 550.0, 1.10, 256.0),  # نور (6 سنوات): صوت طفلة لطيف
        "mayar": (100.0, 550.0, 1.12, 266.0),  # ميار (6 سنوات): صوت طفلة مرحة
    }.get(speaker)

    if not cfg:
        shutil.copy2(raw_wav, out_wav)
        return

    pm = _ensure_parselmouth()
    if pm is not None:
        try:
            min_p, max_p, formant_r, target_hz = cfg
            snd = pm.Sound(str(raw_wav))
            shifted = pm.praat.call(snd, "Change gender", min_p, max_p, formant_r, target_hz, 1.0, 1.0)
            tmp_pm = out_wav.with_suffix(".pm.wav")
            shifted.save(str(tmp_pm), "WAV")
            # تصفية خفيفة جداً للنقاء مع الإبقاء على الدفء الطبيعي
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
                return
        except Exception as e:
            print(f"   ⚠️ Parselmouth فشل ({speaker}): {str(e)[:70]}", flush=True)

    # احتياطي ناعم جداً (بدون تقطيع atempo قوي)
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


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)

    state = {"idx": 0, "ep_count": 0}
    if STATE_FILE.exists():
        try:
            state.update(json.loads(STATE_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass

    topic = KIDS_STORY_TOPICS[state["idx"] % len(KIDS_STORY_TOPICS)]
    state["idx"] += 1
    state["ep_count"] += 1

    prompt = f"""أنت مخرج ومؤلف قصص أطفال إسلامية محترف تكتب حواراً حياً وسريع الإيقاع وممتعاً للأطفال.

القصة المطلوبة: «{topic['title']}»
الدرس المستفاد: {topic['lesson']}
البيئة: {topic['setting']}

الشخصيات في الحلقة (يجب أن تشارك الشخصيات الثلاث في الحوار):
1) الطفل الذكر «{BOY_NAME}» (`boy`): ولد عمره 7 سنوات، فضولي وذكي وطيب، يتحدث بعربية مبسطة لطيفة.
2) الطفلة الأنثى «{GIRL_NAME}» (`girl`): بنت عمرها 6 سنوات، لطيفة ومبتسمة وتسأل أسئلة ذكية بعربية مبسطة لطيفة.
3) الطفلة الأنثى العراقية «{MAYAR_NAME}» (`mayar`): بنت صغيرة مرحة عمرها 6 سنوات من **أهل الموصل في العراق** (انتبه: ميار **أنثى مؤنثة** في كل الأفعال والضمائر، مثل: قالت ميار، تضحك ميار). تتحدث حواراتها **بلهجة أهل الموصل العراقية الأصيلة المهذبة والمفهومة** (مثل: هَسَّعْ، أَشْقَدْ حِلُو، أَشُّون، صِدُقْ، خُوش فِكْرَة، كِلِّشْ، مَا يْخَالِفْ، يَابَه، عِينِي، مع ضبط الكلمات بالتشكيل ليقرأها الصوت بوضوح تام!). يجب أن تظهر «{MAYAR_NAME}» مرتين على الأقل في الحلقة.
4) الراوي الحكيم (`narrator`): يمهّد باختصار ويربط القصة بالدرس بلغة عربية سهلة.

ضوابط إلزامية للمشاهد والحركة:
- يُمنع منعاً باتاً تجسيد الأنبياء أو الملائكة أو الصحابة أو البالغين أو الذات الإلهية في أي وصف مشهد (`scene_action_en` يحتوي فقط على الأطفال زيد ونور وميار أو الطبيعة والحيوانات اللطيفة).
- قسّم القصة إلى 8 مشاهد قصيرة وسريعة (كل جملة بين 10 إلى 14 كلمة فقط أي ~4 إلى 5 ثوانٍ، حتى تطابق حركة الشفاه والفيديو بدقة ولا يمل المشاهد).
- مهم جداً لتطابق الشفاه: عندما يكون `speaker` هو `boy` اجعل `who_visible` = `"boy"`، وعندما يكون `girl` اجعل `who_visible` = `"girl"`، وعندما يكون `mayar` اجعل `who_visible` = `"mayar"` (بورتريه قريب للوجه أثناء كلامها)، واجعل `who_visible` = `"all"` أو `"nature_only"` فقط عندما يتحدث `narrator`.
- لا تضع أقواس () أو رموز أو أرقاماً رقمية أو إيموجي داخل `text`.
- في كل مشهد اكتب `scene_action_en` بالإنكليزية يصف حركة الشخصيات أو الطبيعة، وتأكد أن تشير لـ Mayar بـ `she / her` وليس `he`.

أعد JSON فقط:
{{
  "title": "عنوان جذاب ومختصر للأطفال (3-5 كلمات)",
  "moral_card": "درس القصة في جملة واحدة قصيرة ومبهجة للأطفال",
  "segments": [
    {{
      "speaker": "narrator|boy|girl|mayar",
      "text": "النص المنطوق هنا...",
      "who_visible": "all|boy|girl|mayar|nature_only",
      "scene_action_en": "short 12-word realistic live-action film action inside {topic['setting']}"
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
    moral_clean = _clean_tts_text(res.get("moral_card") or topic["lesson"])

    raw_segments = list(res["segments"][:8])
    raw_segments.append({
        "type": "moral",
        "speaker": "narrator",
        "text": f"وحكمة قصتنا اليوم يا أصدقاء: {moral_clean}. تابعونا في حكاية جديدة مع {BOY_NAME} و{GIRL_NAME} و{MAYAR_NAME} على قناة مَلَاكُ المَعْرِفَةِ.",
        "who_visible": "all",
        "scene_action_en": "three happy children smiling together under warm golden sunlight",
    })

    wav_files = []
    built_segs = []
    cursor = 0.0

    try:
        for idx, seg in enumerate(raw_segments):
            sp = seg.get("speaker", "narrator")
            voice = voice_map.get(sp, "Charon")
            txt = _clean_tts_text(seg.get("text") or "")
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
                ).stdout.strip() or 4.0
            )

            who = seg.get("who_visible", "all")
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
                char_desc = f"{BOY_CHARACTER_DNA}, {GIRL_CHARACTER_DNA}, and {MAYAR_CHARACTER_DNA} standing happily together as friends"
            else:
                char_desc = "uninhabited luminous nature scenery, no people"

            full_scene_en = (
                "RAW 8K live-action Hollywood fantasy film photograph, real-life cinema film still, "
                f"{char_desc}, {act}, {topic['setting']}, "
                "lush bioluminescent Pandora-style glowing flora and golden sunbeams, natural human skin texture, real hair strands, "
                "shot on ARRI Alexa 65mm anamorphic lens, vertical 9:16 portrait composition, no cartoon, no 3D animation, no text, no watermark"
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
            "title": title_clean,
            "moral_card": moral_clean,
            "total_duration": round(cursor, 3),
            "audio_path": str(audio_mp3),
            "segments": built_segs,
        }
        ep_json.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT_DIR / "latest_kids_ep.txt").write_text(str(ep_json), encoding="utf-8")

        STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ تم تأليف قصة الأطفال وصوتها: {ep_json.name} ({cursor:.1f} ث)", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
