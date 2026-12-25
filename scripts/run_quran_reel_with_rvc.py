#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — 90% clean + 10% ملك + 0% القارئ الأصلي مع حماية مخارج الحروف وتخفيض التشويش."""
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
os.environ.setdefault("HIDE_RECITER_NAME", "1")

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


def _detect_accurate_pitch(wav_48k: Path, target_hz: float = 146.0) -> int:
    """يحلل تردد القارئ الحقيقي (Hz) ويضبط طبقة clean.pth بدقة لنبرة هادئة خالية من الخشونة."""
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
            clamped = max(-4, min(3, shift))
            print(f"   🎯 موازن الباتش الدقيق: تردد القارئ={med_hz:.1f} Hz ← الهدف={target_hz:.0f} Hz ← pitch={clamped:+d}", flush=True)
            return clamped
    except Exception as e:
        print(f"   ⚠️ تعذر تحليل التردد ({e}) — استخدام pitch=-1", flush=True)
    return -1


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
    clean_ratio = max(0.0, min(1.0, float(os.getenv("RVC_CLEAN_RATIO", "0.90"))))
    malak_ratio = max(0.0, min(1.0 - clean_ratio, float(os.getenv("RVC_MALAK_RATIO", "0.10"))))
    orig_ratio = max(0.0, round(1.0 - clean_ratio - malak_ratio, 4))

    clean_idx = "clean.index" if (rvc_mod.RVC_DIR / "clean.index").exists() else ""
    malak_info = rvc_mod._resolve_malak_model() if malak_ratio > 0 else None
    if malak_info is None:
        clean_ratio = round(1.0 - orig_ratio, 4)
        malak_ratio = 0.0

    tmp_dir = Path(tempfile.mkdtemp(prefix="quran_rvc_"))
    try:
        in_48k = tmp_dir / "in_48k.wav"
        pre_wav = tmp_dir / "pre_48k.wav"
        clean_raw = tmp_dir / "clean_raw.wav"
        clean_smooth = tmp_dir / "clean_smooth.wav"
        malak_raw = tmp_dir / "malak_raw.wav"
        malak_smooth = tmp_dir / "malak_smooth.wav"
        orig_art = tmp_dir / "orig_art.wav"
        final_44k = tmp_dir / "final_44k.wav"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(in_48k)],
            check=True, timeout=60,
        )

        # تنظيف لطيف قبل RVC للحفاظ على همس الهاء ونعومة الراء والدال
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
             "-af", "highpass=f=75,lowpass=f=15000,afftdn=nr=3:nf=-50",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_wav)],
            check=True, timeout=60,
        )

        raw_pitch_env = os.getenv("RVC_MY_PITCH", "auto").strip().lower()
        if raw_pitch_env == "auto":
            clean_pitch = _detect_accurate_pitch(pre_wav, target_hz=146.0)
        else:
            clean_pitch = max(-6, min(6, int(raw_pitch_env)))

        malak_pitch = min(12, clean_pitch + 12)

        print(
            f"🎙️✨ تطبيق البصمة الصافية (clean={int(clean_ratio*100)}% [pitch={clean_pitch:+d}]"
            + (f" + ملك={int(malak_ratio*100)}% [pitch={malak_pitch:+d}]" if malak_info else "")
            + f" + أصلي={int(orig_ratio*100)}%) على {orig_dur:.1f}ث...",
            flush=True,
        )

        # protect=0.28 (تفعيل حماية المخارج والهمس في RVC لأن 0.50 تعني تعطيل الحماية)،
        # index_rate=0.48 لتقليل الخشونة، rms_mix_rate=0.22 لخفض تشويش السكتات
        rvc_mod.run_rvc_fast(
            pre_wav, clean_raw,
            "clean.pth", "assets/weights/clean.pth", clean_idx,
            clean_pitch, 0.28, 0.48, 0.22,
        )

        clean_af = (
            "highpass=f=85,lowpass=f=12500,afftdn=nr=4:nf=-52,"
            "equalizer=f=220:t=q:w=1.2:g=0.6,"
            "equalizer=f=3000:t=q:w=1.3:g=1.4,"
            "equalizer=f=6000:t=q:w=1.5:g=-1.5,"
            "acompressor=threshold=0.12:ratio=2.0:attack=25:release=200"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_raw),
             "-af", clean_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(clean_smooth)],
            check=True, timeout=90,
        )

        c_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(clean_smooth))
        mix_inputs = ["-i", str(clean_smooth)]
        mix_chains = [f"[0:a]{c_align}aresample=48000[c_tr]"]
        mix_labels = ["[c_tr]"]
        weights = [str(clean_ratio)]

        if malak_info is not None and malak_ratio > 0:
            m_fn, m_rel, m_idx = malak_info
            rvc_mod.run_rvc_fast(
                pre_wav, malak_raw, m_fn, m_rel, m_idx,
                malak_pitch, 0.28, 0.46, 0.22,
            )
            # قص الترددات دون 350Hz من بصمة ملك لإعطاء لمعة صافية بدون طمس الدال والراء
            malak_af = (
                "highpass=f=350,lowpass=f=12500,afftdn=nr=4:nf=-52,"
                "equalizer=f=6000:t=q:w=1.5:g=-2.0,"
                "acompressor=threshold=0.12:ratio=2.0:attack=25:release=200"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(malak_raw),
                 "-af", malak_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(malak_smooth)],
                check=True, timeout=90,
            )
            m_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(malak_smooth))
            idx_m = len(mix_inputs) // 2
            mix_inputs.extend(["-i", str(malak_smooth)])
            mix_chains.append(f"[{idx_m}:a]{m_align}aresample=48000[m_tr]")
            mix_labels.append("[m_tr]")
            weights.append(str(malak_ratio))

        if orig_ratio > 0:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
                 "-af", "highpass=f=1450,lowpass=f=9500",
                 "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(orig_art)],
                check=True, timeout=60,
            )
            idx_o = len(mix_inputs) // 2
            mix_inputs.extend(["-i", str(orig_art)])
            mix_chains.append(f"[{idx_o}:a]aresample=48000[o_tr]")
            mix_labels.append("[o_tr]")
            weights.append(str(orig_ratio))

        fc = ";".join(mix_chains) + (
            f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:"
            f"weights={' '.join(weights)}:normalize=0,"
            "aecho=0.92:0.90:85|160:0.10|0.05,"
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
            print(f"✅ تم تجهيز التلاوة بمخارج صافية وتوازن دقيق ({dqr._get_dur(rec_wav):.2f}ث)", flush=True)
    except Exception as e:
        print(f"⚠️ فشل RVC للريل ({e}) — إكمال بالصوت الأصلي.", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _patched_render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    if out_png.name.endswith("_hdr.png"):
        bmode = out_png.name[:-len("_hdr.png")]
        rec_wav = out_png.parent / f"{bmode}_rec.wav"
        _apply_rvc_and_polish_to_rec(rec_wav)
        if bmode == "malak":
            reciter_name = ""
    return _ORIG_RENDER_HEADER(surah_name, reciter_name, out_png)


dqr._run = _patched_run
dqr._fetch_clips = _safe_fetch_clips
dqr._render_header_png = _patched_render_header_png

if __name__ == "__main__":
    dqr.main()
