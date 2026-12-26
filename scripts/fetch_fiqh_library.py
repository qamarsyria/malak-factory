import gzip
import json
import re
import sys
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = _REPO_ROOT / "data" / "libraries"
OUTPUT_FILE = OUTPUT_DIR / "adhkar-library.json.gz"


def normalize_key(text: str) -> str:
    t = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", text or "")
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا").replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\u0621-\u064A]", "", t)
    return t[:75]


def clean_str(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def strip_repeat_words(text: str) -> str:
    """يزيل عبارات التكرار من نهاية نص الذكر (مثل: ثلاث مرات، أربع مرات، مئة مرة) مع حفظ التشكيل."""
    def _plain(s: str) -> str:
        s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)
        return s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")

    words = clean_str(text).split()
    num_words = {
        "واحد", "واحده", "مرتين", "اثنتين", "ثلاث", "ثلاثا", "ثلاثه",
        "اربع", "اربعه", "خمس", "خمسه", "ست", "سته", "سبع", "سبعه",
        "ثمان", "ثماني", "تسع", "تسعه", "عشر", "عشره", "مائه", "مئه", "الف",
    }
    unit_words = {"مره", "مرات"}

    while words:
        tail1 = re.sub(r"[^\w\u0621-\u064A0-9٠-٩]", "", _plain(words[-1]))
        if tail1 in unit_words and len(words) >= 2:
            tail2 = re.sub(r"[^\w\u0621-\u064A0-9٠-٩]", "", _plain(words[-2]))
            if tail2 in num_words or tail2.isdigit():
                words = words[:-2]
                if words and re.sub(r"[^\w\u0621-\u064A]", "", _plain(words[-1])) in {"يقال", "تقال", "تكرر", "يكرر", "مره"}:
                    words.pop()
                continue
        if tail1 == "مرتين":
            words.pop()
            continue
        break

    cleaned = " ".join(words).strip(" ()[]،؛:.")
    return (cleaned + ".") if cleaned else ""


def fetch_json(url: str):
    try:
        r = requests.get(url, timeout=25)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"   ⚠️ تعذر الجلب من {url}: {e}")
    return None


def _classify_hisn_slot(cat: str, text: str) -> list[str]:
    if "الصباح والمساء" in cat:
        if "أمسينا" in text and "أصبحنا" not in text:
            return ["masaa"]
        if "أصبحنا" in text and "أمسينا" not in text:
            return ["sabah"]
        return ["sabah", "masaa"]
    if any(k in cat for k in ("النوم", "تقلب ليلا", "الفزع", "الرؤيا")):
        return ["sleep"]
    if "الاستيقاظ" in cat:
        return ["sabah"]
    if any(k in cat for k in ("المسجد", "الآذان", "الأذان", "الوضوء", "الصلاة", "الركوع", "السجود", "التشهد", "الاستفتاح", "الاستخارة", "الوتر", "السلام")):
        return ["salah"]
    return ["daily_life"]


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("⬇️ جاري تحميل مكتبة الأذكار الشاملة مع الروابط الصوتية (132 باباً من حصن المسلم)...")

    collected: list[dict] = []
    index_by_key: dict[tuple[str, str], int] = {}

    def add_or_enrich(
        slot: str,
        text: str,
        repeat,
        bless: str,
        reference: str,
        category_label: str,
        audio_url: str = "",
        audio_fb: str = "",
    ):
        text = strip_repeat_words(text)
        if len(text) < 15:
            return
        k = (slot, normalize_key(text))
        if not k[1]:
            return
        try:
            rep_num = int(str(repeat).strip()) if str(repeat).strip().isdigit() else 1
        except Exception:
            rep_num = 1
        rep_num = max(1, rep_num)

        if k in index_by_key:
            ex = collected[index_by_key[k]]
            if not ex.get("audio_url") and audio_url:
                ex["audio_url"] = audio_url
            if not ex.get("audio_fallback_url") and audio_fb:
                ex["audio_fallback_url"] = audio_fb
            if not ex.get("bless") and bless:
                ex["bless"] = clean_str(bless)
            if ex.get("repeat", 1) == 1 and rep_num > 1:
                ex["repeat"] = rep_num
            return

        index_by_key[k] = len(collected)
        collected.append({
            "id": f"adhkar-{slot}-{len(collected)+1:04d}",
            "slot": slot,
            "category": clean_str(category_label) or slot,
            "text": text,
            "repeat": rep_num,
            "bless": clean_str(bless),
            "reference": clean_str(reference) or "حصن المسلم",
            "audio_url": audio_url,
            "audio_fallback_url": audio_fb,
            "type": "adhkar",
        })

    hisn_data = fetch_json("https://raw.githubusercontent.com/rn0x/Adhkar-json/main/adhkar.json")
    if isinstance(hisn_data, list):
        for section in hisn_data:
            cat = clean_str(section.get("category", ""))
            for sub in (section.get("array") or []):
                txt = sub.get("text", "")
                aud_rel = clean_str(sub.get("audio", ""))
                fname = clean_str(sub.get("filename", ""))
                aud_url = f"https://raw.githubusercontent.com/rn0x/Adhkar-json/main/{aud_rel.lstrip('/')}" if aud_rel else ""
                aud_fb = f"https://www.hisnmuslim.com/audio/ar/{fname}.mp3" if fname else ""
                for slot in _classify_hisn_slot(cat, txt):
                    add_or_enrich(slot, txt, sub.get("count", 1), "", f"حصن المسلم — {cat}", cat, aud_url, aud_fb)

    sabah_data = fetch_json("https://raw.githubusercontent.com/ahegazy/muslimKit/master/docs/json/azkar_sabah.json")
    if isinstance(sabah_data, dict):
        for item in sabah_data.get("content", []):
            add_or_enrich("sabah", item.get("zekr", ""), item.get("repeat", 1), item.get("bless", ""), "حصن المسلم — أذكار الصباح", "أذكار الصباح")

    massa_data = fetch_json("https://raw.githubusercontent.com/ahegazy/muslimKit/master/docs/json/azkar_massa.json")
    if isinstance(massa_data, dict):
        for item in massa_data.get("content", []):
            add_or_enrich("masaa", item.get("zekr", ""), item.get("repeat", 1), item.get("bless", ""), "حصن المسلم — أذكار المساء", "أذكار المساء")

    azkar_db = fetch_json("https://raw.githubusercontent.com/osamayy/azkar-db/master/azkar.json")
    if isinstance(azkar_db, list):
        for item in azkar_db:
            cat = clean_str(item.get("category", ""))
            zekr = item.get("zekr", "")
            desc = item.get("description", "")
            cnt = item.get("count", 1)
            ref = item.get("reference", "")
            if "الصباح" in cat:
                add_or_enrich("sabah", zekr, cnt, desc, ref, "أذكار الصباح")
            elif "المساء" in cat:
                add_or_enrich("masaa", zekr, cnt, desc, ref, "أذكار المساء")
            elif "النوم" in cat and "استيقاظ" not in cat:
                add_or_enrich("sleep", zekr, cnt, desc, ref, "أذكار قبل النوم")

    counts = {s: sum(1 for x in collected if x["slot"] == s) for s in ("sabah", "masaa", "sleep", "salah", "daily_life")}
    with_audio = sum(1 for x in collected if x.get("audio_url"))
    print(f"📝 تم تجميع {len(collected)} ذكر (بصوت بشري جاهز={with_audio}): {counts}")

    if not collected or counts["sleep"] == 0:
        print("❌ لم يتم جمع أذكار كافية.")
        sys.exit(1)

    with gzip.open(OUTPUT_FILE, "wt", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False)

    size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)
    print(f"✅ تم حفظ مكتبة الأذكار الضخمة: {OUTPUT_FILE} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
