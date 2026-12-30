#!/usr/bin/env python3
"""scripts/gh_build_girls_rvc_datasets.py — توليد عينات تدريب 48kHz لأصوات بنات طفولية + إعادة استخدام alnilam."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import gemini_tts_pool as gpool

gpool._edge_fallback = lambda *a, **kw: False

GIRL_VOICES = {
    "leda": "Leda",
    "achernar": "Achernar",
    "laomedeia": "Laomedeia",
}

STYLE_GIRL = (
    "Young gentle girl voice around 9 to 11 years old, innocent childlike tone, "
    "sweet, soft, bright and clear classical Arabic pronunciation, calm steady pace, pure studio voice."
)

STYLE_MALE = (
    "Slow, calm, deep resonant classical Arabic recitation with sustained long vowels, "
    "steady pitch on elongated syllables, crystal-clear consonants, zero rush, pure studio voice."
)

SUSTAINED_TEXTS = [
    "السَّمَآءُ وَالأَرْضُ، وَالمَآءُ الصَّافِي، وَالضِّيَآءُ السَّاطِعُ، يَآ أَيُّهَا الإِنْسَانُ تَأَمَّلْ فِي خَلْقِ اللهِ الْعَظِيمِ.",
    "بِسْمِ اللهِ الرَّحْمَٰنِ الرَّحِيمِ، الْحَمْدُ للهِ رَبِّ الْعَالَمِينَ، الرَّحْمَٰنِ الرَّحِيمِ، مَالِكِ يَوْمِ الدِّينِ.",
    "قُلْ هُوَ اللهُ أَحَدٌ، اللهُ الصَّمَدُ، لَمْ يَلِدْ وَلَمْ يُولَدْ، وَلَمْ يَكُنْ لَهُ كُفُواً أَحَدٌ.",
    "رَبَّنَآ آتِنَا فِي الدُّنْيَا حَسَنَةً وَفِي الآخِرَةِ حَسَنَةً وَقِنَا عَذَابَ النَّارِ.",
    "رَبَّنَا لَا تُزِغْ قُلُوبَنَا بَعْدَ إِذْ هَدَيْتَنَا وَهَبْ لَنَا مِنْ لَدُنْكَ رَحْمَةً إِنَّكَ أَنْتَ الْوَهَّابُ.",
    "بَرْداً وَسَلَاماً وَطُمَأْنِينَةً وَسَكِينَةً، قَرَارٌ مَكِينٌ، وَصِرَاطٌ مُسْتَقِيمٌ، وَفَوْزٌ عَظِيمٌ.",
]

QURAN_RANGES = [
    (67, 1, 5),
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
    texts = list(SUSTAINED_TEXTS)
    surah_cache: dict[int, dict[int, str]] = {}
    for s, a1, a2 in QURAN_RANGES:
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


def _slice_to_48k_chunks(raw_wav: Path, out_dir: Path, prefix: str, child_lift: bool):
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_48 = raw_wav.with_suffix(".48k.wav")
    if child_lift:
        af = (
            "silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,areverse,"
            "asetrate=48000*1.06,aresample=48000,atempo=0.90,"
            "highpass=f=90,loudnorm=I=-16:TP=-1.5:LRA=10"
        )
    else:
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
    if dur < 2.0:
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


def _try_reuse_alnilam(bundle_dir: Path) -> bool:
    repo = os.getenv("GITHUB_REPOSITORY", "qamarsyria/malak-factory")
    url = f"https://github.com/{repo}/releases/download/temp-rvc-ds/datasets.zip"
    tmp_zip = Path(tempfile.gettempdir()) / "prev_datasets.zip"
    try:
        r = requests.get(url, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_zip, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
        al_dir = bundle_dir / "alnilam"
        al_dir.mkdir(parents=True, exist_ok=True)
        cnt = 0
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for name in zf.namelist():
                parts = [p for p in Path(name).parts if p]
                if "alnilam" in [p.lower() for p in parts] and name.lower().endswith(".wav"):
                    (al_dir / Path(name).name).write_bytes(zf.read(name))
                    cnt += 1
        tmp_zip.unlink(missing_ok=True)
        if cnt >= 40:
            print(f"♻️ تم استعادة {cnt} مقطع جاهز لصوت alnilam من temp-rvc-ds (0 مفاتيح Gemini مستهلكة!)", flush=True)
            return True
    except Exception as e:
        print(f"⚠️ تعذر استعادة alnilam السابق: {e}", flush=True)
    return False


def main():
    bundle_dir = Path("datasets_bundle")
    shutil.rmtree(bundle_dir, ignore_errors=True)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    texts = _fetch_training_texts()
    print(f"📚 عدد النصوص لكل صوت: {len(texts)}", flush=True)

    targets: dict[str, tuple[str, str, bool]] = {
        slug: (vname, STYLE_GIRL, True) for slug, vname in GIRL_VOICES.items()
    }
    if not _try_reuse_alnilam(bundle_dir):
        targets["alnilam"] = ("Alnilam", STYLE_MALE, False)

    tmp_work = Path(tempfile.mkdtemp(prefix="gtts_girls_"))
    try:
        for slug, (voice_name, style_txt, is_child) in targets.items():
            v_dir = bundle_dir / slug
            v_dir.mkdir(parents=True, exist_ok=True)
            print(f"\n🎙️ توليد عينات {voice_name} ({slug})...", flush=True)
            for idx, txt in enumerate(texts):
                raw_wav = tmp_work / f"{slug}_{idx:03d}.wav"
                gpool.gemini_tts_with_pool(txt, str(raw_wav), voice=voice_name, style=style_txt)
                if raw_wav.exists() and _get_dur(raw_wav) >= 2.2:
                    _slice_to_48k_chunks(raw_wav, v_dir, f"c_{idx:03d}", child_lift=is_child)

            total_dur = sum(_get_dur(p) for p in v_dir.glob("*.wav"))
            wav_cnt = len(list(v_dir.glob("*.wav")))
            print(f"✅ [{slug}]: {wav_cnt} شريحة ({total_dur / 60:.1f} دقيقة)", flush=True)
            if total_dur < 90.0:
                raise RuntimeError(f"❌ عينة {slug} قصيرة جداً ({total_dur:.1f}ث)")
    finally:
        shutil.rmtree(tmp_work, ignore_errors=True)

    out_zip = Path("datasets.zip")
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for wf in sorted(bundle_dir.rglob("*.wav")):
            zf.write(wf, wf.relative_to(bundle_dir))
    print(f"📦 تم إنشاء {out_zip} بحجم {out_zip.stat().st_size / 1048576:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
