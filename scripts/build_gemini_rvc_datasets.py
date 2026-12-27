#!/usr/bin/env python3
"""scripts/build_gemini_rvc_datasets.py — توليد عينات تدريب 48kHz للمدود مع فحص Kaggle لتجنب إعادة الصرف."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import gemini_tts_pool as gpool

gpool._edge_fallback = lambda *a, **kw: False

VOICES = {
    "alnilam": "Alnilam",
    "orus": "Orus",
    "algieba": "Algieba",
    "charon": "Charon",
}

STYLE_RECITE = (
    "Slow, calm, deep resonant classical Arabic recitation with sustained long vowels, "
    "steady pitch on elongated syllables, crystal-clear consonants, zero rush, pure studio voice."
)

SUSTAINED_MADD_TEXTS = [
    "السَّمَآءُ وَالأَرْضُ، وَالمَآءُ الصَّافِي، وَالضِّيَآءُ السَّاطِعُ، يَآ أَيُّهَا الإِنْسَانُ تَأَمَّلْ فِي خَلْقِ اللهِ الْعَظِيمِ.",
    "بِسْمِ اللهِ الرَّحْمَٰنِ الرَّحِيمِ، الْحَمْدُ للهِ رَبِّ الْعَالَمِينَ، الرَّحْمَٰنِ الرَّحِيمِ، مَالِكِ يَوْمِ الدِّينِ.",
    "قُلْ هُوَ اللهُ أَحَدٌ، اللهُ الصَّمَدُ، لَمْ يَلِدْ وَلَمْ يُولَدْ، وَلَمْ يَكُنْ لَهُ كُفُواً أَحَدٌ.",
    "رَبَّنَآ آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ.",
    "رَبَّنَا لَا تُزِغْ قُلُوبَنَا بَعْدَ إِذْ هَدَيْتَنَا وَهَبْ لَنَا مِنْ لَدُنْكَ رَحْمَةً إِنَّكَ أَنْتَ الْوَهَّابُ.",
    "بَرْداً وَسَلَاماً وَطُمَأْنِينَةً وَسَكِينَةً، قَرَارٌ مَكِينٌ، وَصِرَاطٌ مُسْتَقِيمٌ، وَفَوْزٌ عَظِيمٌ، وَعَذَابٌ أَلِيمٌ.",
]

MADD_QURAN_RANGES = [
    (67, 1, 5),
    (67, 6, 11),
    (55, 1, 13),
    (50, 16, 22),
    (59, 21, 24),
    (73, 1, 8),
    (36, 1, 10),
    (2, 255, 257),
]


def _prepare_quran_text(text: str) -> str:
    t = re.sub(r"[\u06D6-\u06ED۞۩]", "", text or "")
    t = t.replace("ٱ", "ا").replace("\u06E1", "\u0652").replace("وٰ", "ا").replace("ىٰ", "ى").replace("ٰ", "ا")
    t = re.sub(r"[^\u0621-\u064A\u064B-\u065F\s،؛؟!.:]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _fetch_training_texts() -> list[str]:
    texts = list(SUSTAINED_MADD_TEXTS)
    surah_cache: dict[int, dict[int, str]] = {}
    for s, a1, a2 in MADD_QURAN_RANGES:
        if s not in surah_cache:
            try:
                r = requests.get(f"https://api.alquran.cloud/v1/surah/{s}/quran-simple-enhanced", timeout=15)
                if r.status_code == 200:
                    surah_cache[s] = {
                        int(x["numberInSurah"]): x["text"]
                        for x in (r.json().get("data") or {}).get("ayahs", [])
                        if x.get("numberInSurah") and x.get("text")
                    }
            except Exception:
                surah_cache[s] = {}
        mp = surah_cache.get(s) or {}
        joined = " ، ".join(_prepare_quran_text(mp[a]) for a in range(a1, a2 + 1) if a in mp)
        if len(joined) >= 40:
            texts.append(joined)
    return texts


def _get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float((r.stdout or "").strip() or 0.0)
    except Exception:
        return 0.0


def _slice_to_48k_chunks(raw_wav: Path, out_dir: Path, prefix: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_48 = raw_wav.with_suffix(".48k.wav")
    af = (
        "silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,"
        "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,areverse,"
        "atempo=0.94,highpass=f=60,loudnorm=I=-16:TP=-1.5:LRA=10"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_wav),
         "-af", af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(clean_48)],
        check=True, timeout=60,
    )
    dur = _get_dur(clean_48)
    if dur < 2.2:
        return
    if dur <= 9.5:
        shutil.copy2(clean_48, out_dir / f"{prefix}_00.wav")
        return
    seg_pat = str(out_dir / f"{prefix}_%02d.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_48),
         "-f", "segment", "-segment_time", "6.5", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", seg_pat],
        check=True, timeout=60,
    )
    for p in list(out_dir.glob(f"{prefix}_*.wav")):
        if _get_dur(p) < 1.8:
            p.unlink(missing_ok=True)


def setup_kaggle_auth():
    user = os.getenv("KAGGLE_USERNAME", "").strip()
    tok = (os.getenv("KAGGLE_API_TOKEN") or os.getenv("KAGGLE_KEY") or "").strip()
    if not user or not tok:
        raise RuntimeError("❌ المفاتيح KAGGLE_USERNAME أو KAGGLE_API_TOKEN غير موجودة")

    kdir = Path.home() / ".kaggle"
    kdir.mkdir(parents=True, exist_ok=True)
    kjson = kdir / "kaggle.json"
    acc = kdir / "access_token"

    if tok.upper().startswith("KGAT_"):
        kjson.unlink(missing_ok=True)
        os.environ.pop("KAGGLE_KEY", None)
        os.environ["KAGGLE_API_TOKEN"] = tok
        acc.write_text(tok, encoding="utf-8")
        os.chmod(acc, 0o600)
    else:
        acc.unlink(missing_ok=True)
        os.environ.pop("KAGGLE_API_TOKEN", None)
        os.environ["KAGGLE_KEY"] = tok
        kjson.write_text(json.dumps({"username": user, "key": tok}), encoding="utf-8")
        os.chmod(kjson, 0o600)


def main():
    setup_kaggle_auth()
    kuser = os.getenv("KAGGLE_USERNAME", "").strip()
    ds_slug = "malak-gemini-rvc-datasets"
    ds_ref = f"{kuser}/{ds_slug}"

    # فحص Kaggle أولاً: إذا البيانات مرفوعة جاهزة، لا تصرف ولا مفتاح Gemini!
    if os.getenv("FORCE_REGENERATE_DATASETS", "0") != "1":
        chk = subprocess.run(["kaggle", "datasets", "status", ds_ref], capture_output=True, text=True)
        if chk.returncode == 0 and "ready" in (chk.stdout + chk.stderr).lower():
            print(f"✅ Dataset {ds_ref} موجودة وجاهزة على Kaggle مسبقاً — تخطي توليد Gemini (0 مفاتيح مستهلكة)!", flush=True)
            return

    bundle_dir = _REPO_ROOT / "datasets_bundle"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    if (bundle_dir / ".kaggle_uploaded_ok").exists():
        print("♻️ تم العثور على البيانات مرفوعة مسبقاً في الكاش — تخطي التوليد!", flush=True)
        return

    texts = _fetch_training_texts()
    print(f"📚 عدد النصوص لكل صوت: {len(texts)}", flush=True)

    tmp_work = Path(tempfile.mkdtemp(prefix="gtts_rvc_"))
    try:
        for slug, voice_name in VOICES.items():
            v_dir = bundle_dir / slug
            v_dir.mkdir(parents=True, exist_ok=True)
            print(f"\n🎙️ تحضير صوت {voice_name} ({slug})...", flush=True)
            skipped = 0
            for idx, txt in enumerate(texts):
                existing = [p for p in v_dir.glob(f"c_{idx:03d}_*.wav") if _get_dur(p) >= 1.8]
                if existing:
                    skipped += 1
                    continue
                raw_wav = tmp_work / f"{slug}_{idx:03d}.wav"
                gpool.gemini_tts_with_pool(txt, str(raw_wav), voice=voice_name, style=STYLE_RECITE)
                if raw_wav.exists() and _get_dur(raw_wav) >= 2.5:
                    _slice_to_48k_chunks(raw_wav, v_dir, f"c_{idx:03d}")

            total_dur = sum(_get_dur(p) for p in v_dir.glob("*.wav"))
            wav_cnt = len(list(v_dir.glob("*.wav")))
            print(f"✅ [{voice_name}]: {wav_cnt} شريحة ({total_dur / 60:.1f} دقيقة) | من الكاش={skipped}", flush=True)
            if total_dur < 100.0:
                raise RuntimeError(f"❌ عينة {voice_name} غير مكتملة ({total_dur:.1f}ث)")
    finally:
        shutil.rmtree(tmp_work, ignore_errors=True)

    meta = {
        "title": "Malak Gemini RVC Datasets",
        "id": ds_ref,
        "licenses": [{"name": "CC0-1.0"}],
    }
    (bundle_dir / "dataset-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"\n☁️⬆️ رفع العينات إلى Kaggle Dataset ({ds_ref})...", flush=True)
    res_ver = subprocess.run(
        ["kaggle", "datasets", "version", "-p", str(bundle_dir), "-r", "zip", "-m", "Update Gemini Madd datasets"],
        capture_output=True, text=True,
    )
    if res_ver.returncode != 0:
        res_cr = subprocess.run(
            ["kaggle", "datasets", "create", "-p", str(bundle_dir), "-r", "zip"],
            capture_output=True, text=True,
        )
        print(res_cr.stdout, res_cr.stderr, flush=True)
        if res_cr.returncode != 0:
            raise RuntimeError(f"❌ فشل رفع Dataset إلى Kaggle: {res_cr.stderr}")
    else:
        print(res_ver.stdout, flush=True)

    (bundle_dir / ".kaggle_uploaded_ok").write_text("ok", encoding="utf-8")
    print("✅ تم رفع بيانات الـ 4 أصوات إلى Kaggle بنجاح!", flush=True)


if __name__ == "__main__":
    main()
