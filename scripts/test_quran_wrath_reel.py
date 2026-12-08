#!/usr/bin/env python3
"""
scripts/test_quran_wrath_reel.py
================================
تجربة قرآنية متكاملة بصوت الشيخ ياسر الدوسري (العمل الذاتي التلقائي):
- يسحب الشرائح المناسبة للآية (رعد/عواصف أو جحيم/نار) من بنك تلجرام.
- إذا لم تتوفر في البنك، يستورد تلقائياً شرائح فيديو حقيقية خالية من الكتابات (Pixabay + NASA + Wikimedia)
  + مؤثرات صوتية طبيعية حقيقية مطابقة (رعد، برق، مطر، نار، بركان) من Wikimedia Commons مجاناً بدون مفتاح.
- يحفظ الشرائح المستوردة في بنك تلجرام تلقائياً، ويمزج تلاوة الشيخ ياسر الدوسري فوق الصوت الخلفي بحجم ~6MB.
"""

from __future__ import annotations

import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import bank_manifest
import telegram_bank

try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY
except Exception:
    _CFG_PIXABAY_KEY = ""

try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/1.0 (https://github.com/qamarsyria/malak-factory)"}

BAD_STOCK_WORDS = {
    "text", "title", "intro", "outro", "logo", "subscribe", "watermark", "news",
    "graphic", "chart", "infographic", "banner", "template", "promo", "typography",
    "letter", "word", "caption", "sign", "animation", "cartoon", "briefing",
    "interview", "woman", "girl", "bikini", "people", "crowd", "party",
}

PRESETS = {
    "thunder": {
        "title_ar": "سُورَةُ الرَّعْدِ • الشيخ ياسر الدوسري",
        "surah": 13,
        "ayahs": [12, 13],
        "preferred_tags": [
            "islamic_thunderstorm_saiqah",
            "islamic_super_tornado_hurricane",
            "world_rainy_mist",
            "islamic_cosmic_explosion",
            "islamic_volcano_eruption",
            "islamic_tsunami_boiling_seas",
        ],
        "match_keywords": ["رعد", "برق", "صاعقة", "مطر", "سحاب", "عاصفة", "إعصار", "غيث"],
        "stock_queries": [
            "thunderstorm lightning dark clouds",
            "lightning strike storm night",
            "heavy rain storm clouds",
            "stormy dark sky wind",
        ],
        "wiki_video_queries": ["lightning storm", "thunderstorm clouds", "rainstorm"],
        "wiki_audio_categories": ["Category:Audio files of thunder", "Category:Sounds of rain"],
        "wiki_audio_searches": ["thunderstorm thunder rain"],
    },
    "hellfire": {
        "title_ar": "سُورَةُ المُلْكِ • الشيخ ياسر الدوسري",
        "surah": 67,
        "ayahs": [6, 7, 8],
        "preferred_tags": [
            "islamic_hellfire_chains_abyss",
            "islamic_hellfire_zaqqum_boiling",
            "islamic_hellfire_warning",
            "islamic_volcano_eruption",
            "islamic_okhdood_trench",
            "islamic_solar_flare_collapse",
        ],
        "match_keywords": ["جهنم", "نار", "جحيم", "عذاب", "زقوم", "بركان", "سعير", "أخدود"],
        "stock_queries": [
            "roaring fire flames dark background",
            "volcano eruption lava",
            "intense bonfire flames sparks dark",
            "burning embers dark smoke",
        ],
        "wiki_video_queries": ["volcano eruption lava", "forest fire flames"],
        "wiki_audio_categories": [],
        "wiki_audio_searches": ["fire crackling flames", "volcano eruption rumble"],
    },
}


def _send_tg_text(text: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    print(f"📣 {text}", flush=True)
    if not bot_tok or not cid:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendMessage",
            json={"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _get_dur(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, timeout=15,
    )
    return max(0.5, float(r.stdout.strip() or 5.0))


def _has_audio(path: Path) -> bool:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=15,
    )
    return "audio" in (r.stdout or "").lower()


def _is_clean_text_meta(blob: str) -> bool:
    low = (blob or "").lower()
    if _repo_is_safe_tag is not None and blob:
        try:
            if not _repo_is_safe_tag(blob):
                return False
        except Exception:
            pass
    return not any(w in low for w in BAD_STOCK_WORDS)


def _fetch_ayah_uthmani_text(surah: int, ayah: int) -> str:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/quran-uthmani", timeout=20)
        if r.status_code == 200 and r.json().get("code") == 200:
            return r.json()["data"]["text"].strip()
    except Exception:
        pass
    r2 = requests.get(f"https://api.quran.com/api/v4/quran/verses/uthmani?verse_key={surah}:{ayah}", timeout=20)
    verses = (r2.json().get("verses") or []) if r2.status_code == 200 else []
    if verses:
        return verses[0].get("text_uthmani", "").strip()
    raise RuntimeError(f"تعذر جلب نص الآية {surah}:{ayah}")


def _download_yasser_ayah_audio(surah: int, ayah: int, out_mp3: Path) -> bool:
    url1 = f"https://everyayah.com/data/Yasser_Ad-Dussary_128kbps/{surah:03d}{ayah:03d}.mp3"
    try:
        r = requests.get(url1, timeout=30, stream=True)
        if r.status_code == 200:
            with open(out_mp3, "wb") as f:
                for ch in r.iter_content(32768):
                    f.write(ch)
            if out_mp3.stat().st_size > 3000:
                return True
    except Exception:
        pass

    try:
        r2 = requests.get(f"https://api.quran.com/api/v4/recitations/97/by_ayah/{surah}:{ayah}", timeout=20)
        files = (r2.json().get("audio_files") or []) if r2.status_code == 200 else []
        if files:
            u = files[0]["url"]
            if not u.startswith("http"):
                u = "https://verses.quran.com/" + u.lstrip("/")
            dl = requests.get(u, timeout=30, stream=True)
            if dl.status_code == 200:
                with open(out_mp3, "wb") as f:
                    for ch in dl.iter_content(32768):
                        f.write(ch)
                return out_mp3.stat().st_size > 3000
    except Exception:
        pass
    return False


def _render_subtitle_png(text: str, out_png: Path, is_header: bool = False) -> bool:
    from PIL import Image, ImageDraw, ImageFilter

    W, H = 720, 1280
    tmp_mask = out_png.with_suffix(".mask.png")
    if not shutil.which("pango-view"):
        return False

    font_desc = "Amiri Bold 28" if is_header else "Amiri Bold 38"
    width_px = 620 if not is_header else 640
    subprocess.run(
        [
            "pango-view", "--no-display",
            "--background=transparent",
            "--foreground=#FFFFFF",
            f"--font={font_desc}",
            "--align=center",
            f"--width={width_px}",
            f"--text={text}",
            f"--output={tmp_mask}",
        ],
        check=True, capture_output=True, timeout=20,
    )

    m = Image.open(tmp_mask).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")

    tx = (W - m.width) // 2
    ty = 115 if is_header else (H - m.height - 210)

    if not is_header:
        pad_x, pad_y = 28, 18
        draw.rounded_rectangle(
            (max(24, tx - pad_x), ty - pad_y, min(W - 24, tx + m.width + pad_x), ty + m.height + pad_y),
            radius=22,
            fill=(0, 0, 0, 130),
        )

    glow = m.split()[3].filter(ImageFilter.GaussianBlur(radius=4))
    glow_img = Image.new("RGBA", m.size, (0, 0, 0, 0))
    glow_img.putalpha(glow.point(lambda p: int(p * 0.75)))
    canvas.paste(glow_img, (tx, ty + 2), glow_img)

    if is_header:
        r, g, b, a = m.split()
        gold = Image.merge("RGBA", (
            r.point(lambda _: 255),
            g.point(lambda _: 225),
            b.point(lambda _: 140),
            a.point(lambda p: int(p * 0.90)),
        ))
        canvas.paste(gold, (tx, ty), gold)
    else:
        canvas.paste(m, (tx, ty), m)

    canvas.save(out_png, "PNG")
    tmp_mask.unlink(missing_ok=True)
    return True


def _download_clean_clip(url: str, out_mp4: Path, target_dur: float = 5.5) -> bool:
    tmp_dl = out_mp4.with_suffix(".rawdl")
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=60, stream=True)
        if r.status_code != 200:
            return False
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536):
                f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 45000:
            return False
        dur = _get_dur(tmp_dl)
        if dur < 3.5:
            return False
        ss = 0.6 if dur > (target_dur + 0.6) else 0.0
        has_a = _has_audio(tmp_dl)
        aud_args = ["-c:a", "aac", "-b:a", "128k"] if has_a else ["-an"]
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", f"{target_dur:.2f}",
                "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", *aud_args,
                str(out_mp4),
            ],
            check=True, timeout=60,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 25000
    except Exception:
        return False
    finally:
        tmp_dl.unlink(missing_ok=True)


def _import_stock_videos_direct(work_dir: Path, cfg: dict, needed: int, preset_name: str) -> tuple[list[Path], list[str]]:
    """يستورد شرائح نظيفة خالية من الكتابات مباشرة من Pixabay + Wikimedia + NASA عند نقص البنك."""
    imported: list[Path] = []
    imported_tags: list[str] = []
    used_urls: set[str] = set()

    pixabay_key = (os.getenv("PIXABAY_KEY") or os.getenv("PIXABAY_API_KEY") or _CFG_PIXABAY_KEY or "").strip()
    pexels_key = (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()

    # 1) Pixabay Videos
    if pixabay_key:
        for q in cfg["stock_queries"]:
            if len(imported) >= needed:
                break
            try:
                r = requests.get(
                    "https://pixabay.com/api/videos/",
                    params={"key": pixabay_key, "q": q, "video_type": "film", "safesearch": "true", "per_page": 25, "min_width": 640},
                    timeout=20,
                )
                if r.status_code != 200:
                    continue
                hits = r.json().get("hits", [])
                random.shuffle(hits)
                for hit in hits:
                    if len(imported) >= needed:
                        break
                    dur = float(hit.get("duration") or 0)
                    if dur < 4 or dur > 45 or not _is_clean_text_meta(hit.get("tags", "")):
                        continue
                    vids = hit.get("videos", {})
                    url = vids.get("medium", {}).get("url") or vids.get("large", {}).get("url")
                    if not url or url in used_urls:
                        continue
                    out_p = work_dir / f"imp_px_{len(imported)}.mp4"
                    if _download_clean_clip(url, out_p):
                        used_urls.add(url)
                        imported.append(out_p)
                        tag_name = cfg["preferred_tags"][len(imported) - 1] if (len(imported) - 1) < len(cfg["preferred_tags"]) else f"stock_{preset_name}_{len(imported)}"
                        imported_tags.append(tag_name)
                        print(f"   🌐 استيراد فيديو نظيف من Pixabay: {q}", flush=True)
            except Exception:
                continue

    # 2) Pexels Videos (إن وُجد المفتاح)
    if pexels_key and len(imported) < needed:
        for q in cfg["stock_queries"]:
            if len(imported) >= needed:
                break
            try:
                r = requests.get(
                    "https://api.pexels.com/videos/search",
                    headers={"Authorization": pexels_key},
                    params={"query": q, "orientation": "portrait", "per_page": 15},
                    timeout=20,
                )
                if r.status_code != 200:
                    continue
                for v in r.json().get("videos", []):
                    if len(imported) >= needed:
                        break
                    if not _is_clean_text_meta(v.get("url", "")):
                        continue
                    files = sorted(v.get("video_files") or [], key=lambda x: abs(int(x.get("width") or 0) - 720))
                    for vf in files:
                        u = vf.get("link")
                        if not u or u in used_urls:
                            continue
                        out_p = work_dir / f"imp_pxl_{len(imported)}.mp4"
                        if _download_clean_clip(u, out_p):
                            used_urls.add(u)
                            imported.append(out_p)
                            imported_tags.append(f"pexels_{preset_name}_{len(imported)}")
                            break
                        break
            except Exception:
                continue

    # 3) Wikimedia Commons Free Videos (بدون مفتاح API!)
    if len(imported) < needed:
        for wq in cfg.get("wiki_video_queries", []):
            if len(imported) >= needed:
                break
            try:
                r = requests.get(
                    "https://commons.wikimedia.org/w/api.php",
                    headers=UA_HEADER,
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrnamespace": "6",
                        "gsrsearch": f"{wq} filetype:video",
                        "gsrlimit": "15",
                        "prop": "imageinfo",
                        "iiprop": "url|mime|size",
                        "format": "json",
                    },
                    timeout=20,
                )
                if r.status_code != 200:
                    continue
                pages = list((r.json().get("query") or {}).get("pages", {}).values())
                random.shuffle(pages)
                for pg in pages:
                    if len(imported) >= needed:
                        break
                    title = pg.get("title", "")
                    if not _is_clean_text_meta(title):
                        continue
                    ii = (pg.get("imageinfo") or [{}])[0]
                    u = ii.get("url", "")
                    sz = int(ii.get("size") or 0)
                    if not u or u in used_urls or sz > 25_000_000:
                        continue
                    out_p = work_dir / f"imp_wk_{len(imported)}.mp4"
                    if _download_clean_clip(u, out_p):
                        used_urls.add(u)
                        imported.append(out_p)
                        tag_name = cfg["preferred_tags"][len(imported) - 1] if (len(imported) - 1) < len(cfg["preferred_tags"]) else f"wiki_{preset_name}_{len(imported)}"
                        imported_tags.append(tag_name)
                        print(f"   🌐 استيراد فيديو نظيف من Wikimedia: {title[:45]}", flush=True)
            except Exception:
                continue

    # حفظ المستورد في بنك تلجرام للاستفادة منه مستقبلاً
    for cp, tg in zip(imported, imported_tags):
        try:
            telegram_bank.upload_clip_to_bank(cp, tag=tg, scope="islamic", kind="world", duration=5.5, source="stock_auto", save_state=True)
        except Exception:
            pass

    return imported, imported_tags


def _fetch_real_sfx_from_wikimedia(work_dir: Path, cfg: dict, target_dur: float) -> Path | None:
    """يجلب مؤثرات صوتية طبيعية حقيقية (رعد/مطر/نار/بركان) مجاناً من Wikimedia Commons."""
    candidates: list[str] = []

    for cat in cfg.get("wiki_audio_categories", []):
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA_HEADER,
                params={
                    "action": "query",
                    "generator": "categorymembers",
                    "gcmtitle": cat,
                    "gcmtype": "file",
                    "gcmlimit": "25",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "format": "json",
                },
                timeout=20,
            )
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    ii = (pg.get("imageinfo") or [{}])[0]
                    mime = str(ii.get("mime") or "")
                    sz = int(ii.get("size") or 0)
                    if mime.startswith("audio/") and 40_000 <= sz <= 12_000_000 and ii.get("url"):
                        candidates.append(ii["url"])
        except Exception:
            pass

    for sq in cfg.get("wiki_audio_searches", []):
        try:
            r = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                headers=UA_HEADER,
                params={
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",
                    "gsrsearch": f"{sq} filetype:audio",
                    "gsrlimit": "20",
                    "prop": "imageinfo",
                    "iiprop": "url|mime|size",
                    "format": "json",
                },
                timeout=20,
            )
            if r.status_code == 200:
                for pg in (r.json().get("query") or {}).get("pages", {}).values():
                    ii = (pg.get("imageinfo") or [{}])[0]
                    mime = str(ii.get("mime") or "")
                    sz = int(ii.get("size") or 0)
                    if mime.startswith("audio/") and 40_000 <= sz <= 12_000_000 and ii.get("url"):
                        candidates.append(ii["url"])
        except Exception:
            pass

    random.shuffle(candidates)
    for idx, url in enumerate(candidates[:6]):
        raw_aud = work_dir / f"sfx_raw_{idx}"
        clean_wav = work_dir / "sfx_bed.wav"
        try:
            dl = requests.get(url, headers=UA_HEADER, timeout=30, stream=True)
            if dl.status_code != 200:
                continue
            with open(raw_aud, "wb") as f:
                for ch in dl.iter_content(32768):
                    f.write(ch)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-stream_loop", "-1", "-i", str(raw_aud),
                    "-t", f"{target_dur:.3f}",
                    "-af", "aresample=44100,aformat=channel_layouts=stereo,loudnorm=I=-18:TP=-2:LRA=11",
                    str(clean_wav),
                ],
                check=True, timeout=45,
            )
            if clean_wav.exists() and clean_wav.stat().st_size > 20000:
                print(f"   🔊 تم جلب مؤثر صوتي طبيعي حقيقي من Wikimedia Commons!", flush=True)
                return clean_wav
        except Exception:
            raw_aud.unlink(missing_ok=True)
            continue
    return None


def _collect_matching_bank_clips(work_dir: Path, cfg: dict) -> tuple[list[Path], list[str]]:
    telegram_bank.sync_from_bot_updates()
    state_clips = telegram_bank.load_bank_state().get("clips", {})
    available_tags = set(state_clips.keys())

    manifest = bank_manifest.build_manifest()
    items_by_tag = {it["tag"]: it for it in manifest.get("items", []) if it.get("tag")}

    candidate_tags: list[str] = []
    for tg in cfg["preferred_tags"]:
        if tg in available_tags and tg not in candidate_tags:
            candidate_tags.append(tg)

    match_kws = cfg["match_keywords"]
    for tg in sorted(available_tags):
        if tg in candidate_tags:
            continue
        it = items_by_tag.get(tg)
        if not it or it.get("kind") == "overlay":
            continue
        kw_blob = str(it.get("keywords_ar", ""))
        if any(mk in kw_blob for mk in match_kws):
            candidate_tags.append(tg)

    clips: list[Path] = []
    used_tags: list[str] = []
    used_fids: set[str] = set()

    for idx, tg in enumerate(candidate_tags):
        out_p = work_dir / f"clip_{idx}.mp4"
        before_cnt = len(used_fids)
        res = telegram_bank.fetch_clip_by_tag(tg, out_p, used_file_ids=used_fids)
        if res and res.exists() and len(used_fids) > before_cnt:
            clips.append(res)
            used_tags.append(tg)
            print(f"   🎞️ تم جلب شريحة مطابقة من البنك: #{tg}", flush=True)

    return clips, used_tags


def _send_test_video_to_telegram(video_path: Path, caption: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    if not bot_tok or not cid:
        print(f"💾 حُفظ الفيديو محلياً فقط في: {video_path}", flush=True)
        return
    with open(video_path, "rb") as vf:
        r = requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendVideo",
            data={"chat_id": cid, "caption": caption, "supports_streaming": "true"},
            files={"video": vf},
            timeout=120,
        )
    if r.status_code == 200 and r.json().get("ok"):
        print("✅ تم إرسال فيديو التجربة القرآنية لتلجرام بنجاح!", flush=True)
    else:
        print(f"⚠️ تعذر إرسال الفيديو لتلجرام: {r.text[:200]}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", choices=list(PRESETS.keys()), default="thunder")
    parser.add_argument("--sfx-vol", type=float, default=0.22, help="مستوى صوت الطبيعة/الرعد أسفل التلاوة")
    parser.add_argument("--out", default="test_quran_wrath_reel.mp4")
    args = parser.parse_args()

    cfg = PRESETS[args.preset]
    surah = cfg["surah"]
    ayahs = cfg["ayahs"]

    work_dir = Path(tempfile.mkdtemp(prefix="quran_test_"))
    try:
        print(f"📖 جلب آيات {cfg['title_ar']} بصوت الشيخ ياسر الدوسري...", flush=True)
        ayah_segments = []
        cur_t = 0.0
        audio_concat_inputs = []

        for ay in ayahs:
            txt = _fetch_ayah_uthmani_text(surah, ay)
            mp3_raw = work_dir / f"ay_{surah}_{ay}.mp3"
            mp3_clean = work_dir / f"ay_{surah}_{ay}_clean.wav"
            if not _download_yasser_ayah_audio(surah, ay, mp3_raw):
                raise RuntimeError(f"تعذر تحميل تلاوة ياسر الدوسري للآية {surah}:{ay}")

            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3_raw),
                    "-af", "silenceremove=start_periods=1:start_silence=0.15:start_threshold=-45dB,aresample=44100",
                    str(mp3_clean),
                ],
                check=True, timeout=60,
            )
            dur = _get_dur(mp3_clean)
            ayah_segments.append({
                "ayah": ay,
                "text": f"﴿ {txt} ﴾",
                "start": cur_t,
                "end": cur_t + dur,
                "wav": mp3_clean,
            })
            audio_concat_inputs.append(mp3_clean)
            cur_t += dur
            print(f"   🔊 الآية {ay}: {dur:.1f}ث", flush=True)

        total_dur = cur_t + 0.6
        recitation_wav = work_dir / "full_recitation.wav"
        concat_args = []
        for p in audio_concat_inputs:
            concat_args.extend(["-i", str(p)])
        fc_aud = "".join(f"[{i}:a]" for i in range(len(audio_concat_inputs))) + f"concat=n={len(audio_concat_inputs)}:v=0:a=1,apad=pad_dur=0.6[a]"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", *concat_args, "-filter_complex", fc_aud, "-map", "[a]", "-t", f"{total_dur:.3f}", str(recitation_wav)],
            check=True, timeout=60,
        )

        # 1) سحب الشرائح المطابقة من البنك
        bank_clips, used_tags = _collect_matching_bank_clips(work_dir, cfg)

        # 2) استيراد مباشر وتلقائي لشرائح خالية من الكتابات إذا نقصت الشرائح في البنك
        if len(bank_clips) < 4:
            print("🌐 استيراد شرائح إضافية نظيفة بدون كتابات مباشرة من المكتبات المفتوحة...", flush=True)
            imp_clips, imp_tags = _import_stock_videos_direct(work_dir, cfg, needed=max(3, 5 - len(bank_clips)), preset_name=args.preset)
            bank_clips.extend(imp_clips)
            used_tags.extend(imp_tags)

        if not bank_clips:
            _send_tg_text(f"❌ [تجربة {args.preset}] تعذر العثور على شرائح في البنك أو استيرادها من Pixabay/Wikimedia.")
            return

        # بناء خط زمني متنوّع بدون تكرار متجاور
        needed_clips = max(2, int(total_dur // 4.5) + 1)
        timeline_clips: list[tuple[Path, bool]] = []
        for i in range(needed_clips):
            clip_idx = i % len(bank_clips)
            flip = (i >= len(bank_clips)) and ((i // len(bank_clips)) % 2 == 1)
            timeline_clips.append((bank_clips[clip_idx], flip))

        # 3) جلب مؤثر صوتي طبيعي حقيقي إذا كانت الشرائح المستوردة صامتة
        any_clip_audio = any(_has_audio(cp) for cp, _ in timeline_clips)
        sfx_bed_wav = None if any_clip_audio else _fetch_real_sfx_from_wikimedia(work_dir, cfg, total_dur)

        vid_inputs = ["-i", str(recitation_wav)]
        norm_parts = []
        concat_pairs = []

        for idx, (cp, flip) in enumerate(timeline_clips, start=1):
            vid_inputs.extend(["-i", str(cp)])
            flip_f = ",hflip" if flip else ""
            norm_parts.append(
                f"[{idx}:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280{flip_f},fps=24,setsar=1,format=yuv420p[v{idx}];"
            )
            if _has_audio(cp):
                norm_parts.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo[a{idx}];")
            else:
                cdur = _get_dur(cp)
                norm_parts.append(f"anullsrc=r=44100:cl=stereo:d={cdur:.3f}[a{idx}];")
            concat_pairs.append(f"[v{idx}][a{idx}]")

        n_seg = len(timeline_clips)
        fc_parts = "".join(norm_parts)
        fc_parts += "".join(concat_pairs) + f"concat=n={n_seg}:v=1:a=1[rawv][rawsfx];"

        extra_inputs = []
        next_in_idx = 1 + n_seg

        sfx_idx_label = "[rawsfx]"
        if sfx_bed_wav and sfx_bed_wav.exists():
            extra_inputs.extend(["-i", str(sfx_bed_wav)])
            sfx_idx_label = f"[{next_in_idx}:a]"
            next_in_idx += 1

        header_png = work_dir / "header.png"
        has_header = _render_subtitle_png(cfg["title_ar"], header_png, is_header=True)
        cur_v_label = "rawv"

        if has_header:
            extra_inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(header_png)])
            fc_parts += f"[{cur_v_label}][{next_in_idx}:v]overlay=0:0:shortest=1[vh];"
            cur_v_label = "vh"
            next_in_idx += 1

        for s_i, seg in enumerate(ayah_segments):
            sub_png = work_dir / f"sub_{s_i}.png"
            if _render_subtitle_png(seg["text"], sub_png, is_header=False):
                extra_inputs.extend(["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(sub_png)])
                en_expr = f"between(t,{seg['start']:.2f},{seg['end']:.2f})"
                out_lbl = f"vs{s_i}"
                fc_parts += f"[{cur_v_label}][{next_in_idx}:v]overlay=0:0:enable='{en_expr}':shortest=1[{out_lbl}];"
                cur_v_label = out_lbl
                next_in_idx += 1

        sfx_v = max(0.0, min(0.45, args.sfx_vol))
        fc_parts += (
            f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,volume=1.0[recit];"
            f"{sfx_idx_label}atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,volume={sfx_v:.2f}[sfx];"
            "[recit][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout];"
            f"[{cur_v_label}]format=yuv420p[vout]"
        )

        out_path = Path(args.out)
        print("🎬 جاري المونتاج النهائي (تلاوة + شرائح مطابقة + صوت طبيعي + حجم ~6MB)...", flush=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                *vid_inputs, *extra_inputs,
                "-filter_complex", fc_parts,
                "-map", "[vout]", "-map", "[aout]",
                "-t", f"{total_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                "-maxrate", "2100k", "-bufsize", "4200k", "-movflags", "+faststart", "-fps_mode", "cfr",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
                str(out_path),
            ],
            check=True, timeout=240,
        )

        mb = out_path.stat().st_size / (1024 * 1024)
        tags_txt = " ، ".join(f"#{t}" for t in dict.fromkeys(used_tags))
        has_sfx_txt = "🔊 صوت طبيعي مدمج" if (any_clip_audio or sfx_bed_wav) else "🔇 بدون مؤثرات"
        print(f"✅ تم إنتاج الفيديو التجريبي ({total_dur:.1f}ث | {mb:.1f} MB): {out_path}", flush=True)
        cap = (
            f"🎬 تجربة قرآنية ({args.preset}) | {cfg['title_ar']}\n"
            f"⏱ {total_dur:.1f}ث | 📦 {mb:.1f} MB | {has_sfx_txt}\n"
            f"🎞️ الشرائح: {tags_txt}"
        )
        _send_test_video_to_telegram(out_path, cap)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
