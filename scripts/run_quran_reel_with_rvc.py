#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py — صوت بشري واحد رخم بلا خشخشة أو بحة + وضوح د/ب/ر + صدى جامع كبير ولمسة 8D هادئة."""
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


def _detect_accurate_pitch(wav_48k: Path, target_hz: float = 166.0) -> int:
    """موازنة دقيقة تحافظ على وضوح د/ب/ر ودفء التلاوة بدون إسقاط مبالغ فيه (-3 إلى +2 فقط)."""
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
            clamped = max(-3, min(2, shift))
            print(f"   🎯 موازن الباتش الدقيق: تردد القارئ={med_hz:.1f} Hz ← الهدف={target_hz:.0f} Hz ← pitch={clamped:+d}", flush=True)
            return clamped
    except Exception as e:
        print(f"   ⚠️ تعذر تحليل التردد ({e}) — استخدام pitch=-2", flush=True)
    return -2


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
    # نلغي أي أثر مسموع للقارئ الأصلي (صفر بخز خز + صفر حقوق طبع) ونعتمد وضوح clean + صدى جامع + 8D هادئ
    mosque_reverb = max(0.0, min(0.40, float(os.getenv("RVC_MOSQUE_REVERB", "0.26"))))
    use_malak_sheen = os.getenv("RVC_MALAK_RATIO", "0.08").strip() != "0"

    clean_idx = "clean.index" if (rvc_mod.RVC_DIR / "clean.index").exists() else ""
    malak_info = rvc_mod._resolve_malak_model() if use_malak_sheen else None

    tmp_dir = Path(tempfile.mkdtemp(prefix="quran_rvc_"))
    try:
        in_48k = tmp_dir / "in_48k.wav"
        pre_wav = tmp_dir / "pre_48k.wav"
        clean_raw = tmp_dir / "clean_raw.wav"
        clean_smooth = tmp_dir / "clean_smooth.wav"
        malak_raw = tmp_dir / "malak_raw.wav"
        malak_veil = tmp_dir / "malak_veil.wav"
        dry_mono = tmp_dir / "dry_mono.wav"
        final_44k = tmp_dir / "final_44k.wav"

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(in_48k)],
            check=True, timeout=60,
        )

        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_48k),
             "-af", "highpass=f=70,lowpass=f=15500,afftdn=nr=2:nf=-52",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_wav)],
            check=True, timeout=60,
        )

        raw_pitch_env = os.getenv("RVC_MY_PITCH", "auto").strip().lower()
        if raw_pitch_env == "auto":
            clean_pitch = _detect_accurate_pitch(pre_wav, target_hz=166.0)
        else:
            clean_pitch = max(-4, min(3, int(raw_pitch_env)))

        print(
            f"🎙️✨ بصمة صافية 100% (clean [pitch={clean_pitch:+d}] + 0% أصلي"
            + (" + هالة ملك داخل الصدى" if malak_info else "")
            + f" + جامع={mosque_reverb*100:.0f}% + 8D هادئ) على {orig_dur:.1f}ث...",
            flush=True,
        )

        # index_rate=0.26 يزيل الخشونة والبحة نهائياً؛ protect=0.50 يحافظ على د/ب/ر صافية بدون طمس
        rvc_mod.run_rvc_fast(
            pre_wav, clean_raw,
            "clean.pth", "assets/weights/clean.pth", clean_idx,
            clean_pitch, 0.50, 0.26, 0.22,
        )

        # موازنة نقية تبرز وضوح الدال والباء والراء (1.8kHz & 3.2kHz) وتزيل الخشونة والبحة (240Hz)
        clean_af = (
            "highpass=f=85,lowpass=f=12800,afftdn=nr=4:nf=-46,"
            "equalizer=f=145:t=q:w=1.2:g=1.4,"
            "equalizer=f=240:t=q:w=1.3:g=-2.2,"
            "equalizer=f=1850:t=q:w=1.3:g=1.5,"
            "equalizer=f=3250:t=q:w=1.3:g=2.4,"
            "equalizer=f=5400:t=q:w=1.2:g=-1.4,"
            "acompressor=threshold=0.13:ratio=1.9:attack=20:release=210"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_raw),
             "-af", clean_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(clean_smooth)],
            check=True, timeout=90,
        )

        c_mean, _ = dqr._measure_audio_stats(clean_smooth, "anull", 90)
        c_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(clean_smooth))

        if malak_info is not None:
            m_fn, m_rel, m_idx = malak_info
            rvc_mod.run_rvc_fast(
                pre_wav, malak_raw, m_fn, m_rel, m_idx,
                clean_pitch, 0.50, 0.22, 0.22,
            )
            malak_af = "highpass=f=260,lowpass=f=1900,aecho=0.85:0.75:20|38:0.35|0.18,afftdn=nr=4:nf=-46"
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(malak_raw),
                 "-af", malak_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(malak_veil)],
                check=True, timeout=90,
            )
            m_mean, _ = dqr._measure_audio_stats(malak_veil, "anull", 90)
            m_gain_db = max(-26.0, min(-14.0, (c_mean - 21.0) - m_mean)) if (c_mean > -60.0 and m_mean > -60.0) else -21.0
            m_align = rvc_mod._sync_tempo_filter(orig_dur, dqr._get_dur(malak_veil))
            fc_dry = (
                f"[0:a]{c_align}aresample=48000[c_tr];"
                f"[1:a]{m_align}volume={m_gain_db:.2f}dB,aresample=48000[m_tr];"
                "[c_tr][m_tr]amix=inputs=2:duration=first:weights=1.0 1.0:normalize=0,"
                f"apad,atrim=0:{orig_dur:.3f}[dry]"
            )
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_smooth), "-i", str(malak_veil),
                 "-filter_complex", fc_dry, "-map", "[dry]", "-ac", "1", "-c:a", "pcm_s16le", str(dry_mono)],
                check=True, timeout=90,
            )
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_smooth),
                 "-af", f"{c_align}apad,atrim=0:{orig_dur:.3f},aresample=48000",
                 "-ac", "1", "-c:a", "pcm_s16le", str(dry_mono)],
                check=True, timeout=60,
            )

        # مؤثرات جامع فخمة (6 طبقات انعكاس ستيريو) + 8D هادئ يلتف بنعومة حول المستمع
        fc_spatial = (
            "[0:a]asplit=4[c_in][s8_in][rl_in][rr_in];"
            "[c_in]aformat=channel_layouts=stereo[dry_center];"
            "[s8_in]highpass=f=240,lowpass=f=5200,aformat=channel_layouts=stereo,apulsator=mode=sine:hz=0.11:amount=0.38[sp8d];"
            "[rl_in]highpass=f=160,lowpass=f=3400,aecho=0.82:0.80:52|112|192|305|460|660:0.42|0.34|0.26|0.18|0.12|0.07,lowpass=f=3000[rev_l];"
            "[rr_in]highpass=f=160,lowpass=f=3400,aecho=0.82:0.80:61|129|217|339|508|715:0.42|0.34|0.26|0.18|0.12|0.07,lowpass=f=3000[rev_r];"
            "[rev_l][rev_r]amerge=inputs=2,aformat=channel_layouts=stereo[rev_mosque];"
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
            print(f"✅ تم تجهيز الصوت الفخم (جامع + 8D هادئ + 0% بخز خز) ({dqr._get_dur(rec_wav):.2f}ث)", flush=True)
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
