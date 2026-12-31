import csv
import gzip
import json
import random
import re
import sys
import tempfile
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = _REPO_ROOT / "data" / "libraries"
OUTPUT_FILE = OUTPUT_DIR / "fiqh-library.json.gz"

BINBAZ_CSV_URL = "https://huggingface.co/datasets/ZenoAbderrahim/binbaz_fatwas_rag/resolve/main/binbaz_clean.csv"

SCHOLAR_AR = {
    "ibn baz": "الشيخ ابن باز",
    "ibn uthaymeen": "الشيخ ابن عثيمين",
    "saleh al-fawzan": "الشيخ صالح الفوزان",
    "al-lajnah ad-daimah": "اللجنة الدائمة للإفتاء",
}


def clean_str(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def fetch_binbaz_csv(limit: int = 4000) -> list[dict]:
    print("⬇️ جاري تحميل موسوعة فتاوى الفقه الموثقة (فتاوى ابن باز)...", flush=True)
    csv.field_size_limit(10_000_000)
    tmp_csv = Path(tempfile.gettempdir()) / "binbaz_clean_tmp.csv"

    try:
        with requests.get(BINBAZ_CSV_URL, stream=True, timeout=(15, 120)) as r:
            r.raise_for_status()
            with open(tmp_csv, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
    except Exception as e:
        print(f"   ⚠️ تعذر تحميل ملف الفتاوى من HuggingFace: {e}", flush=True)
        return []

    rows: list[dict] = []
    try:
        with open(tmp_csv, "r", encoding="utf-8", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                q = clean_str(row.get("question") or row.get("title") or "")
                a = clean_str(row.get("answer") or "")
                if len(q) < 12 or len(a) < 50 or len(a) > 4500:
                    continue
                if not re.search(r"[\u0621-\u064A]", q) or not re.search(r"[\u0621-\u064A]", a):
                    continue

                src_raw = clean_str(row.get("source") or "Ibn Baz")
                scholar_name = SCHOLAR_AR.get(src_raw.lower(), "الشيخ ابن باز")
                is_binbaz = "baz" in src_raw.lower()
                fid = clean_str(row.get("fatwa_id") or str(idx + 1))
                prefix = "binbaz" if is_binbaz else "salaf"

                rows.append({
                    "id": f"{prefix}-{fid}",
                    "question": q,
                    "answer": a,
                    "title": clean_str(row.get("title") or ""),
                    "scholar": scholar_name,
                    "source": "الموقع الرسمي لسماحة الشيخ ابن باز" if is_binbaz else scholar_name,
                    "url": clean_str(row.get("links") or ""),
                    "type": "fiqh",
                })
    finally:
        tmp_csv.unlink(missing_ok=True)

    if len(rows) > limit:
        random.Random(42).shuffle(rows)
        rows = rows[:limit]
    return rows


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    items = fetch_binbaz_csv(limit=4000)

    if not items:
        print("❌ فشل تحميل مكتبة الفقه — لا توجد بيانات صالحة.", flush=True)
        sys.exit(1)

    with gzip.open(OUTPUT_FILE, "wt", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)

    size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)
    print(f"✅ تم حفظ {len(items)} فتوى فقهية موثقة في: {OUTPUT_FILE} ({size_mb:.2f} MB)", flush=True)


if __name__ == "__main__":
    main()
