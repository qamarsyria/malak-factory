#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — clean (بلا بحة) + ملك مبطنة ضبابياً شبه مخفية + تبطين ضبابي محاذي 15%."""
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import daily_quran_reel as dqr

dqr.AYAH_SCENE_PROFILES["apocalypse_sky"]["fallback_themes"] = ["hellfire", "earthquake", "thunder", "wind"]
dqr.AYAH_SCENE_PROFILES["cosmos"]["fallback_themes"] = ["stories", "apocalypse_sky"]

_ORIG_RENDER_HEADER = dqr._render_header_png
_ORIG_FETCH_CLIPS = dqr._fetch_clips
_ORIG_RUN = dqr._run


def _ffmpeg_supports_fps_mode() -> bool:
    try:
        out = subprocess.run(["ffmpeg", "-h", "full"], capture_output=True, text=True, timeout=10).stdout
        return "-fps_mode" in (out or "")
    except Exception:
        return False


_HAS_FPS_MODE = _ffmpeg_supports_fps_mode()


def _patched_run(cmd: list[str], timeout: int = 60):
    fixed_cmd = list(cmd)
    if not _HAS_FPS_MODE and "-fps_mode" in fixed_cmd:
        fixed_cmd = ["-vsync" if x == "-fps_mode" else x for x in fixed_cmd]
    try:
        return _ORIG_RUN(fixed_cmd, timeout=timeout)
    except subprocess.CalledProcessError as e:
        err_txt = (e.stderr or "").strip()
        if err_txt:
            print(f"❌ [FFmpeg Error] {err_txt[-900:]}", flush=True)
        raise


def _make_starry_fallback_mp4(out_mp4: Path, dur: float = 4.5) -> Path:
    from PIL import Image, ImageDraw
    tmp_jpg = out_mp4.with_suffix(".starry.jpg")
    W, H = 720, 1280
    img = Image.new("RGB", (W, H), (6, 10, 24))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        ratio = y / H
        r = int(4 + 10 * ratio)
        g = int(8 + 16 * ratio)
        b = int(20 + 22 * (1.0 - ratio))
        draw.line([(0, y), (W, y)], fill=(r, g, b))
    rng = random.Random(1448)
    for _ in range(130):
        x, y = rng.randint(15, W - 15), rng.randint(15, int(H * 0.78))
        sz = rng.choice([1, 1, 1, 2])
        col = rng.choice([(255, 250, 220), (210, 225, 255), (245, 230, 180)])
        draw.ellipse([x - sz, y - sz, x + sz, y + sz], fill=col)
    pts = [(0, H), (0, int(H * 0.80))]
    for x in range(0, W + 40, 40):
        pts.append((x, int(H * 0.80 + rng.randint(-18, 18))))
    pts.append((W, H))
    draw.polygon(pts, fill=(8, 9, 14))
    img.save(tmp_jpg, "JPEG", quality=92)
    try:
        frames_n = max(72, int(dur * 24))
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{dur:.2f}", "-i", str(tmp_jpg),
                "-vf", f"scale=1440:2560,zoompan=z='min(zoom+0.0015,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)-on*0.4':d={frames_n}:s=720x1280:fps=24,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(out_mp4),
            ],
            check=True, timeout=60,
        )
    finally:
        tmp_jpg.unlink(missing_ok=True)
    return out_mp4


def _safe_fetch_clips(*args, **kwargs):
    res = _ORIG_FETCH_CLIPS(*args, **kwargs)
    if res:
        return res

    plan = kwargs.get("plan") if "plan" in kwargs else args[0]
    work_dir = kwargs.get("work_dir") if "work_dir" in kwargs else args[2]
    is_ist = bool(plan.get("is_istiadha") or plan.get("ayah") == 0)

    if len(args) >= 12 and not kwargs:
        args_rec = list(args)
        args_rec[6] = set()
        args_rec[7] = set()
        if len(args_rec) >= 14:
            args_rec[13] = False
        recycled = _ORIG_FETCH_CLIPS(*args_rec)
        if recycled:
            print(f"   ♻️ [تدوير ذكي] أُعيد استخدام شريحة مطابقة من المخزن ({plan.get('theme')}).", flush=True)
            return recycled

    if is_ist:
        fb_mp4 = Path(work_dir) / "isti_starry_fallback.mp4"
        if not fb_mp4.exists():
            _make_starry_fallback_mp4(fb_mp4, dur=max(4.5, float(plan.get("dur", 3.0)) + 1.5))
        print("   🌌 [بديل آمن للاستعاذة] تم توليد خلفية سماء ليلية صافية بالنجوم.", flush=True)
        return [(fb_mp4, "safe_hold:cosmos")]

    return res


def _detect_accurate_pitch(wav_48k: Path, target_hz: float = 158.0) -> int:
    """يحلل تردد القارئ الحقيقي ويمنع الهبوط الحاد للطبقة لتجنب البحة الحنجرية في RVC."""
    try:
        import librosa
        import numpy as np
        y, _ = librosa.load(str(wav_48k), sr=24000, duration=30.0)
        f0, voiced_flag, _ = librosa.pyin(
            y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"), sr=24000
        )
        f0_v = f0[voiced_flag]
        if len(f0_v) >= 10:
            med_hz = float(np.median(f0_v))
            shift = round(12.0 * math.log2(target_hz / med_hz))
            clamped = max(-1, min(4, shift))
            print(f"   🎯 موازن الطبقة الصافية: تردد القارئ={med_hz:.1f} Hz ← الهدف={target_hz:.0f} Hz ← pitch={clamped:+d}", flush=True)
            return clamped
    except Exception as e:
        print(f"   ⚠️ تعذر تحليل التردد ({e}) — استخدام pitch=0", flush=True)
    return 0


def _apply_rvc_and_polish_to_rec(rec_wav: Path):
    if not rec_wav.exists() or rec_wav.stat().st_size < 10000:
        return

    try:
        import apply_rvc_to_quran as rvc_mod
    except Exception as e:
        print(f"⚠️ تعذر استيراد apply_rvc_to_quran ({e}) — إكمال بالصوت الأصلي.", flush=True)
        return

    clean_w = rvc_mod.RVC_DIR / "assets" / "weights" / "clean.pth"
    if not clean_w.exists():
        print(f"⚠️ موديل RVC غير موجود ({clean_w}) — إكمال بالصوت الأصلي.", flush=True)
        return

    orig_dur = dqr._get_dur(rec_wav)

    raw_clean = max(0.0, float(os.getenv("RVC_CLEAN_RATIO", "0.955")))
    raw_malak = max(0.0, float(os.getenv("RVC_MALAK_RATIO", "0.045")))
    orig_pad_ratio = max(0.0, min(0.35, float(os.getenv("RVC_ORIG_PAD_RATIO", "0.15"))))

    clean_idx = "clean.index" if (rvc_mod.RVC_DIR / "clean.index").exists() else ""
    malak_info = rvc_mod._resolve_malak_model() if raw_malak > 0 else None
    if malak_info is None:
        raw_malak = 0.0

    rvc_sum = max(0.001, raw_clean + raw_malak)
    rvc_scale = 1.0 - orig_pad_ratio
    clean_ratio = round((raw_clean / rvc_sum) * rvc_scale, 4)
    malak_ratio = round((raw_malak / rvc_sum) * rvc_scale, 4)

    tmp_dir = Path(tempfile.mkdtemp(prefix="quran_rvc_"))
    try:
        in_48k = tmp_dir / "in_48k.wav"
        pre_wav = tmp_dir / "pre_48k.wav"
        clean_raw = tmp_dir / "clean_raw.wav"
        clean_smooth = tmp_dir / "clean_smooth.wav"
        malak_raw = tmp_dir / "malak_raw.wav"
        malak_smooth = tmp_dir / "malak_smooth.wav"
        orig_pad = tmp_dir / "orig_pad.wav"
        final_44k = tmp_dir / "final_44k.wav"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(in_48k)],
            check=True, timeout=60,
        )

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
             "-af", "highpass=f=80,lowpass=f=15000",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_wav)],
            check=True, timeout=60,
        )

        raw_pitch_env = os.getenv("RVC_MY_PITCH", "auto").strip().lower()
        if raw_pitch_env == "auto":
            clean_pitch = _detect_accurate_pitch(pre_wav, target_hz=158.0)
        else:
            clean_pitch = max(-3, min(6, int(raw_pitch_env)))

        malak_pitch = min(12, clean_pitch + 12)

        print(
            f"🎙️✨ تركيب البصمة + التبطين الضبابي (clean={clean_ratio*100:.1f}% [pitch={clean_pitch:+d}]"
            + (f" + ملك مبطنة={malak_ratio*100:.1f}% [pitch={malak_pitch:+d}]" if malak_info else "")
            + (f" + تبطين أصلي={orig_pad_ratio*100:.0f}%" if orig_pad_ratio > 0 else "")
            + f") على {orig_dur:.1f}ث...",
            flush=True,
        )

        rvc_mod.run_rvc_fast(
            pre_wav, clean_raw,
            "clean.pth", "assets/weights/clean.pth", clean_idx,
            clean_pitch, 0.30, 0.34, 0.22,
        )

        clean_af = (
            "highpass=f=95,lowpass=f=11000,"
            "equalizer=f=235:t=q:w=1.1:g=-2.2,"
            "equalizer=f=1250:t=q:w=1.4:g=0.8,"
            "equalizer=f=2900:t=q:w=1.5:g=1.0,"
            "equalizer=f=5200:t=q:w=1.4:g=-2.2,"
            "acompressor=threshold=0.14:ratio=1.8:attack=28:release=220"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_raw),
             "-af", clean_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(clean_smooth)],
            check=True, timeout=90,
        )

        c_mean, _ = dqr._measure_audio_stats(clean_smooth, "anull", 90)
        c_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(clean_smooth))
        mix_inputs = ["-i", str(clean_smooth)]
        mix_chains = [f"[0:a]{c_align}aresample=48000[c_tr]"]
        mix_labels = ["[c_tr]"]
        weights = [str(clean_ratio)]

        if malak_info is not None and malak_ratio > 0:
            m_fn, m_rel, m_idx = malak_info
            rvc_mod.run_rvc_fast(
                pre_wav, malak_raw, m_fn, m_rel, m_idx,
                malak_pitch, 0.30, 0.32, 0.20,
            )
            # تبطين ضبابي لبصمة ملك: عزل الحدة + تشتيت قصير + معايرة شدة لضمان بقائها همساً دافئاً شبه مخفي
            malak_af = (
                "highpass=f=320,lowpass=f=3200,"
                "equalizer=f=2400:t=q:w=1.1:g=-3.0,"
                "aecho=0.90:0.88:16|33:0.28|0.14,"
                "lowpass=f=3000"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(malak_raw),
                 "-af", malak_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(malak_smooth)],
                check=True, timeout=90,
            )
            m_mean, _ = dqr._measure_audio_stats(malak_smooth, "anull", 90)
            m_gain_db = max(-10.0, min(10.0, c_mean - m_mean)) if (c_mean > -60.0 and m_mean > -60.0) else 0.0
            m_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(malak_smooth))
            idx_m = len(mix_inputs) // 2
            mix_inputs.extend(["-i", str(malak_smooth)])
            mix_chains.append(f"[{idx_m}:a]{m_align}volume={m_gain_db:.2f}dB,aresample=48000[m_tr]")
            mix_labels.append("[m_tr]")
            weights.append(str(malak_ratio))

        if orig_pad_ratio > 0:
            pitch_chain = ""
            if clean_pitch != 0:
                p_ratio = 2.0 ** (clean_pitch / 12.0)
                t_ratio = 1.0 / p_ratio
                pitch_chain = f"asetrate=48000*{p_ratio:.6f},aresample=48000,atempo={t_ratio:.6f},"

            pad_af = (
                f"{pitch_chain}"
                "highpass=f=125,lowpass=f=1150,"
                "equalizer=f=320:t=q:w=1.0:g=1.5,"
                "aecho=0.90:0.88:16|33:0.28|0.14,"
                "lowpass=f=1200,"
                f"apad,atrim=0:{orig_dur:.3f}"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
                 "-af", pad_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(orig_pad)],
                check=True, timeout=60,
            )

            o_mean, _ = dqr._measure_audio_stats(orig_pad, "anull", 90)
            pad_gain_db = max(-10.0, min(10.0, c_mean - o_mean)) if (c_mean > -60.0 and o_mean > -60.0) else 0.0

            idx_o = len(mix_inputs) // 2
            mix_inputs.extend(["-i", str(orig_pad)])
            mix_chains.append(f"[{idx_o}:a]volume={pad_gain_db:.2f}dB,aresample=48000[o_tr]")
            mix_labels.append("[o_tr]")
            weights.append(str(orig_pad_ratio))

        fc = ";".join(mix_chains) + (
            f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:"
            f"weights={' '.join(weights)}:normalize=0,"
            "aecho=0.94:0.92:90|175:0.08|0.04,"
            "loudnorm=I=-15.5:TP=-1.8:LRA=10,"
            f"apad,atrim=0:{orig_dur:.3f},aresample=44100,aformat=channel_layouts=stereo[out]"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", *mix_inputs,
             "-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_s16le", str(final_44k)],
            check=True, timeout=120,
        )

        if final_44k.exists() and final_44k.stat().st_size > 20000:
            rec_wav.unlink(missing_ok=True)
            final_44k.rename(rec_wav)
            print(f"✅ تم تجهيز التلاوة بتبطين ضبابي على البصمتين وبلا بحة ({dqr._get_dur(rec_wav):.2f}ث)", flush=True)
    except Exception as e:
        print(f"⚠️ فشل RVC للريل ({e}) — إكمال بالصوت الأصلي.", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _patched_render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    if out_png.name.endswith("_hdr.png"):
        bmode = out_png.name[:-len("_hdr.png")]
        rec_wav = out_png.parent / f"{bmode}_rec.wav"
        _apply_rvc_and_polish_to_rec(rec_wav)
    return _ORIG_RENDER_HEADER(surah_name, reciter_name, out_png)


dqr._run = _patched_run
dqr._fetch_clips = _safe_fetch_clips
dqr._render_header_png = _patched_render_header_png

if __name__ == "__main__":
    dqr.main()
```

---

### 3) ملف `scripts/daily_quran_reel.py` كامل

```python
#!/usr/bin/env python3
"""scripts/daily_quran_reel.py — الريل القرآني بالمنهج السلفي + مشاركة الشرائح + مطابقة المؤثرات وحماية التلاوة."""
from __future__ import annotations

import argparse, base64, datetime, hashlib, html, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))
os.environ.setdefault("HF_HARD_TIMEOUT_SEC", "95")

try: import telegram_bank
except Exception: telegram_bank = None
try: import bank_manifest
except Exception: bank_manifest = None
try: import api_bank_worker
except Exception: api_bank_worker = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY, HASHTAGS as _CFG_HASHTAGS
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY, _CFG_HASHTAGS = "", "", "#إسلاميات #قرآن #تلاوة #قرآن_كريم #ملاك_المعرفة"
try: from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception: _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/15.0 (https://github.com/qamarsyria/malak-factory)"}
DAILY_STATE_FILE = _REPO_ROOT / "state" / "quran_daily_state.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"
CHANNEL_NAME_AR = os.getenv("CHANNEL_BRAND_AR", "ملاك المعرفة").strip()
HAWQALA_TEXT_AR = "لا حول ولا قوة إلا بالله"
ISTIADHA_TEXT_AR = "أَعُوذُ بِاللَّهِ مِنَ الشَّيْطَانِ الرَّجِيمِ"
_TAFSIR_CACHE: dict[tuple[str, int], dict[int, str]] = {}

RECITERS: dict[str, dict] = {
    "dussary": {"name_ar": "ياسر الدوسري", "voice_style": "للآيات المرعبة والعذاب وجهنم والقيامة والزلازل والصواعق", "folders": ["Yasser_Ad-Dussary_128kbps"], "quran_com_id": 97, "alquran_cloud": "ar.yaseraldossary", "mp3quran_001": "https://server11.mp3quran.net/yasser/001.mp3"},
    "abdulbasit": {"name_ar": "عبد الباسط عبد الصمد", "voice_style": "للآيات المطمئنة والرحمة والجنة والخشوع", "folders": ["Abdul_Basit_Murattal_192kbps", "Abdul_Basit_Murattal_64kbps"], "quran_com_id": 1, "alquran_cloud": "ar.abdulbasitmurattal", "mp3quran_001": "https://server7.mp3quran.net/basit/001.mp3"},
    "sudais": {"name_ar": "عبد الرحمن السديس", "voice_style": "للآيات المطمئنة والعظة وعظمة الخالق", "folders": ["Abdurrahmaan_As-Sudais_192kbps", "Abdurrahmaan_As-Sudais_64kbps"], "quran_com_id": 3, "alquran_cloud": "ar.abdurrahmaansudais", "mp3quran_001": "https://server11.mp3quran.net/sds/001.mp3"},
    "qatami": {"name_ar": "ناصر القطامي", "voice_style": "لسير الأنبياء والقصص القرآنية والتأمل", "folders": ["Nasser_Alqatami_128kbps"], "quran_com_id": None, "alquran_cloud": None, "mp3quran_001": "https://server6.mp3quran.net/qtm/001.mp3"},
    "muaiqly": {"name_ar": "ماهر المعيقلي", "voice_style": "لسير الأنبياء والقصص والخشوع والطمأنينة", "folders": ["MaherAlMuaiqly128kbps", "Maher_Al_Muaiqly_64kbps"], "quran_com_id": None, "alquran_cloud": "ar.mahermuaiqly", "mp3quran_001": "https://server12.mp3quran.net/maher/001.mp3"},
}
RECITER_ROTATION_ORDER = ["dussary", "qatami", "abdulbasit", "sudais", "muaiqly"]
TORMENT_BANK_TAGS = {"islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_zaqqum_boiling", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth", "islamic_sirat_bridge_light", "islamic_okhdood_trench"}

QURAN_PASSAGES = [
    {"id": r[0], "category": r[1], "surah": r[2], "start": r[3], "max_end": r[4]} for r in [
        ("thunder_13_12", "thunder", 13, 12, 18), ("hellfire_67_6", "hellfire", 67, 6, 12), ("haqqah_69_13", "earthquake", 69, 13, 37),
        ("takwir_81_1", "apocalypse_sky", 81, 1, 14), ("infitar_82_1", "apocalypse_sky", 82, 1, 19), ("inshiqaq_84_1", "apocalypse_sky", 84, 1, 15),
        ("naba_78_17", "hellfire", 78, 17, 30), ("ghashiyah_88_1", "hellfire", 88, 1, 7), ("dukhan_44_43", "hellfire", 44, 43, 50),
        ("saffat_37_62", "hellfire", 37, 62, 68), ("ibrahim_14_42", "hellfire", 14, 42, 52), ("hajj_22_1", "earthquake", 22, 1, 7),
        ("hajj_22_19", "hellfire", 22, 19, 24), ("haqqah_69_4", "wind", 69, 4, 12), ("buruj_85_1", "hellfire", 85, 1, 12),
        ("muddathir_74_26", "hellfire", 74, 26, 37), ("waqiah_56_41", "hellfire", 56, 41, 56), ("maarij_70_8", "hellfire", 70, 8, 18),
        ("mursalat_77_8", "apocalypse_sky", 77, 8, 24), ("mursalat_77_29", "hellfire", 77, 29, 40), ("naml_27_87", "earthquake", 27, 87, 90),
        ("fatir_35_36", "hellfire", 35, 36, 39), ("fussilat_41_13", "thunder", 41, 13, 21), ("yasin_36_49", "apocalypse_sky", 36, 49, 54),
        ("qariah_101_1", "hellfire", 101, 1, 11), ("humazah_104_1", "hellfire", 104, 1, 9), ("zalzalah_99_1", "earthquake", 99, 1, 8),
        ("hud_11_40", "stories", 11, 40, 46), ("qamar_54_11", "rain", 54, 11, 22), ("araf_7_133", "flood", 7, 133, 138),
        ("qasas_28_78", "stories", 28, 78, 84), ("shuara_26_61", "stories", 26, 61, 69), ("anbiya_21_68", "stories", 21, 68, 75),
        ("anbiya_21_83", "stories", 21, 83, 90), ("kahf_18_94", "stories", 18, 94, 102), ("rahman_55_46", "paradise", 55, 46, 61),
        ("insan_76_11", "paradise", 76, 11, 22), ("waqiah_56_10", "paradise", 56, 10, 26), ("hashr_59_21", "paradise", 59, 21, 24),
        ("zumar_39_53", "paradise", 39, 53, 59), ("fajr_89_27", "paradise", 89, 27, 30),
    ]
]

QURAN_LEXICON: list[tuple[tuple[str, ...], str]] = [
    (("انشق القمر", "قمر", "اقتربت الساعه"), "Bukhari/Muslim: Moon split into two halves above Makkah with Mount Hira summit visible right between the two halves (SILENT cosmic scene)."),
    (("حطمه", "موصده", "عمد ممدده"), "Al-Hutamah: towering scorching black iron pillars & pitch-red blazing Hellfire engulfing charred disbelievers (awrah covered), ZERO ornate palace doors, ZERO snow lakes."),
    (("سعير", "لظي", "شواظ", "سقر", "هاويه", "نار حاميه"), "Sa'ir/Laza/Saqar/Hawiyah: blazing violent crimson-black inferno tearing skin/scalps, glowing fractured obsidian cliffs, surging abyssal lava pit."),
    (("جهنم", "جحيم", "نار", "يحموم", "زقوم", "مهل", "قطران", "حميم", "سلاسل", "اغلال", "مقامع", "ثياب"), "Hellfire intense torment: pitch-black charred terrified disbelievers in garments of boiling black tar (awrah covered), bound in glowing 70-cubit red-hot iron chains and collars, crushed by glowing iron maces, boiling scalding Hameem poured over heads melting skin, thorny monstrous Zaqqum tree, suffocating black Yahmum smoke and palace-sized flying sparks."),
    (("فردوس", "جنه", "جنات", "عدن", "نعيم", "كوثر", "تسنيم", "سدره"), "Sahih Paradise: tranquil radiant rivers flowing over emerald crystal-clear bed with pearl/ruby pebbles, lush green shade gardens, serene majesty — ZERO humans/angels."),
    (("عهن منفوش", "دكت", "نسفت", "سيرت", "زلزل", "أجداث", "قبور", "بعثرت"), "Mountains shattering violently into flying dust/carded wool clouds; barren earth cracking wide open."),
    (("السماء كالمهل", "ورده كالدهان", "انشقت", "كورت", "انكدرت", "انتثرت", "نفخ في الصور"), "Apocalyptic Judgment Sky: dark crimson storm clouds splitting, darkened sun, cosmic dust & meteors (NO fireworks, NO party sparks)."),
    (("اعجاز نخل", "خاويه"), "Uprooted hollow date-palm trunks strewn across storm-swept sand."),
    (("سفينه", "فلك", "موج كالجبال", "الواح ودسر"), "Noah's Ark: huge bare wooden ship of oak planks and nails (ZERO flags) on mountain-high storm waves."),
    (("سدين", "زبر الحديد", "قطرا", "ردم", "ياجوج ومأجوج"), "Dhul-Qarnayn iron-block barrier fused with molten copper between two mountains; Yajuj/Majuj swarming from every slope."),
    (("اثنتا عشره عينا", "تفجرت", "تنبجس", "عين", "عيون", "ينبوع", "مغتسل بارد"), "Natural water spring gushing directly out of barren desert rock/sand (ZERO humans)."),
    (("فانفلق", "طود", "يبسا", "البحر", "يم"), "Musa Sea Parting: completely DRY firm corridor (yabasan) between two vertical towering ocean walls — or drowning Pharaoh's armored army."),
    (("بردا وسلاما", "ابراهيم"), "Ibrahim Fire (Ibn Kathir): roaring fire cooling into calm harmless cool white mist over grey ashes (NO rose myth, NO humans)."),
    (("كهف", "باسط ذراعيه", "الوصيد"), "Cave Sleepers: sunbeams slanting past rocky desert cave mouth; brown dog stretching forelegs flat at threshold; ZERO humans."),
    (("نخله", "سريا", "رطب"), "Maryam Palm: solitary desert date palm dropping fresh ripe dates over a small crystal brook (sariy) beneath its roots; ZERO humans."),
]

_G_CLEAR = "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.01:gamma=1.10:saturation=1.16,vignette=PI/6.0"
_G_HELL = "unsharp=5:5:0.6:3:3:0.2,eq=contrast=1.16:brightness=-0.02:gamma=1.08:saturation=1.24,colorbalance=rs=0.09:gs=-0.04:bs=-0.06,vignette=PI/5.2"
_G_LIFT = "unsharp=5:5:0.4:3:3:0.2,eq=contrast=1.05:brightness=0.04:gamma=1.16:saturation=1.12"

def _p(trig, btags, fb, sq, sbr, req, forb, ucat, sfq, sfr, sff, wc, wsq, paf, gr, wr, dsfx, ab=False, aw=False, af=False):
    return {"triggers": trig.split(), "bank_tags": btags, "fallback_themes": fb, "stock_queries": sq, "stock_brief": sbr, "required_tags": req, "forbidden_tags": forb, "allow_uncategorized_pixabay": ucat, "sfx_queries": sfq, "sfx_required": sfr, "sfx_forbidden": sff, "wiki_cats": wc, "wiki_queries": wsq, "sfx_post_af": paf, "grade": gr, "is_wrath": wr, "default_sfx": dsfx, "allow_birds": ab, "allow_water": aw, "allow_fire": af}

AYAH_SCENE_PROFILES: dict[str, dict] = {
    "hellfire": _p(
        "جهنم نار جحيم سعير سقر لظي حطمه زقوم حميم غساق سموم يحموم مهل قطران شواظ وقود شرر تصلي عذاب سلاسل اغلال مقامع شهيق تغيظ تلفح افئده موصده موقد نحاس تغلي كالحون هاويه شوى",
        ["islamic_hellfire_black_darkness", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_warning", "islamic_okhdood_trench", "islamic_volcano_eruption"],
        ["volcano", "earthquake"], ["molten lava flowing", "volcano eruption lava", "wildfire wall flames"],
        "Terrifying raging volcanic molten lava, surging magma river, or massive wildfire inferno (STRICTLY NO campfires, NO fireworks, NO ornate doors, NO snow lakes)",
        {"lava", "magma", "volcano", "volcanic", "eruption", "inferno", "wildfire"},
        {"wood", "log", "logs", "twig", "charcoal", "coal", "campfire", "bonfire", "fireplace", "hearth", "chimney", "bbq", "grill", "roast", "cooking", "kitchen", "stove", "pan", "pot", "meat", "steak", "candle", "birthday", "wedding", "match", "lighter", "abstract", "confetti", "firework", "fireworks", "pyrotechnic", "sparkler", "neon", "lamp", "lantern", "fuji", "snow", "winter", "ice", "alpine", "glacier", "frozen", "tourist", "flower", "rose", "garden", "sunrise", "sunset", "industrial", "factory", "refinery", "flare", "pipeline", "plant", "camping", "tent", "door", "doors", "gate", "gates", "palace", "spotlight", "stage", "disco", "lake"},
        False, ["wildfire roaring flames", "forest fire blazing", "raging fire inferno", "volcano lava fire", "fire crackling roar"],
        {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "roar", "crackling", "lava", "volcano"},
        {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waves", "waterfall", "candle", "match", "lighter", "stove", "bbq", "grill", "pan", "firework", "fireworks"},
        ["Category:Sounds of burning", "Category:Sounds of fire"], ["wildfire", "forest fire", "fire crackling", "burning fire"],
        "highpass=f=85,lowpass=f=6800", _G_HELL, True, "hellfire", ab=False, aw=False, af=True,
    ),
    "volcano": _p(
        "بركان حمم شواظ", ["islamic_volcano_eruption", "world_volcano_canyon", "islamic_hellfire_sparks_smoke"],
        ["hellfire", "earthquake"], ["lava eruption", "molten lava", "volcano eruption"],
        "Active erupting volcano, surging molten lava, or glowing volcanic magma pit",
        {"lava", "volcano", "volcanic", "magma", "eruption"},
        {"fuji", "snow", "winter", "tourist", "flower", "industrial", "factory", "refinery", "flare", "campfire", "bbq", "grill", "firework", "fireworks"},
        False, ["volcano eruption", "lava rumble", "volcano magma", "deep rumble fire", "explosion rumble"],
        {"volcano", "volcanic", "lava", "magma", "eruption", "rumble", "explosion", "boom"},
        {"bird", "birds", "chirp", "water", "ocean", "rain", "river", "stream", "waterfall", "splash", "kettle"},
        ["Category:Sounds of volcanoes", "Category:Sounds of fire", "Category:Audio files of explosions"], ["volcano", "lava", "eruption", "deep rumble"],
        "highpass=f=85,lowpass=f=5200", _G_HELL, True, "volcano", ab=False, aw=False, af=True,
    ),
    "apocalypse_sky": _p(
        "كورت انكدرت انفطرت انتثرت انشقت كشطت طمست فرجت ورده كالدهان كالمهل نفخ صور اجداث صيحه واحده فزع بروج تذهل سكارى",
        ["islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_earthquake_earth_split"],
        ["earthquake", "thunder", "wind"], ["dark thunderstorm lightning", "crimson storm clouds", "meteor shower night"],
        "Apocalyptic dark storm sky, volcanic ash lightning, crimson fractured clouds, or deep space meteors (STRICTLY NO fireworks, NO party sparks, NO calm serene moon, NO bright rooms)",
        {"storm", "lightning", "thunder", "clouds", "meteor", "asteroid", "nebula", "cosmos", "crimson", "ash", "dark", "eclipse"},
        {"moonlight", "crescent", "calm", "peaceful", "astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "city", "building", "flower", "firework", "fireworks", "pyrotechnic", "sparkler", "confetti", "celebration", "festival", "new year", "stage", "spotlight", "laser", "disco", "door", "palace", "room", "interior"},
        False, ["deep rumble thunder", "earthquake rumble", "thunderclap storm", "meteor roar"],
        {"thunder", "rumble", "earthquake", "boom", "storm", "lightning", "explosion"},
        {"bird", "birds", "chirp", "calm", "firework"},
        ["Category:Audio files of thunder", "Category:Audio files of explosions"], ["thunderstorm", "earthquake rumble", "deep thunder"],
        "highpass=f=85,lowpass=f=5200", _G_HELL, True, "earthquake", ab=False, aw=False, af=False,
    ),
    "thunder": _p(
        "رعد برق صاعق صواعق صيح", ["islamic_thunderstorm_saiqah", "world_rainy_mist"],
        ["rain", "wind", "apocalypse_sky"], ["lightning storm", "thunderstorm clouds", "lightning night"],
        "Dramatic dark storm clouds and bright lightning flashes over uninhabited wilderness",
        {"lightning", "thunder", "thunderstorm", "bolt", "storm", "clouds"},
        {"city", "skyline", "building", "traffic", "highway", "airplane", "neon", "abstract", "firework", "fireworks"},
        False, ["thunderclap thunder", "thunderstorm rain", "thunder rumble", "lightning thunder"],
        {"thunder", "thunderclap", "thunderstorm", "lightning"}, {"bird", "birds", "chirp", "tweet"},
        ["Category:Audio files of thunder"], ["thunderclap", "thunderstorm", "thunder"],
        "highpass=f=85,lowpass=f=5600", f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", True, "thunder", ab=False, aw=True, af=False,
    ),
    "rain": _p(
        "مطر منهمر ودق غمام امطرنا غيث", ["world_rainy_mist", "islamic_thunderstorm_saiqah"],
        ["thunder", "flood"], ["rain forest trees", "heavy rain nature", "dark rain clouds"],
        "Natural rainfall over forest trees and dark rain clouds in wilderness",
        {"rain", "rainstorm", "rainy", "downpour", "raindrops", "storm", "clouds", "forest", "trees"},
        {"umbrella", "window", "car", "traffic", "city", "street", "coffee", "indoor"},
        False, ["rain forest trees", "rain on leaves", "heavy rain outdoor", "pouring rain nature", "rain falling"],
        {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, {"umbrella", "indoor", "car", "traffic", "city"},
        ["Category:Sounds of rain"], ["heavy rain", "rainfall", "rain"],
        "highpass=f=110,lowpass=f=6000", _G_CLEAR, True, "rain", ab=True, aw=True, af=False,
    ),
    "wind": _p(
        "ريح صرصر عاتيه عاصف حاصب عقيم رماد اعصار هبوب ثلج جراد نخل اعجاز خاويه",
        ["islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_hud_wind", "islamic_yajuj_majuj_swarm"],
        ["thunder", "earthquake"], ["sandstorm desert", "tornado storm", "palm trees wind"],
        "Fierce desert windstorm, swirling dust storm, dark storm clouds, or wind-whipped desert cliffs",
        {"tornado", "hurricane", "cyclone", "sandstorm", "dust", "blizzard", "wind", "storm", "palm", "desert"},
        {"turbine", "windmill", "kite", "beach", "umbrella", "city", "traffic", "house"},
        False, ["howling wind", "strong wind gale", "desert windstorm", "wind blowing trees"],
        {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm", "gust", "storm"},
        {"bird", "birds", "chirp", "water", "rain", "door"},
        ["Category:Recordings of wind"], ["wind blowing", "howling wind", "gale wind"],
        "highpass=f=100,lowpass=f=4500", _G_CLEAR, True, "wind", ab=False, aw=False, af=False,
    ),
    "earthquake": _p(
        "زلزل زلزال دكت دكا رجه رجف بست نسفت سيرت عهن جبال خسف تشقق تصعد مدت قبور بعثرت اثقال قارعه طامه صاخه حاقه تنهار دمار",
        ["islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_qarun_swallowed_earth", "islamic_kingdom_ruins_collapse", "islamic_lut_upside_stones"],
        ["apocalypse_sky", "thunder", "wind"], ["avalanche mountain", "rockslide cliff", "cracked dry earth"],
        "Crumbling rocky mountains, rockslide, cracked barren earth, or dark ominous collapsing cliffs (NO volcano lava, NO sunny alpine lakes)",
        {"avalanche", "rockslide", "landslide", "earthquake", "cracked", "rocks", "mountain", "canyon", "collapse"},
        {"ski", "snowboard", "climber", "hiker", "road", "car", "excavator", "construction", "fuji", "tourist", "wave", "ocean", "sea", "beach", "lake", "alpine", "forest", "green"},
        False, ["rockslide rocks", "avalanche landslide", "falling rocks", "earthquake rumble", "deep ground rumble"],
        {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "boulders", "stone", "rumble", "collapse", "debris"},
        {"bird", "birds", "water", "rain", "ocean", "river", "stream", "waterfall", "train"},
        ["Category:Sounds of avalanches", "Category:Audio files of thunder"], ["rockslide", "landslide", "earthquake", "avalanche", "falling rocks"],
        "highpass=f=85,lowpass=f=5000", _G_CLEAR, True, "earthquake", ab=False, aw=False, af=False,
    ),
    "flood": _p(
        "بحار بحر سجرت فجرت طوفان موج غرق اغرقنا سفينه جري تبتلع يغيض اليم عرم فرعون",
        ["islamic_ark_flood", "islamic_tsunami_boiling_seas", "islamic_pharaoh_army_drowning", "islamic_sea_parting", "islamic_saba_gardens_dam", "world_ocean_night"],
        ["rain", "thunder"], ["stormy ocean waves", "dark ocean waves", "tsunami wave"],
        "Stormy towering dark ocean waves or raging turbulent floodwaters",
        {"tsunami", "wave", "waves", "ocean", "sea", "flood", "storm", "water"},
        {"surfer", "surfing", "boat", "yacht", "cruise", "ship", "beach", "resort", "bikini", "swim", "pool", "calm", "sunny"},
        False, ["stormy ocean waves", "crashing sea waves", "roaring ocean surf", "raging flood river"],
        {"ocean", "waves", "sea", "surf", "tsunami", "flood", "rapids"},
        {"bird", "birds", "gull", "seagull", "fire", "fountain", "stream", "brook", "sine", "hz"},
        ["Category:Sounds of waves", "Category:Audio files of ocean waves"], ["ocean waves", "crashing waves", "sea surf"],
        "highpass=f=90,lowpass=f=5500", f"{_G_CLEAR},colorbalance=rs=-0.03:gs=0.00:bs=0.05", True, "flood", ab=False, aw=True, af=False,
    ),
    "water_spring": _p(
        "عين عيون ينبوع تفجرت انبجست مغتسل سري نبع زمزم نهر كوثر تسنيم سلسبيل بركات بركه بحيره ماء",
        ["islamic_musa_twelve_springs", "islamic_ayyub_healing_spring", "islamic_desert_spring", "world_desert_oasis", "world_calm_river", "world_miracle_crystal_lotus_lake"],
        ["paradise", "waterfall", "birds"], ["flowing stream rocks", "emerald river forest", "mountain creek"],
        "Clear flowing natural water spring, crystal lake, or pure river in lush nature",
        {"spring", "stream", "creek", "river", "water", "oasis", "lake", "brook"},
        {"city", "pool", "fountain", "sink", "bathtub", "beach", "bikini", "tourist"},
        False, ["flowing brook stream", "mountain creek water", "gentle river stream", "natural water spring", "calm lake water"],
        {"stream", "brook", "creek", "river", "spring", "water", "lake"},
        {"fire", "volcano", "fountain", "pipe", "drain", "kettle", "toilet", "sink"},
        ["Category:Sounds of rivers and streams"], ["stream water", "mountain brook", "flowing river"],
        "highpass=f=120,lowpass=f=5500", "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", False, "water_spring", ab=True, aw=True, af=False,
    ),
    "waterfall": _p(
        "شلال تدفق", ["world_crystal_waterfall"], ["water_spring", "paradise"], ["waterfall forest", "crystal waterfall"],
        "Clear natural waterfall cascading over mossy cliffs", {"waterfall", "cascade"}, {"city", "park", "tourist", "road"},
        False, ["waterfall nature", "waterfall cascade", "flowing waterfall"], {"waterfall", "cascade"}, {"fire", "volcano"},
        ["Category:Audio files of waterfalls"], ["waterfall"],
        "highpass=f=100,lowpass=f=5500", "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.15", False, "waterfall", ab=True, aw=True, af=False,
    ),
    "birds": _p(
        "طير ابابيل هدهد سلوى طيور", ["islamic_ababil_elephant", "story_hoopoe_flight", "islamic_ibrahim_birds_four_hills"],
        ["paradise", "water_spring"], ["flock birds flying sky", "wild birds nature"],
        "Flock of wild birds soaring freely across natural skies", {"bird", "birds", "flock", "flying"}, {"cage", "pet", "city", "building"},
        False, ["birds flock flying", "wild birds nature", "songbirds outdoor"], {"bird", "birds", "songbird", "songbirds", "flock", "wings", "chirp"},
        {"fire", "hell", "volcano", "earthquake", "thunder", "cage", "parrot"}, ["Category:Sounds of birds"], ["birds singing", "wild birds"],
        "anull", _G_CLEAR, False, "birds", ab=True, aw=True, af=False,
    ),
    "cosmos": _p(
        "قمر انشق القمر شمس نجوم ليل فلق قدر سماء حافظين كاتبين يعلمون همزه لمزه اوتيته علم",
        ["islamic_quran_night_qadr", "world_starry_aurora"], [], ["milky way night sky", "starry night mountains", "night sky stars"],
        "Deep starry night sky and silent dark desert mountains (NO split moon unless ayah mentions moon, NO bright rooms, NO doors)",
        {"galaxy", "nebula", "cosmos", "stars", "aurora", "milky", "night", "sky"},
        {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "hud", "sdo", "nasa", "solar panel", "panel", "turbine", "building", "city", "firework", "fireworks", "room", "interior", "door"},
        False, [], set(), set(), [], [], "anull", _G_CLEAR, False, "none", ab=False, aw=False, af=False,
    ),
    "stories": _p(
        "نوح موسي فرعون ابراهيم ايوب يونس قارون ياجوج ماجوج سفينه الحوت السد صالح ثمود يوسف كهف مريم",
        ["islamic_ark_flood", "islamic_sea_parting", "islamic_pharaoh_army_drowning", "islamic_fire_to_roses", "islamic_ayyub_healing_spring", "islamic_yunus_whale_depths", "islamic_yajuj_majuj_swarm", "islamic_qarun_swallowed_earth", "islamic_dhul_qarnayn_iron_wall"],
        ["cosmos", "earthquake", "water_spring"], ["desert mountains", "canyon rocks", "dark storm sky"],
        "Ancient rugged desert mountains, dramatic canyon cliffs, barren sands, or solemn nature",
        {"desert", "ocean", "waves", "mountain", "mountains", "valley", "storm", "river", "nature", "sky", "canyon", "rock", "rocks", "sand"},
        {"city", "traffic", "car", "tourist", "resort", "bikini", "snake", "reptile", "insect", "garden", "flower"},
        False, [], set(), set(), [], [], "anull", _G_CLEAR, False, "none", ab=False, aw=False, af=False,
    ),
    "paradise": _p(
        "جنه جنات انهار نعيم رضي فوز متقين ابرار مغفره رحمه فردوس سندس استبرق فواكه سلام مطمئنه خشع عدن سدره بركات خيرات",
        ["world_enchanted_forest", "world_calm_river", "world_miracle_crystal_lotus_lake", "islamic_desert_spring", "islamic_adam_clay_garden", "islamic_paradise_gates"],
        ["water_spring", "waterfall", "birds"], ["sunbeams forest", "emerald river", "misty green forest"],
        "Lush emerald forest valley with golden sunbeams, crystal lakes, and clear flowing rivers (no humans)",
        {"waterfall", "forest", "river", "stream", "sunbeams", "trees", "nature", "green", "lake"},
        {"city", "park", "bench", "bridge", "tourist", "road"},
        False, ["flowing brook stream", "mountain creek water", "gentle river stream", "forest river birds"],
        {"stream", "brook", "creek", "river", "spring", "water"}, {"fire", "volcano", "fountain", "pipe", "drain", "kettle", "toilet", "sink"},
        ["Category:Sounds of rivers and streams"], ["stream water", "forest stream"],
        "highpass=f=120,lowpass=f=5500", "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.06:brightness=0.02:saturation=1.18", False, "water_spring", ab=True, aw=True, af=False,
    ),
}

TORMENT_THEMES = {"hellfire", "volcano", "earthquake", "apocalypse_sky"}
STORM_THEMES = {"thunder", "wind", "flood", "rain"}
MERCY_THEMES = {"paradise", "water_spring", "waterfall", "birds"}
SILENT_CLIP_KEYWORDS = ("moon", "crescent", "moonlight", "lunar", "galaxy", "nebula", "milky_way", "stars", "starry", "aurora", "night_qadr", "night_sky", "istiadha")
SFX_FALLBACK_CHAIN = {"volcano": ["hellfire", "earthquake"], "earthquake": ["thunder", "volcano"], "hellfire": ["volcano", "earthquake"], "apocalypse_sky": ["earthquake", "thunder"], "waterfall": ["water_spring"], "paradise": ["water_spring", "waterfall", "birds"], "water_spring": ["waterfall", "birds"], "birds": ["water_spring"], "rain": ["thunder", "water_spring"], "flood": ["rain", "thunder"], "wind": ["rain", "thunder"]}
SFX_REL_GAIN = {"rain": 0.90, "water_spring": 0.90, "waterfall": 0.88, "birds": 0.85, "wind": 0.95, "hellfire": 0.95, "volcano": 1.00, "thunder": 1.00, "earthquake": 1.00, "flood": 0.92}

BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier war weapon satellite radar map bonfire campfire fireplace hearth candle candles match lighter sparkler firework fireworks pyrotechnic pyrotechnics celebration festival new year party concert stage spotlight laser disco cigarette cigar torch bbq grill kitchen stove macro close-up birthday romantic cozy toy miniature model countdown timer number numbers digits clock sdo nasa panel book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine industrial factory refinery pipeline wood logs twig charcoal coal camping camper tent door doors gate gates palace castle church cathedral interior room hall corridor alpine glacier frozen iceberg ski resort pine spruce christmas".split())
BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai-generated pad drone chord vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub shower tap faucet glass tram car traffic highway city indoor window windshield score soundtrack ost bgm binaural chime bell bells windchime gong harp cello string strings brass organ percussion drum beat bpm album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi jingle musical melodic harmonic oscillator firework fireworks sine square sawtooth hz khz tone beep frequency waveform calibration signal generator white pink brown".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")
SURAH_FB = {2: "البقرة", 7: "الأعراف", 11: "هود", 13: "الرعد", 14: "إبراهيم", 18: "الكهف", 21: "الأنبياء", 22: "الحج", 26: "الشعراء", 27: "النمل", 28: "القصص", 35: "فاطر", 36: "يس", 37: "الصافات", 39: "الزمر", 41: "فصلت", 44: "الدخان", 54: "القمر", 55: "الرحمن", 56: "الواقعة", 59: "الحشر", 67: "الملك", 69: "الحاقة", 70: "المعارج", 74: "المدثر", 76: "الإنسان", 77: "المرسلات", 78: "النبأ", 81: "التكوير", 82: "الانفطار", 84: "الانشقاق", 85: "البروج", 88: "الغاشية", 89: "الفجر", 99: "الزلزلة", 101: "القارعة", 104: "الهمزة"}


class _GeminiPoolClient:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-2.5-flash-lite"]
        self._safety = [{"category": c, "threshold": "BLOCK_ONLY_HIGH"} for c in ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH", "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _extract_json(self, txt: str):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (txt or "").strip(), flags=re.S | re.I).strip()
        try: return json.loads(cleaned)
        except Exception:
            for pat in (r"(\[[\s\S]*\])", r"(\{[\s\S]*\})"):
                if m := re.search(pat, cleaned):
                    try: return json.loads(m.group(1))
                    except Exception: pass
            return None

    def call_json(self, parts: list[dict], max_budget_sec: float = 35.0) -> dict | list | None:
        if not self.available(): return None
        t_start, tries, max_tries, last_err = time.time(), 0, min(max(8, len(self.keys) * 2), 18), ""
        while tries < max_tries and (time.time() - t_start) < max_budget_sec:
            now, key = time.time(), None
            for _ in range(len(self.keys)):
                k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
                if k not in self.dead and now >= self.cooldowns.get(k, 0.0): key = k; break
            if not key: break
            active_models = [m for m in self.models if m not in self.dead_models] or list(self.models)
            if not any(m not in self.dead_models for m in self.models): self.dead_models.clear()
            for m in active_models:
                if tries >= max_tries or (time.time() - t_start) >= max_budget_sec: break
                tries += 1
                try:
                    payload = {"contents": [{"role": "user", "parts": parts}], "safetySettings": self._safety, "generationConfig": {"responseMimeType": "application/json"}}
                    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"Content-Type": "application/json", "x-goog-api-key": key}, json=payload, timeout=(8, 22))
                    if r.status_code in (401, 403): self.dead.add(key); last_err = f"{m}:{r.status_code}"; break
                    if r.status_code == 404: self.dead_models.add(m); tries = max(0, tries - 1); last_err = f"{m}:404"; continue
                    if r.status_code == 400:
                        last_err = f"{m}:400:{r.text[:90]}"; payload.pop("generationConfig", None)
                        r2 = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"Content-Type": "application/json", "x-goog-api-key": key}, json=payload, timeout=(8, 20))
                        if r2.status_code == 200 and (parsed := self._extract_json((((r2.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", ""))) is not None:
                            return parsed
                        continue
                    if r.status_code == 429: self.cooldowns[key] = time.time() + 35.0; last_err = f"{m}:429"; break
                    if r.status_code == 200:
                        cand = (r.json().get("candidates") or [{}])[0]
                        txt = ((cand.get("content") or {}).get("parts") or [{}])[0].get("text", "")
                        if txt and (parsed := self._extract_json(txt)) is not None: return parsed
                        last_err = f"{m}:empty({cand.get('finishReason', '?')})"
                except Exception as exc:
                    last_err = f"{m}:{type(exc).__name__}"; continue
        if last_err: print(f"   ⚠️ [Gemini] تعذر الرد ({last_err})", flush=True)
        return None


def _run(cmd: list[str], timeout: int = 60):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)


def _dl_file(url: str, dest: Path, timeout: int = 25, min_bytes: int = 2500, max_bytes: int = 40_000_000) -> bool:
    try:
        t0, total = time.time(), 0
        r = requests.get(url, headers=UA_HEADER, timeout=(6, min(14, timeout)), stream=True)
        if r.status_code != 200: return False
        with open(dest, "wb") as f:
            for ch in r.iter_content(65536):
                if (time.time() - t0) > timeout: return False
                total += len(ch)
                if total > max_bytes: return False
                f.write(ch)
        return dest.exists() and dest.stat().st_size >= min_bytes
    except Exception: return False


def _norm_ar(text: str) -> str:
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "")
    return t.replace("ٱ", "ا").replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي").lower().strip()


def _ar_digits(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(65536), b""): h.update(c)
    return h.hexdigest()


def _entry_origin(entry: dict, tag: str) -> str:
    if telegram_bank is not None and hasattr(telegram_bank, "infer_entry_origin"):
        return telegram_bank.infer_entry_origin(entry, tag)
    return str(entry.get("origin") or ("manual" if entry.get("manual") else "stock"))


def _is_world_bank_tag(tg: str) -> bool:
    return bool(tg) and not str(tg).startswith(("fx_", "char_", "asma_", "nabawi_"))


def _tag_matches_polarity(tag_or_text: str, target_theme: str, ayah_text: str = "") -> bool:
    low = (tag_or_text or "").lower()
    if "moon_splitting" in low and (not ayah_text or "قمر" not in _norm_ar(ayah_text)): return False
    if target_theme in MERCY_THEMES and any(w in low for w in ("hellfire", "volcano", "earthquake", "chains", "zaqqum", "zamharir", "tar", "drowning", "yajuj", "qarun", "okhdood", "torment", "thunder", "tornado", "sandstorm", "tsunami", "blizzard", "crumbling", "cosmic_explosion")): return False
    if target_theme in TORMENT_THEMES and any(w in low for w in ("paradise", "oasis", "spring", "lotus", "enchanted", "garden", "calm_river", "waterfall", "birds", "hoopoe", "healing", "moon_splitting", "night_qadr", "zamharir")): return False
    if target_theme == "cosmos" and any(w in low for w in ("paradise", "lotus", "garden", "volcano", "hellfire", "chains", "zaqqum", "zamharir")): return False
    return True


def _themes_compatible(t1: str, t2: str) -> bool:
    if t1 == t2: return True
    if t1 in MERCY_THEMES: return t2 in MERCY_THEMES
    if t1 in TORMENT_THEMES: return t2 in TORMENT_THEMES
    if t1 in STORM_THEMES: return t2 in STORM_THEMES or t2 in ("earthquake", "apocalypse_sky")
    return t2 not in TORMENT_THEMES


def _split_src_ap(clip_src: str) -> tuple[str, str]:
    s = str(clip_src or "")
    if "|ap=" in s:
        base, ap_val = s.rsplit("|ap=", 1)
        return base, ap_val.strip().lower()
    return s, ""


def _resolve_clip_sfx(clip_src: str, planned_ap: str, eff_theme: str) -> str:
    if eff_theme == "cosmos": return "none"
    clean_src, bank_ap = _split_src_ap(clip_src)
    src_low = clean_src.lower()
    if any(k in src_low for k in SILENT_CLIP_KEYWORDS) and not any(k in src_low for k in ("explosion", "thunder", "volcano", "hellfire", "earthquake")):
        return "none"

    if bank_ap and bank_ap in AYAH_SCENE_PROFILES and _themes_compatible(eff_theme, bank_ap):
        return bank_ap
    if bank_ap == "none" and eff_theme in ("cosmos", "stories"):
        return "none"

    if eff_theme == "stories":
        if any(k in src_low for k in ("flood", "sea_parting", "drowning", "ark", "ocean", "whale")): return "flood"
        if any(k in src_low for k in ("spring", "oasis", "river", "healing_spring")): return "water_spring"
        if any(k in src_low for k in ("fire", "hellfire", "okhdood")): return "hellfire"
        if any(k in src_low for k in ("earthquake", "qarun", "swallowed_earth", "crumbling")): return "earthquake"
        if any(k in src_low for k in ("wind", "sandstorm", "yajuj")): return "wind"
        if any(k in src_low for k in ("birds", "hoopoe")): return "birds"
        return planned_ap if planned_ap in AYAH_SCENE_PROFILES else "none"

    if eff_theme in TORMENT_THEMES:
        if "volcano" in src_low: return "volcano"
        if any(k in src_low for k in ("hellfire", "zaqqum", "okhdood", "chains_abyss", "faces_tar", "sparks_smoke")): return "hellfire"
        if any(k in src_low for k in ("earthquake", "crumbling", "swallowed_earth", "cosmic_explosion", "stars_planets_collision", "solar_flare", "kingdom_ruins", "lut_upside")): return "earthquake"
        if "thunder" in src_low or "saiqah" in src_low: return "thunder"
        return planned_ap if (planned_ap in TORMENT_THEMES or planned_ap in ("thunder", "wind")) else AYAH_SCENE_PROFILES[eff_theme]["default_sfx"]

    if eff_theme in MERCY_THEMES:
        if "waterfall" in src_low: return "waterfall"
        if "birds" in src_low or "hoopoe" in src_low: return "birds"
        if any(k in src_low for k in ("spring", "oasis", "river", "lake", "lotus", "paradise", "enchanted_forest", "garden")): return "water_spring"
        return planned_ap if planned_ap in ("water_spring", "waterfall", "birds", "rain") else AYAH_SCENE_PROFILES[eff_theme]["default_sfx"]

    if eff_theme in STORM_THEMES:
        if "rain" in src_low and "thunder" not in src_low: return "rain"
        if "thunder" in src_low or "lightning" in src_low or "saiqah" in src_low: return "thunder"
        if any(k in src_low for k in ("flood", "tsunami", "ocean", "drowning", "ark", "sea_parting")): return "flood"
        if any(k in src_low for k in ("tornado", "sandstorm", "blizzard", "hud_wind")): return "wind"
        return planned_ap if planned_ap in ("rain", "thunder", "flood", "wind") else AYAH_SCENE_PROFILES[eff_theme]["default_sfx"]

    return planned_ap if planned_ap in AYAH_SCENE_PROFILES else AYAH_SCENE_PROFILES.get(eff_theme, {}).get("default_sfx", "none")


def _load_daily_state() -> dict:
    if DAILY_STATE_FILE.exists():
        try:
            d = json.loads(DAILY_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {"reciter_idx": d.get("reciter_idx", 0), "used_passages": d.get("used_passages", []), "used_passages_hawqala": d.get("used_passages_hawqala", []), "used_fids": d.get("used_fids", []), "used_hashes": d.get("used_hashes", []), "history": d.get("history", [])}
        except Exception: pass
    return {"reciter_idx": 0, "used_passages": [], "used_passages_hawqala": [], "used_fids": [], "used_hashes": [], "history": []}


def _save_daily_state(state: dict):
    DAILY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["used_fids"] = list(dict.fromkeys(state.get("used_fids", [])))[-36:]
    state["used_hashes"] = list(dict.fromkeys(state.get("used_hashes", [])))[-48:]
    DAILY_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=12)
    return max(0.3, float((r.stdout or "").strip() or 5.0))


def _measure_audio_stats(path: Path, af: str = "anull", max_sec: int = 90) -> tuple[float, float]:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-t", str(max_sec), "-af", f"{af},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
        m1, m2 = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or ""), re.search(r"max_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return (float(m1.group(1)) if m1 else -99.0, float(m2.group(1)) if m2 else -99.0)
    except Exception: return -99.0, -99.0


def _measure_band_db(path: Path, af: str, max_sec: int = 30) -> float:
    return _measure_audio_stats(path, af, max_sec)[0]


def _passes_spectral_audit(path: Path) -> bool:
    mean_db, max_db = _measure_audio_stats(path, "anull", 15)
    mid_db = _measure_band_db(path, "highpass=f=220,lowpass=f=2600", 15)
    return mean_db > -50.0 and max_db < -0.15 and mid_db > -44.0 and (max_db - mean_db) >= 4.2


def _local_halal_audio_audit(path: Path, sfx_profile: str) -> bool:
    low_db, mid_db, high_db = _measure_band_db(path, "lowpass=f=320"), _measure_band_db(path, "highpass=f=220,lowpass=f=2600"), _measure_band_db(path, "highpass=f=2800")
    if max(low_db, mid_db, high_db) < -50.0 or mid_db < -40.0: return False
    if sfx_profile in ("volcano", "earthquake", "thunder", "apocalypse_sky"): return low_db > -38.0 and (mid_db > -42.0 or low_db >= mid_db - 6.0)
    if sfx_profile == "hellfire": return low_db > -42.0 and mid_db > -40.0 and high_db > -52.0
    if sfx_profile in ("rain", "water_spring", "waterfall", "flood", "wind"): return mid_db > -40.0 and high_db > -54.0
    return True


def _clean_html(txt: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(txt or ""))).strip()


def _fetch_tafsir_surah(slug: str, surah: int) -> dict[int, str]:
    if (slug, surah) in _TAFSIR_CACHE: return _TAFSIR_CACHE[(slug, surah)]
    out: dict[int, str] = {}
    for base in ("https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir", "https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir"):
        try:
            r = requests.get(f"{base}/{slug}/{surah}.json", headers=UA_HEADER, timeout=15)
            if r.status_code == 200:
                for it in (r.json().get("ayahs") or []):
                    if isinstance(it, dict) and it.get("ayah") and it.get("text"): out[int(it["ayah"])] = _clean_html(str(it["text"]))
                if out: break
        except Exception: continue
    _TAFSIR_CACHE[(slug, surah)] = out; return out


def _fetch_salafi_tafsir(surah: int, ayah: int) -> str:
    parts = []
    if sd := _fetch_tafsir_surah("ar-tafseer-al-saddi", surah).get(ayah, ""): parts.append(f"[السعدي]: {sd[:520]}")
    if ik := _fetch_tafsir_surah("ar-tafsir-ibn-kathir", surah).get(ayah, ""): parts.append(f"[ابن كثير]: {ik[:620]}")
    if not parts and (bg := _fetch_tafsir_surah("ar-tafsir-al-baghawi", surah).get(ayah, "")): parts.append(f"[البغوي]: {bg[:550]}")
    if not parts:
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar", timeout=10)
            if r.status_code == 200 and (t := (r.json().get("data") or {}).get("text")): parts.append(f"[الميسر]: {_clean_html(t)[:420]}")
        except Exception: pass
    return " | ".join(parts)


def _is_theme_matched_metadata(blob: str, theme: str, extra_forb: set[str] | None = None, strict_req: bool = True) -> bool:
    low = (blob or "").lower()
    if _repo_is_safe_tag and blob:
        try:
            if not _repo_is_safe_tag(blob): return False
        except Exception: pass
    prof = AYAH_SCENE_PROFILES.get(theme) or AYAH_SCENE_PROFILES["stories"]
    for w in BAD_STOCK_WORDS | prof.get("forbidden_tags", set()) | (extra_forb or set()):
        if re.search(rf"\b{re.escape(w)}\b", low): return False
    req = prof.get("required_tags", set())
    return not (strict_req and req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rt in low for rt in req))


def _extract_4_frames(video_path: Path, ss: float, grab_dur: float, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True); frames = []
    for i, frac in enumerate((0.12, 0.36, 0.62, 0.86)):
        fp = out_dir / f"f_{i:02d}.jpg"
        try:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(0.0, ss + grab_dur * frac):.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", "scale=480:854:force_original_aspect_ratio=increase,crop=480:854", "-q:v", "3", str(fp)], 10)
            if fp.exists() and fp.stat().st_size > 1200: frames.append(fp)
        except Exception: continue
    return frames


def _frames_have_human(frames: list[Path]) -> bool:
    try:
        import cv2
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in frames:
            if (img := cv2.imread(str(p))) is None: continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0: return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.72 for x in w): return True
    except Exception: pass
    return False


def _frames_have_text(frames: list[Path]) -> bool:
    if not shutil.which("tesseract") or not frames: return False
    try:
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(frames[:3]):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
            aligned = []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12: continue
                try: conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception: continue
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if len(c) < 2 or h_px < 12 or w_px < 8 or all(ch in STROKE_NOISE_CHARS for ch in c): continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES): return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c): aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2: return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1: return True
    except Exception: pass
    return False


def _frames_pass_motion(frames: list[Path], is_wrath: bool) -> bool:
    if len(frames) < 2: return False
    try:
        import numpy as np
        from PIL import Image
        arrs = [np.asarray(Image.open(p).convert("L").resize((96, 160)), dtype=np.float32) for p in frames]
        if (sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / (len(arrs) - 1)) < 0.9: return False
        avg_b, avg_std = sum(float(np.mean(a)) for a in arrs) / len(arrs), sum(float(np.std(a)) for a in arrs) / len(arrs)
        return not (avg_b < 16.0 or avg_std < 9.0 or (is_wrath and avg_b > 190.0))
    except Exception: return True


def _gemini_vision_check(frames: list[Path], target_desc: str, allow_torment: bool, gemini: _GeminiPoolClient | None, strict_literal: bool = True, theme: str = "", require_gemini: bool = True) -> bool:
    if not gemini or not gemini.available() or not frames: return not require_gemini
    try:
        from PIL import Image
        grid = Image.new("RGB", (540, 960), (0, 0, 0))
        for i, p in enumerate(frames[:4]):
            with Image.open(p) as im: grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
        buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)
        h_rule = "Torment/wicked disbelievers ONLY allowed (with awrah covered); REJECT prophets, angels, winged beings, or calm modern people." if allow_torment else "has_humans_or_faces MUST be true if ANY human, face, hand, angel, winged figure, or statue appears."
        m_rule = "true ONLY if it literally depicts the exact physical scene requested with zero contradiction." if strict_literal else "true if the natural scenery faithfully matches the requested mood."
        banned = "fireworks, pyrotechnics, party sparklers, stage spotlights, disco light beams, ornate palace/mosque doors, bright white washed-out rooms/interiors, architectural columns, glass reflections, sunny alpine snow lakes with green pine trees, campfires, wood logs, BBQ grills, fireplaces, candles, modern buildings, city lights, cars, solar panels, wind turbines, pitch-black solid frames."
        res = gemini.call_json([
            {"text": f"Strict Salafi Sharia & Visual QA.\nScene target ({theme}): {target_desc[:360]}\n1. has_books_or_writing: true if ANY book, notebook, paper, scroll, text, numbers, logo.\n2. has_humans_or_faces: {h_rule}\n3. is_unfitting_or_dark: true if ANY of these appear: {banned}\n4. matches_scene: {m_rule}\nJSON: {{\"has_books_or_writing\": false, \"has_humans_or_faces\": false, \"is_unfitting_or_dark\": false, \"matches_scene\": true, \"reason\": \"short\"}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ], max_budget_sec=25.0)
        if not isinstance(res, dict): return not require_gemini
        if res.get("has_books_or_writing") or res.get("is_unfitting_or_dark") or res.get("has_humans_or_faces") or (res.get("matches_scene") is False):
            print(f"   👁️🚫 رُفضت بصرياً: {res.get('reason', res)}", flush=True); return False
        return True
    except Exception: return not require_gemini


def _prescreen_thumbs(candidates: list[dict], stock_brief: str, gemini: _GeminiPoolClient | None) -> list[dict]:
    if not candidates or not gemini or not gemini.available(): return candidates
    batch = [c for c in candidates if c.get("thumb")][:8]
    if len(batch) < 2: return candidates
    def _dl_t(it: dict):
        try:
            r = requests.get(it["thumb"], headers=UA_HEADER, timeout=7)
            return (it, r.content) if (r.status_code == 200 and len(r.content) > 1500) else (it, None)
        except Exception: return it, None
    with ThreadPoolExecutor(max_workers=6) as ex:
        valid = [(it, raw) for it, raw in ex.map(_dl_t, batch) if raw]
    if len(valid) < 2: return candidates
    try:
        from PIL import Image, ImageDraw, ImageFont
        cols = 3 if len(valid) >= 3 else 2
        sheet = Image.new("RGB", (cols * 240, math.ceil(len(valid) / cols) * 240), (15, 15, 15)); draw = ImageDraw.Draw(sheet)
        try: font = ImageFont.load_default(size=26)
        except Exception: font = ImageFont.load_default()
        for idx, (_, raw_b) in enumerate(valid):
            with Image.open(io.BytesIO(raw_b)) as im:
                rgb = im.convert("RGB"); rgb.thumbnail((240, 240), Image.Resampling.BILINEAR)
                x0, y0 = (idx % cols) * 240, (idx // cols) * 240
                sheet.paste(rgb, (x0 + (240 - rgb.width) // 2, y0 + (240 - rgb.height) // 2))
                draw.rectangle([x0 + 5, y0 + 5, x0 + 38, y0 + 36], fill=(0, 0, 0)); draw.text((x0 + 13, y0 + 7), str(idx + 1), fill=(255, 220, 90), font=font)
        buf = io.BytesIO(); sheet.save(buf, "JPEG", quality=76)
        res = gemini.call_json([
            {"text": f"Pre-screen {len(valid)} numbered stock thumbnails for: ({stock_brief}). STRICTLY REJECT fireworks/pyrotechnics, stage doors/spotlights, bright white rooms, alpine snow lakes, campfires/BBQ, people/text/cities. Keep ONLY fitting natural numbers. JSON: {{\"approved\": [1, 3]}}"},
            {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}},
        ], max_budget_sec=22.0)
        if isinstance(res, dict) and isinstance(res.get("approved"), list):
            kept = [valid[int(x) - 1][0] for x in res["approved"] if str(x).isdigit() and 1 <= int(x) <= len(valid)]
            print(f"   ⚡ [فرز الصور] قُبل {len(kept)} من {len(valid)} قبل التحميل.", flush=True)
            return kept + [c for c in candidates if not c.get("thumb")]
    except Exception: pass
    return candidates


def _gemini_audio_pure(audio_path: Path, sfx_profile: str, visual_brief: str, gemini: _GeminiPoolClient | None) -> tuple[bool, bool]:
    if not gemini or not gemini.available() or sfx_profile not in AYAH_SCENE_PROFILES: return False, False
    prof, tmp_mp3 = AYAH_SCENE_PROFILES[sfx_profile], audio_path.with_suffix(".gchk.mp3")
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], 20)
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000: return False, True
        res = gemini.call_json([
            {"text": f"Audit this audio strictly as a clean outdoor nature field recording for '{sfx_profile}' ({visual_brief[:120]}).\nRULES: has_music=true if music/instrument/singing/chime/bell/drum; has_speech=true if voice/speech; is_artificial_or_ai=true if synth/sine-wave/test-tone/AI/noise-gen/harsh clipping/studio; has_traffic_or_indoor=true if cars/city/tap/sink/indoor; matches_scene=true ONLY if clean real outdoor nature matching '{sfx_profile}'.\nJSON: {{\"has_music\": true, \"has_speech\": false, \"is_artificial_or_ai\": true, \"has_traffic_or_indoor\": false, \"has_birds\": false, \"has_water\": false, \"has_fire\": false, \"matches_scene\": false, \"heard\": \"short\"}}"},
            {"inlineData": {"mimeType": "audio/mpeg", "data": base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")}},
        ], max_budget_sec=14.0)
        if not isinstance(res, dict): print(f"   ⚠️🎵 تعذر فحص الصوت عبر Gemini ({sfx_profile})", flush=True); return False, False
        if res.get("has_music") is not False or res.get("has_speech") is not False or res.get("is_artificial_or_ai") is not False or res.get("has_traffic_or_indoor") is not False or res.get("matches_scene") is not True:
            print(f"   🚫🎵 رُفض صوت ({sfx_profile}): {res.get('heard', res)}", flush=True); return False, True
        if (not prof["allow_birds"] and res.get("has_birds") is not False) or (not prof["allow_water"] and res.get("has_water") is not False) or (not prof["allow_fire"] and res.get("has_fire") is not False):
            print(f"   🚫🔊 رُفض صوت متداخل ({sfx_profile}): {res.get('heard', '')}", flush=True); return False, True
        print(f"   ✅🔊 صوت طبيعي نقي ({sfx_profile}): {res.get('heard', '')}", flush=True); return True, True
    except Exception: return False, False
    finally: tmp_mp3.unlink(missing_ok=True)


def _fetch_surah_info(surah: int) -> tuple[str, int]:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah}", timeout=15)
        if r.status_code == 200 and r.json().get("code") == 200:
            d = r.json()["data"]; nm = SURAH_FB.get(surah) or str(d.get("name") or "").replace("سُورَةُ ", "").strip() or str(surah)
            return f"سُورَةُ {nm}", int(d.get("numberOfAyahs") or 286)
    except Exception: pass
    return f"سُورَةُ {SURAH_FB.get(surah, surah)}", 286


def _fetch_ayah_text(surah: int, ayah: int) -> str:
    for url in (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple-enhanced", f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-simple"):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (txt := str(r.json()["data"]["text"]).strip()): return txt
        except Exception: pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/imlaei?verse_key={surah}:{ayah}", timeout=15)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses and verses[0].get("text_imlaei"): return verses[0]["text_imlaei"].strip()
    raise RuntimeError(f"تعذر جلب النص القرآني للآية {surah}:{ayah}")


def _dl_istiadha_audio(rec_k: str, rec_cfg: dict, out_mp3: Path, gemini: _GeminiPoolClient | None) -> bool:
    urls = [f"https://everyayah.com/data/{f}/audhubillah.mp3" for f in rec_cfg.get("folders", [])]
    if rec_k == "abdulbasit": urls.append("https://everyayah.com/data/AbdulSamad_64kbps_QuranExplorer.Com/audhubillah.mp3")
    if aq := rec_cfg.get("alquran_cloud"): urls.append(f"https://cdn.islamic.network/quran/audio/128/{aq}/0.mp3")
    for u in urls:
        if _dl_file(u, out_mp3, 18, 4000, 1_500_000):
            try:
                if 1.0 <= _get_dur(out_mp3) <= 9.0: return True
            except Exception: pass
            out_mp3.unlink(missing_ok=True)
    m_url = rec_cfg.get("mp3quran_001")
    if m_url and gemini and gemini.available():
        tmp_full, tmp_seg = out_mp3.with_suffix(".001part.mp3"), out_mp3.with_suffix(".001seg.mp3")
        try:
            r = requests.get(m_url, headers=UA_HEADER | {"Range": "bytes=0-320000"}, timeout=15)
            if r.status_code in (200, 206) and len(r.content) > 25000:
                tmp_full.write_bytes(r.content)
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_full), "-t", "12", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_seg)], 20)
                if tmp_seg.exists() and tmp_seg.stat().st_size > 4000:
                    res = gemini.call_json([
                        {"text": "Listen to the start of this Quran recitation. Does the reciter say Istiadha ('A'udhu billahi minash-shaytanir-rajim') BEFORE Basmalah? If YES, return start_sec and end_sec BEFORE Bismillah starts. JSON: {\"has_istiadha\": false, \"start_sec\": 0.0, \"end_sec\": 0.0}"},
                        {"inlineData": {"mimeType": "audio/mpeg", "data": base64.b64encode(tmp_seg.read_bytes()).decode("ascii")}},
                    ], max_budget_sec=20.0)
                    if isinstance(res, dict) and res.get("has_istiadha") is True:
                        st_s, en_s = max(0.0, float(res.get("start_sec") or 0.0)), float(res.get("end_sec") or 0.0)
                        if 1.4 <= (en_s - st_s) <= 7.0:
                            _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{st_s:.2f}", "-t", f"{en_s - st_s:.2f}", "-i", str(tmp_full), "-c:a", "libmp3lame", "-b:a", "128k", str(out_mp3)], 20)
                            if out_mp3.exists() and out_mp3.stat().st_size > 4000:
                                print(f"   🎙️✅ استُخرجت الاستعاذة الأصلية ({en_s - st_s:.1f}ث)", flush=True); return True
        except Exception: pass
        finally: tmp_full.unlink(missing_ok=True); tmp_seg.unlink(missing_ok=True)
    return False


def _trim_istiadha_only(wav_path: Path):
    try:
        if _get_dur(wav_path) <= 4.6: return
        r = subprocess.run(["ffmpeg", "-i", str(wav_path), "-af", "silencedetect=noise=-36dB:d=0.22", "-f", "null", "-"], capture_output=True, text=True, timeout=15)
        for m in re.finditer(r"silence_start:\s*([\d.]+)", r.stderr or ""):
            st = float(m.group(1))
            if 2.0 <= st <= 4.5:
                cut_p = wav_path.with_suffix(".cut.wav")
                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path), "-t", f"{st + 0.08:.3f}", str(cut_p)], 20)
                if cut_p.exists() and cut_p.stat().st_size > 15000: wav_path.unlink(missing_ok=True); cut_p.rename(wav_path)
                break
    except Exception: pass


def _dl_ayah_audio(surah: int, ayah: int, rec_cfg: dict, out_mp3: Path) -> bool:
    for folder in rec_cfg.get("folders", []):
        if _dl_file(f"https://everyayah.com/data/{folder}/{surah:03d}{ayah:03d}.mp3", out_mp3, 22): return True
    if q_id := rec_cfg.get("quran_com_id"):
        try:
            r = requests.get(f"https://api.quran.com/api/v4/recitations/{q_id}/by_ayah/{surah}:{ayah}", timeout=15)
            files = (r.json().get("audio_files") or []) if r.status_code == 200 else []
            if files and _dl_file(files[0]["url"] if files[0]["url"].startswith("http") else "https://verses.quran.com/" + files[0]["url"].lstrip("/"), out_mp3, 22): return True
        except Exception: pass
    if aq := rec_cfg.get("alquran_cloud"):
        try:
            r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/{aq}", timeout=15)
            if r.status_code == 200 and r.json().get("code") == 200 and (u := (r.json().get("data") or {}).get("audio")) and _dl_file(u, out_mp3, 22): return True
        except Exception: pass
    return False


def _render_pango(text: str, font_desc: str, wrap_w: int, max_w: int, out_png: Path, margin: int = 24) -> bool:
    from PIL import Image
    if not shutil.which("pango-view"): return False
    _run(["pango-view", "--no-display", "--background=transparent", "--foreground=#FFFFFF", f"--font={font_desc}", "--align=center", f"--width={wrap_w}", f"--margin={margin}", f"--text={text}", f"--output={out_png}"], 18)
    if not out_png.exists() or out_png.stat().st_size < 150: return False
    im = Image.open(out_png).convert("RGBA")
    if bbox := im.getbbox(): im = im.crop(bbox)
    if im.width > max_w: im = im.resize((max_w, max(1, int(im.height * (max_w / float(im.width))))), Image.Resampling.LANCZOS)
    if im.height > 440: im = im.resize((max(1, int(im.width * (440.0 / float(im.height)))), 440), Image.Resampling.LANCZOS)
    im.save(out_png, "PNG"); return True


def _build_logo_png(brand_mode: str, out_png: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter
        mask_p = out_png.with_suffix(".mask.png")
        if not _render_pango(CHANNEL_NAME_AR if brand_mode == "malak" else HAWQALA_TEXT_AR, f"Amiri Bold {22 if brand_mode == 'malak' else 19}", 360, 260 if brand_mode == "malak" else 340, mask_p, 18): return False
        m = Image.open(mask_p).convert("RGBA"); tw, th = m.size; icon_sz, pad = 26, 10; w, h = tw + icon_sz + pad * 3, max(th, icon_sz) + pad * 2
        am = Image.new("L", (w, h), 0); am.paste(m.split()[3], (pad, (h - th) // 2))
        ia = Image.new("L", (w, h), 0); sd = ImageDraw.Draw(ia); cx, cy = w - pad - icon_sz // 2, h // 2
        if brand_mode == "malak":
            r = icon_sz * 0.34; rr = r * 1.414
            sd.polygon([(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)], outline=255, width=2)
            sd.polygon([(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy)], outline=255, width=2); sd.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=255)
        else:
            rad = icon_sz // 2 - 1; sd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=255); sd.ellipse((cx + 2, cy - rad - 1, cx + rad + 6, cy + rad + 1), fill=90)
        comb = Image.fromarray(np.maximum(np.asarray(am), np.asarray(ia)), mode="L")
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0)); sh.putalpha(comb.filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.88)))
        ga = np.zeros((h, w, 4), dtype=np.uint8); yg = np.linspace(0.0, 1.0, h)[:, None]
        ga[:, :, 0], ga[:, :, 1], ga[:, :, 2], ga[:, :, 3] = 255, (240 - 42 * yg).astype(np.uint8), (175 - 88 * yg).astype(np.uint8), (np.asarray(comb, dtype=np.float32) * 0.92).astype(np.uint8)
        badge = Image.new("RGBA", (w, h), (0, 0, 0, 0)); badge.paste(sh, (1, 2)); badge = Image.alpha_composite(badge, Image.fromarray(ga, "RGBA"))
        canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); canvas.paste(badge, (24, 28), badge); canvas.save(out_png, "PNG"); mask_p.unlink(missing_ok=True)
        return out_png.exists()
    except Exception: return False


def _render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    from PIL import Image, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(f"{surah_name} • تلاوة خاشعة", "Amiri Bold 21", 580, 620, mp, 22): return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, 112
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    r, g, b, a = m.split(); canvas.paste(Image.merge("RGBA", (r.point(lambda _: 255), g.point(lambda _: 225), b.point(lambda _: 135), a.point(lambda p: int(p * 0.94)))), (tx, ty), m)
    canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _split_ayah_cards(raw_text: str, ayah_num: int, st: float, en: float, is_istiadha: bool = False) -> list[dict]:
    if is_istiadha: return [{"text": raw_text, "start": st, "end": en}]
    ar = _ar_digits(ayah_num)
    if len(raw_text) <= 155: return [{"text": f"﴿ {raw_text} ﴾ ({ar})", "start": st, "end": en}]
    words = raw_text.split(); pc = max(1, math.ceil(len(words) / (2 if len(raw_text) <= 290 else 3)))
    chunks = [" ".join(words[i:i + pc]) for i in range(0, len(words), pc)]
    tc, td, out, cur = max(1, sum(len(c) for c in chunks)), max(0.5, en - st), [], st
    for i, ch in enumerate(chunks):
        cd = td * (len(ch) / tc) if i < len(chunks) - 1 else max(0.2, en - cur)
        out.append({"text": f"﴿ {ch}" if i == 0 else (f"{ch} ﴾ ({ar})" if i == len(chunks) - 1 else ch), "start": cur, "end": min(en, cur + cd)}); cur += cd
    return out


def _render_sub_png(text: str, out_png: Path) -> bool:
    from PIL import Image, ImageDraw, ImageFilter
    mp = out_png.with_suffix(".mask.png")
    if not _render_pango(text, f"Amiri Bold {29 if len(text) <= 75 else (26 if len(text) <= 130 else 23)}", 540, 600, mp, 28): return False
    m = Image.open(mp).convert("RGBA"); canvas = Image.new("RGBA", (720, 1280), (0, 0, 0, 0)); tx, ty = (720 - m.width) // 2, max(230, 1280 - m.height - 285)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle((max(26, tx - 26), ty - 18, min(694, tx + m.width + 26), ty + m.height + 18), radius=22, fill=(0, 0, 0, 162), outline=(255, 215, 110, 105), width=2)
    gl = Image.new("RGBA", m.size, (0, 0, 0, 0)); gl.putalpha(m.split()[3].filter(ImageFilter.GaussianBlur(4)).point(lambda p: int(p * 0.85))); canvas.paste(gl, (tx, ty + 2), gl)
    canvas.paste(m, (tx, ty), m); canvas.save(out_png, "PNG"); mp.unlink(missing_ok=True); return True


def _classify_theme(txt: str, default_theme: str = "hellfire") -> str:
    norm = _norm_ar(txt)
    if "لا يسال حميم" in norm or "حميم حميما" in norm: return "apocalypse_sky" if default_theme not in TORMENT_THEMES else default_theme
    if "السماء كالمهل" in norm or "ورده كالدهان" in norm or "تذهل كل مرضعه" in norm: return "apocalypse_sky"
    if any(w in norm for w in ("كراما كاتبين", "لحافظين", "يعلمون ما تفعلون", "ويل لكل همزه", "اوتيته علي علم")): return "cosmos"
    if "موصده" in norm or "الحطمه" in norm: return "hellfire"
    scores = {th: sc for th, cfg in AYAH_SCENE_PROFILES.items() if (sc := sum(3 if len(_norm_ar(t)) >= 4 else 1 for t in cfg["triggers"] if _norm_ar(t) in norm)) > 0}
    return max(scores.items(), key=lambda kv: kv[1])[0] if scores else (default_theme if default_theme in AYAH_SCENE_PROFILES else "hellfire")


def _extract_hints(raw_text: str) -> str:
    norm = _norm_ar(raw_text)
    if "لا يسال حميم" in norm or "حميم حميما" in norm: norm = norm.replace("حميم", "")
    return " | ".join([desc for keys, desc in QURAN_LEXICON if any(_norm_ar(k) in norm for k in keys)][:3])


def _choose_reciter(passage: dict, previews: list[str], gemini: _GeminiPoolClient | None, fallback: str) -> str:
    if not gemini or not gemini.available():
        cat = passage.get("category", "hellfire")
        return "dussary" if cat in ("hellfire", "earthquake", "thunder", "cosmos", "apocalypse_sky", "volcano") else (random.choice(["abdulbasit", "sudais"]) if cat == "paradise" else "qatami")
    rec_desc = "\n".join(f"- {k}: {v['name_ar']} ({v['voice_style']})" for k, v in RECITERS.items() if k != "muaiqly")
    res = gemini.call_json([{"text": f"اختر أنسب قارئ لهذه الآيات (سورة {SURAH_FB.get(passage['surah'], passage['surah'])}):\n{rec_desc}\n\n" + "\n".join(previews[:4]) + '\nJSON: {"reciter": "dussary|abdulbasit|sudais|qatami", "reason": "مختصر"}'}], max_budget_sec=20.0)
    if isinstance(res, dict) and res.get("reciter") in RECITERS and res["reciter"] != "muaiqly":
        print(f"   🤖 [Gemini التوقيت والأداء] اختار {res['reciter']}", flush=True); return res["reciter"]
    return fallback if fallback != "muaiqly" else "dussary"


def _is_sharia_safe_prompt(prompt_en: str, allow_torment: bool) -> bool:
    cleaned = re.sub(r"\b(no|zero|without|never)\s+[a-zA-Z0-9_\-\s]{2,28}", "", (prompt_en or "").lower())
    if any(b in cleaned for b in ("allah", "god face", "angel", "wings", "gabriel", "prophet", "messenger", "muhammad", "companion", "musa face", "ibrahim face", "isa face", "bikini", "nude", "book", "notebook", "diary", "firework", "palace door")): return False
    return allow_torment or not any(hw in cleaned for hw in ("naked", "sexy", "girlfriend", "boyfriend"))


def _fallback_salafi_draw_scene(surah: int, ayah: int, theme: str, hint: str, raw_text: str) -> dict | None:
    if theme == "hellfire":
        return {"tag": f"islamic_hell_s{surah}_a{ayah}", "scope": "islamic", "keywords_ar": "جهنم عذاب سلاسل نار حميم زقوم", "prompt_en": f"Photorealistic IMAX 9:16 terrifying vision of Islamic Jahannam torment for ayah {surah}:{ayah}: charred terrified disbelievers with awrah fully covered in boiling black tar garments bound in glowing red-hot 70-cubit iron chains inside an abyss of surging crimson-black flames, towering molten volcanic cliffs, palace-sized flying sparks, suffocating black Yahmum smoke. {hint[:160]}", "motion_prompt_en": "Slow terrifying cinematic push into roaring crimson flames, flying palace-sized embers, glowing molten lava rivers and trembling red-hot chains", "allow_disbelievers_torment": True, "is_wrath": True}
    if theme == "volcano":
        return {"tag": f"islamic_volc_s{surah}_a{ayah}", "scope": "islamic", "keywords_ar": "حمم بركانية جهنم شواظ", "prompt_en": "Photorealistic IMAX 9:16 colossal erupting volcanic abyss with surging rivers of glowing crimson molten magma, towering obsidian cliffs cracking with red heat, dense dark volcanic ash clouds illuminated from below by intense fire", "motion_prompt_en": "Violent surging magma flow, glowing lava fountains erupting upward, drifting glowing embers and rolling ash clouds", "allow_disbelievers_torment": False, "is_wrath": True}
    if theme == "apocalypse_sky":
        return {"tag": f"islamic_apoc_s{surah}_a{ayah}", "scope": "islamic", "keywords_ar": "السماء كالمهل قيامة تصدع", "prompt_en": f"Photorealistic IMAX 9:16 apocalyptic Judgment Day sky melting like glowing crimson molten copper and dark storm clouds with cosmic meteors tearing across a fractured horizon over dark desert mountains (no fireworks, no doors). {hint[:140]}", "motion_prompt_en": "Dramatic molten crimson sky churning violently with streaking blazing meteors and trembling rocky horizon", "allow_disbelievers_torment": False, "is_wrath": True}
    if theme == "earthquake":
        return {"tag": f"islamic_quake_s{surah}_a{ayah}", "scope": "islamic", "keywords_ar": "زلزال دك الجبال تشقق الأرض", "prompt_en": "Photorealistic IMAX 9:16 catastrophic earthquake splitting barren desert earth into deep dark chasms while massive rugged mountains shatter into swirling dust and falling boulders under a dark storm sky", "motion_prompt_en": "Violent ground tremor, massive rocks crumbling downward, billowing dust plumes rising from deep cracking chasms", "allow_disbelievers_torment": False, "is_wrath": True}
    if theme == "stories":
        return {"tag": f"islamic_story_s{surah}_a{ayah}", "scope": "islamic", "keywords_ar": "قصص القرآن صحراء جبال عصور قديمة", "prompt_en": f"Photorealistic IMAX 9:16 solemn ancient barren desert canyon cliffs under dramatic twilight storm clouds with wind-swept sand (zero people, zero buildings, zero books). {hint[:140]}", "motion_prompt_en": "Slow majestic aerial drift over ancient desert canyon cliffs and shifting sand dunes under dramatic clouds", "allow_disbelievers_torment": False, "is_wrath": False}
    return None


def _register_gemini_item(item: dict):
    data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list): data = d
        except Exception: pass
    if all(it.get("tag") != item["tag"] for it in data["items"]):
        data["items"].append(item); GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if bank_manifest is not None:
            try: bank_manifest.build_manifest()
            except Exception: pass


def _meta_audio_ok(blob: str, prof: dict) -> bool:
    low = (blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("sfx_forbidden", set())): return False
    req = prof.get("sfx_required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _fetch_sfx_sample(sfx_profile: str, visual_brief: str, work_dir: Path, cache: dict[str, Path | None], gemini: _GeminiPoolClient | None, _visited: set[str] | None = None) -> Path | None:
    if not sfx_profile or sfx_profile == "none" or sfx_profile not in AYAH_SCENE_PROFILES: return None
    if sfx_profile in cache and cache[sfx_profile] is not None and cache[sfx_profile].exists(): return cache[sfx_profile]
    visited = set(_visited or set()) | {sfx_profile}
    prof = AYAH_SCENE_PROFILES[sfx_profile]; paf = prof.get("sfx_post_af", "anull")
    sfx_t0, checked, gem_checks, local_backup = time.time(), 0, 0, None
    norm_af = f"silenceremove=start_periods=1:start_silence=0.05:start_threshold=-36dB,areverse,silenceremove=start_periods=1:start_silence=0.10:start_threshold=-38dB,areverse,{paf},aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-18:TP=-2.5:LRA=9"
    print(f"   🔊 جاري البحث عن صوت طبيعي نقي ({sfx_profile})...", flush=True)

    if (fs := (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()) and prof.get("sfx_queries"):
        for q in prof["sfx_queries"]:
            if checked >= 6 or (time.time() - sfx_t0) > 40: break
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": "duration:[4 TO 180]", "sort": "downloads_desc", "fields": "id,name,previews,tags,description", "page_size": 30, "token": fs}, timeout=12)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if checked >= 6 or (time.time() - sfx_t0) > 40: break
                    if _meta_audio_ok(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof) and (pv := (s.get("previews") or {}).get("preview-hq-mp3", "")):
                        checked += 1; rm, cw = work_dir / f"fs_{sfx_profile}_{s['id']}.mp3", work_dir / f"sfx_{sfx_profile}.wav"
                        if _dl_file(pv, rm, 14, 15000, 4_500_000) and _get_dur(rm) >= 3.5 and _passes_spectral_audit(rm):
                            if gem_checks < 3:
                                gem_checks += 1
                                ok_p, gem_ok = _gemini_audio_pure(rm, sfx_profile, visual_brief, gemini)
                            else:
                                ok_p, gem_ok = False, False
                            if ok_p or (not gem_ok and _local_halal_audio_audit(rm, sfx_profile)):
                                _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(rm), "-af", norm_af, str(cw)], 25); rm.unlink(missing_ok=True)
                                if cw.exists() and cw.stat().st_size > 20000 and _get_dur(cw) >= 3.0 and _measure_band_db(cw, "highpass=f=220,lowpass=f=2600") > -34.0:
                                    mn, mx = _measure_audio_stats(cw)
                                    if ok_p: print(f"   ✅🔊 مؤثر Freesound موثق ({sfx_profile} id={s['id']} | mean={mn:.1f} dB | peak={mx:.1f} dB)", flush=True); cache[sfx_profile] = cw; return cw
                                    local_backup = local_backup or cw
                        rm.unlink(missing_ok=True)
            except Exception: continue

    if (time.time() - sfx_t0) <= 52 and (prof.get("wiki_cats") or prof.get("wiki_queries")):
        cands, seen_urls = [], set()
        req_words = prof.get("sfx_required", set())
        for cat in prof.get("wiki_cats", []):
            try:
                r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "20", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=10)
                for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                    ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or [])); mime = str(ii.get("mime") or "").lower()
                    u, title = ii.get("url", ""), pg.get("title", "")
                    blob = f"{title} {cats_t}".lower()
                    if u and u not in seen_urls and _meta_audio_ok(blob, prof) and (mime.startswith("audio/") or "ogg" in mime) and 25_000 <= int(ii.get("size") or 0) <= 4_500_000:
                        score = sum(1 for rw in req_words if rw in title.lower())
                        seen_urls.add(u); cands.append((score, u, title))
            except Exception: pass
        if len(cands) < 3:
            for wq in prof.get("wiki_queries", [])[:2]:
                try:
                    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "search", "gsrsearch": f"{wq} filetype:audio", "gsrnamespace": "6", "gsrlimit": "15", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "20", "format": "json"}, timeout=10)
                    for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                        ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or [])); mime = str(ii.get("mime") or "").lower()
                        u, title = ii.get("url", ""), pg.get("title", "")
                        blob = f"{title} {cats_t}".lower()
                        if u and u not in seen_urls and _meta_audio_ok(blob, prof) and (mime.startswith("audio/") or "ogg" in mime) and 25_000 <= int(ii.get("size") or 0) <= 4_500_000:
                            score = sum(1 for rw in req_words if rw in title.lower())
                            seen_urls.add(u); cands.append((score, u, title))
                except Exception: pass
        cands.sort(key=lambda x: x[0], reverse=True)
        for idx, (_, url, wtitle) in enumerate(cands[:4]):
            if (time.time() - sfx_t0) > 62: break
            ra, cw = work_dir / f"wk_{sfx_profile}_{idx}", work_dir / f"sfx_{sfx_profile}.wav"
            try:
                if _dl_file(url, ra, 14, 15000, 4_500_000) and _get_dur(ra) >= 3.5 and _passes_spectral_audit(ra):
                    ok_p, gem_ok = _gemini_audio_pure(ra, sfx_profile, visual_brief, gemini)
                    if ok_p or (not gem_ok and _local_halal_audio_audit(ra, sfx_profile)):
                        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ra), "-af", norm_af, str(cw)], 30); ra.unlink(missing_ok=True)
                        if cw.exists() and cw.stat().st_size > 20000 and _get_dur(cw) >= 3.0 and _measure_band_db(cw, "highpass=f=220,lowpass=f=2600") > -34.0:
                            mn, mx = _measure_audio_stats(cw)
                            if ok_p: print(f"   ✅🔊 مؤثر Wikimedia موثق ({sfx_profile} {wtitle[:38]} | mean={mn:.1f} dB | peak={mx:.1f} dB)", flush=True); cache[sfx_profile] = cw; return cw
                            local_backup = local_backup or cw
            except Exception: pass
            ra.unlink(missing_ok=True)

    if local_backup and local_backup.exists():
        mn, mx = _measure_audio_stats(local_backup)
        print(f"   ✅🔊 قُبل مؤثر طبيعي بالتدقيق المحلي ({sfx_profile} | mean={mn:.1f} dB | peak={mx:.1f} dB)", flush=True); cache[sfx_profile] = local_backup; return local_backup
    if len(visited) <= 2:
        for fb_sfx in SFX_FALLBACK_CHAIN.get(sfx_profile, []):
            if fb_sfx not in visited and (fb_wav := _fetch_sfx_sample(fb_sfx, visual_brief, work_dir, cache, gemini, visited)):
                print(f"   🔄🔊 بديل صوتي طبيعي ({sfx_profile} -> {fb_sfx})", flush=True); cache[sfx_profile] = fb_wav; return fb_wav
    return None


def _render_seamless_sfx_span(smp: Path, dur: float, gain: float, out_wav: Path):
    d_smp = _get_dur(smp)
    fade_io = f"afade=t=in:st=0:d=0.30:curve=hsin,afade=t=out:st={max(0.0, dur - 0.35):.3f}:d=0.35:curve=hsin"
    if d_smp >= dur + 0.10:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(smp), "-t", f"{dur:.3f}", "-af", f"volume={gain:.2f},{fade_io},aresample=44100,aformat=channel_layouts=stereo", str(out_wav)], 30); return
    cf = min(0.45, max(0.15, d_smp * 0.15)); reps = min(14, max(2, math.ceil((dur + 0.8) / max(0.8, d_smp - cf))))
    in_args = [a for _ in range(reps) for a in ("-i", str(smp))]
    fc_parts, prev = [], "[0:a]"
    for k in range(1, reps):
        nxt = f"[cf{k}]" if k < reps - 1 else "[joined]"; fc_parts.append(f"{prev}[{k}:a]acrossfade=d={cf:.2f}:c1=tri:c2=tri{nxt};"); prev = f"[cf{k}]"
    fc_parts.append(f"[joined]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,volume={gain:.2f},{fade_io},aresample=44100,aformat=channel_layouts=stereo[out]")
    _run(["ffmpeg", "-y", "-loglevel", "error", *in_args, "-filter_complex", "".join(fc_parts), "-map", "[out]", str(out_wav)], 45)


def _store_clip(clip_p: Path, tag: str, scope: str, eff_theme: str, sfx_profile: str, source: str, stock_id: str, origin_tag: str, run_used_fids: set[str], bank_state: dict, custom_item: dict | None = None):
    if telegram_bank is None or not _is_world_bank_tag(tag) or not clip_p.exists() or clip_p.stat().st_size < 15000: return
    eff_sfx = _resolve_clip_sfx(tag, sfx_profile, eff_theme)
    try:
        if custom_item: _register_gemini_item(custom_item)
        before = {e.get("file_id") for e in (bank_state.get("clips", {}).get(tag) or []) if isinstance(e, dict)}
        print(f"   ☁️⬆️ جاري حفظ #{tag} بالمخزن...", flush=True)
        if telegram_bank.upload_clip_to_bank(clip_p, tag=tag, scope=scope, kind="world", duration=round(_get_dur(clip_p), 1), source=source, save_state=True, replace=False, stock_id=stock_id, audio_profile=eff_sfx or "none", origin=origin_tag):
            bank_state["clips"] = telegram_bank.load_bank_state().get("clips", {})
            for e in (bank_state["clips"].get(tag) or []):
                if isinstance(e, dict) and e.get("file_id") and e["file_id"] not in before: run_used_fids.add(e["file_id"])
            print(f"   ☁️💾 خُزّنت بالمخزن #{tag} [{origin_tag}] (ملف صوت: {eff_sfx or 'none'})", flush=True)
    except Exception as e: print(f"   ⚠️ تعذر التخزين (#{tag}): {e}", flush=True)


def _encode_visible(src_mp4: Path, out_mp4: Path) -> bool:
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,setsar=1,format=yuv420p", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], 90)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception: return False


def _try_ai_draw(plan: dict, work_dir: Path, ai_ctx: dict, run_used_fids: set[str], u_hashes: set[str], bank_state: dict, gemini: _GeminiPoolClient | None) -> tuple[Path, str] | None:
    ds = plan.get("draw_scene")
    if not isinstance(ds, dict) or api_bank_worker is None or not ai_ctx.get("enabled"): return None
    if ai_ctx["drawn"] >= ai_ctx["max_draws"] or (time.time() - ai_ctx["t0"]) > 960 or (not ai_ctx["deapi_key"] and len(ai_ctx["exhausted_tokens"]) >= len(ai_ctx["hf_tokens"])): return None
    raw_tag = re.sub(r"[^a-z0-9_]", "_", str(ds.get("tag") or "").lower()).strip("_")
    if len(raw_tag) < 6 or not _is_world_bank_tag(raw_tag): raw_tag = f"islamic_q_s{plan['surah']}_a{plan['ayah']}"
    if not raw_tag.startswith(("islamic_", "world_")): raw_tag = f"islamic_q_{raw_tag}"
    if not _tag_matches_polarity(raw_tag, plan["theme"], plan.get("raw_text", "")): raw_tag = f"islamic_q_{plan['theme']}_s{plan['surah']}_a{plan['ayah']}"
    prompt_en, allow_t = str(ds.get("prompt_en") or "").strip(), bool(ds.get("allow_disbelievers_torment", False))
    if plan["theme"] == "hellfire": allow_t = True
    if len(prompt_en) < 20 or not _is_sharia_safe_prompt(prompt_en, allow_t): return None
    hint = plan.get("lexicon_hint", "")
    lit_prompt = f"{prompt_en}. {f'Verified Tafsir/Sunnah physical details: {hint}. ' if hint else ''}Dramatic terrifying lighting revealing foreground and background cleanly (never pitch-black), zero books, zero text, zero fireworks, zero palace doors."
    scope, is_wrath = ("shared" if str(ds.get("scope")) == "shared" else "islamic"), bool(ds.get("is_wrath", AYAH_SCENE_PROFILES[plan["theme"]].get("is_wrath", False)))
    ap = _resolve_clip_sfx(raw_tag, plan["audio_profile"], plan["theme"])
    task = {"tag": raw_tag, "scope": scope, "kind": "world", "strict_islamic": (scope == "islamic"), "allow_disbelievers_torment": allow_t, "is_wrath": is_wrath, "prefer_ai": True, "audio_profile": ap, "keywords_ar": str(ds.get("keywords_ar") or plan["theme"]).strip(), "prompt_en": lit_prompt, "motion_prompt_en": str(ds.get("motion_prompt_en") or "").strip(), "requested_for": f"surah_{plan['surah']}_ayah_{plan['ayah']}"}
    raw_mp4, hd_mp4, ok, src_used = work_dir / f"ai_raw_{raw_tag}.mp4", work_dir / f"ai_hd_{raw_tag}.mp4", False, ""
    print(f"   🎨 [المرحلة 2: الرسم بالذكاء] آية {plan['ayah']} ({plan.get('literal_meaning_ar', '')[:34]}) -> #{raw_tag}", flush=True)
    if ai_ctx["deapi_key"]:
        ok, res_msg = api_bank_worker._generate_via_deapi(task, ai_ctx["deapi_key"], raw_mp4)
        if ok: src_used = "deapi_ltx25"
        else:
            print(f"   ⚠️ فشل deAPI (#{raw_tag}): {res_msg}", flush=True)
            if any(k in res_msg.lower() for k in ("402", "401", "insufficient", "balance", "daily limit", "quota")): ai_ctx["deapi_key"] = ""
    if not ok and len(ai_ctx["exhausted_tokens"]) < len(ai_ctx["hf_tokens"]):
        ok, res_msg = api_bank_worker._generate_via_hf_zerogpu(task, ai_ctx["hf_tokens"], ai_ctx["exhausted_tokens"], ai_ctx["dead_spaces"], raw_mp4)
        if ok: src_used = res_msg
        else: print(f"   ⚠️ فشل HF (#{raw_tag}): {res_msg}", flush=True)
    if not ok or not raw_mp4.exists(): return None
    mot_ok, _ = api_bank_worker._verify_video_motion(raw_mp4, is_overlay=False)
    if not mot_ok or not _encode_visible(raw_mp4, hd_mp4): raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); return None
    raw_mp4.unlink(missing_ok=True)
    if src_used != "flux_cinema_motion":
        fdir = work_dir / f"ai_chk_{raw_tag}"; frames = _extract_4_frames(hd_mp4, 0.2, min(4.0, _get_dur(hd_mp4) - 0.3), fdir)
        bad = _frames_have_text(frames) or (not allow_t and _frames_have_human(frames)) or not _gemini_vision_check(frames, f"{plan['tafsir_brief']} | {prompt_en[:240]}", allow_t, gemini, strict_literal=(plan["theme"] not in ("stories", "cosmos")), theme=plan["theme"], require_gemini=True)
        shutil.rmtree(fdir, ignore_errors=True)
        if bad: hd_mp4.unlink(missing_ok=True); return None
    ai_ctx["drawn"] += 1; u_hashes.add(_file_md5(hd_mp4))
    _store_clip(hd_mp4, raw_tag, scope, plan["theme"], ap, src_used or "ai_draw", "", "ai_drawn", run_used_fids, bank_state, custom_item=task)
    return hd_mp4, f"ai:{raw_tag}|ap={ap}"


def _subscene_durs(raw_text: str, total_dur: float, subs: list[dict]) -> list[float]:
    n = len(subs)
    if n <= 1: return [total_dur]
    nf, fl, fracs, min_step = _norm_ar(raw_text), max(1, len(_norm_ar(raw_text))), [0.0], (0.16 if n >= 3 else 0.22)
    for i in range(1, n):
        anc = _norm_ar(str(subs[i].get("anchor_phrase") or ""))
        pos = nf.find(anc) if anc else -1
        if pos < 0 and len(anc.split()) >= 2: pos = nf.find(" ".join(anc.split()[:2]))
        f = (pos / fl) if pos > 0 else (i / n)
        fracs.append(max(fracs[-1] + min_step, min(1.0 - min_step * (n - i), f)))
    fracs.append(1.0)
    return [max(2.4, total_dur * (fracs[i + 1] - fracs[i])) for i in range(n)]


def _merge_short_subscenes(all_plans: list[list[dict]], tail_pad: float) -> list[dict]:
    flat = [dict(pl) for sub in all_plans for pl in sub]
    if not flat: return []
    flat[-1]["dur"] += tail_pad
    merged: list[dict] = []
    for pl in flat:
        if merged and merged[-1]["theme"] == pl["theme"] and merged[-1]["audio_profile"] == pl["audio_profile"] and (merged[-1]["dur"] < 4.5 or pl["dur"] < 4.5) and (merged[-1]["dur"] + pl["dur"] <= 7.8):
            merged[-1]["dur"] += pl["dur"]; merged[-1]["ayah_label"] = f"{merged[-1]['ayah_label']},{pl['ayah']}"; merged[-1]["bank_tags"] = list(dict.fromkeys(merged[-1]["bank_tags"] + pl["bank_tags"]))
        else:
            pl["ayah_label"] = str(pl["ayah"]); merged.append(pl)
    return merged


def _plan_via_gemini(surah: int, surah_name: str, segs: list[dict], bank_state: dict, gemini: _GeminiPoolClient | None) -> list[list[dict]]:
    b_clips = bank_state.get("clips") or {}
    items = telegram_bank._load_manifest_items() if telegram_bank else []
    item_kw = {it["tag"]: it.get("keywords_ar", "") for it in items if it.get("tag")}
    cat_lines = []
    for tg, ents in b_clips.items():
        if not _is_world_bank_tag(tg): continue
        lst = ents if isinstance(ents, list) else [ents]
        orgs = sorted({_entry_origin(e, tg) for e in lst})
        kws = item_kw.get(tg) or next((str(e.get("keywords_ar") or "") for e in lst if e.get("keywords_ar")), "")
        cat_lines.append(f"- {tg} [{','.join(orgs)}]: {kws}")
    s_ay, prev_ctx = segs[0]["ayah"], []
    for pa in range(max(1, s_ay - 2), s_ay):
        try: prev_ctx.append(f"آية {pa}: {_fetch_ayah_text(surah, pa)} | {_fetch_salafi_tafsir(surah, pa)[:260]}")
        except Exception: pass

    if gemini and gemini.available():
        ay_lines = []
        for s in segs:
            h, tf = _extract_hints(s["raw_text"]), _fetch_salafi_tafsir(surah, s["ayah"])
            max_subs = max(1, min(4, round(s["dur"] / 6.5)))
            ay_lines.append(f"### آية {s['ayah']} ({s['dur']:.1f}ث — قسّمها إلى {max_subs} مشاهد متتالية): {s['raw_text']}\n   التفسير: {tf or 'ظاهر القرآن وتفسير السلف'}" + (f"\n   السنة: {h}" if h else ""))
        vap = "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none"
        vth = "hellfire|volcano|apocalypse_sky|thunder|rain|wind|earthquake|flood|water_spring|waterfall|birds|cosmos|stories|paradise"
        prompt = (
            f"أنت مفسر سلفي (منهج ابن كثير والسعدي والبغوي) ومخرج سينمائي إسلامي محترف.\n"
            f"1) التطابق الحرفي الصارم بين الآية والصورة:\n"
            f"   - يُمنع وضع بركان أو حمم لآية `وإذا القبور بعثرت` أو `الحج 22:1-2`؛ ضع لها `earthquake` أو `apocalypse_sky`.\n"
            f"   - الآيات الحوارية أو التي تذكر علم الله والملائكة الكاتبين (`كراماً كاتبين`، `يعلمون ما تفعلون`، `قال إنما أوتيته على علم`) أو صفات الكفار الأخلاقية ليس لها تصوير مادي؛ اختر لها `theme='cosmos'` (سماء ليلية مهيبة صامتة) أو `stories` (صحراء/جبال قديمة) — ممنوع الغرف البيضاء والأبواب والكتب.\n"
            f"   - آية `إنها عليهم مؤصدة` أو `إن الفجار لفي جحيم` تعني نار جهنم المطبقة المغلقة؛ اختر لها `theme='hellfire'` فقط.\n"
            f"2) تصور جهنم وعذاب الكفار (أقصى درجات الرهبة): لآيات النار والحميم والمقامع والزقوم والسلاسل، صمّم أعنف تصور مأخوذ من القرآن والسنة مع ستر العورة التام وallow_disbelievers_torment=true.\n"
            f"3) الضوابط الشرعية: لا تجسيد للذات الإلهية أو الملائكة أو الأنبياء أو الصحابة أو أهل الجنة، ولا كتب أو كتابات ولا ألعاب نارية.\n"
            f"4) الصوت ({vap}): 'none' لـ cosmos (وstories الصامتة فقط)، وللمشاهد الحية من القصص اختر الصوت المطابق (flood للطوفان والبحر، hellfire للنار، water_spring للعيون)؛ 'hellfire' لجهنم؛ 'earthquake' للزلازل وسماء القيامة؛ 'flood' للبحار؛ 'water_spring' للجنة.\n"
            f"5) المخزن: لا تختر islamic_moon_splitting إلا إذا ذُكر القمر حرفياً، ولا تختر islamic_hellfire_gates_zamharir أبداً.\n"
            f"سياق سابق:\n" + ("\n".join(prev_ctx) or "(بداية)") + "\n\n"
            f"أرجع JSON List لـ {surah_name}:\n"
            f'[{{"ayah": {s_ay}, "subscenes": [{{"anchor_phrase": "أول 3 كلمات", "literal_meaning_ar": "المعنى الحرفي", "theme": "{vth}", "audio_profile": "{vap}", "bank_tags": [], "stock_tag": "islamic_...", "tafsir_brief": "English literal description", "stock_queries": ["2 words", "2 words"], "forbidden_words": [], "draw_scene": {{"tag": "islamic_q_s{surah}_a{s_ay}_sub1", "scope": "islamic|shared", "keywords_ar": "كلمات", "prompt_en": "Photorealistic literal IMAX 9:16...", "motion_prompt_en": "...", "allow_disbelievers_torment": false, "is_wrath": true}}}}]}}]\n\n'
            f"المخزن ({len(cat_lines)}):\n" + ("\n".join(cat_lines[:130]) or "(فارغ)") + "\n\nالآيات والتفاسير:\n" + "\n".join(ay_lines)
        )
        res = gemini.call_json([{"text": prompt}], max_budget_sec=44.0)
        if isinstance(res, list) and len(res) >= len(segs):
            by_ay = {int(x.get("ayah", 0)): x for x in res if isinstance(x, dict)}
            out = []
            for seg in segs:
                it = by_ay.get(seg["ayah"], {})
                max_subs = max(1, min(4, round(seg["dur"] / 6.5)))
                subs = ([sb for sb in (it.get("subscenes") or []) if isinstance(sb, dict)] or [it])[:max_subs]
                durs = _subscene_durs(seg["raw_text"], seg["dur"], subs); hint = _extract_hints(seg["raw_text"])
                sp_list = []
                for sb_i, (sb, sd) in enumerate(zip(subs, durs), 1):
                    th = sb.get("theme") if sb.get("theme") in AYAH_SCENE_PROFILES else seg["theme"]
                    if not _themes_compatible(seg["theme"], th): th = seg["theme"]
                    raw_ap = str(sb.get("audio_profile") or "").strip().lower()
                    if raw_ap not in AYAH_SCENE_PROFILES and raw_ap != "none": raw_ap = AYAH_SCENE_PROFILES[th]["default_sfx"]
                    brief_str = str(sb.get("tafsir_brief") or f"Literal {th} scene")[:250]
                    ap = _resolve_clip_sfx("", raw_ap, th)
                    st_tg = re.sub(r"[^a-z0-9_]", "_", str(sb.get("stock_tag") or "").lower()).strip("_")
                    if len(st_tg) < 5 or not _is_world_bank_tag(st_tg) or not _tag_matches_polarity(st_tg, th, seg["raw_text"]): st_tg = AYAH_SCENE_PROFILES[th]["bank_tags"][0]
                    b_tags = [t for t in (sb.get("bank_tags") or []) if t in b_clips and _is_world_bank_tag(t) and _tag_matches_polarity(t, th, seg["raw_text"])]
                    ds_obj = sb.get("draw_scene") if isinstance(sb.get("draw_scene"), dict) else _fallback_salafi_draw_scene(surah, seg["ayah"], th, hint, seg["raw_text"])
                    if isinstance(ds_obj, dict) and max_subs > 1 and f"_sub{sb_i}" not in str(ds_obj.get("tag", "")):
                        default_dtag = f"islamic_q_s{surah}_a{seg['ayah']}"
                        base_dtag = str(ds_obj.get("tag") or default_dtag)[:42]
                        ds_obj = dict(ds_obj); ds_obj["tag"] = f"{base_dtag}_sub{sb_i}"
                    sp_list.append({"surah": surah, "ayah": seg["ayah"], "raw_text": seg["raw_text"], "theme": th, "audio_profile": ap, "dur": sd, "lexicon_hint": hint, "literal_meaning_ar": str(sb.get("literal_meaning_ar") or "")[:140], "anchor_phrase": str(sb.get("anchor_phrase") or "")[:60], "bank_tags": b_tags, "stock_tag": st_tg, "tafsir_brief": brief_str, "stock_queries": [str(q).strip() for q in (sb.get("stock_queries") or []) if str(q).strip()] or AYAH_SCENE_PROFILES[th]["stock_queries"], "forbidden_words": {str(w).strip().lower() for w in (sb.get("forbidden_words") or []) if str(w).strip()}, "draw_scene": ds_obj, "gemini_planned": True})
                out.append(sp_list)
            print("   🤖 [Gemini التفسير والمخرج] تم التخطيط بمطابقة التفسير والقطبية وأولوية المخزن.", flush=True)
            return out

    print("   🧭 [خطة التفسير الحرفية الاحتياطية] تفعيل التخطيط السلفي + الرسم الآلي لأهوال العذاب.", flush=True)
    out_fb = []
    for s in segs:
        th, hint = s["theme"], _extract_hints(s["raw_text"])
        b_tags = [t for t in AYAH_SCENE_PROFILES[th]["bank_tags"] if t in b_clips and _tag_matches_polarity(t, th, s["raw_text"])]
        out_fb.append([{"surah": surah, "ayah": s["ayah"], "raw_text": s["raw_text"], "theme": th, "audio_profile": AYAH_SCENE_PROFILES[th]["default_sfx"], "dur": s["dur"], "lexicon_hint": hint, "literal_meaning_ar": s["raw_text"][:40], "anchor_phrase": "", "bank_tags": b_tags, "stock_tag": AYAH_SCENE_PROFILES[th]["bank_tags"][0], "tafsir_brief": AYAH_SCENE_PROFILES[th]["stock_brief"], "stock_queries": AYAH_SCENE_PROFILES[th]["stock_queries"], "forbidden_words": set(), "draw_scene": _fallback_salafi_draw_scene(surah, s["ayah"], th, hint, s["raw_text"]), "gemini_planned": False}])
    return out_fb


def _dl_stock_clip(url: str, out_mp4: Path, theme: str, stock_brief: str, gemini: _GeminiPoolClient | None, tdur: float = 9.0, u_hashes: set[str] | None = None, b_md5s: set[str] | None = None) -> bool:
    tmp_dl, fdir = out_mp4.with_suffix(".rawdl"), out_mp4.parent / f"insp_{out_mp4.stem}"
    is_wr = bool(AYAH_SCENE_PROFILES.get(theme, {}).get("is_wrath", True))
    strict_lit = theme not in ("stories", "cosmos", "paradise")
    try:
        if not _dl_file(url, tmp_dl, 30, 70000): return False
        rh = _file_md5(tmp_dl)
        if (u_hashes and rh in u_hashes) or (b_md5s and rh in b_md5s): return False
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=12).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720: return False
        ss = 0.8 if dur >= (tdur + 1.4) else (0.3 if dur >= (tdur + 0.5) else 0.0)
        gd = min(tdur, max(3.8, dur - ss - (0.3 if dur - ss > 4.5 else 0.0)))
        frames = _extract_4_frames(tmp_dl, ss, gd, fdir)
        if len(frames) < 2 or not _frames_pass_motion(frames, is_wr) or _frames_have_human(frames) or _frames_have_text(frames) or not _gemini_vision_check(frames, stock_brief, False, gemini, strict_literal=strict_lit, theme=theme, require_gemini=True): return False
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{gd:.2f}", "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-an", str(out_mp4)], 55)
        if out_mp4.exists() and out_mp4.stat().st_size >= 30000:
            if u_hashes is not None: u_hashes.add(rh)
            if b_md5s is not None: b_md5s.add(rh)
            return True
    except Exception: pass
    finally: tmp_dl.unlink(missing_ok=True); shutil.rmtree(fdir, ignore_errors=True)
    out_mp4.unlink(missing_ok=True); return False


def _pull_bank_by_origins(cand_tags: list[str], target_origins: tuple[str, ...], needed: int, found: list, plan: dict, work_dir: Path, bank_state: dict, run_used_fids: set[str], stock_hist_fids: set[str], u_hashes: set[str], gemini: _GeminiPoolClient | None):
    b_clips = bank_state.get("clips", {})
    if not telegram_bank or not b_clips or len(found) >= needed: return
    theme, raw_text = plan["theme"], plan.get("raw_text", "")
    stock_brief = plan.get("tafsir_brief") or AYAH_SCENE_PROFILES[theme]["stock_brief"]
    for tg in cand_tags:
        if len(found) >= needed or tg not in b_clips or not _is_world_bank_tag(tg) or not _tag_matches_polarity(tg, theme, raw_text): continue
        entries = b_clips[tg] if isinstance(b_clips[tg], list) else [b_clips[tg]]
        matching = [e for e in entries if e.get("file_id") and _entry_origin(e, tg) in target_origins and e["file_id"] not in run_used_fids and not (_entry_origin(e, tg) == "stock" and e["file_id"] in stock_hist_fids)]
        if not matching: continue
        random.shuffle(matching); chosen = matching[0]; fid = chosen["file_id"]; org = _entry_origin(chosen, tg)
        chosen_ap = str(chosen.get("audio_profile") or "").strip().lower()
        ap_sfx = f"|ap={chosen_ap}" if chosen_ap else ""
        out_p = work_dir / f"bk_{org}_{theme}_{len(found)}_{random.randint(1000,9999)}.mp4"
        if telegram_bank.download_file_id(fid, out_p) and out_p.exists() and out_p.stat().st_size > 15000:
            h = _file_md5(out_p)
            if h in u_hashes: out_p.unlink(missing_ok=True); continue
            run_used_fids.add(fid)
            if org == "stock": stock_hist_fids.add(fid)
            if org == "manual":
                u_hashes.add(h); found.append((out_p, f"manual:{tg}{ap_sfx}"))
                print(f"   🖐️✅ [المرحلة 1: شريحة يدوية بلا فحص] #{tg}", flush=True); continue
            allow_h = (tg in TORMENT_BANK_TAGS) or ("hellfire" in tg) or ("yajuj" in tg)
            idir = work_dir / f"bki_{out_p.stem}"; frames = _extract_4_frames(out_p, 0.2, min(4.0, _get_dur(out_p) - 0.3), idir)
            bad = _frames_have_text(frames) or (not allow_h and _frames_have_human(frames)) or not _gemini_vision_check(frames, stock_brief, allow_h, gemini, strict_literal=(org == "stock" and theme not in ("stories", "cosmos")), theme=theme, require_gemini=(org == "stock"))
            shutil.rmtree(idir, ignore_errors=True)
            if bad: out_p.unlink(missing_ok=True); continue
            u_hashes.add(h); found.append((out_p, f"{'bank_ai' if org == 'ai_drawn' else 'bank_stock'}:{tg}{ap_sfx}"))
            print(f"   {'🎨✅ [المرحلة 1: مرسومة مسبقاً بالمخزن]' if org == 'ai_drawn' else '🎞️✅ [المرحلة 3: مستوردة مسبقاً بالمخزن]'} #{tg}", flush=True)


def _fetch_clips(plan: dict, needed: int, work_dir: Path, u_urls: set[str], u_ids: set[str], run_used_fids: set[str], stock_hist_fids: set[str], u_hashes: set[str], b_md5s: set[str], bank_state: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, use_bank: bool = True, allow_ai: bool = True, tdur: float = 9.0) -> list[tuple[Path, str]]:
    theme, prof, extra_forb, raw_text = plan["theme"], AYAH_SCENE_PROFILES[plan["theme"]], plan["forbidden_words"], plan.get("raw_text", "")
    stock_brief, found, t0, dl_tries = plan.get("tafsir_brief") or prof["stock_brief"], [], time.time(), 0
    ds_tag = str((plan.get("draw_scene") or {}).get("tag") or "").strip()
    cand_tags = [t for t in dict.fromkeys(([ds_tag] if ds_tag else []) + (plan.get("bank_tags") or []) + prof["bank_tags"]) if _is_world_bank_tag(t) and _tag_matches_polarity(t, theme, raw_text)]
    if use_bank: _pull_bank_by_origins(cand_tags, ("manual", "ai_drawn"), needed, found, plan, work_dir, bank_state, run_used_fids, stock_hist_fids, u_hashes, gemini)
    if allow_ai and len(found) < needed:
        if drawn := _try_ai_draw(plan, work_dir, ai_ctx, run_used_fids, u_hashes, bank_state, gemini): found.append(drawn)
    if use_bank and len(found) < needed: _pull_bank_by_origins(cand_tags, ("stock",), needed, found, plan, work_dir, bank_state, run_used_fids, stock_hist_fids, u_hashes, gemini)

    queries = list(dict.fromkeys(([] if theme in ("hellfire", "apocalypse_sky") else (plan.get("stock_queries") or [])) + prof["stock_queries"]))[:3]
    st_tag = plan.get("stock_tag") or prof["bank_tags"][0]
    if not _is_world_bank_tag(st_tag) or not _tag_matches_polarity(st_tag, theme, raw_text): st_tag = prof["bank_tags"][0]
    st_scope, ap = ("shared" if st_tag.startswith("world_") else "islamic"), _resolve_clip_sfx(st_tag, plan.get("audio_profile") or prof["default_sfx"], theme)

    if (px_k := (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()) and len(found) < needed:
        for orient in ("portrait", None):
            for q in queries:
                if len(found) >= needed or dl_tries >= 4 or (time.time() - t0) > 25: break
                try:
                    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": px_k}, params={"query": q, "per_page": 10, "page": 1} | ({"orientation": orient} if orient else {}), timeout=12)
                    if r.status_code != 200: continue
                    cands = []
                    for v in r.json().get("videos", []):
                        vk = f"pexels:{v.get('id')}"
                        if vk in u_ids or float(v.get("duration") or 0) < 4.0 or not _is_theme_matched_metadata(v.get("url", ""), theme, extra_forb, theme in ("hellfire", "apocalypse_sky")): continue
                        fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: (0 if int(x.get("height") or 0) >= int(x.get("width") or 0) else 1, abs(int(x.get("height") or 0) - 1280)))
                        if fs and (u := fs[0].get("link")) and u not in u_urls:
                            pics = v.get("video_pictures") or []
                            cands.append({"vk": vk, "url": u, "thumb": (pics[len(pics) // 2].get("picture") if pics else None) or v.get("image") or "", "id": v.get("id", 0)})
                    for c in _prescreen_thumbs(cands, stock_brief, gemini):
                        if len(found) >= needed or dl_tries >= 4: break
                        dl_tries += 1; out_p = work_dir / f"pxl_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                        if _dl_stock_clip(c["url"], out_p, theme, stock_brief, gemini, tdur, u_hashes, b_md5s):
                            u_urls.add(c["url"]); u_ids.add(c["vk"]); found.append((out_p, f"{c['vk']}:{st_tag}|ap={ap}"))
                            print(f"   🎥 [المرحلة 4: استيراد Pexels وتخزينه] #{st_tag}", flush=True)
                            _store_clip(out_p, st_tag, st_scope, theme, ap, "stock:pexels_hd", c["vk"], "stock", run_used_fids, bank_state)
                except Exception: continue

    if (pb_k := (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()) and len(found) < needed:
        for cat in (["nature"] + ([None] if prof["allow_uncategorized_pixabay"] else [])):
            if len(found) >= needed or dl_tries >= 4 or (time.time() - t0) > 35: break
            for q in queries:
                if len(found) >= needed or dl_tries >= 4 or (time.time() - t0) > 35: break
                try:
                    r = requests.get("https://pixabay.com/api/videos/", params={"key": pb_k, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 10, "page": 1, "min_width": 720, "min_height": 720} | ({"category": cat} if cat else {}), timeout=12)
                    if r.status_code != 200: continue
                    hits = sorted(r.json().get("hits", []), key=lambda h: (1 if int(h.get("videos", {}).get("medium", {}).get("height", 0)) > int(h.get("videos", {}).get("medium", {}).get("width", 0)) else 0, int(h.get("likes") or 0) + int(h.get("views") or 0) // 100), reverse=True)
                    cands = []
                    for hit in hits:
                        hk, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                        if hk in u_ids or dur < 4.0 or dur > 45 or not _is_theme_matched_metadata(str(hit.get("tags") or ""), theme, extra_forb, True): continue
                        vs = hit.get("videos", {}); med, lrg = vs.get("medium") or {}, vs.get("large") or {}
                        cv = med if max(int(med.get("width") or 0), int(med.get("height") or 0)) >= 720 and med.get("url") else lrg
                        if (u := cv.get("url")) and u not in u_urls: cands.append({"vk": hk, "url": u, "thumb": cv.get("thumbnail") or (vs.get("tiny") or {}).get("thumbnail") or "", "id": hit["id"]})
                    for c in _prescreen_thumbs(cands, stock_brief, gemini):
                        if len(found) >= needed or dl_tries >= 4: break
                        dl_tries += 1; out_p = work_dir / f"px_{theme}_{len(found)}_{c['id']}_{random.randint(10,99)}.mp4"
                        if _dl_stock_clip(c["url"], out_p, theme, stock_brief, gemini, tdur, u_hashes, b_md5s):
                            u_urls.add(c["url"]); u_ids.add(c["vk"]); found.append((out_p, f"{c['vk']}:{st_tag}|ap={ap}"))
                            print(f"   🎥 [المرحلة 4: استيراد Pixabay وتخزينه] #{st_tag}", flush=True)
                            _store_clip(out_p, st_tag, st_scope, theme, ap, "stock:pixabay_hd", c["vk"], "stock", run_used_fids, bank_state)
                except Exception: continue
    return found


def _build_timeline_sfx(timeline: list[dict], total_dur: float, work_dir: Path, cache: dict, gemini: _GeminiPoolClient | None, tag: str) -> Path | None:
    spans, cur = [], 0.0
    for i, ts in enumerate(timeline):
        dur = max(0.3, (total_dur - cur) if i == len(timeline) - 1 else ts["dur"]); cur += dur; ap = ts.get("audio_profile") or "none"
        if spans and spans[-1]["ap"] == ap: spans[-1]["dur"] += dur
        else: spans.append({"ap": ap, "dur": dur, "brief": ts.get("brief", "")})
    wavs, active_spans = [], 0
    for i, sp in enumerate(spans):
        dur, sfx_p = sp["dur"], sp["ap"]
        smp = _fetch_sfx_sample(sfx_p, sp["brief"], work_dir, cache, gemini) if sfx_p != "none" else None
        out = work_dir / f"{tag}_sfx_{i}.wav"
        if smp and smp.exists():
            active_spans += 1; _render_seamless_sfx_span(smp, dur, SFX_REL_GAIN.get(sfx_p, 1.0), out)
            mn, mx = _measure_audio_stats(out)
            print(f"   🎵 [مقطع صوتي {i+1}] {sfx_p} ({dur:.1f}ث) | مصدر={smp.name} | mean={mn:.1f} dB | peak={mx:.1f} dB | mid={_measure_band_db(out, 'highpass=f=220,lowpass=f=2600'):.1f} dB", flush=True)
        else:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={dur:.3f}", str(out)], 20)
        wavs.append(out)
    if active_spans == 0: print("   🔇 [تجهيز المؤثرات] لا توجد مشاهد بصوت نشط.", flush=True); return None
    full = work_dir / f"{tag}_full_sfx.wav"
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for p in wavs for a in ("-i", str(p))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(full)], 60)
    mn_f, mx_f = _measure_audio_stats(full, "anull", 90) if full.exists() else (-99.0, -99.0)
    print(f"   📊 [تقرير المؤثرات المجمعة] mean={mn_f:.1f} dB | peak={mx_f:.1f} dB | mid={_measure_band_db(full, 'highpass=f=220,lowpass=f=2600', 90):.1f} dB | مقاطع={active_spans}/{len(spans)}", flush=True)
    return full if (full.exists() and mn_f > -48.0) else None


def _pick_passage(args, state: dict, slot_key: str, excl_ids: set[str] | None = None) -> dict:
    if args.surah and args.start_ayah:
        return {"id": f"custom_{args.surah}_{args.start_ayah}", "category": args.preset if args.preset in AYAH_SCENE_PROFILES else "hellfire", "surah": int(args.surah), "start": int(args.start_ayah), "max_end": int(args.start_ayah) + 25}
    excl = (excl_ids or set()) | {h.get("passage_id") for h in (state.get("history") or [])[-8:] if h.get("passage_id")}
    pool = ([p for p in QURAN_PASSAGES if p["category"] == args.preset] if (args.preset and args.preset not in ("auto", "random")) else QURAN_PASSAGES) or QURAN_PASSAGES
    fresh = [p for p in pool if p["id"] not in set(state.get(slot_key, [])) and p["id"] not in excl]
    if not fresh:
        pids = {p["id"] for p in pool}; state[slot_key] = [pid for pid in state[slot_key] if pid not in pids]
        fresh = [p for p in pool if p["id"] not in (excl_ids or set())] or pool
    ch = random.choice(fresh)
    if ch["id"] not in state[slot_key]: state[slot_key].append(ch["id"])
    return ch


def _prepare_ayahs(surah: int, start_ay: int, max_end: int, rec_k: str, tdur: float, work_dir: Path, def_th: str, strict_rec: bool, tag: str, gemini: _GeminiPoolClient | None, forced_ayah_nums: list[int] | None = None) -> tuple[list[dict], str]:
    _, total_ay = _fetch_surah_info(surah)
    rcfg, urec, segs, cur_t, min_acc, max_cap = RECITERS[rec_k], rec_k, [], 0.0, max(36.0, tdur * 0.65), max(tdur + 20.0, 82.0)

    isti_mp3, isti_wav, isti_s = work_dir / f"{tag}_isti.mp3", work_dir / f"{tag}_isti.wav", work_dir / f"{tag}_isti_s.wav"
    if _dl_istiadha_audio(urec, rcfg, isti_mp3, gemini):
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(isti_mp3), "-af", "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-65dB,aresample=44100", str(isti_wav)], 40)
        _trim_istiadha_only(isti_wav); id_dur = _get_dur(isti_wav)
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(isti_wav), "-af", "afade=t=in:st=0:d=0.02:curve=hsin,apad=pad_dur=0.25", str(isti_s)], 30)
        isti_wav.unlink(missing_ok=True); isti_s.rename(isti_wav); seg_d = _get_dur(isti_wav)
        segs.append({"ayah": 0, "is_istiadha": True, "raw_text": ISTIADHA_TEXT_AR, "start": 0.0, "end": id_dur + 0.15, "dur": seg_d, "wav": isti_wav, "theme": "cosmos"}); cur_t += seg_d
        print(f"   🤲 [{tag}] الاستعاذة ({id_dur:.1f}ث)", flush=True)
    else:
        sil_dur = 2.2
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={sil_dur:.1f}", str(isti_wav)], 20)
        segs.append({"ayah": 0, "is_istiadha": True, "raw_text": ISTIADHA_TEXT_AR, "start": 0.0, "end": sil_dur, "dur": sil_dur, "wav": isti_wav, "theme": "cosmos"}); cur_t += sil_dur
        print(f"   🤲 [{tag}] افتتاح صامت وقور بالاستعاذة ({sil_dur:.1f}ث)", flush=True)

    ayah_iter = forced_ayah_nums if forced_ayah_nums else list(range(start_ay, min(total_ay, max(max_end, start_ay + 25)) + 1))
    ayah_only_count = 0
    for ay in ayah_iter:
        mp3, wc, ws = work_dir / f"{tag}_{surah}_{ay}.mp3", work_dir / f"{tag}_{surah}_{ay}.wav", work_dir / f"{tag}_{surah}_{ay}_s.wav"
        ok = _dl_ayah_audio(surah, ay, rcfg, mp3)
        if not ok and ayah_only_count == 0 and not strict_rec:
            for fb in RECITER_ROTATION_ORDER:
                if fb != urec and _dl_ayah_audio(surah, ay, RECITERS[fb], mp3): urec, rcfg, ok = fb, RECITERS[fb], True; break
        if not ok:
            if ayah_only_count > 0: break
            raise RuntimeError(f"تعذر تحميل تلاوة {urec} للآية {surah}:{ay}")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-65dB,aresample=44100", str(wc)], 60)
        speech_dur = _get_dur(wc)
        if not forced_ayah_nums and ayah_only_count > 0 and cur_t >= min_acc and ((cur_t + speech_dur + 0.25) > max_cap or abs(tdur - cur_t) <= abs(tdur - (cur_t + speech_dur + 0.25))):
            wc.unlink(missing_ok=True); mp3.unlink(missing_ok=True); break
        _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wc), "-af", "afade=t=in:st=0:d=0.015:curve=hsin,apad=pad_dur=0.25", str(ws)], 30)
        wc.unlink(missing_ok=True); ws.rename(wc); seg_dur = _get_dur(wc); txt = _fetch_ayah_text(surah, ay)
        segs.append({"ayah": ay, "is_istiadha": False, "raw_text": txt, "start": cur_t, "end": cur_t + speech_dur + 0.18, "dur": seg_dur, "wav": wc, "theme": _classify_theme(txt, def_th)})
        cur_t += seg_dur; ayah_only_count += 1
        print(f"   📖 [{tag}] الآية {surah}:{ay} (تلاوة={speech_dur:.2f}ث | مع وقفة={seg_dur:.2f}ث)", flush=True)
        if not forced_ayah_nums and cur_t >= tdur - 4.0 and ay >= max_end: break
    return segs, urec


def _send_telegram(video_path: Path, caption: str):
    tok, cid = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_CHAT_ID") or os.getenv("TELEGRAM_REPORT_CHAT_ID") or "").strip()
    if not tok or not cid: return
    for att in range(1, 4):
        try:
            with open(video_path, "rb") as vf:
                r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": cid, "caption": caption[:1024], "supports_streaming": "true"}, files={"video": vf}, timeout=(15, 240))
            if r.status_code == 200 and r.json().get("ok"):
                print(f"✅ تم إرسال {video_path.name} إلى تلجرام", flush=True); return
            print(f"⚠️ محاولة تلجرام {att}/3: {r.status_code} {r.text[:120]}", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر إرسال تلجرام ({att}/3): {e}", flush=True)
        time.sleep(5)


def _find_compatible_hold(timeline: list[dict], target_theme: str, ayah_text: str = "") -> tuple[Path, str] | None:
    for item in reversed(timeline):
        if item.get("ayah_label") != "0" and _themes_compatible(target_theme, item["theme"]) and _tag_matches_polarity(str(item.get("src", "")), target_theme, ayah_text):
            ap_tag = f"|ap={item['audio_profile']}" if item.get("audio_profile") else ""
            return item["path"], f"safe_hold:{item['theme']}{ap_tag}"
    return None


def _pick_majestic_transition(prev_seg: dict, next_seg: dict, idx: int) -> tuple[str, float]:
    t1, t2 = prev_seg["theme"], next_seg["theme"]
    if prev_seg.get("ayah_label") == "0": return "fadeblack", 0.55
    if (t1 in MERCY_THEMES or t1 == "cosmos") and t2 in TORMENT_THEMES: return "radial", 0.48
    if t1 in TORMENT_THEMES and t2 in MERCY_THEMES: return "fadewhite", 0.55
    if t2 in ("hellfire", "volcano"): return ("smoothup", "dissolve", "fadeblack")[idx % 3], 0.42
    if t2 in ("apocalypse_sky", "earthquake"): return ("fadeblack", "radial", "dissolve")[idx % 3], 0.42
    if t2 in MERCY_THEMES: return ("fadewhite", "dissolve")[idx % 2], 0.48
    if t2 in STORM_THEMES: return ("smoothleft", "dissolve", "smoothright")[idx % 3], 0.40
    return "dissolve", 0.40


def _render_reel(bmode: str, blbl: str, surah: int, s_name: str, start_ay: int, end_ay: int, final_rec: str, segs: list[dict], timeline: list[dict], total_dur: float, ayah_segs: list[dict], passage_id: str, args, work_dir: Path, out_mp4: Path, sfx_cache: dict, gemini: _GeminiPoolClient | None) -> dict:
    for idx_t, ts in enumerate(timeline, 1):
        clean_src, _ = _split_src_ap(ts["src"])
        print(f"   📜 [{bmode} | لوحة {idx_t:02d}] آية {ts['ayah_label']} ({ts['dur']:.1f}ث) | مشهد={ts['theme']} | صوت={ts['audio_profile']} | مصدر={clean_src}", flush=True)

    rec_wav = work_dir / f"{bmode}_rec.wav"
    tail_pad = max(0.6, total_dur - sum(s["dur"] for s in segs))
    _run(["ffmpeg", "-y", "-loglevel", "error", *[a for s in segs for a in ("-i", str(s["wav"]))], "-filter_complex", "".join(f"[{i}:a]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1,apad=pad_dur={tail_pad:.2f},aresample=44100,aformat=channel_layouts=stereo[a]", "-map", "[a]", "-t", f"{total_dur:.3f}", str(rec_wav)], 60)

    sfx_wav = _build_timeline_sfx(timeline, total_dur, work_dir, sfx_cache, gemini, bmode) if args.sfx_vol > 0 else None
    hdr_png, logo_png = work_dir / f"{bmode}_hdr.png", work_dir / f"{bmode}_logo.png"
    has_hdr = _render_header_png(f"{s_name} ({_ar_digits(start_ay)}-{_ar_digits(end_ay)})", RECITERS[final_rec]["name_ar"], hdr_png)
    has_logo = _build_logo_png(bmode, logo_png)
    cards = [c for sg in segs for c in _split_ayah_cards(sg["raw_text"], sg["ayah"], sg["start"], sg["end"], bool(sg.get("is_istiadha")))]

    inputs, next_i, sfx_i = ["-i", str(rec_wav)], 1, -1
    if sfx_wav and sfx_wav.exists(): inputs.extend(["-i", str(sfx_wav)]); sfx_i = next_i; next_i += 1
    tr_list = [(tn, max(0.18, min(rxf, timeline[k]["dur"] * 0.22, timeline[k + 1]["dur"] * 0.22))) for k in range(max(0, len(timeline) - 1)) for tn, rxf in [_pick_majestic_transition(timeline[k], timeline[k + 1], k)]]
    fc, vlbls = [], []
    for ti, ts in enumerate(timeline):
        ini = next_i; next_i += 1; nd = ts["dur"] + (tr_list[ti][1] if ti < len(tr_list) else 0.0); cd = _get_dur(ts["path"]); inputs.extend(["-i", str(ts["path"])])
        grade = _G_LIFT if str(ts["src"]).startswith(("ai:", "bank_ai:", "manual:")) else AYAH_SCENE_PROFILES[ts["theme"]]["grade"]
        kb = "scale=760:1352:force_original_aspect_ratio=increase,crop='720':'1280':'(iw-720)/2+sin(t*0.35)*12':'(ih-1280)/2+cos(t*0.28)*14',"
        prep = f"[{ini}:v]" if cd >= nd + 0.05 else f"[{ini}:v]setpts={(nd + 0.08) / max(0.5, cd):.4f}*PTS,"
        fc.append(f"{prep}tpad=stop_mode=clone:stop_duration=0.60,trim=0:{nd:.3f},setpts=PTS-STARTPTS,{kb}{grade},fps=24,settb=AVTB,setsar=1,format=yuv420p[v{ti}];"); vlbls.append(f"v{ti}")
    cur_v = vlbls[0]
    if len(vlbls) > 1:
        off = timeline[0]["dur"]
        for k in range(1, len(vlbls)):
            tr_name, xf_k = tr_list[k - 1]; ol = "rawv" if k == len(vlbls) - 1 else f"xf{k}"
            fc.append(f"[{cur_v}][{vlbls[k]}]xfade=transition={tr_name}:duration={xf_k:.3f}:offset={off:.3f}[{ol}];"); cur_v, off = ol, off + timeline[k]["dur"]
    for ok_f, op, ol in ((has_hdr, hdr_png, "vhdr"), (has_logo, logo_png, "vlog")):
        if ok_f: inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(op)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:shortest=1[{ol}];"); cur_v = ol; next_i += 1
    for ci, cd in enumerate(cards):
        sp = work_dir / f"{bmode}_sub_{ci}.png"
        if _render_sub_png(cd["text"], sp): inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sp)]); fc.append(f"[{cur_v}][{next_i}:v]overlay=0:0:enable='between(t,{cd['start']:.3f},{cd['end']:.3f})':shortest=1[vs{ci}];"); cur_v = f"vs{ci}"; next_i += 1

    eff_sv = max(0.0, min(0.30, args.sfx_vol))
    fade_a_st, fade_v_st = max(0.0, total_dur - 1.25), max(0.0, total_dur - 0.55)
    if sfx_i >= 0 and eff_sv > 0:
        fc.append(
            f"[0:a]loudnorm=I=-16:TP=-2.0:LRA=11,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,asplit=2[recit][recit_sc];"
            f"[{sfx_i}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"equalizer=f=1400:t=q:w=0.7:g=-4.0,volume={eff_sv:.2f}[sfx_pre];"
            f"[sfx_pre][recit_sc]sidechaincompress=threshold=0.04:ratio=2.5:attack=25:release=350[sfx];"
            f"[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];"
        )
    else:
        fc.append(f"[0:a]loudnorm=I=-16:TP=-2.0:LRA=11,alimiter=limit=0.96,afade=t=out:st={fade_a_st:.3f}:d=1.20:curve=hsin[aout];")
    fc.append(f"[{cur_v}]fade=t=out:st={fade_v_st:.3f}:d=0.55,format=yuv420p[vout]")

    print(f"🎬 [{blbl}] جاري المونتاج ({len(timeline)} لوحة | مؤثرات هادئة={int(eff_sv*100)}% | تلاوة صافية 100%)...", flush=True)
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", "".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total_dur:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-maxrate", "950k", "-bufsize", "1900k", "-movflags", "+faststart", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", str(out_mp4)], 360)

    r_mn, r_mx = _measure_audio_stats(rec_wav, "anull", 90); f_mn, f_mx = _measure_audio_stats(out_mp4, "anull", 90); mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"   📊 [تقرير الصوت النهائي | {bmode}] التلاوة(mean={r_mn:.1f}, peak={r_mx:.1f} dB) | الفيديو النهائي(mean={f_mn:.1f}, peak={f_mx:.1f} dB)", flush=True)
    cap = f"📖 {s_name} (الآيات {start_ay}–{end_ay})\n🏷️ {blbl}\n⏱ المدة: {total_dur:.1f}ث | 🎞️ {len(timeline)} مشهد | 📦 {mb:.1f} MB\n{'🔊 مؤثرات طبيعية هادئة مطابقة للمشهد' if sfx_wav else '🔇 تلاوة صافية خشوعاً'} | 🔥 {' • '.join(dict.fromkeys(s['theme'] for s in ayah_segs))}\n\n{_CFG_HASHTAGS}"
    print(f"✅ تم إنتاج [{blbl}] ({total_dur:.1f}ث | {mb:.1f} MB): {out_mp4}", flush=True)
    _send_telegram(out_mp4, cap)
    return {"date": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "variant": bmode, "passage_id": passage_id, "surah": surah, "ayahs": f"{start_ay}-{end_ay}", "reciter": final_rec, "clips_count": len(timeline), "duration": round(total_dur, 1)}


def _build_shared_pair(passage: dict, malak_rec: str, auto_pick: bool, args, work_dir: Path, out_malak: Path, out_hawqala: Path, bank_state: dict, sfx_cache: dict, gemini: _GeminiPoolClient | None, ai_ctx: dict, u_urls: set, u_ids: set, run_used_fids: set, stock_hist_fids: set, u_hashes: set, bank_md5s: set, state: dict, global_t0: float) -> tuple[dict, dict | None]:
    chosen, segs_m, final_rec = passage, [], malak_rec
    for att in range(3):
        surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); active_rec = malak_rec
        if auto_pick:
            prevs = []
            for a_i in range(chosen["start"], min(chosen["start"] + 3, chosen["max_end"] + 1)):
                try: prevs.append(_fetch_ayah_text(surah, a_i))
                except Exception: break
            active_rec = _choose_reciter(chosen, prevs, gemini, malak_rec)
        print(f"\n🕌 [مقطع مشترك] {s_name} (من الآية {chosen['start']})", flush=True)
        segs_m, final_rec = _prepare_ayahs(surah, chosen["start"], chosen["max_end"], active_rec, args.target_dur, work_dir, chosen["category"], False, "malak", gemini)
        if args.surah or sum(s["dur"] for s in segs_m) >= 36.0 or att == 2: break
        chosen = _pick_passage(args, state, "used_passages", {chosen["id"]}); _save_daily_state(state)

    surah = chosen["surah"]; s_name, _ = _fetch_surah_info(surah); end_ay, tail_pad = segs_m[-1]["ayah"], 1.1
    total_m = sum(s["dur"] for s in segs_m) + tail_pad
    isti_m = next((s for s in segs_m if s.get("is_istiadha")), None)
    ayah_segs_m = [s for s in segs_m if not s.get("is_istiadha")]
    all_plans = _plan_via_gemini(surah, s_name, ayah_segs_m, bank_state, gemini)
    for sg, sps in zip(ayah_segs_m, all_plans): sg["theme"] = sps[0]["theme"]
    scene_blocks = _merge_short_subscenes(all_plans, tail_pad)
    if isti_m:
        scene_blocks.insert(0, {"surah": surah, "ayah": 0, "ayah_label": "0", "is_istiadha": True, "raw_text": "", "theme": "cosmos", "audio_profile": "none", "dur": isti_m["dur"], "lexicon_hint": "", "literal_meaning_ar": "استعاذة هادئة صافية", "anchor_phrase": "", "bank_tags": ["islamic_quran_night_qadr", "world_starry_aurora"], "stock_tag": "islamic_quran_night_qadr", "tafsir_brief": "Serene solemn night sky with stars above dark desert mountains", "stock_queries": ["starry night mountains", "milky way night sky"], "forbidden_words": set(), "draw_scene": None, "gemini_planned": False})
    print(f"   🎞️ عدد المشاهد المخططة: {len(scene_blocks)} مشهد.", flush=True)

    timeline_m, per_block_clips = [], []
    for pl in scene_blocks:
        th, sdur, is_ist, ay_lbl = pl["theme"], pl["dur"], bool(pl.get("is_istiadha")), pl.get("ayah_label", str(pl["ayah"]))
        if (time.time() - global_t0) > 1350 and (hold := _find_compatible_hold(timeline_m, th, pl.get("raw_text", ""))):
            eff_ap = "none" if is_ist else _resolve_clip_sfx(hold[1], pl.get("audio_profile") or AYAH_SCENE_PROFILES[th]["default_sfx"], th)
            entries = [{"path": hold[0], "theme": th, "audio_profile": eff_ap, "brief": pl["tafsir_brief"], "src": hold[1]}]
        else:
            nc = 1 if is_ist else max(1, min(3, math.ceil(sdur / 5.2))); gt = min(9.0, max(4.8, (sdur / nc) + 0.6))
            clips = _fetch_clips(pl, nc, work_dir, u_urls, u_ids, run_used_fids, stock_hist_fids, u_hashes, bank_md5s, bank_state, gemini, ai_ctx, not args.skip_bank, not is_ist, gt)
            fb_used = th
            if not clips:
                for fb in AYAH_SCENE_PROFILES[th]["fallback_themes"]:
                    if fb != th and _themes_compatible(th, fb):
                        got = _fetch_clips({"ayah": pl["ayah"], "raw_text": pl.get("raw_text", ""), "theme": fb, "audio_profile": AYAH_SCENE_PROFILES[fb]["default_sfx"], "bank_tags": AYAH_SCENE_PROFILES[fb]["bank_tags"], "stock_tag": AYAH_SCENE_PROFILES[fb]["bank_tags"][0], "gemini_planned": True, "tafsir_brief": AYAH_SCENE_PROFILES[fb]["stock_brief"], "stock_queries": AYAH_SCENE_PROFILES[fb]["stock_queries"], "forbidden_words": pl["forbidden_words"]}, nc, work_dir, u_urls, u_ids, run_used_fids, stock_hist_fids, u_hashes, bank_md5s, bank_state, gemini, ai_ctx, not args.skip_bank, False, gt)
                        if got: clips.extend(got); fb_used = fb; break
            if not clips and (hold := _find_compatible_hold(timeline_m, th, pl.get("raw_text", ""))): clips = [hold]
            if not clips: raise RuntimeError(f"تعذر توفير شرائح مطابقة للآية {surah}:{pl['ayah']} (النوع: {th}).")
            entries = []
            for cp, cs in clips:
                eff_th = fb_used if (fb_used != th and not str(cs).startswith("safe_hold:")) else th
                planned_for_clip = AYAH_SCENE_PROFILES[eff_th]["default_sfx"] if eff_th != th else (pl.get("audio_profile") or AYAH_SCENE_PROFILES[eff_th]["default_sfx"])
                eff_ap = "none" if is_ist else _resolve_clip_sfx(str(cs), planned_for_clip, eff_th)
                entries.append({"path": cp, "theme": eff_th, "audio_profile": eff_ap, "brief": pl["tafsir_brief"], "src": cs})
        per_block_clips.append((pl, entries))
        for ent in entries:
            timeline_m.append({**ent, "dur": sdur / len(entries), "ayah_label": ay_lbl})

    h1 = _render_reel("malak", CHANNEL_NAME_AR, surah, s_name, chosen["start"], end_ay, final_rec, segs_m, timeline_m, total_m, ayah_segs_m, chosen["id"], args, work_dir, out_malak, sfx_cache, gemini)

    if getattr(args, "only_malak", False):
        print(f"\n⏸️ [إيقاف مؤقت] تم إيقاف نسخة ({HAWQALA_TEXT_AR} - المعيقلي) حسب الإعدادات.", flush=True)
        return h1, None

    print(f"\n♻️ [{HAWQALA_TEXT_AR} 🌖] مشاركة نفس الشرائح والمؤثرات للآيات ({chosen['start']}-{end_ay})...", flush=True)
    ayah_nums = [s["ayah"] for s in ayah_segs_m]
    segs_h, _ = _prepare_ayahs(surah, chosen["start"], end_ay, "muaiqly", args.target_dur, work_dir, chosen["category"], True, "hawqala", gemini, forced_ayah_nums=ayah_nums)
    total_h = sum(s["dur"] for s in segs_h) + tail_pad
    by_ay_m = {s["ayah"]: s["dur"] for s in segs_m}
    by_ay_h = {s["ayah"]: s["dur"] for s in segs_h}
    ayah_segs_h = [s for s in segs_h if not s.get("is_istiadha")]
    for sg_m, sg_h in zip(ayah_segs_m, ayah_segs_h): sg_h["theme"] = sg_m["theme"]

    timeline_h = []
    for b_idx, (pl, entries) in enumerate(per_block_clips):
        is_last = (b_idx == len(per_block_clips) - 1)
        if pl.get("is_istiadha"):
            b_dur_h = by_ay_h.get(0, pl["dur"])
        else:
            ays = [int(x) for x in pl["ayah_label"].split(",") if x.isdigit()]
            if len(ays) > 1:
                b_dur_h = sum(by_ay_h.get(a, 4.0) for a in ays)
            else:
                ay_i = ays[0] if ays else pl["ayah"]
                m_base = max(0.5, by_ay_m.get(ay_i, pl["dur"]))
                b_dur_h = by_ay_h.get(ay_i, pl["dur"]) * (pl["dur"] / m_base)
            if is_last: b_dur_h += tail_pad
        for ent in entries:
            timeline_h.append({**ent, "dur": max(0.8, b_dur_h / len(entries)), "ayah_label": pl["ayah_label"]})
    diff_h = total_h - sum(t["dur"] for t in timeline_h)
    if timeline_h: timeline_h[-1]["dur"] = max(1.0, timeline_h[-1]["dur"] + diff_h)

    h2 = _render_reel("hawqala", f"{HAWQALA_TEXT_AR} 🌖", surah, s_name, chosen["start"], end_ay, "muaiqly", segs_h, timeline_h, total_h, ayah_segs_h, chosen["id"], args, work_dir, out_hawqala, sfx_cache, gemini)
    return h1, h2


def _auto_tag_manual_bridge(video_path: Path, raw_cap: str) -> dict | None:
    if api_bank_worker is not None and hasattr(api_bank_worker, "_GEMINI"): return api_bank_worker._GEMINI.auto_tag_manual_clip(video_path, raw_cap)
    return None


def main():
    global_t0 = time.time()
    p = argparse.ArgumentParser()
    p.add_argument("--preset", default="auto"); p.add_argument("--reciter", default="auto"); p.add_argument("--surah", type=int, default=0); p.add_argument("--start-ayah", type=int, default=0)
    p.add_argument("--target-dur", type=float, default=60.0); p.add_argument("--sfx-vol", type=float, default=0.09); p.add_argument("--skip-bank", action="store_true")
    p.add_argument("--only-malak", action="store_true"); p.add_argument("--out-prefix", default="daily_quran_reel"); p.add_argument("--out", default=""); args = p.parse_args()

    state, gemini = _load_daily_state(), _GeminiPoolClient()
    deapi_k, hf_toks = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip(), (api_bank_worker._parse_hf_tokens() if api_bank_worker else [])
    ai_ctx = {"enabled": bool(api_bank_worker and (deapi_k or hf_toks)), "deapi_key": deapi_k, "hf_tokens": hf_toks, "exhausted_tokens": set(), "dead_spaces": set(), "drawn": 0, "max_draws": 12, "t0": time.time()}
    print(f"🤖 Gemini: {len(gemini.keys)} | 🎨 الرسم: {'مفعل' if ai_ctx['enabled'] else 'معطل'} (deAPI={bool(deapi_k)}, HF×{len(hf_toks)}) | 🔊 المؤثرات: {int(args.sfx_vol*100)}%", flush=True)

    auto_rec = not (args.reciter and args.reciter != "auto" and args.reciter in RECITERS)
    if not auto_rec: malak_rec = args.reciter
    else:
        non_m = [r for r in RECITER_ROTATION_ORDER if r != "muaiqly"]
        ri = int(state.get("reciter_idx", 0)) % len(non_m); malak_rec = non_m[ri]; state["reciter_idx"] = (ri + 1) % len(non_m)
    pm = _pick_passage(args, state, "used_passages"); _save_daily_state(state)

    bank_state, bank_md5s, bank_stock_ids = {"clips": {}}, set(), set()
    if not args.skip_bank and telegram_bank is not None:
        try:
            telegram_bank.sync_from_bot_updates(prune_deleted=True, auto_tagger=_auto_tag_manual_bridge)
            bank_state = telegram_bank.load_bank_state(); _, bank_md5s, bank_stock_ids = telegram_bank.get_used_media_fingerprints()
            print(f"📦 بنك تلجرام: {len(bank_state.get('clips', {}))} وسم | {len(bank_md5s)} بصمة.", flush=True)
        except Exception as e: print(f"⚠️ تعذر مزامنة البنك: {e}", flush=True)

    prefix, out_dir, work_dir = (Path(args.out).stem if args.out else args.out_prefix), (Path(args.out).parent if args.out else Path(".")), Path(tempfile.mkdtemp(prefix="quran_daily_"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        uu, ui, run_used_fids, stock_hist_fids, uh, sc = set(), set(bank_stock_ids), set(), set(state.get("used_fids", [])), set(state.get("used_hashes", [])), {}
        h1, h2 = _build_shared_pair(pm, malak_rec, auto_rec, args, work_dir, out_dir / f"{prefix}_malak.mp4", out_dir / f"{prefix}_hawqala.mp4", bank_state, sc, gemini, ai_ctx, uu, ui, run_used_fids, stock_hist_fids, uh, bank_md5s, state, global_t0)
        st = _load_daily_state(); st["history"] = (st["history"] + [h for h in (h1, h2) if h])[-80:]
        st["used_fids"] = list(dict.fromkeys(st.get("used_fids", []) + sorted(stock_hist_fids)))[-36:]
        st["used_hashes"] = list(dict.fromkeys(st.get("used_hashes", []) + sorted(uh)))[-48:]; _save_daily_state(st)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
        if api_bank_worker is not None: shutil.rmtree(api_bank_worker.WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
