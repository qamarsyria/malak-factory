"""
apply_rvc_to_quran.py — تطبيق البصمات الصوتية لتغيير جرس القارئ مع الحفاظ الكامل على الحروف والمدود والتجويد
- يحفظ المقام والمدود 100% عبر RVC_MY_PITCH=0 و RVC_TEMPO_SLOW=1.00 (بدون تغيير تردد أو تمطيط).
- يوقف استبدال المخارج الأجنبية عبر index_rate=0.00 ويرفع protect=0.50 لحماية الحروف المهموسة والساكنة.
- يحترم ENABLE_ADHKAR_RVC ويزيل اسم القارئ من _meta.json تلقائياً (HIDE_RECITER_NAME=1 افتراضياً).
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
import time
import wave
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

RVC_DIR = _REPO_ROOT / "rvc"
AYAH_LIBRARY = _REPO_ROOT / "data" / "libraries" / "ayah-library.json.gz"
TARGET_SR = 48000
GAP_SEC = 0.20

CLEAN_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_CLEAN_RATIO", "0.30"))))
MALAK_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_MALAK_RATIO", "0.05"))))
ORIG_VOICE_RATIO = max(0.0, round(1.0 - CLEAN_VOICE_RATIO - MALAK_VOICE_RATIO, 4))
RVC_TEMPO_SLOW = max(0.65, min(1.0, float(os.getenv("RVC_TEMPO_SLOW", "1.00"))))
DEFAULT_PITCH_SPEC = os.getenv("RVC_MY_PITCH", "0").strip()
DEFAULT_MALAK_PITCH_SPEC = os.getenv("RVC_MALAK_PITCH", "6").strip()

TONE_ROUTER_ENABLED = os.getenv("RVC_TONE_ROUTER", "0") == "1"
ENABLE_ADHKAR_RVC = os.getenv("ENABLE_ADHKAR_RVC", "1") == "1"
FORCE_RVC_VOICE = os.getenv("FORCE_RVC_VOICE", "auto_by_tone").strip().lower()
HIDE_RECITER_NAME = os.getenv("HIDE_RECITER_NAME", "1") == "1"

TONE_PROFILES = {
    "wrath": {
        "label": "🔥 غضب ووعيد",
        "model": "g_charon.pth",
        "index": "g_charon.index",
        "target_hz": 126.0,
        "index_rate": 0.00,
        "protect": 0.50,
        "echo": "apad=pad_dur=0.45,aecho=0.90:0.90:80|160:0.13|0.06,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95",
    },
    "khushu": {
        "label": "🤲 خشوع وتضرع",
        "model": "g_algieba.pth",
        "index": "g_algieba.index",
        "target_hz": 136.0,
        "index_rate": 0.00,
        "protect": 0.50,
        "echo": "apad=pad_dur=0.45,aecho=0.90:0.90:75|150:0.13|0.06,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95",
    },
    "serenity": {
        "label": "🌿 سكينة ورحمة",
        "model": "g_algieba.pth",
        "index": "g_algieba.index",
        "target_hz": 142.0,
        "index_rate": 0.00,
        "protect": 0.50,
        "echo": "apad=pad_dur=0.40,aecho=0.90:0.90:60|120:0.09|0.04,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95",
    },
    "narration": {
        "label": "📖 سرد واتزان",
        "model": "g_orus.pth",
        "index": "g_orus.index",
        "target_hz": 136.0,
        "index_rate": 0.00,
        "protect": 0.50,
        "echo": "apad=pad_dur=0.40,aecho=0.90:0.90:65|135:0.10|0.04,loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95",
    },
}

_NATURAL_HZ_BY_VOICE = {
    "charon": 126.0,
    "algieba": 140.0,
    "orus": 134.0,
}

_AYAH_TEXT_CACHE: dict[str, str] = {}
_RVC_ENGINE = {
    "failed": False,
    "sf": None,
    "cfg": None,
    "VC_cls": None,
    "vcs": {},
}


def get_dur(path: Path) -> float:
    r = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        capture_output=True, text=True,
    )
    try:
        return round(float(r.stdout.strip()), 3)
    except Exception:
        return 0.0


def _ensure_rvc_assets():
    rmvpe_src = RVC_DIR / "assets" / "rmvpe" / "rmvpe.pt"
    rmvpe_root = RVC_DIR / "rmvpe.pt"
    if rmvpe_src.exists() and not rmvpe_root.exists():
        try:
            rmvpe_root.symlink_to(rmvpe_src)
        except Exception:
            shutil.copy2(rmvpe_src, rmvpe_root)


def _resolve_malak_model() -> tuple[str, str, str] | None:
    rel_w = "assets/weights/malak.pth"
    if (RVC_DIR / rel_w).exists():
        idx = "malak.index" if (RVC_DIR / "malak.index").exists() else ""
        return "malak.pth", rel_w, idx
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

            orig_cwd = os.getcwd()
            orig_argv = sys.argv[:]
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

            _RVC_ENGINE["cfg"] = cfg
            _RVC_ENGINE["VC_cls"] = VC
            _RVC_ENGINE["sf"] = sf
            print("   ⚡ تم تحميل مكتبة RVC بنجاح.", flush=True)

        orig_cwd = os.getcwd()
        try:
            os.chdir(str(RVC_DIR))
            vc = _RVC_ENGINE["VC_cls"](_RVC_ENGINE["cfg"])
            vc.get_vc(model_filename)
        finally:
            os.chdir(orig_cwd)

        _RVC_ENGINE["vcs"][model_filename] = vc
        print(f"   ⚡ تم تثبيت موديل ({model_filename}) في الذاكرة.", flush=True)
        return vc, _RVC_ENGINE["sf"]
    except Exception as e:
        print(f"   ⚠️ تعذر التحميل المباشر لـ RVC ({str(e)[:140]}) — استخدام CLI الاحتياطي.", flush=True)
        _RVC_ENGINE["failed"] = True
        return None, None


def run_rvc_cli(
    in_wav: Path,
    out_wav: Path,
    model_rel: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(RVC_DIR)
    env["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"

    if out_wav.exists():
        out_wav.unlink()

    cli_script = "infer/cli.py" if (RVC_DIR / "infer" / "cli.py").exists() else "tools/infer_cli.py"
    cmd = [
        sys.executable, cli_script,
        "--model", model_rel,
        "--input", str(in_wav.resolve()),
        "--output", str(out_wav.resolve()),
        "--index", index_rel,
        "--f0-method", "rmvpe",
        "--pitch", str(pitch),
        "--protect", str(protect),
        "--index-rate", str(index_rate),
        "--rms-mix-rate", str(rms_mix),
    ]
    res = subprocess.run(cmd, cwd=str(RVC_DIR), env=env, capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size < 1000:
        raise RuntimeError(f"❌ فشل RVC ({model_rel}): {res.stderr[-500:]}")


def run_rvc_fast(
    in_wav: Path,
    out_wav: Path,
    model_filename: str,
    model_rel: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    vc, sf = _get_inprocess_rvc(model_filename)
    if vc is not None and sf is not None:
        idx_abs = str((RVC_DIR / index_rel).resolve()) if (index_rel and index_rate > 0.0) else ""
        sig = inspect.signature(vc.vc_single)
        all_vals = {
            "sid": 0,
            "input_audio_path": str(in_wav.resolve()),
            "input_audio": str(in_wav.resolve()),
            "audio_path": str(in_wav.resolve()),
            "f0_up_key": int(pitch),
            "pitch": int(pitch),
            "f0_file": None,
            "f0_method": "rmvpe",
            "file_index": idx_abs,
            "file_index2": idx_abs,
            "index_rate": float(index_rate),
            "filter_radius": 3,
            "resample_sr": 0,
            "tgt_sr": 0,
            "rms_mix_rate": float(rms_mix),
            "protect": float(protect),
        }
        call_kw = {k: all_vals[k] for k in sig.parameters if k in all_vals}

        orig_cwd = os.getcwd()
        try:
            os.chdir(str(RVC_DIR))
            _, tgt_opt = vc.vc_single(**call_kw)
            if isinstance(tgt_opt, (tuple, list)) and len(tgt_opt) == 2 and tgt_opt[1] is not None:
                tgt_sr, audio_opt = tgt_opt
                sf.write(str(out_wav.resolve()), audio_opt, int(tgt_sr))
                if out_wav.exists() and out_wav.stat().st_size >= 1000:
                    return
        except Exception as e:
            print(
                f"   ⚠️ تعذر استدعاء vc_single ({model_filename}: {str(e)[:140]}) — التبديل إلى CLI.",
                flush=True,
            )
            _RVC_ENGINE["failed"] = True
        finally:
            os.chdir(orig_cwd)

    run_rvc_cli(in_wav, out_wav, model_rel, index_rel if index_rate > 0.0 else "", pitch, protect, index_rate, rms_mix)


def _run_rvc_chunked(
    in_wav: Path,
    out_wav: Path,
    model_filename: str,
    model_rel: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    dur = get_dur(in_wav)
    if dur <= 16.0:
        run_rvc_fast(in_wav, out_wav, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)
        return

    chunk_dir = out_wav.parent / f"{out_wav.stem}_parts"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(in_wav),
                "-f", "segment", "-segment_time", "14",
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le",
                str(chunk_dir / "part_%03d.wav"),
            ],
            check=True, capture_output=True, timeout=60,
        )
        parts = sorted(chunk_dir.glob("part_*.wav"))
        out_parts: list[Path] = []
        for idx, p in enumerate(parts):
            if get_dur(p) < 0.35:
                continue
            po = chunk_dir / f"out_{idx:03d}.wav"
            run_rvc_fast(p, po, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)
            out_parts.append(po)
        if not out_parts:
            run_rvc_fast(in_wav, out_wav, model_filename, model_rel, index_rel, pitch, protect, index_rate, rms_mix)
            return
        cat_txt = chunk_dir / "concat.txt"
        cat_txt.write_text("\n".join(f"file '{x.resolve()}'" for x in out_parts), encoding="utf-8")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                "-i", str(cat_txt), "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
            ],
            check=True, capture_output=True, timeout=60,
        )
    finally:
        shutil.rmtree(chunk_dir, ignore_errors=True)


def _parse_my_pitch(raw_spec: str, audio_for_f0: Path, default_val: int = 0, target_hz: float = 136.0) -> int:
    s = (raw_spec or str(default_val)).strip().lower()
    if s == "auto":
        auto_pitch = default_val
        try:
            import librosa
            import numpy as np
            y, _sr = librosa.load(str(audio_for_f0), sr=24000, duration=25.0)
            f0, voiced_flag, _ = librosa.pyin(y, fmin=75.0, fmax=420.0, sr=24000)
            f0_voiced = f0[voiced_flag]
            f0_voiced = f0_voiced[f0_voiced >= 75.0]
            if len(f0_voiced) > 0:
                input_hz = float(np.median(f0_voiced))
                auto_pitch = round(12 * math.log2(target_hz / input_hz))
                print(f"   🎯 تحليل طبقة الصوت: {input_hz:.1f} Hz → الهدف {target_hz:.0f} Hz | Auto={auto_pitch:+d}", flush=True)
        except Exception as e:
            print(f"   ⚠️ تعذر التحليل التلقائي ({e}) — استخدام {default_val}", flush=True)
        max_shift = 2 if target_hz < 165.0 else 6
        return max(-max_shift, min(max_shift, auto_pitch))

    val = int(re.sub(r"[^0-9\-+]", "", s))
    return max(-12, min(12, val))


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
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    t = t.replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _classify_tone_keyword(text: str, stype: str) -> str:
    norm = _normalize_ar(text)
    if any(w in norm for w in (
        "عذاب", "جهنم", "سقر", "الحطمه", "الجحيم", "لظى", "الهاويه",
        "ويل ل", "فويل", "فذوقوا", "بطش", "غضب", "لعنهم", "اهلكنا",
        "دمرنا", "نكال", "ساءت مصيرا", "بئس المصير", "رجز", "انتقام",
        "كيد الكافرين", "موهن كيد", "عقاب", "يخزي", "أليم",
    )):
        return "wrath"
    if stype == "adhkar" or any(w in norm for w in (
        "اللهم", "ربنا", "يا حي", "يا قيوم", "استغفر", "اعوذ بك",
        "تبت اليك", "اغفر", "ارحمنا", "اعف عني", "برحمتك استغيث",
    )):
        return "khushu"
    if any(w in norm for w in (
        "الجنه", "رحمه", "رحيم", "غفور", "بشرى", "مغفره", "سلام",
        "طمأنينه", "سبحان", "الحمد لله", "نعيم", "رضوان", "جنات", "انهار",
    )):
        return "serenity"
    return "narration" if stype == "quran" else "khushu"


def _classify_tone(text: str, stype: str, label: str = "") -> str:
    if not text.strip():
        return "khushu" if stype == "adhkar" else "narration"

    prompt = (
        "صنّف النبرة الصوتية الأنسب لقراءة النص الشرعي التالي إلى واحد فقط من أربع فئات:\n"
        "- wrath: غضب إلهي، وعيد، تهديد، عذاب، أهوال جهنم، عقاب، إذلال الكافرين.\n"
        "- khushu: خشوع، تضرع، دعاء، استغفار، توبة، ذكر ومناجاة.\n"
        "- serenity: سكينة، رحمة، بشارة، جنة، طمأنينة، تسبيح هادئ.\n"
        "- narration: سرد قصصي قرآني، أحكام عامة، موعظة متزنة.\n\n"
        f"النوع: {stype} ({label})\n"
        f"النص:\n{text[:900]}\n\n"
        'أعد JSON فقط: {"tone": "wrath|khushu|serenity|narration"}'
    )

    try:
        from gemini_tts_pool import get_pool
        from model_discovery import discover_and_cache
        from utilities import get_breaker

        pool = get_pool()
        breaker = get_breaker()
        models = []
        for raw_m in (discover_and_cache(force=False) or []):
            cm = raw_m.removeprefix("models/").strip()
            if cm and "tts" not in cm.lower() and "image" not in cm.lower() and cm not in models:
                models.append(cm)
        for fb in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            if fb not in models:
                models.append(fb)

        for model in models[:6]:
            if breaker.is_open(f"model:{model}"):
                continue
            use_thinking = True
            use_temperature = True
            tries = 0
            dead_skips = 0
            while tries < 2 and dead_skips < 15:
                key = pool.get_current()
                if not key:
                    break
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
                gen_cfg: dict = {"maxOutputTokens": 256, "responseMimeType": "application/json"}
                if use_temperature:
                    gen_cfg["temperature"] = 0.05
                if use_thinking:
                    ml = model.lower()
                    if any(x in ml for x in ("gemini-3", "gemini-4")):
                        gen_cfg["thinkingConfig"] = {"thinkingLevel": "minimal"}
                    elif "gemini-2.5" in ml:
                        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}

                r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}, timeout=(10, 25))
                if r.status_code == 200:
                    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text"))
                    s, e = txt.find("{"), txt.rfind("}")
                    if s != -1 and e > s:
                        tone = str(json.loads(txt[s:e + 1]).get("tone", "")).strip().lower()
                        if tone in TONE_PROFILES:
                            return tone
                    break
                elif r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    pool.mark_dead(f"HTTP {r.status_code}")
                    dead_skips += 1
                    continue
                elif r.status_code == 400:
                    low_err = r.text.lower()
                    if use_thinking and "thinking" in low_err:
                        use_thinking = False
                        continue
                    if use_temperature and ("temperature" in low_err or "sampling" in low_err):
                        use_temperature = False
                        continue
                    breaker.record_failure(f"model:{model}")
                    break
                elif r.status_code == 429:
                    pool.mark_failed(45)
                    tries += 1
                    time.sleep(1.0)
                    continue
                else:
                    breaker.record_failure(f"model:{model}")
                    break
    except Exception:
        pass

    return _classify_tone_keyword(text, stype)


def _resolve_model_for_tone(tone: str) -> tuple[str, str, str, dict]:
    prof = dict(TONE_PROFILES.get(tone, TONE_PROFILES["narration"]))

    if FORCE_RVC_VOICE in _NATURAL_HZ_BY_VOICE:
        cand_model = f"g_{FORCE_RVC_VOICE}.pth"
        cand_idx = f"g_{FORCE_RVC_VOICE}.index"
        prof["target_hz"] = _NATURAL_HZ_BY_VOICE[FORCE_RVC_VOICE]
    else:
        cand_model = prof["model"]
        cand_idx = prof["index"]

    if (RVC_DIR / "assets" / "weights" / cand_model).exists():
        idx_rel = cand_idx if (RVC_DIR / cand_idx).exists() else ""
        return cand_model, f"assets/weights/{cand_model}", idx_rel, prof

    for fallback_name in ("g_algieba.pth", "g_charon.pth", "g_orus.pth", "clean.pth"):
        if (RVC_DIR / "assets" / "weights" / fallback_name).exists():
            fb_idx = fallback_name.replace(".pth", ".index")
            idx_rel = fb_idx if (RVC_DIR / fb_idx).exists() else ("clean.index" if (RVC_DIR / "clean.index").exists() else "")
            return fallback_name, f"assets/weights/{fallback_name}", idx_rel, prof

    raise RuntimeError("❌ لا توجد أي بصمة RVC محمّلة في assets/weights/")


def _postprocess_rvc_track(raw_wav: Path, dry_out: Path, tempo_fast: float):
    tempo_prefix = f"atempo={tempo_fast:.6f}," if abs(tempo_fast - 1.0) > 0.001 else ""
    clarity_chain = (
        f"{tempo_prefix}"
        "highpass=f=70,lowpass=f=15000,"
        "equalizer=f=240:t=q:w=1.5:g=-2.0,"
        "equalizer=f=2800:t=q:w=1.3:g=2.5,"
        "equalizer=f=5000:t=q:w=1.2:g=2.0,"
        "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_wav), "-af", clarity_chain,
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(dry_out),
        ],
        check=True, capture_output=True,
    )


def _sync_tempo_filter(orig_dur: float, track_dur: float) -> str:
    if orig_dur > 0 and track_dur > 0 and abs(track_dur - orig_dur) > 0.015:
        sync_tempo = track_dur / orig_dur
        if 0.90 <= sync_tempo <= 1.10:
            return f"atempo={sync_tempo:.6f},"
    return ""


def convert_ayah_with_clean(
    in_48k: Path,
    out_wav: Path,
    pitch_spec: str = "0",
    malak_pitch_spec: str = "6",
    model_filename: str = "clean.pth",
    model_rel: str = "assets/weights/clean.pth",
    index_rel: str | None = None,
    target_hz: float = 136.0,
    index_rate: float = 0.00,
    protect: float = 0.50,
    echo_af: str | None = None,
):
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

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(in_48k),
            "-af", "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB,areverse",
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(trimmed_in),
        ],
        check=True, capture_output=True,
    )
    src_for_rvc = trimmed_in if get_dur(trimmed_in) >= 0.25 else in_48k

    tempo_slow = RVC_TEMPO_SLOW
    tempo_fast = 1.0 / tempo_slow
    pre_af = "highpass=f=65,lowpass=f=15500"
    if abs(tempo_slow - 1.0) > 0.001:
        pre_af += f",atempo={tempo_slow:.4f}"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_for_rvc), "-af", pre_af,
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(pre_cleaned),
        ],
        check=True, capture_output=True,
    )

    clean_pitch = _parse_my_pitch(pitch_spec, pre_cleaned, default_val=0, target_hz=target_hz)
    malak_pitch = _parse_my_pitch(malak_pitch_spec, pre_cleaned, default_val=6, target_hz=210.0)

    if malak_info is not None and MALAK_VOICE_RATIO > 0:
        print(
            f"   🎙️ تحويل المقطع (الأصلي={int(ORIG_VOICE_RATIO*100)}% "
            f"+ {model_filename}={int(CLEAN_VOICE_RATIO*100)}% [pitch={clean_pitch:+d} | idx={index_rate} | prot={protect}] "
            f"+ ملك={int(MALAK_VOICE_RATIO*100)}% [pitch={malak_pitch:+d}])...",
            flush=True,
        )
    else:
        eff_orig = max(0.0, round(1.0 - CLEAN_VOICE_RATIO, 4))
        print(
            f"   🎙️ تحويل المقطع ببصمة {model_filename} (الأصلي={int(eff_orig*100)}% "
            f"+ البصمة={int(CLEAN_VOICE_RATIO*100)}% [pitch={clean_pitch:+d} | idx={index_rate} | prot={protect}])...",
            flush=True,
        )

    _run_rvc_chunked(
        pre_cleaned, clean_raw,
        model_filename, model_rel, index_rel,
        clean_pitch, protect, index_rate, 0.10,
    )
    _postprocess_rvc_track(clean_raw, dry_clean, tempo_fast)

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_for_rvc),
            "-af", "highpass=f=65,lowpass=f=15500,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95",
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(orig_clean),
        ],
        check=True, capture_output=True,
    )
    orig_dur = get_dur(orig_clean)
    clean_align = _sync_tempo_filter(orig_dur, get_dur(dry_clean))

    if malak_info is not None and MALAK_VOICE_RATIO > 0:
        m_fname, m_rel, m_idx = malak_info
        _run_rvc_chunked(
            pre_cleaned, malak_raw,
            m_fname, m_rel, m_idx,
            malak_pitch, 0.50, 0.00, 0.10,
        )
        _postprocess_rvc_track(malak_raw, dry_malak, tempo_fast)
        malak_align = _sync_tempo_filter(orig_dur, get_dur(dry_malak))

        filter_complex = (
            f"[0:a]aresample={TARGET_SR}[orig];"
            f"[1:a]{clean_align}aresample={TARGET_SR}[rvc_clean];"
            f"[2:a]{malak_align}aresample={TARGET_SR}[rvc_malak];"
            f"[orig][rvc_clean][rvc_malak]amix=inputs=3:duration=first:"
            f"weights={ORIG_VOICE_RATIO} {CLEAN_VOICE_RATIO} {MALAK_VOICE_RATIO}:normalize=0,"
            f"alimiter=limit=0.95[mix]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(orig_clean), "-i", str(dry_clean), "-i", str(dry_malak),
                "-filter_complex", filter_complex, "-map", "[mix]",
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry),
            ],
            check=True, capture_output=True,
        )
    elif CLEAN_VOICE_RATIO >= 0.999:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(dry_clean),
                "-af", f"aresample={TARGET_SR},alimiter=limit=0.95",
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry),
            ],
            check=True, capture_output=True,
        )
    else:
        eff_orig = round(1.0 - CLEAN_VOICE_RATIO, 4)
        filter_complex = (
            f"[0:a]aresample={TARGET_SR}[orig];"
            f"[1:a]{clean_align}aresample={TARGET_SR}[rvc_clean];"
            f"[orig][rvc_clean]amix=inputs=2:duration=first:weights={eff_orig} {CLEAN_VOICE_RATIO}:normalize=0,"
            f"alimiter=limit=0.95[mix]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(orig_clean), "-i", str(dry_clean),
                "-filter_complex", filter_complex, "-map", "[mix]",
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(mixed_dry),
            ],
            check=True, capture_output=True,
        )

    dry_dur = get_dur(mixed_dry)
    echoed_tmp = out_wav.with_name(out_wav.stem + "_echo.wav")
    af_echo = echo_af or (
        "apad=pad_dur=0.45,"
        "aecho=0.90:0.90:75|150:0.12|0.05,"
        "loudnorm=I=-15:TP=-1.5:LRA=10,alimiter=limit=0.95"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mixed_dry), "-af", af_echo,
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(echoed_tmp),
        ],
        check=True, capture_output=True,
    )
    tot_dur = get_dur(echoed_tmp)
    tail_d = 0.45
    fade_start = max(dry_dur, tot_dur - tail_d)
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(echoed_tmp),
            "-af", f"afade=t=out:st={fade_start:.3f}:d={tail_d:.3f},afade=t=in:st=0:d=0.015",
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True, capture_output=True,
    )


def apply_rvc_to_episode(in_mp3: str, meta_json: str, out_mp3: str):
    in_path = Path(in_mp3).resolve()
    meta_path = Path(meta_json).resolve()
    out_path = Path(out_mp3).resolve()

    if not in_path.exists():
        raise RuntimeError(f"❌ ملف الصوت غير موجود: {in_path}")
    if not meta_path.exists():
        raise RuntimeError(f"❌ ملف meta غير موجود: {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    segments = meta.get("segments", [])
    pitch_spec = DEFAULT_PITCH_SPEC
    malak_pitch_spec = DEFAULT_MALAK_PITCH_SPEC

    work = Path(tempfile.mkdtemp(prefix="rvc_ep_"))
    try:
        master_wav = work / "master_48k.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(in_path),
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(master_wav),
            ],
            check=True, capture_output=True,
        )

        gap_wav = work / "gap.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r={TARGET_SR}:cl=mono",
                "-t", str(GAP_SEC), "-c:a", "pcm_s16le", str(gap_wav),
            ],
            check=True, capture_output=True,
        )

        wav_parts: list[Path] = []
        cursor = 0.0
        converted_count = 0

        with wave.open(str(master_wav), "rb") as wf:
            total_frames = wf.getnframes()
            sampwidth = wf.getsampwidth()
            nchannels = wf.getnchannels()
            framerate = wf.getframerate()

            seg_blocks = []
            for seg_idx, seg in enumerate(segments):
                chunks = [c for c in seg.get("chunks", []) if float(c.get("duration", 0)) > 0]
                if chunks:
                    seg_blocks.append((seg_idx, seg, chunks))

            flat_total = sum(len(ch) for _, _, ch in seg_blocks)
            flat_pos = 0

            for seg_idx, seg, chunks in seg_blocks:
                stype = seg.get("type", "")

                if TONE_ROUTER_ENABLED and ENABLE_ADHKAR_RVC and stype == "adhkar":
                    seg_dur = sum(float(c.get("duration", 0)) for c in chunks)
                    start_f = min(total_frames, max(0, int(round(cursor * framerate))))
                    flat_pos += len(chunks)
                    if flat_pos == flat_total:
                        end_f = total_frames
                    else:
                        end_f = min(total_frames, max(start_f, int(round((cursor + seg_dur) * framerate))))
                    cursor += seg_dur

                    wf.setpos(start_f)
                    raw_frames = wf.readframes(max(0, end_f - start_f))
                    slice_wav = work / f"slice_adhkar_{seg_idx}.wav"
                    with wave.open(str(slice_wav), "wb") as out_wf:
                        out_wf.setnchannels(nchannels)
                        out_wf.setsampwidth(sampwidth)
                        out_wf.setframerate(framerate)
                        out_wf.writeframes(raw_frames)

                    if get_dur(slice_wav) >= 0.50:
                        dhikr_txt = " ".join(str(c.get("text", "")) for c in chunks)
                        tone = _classify_tone(dhikr_txt, "adhkar", "أذكار")
                        m_fn, m_rel, m_idx, prof = _resolve_model_for_tone(tone)
                        print(f"   🎭 [أذكار] النبرة: {prof['label']} ({tone}) → {m_fn}", flush=True)
                        conv_wav = work / f"rvc_adhkar_{seg_idx}.wav"
                        convert_ayah_with_clean(
                            slice_wav, conv_wav,
                            pitch_spec=pitch_spec,
                            malak_pitch_spec=malak_pitch_spec,
                            model_filename=m_fn,
                            model_rel=m_rel,
                            index_rel=m_idx,
                            target_hz=prof["target_hz"],
                            index_rate=prof["index_rate"],
                            protect=prof["protect"],
                            echo_af=prof["echo"],
                        )
                        wav_parts.extend([conv_wav, gap_wav])
                        new_total = round(get_dur(conv_wav) + GAP_SEC, 3)
                        old_total = max(0.01, seg_dur)
                        acc = 0.0
                        for ci, c in enumerate(chunks):
                            if ci < len(chunks) - 1:
                                nd = round(float(c["duration"]) * (new_total / old_total), 3)
                                c["duration"] = nd
                                acc += nd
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
                    if flat_pos == flat_total:
                        end_f = total_frames
                    else:
                        end_f = min(total_frames, max(start_f, int(round((cursor + c_dur) * framerate))))
                    cursor += c_dur

                    wf.setpos(start_f)
                    raw_frames = wf.readframes(max(0, end_f - start_f))
                    slice_wav = work / f"slice_{seg_idx}_{flat_pos}.wav"
                    with wave.open(str(slice_wav), "wb") as out_wf:
                        out_wf.setnchannels(nchannels)
                        out_wf.setsampwidth(sampwidth)
                        out_wf.setframerate(framerate)
                        out_wf.writeframes(raw_frames)

                    if stype == "quran" and get_dur(slice_wav) >= 0.35:
                        conv_wav = work / f"rvc_{seg_idx}_{flat_pos}.wav"
                        if TONE_ROUTER_ENABLED:
                            s_num = int(chunk.get("surah") or seg.get("surah") or 0)
                            a_nums = chunk.get("ayah_numbers") or [chunk.get("ayah")] or seg.get("ayah_numbers") or []
                            a_nums = [int(x) for x in a_nums if str(x).isdigit()]
                            q_txt = _get_quran_text_for_tone(s_num, a_nums) if (s_num and a_nums) else ""
                            tone = _classify_tone(q_txt, "quran", str(chunk.get("text", "")))
                            m_fn, m_rel, m_idx, prof = _resolve_model_for_tone(tone)
                            print(f"   🎭 [{chunk.get('text', 'قرآن')}] النبرة: {prof['label']} ({tone}) → {m_fn}", flush=True)
                            convert_ayah_with_clean(
                                slice_wav, conv_wav,
                                pitch_spec=pitch_spec,
                                malak_pitch_spec=malak_pitch_spec,
                                model_filename=m_fn,
                                model_rel=m_rel,
                                index_rel=m_idx,
                                target_hz=prof["target_hz"],
                                index_rate=prof["index_rate"],
                                protect=prof["protect"],
                                echo_af=prof["echo"],
                            )
                        else:
                            convert_ayah_with_clean(
                                slice_wav, conv_wav,
                                pitch_spec=pitch_spec,
                                malak_pitch_spec=malak_pitch_spec,
                            )
                        wav_parts.extend([conv_wav, gap_wav])
                        chunk["duration"] = round(get_dur(conv_wav) + GAP_SEC, 3)
                        converted_count += 1
                    else:
                        wav_parts.append(slice_wav)
                        if flat_pos == flat_total:
                            real_tail = get_dur(slice_wav)
                            if real_tail >= 0.25:
                                chunk["duration"] = real_tail

        if not wav_parts:
            raise RuntimeError("❌ لم يُعثر على مقاطع صالحة للدمج.")

        concat_txt = work / "concat_rvc.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in wav_parts), encoding="utf-8")

        merged_wav = work / "merged_rvc.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(merged_wav),
            ],
            check=True, capture_output=True, timeout=300,
        )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(merged_wav),
                "-c:a", "libmp3lame", "-b:a", "128k", str(out_path),
            ],
            check=True, capture_output=True, timeout=300,
        )

        if HIDE_RECITER_NAME:
            for seg in segments:
                if isinstance(seg, dict):
                    seg["reciter"] = ""
                    for c in seg.get("chunks", []):
                        if isinstance(c, dict):
                            c["reciter"] = ""

        meta["total_duration"] = get_dur(out_path)
        chunks_sum = round(sum(float(c.get("duration", 0)) for s in segments for c in s.get("chunks", []) if float(c.get("duration", 0)) > 0), 3)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            f"✅ اكتمل تحويل RVC (نسبة البصمة {int(CLEAN_VOICE_RATIO*100)}%) على {converted_count} مقطع: "
            f"{out_path.name} (الصوت={meta['total_duration']:.2f}s | مجموع الميتا={chunks_sum:.2f}s)",
            flush=True,
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) < 4:
        print("الاستخدام: python apply_rvc_to_quran.py <audio.mp3> <meta.json> <out_rvc.mp3>")
        sys.exit(1)
    apply_rvc_to_episode(sys.argv[1], sys.argv[2], sys.argv[3])


if __name__ == "__main__":
    main()
