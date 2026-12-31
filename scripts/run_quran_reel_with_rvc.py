#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — تطبيق البصمات الثلاث (g_charon / g_algieba / g_orus) على ريل القرآن مع الحفاظ الكامل على المخارج والتجويد + صدى الجامع ولمسة 8D هادئة."""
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
dqr.SFX_FALLBACK_CHAIN["hellfire"] = ["volcano"]
dqr.SFX_FALLBACK_CHAIN["volcano"] = ["hellfire"]

_ORIG_RENDER_HEADER = dqr._render_header_png
_ORIG_FETCH_CLIPS = dqr._fetch_clips
_ORIG_RUN = dqr._run
_ORIG_DL_ISTIADHA = dqr._dl_istiadha_audio

_PRESET_TO_VOICE = {
    "hellfire": "charon",
    "volcano": "charon",
    "thunder": "charon",
    "earthquake": "charon",
    "wind": "charon",
    "flood": "charon",
    "apocalypse_sky": "charon",
    "rain": "algieba",
    "water_spring": "algieba",
    "waterfall": "algieba",
    "birds": "algieba",
    "paradise": "algieba",
    "stories": "orus",
    "cosmos": "orus",
}

_VOICE_NATURAL_HZ = {
    "charon": 126.0,
    "algieba": 140.0,
    "orus": 134.0,
}


def _patched_passes_spectral_audit(path: Path, sfx_profile: str = "") -> bool:
    mean_db, max_db = dqr._measure_audio_stats(path, "anull", 15)
    mid_db = dqr._measure_band_db(path, "highpass=f=120,lowpass=f=2600", 15)
    crest = max_db - mean_db
    min_crest = 5.2 if sfx_profile == "hellfire" else 4.5
    return mean_db > -50.0 and max_db < -0.15 and mid_db > -44.0 and crest >= min_crest


def _patched_local_halal_audit(path: Path, sfx_profile: str) -> bool:
    low_db = dqr._measure_band_db(path, "lowpass=f=320")
    mid_db = dqr._measure_band_db(path, "highpass=f=220,lowpass=f=2600")
    high_db = dqr._measure_band_db(path, "highpass=f=2800")
    if max(low_db, mid_db, high_db) < -50.0:
        return False
    if sfx_profile in ("volcano", "earthquake", "thunder", "apocalypse_sky"):
        return low_db > -38.0 and low_db >= high_db + 1.5
    if sfx_profile == "hellfire":
        mn, mx = dqr._measure_audio_stats(path, "highpass=f=120,lowpass=f=6500", 15)
        return (mx - mn) >= 5.2 and mid_db > -44.0
    if sfx_profile in ("rain", "water_spring", "waterfall", "flood", "wind"):
        return mid_db > -40.0 and high_db > -54.0
    return True


def _patched_dl_istiadha(rec_k: str, rec_cfg: dict, out_mp3: Path, gemini):
    ok, is_uni = _ORIG_DL_ISTIADHA(rec_k, rec_cfg, out_mp3, gemini)
    if ok:
        return True, is_uni
    for fb_folder in ("Husary_128kbps", "Alafasy_128kbps", "Minshawi_Murattal_128kbps", "MaherAlMuaiqly128kbps"):
        u = f"https://everyayah.com/data/{fb_folder}/audhubillah.mp3"
        if dqr._dl_file(u, out_mp3, 18, 4000, 1_500_000):
            try:
                if 1.0 <= dqr._get_dur(out_mp3) <= 9.0:
                    return True, True
            except Exception:
                pass
            out_mp3.unlink(missing_ok=True)
    return False, False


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
        draw.line([(0, y), (W, y)], fill=(int(4 + 10 * ratio), int(8 + 16 * ratio), int(20 + 22 * (1.0 - ratio))))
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
                "-i", str(tmp_jpg),
                "-vf", f"scale=900:1600,zoompan=z='min(zoom+0.0012,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)-on*0.3':d={frames_n}:s=720x1280:fps=24,format=yuv420p",
                "-t", f"{dur:.2f}",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-an", str(out_mp4),
            ],
            check=True, timeout=120,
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


def _get_cli_preset() -> str:
    for i, a in enumerate(sys.argv):
        if a == "--preset" and i + 1 < len(sys.argv):
            return sys.argv[i + 1].strip().lower()
        if a.startswith("--preset="):
            return a.split("=", 1)[1].strip().lower()
    return "auto"


def _resolve_gemini_voice(rvc_dir: Path) -> tuple[str, str, str, str]:
    req = os.getenv("RVC_VOICE", "charon").strip().lower().removeprefix("g_")
    if req not in ("charon", "algieba", "orus"):
        preset = _get_cli_preset()
        if preset in _PRESET_TO_VOICE:
            req = _PRESET_TO_VOICE[preset]
        else:
            run_num = int(os.getenv("GITHUB_RUN_NUMBER", "0") or 0)
            req = ("charon", "algieba", "orus")[run_num % 3]

    order = [req] + [v for v in ("charon", "algieba", "orus") if v != req]
    for v in order:
        model_fname = f"g_{v}.pth"
        model_rel = f"assets/weights/{model_fname}"
        if (rvc_dir / model_rel).exists():
            idx_fname = f"g_{v}.index"
            idx_rel = idx_fname if (rvc_dir / idx_fname).exists() else ""
            return v, model_fname, model_rel, idx_rel

    return "", "", "", ""


def _detect_accurate_pitch(wav_48k: Path, target_hz: float = 136.0) -> int:
    try:
        import librosa
        import numpy as np
        y, _ = librosa.load(str(wav_48k), sr=24000, duration=30.0)
        f0, voiced_flag, _ = librosa.pyin(
            y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"), sr=24000
        )
        f0_v = f0[voiced_flag]
        f0_v = f0_v[f0_v >= 75.0]
        if len(f0_v) >= 10:
            med_hz = float(np.median(f0_v))
            shift = round(12.0 * math.log2(target_hz / med_hz))
            clamped = max(-2, min(2, shift))
            print(f"   🎯 موازن التردد: القارئ={med_hz:.1f} Hz ← الهدف={target_hz:.0f} Hz ← pitch={clamped:+d}", flush=True)
            return clamped
    except Exception as e:
        print(f"   ⚠️ تعذر تحليل التردد ({e}) — استخدام pitch=0", flush=True)
    return 0


def _local_sync_tempo(orig_dur: float, track_dur: float) -> str:
    if orig_dur > 0 and track_dur > 0 and abs(track_dur - orig_dur) > 0.015:
        sync_tempo = track_dur / orig_dur
        if 0.90 <= sync_tempo <= 1.10:
            return f"atempo={sync_tempo:.6f},"
    return ""


def _local_run_rvc_cli(
    rvc_dir: Path,
    in_wav: Path,
    out_wav: Path,
    model_rel: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    rmvpe_src = rvc_dir / "assets" / "rmvpe" / "rmvpe.pt"
    rmvpe_root = rvc_dir / "rmvpe.pt"
    if rmvpe_src.exists() and not rmvpe_root.exists():
        try:
            rmvpe_root.symlink_to(rmvpe_src)
        except Exception:
            shutil.copy2(rmvpe_src, rmvpe_root)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(rvc_dir)
    env["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    if out_wav.exists():
        out_wav.unlink()

    cli_script = "infer/cli.py" if (rvc_dir / "infer" / "cli.py").exists() else "tools/infer_cli.py"
    cmd = [
        sys.executable, cli_script,
        "--model", model_rel,
        "--input", str(in_wav.resolve()),
        "--output", str(out_wav.resolve()),
        "--index", index_rel if index_rate > 0.0 else "",
        "--f0-method", "rmvpe",
        "--pitch", str(pitch),
        "--protect", str(protect),
        "--index-rate", str(index_rate),
        "--rms-mix-rate", str(rms_mix),
    ]
    res = subprocess.run(cmd, cwd=str(rvc_dir), env=env, capture_output=True, text=True, timeout=600)
    if res.returncode != 0 or not out_wav.exists() or out_wav.stat().st_size < 1000:
        raise RuntimeError(f"❌ فشل RVC ({model_rel}): {res.stderr[-500:]}")


def _local_run_rvc_chunked(
    rvc_dir: Path,
    rvc_mod,
    in_wav: Path,
    out_wav: Path,
    model_fname: str,
    model_rel: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    if rvc_mod is not None and hasattr(rvc_mod, "_run_rvc_chunked"):
        rvc_mod._run_rvc_chunked(
            in_wav, out_wav, model_fname, model_rel, index_rel,
            pitch, protect, index_rate, rms_mix,
        )
        return

    def _run_one(p_in: Path, p_out: Path):
        if rvc_mod is not None and hasattr(rvc_mod, "run_rvc_fast"):
            rvc_mod.run_rvc_fast(
                p_in, p_out, model_fname, model_rel, index_rel,
                pitch, protect, index_rate, rms_mix,
            )
        else:
            _local_run_rvc_cli(
                rvc_dir, p_in, p_out, model_rel, index_rel,
                pitch, protect, index_rate, rms_mix,
            )

    dur = dqr._get_dur(in_wav)
    if dur <= 16.0:
        _run_one(in_wav, out_wav)
        return

    chunk_dir = out_wav.parent / f"{out_wav.stem}_parts"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(in_wav),
                "-f", "segment", "-segment_time", "14",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
                str(chunk_dir / "part_%03d.wav"),
            ],
            check=True, capture_output=True, timeout=60,
        )
        parts = sorted(chunk_dir.glob("part_*.wav"))
        out_parts: list[Path] = []
        for idx, p in enumerate(parts):
            if dqr._get_dur(p) < 0.35:
                continue
            po = chunk_dir / f"out_{idx:03d}.wav"
            _run_one(p, po)
            out_parts.append(po)
        if not out_parts:
            _run_one(in_wav, out_wav)
            return
        cat_txt = chunk_dir / "concat.txt"
        cat_txt.write_text("\n".join(f"file '{x.resolve()}'" for x in out_parts), encoding="utf-8")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                "-i", str(cat_txt), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
            ],
            check=True, capture_output=True, timeout=60,
        )
    finally:
        shutil.rmtree(chunk_dir, ignore_errors=True)


def _apply_rvc_and_polish_to_rec(rec_wav: Path):
    if not rec_wav.exists() or rec_wav.stat().st_size < 10000:
        return

    rvc_mod = None
    try:
        import apply_rvc_to_quran as _mod
        rvc_mod = _mod
    except Exception as e:
        print(f"⚠️ تعذر استيراد apply_rvc_to_quran ({e}) — استخدام محرك RVC المدمج.", flush=True)

    rvc_dir = Path(getattr(rvc_mod, "RVC_DIR", _REPO_ROOT / "rvc")) if rvc_mod is not None else (_REPO_ROOT / "rvc")
    voice_key, model_fname, model_rel, index_rel = _resolve_gemini_voice(rvc_dir)
    if not model_fname:
        print(f"⚠️ لم يتم العثور على أي من البصمات الثلاث في {rvc_dir / 'assets/weights'} — إكمال بالصوت الأصلي.", flush=True)
        return

    orig_dur = dqr._get_dur(rec_wav)
    mosque_reverb = max(0.0, min(0.40, float(os.getenv("RVC_MOSQUE_REVERB", "0.26"))))
    index_rate = max(0.0, min(1.0, float(os.getenv("RVC_INDEX_RATE", "0.00"))))
    protect = max(0.0, min(0.50, float(os.getenv("RVC_PROTECT", "0.50"))))
    rms_mix = max(0.0, min(1.0, float(os.getenv("RVC_RMS_MIX", "0.10"))))

    tmp_dir = Path(tempfile.mkdtemp(prefix="quran_rvc_"))
    try:
        in_48k = tmp_dir / "in_48k.wav"
        pre_wav = tmp_dir / "pre_48k.wav"
        voice_raw = tmp_dir / "voice_raw.wav"
        voice_smooth = tmp_dir / "voice_smooth.wav"
        dry_mono = tmp_dir / "dry_mono.wav"
        final_44k = tmp_dir / "final_44k.wav"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(in_48k)],
            check=True, timeout=60,
        )

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
             "-af", "highpass=f=65,lowpass=f=15500,afftdn=nr=2:nf=-52",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_wav)],
            check=True, timeout=60,
        )

        raw_pitch_env = os.getenv("RVC_MY_PITCH", "0").strip().lower()
        if raw_pitch_env == "auto":
            target_hz = _VOICE_NATURAL_HZ.get(voice_key, 136.0)
            rvc_pitch = _detect_accurate_pitch(pre_wav, target_hz=target_hz)
        else:
            rvc_pitch = max(-12, min(12, int(raw_pitch_env)))

        print(
            f"🎙️✨ تطبيق البصمة ({model_fname} | pitch={rvc_pitch:+d} | idx={index_rate:.2f} | prot={protect:.2f} | rms={rms_mix:.2f} | جامع={mosque_reverb*100:.0f}% + 8D هادئ) على {orig_dur:.1f}ث...",
            flush=True,
        )

        _local_run_rvc_chunked(
            rvc_dir, rvc_mod,
            pre_wav, voice_raw,
            model_fname, model_rel, index_rel,
            rvc_pitch, protect, index_rate, rms_mix,
        )

        clean_af = (
            "highpass=f=70,lowpass=f=14800,"
            "equalizer=f=240:t=q:w=1.5:g=-2.0,"
            "equalizer=f=2800:t=q:w=1.3:g=2.4,"
            "equalizer=f=5000:t=q:w=1.2:g=1.8,"
            "acompressor=threshold=0.14:ratio=1.8:attack=20:release=200"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_raw),
             "-af", clean_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(voice_smooth)],
            check=True, timeout=90,
        )

        sync_fn = getattr(rvc_mod, "_sync_tempo_filter", _local_sync_tempo) if rvc_mod is not None else _local_sync_tempo
        c_align = sync_fn(orig_dur, dqr._get_dur(voice_smooth))
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_smooth),
             "-af", f"{c_align}apad,atrim=0:{orig_dur:.3f},aresample=48000",
             "-ac", "1", "-c:a", "pcm_s16le", str(dry_mono)],
            check=True, timeout=60,
        )

        # مؤثرات جامع فخمة (6 طبقات انعكاس ستيريو عبر join مضمون التوافق) + 8D هادئ
        fc_spatial = (
            "[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=mono,asplit=4[c_in][s8_in][rl_in][rr_in];"
            "[c_in]aformat=channel_layouts=stereo[dry_center];"
            "[s8_in]highpass=f=240,lowpass=f=5200,aformat=channel_layouts=stereo,apulsator=mode=sine:hz=0.11:amount=0.38[sp8d];"
            "[rl_in]aformat=channel_layouts=mono,highpass=f=160,lowpass=f=3400,aecho=0.82:0.80:52|112|192|305|460|660:0.42|0.34|0.26|0.18|0.12|0.07,lowpass=f=3000,aformat=channel_layouts=mono[rev_l];"
            "[rr_in]aformat=channel_layouts=mono,highpass=f=160,lowpass=f=3400,aecho=0.82:0.80:61|129|217|339|508|715:0.42|0.34|0.26|0.18|0.12|0.07,lowpass=f=3000,aformat=channel_layouts=mono[rev_r];"
            "[rev_l][rev_r]join=inputs=2:channel_layout=stereo[rev_mosque];"
            f"[dry_center][sp8d][rev_mosque]amix=inputs=3:duration=first:weights=1.0 0.22 {mosque_reverb:.2f}:normalize=0,"
            "loudnorm=I=-15.5:TP=-1.8:LRA=10,"
            f"apad,atrim=0:{orig_dur:.3f},aresample=44100,aformat=channel_layouts=stereo[out]"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(dry_mono),
             "-filter_complex", fc_spatial, "-map", "[out]", "-c:a", "pcm_s16le", str(final_44k)],
            check=True, timeout=120,
        )

        if final_44k.exists() and final_44k.stat().st_size > 20000:
            rec_wav.unlink(missing_ok=True)
            final_44k.rename(rec_wav)
            print(f"✅ تم تجهيز الصوت ببصمة {model_fname} (جامع + 8D هادئ) ({dqr._get_dur(rec_wav):.2f}ث)", flush=True)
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
dqr._passes_spectral_audit = _patched_passes_spectral_audit
dqr._local_halal_audio_audit = _patched_local_halal_audit
dqr._dl_istiadha_audio = _patched_dl_istiadha

if __name__ == "__main__":
    dqr.main()
