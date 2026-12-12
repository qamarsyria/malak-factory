#!/usr/bin/env python3
"""
scripts/telegram_bank.py
========================
مدير «بنك الشرائح الموحّد» على تلجرام:
1) يميز مصدر كل شريحة بدقة: (ai_drawn | manual | stock).
2) يلتقط الشرائح اليدوية من القناة (بوسم أو بدون وسم) ويوسم غير الموسوم تلقائياً عبر Gemini دون إخضاع اليدوي لفلاتر الرفض.
3) يحسب البصمة البصرية الإدراكية (vhash) لمنع رفع أو تخزين أي شريحة مكررة بصرياً داخل المخزن.
4) ينظف المحذوف صامتاً، ويقرأ الفهرس المثبّت.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"
GEMINI_CATALOG_FILE = _REPO_ROOT / "state" / "gemini_bank_catalog.json"

VIDEO_W = 720
VIDEO_H = 1280
FPS = 24


def _get_bot_token() -> str:
    return (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()


def _get_bank_chat_id() -> str:
    return (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()


def _normalize_ar(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي")
    return text.lower().strip()


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_video_vhash(video_path: str | Path) -> str:
    """يحسب بصمة بصرية إدراكية (64-bit dHash) لمنتصف الفيديو لاكتشاف التكرار حتى مع تغير الدقة أو الصوت."""
    vp = Path(video_path)
    if not vp.exists():
        return ""
    tmp_jpg = vp.with_suffix(".vh.jpg")
    try:
        from PIL import Image
        dur = _get_media_dur(vp, 3.0)
        ss = max(0.2, min(dur * 0.45, dur - 0.3))
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(vp), "-frames:v", "1", "-q:v", "4", str(tmp_jpg)],
            check=True, capture_output=True, timeout=12,
        )
        if not tmp_jpg.exists():
            return ""
        with Image.open(tmp_jpg) as im:
            g = im.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
            px = list(g.getdata())
        bits = 0
        for row in range(8):
            off = row * 9
            for col in range(8):
                bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
        return f"{bits:016x}"
    except Exception:
        return ""
    finally:
        tmp_jpg.unlink(missing_ok=True)


def _get_media_dur(path: Path, fallback: float = 5.0) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        v = float(r.stdout.strip() or 0)
        return v if v > 0 else fallback
    except Exception:
        return fallback


def _has_audio_stream(path: Path) -> bool:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        return "audio" in (r.stdout or "").lower()
    except Exception:
        return False


def infer_entry_origin(entry: dict, tag: str = "") -> str:
    org = str(entry.get("origin") or "").strip().lower()
    if org in ("ai_drawn", "manual", "stock"):
        return org
    src = str(entry.get("source") or "").strip().lower()
    if entry.get("manual") or src in ("telegram_sync", "telegram_manual", "manual"):
        return "manual"
    if src.startswith(("deapi", "hf:", "flux_", "ai")):
        return "ai_drawn"
    if src.startswith(("stock", "pexels", "pixabay")) or entry.get("stock_id"):
        return "stock"
    return "ai_drawn" if str(tag).startswith("islamic_q_") else "stock"


def load_bank_state() -> dict:
    if BANK_STATE_FILE.exists():
        try:
            data = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("clips", {})
                data.setdefault("pending_manual", [])
                data.setdefault("last_update_id", 0)
                return data
        except Exception:
            pass
    return {"clips": {}, "pending_manual": [], "last_update_id": 0}


def save_bank_state(state: dict):
    BANK_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    BANK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_bank_state():
    save_bank_state({"clips": {}, "pending_manual": [], "last_update_id": 0})
    print("🧹 تم تصفير state/telegram_bank.json بالكامل.", flush=True)


def get_used_media_fingerprints(state: dict | None = None) -> tuple[set[str], set[str], set[str]]:
    st = state if state is not None else load_bank_state()
    f_uids: set[str] = set()
    md5s: set[str] = set()
    stock_ids: set[str] = set()
    for entries in (st.get("clips") or {}).values():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_unique_id"):
                f_uids.add(str(e["file_unique_id"]))
            if e.get("md5"):
                md5s.add(str(e["md5"]))
            if e.get("stock_id"):
                stock_ids.add(str(e["stock_id"]))
    return f_uids, md5s, stock_ids


def get_used_vhashes(state: dict | None = None) -> set[str]:
    st = state if state is not None else load_bank_state()
    vhs: set[str] = set()
    for entries in (st.get("clips") or {}).values():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("vhash"):
                vhs.add(str(e["vhash"]))
    return vhs


def _load_extra_catalog_items() -> list[dict]:
    try:
        scripts_dir = str(Path(__file__).resolve().parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import bank_extra_catalog
        return bank_extra_catalog.get_extra_items()
    except Exception:
        return []


def _load_manifest_items() -> list[dict]:
    items: list[dict] = []
    if MANIFEST_FILE.exists():
        try:
            items = json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", [])
        except Exception:
            items = []

    seen_tags = {it.get("tag") for it in items if it.get("tag")}
    for extra in _load_extra_catalog_items():
        tg = extra.get("tag")
        if tg and tg not in seen_tags:
            items.append(extra)
            seen_tags.add(tg)
    return items


def is_telegram_clip_alive(
    tok: str,
    bank_cid: str,
    msg_id: int = 0,
    file_id: str = "",
    session: requests.Session | None = None,
) -> bool:
    if not tok:
        return True
    sess = session or requests

    if bank_cid and int(msg_id or 0) > 0:
        for attempt in range(2):
            try:
                r = sess.post(
                    f"https://api.telegram.org/bot{tok}/editMessageReplyMarkup",
                    json={"chat_id": bank_cid, "message_id": int(msg_id), "reply_markup": {"inline_keyboard": []}},
                    timeout=12,
                )
                if r.status_code == 200:
                    return True
                if r.status_code == 429 and attempt == 0:
                    wait_s = min(10, int((r.json().get("parameters") or {}).get("retry_after", 3)))
                    time.sleep(wait_s)
                    continue
                desc = (r.json().get("description") or "").lower()
                if "message is not modified" in desc or "not enough rights" in desc:
                    return True
                if any(k in desc for k in ("not found", "message_id_invalid", "deleted", "identifier is not specified")):
                    return False
                return True
            except Exception:
                return True

    if file_id:
        try:
            r2 = sess.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": file_id}, timeout=12)
            if r2.status_code == 200 and r2.json().get("ok"):
                return True
            desc2 = (r2.json().get("description") or "").lower()
            if "file is too big" in desc2:
                return True
            if any(k in desc2 for k in ("wrong file_id", "invalid file_id", "file not found")):
                return False
        except Exception:
            return True

    return True


def prune_deleted_clips() -> int:
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0

    state = load_bank_state()
    clips = state.get("clips", {})
    if not clips:
        return 0

    removed = 0
    sess = requests.Session()
    try:
        for tag in list(clips.keys()):
            entries = clips.get(tag)
            if isinstance(entries, dict):
                entries = [entries]
            if not entries:
                del clips[tag]
                continue
            kept = []
            for e in entries:
                mid = int(e.get("msg_id") or 0)
                fid = str(e.get("file_id") or "")
                if is_telegram_clip_alive(tok, bank_cid, msg_id=mid, file_id=fid, session=sess):
                    kept.append(e)
                else:
                    removed += 1
            if kept:
                clips[tag] = kept
            else:
                del clips[tag]
    finally:
        sess.close()

    if removed > 0:
        save_bank_state(state)
        print(f"🧹 [تنظيف المخزن] تم إزالة {removed} شريحة محذوفة من قناة تلجرام.", flush=True)
    return removed


def register_clip_entry(
    state: dict,
    tag: str,
    file_id: str,
    msg_id: int = 0,
    duration: float = 5.0,
    source: str = "api_bank",
    replace: bool = False,
    file_unique_id: str = "",
    media_md5: str = "",
    stock_id: str = "",
    audio_profile: str = "",
    origin: str = "",
    keywords_ar: str = "",
    vhash: str = "",
):
    clips = state.setdefault("clips", {})
    eff_origin = origin or infer_entry_origin({"source": source, "stock_id": stock_id}, tag=tag)
    new_entry = {
        "file_id": file_id,
        "msg_id": int(msg_id or 0),
        "duration": round(float(duration or 5.0), 2),
        "source": source,
        "origin": eff_origin,
    }
    if file_unique_id:
        new_entry["file_unique_id"] = file_unique_id
    if media_md5:
        new_entry["md5"] = media_md5
    if stock_id:
        new_entry["stock_id"] = stock_id
    if audio_profile:
        new_entry["audio_profile"] = audio_profile
    if keywords_ar:
        new_entry["keywords_ar"] = keywords_ar
    if vhash:
        new_entry["vhash"] = vhash
    if eff_origin == "manual":
        new_entry["manual"] = True

    if replace:
        clips[tag] = [new_entry]
        return

    entries = clips.setdefault(tag, [])
    if isinstance(entries, dict):
        entries = [entries]
        clips[tag] = entries
    if any(
        e.get("file_id") == file_id
        or (file_unique_id and e.get("file_unique_id") == file_unique_id)
        or (vhash and e.get("vhash") == vhash)
        for e in entries
    ):
        return
    entries.append(new_entry)


def upload_clip_to_bank(
    video_path: str | Path,
    tag: str,
    scope: str = "shared",
    kind: str = "world",
    duration: float = 5.0,
    source: str = "api_bank",
    save_state: bool = True,
    replace: bool = False,
    stock_id: str = "",
    audio_profile: str = "",
    origin: str = "",
    vhash: str = "",
) -> dict | None:
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    vp = Path(video_path)
    if not tok or not cid or not vp.exists() or vp.stat().st_size < 10000:
        print("⚠️ تعذر الرفع للبنك: تأكد من TELEGRAM_BOT_TOKEN و TELEGRAM_BANK_CHAT_ID وملف الفيديو.", flush=True)
        return None

    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", tag.strip())
    eff_origin = origin or infer_entry_origin({"source": source, "stock_id": stock_id}, tag=clean_tag)
    media_md5 = _file_md5(vp)
    eff_vhash = vhash or compute_video_vhash(vp)

    if not replace:
        cur_state = load_bank_state()
        _, cur_md5s, cur_sids = get_used_media_fingerprints(cur_state)
        cur_vhs = get_used_vhashes(cur_state)
        if (stock_id and stock_id in cur_sids) or (media_md5 in cur_md5s) or (eff_vhash and eff_vhash in cur_vhs):
            print(f"   ⏭️ [منع تكرار المخزن] تم تخطي رفع نسخة مكررة لـ #{clean_tag}", flush=True)
            return None

    caption = (
        f"#{clean_tag} | scope:{scope} | kind:{kind} | origin:{eff_origin} | src:{source}"
        + (f" | sfx:{audio_profile}" if audio_profile else "")
    )

    for attempt in range(3):
        try:
            with open(vp, "rb") as vf:
                r = requests.post(
                    f"https://api.telegram.org/bot{tok}/sendVideo",
                    data={"chat_id": cid, "caption": caption, "supports_streaming": "true"},
                    files={"video": vf},
                    timeout=120,
                )
            if r.status_code == 429 and attempt < 2:
                wait_s = min(20, int((r.json().get("parameters") or {}).get("retry_after", 5)))
                time.sleep(wait_s)
                continue
            data = r.json() if r.status_code == 200 else {}
            if not data.get("ok"):
                print(f"❌ فشل رفع الشريحة ({clean_tag}): {r.text[:160]}", flush=True)
                return None

            msg = data["result"]
            vid_obj = msg.get("video") or msg.get("document") or {}
            file_id = vid_obj.get("file_id")
            file_uid = vid_obj.get("file_unique_id") or ""
            msg_id = msg.get("message_id", 0)
            vid_dur = float(vid_obj.get("duration") or duration or 5.0)
            if not file_id:
                return None

            if save_state:
                state = load_bank_state()
                register_clip_entry(
                    state,
                    clean_tag,
                    file_id,
                    msg_id=msg_id,
                    duration=vid_dur,
                    source=source,
                    replace=replace,
                    file_unique_id=file_uid,
                    media_md5=media_md5,
                    stock_id=stock_id,
                    audio_profile=audio_profile,
                    origin=eff_origin,
                    vhash=eff_vhash,
                )
                save_bank_state(state)

            print(f"   ☁️ [Bank Upload] #{clean_tag} [{eff_origin}] -> file_id محفوظ ({vid_dur:.1f}ث)", flush=True)
            return {
                "tag": clean_tag,
                "file_id": file_id,
                "file_unique_id": file_uid,
                "md5": media_md5,
                "vhash": eff_vhash,
                "stock_id": stock_id,
                "audio_profile": audio_profile,
                "origin": eff_origin,
                "msg_id": msg_id,
                "duration": vid_dur,
                "source": source,
            }
        except Exception as e:
            if attempt < 2:
                time.sleep(3)
                continue
            print(f"⚠️ خطأ أثناء رفع {clean_tag} لتلجرام: {str(e)[:100]}", flush=True)
            return None
    return None


def _edit_telegram_caption(msg_id: int, new_caption: str):
    tok, cid = _get_bot_token(), _get_bank_chat_id()
    if not tok or not cid or int(msg_id or 0) <= 0:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{tok}/editMessageCaption",
            json={"chat_id": cid, "message_id": int(msg_id), "caption": new_caption[:1024]},
            timeout=15,
        )
    except Exception:
        pass


def _save_manual_catalog_tag(info: dict):
    tag = info.get("tag")
    if not tag:
        return
    data = {"version": 1, "items": []}
    if GEMINI_CATALOG_FILE.exists():
        try:
            d = json.loads(GEMINI_CATALOG_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("items"), list):
                data = d
        except Exception:
            pass
    if all(it.get("tag") != tag for it in data["items"]):
        data["items"].append({
            "tag": tag,
            "scope": info.get("scope", "islamic"),
            "kind": "world",
            "origin": "manual",
            "audio_profile": info.get("audio_profile", "none"),
            "keywords_ar": info.get("keywords_ar", ""),
            "prompt_en": info.get("prompt_en", "User manually selected and verified Islamic clip"),
        })
        GEMINI_CATALOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        GEMINI_CATALOG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_uploaded_records(records: list[dict], replace_older: bool = False, verify_alive: bool = False) -> int:
    if not records:
        return 0
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    state = load_bank_state()
    added = 0
    sess = requests.Session() if verify_alive else None
    try:
        for rec in records:
            tag = rec.get("tag")
            fid = rec.get("file_id")
            mid = int(rec.get("msg_id") or 0)
            if not tag or not fid:
                continue
            if verify_alive and tok and bank_cid:
                if not is_telegram_clip_alive(tok, bank_cid, msg_id=mid, file_id=fid, session=sess):
                    continue
            existing_entries = state.get("clips", {}).get(tag, [])
            already_has = any(
                e.get("file_id") == fid
                for e in (existing_entries if isinstance(existing_entries, list) else [existing_entries])
            )
            register_clip_entry(
                state,
                tag=tag,
                file_id=fid,
                msg_id=mid,
                duration=rec.get("duration", 5.0),
                source=rec.get("source", "api_bank"),
                replace=replace_older,
                file_unique_id=str(rec.get("file_unique_id") or ""),
                media_md5=str(rec.get("md5") or ""),
                stock_id=str(rec.get("stock_id") or ""),
                audio_profile=str(rec.get("audio_profile") or ""),
                origin=str(rec.get("origin") or ""),
                keywords_ar=str(rec.get("keywords_ar") or ""),
                vhash=str(rec.get("vhash") or ""),
            )
            if not already_has:
                added += 1
    finally:
        if sess is not None:
            sess.close()

    if added > 0:
        save_bank_state(state)
    return added


def download_file_id(file_id: str, out_path: Path) -> bool:
    tok = _get_bot_token()
    if not tok or not file_id:
        return False
    for attempt in range(3):
        try:
            r = requests.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": file_id}, timeout=20)
            if r.status_code != 200 or not r.json().get("ok"):
                return False
            fpath = (r.json().get("result") or {}).get("file_path")
            if not fpath:
                return False

            dl = requests.get(f"https://api.telegram.org/file/bot{tok}/{fpath}", timeout=60, stream=True)
            if dl.status_code != 200:
                continue
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "wb") as f:
                for chunk in dl.iter_content(32768):
                    f.write(chunk)
            if out_path.exists() and out_path.stat().st_size > 10:
                return True
        except Exception as e:
            if attempt == 2:
                print(f"⚠️ تعذر تنزيل الملف من تلجرام: {str(e)[:80]}", flush=True)
            time.sleep(2)
    return False


def sync_pinned_index_from_telegram() -> int:
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0

    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getChat", params={"chat_id": bank_cid}, timeout=20)
        if r.status_code != 200 or not r.json().get("ok"):
            return 0
        pinned = (r.json().get("result") or {}).get("pinned_message") or {}
        doc = pinned.get("document") or {}
        fid = doc.get("file_id")
        fname = (doc.get("file_name") or "").lower()
        if not fid or "bank_index" not in fname:
            return 0

        tmp_dir = Path(tempfile.mkdtemp(prefix="tg_idx_"))
        try:
            idx_path = tmp_dir / "bank_index.json"
            if not download_file_id(fid, idx_path):
                return 0
            data = json.loads(idx_path.read_text(encoding="utf-8"))
            recs = data if isinstance(data, list) else data.get("records", [])
            return merge_uploaded_records(recs, verify_alive=True)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        print(f"⚠️ فشل قراءة الفهرس المثبّت: {str(e)[:80]}", flush=True)
        return 0


def process_pending_manual_clips(auto_tagger: Callable[[Path, str], dict | None]) -> int:
    state = load_bank_state()
    pending = state.get("pending_manual") or []
    if not pending:
        return 0

    tmp_dir = Path(tempfile.mkdtemp(prefix="tg_manual_tag_"))
    tagged_count = 0
    still_pending = []
    try:
        for item in pending:
            fid = item.get("file_id")
            fuid = item.get("file_unique_id", "")
            mid = int(item.get("msg_id") or 0)
            dur = float(item.get("duration") or 5.0)
            raw_cap = str(item.get("caption") or "").strip()
            if not fid:
                continue

            vp = tmp_dir / f"man_{mid}.mp4"
            if not download_file_id(fid, vp):
                still_pending.append(item)
                continue

            info = auto_tagger(vp, raw_cap)
            if not isinstance(info, dict) or not info.get("tag"):
                still_pending.append(item)
                continue

            tg = re.sub(r"[^a-zA-Z0-9_]", "_", str(info["tag"]).lower()).strip("_")
            if len(tg) < 4:
                tg = f"islamic_manual_{mid or random.randint(100,999)}"
            ap = str(info.get("audio_profile") or "none").strip().lower()
            kw = str(info.get("keywords_ar") or raw_cap or tg).strip()
            sc = str(info.get("scope") or "islamic").strip()

            register_clip_entry(
                state,
                tag=tg,
                file_id=fid,
                msg_id=mid,
                duration=dur,
                source="telegram_manual",
                replace=False,
                file_unique_id=fuid,
                media_md5=_file_md5(vp),
                audio_profile=ap,
                origin="manual",
                keywords_ar=kw,
                vhash=compute_video_vhash(vp),
            )
            _save_manual_catalog_tag({"tag": tg, "scope": sc, "audio_profile": ap, "keywords_ar": kw, "prompt_en": info.get("prompt_en", "")})
            new_cap = f"#{tg} | origin:manual | sfx:{ap}" + (f" | {raw_cap[:120]}" if raw_cap else "")
            _edit_telegram_caption(mid, new_cap)
            tagged_count += 1
            print(f"   🏷️✅ [وسم يدوي تلقائي] رسالة {mid} -> #{tg} ({kw[:40]})", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    state["pending_manual"] = still_pending
    if tagged_count > 0 or len(still_pending) != len(pending):
        save_bank_state(state)
    return tagged_count


def sync_from_bot_updates(
    prune_deleted: bool = True,
    auto_tagger: Callable[[Path, str], dict | None] | None = None,
) -> int:
    if prune_deleted:
        prune_deleted_clips()

    added = sync_pinned_index_from_telegram()
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok:
        return added

    state = load_bank_state()
    offset = int(state.get("last_update_id") or 0)
    if offset > 0:
        offset += 1

    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getUpdates",
            params={"offset": offset, "limit": 100, "allowed_updates": json.dumps(["channel_post", "message"])},
            timeout=20,
        )
        if r.status_code == 200 and r.json().get("ok"):
            for upd in r.json().get("result", []):
                uid = int(upd.get("update_id", 0))
                if uid > state.get("last_update_id", 0):
                    state["last_update_id"] = uid
                msg = upd.get("channel_post") or upd.get("message") or {}
                chat_id = str((msg.get("chat") or {}).get("id", ""))
                if bank_cid and chat_id != bank_cid:
                    continue
                vid_obj = msg.get("video") or msg.get("document")
                if not vid_obj:
                    continue
                fid = vid_obj.get("file_id")
                fuid = vid_obj.get("file_unique_id") or ""
                mid = int(msg.get("message_id", 0))
                dur = float(vid_obj.get("duration") or 5.0)
                cap = msg.get("caption") or ""
                if not fid:
                    continue

                tags = re.findall(r"#([a-zA-Z0-9_]+)", cap)
                org_m = re.search(r"origin:([a-zA-Z_]+)", cap)
                sfx_m = re.search(r"sfx:([a-zA-Z0-9_]+)", cap)
                eff_org = org_m.group(1) if org_m else "manual"
                sfx_p = sfx_m.group(1) if sfx_m else ""

                if tags:
                    for tg in tags:
                        entries = state.get("clips", {}).get(tg, [])
                        already = any(
                            e.get("file_id") == fid or (fuid and e.get("file_unique_id") == fuid)
                            for e in (entries if isinstance(entries, list) else [entries])
                        )
                        register_clip_entry(
                            state,
                            tag=tg,
                            file_id=fid,
                            msg_id=mid,
                            duration=dur,
                            source="telegram_sync" if eff_org == "manual" else eff_org,
                            replace=False,
                            file_unique_id=fuid,
                            audio_profile=sfx_p,
                            origin=eff_org,
                        )
                        if not already:
                            added += 1
                else:
                    pend = state.setdefault("pending_manual", [])
                    if not any(p.get("file_id") == fid or (fuid and p.get("file_unique_id") == fuid) for p in pend):
                        pend.append({"file_id": fid, "file_unique_id": fuid, "msg_id": mid, "duration": dur, "caption": cap})
            save_bank_state(state)
    except Exception as e:
        print(f"⚠️ فشل مزامنة تحديثات تلجرام: {str(e)[:80]}", flush=True)

    if auto_tagger is not None:
        added += process_pending_manual_clips(auto_tagger)
    return added


def fetch_clip_by_tag(
    tag: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
    allowed_origins: tuple[str, ...] | None = None,
) -> Path | None:
    state = load_bank_state()
    entries = state.get("clips", {}).get(tag)
    if isinstance(entries, dict):
        entries = [entries]
    if not entries:
        return None

    if allowed_origins:
        entries = [e for e in entries if infer_entry_origin(e, tag=tag) in allowed_origins]
        if not entries:
            return None

    used = used_file_ids if used_file_ids is not None else set()
    fresh = [e for e in entries if e.get("file_id") and e["file_id"] not in used]
    pool = fresh or [e for e in entries if e.get("file_id")]
    if not pool:
        return None

    chosen = random.choice(pool)
    fid = chosen["file_id"]
    out_p = Path(out_path)

    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        fid_hash = hashlib.md5(fid.encode("utf-8")).hexdigest()[:12]
        cached = cache_dir / f"bank_{fid_hash}.mp4"
        if cached.exists() and cached.stat().st_size > 10000:
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        if download_file_id(fid, cached) and cached.stat().st_size > 10000:
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        return None

    if download_file_id(fid, out_p) and out_p.stat().st_size > 10000:
        used.add(fid)
        return out_p
    return None


def fetch_by_keywords(
    text_ar: str,
    out_path: str | Path,
    allowed_scopes: tuple[str, ...] = ("shared",),
    allowed_kinds: tuple[str, ...] = ("world",),
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
    tag_prefixes: tuple[str, ...] | None = None,
) -> tuple[str | None, Path | None]:
    state = load_bank_state()
    available_tags = set(state.get("clips", {}).keys())
    if not available_tags:
        return None, None

    items = _load_manifest_items()
    candidates = [
        it for it in items
        if it.get("tag") in available_tags
        and it.get("scope") in allowed_scopes
        and it.get("kind") in allowed_kinds
        and (not tag_prefixes or str(it.get("tag", "")).startswith(tag_prefixes))
    ]
    if not candidates:
        if "world" in allowed_kinds:
            fallback_prefixes = tag_prefixes or (("islamic_",) if "islamic" in allowed_scopes else ("world_",))
            pool_tags = [t for t in available_tags if t.startswith(fallback_prefixes)]
            if pool_tags:
                tg = random.choice(pool_tags)
                p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
                return (tg, p) if p else (None, None)
        return None, None

    text_norm = _normalize_ar(text_ar or "")
    scored: list[tuple[int, dict]] = []
    for it in candidates:
        kws = [_normalize_ar(k) for k in re.split(r"[،,]+", it.get("keywords_ar", "")) if k.strip()]
        score = sum(1 for kw in kws if kw and kw in text_norm)
        scored.append((score, it))

    max_score = max(s for s, _ in scored)
    best_pool = [it for s, it in scored if s == max_score]
    chosen_item = random.choice(best_pool)
    tg = chosen_item["tag"]
    p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
    return (tg, p) if p else (None, None)


def fetch_islamic_sacred(
    text_ar: str,
    out_path: str | Path,
    category: str = "any",
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> tuple[str | None, Path | None]:
    return fetch_by_keywords(
        text_ar=text_ar, out_path=out_path, allowed_scopes=("islamic", "shared"),
        allowed_kinds=("world",), used_file_ids=used_file_ids, cache_dir=cache_dir, tag_prefixes=None,
    )


def fetch_miracle_world(
    text_ar: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> tuple[str | None, Path | None]:
    return fetch_by_keywords(
        text_ar=text_ar, out_path=out_path, allowed_scopes=("shared",),
        allowed_kinds=("world",), used_file_ids=used_file_ids, cache_dir=cache_dir, tag_prefixes=("world_miracle_",),
    )


def compose_world_with_fx(
    world_mp4: str | Path,
    out_mp4: str | Path,
    target_dur: float,
    fx_mp4: str | Path | None = None,
    fx_opacity: float = 0.72,
    w: int = VIDEO_W,
    h: int = VIDEO_H,
    fps: int = FPS,
    keep_audio: bool = True,
) -> bool:
    wp, op = Path(world_mp4), Path(out_mp4)
    if not wp.exists():
        return False
    try:
        w_dur = _get_media_dur(wp, 5.0)
        has_aud = keep_audio and _has_audio_stream(wp)
        fade_out_st = max(0.0, target_dur - 0.25)

        if w_dur >= target_dur - 0.10:
            bg_expr = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = f"[0:a]atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
        elif target_dur <= w_dur * 1.35:
            pts_f = target_dur / w_dur; tempo_f = max(0.5, min(2.0, 1.0 / pts_f))
            bg_expr = f"[0:v]setpts={pts_f:.4f}*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = f"[0:a]atempo={tempo_f:.4f},atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
        else:
            bg_expr = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[fwd];[fwd]split[a][b];[b]reverse[rev];[a][rev]concat=n=2:v=1:a=0[pp];[pp]loop=loop=-1:size=32767:start=0[bg]"
            aud_expr = f"[0:a]aloop=loop=-1:size=2000000000,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"

        if fx_mp4 and Path(fx_mp4).exists():
            fx_dur = _get_media_dur(Path(fx_mp4), 5.0)
            if fx_dur >= target_dur - 0.10:
                fx_expr = f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fx]"
            else:
                fx_expr = f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fxf];[fxf]split[fa][fb];[fb]reverse[fxr];[fa][fxr]concat=n=2:v=1:a=0[fxp];[fxp]loop=loop=-1:size=32767:start=0[fx]"
            fc = f"{bg_expr};{fx_expr};[bg][fx]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp), "-i", str(fx_mp4)]
        else:
            fc = f"{bg_expr};[bg]format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp)]

        if has_aud:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", f"{fc};{aud_expr}", "-map", "[v]", "-map", "[a]", "-t", f"{target_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(op)]
        else:
            cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[v]", "-t", f"{target_dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(op)]

        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return op.exists() and op.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ فشل دمج الخلفية مع المؤثرات: {str(e)[:80]}", flush=True)
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "reset":
        reset_bank_state()
    elif cmd in ("prune", "verify"):
        rem = prune_deleted_clips()
        st = load_bank_state()
        print(f"🧹 تم التحقق من القناة: حُذف {rem} سجل غير موجود | المتبقي الفعلي: {len(st.get('clips', {}))} وسم", flush=True)
    elif cmd == "sync":
        added = sync_from_bot_updates(prune_deleted=True)
        st = load_bank_state()
        print(f"🔄 تمت المزامنة: +{added} شريحة جديدة | إجمالي الوسوم المخزنة: {len(st.get('clips', {}))}", flush=True)
    elif cmd == "catalog":
        items = _load_manifest_items()
        print(f"📚 إجمالي الشرائح في الكتالوج الكلي: {len(items)}", flush=True)
        for it in items:
            print(f"   • #{it.get('tag')} [{it.get('scope')}/{it.get('kind')}]", flush=True)
    else:
        st = load_bank_state()
        clips = st.get("clips", {})
        total_files = sum(len(v) if isinstance(v, list) else 1 for v in clips.values())
        print(f"📊 حالة بنك تلجرام: {len(clips)} وسم جاهز | {total_files} شريحة مخزنة | معلق يدوي: {len(st.get('pending_manual') or [])}", flush=True)
        for tg, vals in sorted(clips.items()):
            lst = vals if isinstance(vals, list) else [vals]
            orgs = ",".join(sorted({infer_entry_origin(e, tg) for e in lst}))
            print(f"   • #{tg}: {len(lst)} نسخة [{orgs}]", flush=True)


if __name__ == "__main__":
    main()
