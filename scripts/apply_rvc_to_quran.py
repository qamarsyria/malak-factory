"""
apply_rvc_to_quran.py — تطبيق البصمات الصوتية على القرآن في اليوميات والقصص
- وضع R4 المعتمد (RVC_R4_MODE=1): g_orus (pitch=-3 | idx=0.20 | prot=0.15 | rms=0.45)
  + بوابة f0==0 الصارمة (>1400Hz) + تقطيع الآيات الطويلة عند الوقفات الحقيقية فقط + تسريع 1.05x بعد RVC.
- يتعرف تلقائياً على الاستعاذة قبل القرآن ويحوّلها بنفس بصمة R4.
"""

import gzip
import inspect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

RVC_DIR = _REPO_ROOT / "rvc"
AYAH_LIBRARY = _REPO_ROOT / "data" / "libraries" / "ayah-library.json.gz"
TARGET_SR = 48000
GAP_SEC = 0.20

RVC_R4_MODE = os.getenv("RVC_R4_MODE", "0").strip() == "1"
CLEAN_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_CLEAN_RATIO", "0.30"))))
MALAK_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_MALAK_RATIO", "0.05"))))
ORIG_VOICE_RATIO = max(0.0, round(1.0 - CLEAN_VOICE_RATIO - MALAK_VOICE_RATIO, 4))
RVC_TEMPO_SLOW = max(0.65, min(1.0, float(os.getenv("RVC_TEMPO_SLOW", "1.00"))))
DEFAULT_PITCH_SPEC = os.getenv("RVC_MY_PITCH", "-3" if RVC_R4_MODE else "0").strip()
DEFAULT_MALAK_PITCH_SPEC = os.getenv("RVC_MALAK_PITCH", "6").strip()
RVC_POST_TEMPO = max(0.90, min(1.15, float(os.getenv("RVC_POST_TEMPO", "1.05" if RVC_R4_MODE else "1.00"))))

TONE_ROUTER_ENABLED = os.getenv("RVC_TONE_ROUTER", "0") == "1"
ENABLE_ADHKAR_RVC = os.getenv("ENABLE_ADHKAR_RVC", "1") == "1"
FORCE_RVC_VOICE = os.getenv("FORCE_RVC_VOICE", "orus" if RVC_R4_MODE else "auto_by_tone").strip().lower()
HIDE_RECITER_NAME = os.getenv("HIDE_RECITER_NAME", "1") == "1"

TONE_PROFILES = {
    "wrath": {"label": "🔥 غضب ووعيد", "model": "g_charon.pth", "index": "g_charon.index", "target_hz": 126.0, "index_rate": 0.00, "protect": 0.50, "echo": "apad=pad_dur=0.45,aecho=0.90:0.90:80|160:0.13|0.06,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"},
    "khushu": {"label": "🤲 خشوع وتضرع", "model": "g_algieba.pth", "index": "g_algieba.index", "target_hz": 136.0, "index_rate": 0.00, "protect": 0.50, "echo": "apad=pad_dur=0.45,aecho=0.90:0.90:75|150:0.13|0.06,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"},
    "serenity": {"label": "🌿 سكينة ورحمة", "model": "g_algieba.pth", "index": "g_algieba.index", "target_hz": 142.0, "index_rate": 0.00, "protect": 0.50, "echo": "apad=pad_dur=0.40,aecho=0.90:0.90:60|120:0.09|0.04,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"},
    "narration": {"label": "📖 سرد واتزان", "model": "g_orus.pth", "index": "g_orus.index", "target_hz": 136.0, "index_rate": 0.00, "protect": 0.50, "echo": "apad=pad_dur=0.40,aecho=0.90:0.90:65|135:0.10|0.04,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"},
}
_NATURAL_HZ_BY_VOICE = {"charon": 126.0, "algieba": 140.0, "orus": 134.0}
_AYAH_TEXT_CACHE: dict[str, str] = {}
_RVC_ENGINE = {"failed": False, "sf": None, "cfg": None, "VC_cls": None, "vcs": {}}


def get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True,
    )
    try:
        return round(float(r.stdout.strip()), 3)
    except Exception:
        return 0.0


def _ensure_rvc_assets():
    for src_p, dst_p in (
        (RVC_DIR / "assets" / "rmvpe" / "rmvpe.pt", RVC_DIR / "rmvpe.pt"),
        (RVC_DIR / "assets" / "hubert" / "hubert_base.pt", RVC_DIR / "hubert_base.pt"),
    ):
        if src_p.exists() and not dst_p.exists():
            try:
                dst_p.symlink_to(src_p)
            except Exception:
                shutil.copy2(src_p, dst_p)


def _resolve_malak_model() -> tuple[str, str, str] | None:
    rel_w = "assets/weights/malak.pth"
    if (RVC_DIR / rel_w).exists():
        return "malak.pth", rel_w, ("malak.index" if (RVC_DIR / "malak.index").exists() else "")
    return None


def _get_inprocess_rvc(model_filename: str):
    if _RVC_ENGINE["failed"]:
        return None, None
    if model_filename in _RVC_ENGINE["vcs"]:
        return _RVC_ENGINE["vcs"][model_filename], _RVC_ENGINE["sf"]
    try:
        try:
            import faiss
            faiss.omp_set_num_threads(1)
        except Exception:
            pass
        import soundfile as sf
        if _RVC_ENGINE["VC_cls"] is None:
            _ensure_rvc_assets()
            os.environ["weight_root"] = str(RVC_DIR / "assets" / "weights")
            os.environ["index_root"] = str(RVC_DIR)
            os.environ["outside_index_root"] = str(RVC_DIR)
            os.environ["rmvpe_root"] = str(RVC_DIR / "assets" / "rmvpe")
            os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
            if str(RVC_DIR) not in sys.path:
                sys.path.insert(0, str(RVC_DIR))
            orig_cwd, orig_argv = os.getcwd(), sys.argv[:]
            try:
                os.chdir(str(RVC_DIR))
                sys.argv = ["rvc"]
                from configs.config import Config
                try:
                    from infer.vc.modules import VC
                except ImportError:
                    from infer.modules.vc.modules import VC
                cfg = Config()
            finally:
                sys.argv = orig_argv
                os.chdir(orig_cwd)
            _RVC_ENGINE["cfg"], _RVC_ENGINE["VC_cls"], _RVC_ENGINE["sf"] = cfg, VC, sf
        orig_cwd = os.getcwd()
        try:
            os.chdir(str(RVC_DIR))
            vc = _RVC_ENGINE["VC_cls"](_RVC_ENGINE["cfg"])
            vc.get_vc(model_filename)
        finally:
            os.chdir(orig_cwd)
        _RVC_ENGINE["vcs"][model_filename] = vc
        print(f"   ⚡ تم تثبيت بصمة ({model_filename}) في الذاكرة.", flush=True)
        return vc, _RVC_ENGINE["sf"]
    except Exception as e:
        print(f"   ⚠️ تعذر التحميل المباشر لـ RVC ({str(e)[:120]}) — استخدام CLI الاحتياطي.", flush=True)
        _RVC_ENGINE["failed"] = True
        return None, None


def run_rvc_cli(in_wav: Path, out_wav: Path, model_rel: str, index_rel: str, pitch: int, protect: float, index_rate: float, rms_mix: float):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(RVC_DIR)
    env["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    if out_wav.exists():
        out_wav.unlink()
    cli_script = "infer/cli.py" if (RVC_DIR / "infer" / "cli.py").exists() else "tools/infer_cli.py"
    cmd = [
        sys.executable, cli_script, "--model", model_rel,
        "--input", str(in_wav.resolve()), "--output", str(out_wav.resolve()),
        "--index", index_rel, "--f0-method", "rmvpe", "--pitch", str(pitch),
        "--protect", str(protect), "--index-rate", str(index_rate), "--rms-mix-rate", str(rms_mix),
    ]
    res = subprocess.run(cmd, cwd=str(RVC_DIR), env=env, capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size < 1000:
        raise RuntimeError(f"❌ فشل RVC ({model_rel}): {res.stderr[-400:]}")


def run_rvc_fast(in_wav: Path, out_wav: Path, model_filename: str, model_rel: str, index_rel: str, pitch: int, protect: float, index_rate: float, rms_mix: float):
    vc, sf = _get_inprocess_rvc(model_filename)
    if vc is not None and sf is not None:
        idx_abs = str((RVC_DIR / index_rel).resolve()) if (index_rel and index_rate > 0.0) else ""
        sig = inspect.signature(vc.vc_single)
        all_vals = {
            "sid": 0, "input_audio_path": str(in_wav.resolve()), "input_audio": str(in_wav.resolve()),
            "audio_path": str(in_wav.resolve()), "f0_up_key": int(pitch), "pitch": int(pitch),
            "f0_file": None, "f0_method": "rmvpe", "file_index": idx_abs, "file_index2": idx_abs,
            "index_rate": float(index_rate if idx_abs else 0.0), "filter_radius": 3,
            "resample_sr": 0, "tgt_sr": 0, "rms_mix_rate": float(rms_mix), "protect": float(protect),
        }
        call_kw = {k: all_vals[k] for k in sig.parameters if k in all_vals}
        orig_cwd = os.getcwd()
        try:
            os.chdir(str(RVC_DIR))
            _, tgt_opt = vc.vc_single(**call_kw)
            if isinstance(tgt_opt, (tuple, list)) and len(tgt_opt) == 2 and tgt_opt[1] is not None:
                sf.write(str(out_wav.resolve()), tgt_opt[1], int(tgt_opt[0]))
                if out_wav.exists() and out_wav.stat().st_size >= 1000:
                    return
        except Exception as e:
            print(f"   ⚠️ تعذر استدعاء vc_single ({str(e)[:120]}) — التبديل إلى CLI.", flush=True)
            _RVC_ENGINE["failed"] = True
        finally:
            os.chdir(orig_cwd)
    run_rvc_cli(in_wav, out_wav, model_rel, index_rel if index_rate > 0.0 else "", pitch, protect, index_rate, rms_mix)


def _find_real_pause_cuts(in_wav: Path, total_dur: float, min_chunk: float = 12.0, max_chunk: float = 28.0) -> list[float]:
    if total_dur <= max_chunk + 4.0:
        return []
    import numpy as np
    import soundfile as sf

    x, sr = sf.read(str(in_wav), dtype="float32")
    candidates: list[tuple[float, float]] = []
    for db_thr, min_d in ((-42, 0.18), (-37, 0.14), (-33, 0.11)):
        res = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(in_wav), "-af", f"silencedetect=noise={db_thr}dB:d={min_d}", "-f", "null", "-"],
            capture_output=True, text=True, timeout=30,
        )
        raw_text = res.stderr or ""
        starts = [float(m.group(1)) for m in re.finditer(r"silence_start:\s*([\d.]+)", raw_text)]
        ends = [float(m.group(1)) for m in re.finditer(r"silence_end:\s*([\d.]+)", raw_text)]
        for s_t, e_t in zip(starts, ends):
            mid = 0.5 * (s_t + e_t)
            if mid < 4.0 or mid > (total_dur - 4.0):
                continue
            i0, i1 = max(0, int((mid - 0.025) * sr)), min(len(x), int((mid + 0.025) * sr))
            if i1 > i0 and float(np.sqrt(np.mean(x[i0:i1] ** 2)) + 1e-10) < 0.022:
                candidates.append((mid, e_t - s_t))
        if candidates:
            break
    if not candidates:
        return []
    candidates.sort(key=lambda c: c[0])
    cuts, cur = [], 0.0
    while (total_dur - cur) > (max_chunk + 4.0):
        in_win = [c for c in candidates if (cur + min_chunk) <= c[0] <= (cur + max_chunk)]
        if not in_win:
            in_win = [c for c in candidates if (cur + 8.0) <= c[0] <= (cur + 35.0)]
        if not in_win:
            break
        best_mid, best_len = max(in_win, key=lambda c: (round(c[1], 2), -abs(c[0] - (cur + 18.0))))
        cuts.append(best_mid)
        cur = best_mid
        print(f"   ⏸️ نقطة وقف حقيقية للآية الطويلة عند {best_mid:.2f}ث (سكتة {best_len:.2f}ث)", flush=True)
    return cuts


def _run_rvc_at_pauses(in_wav: Path, out_wav: Path, model_filename: str, model_rel: str, index_rel: str, pitch: int, protect: float, index_rate: float, rms_mix: float):
    import numpy as np
    import soundfile as sf

    dur = get_dur(in_wav)
    cuts = _find_real_pause_cuts(in_wav, dur)
    if not cuts:
        run_rvc_fast(in_wav, out_wav, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)
        return

    x, sr = sf.read(str(in_wav), dtype="float32")
    bounds = [0] + [int(round(t * sr)) for t in cuts] + [len(x)]
    chunk_dir = out_wav.parent / f"{out_wav.stem}_parts"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    out_arrays = []
    try:
        for idx in range(len(bounds) - 1):
            sub_x = x[bounds[idx]:bounds[idx + 1]]
            p_in, p_out = chunk_dir / f"in_{idx:02d}.wav", chunk_dir / f"out_{idx:02d}.wav"
            sf.write(str(p_in), sub_x, sr)
            run_rvc_fast(p_in, p_out, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)
            y_out, y_sr = sf.read(str(p_out), dtype="float32")
            if y_sr != sr:
                p_48 = chunk_dir / f"out_{idx:02d}_48.wav"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p_out), "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(p_48)], check=True, timeout=30)
                y_out, _ = sf.read(str(p_48), dtype="float32")
            tlen = len(sub_x)
            y_out = np.pad(y_out, (0, tlen - len(y_out))) if len(y_out) < tlen else y_out[:tlen]
            out_arrays.append(y_out.astype(np.float32))
        sf.write(str(out_wav), np.concatenate(out_arrays), sr)
    finally:
        shutil.rmtree(chunk_dir, ignore_errors=True)


def _blend_strict_unvoiced(orig_w: Path, rvc_eq_w: Path, out_w: Path):
    import numpy as np
    import parselmouth
    import soundfile as sf
    from scipy import signal
    from scipy.ndimage import gaussian_filter1d

    SR = 48000
    x_o, _ = sf.read(str(orig_w), dtype="float32")
    x_r, _ = sf.read(str(rvc_eq_w), dtype="float32")
    n = len(x_o)
    x_r = np.pad(x_r, (0, n - len(x_r))) if len(x_r) < n else x_r[:n]

    hop, win = 240, 480
    n_fr = max(1, (n - win) // hop + 1)
    eo = np.array([np.sqrt(np.mean(x_o[i*hop : i*hop+win]**2) + 1e-10) for i in range(n_fr)])
    er = np.array([np.sqrt(np.mean(x_r[i*hop : i*hop+win]**2) + 1e-10) for i in range(n_fr)])
    if n_fr > 20:
        c = signal.correlate(er - er.mean(), eo - eo.mean(), mode="full")
        mid, max_sh = n_fr - 1, 6
        lag_fr = int(np.argmax(c[mid - max_sh : mid + max_sh + 1]) - max_sh)
        lag_s = lag_fr * hop
        if lag_s > 0:
            x_r = np.pad(x_r[lag_s:], (0, lag_s))[:n]
        elif lag_s < 0:
            x_r = np.pad(x_r, (-lag_s, 0))[:n]

    snd = parselmouth.Sound(str(orig_w))
    p_obj = snd.to_pitch(time_step=0.005, pitch_floor=75.0, pitch_ceiling=550.0)
    p_xs, p_f0 = p_obj.xs(), p_obj.selected_array["frequency"]
    fr_times = (np.arange(n_fr) * hop + win * 0.5) / float(SR)
    idx_p = np.clip(np.searchsorted(p_xs, fr_times), 0, max(0, len(p_f0) - 1))
    f0_fr = p_f0[idx_p] if len(p_f0) > 0 else np.ones(n_fr)

    sos_lo = signal.butter(4, [70.0, 550.0], btype="bandpass", fs=SR, output="sos")
    sos_hi = signal.butter(4, 1400.0, btype="highpass", fs=SR, output="sos")
    x_lo = signal.sosfiltfilt(sos_lo, x_o)
    x_hi = signal.sosfiltfilt(sos_hi, x_o)
    e_lo = np.array([np.sqrt(np.mean(x_lo[i*hop : i*hop+win]**2) + 1e-10) for i in range(n_fr)])
    e_hi = np.array([np.sqrt(np.mean(x_hi[i*hop : i*hop+win]**2) + 1e-10) for i in range(n_fr)])

    voiced_lo = e_lo[f0_fr > 0.0]
    med_lo = float(np.median(voiced_lo)) if len(voiced_lo) > 5 else (float(np.median(e_lo)) + 1e-6)
    pk_hi = float(np.percentile(e_hi, 98)) + 1e-6

    strict_unvoiced = ((f0_fr == 0.0) & (e_lo < 0.20 * med_lo) & (e_hi > 0.015 * pk_hi)).astype(np.float32)
    m_fr = np.clip(gaussian_filter1d(strict_unvoiced, sigma=1.0), 0.0, 1.0)
    m_samp = np.interp(np.arange(n), np.arange(n_fr) * hop + win * 0.5, m_fr).astype(np.float32)
    x_mix = np.clip(x_r * (1.0 - 0.45 * m_samp) + x_hi * (0.45 * m_samp), -0.98, 0.98).astype(np.float32)
    sf.write(str(out_w), x_mix, SR)


def _convert_segment_r4(in_48k: Path, out_wav: Path, model_filename: str, model_rel: str, index_rel: str, pitch: int, index_rate: float, protect: float, rms_mix: float, post_tempo: float):
    pre_1x = out_wav.with_name(out_wav.stem + "_r4_pre.wav")
    raw_rvc = out_wav.with_name(out_wav.stem + "_r4_raw.wav")
    eq_rvc = out_wav.with_name(out_wav.stem + "_r4_eq.wav")
    mix_w = out_wav.with_name(out_wav.stem + "_r4_mix.wav")

    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
         "-af", "areverse,silenceremove=start_periods=1:start_duration=0.10:start_threshold=-52dB,areverse,highpass=f=65,lowpass=f=15500,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95",
         "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(pre_1x)],
        check=True, capture_output=True, timeout=60,
    )
    src_in = pre_1x if get_dur(pre_1x) >= 0.30 else in_48k

    _run_rvc_at_pauses(src_in, raw_rvc, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)

    orig_dur, raw_dur = get_dur(src_in), get_dur(raw_rvc)
    sync_f = ""
    if orig_dur > 0 and raw_dur > 0 and abs(raw_dur - orig_dur) > 0.015:
        st_ratio = raw_dur / orig_dur
        if 0.90 <= st_ratio <= 1.10:
            sync_f = f"atempo={st_ratio:.6f},"

    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_rvc),
         "-af", f"{sync_f}highpass=f=70,lowpass=f=14500,equalizer=f=220:t=q:w=1.4:g=-1.5,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95",
         "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(eq_rvc)],
        check=True, capture_output=True, timeout=60,
    )

    _blend_strict_unvoiced(src_in, eq_rvc, mix_w)

    tempo_post_f = f"atempo={post_tempo:.3f}," if abs(post_tempo - 1.0) > 0.005 else ""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(mix_w),
         "-af", f"{tempo_post_f}aecho=0.90:0.90:80|160:0.12|0.05,loudnorm=I=-15:TP=-1.5:LRA=10,afade=t=in:st=0:d=0.020,apad=pad_dur=0.38",
         "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        check=True, capture_output=True, timeout=60,
    )


def _parse_my_pitch(raw_spec: str, audio_for_f0: Path, default_val: int = 0, target_hz: float = 136.0) -> int:
    s = (raw_spec or str(default_val)).strip().lower()
    if s == "auto":
        auto_pitch = default_val
        try:
            import librosa
            import numpy as np
            y, _sr = librosa.load(str(audio_for_f0), sr=24000, duration=25.0)
            f0, voiced_flag, _ = librosa.pyin(y, fmin=75.0, fmax=420.0, sr=24000)
            f0_v = f0[voiced_flag]
            f0_v = f0_v[f0_v >= 75.0]
            if len(f0_v) > 0:
                auto_pitch = round(12 * math.log2(target_hz / float(np.median(f0_v))))
        except Exception:
            pass
        max_shift = 2 if target_hz < 165.0 else 6
        return max(-max_shift, min(max_shift, auto_pitch))
    return max(-12, min(12, int(re.sub(r"[^0-9\-+]", "", s))))


def _load_ayah_texts_once():
    if _AYAH_TEXT_CACHE or not AYAH_LIBRARY.exists():
        return
    try:
        with gzip.open(AYAH_LIBRARY, "rt", encoding="utf-8") as f:
            for a in json.load(f):
                s = int(a.get("surah") or a.get("surah_number") or 0)
                v = int(a.get("ayah") or a.get("ayah_number") or 0)
                txt = (a.get("text") or "").strip()
                if s and v and txt:
                    _AYAH_TEXT_CACHE[f"{s}:{v}"] = txt
    except Exception:
        pass


def _get_quran_text_for_tone(surah: int, ayahs: list[int]) -> str:
    _load_ayah_texts_once()
    parts = []
    for a in ayahs:
        key = f"{surah}:{a}"
        txt = _AYAH_TEXT_CACHE.get(key, "")
        if not txt:
            try:
                r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{a}/quran-simple", timeout=10)
                if r.status_code == 200:
                    txt = (r.json().get("data", {}).get("text") or "").strip()
                    if txt:
                        _AYAH_TEXT_CACHE[key] = txt
            except Exception:
                pass
        if txt:
            parts.append(txt)
    return " ".join(parts).strip()


def _normalize_ar(text: str) -> str:
    t = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]", "", text or "")
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _classify_tone_keyword(text: str, stype: str) -> str:
    norm = _normalize_ar(text)
    if any(w in norm for w in ("عذاب", "جهنم", "سقر", "الحطمه", "الجحيم", "لظى", "الهاويه", "ويل ل", "فويل", "فذوقوا", "بطش", "غضب", "لعنهم", "اهلكنا", "دمرنا", "نكال", "ساءت مصيرا", "بئس المصير", "رجز", "انتقام", "عقاب")):
        return "wrath"
    if stype == "adhkar" or any(w in norm for w in ("اللهم", "ربنا", "يا حي", "يا قيوم", "استغفر", "اعوذ بك", "تبت اليك", "اغفر", "ارحمنا")):
        return "khushu"
    if any(w in norm for w in ("الجنه", "رحمه", "رحيم", "غفور", "بشرى", "مغفره", "سلام", "طمأنينه", "سبحان", "الحمد لله", "نعيم", "رضوان", "جنات")):
        return "serenity"
    return "narration" if stype == "quran" else "khushu"


def _classify_tone(text: str, stype: str, label: str = "") -> str:
    if not text.strip():
        return "khushu" if stype == "adhkar" else "narration"
    return _classify_tone_keyword(text, stype)


def _resolve_model_for_tone(tone: str) -> tuple[str, str, str, dict]:
    prof = dict(TONE_PROFILES.get(tone, TONE_PROFILES["narration"]))
    if FORCE_RVC_VOICE in _NATURAL_HZ_BY_VOICE:
        cand_model, cand_idx = f"g_{FORCE_RVC_VOICE}.pth", f"g_{FORCE_RVC_VOICE}.index"
        prof["target_hz"] = _NATURAL_HZ_BY_VOICE[FORCE_RVC_VOICE]
    else:
        cand_model, cand_idx = prof["model"], prof["index"]
    if (RVC_DIR / "assets" / "weights" / cand_model).exists():
        return cand_model, f"assets/weights/{cand_model}", (cand_idx if (RVC_DIR / cand_idx).exists() else ""), prof
    for fb in ("g_orus.pth", "g_algieba.pth", "g_charon.pth", "clean.pth"):
        if (RVC_DIR / "assets" / "weights" / fb).exists():
            fi = fb.replace(".pth", ".index")
            return fb, f"assets/weights/{fb}", (fi if (RVC_DIR / fi).exists() else ("clean.index" if (RVC_DIR / "clean.index").exists() else "")), prof
    raise RuntimeError("❌ لا توجد أي بصمة RVC محمّلة في assets/weights/")


def _postprocess_rvc_track(raw_wav: Path, dry_out: Path, tempo_fast: float):
    tp = f"atempo={tempo_fast:.6f}," if abs(tempo_fast - 1.0) > 0.001 else ""
    cf = (
        f"{tp}highpass=f=70,lowpass=f=15000,"
        "equalizer=f=240:t=q:w=1.5:g=-2.0,equalizer=f=2800:t=q:w=1.3:g=2.5,equalizer=f=5000:t=q:w=1.2:g=2.0,"
        "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95"
    )
    subprocess.run(["ffmpeg", "-y", "-i", str(raw_wav), "-af", cf, "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(dry_out)], check=True, capture_output=True)


def _sync_tempo_filter(orig_dur: float, track_dur: float) -> str:
    if orig_dur > 0 and track_dur > 0 and abs(track_dur - orig_dur) > 0.015:
        st = track_dur / orig_dur
        if 0.90 <= st <= 1.10:
            return f"atempo={st:.6f},"
    return ""


def convert_ayah_with_clean(in_48k: Path, out_wav: Path, pitch_spec: str = "0", malak_pitch_spec: str = "6", model_filename: str = "clean.pth", model_rel: str = "assets/weights/clean.pth", index_rel: str | None = None, target_hz: float = 136.0, index_rate: float = 0.00, protect: float = 0.50, echo_af: str | None = None):
    model_w = RVC_DIR / model_rel
    if not model_w.exists():
        raise RuntimeError(f"❌ ملف البصمة {model_filename} غير موجود في: {model_w}")
    if index_rel is None:
        index_rel = "clean.index" if (RVC_DIR / "clean.index").exists() else ""
    malak_info = _resolve_malak_model() if MALAK_VOICE_RATIO > 0 else None

    trimmed_in = out_wav.with_name(out_wav.stem + "_trim.wav")
    pre_cleaned = out_wav.with_name(out_wav.stem + "_pre.wav")
    clean_raw = out_wav.with_name(out_wav.stem + "_clean_raw.wav")
    dry_clean = out_wav.with_name(out_wav.stem + "_clean_dry.wav")
    malak_raw = out_wav.with_name(out_wav.stem + "_malak_raw.wav")
    dry_malak = out_wav.with_name(out_wav.stem + "_malak_dry.wav")
    orig_clean = out_wav.with_name(out_wav.stem + "_orig.wav")
    mixed_dry = out_wav.with_name(out_wav.stem + "_mix.wav")

    subprocess.run(["ffmpeg", "-y", "-i", str(in_48k), "-af", "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,areverse", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(trimmed_in)], check=True, capture_output=True)
    src_for_rvc = trimmed_in if get_dur(trimmed_in) >= 0.25 else in_48k

    tempo_slow = RVC_TEMPO_SLOW
    tempo_fast = 1.0 / tempo_slow
    pre_af = "highpass=f=65,lowpass=f=15500" + (f",atempo={tempo_slow:.4f}" if abs(tempo_slow - 1.0) > 0.001 else "")
    subprocess.run(["ffmpeg", "-y", "-i", str(src_for_rvc), "-af", pre_af, "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(pre_cleaned)], check=True, capture_output=True)

    clean_pitch = _parse_my_pitch(pitch_spec, pre_cleaned, default_val=0, target_hz=target_hz)
    malak_pitch = _parse_my_pitch(malak_pitch_spec, pre_cleaned, default_val=6, target_hz=210.0)

    _run_rvc_at_pauses(pre_cleaned, clean_raw, model_filename, model_rel, index_rel, clean_pitch, protect, index_rate, 0.10)
    _postprocess_rvc_track(clean_raw, dry_clean, tempo_fast)

    subprocess.run(["ffmpeg", "-y", "-i", str(src_for_rvc), "-af", "highpass=f=65,lowpass=f=15500,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(orig_clean)], check=True, capture_output=True)
    orig_dur = get_dur(orig_clean)
    clean_align = _sync_tempo_filter(orig_dur, get_dur(dry_clean))

    if malak_info is not None and MALAK_VOICE_RATIO > 0:
        m_fname, m_rel, m_idx = malak_info
        _run_rvc_at_pauses(pre_cleaned, malak_raw, m_fname, m_rel, m_idx, malak_pitch, 0.50, 0.00, 0.10)
        _postprocess_rvc_track(malak_raw, dry_malak, tempo_fast)
        malak_align = _sync_tempo_filter(orig_dur, get_dur(dry_malak))
        fc = f"[0:a]aresample={TARGET_SR}[orig];[1:a]{clean_align}aresample={TARGET_SR}[rc];[2:a]{malak_align}aresample={TARGET_SR}[rm];[orig][rc][rm]amix=inputs=3:duration=first:weights={ORIG_VOICE_RATIO} {CLEAN_VOICE_RATIO} {MALAK_VOICE_RATIO}:normalize=0,alimiter=limit=0.95[mix]"
        subprocess.run(["ffmpeg", "-y", "-i", str(orig_clean), "-i", str(dry_clean), "-i", str(dry_malak), "-filter_complex", fc, "-map", "[mix]", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry)], check=True, capture_output=True)
    elif CLEAN_VOICE_RATIO >= 0.999:
        subprocess.run(["ffmpeg", "-y", "-i", str(dry_clean), "-af", f"aresample={TARGET_SR},alimiter=limit=0.95", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry)], check=True, capture_output=True)
    else:
        eff_orig = round(1.0 - CLEAN_VOICE_RATIO, 4)
        fc = f"[0:a]aresample={TARGET_SR}[orig];[1:a]{clean_align}aresample={TARGET_SR}[rc];[orig][rc]amix=inputs=2:duration=first:weights={eff_orig} {CLEAN_VOICE_RATIO}:normalize=0,alimiter=limit=0.95[mix]"
        subprocess.run(["ffmpeg", "-y", "-i", str(orig_clean), "-i", str(dry_clean), "-filter_complex", fc, "-map", "[mix]", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry)], check=True, capture_output=True)

    dry_dur = get_dur(mixed_dry)
    echoed_tmp = out_wav.with_name(out_wav.stem + "_echo.wav")
    af_echo = echo_af or "apad=pad_dur=0.45,aecho=0.90:0.90:75|150:0.12|0.05,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"
    subprocess.run(["ffmpeg", "-y", "-i", str(mixed_dry), "-af", af_echo, "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(echoed_tmp)], check=True, capture_output=True)
    tot_dur = get_dur(echoed_tmp)
    fade_start = max(dry_dur, tot_dur - 0.45)
    subprocess.run(["ffmpeg", "-y", "-i", str(echoed_tmp), "-af", f"afade=t=out:st={fade_start:.3f}:d=0.450,afade=t=in:st=0:d=0.015", "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)], check=True, capture_output=True)


def apply_rvc_to_episode(in_mp3: str, meta_json: str, out_mp3: str):
    in_path, meta_path, out_path = Path(in_mp3).resolve(), Path(meta_json).resolve(), Path(out_mp3).resolve()
    if not in_path.exists() or not meta_path.exists():
        raise RuntimeError(f"❌ ملف مفقود: {in_path} / {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    segments = meta.get("segments", [])

    def _is_isti_seg(seg_obj: dict) -> bool:
        if seg_obj.get("is_istiadha"):
            return True
        ch = seg_obj.get("chunks") or []
        return (
            seg_obj.get("type") == "narration"
            and len(ch) == 1
            and "اعوذ بالله من الشيطان الرجيم" in _normalize_ar(str(ch[0].get("text", "")))
        )

    has_target = any(
        s.get("type") == "quran"
        or _is_isti_seg(s)
        or (ENABLE_ADHKAR_RVC and s.get("type") == "adhkar")
        for s in segments
    )
    if not has_target:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(in_path, out_path)
        print(f"ℹ️ لا توجد آيات قرآن في هذه الحلقة — نسخ الصوت الصافي مباشرة: {out_path.name}", flush=True)
        return

    work = Path(tempfile.mkdtemp(prefix="rvc_ep_"))
    try:
        master_wav = work / "master_48k.wav"
        subprocess.run(["ffmpeg", "-y", "-i", str(in_path), "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(master_wav)], check=True, capture_output=True)
        gap_wav = work / "gap.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r={TARGET_SR}:cl=mono", "-t", str(GAP_SEC), "-c:a", "pcm_s16le", str(gap_wav)], check=True, capture_output=True)

        wav_parts: list[Path] = []
        cursor = 0.0
        converted_count = 0

        r4_idx_rate = max(0.0, min(1.0, float(os.getenv("RVC_INDEX_RATE", "0.20"))))
        r4_protect = max(0.0, min(0.50, float(os.getenv("RVC_PROTECT", "0.15"))))
        r4_rms = max(0.0, min(1.0, float(os.getenv("RVC_RMS_MIX", "0.45"))))
        r4_pitch = max(-12, min(12, int(DEFAULT_PITCH_SPEC if DEFAULT_PITCH_SPEC.lstrip("+-").isdigit() else -3)))

        with wave.open(str(master_wav), "rb") as wf:
            total_frames, sampwidth, nchannels, framerate = wf.getnframes(), wf.getsampwidth(), wf.getnchannels(), wf.getframerate()
            seg_blocks = [(i, s, [c for c in s.get("chunks", []) if float(c.get("duration", 0)) > 0]) for i, s in enumerate(segments)]
            seg_blocks = [(i, s, ch) for i, s, ch in seg_blocks if ch]
            flat_total = sum(len(ch) for _, _, ch in seg_blocks)
            flat_pos = 0

            for seg_idx, seg, chunks in seg_blocks:
                stype = seg.get("type", "")
                is_human_isti = _is_isti_seg(seg)

                if TONE_ROUTER_ENABLED and ENABLE_ADHKAR_RVC and stype == "adhkar":
                    seg_dur = sum(float(c.get("duration", 0)) for c in chunks)
                    start_f = min(total_frames, max(0, int(round(cursor * framerate))))
                    flat_pos += len(chunks)
                    end_f = total_frames if flat_pos == flat_total else min(total_frames, max(start_f, int(round((cursor + seg_dur) * framerate))))
                    cursor += seg_dur
                    wf.setpos(start_f)
                    slice_wav = work / f"slice_adhkar_{seg_idx}.wav"
                    with wave.open(str(slice_wav), "wb") as owf:
                        owf.setnchannels(nchannels); owf.setsampwidth(sampwidth); owf.setframerate(framerate)
                        owf.writeframes(wf.readframes(max(0, end_f - start_f)))
                    if get_dur(slice_wav) >= 0.50:
                        tone = _classify_tone(" ".join(str(c.get("text", "")) for c in chunks), "adhkar", "أذكار")
                        m_fn, m_rel, m_idx, prof = _resolve_model_for_tone(tone)
                        conv_wav = work / f"rvc_adhkar_{seg_idx}.wav"
                        convert_ayah_with_clean(slice_wav, conv_wav, DEFAULT_PITCH_SPEC, DEFAULT_MALAK_PITCH_SPEC, m_fn, m_rel, m_idx, prof["target_hz"], prof["index_rate"], prof["protect"], prof["echo"])
                        wav_parts.extend([conv_wav, gap_wav])
                        new_total, old_total, acc = round(get_dur(conv_wav) + GAP_SEC, 3), max(0.01, seg_dur), 0.0
                        for ci, c in enumerate(chunks):
                            if ci < len(chunks) - 1:
                                nd = round(float(c["duration"]) * (new_total / old_total), 3); c["duration"] = nd; acc += nd
                            else:
                                c["duration"] = max(0.3, round(new_total - acc, 3))
                        converted_count += 1
                    else:
                        wav_parts.append(slice_wav)
                    continue

                for chunk in chunks:
                    c_dur = float(chunk.get("duration", 0))
                    start_f = min(total_frames, max(0, int(round(cursor * framerate))))
                    flat_pos += 1
                    end_f = total_frames if flat_pos == flat_total else min(total_frames, max(start_f, int(round((cursor + c_dur) * framerate))))
                    cursor += c_dur

                    wf.setpos(start_f)
                    slice_wav = work / f"slice_{seg_idx}_{flat_pos}.wav"
                    with wave.open(str(slice_wav), "wb") as owf:
                        owf.setnchannels(nchannels); owf.setsampwidth(sampwidth); owf.setframerate(framerate)
                        owf.writeframes(wf.readframes(max(0, end_f - start_f)))

                    if (stype == "quran" or is_human_isti) and get_dur(slice_wav) >= 0.35:
                        conv_wav = work / f"rvc_{seg_idx}_{flat_pos}.wav"
                        if RVC_R4_MODE:
                            m_fn, m_rel, m_idx, _ = _resolve_model_for_tone("narration")
                            print(f"   🎙️✨ [R4] تطبيق {m_fn} (pitch={r4_pitch:+d} | idx={r4_idx_rate:.2f} | prot={r4_protect:.2f} | rms={r4_rms:.2f} | {RVC_POST_TEMPO:.2f}x) على {'الاستعاذة' if is_human_isti else chunk.get('text', 'قرآن')}", flush=True)
                            _convert_segment_r4(slice_wav, conv_wav, m_fn, m_rel, m_idx, r4_pitch, r4_idx_rate, r4_protect, r4_rms, RVC_POST_TEMPO)
                            wav_parts.append(conv_wav)
                            chunk["duration"] = get_dur(conv_wav)
                        elif TONE_ROUTER_ENABLED:
                            s_num = int(chunk.get("surah") or seg.get("surah") or 0)
                            a_nums = [int(x) for x in (chunk.get("ayah_numbers") or [chunk.get("ayah")] or seg.get("ayah_numbers") or []) if str(x).isdigit()]
                            q_txt = _get_quran_text_for_tone(s_num, a_nums) if (s_num and a_nums) else ""
                            tone = _classify_tone(q_txt, "quran", str(chunk.get("text", "")))
                            m_fn, m_rel, m_idx, prof = _resolve_model_for_tone(tone)
                            convert_ayah_with_clean(slice_wav, conv_wav, DEFAULT_PITCH_SPEC, DEFAULT_MALAK_PITCH_SPEC, m_fn, m_rel, m_idx, prof["target_hz"], prof["index_rate"], prof["protect"], prof["echo"])
                            wav_parts.extend([conv_wav, gap_wav])
                            chunk["duration"] = round(get_dur(conv_wav) + GAP_SEC, 3)
                        else:
                            convert_ayah_with_clean(slice_wav, conv_wav, DEFAULT_PITCH_SPEC, DEFAULT_MALAK_PITCH_SPEC)
                            wav_parts.extend([conv_wav, gap_wav])
                            chunk["duration"] = round(get_dur(conv_wav) + GAP_SEC, 3)
                        converted_count += 1
                    else:
                        wav_parts.append(slice_wav)
                        if flat_pos == flat_total and get_dur(slice_wav) >= 0.25:
                            chunk["duration"] = get_dur(slice_wav)

        concat_txt = work / "concat_rvc.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in wav_parts), encoding="utf-8")
        merged_wav = work / "merged_rvc.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(merged_wav)], check=True, capture_output=True, timeout=300)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-i", str(merged_wav), "-c:a", "libmp3lame", "-b:a", "128k", str(out_path)], check=True, capture_output=True, timeout=300)

        if HIDE_RECITER_NAME:
            for seg in segments:
                if isinstance(seg, dict):
                    seg["reciter"] = ""
                    for c in seg.get("chunks", []):
                        if isinstance(c, dict):
                            c["reciter"] = ""

        meta["total_duration"] = get_dur(out_path)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ اكتمل تحويل RVC ({converted_count} مقطع | الصوت={meta['total_duration']:.2f}s)", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) < 4:
        print("الاستخدام: python apply_rvc_to_quran.py <audio.mp3> <meta.json> <out_rvc.mp3>")
        sys.exit(1)
    apply_rvc_to_episode(sys.argv[1], sys.argv[2], sys.argv[3])


if __name__ == "__main__":
    main()
