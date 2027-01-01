#!/usr/bin/env python3
"""scripts/run_quran_reel_with_rvc.py
- القارئ الافتراضي: الحصري (C4 الفائز) بتسريع خفيف ذكي 1.07x (إيقاع سريع ومشدود بلا بطء وبلا حظر إنستغرام).
- معادلة A4/C4: g_charon 80/20 + محاذاة 0ms + RMS + حماية أول وآخر حرف (fade-in 45ms / fade-out 35ms).
- علامة مائية شفافة متحركة (مَلَاكُ المَعْرِفَةِ) + بيانات حقوق الإنتاج.
"""
import inspect
import json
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

# إضافة الشيخ الحصري (C4 الفائز بمخارج قوية وبلا حظر حقوق إنستغرام)
dqr.RECITERS["husary"] = {
    "name_ar": "محمود خليل الحصري",
    "voice_style": "للتجويد المتقن والمخارج الصافية والهيبة والخشوع",
    "folders": ["Husary_128kbps", "Husary_64kbps"],
    "quran_com_id": 6,
    "alquran_cloud": "ar.husary",
    "mp3quran_001": "https://server13.mp3quran.net/husr/001.mp3",
}
dqr.RECITER_ROTATION_ORDER = ["husary", "abdulbasit", "qatami"]
dqr.AYAH_SCENE_PROFILES["apocalypse_sky"]["fallback_themes"] = ["hellfire", "earthquake", "thunder", "wind"]
dqr.AYAH_SCENE_PROFILES["cosmos"]["fallback_themes"] = ["stories", "apocalypse_sky"]
dqr.SFX_FALLBACK_CHAIN["hellfire"] = ["volcano"]
dqr.SFX_FALLBACK_CHAIN["volcano"] = ["hellfire"]

_ORIG_RENDER_HEADER = dqr._render_header_png
_ORIG_RENDER_REEL = dqr._render_reel
_ORIG_SEND_TELEGRAM = dqr._send_telegram
_ORIG_FETCH_CLIPS = dqr._fetch_clips
_ORIG_RUN = dqr._run
_ORIG_DL_ISTIADHA = dqr._dl_istiadha_audio
_ORIG_MKDTEMP = tempfile.mkdtemp
_ORIG_RMTREE = shutil.rmtree

_WORK_CACHE_DIR = _REPO_ROOT / ".quran_work_cache"
_FIXED_WORK_DIR = _WORK_CACHE_DIR / "work"
_USE_WORK_CACHE = os.getenv("QURAN_USE_WORK_CACHE", "1").strip() == "1"
_ENABLE_MOVING_WM = os.getenv("ENABLE_MOVING_WATERMARK", "1").strip() == "1"
_CHANNEL_BRAND_WM = "مَلَاكُ المَعْرِفَةِ"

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

_INPROC_RVC = {
    "sf": None,
    "cfg": None,
    "VC_cls": None,
    "vcs": {},
}


def _resolve_reciter_tempo(rec_k: str) -> float:
    raw = os.getenv("QURAN_TEMPO", "auto").strip().lower()
    if raw != "auto":
        try:
            return max(0.85, min(1.20, float(raw)))
        except Exception:
            pass
    if rec_k == "husary":
        return 1.07
    if rec_k == "abdulbasit":
        return 1.05
    return 1.03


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
    for fb_folder in ("Husary_128kbps", "Abdul_Basit_Murattal_192kbps", "Minshawi_Murattal_128kbps"):
        u = f"https://everyayah.com/data/{fb_folder}/audhubillah.mp3"
        if dqr._dl_file(u, out_mp3, 18, 4000, 1_500_000):
            try:
                if 1.0 <= dqr._get_dur(out_mp3) <= 9.0:
                    return True, True
            except Exception:
                pass
            out_mp3.unlink(missing_ok=True)
    return False, False


def _patched_match_istiadha(isti_wav: Path, first_ayah_wav: Path, force_pitch_match: bool):
    try:
        a_mean, _ = dqr._measure_audio_stats(first_ayah_wav, "anull", 20)
        i_mean, _ = dqr._measure_audio_stats(isti_wav, "anull", 10)
        gain_db = max(-6.0, min(6.0, a_mean - i_mean)) if (a_mean > -60.0 and i_mean > -60.0) else 0.0
        if abs(gain_db) >= 0.6:
            tmp_m = isti_wav.with_suffix(".matched.wav")
            _patched_run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(isti_wav),
                 "-af", f"volume={gain_db:.2f}dB,aresample=48000", str(tmp_m)],
                30,
            )
            if tmp_m.exists() and tmp_m.stat().st_size > 10000:
                isti_wav.unlink(missing_ok=True)
                tmp_m.rename(isti_wav)
        print(f"   🤲✨ استعاذة صافية بدون تشويه آلي (gain={gain_db:+.1f}dB)", flush=True)
    except Exception:
        pass


def _trim_gentle_edges(in_audio: Path, out_wav: Path, tempo: float = 1.0):
    tempo_f = f"atempo={tempo:.3f}," if abs(tempo - 1.0) > 0.005 else ""
    _patched_run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(in_audio),
         "-af", f"silenceremove=start_periods=1:start_duration=0.08:start_threshold=-74dB,areverse,silenceremove=start_periods=1:start_duration=0.18:start_threshold=-76dB,areverse,{tempo_f}highpass=f=65,lowpass=f=15000",
         "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        60,
    )


def _patched_prepare_ayahs(surah: int, start_ay: int, max_end: int, rec_k: str, tdur: float, work_dir: Path, def_th: str, strict_rec: bool, tag: str, gemini, forced_ayah_nums=None):
    _, total_ay = dqr._fetch_surah_info(surah)
    rcfg, urec, segs, cur_t, min_acc, max_cap = dqr.RECITERS[rec_k], rec_k, [], 0.0, max(36.0, tdur * 0.65), max(tdur + 20.0, 82.0)
    ayah_iter = forced_ayah_nums if forced_ayah_nums else list(range(start_ay, min(total_ay, max(max_end, start_ay + 25)) + 1))

    first_ay = ayah_iter[0]
    first_mp3 = work_dir / f"{tag}_{surah}_{first_ay}.mp3"
    first_wc = work_dir / f"{tag}_{surah}_{first_ay}_pre.wav"
    if not (first_mp3.exists() and first_mp3.stat().st_size > 2000):
        if dqr._dl_ayah_audio(surah, first_ay, rcfg, first_mp3):
            pass
        elif not strict_rec:
            for fb in dqr.RECITER_ROTATION_ORDER:
                if fb != urec and dqr._dl_ayah_audio(surah, first_ay, dqr.RECITERS[fb], first_mp3):
                    urec, rcfg = fb, dqr.RECITERS[fb]
                    break
    tempo_val = _resolve_reciter_tempo(urec)
    if first_mp3.exists():
        _trim_gentle_edges(first_mp3, first_wc, tempo=tempo_val)

    isti_mp3 = work_dir / f"{tag}_isti.mp3"
    isti_dry = work_dir / f"{tag}_isti_dry.wav"
    isti_wav = work_dir / f"{tag}_isti.wav"
    isti_s = work_dir / f"{tag}_isti_s.wav"
    if isti_wav.exists() and isti_dry.exists() and isti_wav.stat().st_size > 20000 and isti_wav.with_suffix(f".isti_s4_{urec}.ok").exists():
        seg_d = dqr._get_dur(isti_wav)
        segs.append({"ayah": 0, "is_istiadha": True, "raw_text": dqr.ISTIADHA_TEXT_AR, "start": 0.0, "end": max(1.0, seg_d - 0.25), "dur": seg_d, "wav": isti_wav, "dry_wav": isti_dry, "theme": "cosmos"})
        cur_t += seg_d
        print(f"   ♻️ [{tag}] استرجاع الاستعاذة من الكاش ({seg_d:.2f}ث)", flush=True)
    else:
        got_isti, is_unified = _patched_dl_istiadha(urec, rcfg, isti_mp3, gemini)
        if got_isti:
            _trim_gentle_edges(isti_mp3, isti_dry, tempo=tempo_val)
            dqr._trim_istiadha_only(isti_dry)
            if first_wc.exists():
                _patched_match_istiadha(isti_dry, first_wc, force_pitch_match=False)
            id_dur = dqr._get_dur(isti_dry)
            fd_i = 0.035
            fade_st_i = max(0.0, (id_dur + 0.045) - fd_i)
            _patched_run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(isti_dry),
                 "-af", f"adelay=45,afade=t=in:st=0:d=0.045:curve=hsin,afade=t=out:st={fade_st_i:.3f}:d={fd_i:.3f}:curve=hsin,apad=pad_dur=0.38",
                 "-ar", "44100", str(isti_s)],
                30,
            )
            isti_wav.unlink(missing_ok=True)
            isti_s.rename(isti_wav)
            isti_wav.with_suffix(f".isti_s4_{urec}.ok").write_text("1", encoding="utf-8")
            seg_d = dqr._get_dur(isti_wav)
            segs.append({"ayah": 0, "is_istiadha": True, "raw_text": dqr.ISTIADHA_TEXT_AR, "start": 0.0, "end": id_dur + 0.20, "dur": seg_d, "wav": isti_wav, "dry_wav": isti_dry, "theme": "cosmos"})
            cur_t += seg_d
            print(f"   🤲 [{tag}] استعاذة {'موحدة صافية' if is_unified else urec} (سرعة {tempo_val:.2f}x | {id_dur:.1f}ث)", flush=True)
        else:
            sil_dur = 2.0
            _patched_run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono:d={sil_dur:.1f}", str(isti_wav)], 20)
            shutil.copy2(isti_wav, isti_dry)
            segs.append({"ayah": 0, "is_istiadha": True, "raw_text": dqr.ISTIADHA_TEXT_AR, "start": 0.0, "end": sil_dur, "dur": sil_dur, "wav": isti_wav, "dry_wav": isti_dry, "theme": "cosmos"})
            cur_t += sil_dur
            print(f"   🤲 [{tag}] افتتاح صامت وقور ({sil_dur:.1f}ث)", flush=True)
    first_wc.unlink(missing_ok=True)

    ayah_only_count = 0
    for ay in ayah_iter:
        mp3 = work_dir / f"{tag}_{surah}_{ay}.mp3"
        dry_wc = work_dir / f"{tag}_{surah}_{ay}_dry.wav"
        wc = work_dir / f"{tag}_{surah}_{ay}.wav"
        ws = work_dir / f"{tag}_{surah}_{ay}_s.wav"
        done_marker = wc.with_suffix(f".ayah_s4_{urec}.ok")

        if wc.exists() and dry_wc.exists() and wc.stat().st_size > 20000 and done_marker.exists():
            seg_dur = dqr._get_dur(wc)
            speech_dur = dqr._get_dur(dry_wc)
            if not forced_ayah_nums and ayah_only_count > 0 and cur_t >= min_acc and ((cur_t + seg_dur) > max_cap or abs(tdur - cur_t) <= abs(tdur - (cur_t + seg_dur))):
                break
            txt = dqr._fetch_ayah_text(surah, ay)
            segs.append({"ayah": ay, "is_istiadha": False, "raw_text": txt, "start": cur_t, "end": cur_t + speech_dur + 0.25, "dur": seg_dur, "wav": wc, "dry_wav": dry_wc, "theme": dqr._classify_theme(txt, def_th)})
            cur_t += seg_dur
            ayah_only_count += 1
            print(f"   ♻️ [{tag}] الآية {surah}:{ay} من الكاش ({seg_dur:.2f}ث)", flush=True)
            if not forced_ayah_nums and cur_t >= tdur - 4.0 and ay >= max_end:
                break
            continue

        ok = mp3.exists() and mp3.stat().st_size > 2000
        if not ok:
            ok = dqr._dl_ayah_audio(surah, ay, rcfg, mp3)
        if not ok and ayah_only_count == 0 and not strict_rec:
            for fb in dqr.RECITER_ROTATION_ORDER:
                if fb != urec and dqr._dl_ayah_audio(surah, ay, dqr.RECITERS[fb], mp3):
                    urec, rcfg, ok = fb, dqr.RECITERS[fb], True
                    tempo_val = _resolve_reciter_tempo(urec)
                    break
        if not ok:
            if ayah_only_count > 0:
                break
            raise RuntimeError(f"تعذر تحميل تلاوة {urec} للآية {surah}:{ay}")

        _trim_gentle_edges(mp3, dry_wc, tempo=tempo_val)
        speech_dur = dqr._get_dur(dry_wc)
        if not forced_ayah_nums and ayah_only_count > 0 and cur_t >= min_acc and ((cur_t + speech_dur + 0.43) > max_cap or abs(tdur - cur_t) <= abs(tdur - (cur_t + speech_dur + 0.43))):
            dry_wc.unlink(missing_ok=True)
            mp3.unlink(missing_ok=True)
            break

        fd_out = 0.035
        fade_st = max(0.0, (speech_dur + 0.045) - fd_out)
        _patched_run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(dry_wc),
             "-af", f"adelay=45,afade=t=in:st=0:d=0.045:curve=hsin,afade=t=out:st={fade_st:.3f}:d={fd_out:.3f}:curve=hsin,apad=pad_dur=0.38",
             "-ar", "44100", str(ws)],
            30,
        )
        wc.unlink(missing_ok=True)
        ws.rename(wc)
        done_marker.write_text("1", encoding="utf-8")
        seg_dur = dqr._get_dur(wc)
        txt = dqr._fetch_ayah_text(surah, ay)
        segs.append({"ayah": ay, "is_istiadha": False, "raw_text": txt, "start": cur_t, "end": cur_t + speech_dur + 0.25, "dur": seg_dur, "wav": wc, "dry_wav": dry_wc, "theme": dqr._classify_theme(txt, def_th)})
        cur_t += seg_dur
        ayah_only_count += 1
        print(f"   📖 [{tag}] الآية {surah}:{ay} (تلاوة {tempo_val:.2f}x={speech_dur:.2f}ث | مع وقفة={seg_dur:.2f}ث)", flush=True)
        if not forced_ayah_nums and cur_t >= tdur - 4.0 and ay >= max_end:
            break

    return segs, urec


def _make_moving_watermark_png(out_png: Path) -> bool:
    try:
        from PIL import Image, ImageFilter
        raw_p = out_png.with_suffix(".wmraw.png")
        if not dqr._render_pango(_CHANNEL_BRAND_WM, "Amiri Bold 25", 420, 340, raw_p, 16):
            return False
        m = Image.open(raw_p).convert("RGBA")
        raw_p.unlink(missing_ok=True)
        pad = 8
        cw, ch = m.width + pad * 2, m.height + pad * 2
        a = m.split()[3]
        gold = Image.merge(
            "RGBA",
            (
                a.point(lambda _: 240),
                a.point(lambda _: 212),
                a.point(lambda _: 130),
                a,
            ),
        )
        zero = Image.new("L", (cw, ch), 0)
        full_a = Image.new("L", (cw, ch), 0)
        full_a.paste(a, (pad, pad))
        outline_a = full_a.filter(ImageFilter.MaxFilter(3))
        sh_a = outline_a.filter(ImageFilter.GaussianBlur(2))
        canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        canvas.alpha_composite(Image.merge("RGBA", (zero, zero, zero, sh_a)), dest=(0, 2))
        canvas.alpha_composite(Image.merge("RGBA", (zero, zero, zero, outline_a)))
        canvas.alpha_composite(gold, dest=(pad, pad))
        canvas.putalpha(canvas.getchannel("A").point(lambda v: int(v * 0.24)))
        canvas.save(out_png, "PNG")
        return out_png.exists()
    except Exception as e:
        print(f"⚠️ تعذر توليد العلامة المائية المتحركة: {e}", flush=True)
        return False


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

    wm_tmp: Path | None = None
    if _ENABLE_MOVING_WM and "-filter_complex" in fixed_cmd and "[vout]" in fixed_cmd:
        try:
            fc_idx = fixed_cmd.index("-filter_complex")
            fc_str = fixed_cmd[fc_idx + 1]
            if "[vout]" in fc_str:
                out_mp4_p = Path(fixed_cmd[-1])
                wm_tmp = out_mp4_p.with_suffix(".moving_wm.png")
                if _make_moving_watermark_png(wm_tmp):
                    wm_in_idx = sum(1 for x in fixed_cmd[:fc_idx] if x == "-i")
                    t_indices = [i for i, x in enumerate(fixed_cmd) if x == "-t" and i + 1 < len(fixed_cmd)]
                    dur_str = fixed_cmd[t_indices[-1] + 1] if t_indices else "60.0"

                    pos = fc_str.rfind("[vout]")
                    fc_new = (
                        fc_str[:pos]
                        + "[vpre_wm]"
                        + fc_str[pos + len("[vout]"):]
                        + f";[vpre_wm][{wm_in_idx}:v]overlay=x='(W-w)/2+110*sin(t*0.25)':y='H*0.19+24*cos(t*0.20)':shortest=1,format=yuv420p[vout]"
                    )
                    fixed_cmd[fc_idx + 1] = fc_new
                    fixed_cmd = (
                        fixed_cmd[:fc_idx]
                        + ["-loop", "1", "-t", dur_str, "-i", str(wm_tmp)]
                        + fixed_cmd[fc_idx:]
                    )
                    if "-movflags" in fixed_cmd:
                        mf_i = fixed_cmd.index("-movflags")
                        meta_flags = [
                            "-metadata", f"title={_CHANNEL_BRAND_WM}",
                            "-metadata", "artist=Malak Al-Marifah",
                            "-metadata", "copyright=© Malak Al-Marifah — Share freely for Dawah with attribution; commercial reuse or Content ID claiming prohibited.",
                        ]
                        fixed_cmd = fixed_cmd[:mf_i] + meta_flags + fixed_cmd[mf_i:]
                    print("💧✨ تفعيل العلامة المائية المتحركة (مَلَاكُ المَعْرِفَةِ) + بيانات الحقوق.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر حقن العلامة المائية ({e})", flush=True)

    try:
        return _ORIG_RUN(fixed_cmd, timeout=timeout)
    except subprocess.CalledProcessError as e:
        err_txt = (e.stderr or "").strip()
        if err_txt:
            print(f"❌ [FFmpeg Error] {err_txt[-900:]}", flush=True)
        raise
    finally:
        if wm_tmp is not None:
            wm_tmp.unlink(missing_ok=True)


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
            req = ("charon", "orus", "algieba")[run_num % 3]

    order = [req] + [v for v in ("charon", "orus", "algieba") if v != req]
    for v in order:
        model_fname = f"g_{v}.pth"
        model_rel = f"assets/weights/{model_fname}"
        if (rvc_dir / model_rel).exists():
            idx_fname = f"g_{v}.index"
            idx_rel = idx_fname if (rvc_dir / idx_fname).exists() else ""
            return v, model_fname, model_rel, idx_rel

    return "", "", "", ""


def _ensure_rvc_assets(rvc_dir: Path):
    for src_p, dst_p in (
        (rvc_dir / "assets" / "rmvpe" / "rmvpe.pt", rvc_dir / "rmvpe.pt"),
        (rvc_dir / "assets" / "hubert" / "hubert_base.pt", rvc_dir / "hubert_base.pt"),
    ):
        if src_p.exists() and not dst_p.exists():
            try:
                dst_p.symlink_to(src_p)
            except Exception:
                shutil.copy2(src_p, dst_p)


def _get_inprocess_rvc(rvc_dir: Path, model_filename: str):
    if model_filename in _INPROC_RVC["vcs"]:
        return _INPROC_RVC["vcs"][model_filename], _INPROC_RVC["sf"]

    try:
        import faiss
        faiss.omp_set_num_threads(1)
    except Exception:
        pass

    import soundfile as sf
    if _INPROC_RVC["VC_cls"] is None:
        _ensure_rvc_assets(rvc_dir)
        os.environ["weight_root"] = str(rvc_dir / "assets" / "weights")
        os.environ["index_root"] = str(rvc_dir)
        os.environ["outside_index_root"] = str(rvc_dir)
        os.environ["rmvpe_root"] = str(rvc_dir / "assets" / "rmvpe")
        os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")

        if str(rvc_dir) not in sys.path:
            sys.path.insert(0, str(rvc_dir))

        orig_cwd = os.getcwd()
        orig_argv = sys.argv[:]
        try:
            os.chdir(str(rvc_dir))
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

        _INPROC_RVC["cfg"] = cfg
        _INPROC_RVC["VC_cls"] = VC
        _INPROC_RVC["sf"] = sf
        print("   ⚡ تم تحميل محرك RVC (2.2.231006) في الذاكرة.", flush=True)

    orig_cwd = os.getcwd()
    try:
        os.chdir(str(rvc_dir))
        vc = _INPROC_RVC["VC_cls"](_INPROC_RVC["cfg"])
        vc.get_vc(model_filename)
    finally:
        os.chdir(orig_cwd)

    _INPROC_RVC["vcs"][model_filename] = vc
    print(f"   ⚡ تم تثبيت موديل ({model_filename}) في الذاكرة.", flush=True)
    return vc, _INPROC_RVC["sf"]


def _run_rvc_inprocess(
    rvc_dir: Path,
    in_wav: Path,
    out_wav: Path,
    model_filename: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    vc, sf = _get_inprocess_rvc(rvc_dir, model_filename)
    idx_abs = str((rvc_dir / index_rel).resolve()) if (index_rel and index_rate > 0.0) else ""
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
        os.chdir(str(rvc_dir))
        _, tgt_opt = vc.vc_single(**call_kw)
        if not isinstance(tgt_opt, (tuple, list)) or len(tgt_opt) != 2 or tgt_opt[1] is None:
            raise RuntimeError(f"vc_single أعادت نتيجة فارغة للموديل {model_filename}")
        tgt_sr, audio_opt = tgt_opt
        sf.write(str(out_wav.resolve()), audio_opt, int(tgt_sr))
    finally:
        os.chdir(orig_cwd)

    if not out_wav.exists() or out_wav.stat().st_size < 1000:
        raise RuntimeError(f"❌ فشل إخراج RVC للموديل {model_filename}")


def _run_rvc_for_segment_audio(
    rvc_dir: Path,
    in_wav: Path,
    out_wav: Path,
    model_fname: str,
    index_rel: str,
    pitch: int,
    protect: float,
    index_rate: float,
    rms_mix: float,
):
    dur = dqr._get_dur(in_wav)
    if dur <= 35.0:
        _run_rvc_inprocess(rvc_dir, in_wav, out_wav, model_fname, index_rel, pitch, protect, index_rate, rms_mix)
        return

    chunk_dir = out_wav.parent / f"{out_wav.stem}_parts"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    try:
        _patched_run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(in_wav),
                "-f", "segment", "-segment_time", "25",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
                str(chunk_dir / "part_%03d.wav"),
            ],
            60,
        )
        parts = sorted(chunk_dir.glob("part_*.wav"))
        out_parts: list[Path] = []
        for idx, p in enumerate(parts):
            if dqr._get_dur(p) < 0.35:
                continue
            po = chunk_dir / f"out_{idx:03d}.wav"
            _run_rvc_inprocess(rvc_dir, p, po, model_fname, index_rel, pitch, protect, index_rate, rms_mix)
            out_parts.append(po)
        if not out_parts:
            _run_rvc_inprocess(rvc_dir, in_wav, out_wav, model_fname, index_rel, pitch, protect, index_rate, rms_mix)
            return
        cat_txt = chunk_dir / "concat.txt"
        cat_txt.write_text("\n".join(f"file '{x.resolve()}'" for x in out_parts), encoding="utf-8")
        _patched_run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                "-i", str(cat_txt), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
            ],
            60,
        )
    finally:
        _ORIG_RMTREE(chunk_dir, ignore_errors=True)


def _align_and_match_rms(orig_w: Path, rvc_w: Path, aligned_rvc_out: Path, matched_orig_out: Path):
    import numpy as np
    import soundfile as sf
    from scipy import signal

    rvc_48 = rvc_w.with_suffix(".48k.wav")
    _patched_run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rvc_w),
         "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(rvc_48)],
        40,
    )
    x_o, _ = sf.read(str(orig_w), dtype="float32")
    x_r, _ = sf.read(str(rvc_48), dtype="float32")
    rvc_48.unlink(missing_ok=True)

    if len(x_r) > 0 and abs(len(x_r) - len(x_o)) > 100:
        idx = np.linspace(0, len(x_r) - 1, len(x_o))
        x_r = np.interp(idx, np.arange(len(x_r)), x_r).astype(np.float32)

    n_cmp = min(len(x_o), len(x_r), 48000 * 4)
    if n_cmp > 480:
        eo = np.abs(x_o[:n_cmp])
        er = np.abs(x_r[:n_cmp])
        corr = signal.correlate(er - er.mean(), eo - eo.mean(), mode="full")
        lag = int(np.argmax(corr) - (n_cmp - 1))
        lag = max(-2400, min(2400, lag))
        if lag > 0:
            x_r = np.pad(x_r[lag:], (0, lag))
        elif lag < 0:
            x_r = np.pad(x_r, (-lag, 0))[:len(x_o)]
    else:
        lag = 0

    n_min = min(len(x_o), len(x_r))
    x_r = x_r[:n_min]
    x_o = x_o[:n_min]

    rms_o = float(np.sqrt(np.mean(x_o ** 2)) + 1e-8)
    rms_r = float(np.sqrt(np.mean(x_r ** 2)) + 1e-8)
    gain = rms_r / rms_o
    x_o_matched = np.clip(x_o * gain, -0.98, 0.98)
    print(f"   🎛️ محاذاة C4: lag={lag} ({lag/48.0:.1f}ms) | RMS gain={gain:.2f}x", flush=True)

    sf.write(str(aligned_rvc_out), x_r, 48000)
    sf.write(str(matched_orig_out), x_o_matched, 48000)


def _convert_segs_individually(segs: list[dict], reciter_key: str):
    rvc_dir = _REPO_ROOT / "rvc"
    voice_key, model_fname, _, index_rel = _resolve_gemini_voice(rvc_dir)
    if not model_fname:
        raise RuntimeError(f"❌ لم يتم العثور على أي من البصمات الثلاث في {rvc_dir / 'assets/weights'}")

    rvc_ratio = max(0.0, min(1.0, float(os.getenv("RVC_CLEAN_RATIO", "0.80"))))
    orig_ratio = round(1.0 - rvc_ratio, 4)
    index_rate = max(0.0, min(1.0, float(os.getenv("RVC_INDEX_RATE", "0.00"))))
    protect = max(0.0, min(0.50, float(os.getenv("RVC_PROTECT", "0.50"))))
    rms_mix = max(0.0, min(1.0, float(os.getenv("RVC_RMS_MIX", "0.10"))))
    chosen_pitch = max(-12, min(12, int(os.getenv("RVC_MY_PITCH", "0"))))

    print(
        f"🎙️✨ تطبيق C4 ({reciter_key} -> {model_fname} | ratio={int(rvc_ratio*100)}/{int(orig_ratio*100)} | pitch={chosen_pitch:+d})...",
        flush=True,
    )

    for seg in segs:
        wav_p = Path(seg["wav"])
        dry_src = Path(seg.get("dry_wav") or wav_p)
        if not dry_src.exists() or dry_src.stat().st_size < 10000:
            continue
        rvc_marker = wav_p.with_suffix(f".rvc_s4_{reciter_key}_{voice_key}_r{int(rvc_ratio*100)}.done")
        if rvc_marker.exists() and wav_p.exists():
            print(f"   ♻️ تخطي آية {seg['ayah']} (محوّلة مسبقاً في الكاش)", flush=True)
            continue

        orig_seg_dur = float(seg["dur"])
        speech_dur = dqr._get_dur(dry_src)
        if speech_dur < 0.35:
            continue

        tmp_dir = Path(tempfile.mkdtemp(prefix="seg_rvc_"))
        try:
            pre_48k = tmp_dir / "pre_48k.wav"
            raw_rvc = tmp_dir / "raw_rvc.wav"
            al_rvc = tmp_dir / "al_rvc.wav"
            ma_orig = tmp_dir / "ma_orig.wav"
            final_seg = tmp_dir / "final_seg.wav"

            _patched_run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(dry_src),
                 "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_48k)],
                40,
            )

            _run_rvc_for_segment_audio(
                rvc_dir, pre_48k, raw_rvc,
                model_fname, index_rel,
                chosen_pitch, protect, index_rate, rms_mix,
            )

            _align_and_match_rms(pre_48k, raw_rvc, al_rvc, ma_orig)
            eff_dur = dqr._get_dur(al_rvc)
            fd_out = 0.035
            fade_st = max(0.0, (eff_dur + 0.045) - fd_out)

            if orig_ratio > 0.005:
                fc_mix = (
                    f"[0:a]aresample=48000[o];[1:a]aresample=48000[r];"
                    f"[o][r]amix=inputs=2:duration=first:weights={orig_ratio:.2f} {rvc_ratio:.2f}:normalize=0,"
                    f"highpass=f=70,lowpass=f=14500,adelay=45,"
                    f"afade=t=in:st=0:d=0.045:curve=hsin,afade=t=out:st={fade_st:.3f}:d={fd_out:.3f}:curve=hsin,"
                    f"apad,atrim=0:{orig_seg_dur:.3f},aresample=44100[out]"
                )
                _patched_run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(ma_orig), "-i", str(al_rvc),
                     "-filter_complex", fc_mix, "-map", "[out]", "-ac", "1", "-c:a", "pcm_s16le", str(final_seg)],
                    60,
                )
            else:
                _patched_run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(al_rvc),
                     "-af", f"highpass=f=70,lowpass=f=14500,adelay=45,afade=t=in:st=0:d=0.045:curve=hsin,afade=t=out:st={fade_st:.3f}:d={fd_out:.3f}:curve=hsin,apad,atrim=0:{orig_seg_dur:.3f},aresample=44100",
                     "-ac", "1", "-c:a", "pcm_s16le", str(final_seg)],
                    60,
                )

            if not final_seg.exists() or final_seg.stat().st_size < 10000:
                raise RuntimeError(f"فشل إخراج صوت الآية {seg['ayah']}")

            wav_p.unlink(missing_ok=True)
            final_seg.rename(wav_p)
            rvc_marker.write_text("1", encoding="utf-8")
            print(f"   ✅🎙️ تم تحويل آية {seg['ayah']} كاملة الحروف ({model_fname} | {orig_seg_dur:.2f}ث)", flush=True)
        finally:
            _ORIG_RMTREE(tmp_dir, ignore_errors=True)


def _apply_spatial_mosque_to_rec(rec_wav: Path):
    mosque_reverb = max(0.0, min(0.20, float(os.getenv("RVC_MOSQUE_REVERB", "0.08"))))
    if mosque_reverb <= 0.01 or not rec_wav.exists() or rec_wav.stat().st_size < 10000:
        return
    orig_dur = dqr._get_dur(rec_wav)
    tmp_dir = Path(tempfile.mkdtemp(prefix="spatial_rvc_"))
    try:
        final_44k = tmp_dir / "final_44k.wav"
        fc_spatial = (
            "[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=mono,asplit=3[c_in][rl_in][rr_in];"
            "[c_in]aformat=channel_layouts=stereo[dry_center];"
            "[rl_in]aformat=channel_layouts=mono,highpass=f=220,lowpass=f=2400,aecho=0.90:0.90:150|310|500:0.45|0.25|0.12,aformat=channel_layouts=mono[rev_l];"
            "[rr_in]aformat=channel_layouts=mono,highpass=f=220,lowpass=f=2400,aecho=0.90:0.90:175|345|540:0.45|0.25|0.12,aformat=channel_layouts=mono[rev_r];"
            "[rev_l][rev_r]join=inputs=2:channel_layout=stereo[rev_mosque];"
            f"[dry_center][rev_mosque]amix=inputs=2:duration=first:weights=1.0 {mosque_reverb:.2f}:normalize=0,"
            f"alimiter=limit=0.95,apad,atrim=0:{orig_dur:.3f},aresample=44100,aformat=channel_layouts=stereo[out]"
        )
        _patched_run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(rec_wav),
             "-filter_complex", fc_spatial, "-map", "[out]", "-c:a", "pcm_s16le", str(final_44k)],
            120,
        )
        if final_44k.exists() and final_44k.stat().st_size > 20000:
            rec_wav.unlink(missing_ok=True)
            final_44k.rename(rec_wav)
            print(f"✅ تم ربط الآيات بذيل قاعة ناعم ({mosque_reverb:.2f})", flush=True)
    finally:
        _ORIG_RMTREE(tmp_dir, ignore_errors=True)


def _patched_render_reel(bmode: str, blbl: str, surah: int, s_name: str, start_ay: int, end_ay: int, final_rec: str, segs: list[dict], timeline: list[dict], total_dur: float, ayah_segs: list[dict], passage_id: str, args, work_dir: Path, out_mp4: Path, sfx_cache: dict, gemini):
    _convert_segs_individually(segs, final_rec)
    return _ORIG_RENDER_REEL(bmode, blbl, surah, s_name, start_ay, end_ay, final_rec, segs, timeline, total_dur, ayah_segs, passage_id, args, work_dir, out_mp4, sfx_cache, gemini)


def _patched_render_header_png(surah_name: str, reciter_name: str, out_png: Path) -> bool:
    if out_png.name.endswith("_hdr.png"):
        bmode = out_png.name[:-len("_hdr.png")]
        rec_wav = out_png.parent / f"{bmode}_rec.wav"
        _apply_spatial_mosque_to_rec(rec_wav)
    return _ORIG_RENDER_HEADER(surah_name, reciter_name, out_png)


def _patched_send_telegram(video_path: Path, caption: str):
    if _USE_WORK_CACHE:
        try:
            _WORK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            (_WORK_CACHE_DIR / "pending_video.json").write_text(
                json.dumps({"video": str(video_path), "caption": caption}, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass
    _ORIG_SEND_TELEGRAM(video_path, caption)
    if _USE_WORK_CACHE:
        (_WORK_CACHE_DIR / "pending_video.json").unlink(missing_ok=True)


def _patched_mkdtemp(*args, **kwargs):
    prefix = str(kwargs.get("prefix") or (args[2] if len(args) > 2 else "") or "")
    if _USE_WORK_CACHE and prefix.startswith("quran_daily_"):
        _FIXED_WORK_DIR.mkdir(parents=True, exist_ok=True)
        print(f"♻️ تفعيل مجلد العمل الثابت للكاش: {_FIXED_WORK_DIR}", flush=True)
        return str(_FIXED_WORK_DIR)
    return _ORIG_MKDTEMP(*args, **kwargs)


def _patched_rmtree(path, *args, **kwargs):
    if _USE_WORK_CACHE:
        try:
            if Path(path).resolve() == _FIXED_WORK_DIR.resolve():
                return
        except Exception:
            pass
    return _ORIG_RMTREE(path, *args, **kwargs)


dqr._run = _patched_run
dqr._fetch_clips = _safe_fetch_clips
dqr._match_istiadha_to_reciter = _patched_match_istiadha
dqr._prepare_ayahs = _patched_prepare_ayahs
dqr._render_reel = _patched_render_reel
dqr._render_header_png = _patched_render_header_png
dqr._send_telegram = _patched_send_telegram
dqr._passes_spectral_audit = _patched_passes_spectral_audit
dqr._local_halal_audio_audit = _patched_local_halal_audit
dqr._dl_istiadha_audio = _patched_dl_istiadha
tempfile.mkdtemp = _patched_mkdtemp
shutil.rmtree = _patched_rmtree

if __name__ == "__main__":
    pend_meta = _WORK_CACHE_DIR / "pending_video.json"
    if _USE_WORK_CACHE and pend_meta.exists():
        try:
            pm = json.loads(pend_meta.read_text(encoding="utf-8"))
            vp = Path(pm.get("video", ""))
            if vp.exists() and vp.stat().st_size > 200_000:
                print(f"♻️ تم العثور على فيديو جاهز من الكاش ({vp.name}) — إعادة الإرسال لتلجرام مباشرة...", flush=True)
                _ORIG_SEND_TELEGRAM(vp, pm.get("caption", ""))
                pend_meta.unlink(missing_ok=True)
                sys.exit(0)
        except Exception:
            pass
    dqr.main()
