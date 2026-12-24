#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — تشغيل الريل القرآني مع بصمات RVC (30% clean -4 + 65% أصلي + 5% ملك) ومعالجة صوتية لطيفة."""
import os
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

        # معالجة صوتية احترافية لطيفة بدون مبالغة + قفل المدة بالملّي ثانية لتطابق الترجمة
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
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _patched_render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    if out_png.name.endswith("_hdr.png"):
        bmode = out_png.name[:-len("_hdr.png")]
        rec_wav = out_png.parent / f"{bmode}_rec.wav"
        _apply_rvc_and_polish_to_rec(rec_wav)
    return _ORIG_RENDER_HEADER(surah_name, reciter_name, out_png)


dqr._render_header_png = _patched_render_header_png

if __name__ == "__main__":
    dqr.main()
