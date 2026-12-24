#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — تشغيل الريل القرآني مع بصمات RVC + معالجة صوتية + حماية الشرائح وتوافق FFmpeg."""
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

# إصلاح التوقف في حال تعذر تحميل مشهد السماء أو الاستعاذة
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
    pitch_spec = os.getenv("RVC_MY_PITCH", "-4").strip()
    malak_pitch_spec = os.getenv("RVC_MALAK_PITCH", "6").strip()

    tmp_dir = Path(tempfile.mkdtemp(prefix="quran_rvc_"))
    try:
        in_48k = tmp_dir / "in_48k.wav"
        rvc_48k = tmp_dir / "rvc_48k.wav"
        final_44k = tmp_dir / "final_44k.wav"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(in_48k)],
            check=True, timeout=60,
        )

        print(
            f"🎙️✨ تطبيق بصمة الصوت (أصلي={int(rvc_mod.ORIG_VOICE_RATIO*100)}% "
            f"+ clean={int(rvc_mod.CLEAN_VOICE_RATIO*100)}% [pitch={pitch_spec}] "
            f"+ ملك={int(rvc_mod.MALAK_VOICE_RATIO*100)}%) على {orig_dur:.1f}ث...",
            flush=True,
        )
        rvc_mod.convert_ayah_with_clean(
            in_48k, rvc_48k, pitch_spec=pitch_spec, malak_pitch_spec=malak_pitch_spec
        )

        polish_af = (
            "asetrate=48000*0.9743,aresample=48000,atempo=1.0263,"
            "highpass=f=75,lowpass=f=13500,"
            "equalizer=f=230:t=q:w=1.2:g=1.5,"
            "equalizer=f=3100:t=q:w=1.3:g=1.8,"
            "loudnorm=I=-15.5:TP=-1.8:LRA=10,"
            f"apad,atrim=0:{orig_dur:.3f},aresample=44100,aformat=channel_layouts=stereo"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rvc_48k),
             "-af", polish_af, "-c:a", "pcm_s16le", str(final_44k)],
            check=True, timeout=90,
        )

        if final_44k.exists() and final_44k.stat().st_size > 20000:
            rec_wav.unlink(missing_ok=True)
            final_44k.rename(rec_wav)
            print(f"✅ تم تجهيز التلاوة بالبصمة والمعالجة الاحترافية بنجاح ({dqr._get_dur(rec_wav):.2f}ث)", flush=True)
    except Exception as e:
        print(f"⚠️ فشل RVC للريل ({e}) — إكمال بالصوت الأصلي حفاظاً على الإنتاج.", flush=True)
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
