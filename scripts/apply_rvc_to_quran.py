"""
apply_rvc_to_quran.py — تطبيق البصمات الصوتية على آيات القرآن فقط في حلقات القصص
- النسب المضبوطة: 65% القارئ الأصلي + 30% بصمة clean.pth (pitch=-6) + 5% بصمة ملك malak.pth (pitch=+6).
- يحمّل محرك RVC (infer.vc.modules.VC / infer.modules.vc.modules) مرة واحدة في الذاكرة ويستدعي vc_single بالمعاملات الفعلية.
- يُبقي فقرات السرد (Gemini) كما هي بدون RVC للحفاظ على نقائها.
- يضيف صدى المسجد الهادئ ويحدّث مدد _meta.json لتبقى الترجمة والرسم العثماني متطابقة تماماً مع الصوت.
"""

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

_REPO_ROOT = Path(__file__).resolve().parent.parent
RVC_DIR = _REPO_ROOT / "rvc"
TARGET_SR = 48000
GAP_SEC = 0.20

CLEAN_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_CLEAN_RATIO", "0.30"))))
MALAK_VOICE_RATIO = max(0.0, min(1.0, float(os.getenv("RVC_MALAK_RATIO", "0.05"))))
ORIG_VOICE_RATIO = max(0.0, round(1.0 - CLEAN_VOICE_RATIO - MALAK_VOICE_RATIO, 4))
RVC_TEMPO_SLOW = max(0.65, min(1.0, float(os.getenv("RVC_TEMPO_SLOW", "0.75"))))
DEFAULT_PITCH_SPEC = os.getenv("RVC_MY_PITCH", "-6").strip()
DEFAULT_MALAK_PITCH_SPEC = os.getenv("RVC_MALAK_PITCH", "6").strip()

_RVC_ENGINE = {
    "failed": False,
    "sf": None,
    "cfg": None,
    "VC_cls": None,
    "vcs": {},  # model_filename -> initialized VC instance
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
    """يبحث عن ملف بصمة ملك (malak.pth + malak.index) المحمّل من المستودع أو GitHub Releases."""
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

    cmd = [
        sys.executable, "infer/cli.py",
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
        idx_abs = str((RVC_DIR / index_rel).resolve()) if index_rel else ""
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
                f"   ⚠️ تعذر استدعاء vc_single ({model_filename} | params={list(sig.parameters.keys())}: {str(e)[:120]}) — التبديل إلى CLI.",
                flush=True,
            )
            _RVC_ENGINE["failed"] = True
        finally:
            os.chdir(orig_cwd)

    run_rvc_cli(in_wav, out_wav, model_rel, index_rel, pitch, protect, index_rate, rms_mix)


def _parse_my_pitch(raw_spec: str, audio_for_f0: Path, default_val: int = -6) -> int:
    s = (raw_spec or str(default_val)).strip().lower()
    if s == "auto":
        auto_pitch = default_val
        try:
            import librosa
            import numpy as np
            y, _sr = librosa.load(str(audio_for_f0), sr=None)
            f0, voiced_flag, _ = librosa.pyin(y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"))
            f0_voiced = f0[voiced_flag]
            if len(f0_voiced) > 0:
                input_hz = float(np.median(f0_voiced))
                auto_pitch = round(12 * math.log2(125.0 / input_hz))
                print(f"   🎯 تحليل طبقة الصوت: {input_hz:.1f} Hz | Auto={auto_pitch}", flush=True)
        except Exception as e:
            print(f"   ⚠️ تعذر التحليل التلقائي ({e}) — استخدام {default_val}", flush=True)
        return max(-8, min(8, auto_pitch))

    val = int(re.sub(r"[^0-9\-+]", "", s))
    return max(-12, min(12, val))


def _postprocess_rvc_track(raw_wav: Path, dry_out: Path, tempo_fast: float):
    clarity_chain = (
        f"atempo={tempo_fast:.6f},"
        "highpass=f=75,lowpass=f=14500,afftdn=nf=-30,"
        "equalizer=f=240:t=q:w=1.5:g=-3.0,"
        "equalizer=f=1500:t=q:w=1.5:g=2.0,"
        "equalizer=f=3200:t=q:w=1.3:g=4.5,"
        "equalizer=f=5500:t=q:w=1.2:g=3.0,"
        "acompressor=threshold=0.089:ratio=3:attack=15:release=200,"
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
    if orig_dur > 0 and track_dur > 0 and abs(track_dur - orig_dur) > 0.01:
        sync_tempo = track_dur / orig_dur
        if 0.90 <= sync_tempo <= 1.10:
            return f"atempo={sync_tempo:.6f},"
    return ""


def convert_ayah_with_clean(
    in_48k: Path,
    out_wav: Path,
    pitch_spec: str = "-6",
    malak_pitch_spec: str = "6",
):
    clean_w = RVC_DIR / "assets" / "weights" / "clean.pth"
    if not clean_w.exists():
        raise RuntimeError(f"❌ ملف البصمة clean.pth غير موجود في: {clean_w}")

    clean_idx = "clean.index" if (RVC_DIR / "clean.index").exists() else ""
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
            "-af", "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-46dB,areverse",
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(trimmed_in),
        ],
        check=True, capture_output=True,
    )
    src_for_rvc = trimmed_in if get_dur(trimmed_in) >= 0.25 else in_48k

    tempo_slow = RVC_TEMPO_SLOW
    tempo_fast = 1.0 / tempo_slow
    pre_af = f"highpass=f=60,lowpass=f=15500,afftdn=nr=2:nf=-50,atempo={tempo_slow:.4f}"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_for_rvc), "-af", pre_af,
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(pre_cleaned),
        ],
        check=True, capture_output=True,
    )

    clean_pitch = _parse_my_pitch(pitch_spec, pre_cleaned, default_val=-6)
    malak_pitch = _parse_my_pitch(malak_pitch_spec, pre_cleaned, default_val=6)

    if malak_info is not None:
        print(
            f"   🎙️ تحويل الآية (الأصلي={int(ORIG_VOICE_RATIO*100)}% "
            f"+ clean={int(CLEAN_VOICE_RATIO*100)}% [pitch={clean_pitch}] "
            f"+ ملك={int(MALAK_VOICE_RATIO*100)}% [pitch={malak_pitch}])...",
            flush=True,
        )
    else:
        eff_orig = round(1.0 - CLEAN_VOICE_RATIO, 4)
        print(
            f"   🎙️ تحويل الآية ببصمة clean.pth (الأصلي={int(eff_orig*100)}% "
            f"+ clean={int(CLEAN_VOICE_RATIO*100)}% [pitch={clean_pitch}]) [⚠️ malak.pth غير موجودة]...",
            flush=True,
        )

    run_rvc_fast(
        pre_cleaned, clean_raw,
        "clean.pth", "assets/weights/clean.pth", clean_idx,
        clean_pitch, 0.38, 0.80, 0.25,
    )
    _postprocess_rvc_track(clean_raw, dry_clean, tempo_fast)

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src_for_rvc),
            "-af", "highpass=f=60,lowpass=f=15500,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95",
            "-ar", str(TARGET_SR), "-ac", "1", "-c:a", "pcm_s16le", str(orig_clean),
        ],
        check=True, capture_output=True,
    )
    orig_dur = get_dur(orig_clean)
    clean_align = _sync_tempo_filter(orig_dur, get_dur(dry_clean))

    if malak_info is not None:
        m_fname, m_rel, m_idx = malak_info
        run_rvc_fast(
            pre_cleaned, malak_raw,
            m_fname, m_rel, m_idx,
            malak_pitch, 0.38, 0.75, 0.25,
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
    af_echo = (
        "apad=pad_dur=0.65,"
        "aecho=1.0:0.95:125|250:0.24|0.11,"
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
    tail_d = 0.50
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

            flat_chunks = [
                (seg_idx, seg, c_idx, chunk)
                for seg_idx, seg in enumerate(segments)
                for c_idx, chunk in enumerate(seg.get("chunks", []))
                if float(chunk.get("duration", 0)) > 0
            ]

            for pos, (seg_idx, seg, c_idx, chunk) in enumerate(flat_chunks):
                c_dur = float(chunk.get("duration", 0))
                start_f = min(total_frames, max(0, int(round(cursor * framerate))))
                if pos == len(flat_chunks) - 1:
                    end_f = total_frames
                else:
                    end_f = min(total_frames, max(start_f, int(round((cursor + c_dur) * framerate))))
                cursor += c_dur

                wf.setpos(start_f)
                raw_frames = wf.readframes(max(0, end_f - start_f))

                slice_wav = work / f"slice_{seg_idx}_{c_idx}.wav"
                with wave.open(str(slice_wav), "wb") as out_wf:
                    out_wf.setnchannels(nchannels)
                    out_wf.setsampwidth(sampwidth)
                    out_wf.setframerate(framerate)
                    out_wf.writeframes(raw_frames)

                if seg.get("type") == "quran" and get_dur(slice_wav) >= 0.35:
                    conv_wav = work / f"rvc_{seg_idx}_{c_idx}.wav"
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

        meta["total_duration"] = get_dur(out_path)
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            f"✅ تم تطبيق البصمتين (الأصلي {int(ORIG_VOICE_RATIO*100)}% "
            f"+ clean {int(CLEAN_VOICE_RATIO*100)}% [pitch={pitch_spec}] "
            f"+ ملك {int(MALAK_VOICE_RATIO*100)}% [pitch={malak_pitch_spec}]) "
            f"على {converted_count} آية: {out_path.name} ({meta['total_duration']/60:.1f} دقيقة)",
            flush=True,
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) < 4:
        print("الاستخدام: python apply_rvc_to_quran.py <yt_audio.mp3> <yt_meta.json> <out_yt_rvc.mp3>")
        sys.exit(1)
    apply_rvc_to_episode(sys.argv[1], sys.argv[2], sys.argv[3])


if __name__ == "__main__":
    main()
