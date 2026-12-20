#!/usr/bin/env python3
"""
scripts/telegram_bank.py
========================
مدير «بنك الشرائح الموحّد» على تلجرام:
- يدعم ignored_pinned_fids لتجاهل أي فهرس قديم عالق في سيرفرات تيليجرام للأبد بعد التصفير.
- يرفع الشرائح بوسم مفصل ووصف عربي وإنجليزي واضح.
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
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = _REPO_ROOT / "state" / "bank_manifest.json"
BANK_STATE_FILE = _REPO_ROOT / "state" / "telegram_bank.json"

VIDEO_W = 720
VIDEO_H = 1280
FPS = 24


def _get_bot_token() -> str:
    return (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()


def _get_bank_chat_id() -> str:
    return (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()


def _get_media_dur(path: Path, fallback: float = 8.0) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=15,
        )
        v = float(r.stdout.strip() or 0)
        return v if v > 0 else fallback
    except Exception:
        return fallback


def _compute_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def _ffmpeg_cfr_args() -> list[str]:
    try:
        r = subprocess.run(["ffmpeg", "-h"], capture_output=True, text=True, timeout=10)
        if "-fps_mode" in (r.stdout or "") + (r.stderr or ""):
            return ["-fps_mode", "cfr"]
    except Exception:
        pass
    return ["-vsync", "cfr"]


def load_bank_state() -> dict:
    if BANK_STATE_FILE.exists():
        try:
            data = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("clips", {})
                data.setdefault("last_update_id", 0)
                data.setdefault("ignored_pinned_fids", [])
                return data
        except Exception:
            pass
    return {"clips": {}, "last_update_id": 0, "ignored_pinned_fids": []}


def save_bank_state(state: dict):
    BANK_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    BANK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def inspect_bank_channel() -> dict:
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    info = {"chat_id": cid, "type": "", "title": "", "username": "", "has_pinned_index": False, "pinned_name": "", "pinned_fid": "", "pinned_mid": 0}
    if not tok or not cid:
        return info
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getChat", params={"chat_id": cid}, timeout=15)
        if r.status_code == 200 and r.json().get("ok"):
            res = r.json().get("result") or {}
            info["type"] = res.get("type") or ""
            info["title"] = res.get("title") or res.get("first_name") or ""
            info["username"] = res.get("username") or ""
            pinned = res.get("pinned_message") or {}
            doc = pinned.get("document") or {}
            pname = doc.get("file_name") or ""
            info["pinned_name"] = pname
            info["pinned_fid"] = doc.get("file_id") or ""
            info["pinned_mid"] = int(pinned.get("message_id") or 0)
            info["has_pinned_index"] = ("bank_index" in pname.lower())
    except Exception:
        pass
    return info


def reset_bank_completely() -> dict:
    """يفك التثبيت + يحفظ أي فهرس قديم عالق في ignored_pinned_fids + يتجاوز كل getUpdates القديمة."""
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    old_st = load_bank_state()
    ignored_fids = list(old_st.get("ignored_pinned_fids") or [])
    latest_uid = int(old_st.get("last_update_id") or 0)

    if tok and cid:
        try:
            r = requests.get(f"https://api.telegram.org/bot{tok}/getChat", params={"chat_id": cid}, timeout=15)
            if r.status_code == 200 and r.json().get("ok"):
                pinned = (r.json().get("result") or {}).get("pinned_message") or {}
                pid = pinned.get("message_id")
                doc = pinned.get("document") or {}
                pfid = doc.get("file_id") or ""
                pfuid = doc.get("file_unique_id") or ""
                if pfid and pfid not in ignored_fids:
                    ignored_fids.append(pfid)
                if pfuid and pfuid not in ignored_fids:
                    ignored_fids.append(pfuid)
                if pid:
                    u1 = requests.post(f"https://api.telegram.org/bot{tok}/unpinChatMessage", data={"chat_id": cid, "message_id": pid}, timeout=15)
                    d1 = requests.post(f"https://api.telegram.org/bot{tok}/deleteMessage", data={"chat_id": cid, "message_id": pid}, timeout=15)
                    print(f"   🧹 unpin={u1.status_code} | delete={d1.status_code}", flush=True)
            requests.post(f"https://api.telegram.org/bot{tok}/unpinAllChatMessages", data={"chat_id": cid}, timeout=15)
        except Exception as e:
            print(f"   ⚠️ reset telegram warning: {e}", flush=True)

    if tok:
        try:
            u = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates", params={"offset": -1, "limit": 1}, timeout=15)
            if u.status_code == 200 and u.json().get("ok"):
                res = u.json().get("result") or []
                if res:
                    latest_uid = max(latest_uid, int(res[-1].get("update_id") or 0))
                    requests.get(f"https://api.telegram.org/bot{tok}/getUpdates", params={"offset": latest_uid + 1, "limit": 1}, timeout=15)
        except Exception:
            pass

    clean = {"clips": {}, "last_update_id": latest_uid, "ignored_pinned_fids": ignored_fids}
    save_bank_state(clean)
    return clean


def _load_manifest_items() -> list[dict]:
    if MANIFEST_FILE.exists():
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", [])
        except Exception:
            pass
    return []


def infer_entry_origin(entry: dict | str, tag: str = "") -> str:
    if isinstance(entry, dict):
        org = (entry.get("origin") or "").strip().lower()
        if org in ("manual", "ai_drawn", "stock"):
            return org
        src = (entry.get("source") or "").strip().lower()
        if src in ("manual", "telegram_sync") or str(tag).startswith("islamic_manual_"):
            return "manual"
        if src.startswith("stock:") or "pexels" in src or "pixabay" in src or entry.get("stock_id"):
            return "stock"
        if any(k in src for k in ("deapi", "hf:", "kaggle", "wan", "ltx", "ai", "auto")):
            return "ai_drawn"
    return "manual" if str(tag).startswith("islamic_manual_") else "ai_drawn"


def get_used_media_fingerprints(bank_state: dict | None = None) -> tuple[set[str], set[str], set[str]]:
    st = bank_state if isinstance(bank_state, dict) else load_bank_state()
    fids: set[str] = set()
    md5s: set[str] = set()
    stock_ids: set[str] = set()
    for ents in (st.get("clips") or {}).values():
        lst = ents if isinstance(ents, list) else [ents]
        for e in lst:
            if not isinstance(e, dict):
                continue
            if e.get("file_id"):
                fids.add(str(e["file_id"]))
            if e.get("md5"):
                md5s.add(str(e["md5"]))
            if e.get("stock_id"):
                stock_ids.add(str(e["stock_id"]))
    return fids, md5s, stock_ids


def get_used_vhashes(bank_state: dict | None = None) -> set[str]:
    st = bank_state if isinstance(bank_state, dict) else load_bank_state()
    vhs: set[str] = set()
    for ents in (st.get("clips") or {}).values():
        lst = ents if isinstance(ents, list) else [ents]
        for e in lst:
            if isinstance(e, dict) and e.get("vhash"):
                vhs.add(str(e["vhash"]))
    return vhs


def register_clip_entry(
    state: dict,
    tag: str,
    file_id: str,
    msg_id: int = 0,
    duration: float = 8.0,
    source: str = "ai",
    origin: str = "",
    stock_id: str = "",
    audio_profile: str = "none",
    md5: str = "",
    vhash: str = "",
    keywords_ar: str = "",
    prompt_en: str = "",
    replace: bool = False,
):
    clips = state.setdefault("clips", {})
    entries = clips.setdefault(tag, [])
    if isinstance(entries, dict):
        entries = [entries]
        clips[tag] = entries

    if replace:
        entries.clear()

    if any(isinstance(e, dict) and e.get("file_id") == file_id for e in entries):
        return
    if md5 and any(isinstance(e, dict) and e.get("md5") == md5 for e in entries):
        return
    if stock_id and any(isinstance(e, dict) and e.get("stock_id") == stock_id for e in entries):
        return

    item: dict = {
        "file_id": file_id,
        "msg_id": int(msg_id or 0),
        "duration": round(float(duration or 8.0), 2),
        "source": source,
        "origin": origin or infer_entry_origin({"source": source, "stock_id": stock_id}, tag),
    }
    if stock_id:
        item["stock_id"] = stock_id
    if audio_profile and audio_profile != "none":
        item["audio_profile"] = audio_profile
    if md5:
        item["md5"] = md5
    if vhash:
        item["vhash"] = vhash
    if keywords_ar:
        item["keywords_ar"] = keywords_ar[:220]
    if prompt_en:
        item["prompt_en"] = prompt_en[:280]

    entries.append(item)


def upload_clip_to_bank(
    video_path: str | Path,
    tag: str,
    scope: str = "shared",
    kind: str = "world",
    duration: float = 8.0,
    source: str = "ai",
    save_state: bool = True,
    replace: bool = False,
    stock_id: str = "",
    audio_profile: str = "none",
    origin: str = "",
    vhash: str = "",
    keywords_ar: str = "",
    prompt_en: str = "",
) -> dict | None:
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    vp = Path(video_path)
    if not tok or not cid or not vp.exists() or vp.stat().st_size < 10000:
        print("⚠️ تعذر الرفع للبنك: تأكد من TELEGRAM_BOT_TOKEN و TELEGRAM_BANK_CHAT_ID وملف الفيديو.", flush=True)
        return None

    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "_", tag.strip()).strip("_") or f"clip_{int(vp.stat().st_mtime)}"
    md5 = _compute_md5(vp)
    eff_origin = origin or infer_entry_origin({"source": source, "stock_id": stock_id}, clean_tag)

    if save_state and not replace:
        st_chk = load_bank_state()
        _, used_md5s, used_sids = get_used_media_fingerprints(st_chk)
        if md5 in used_md5s or (stock_id and stock_id in used_sids):
            return None

    cap_lines = [f"#{clean_tag}"]
    if keywords_ar:
        cap_lines.append(f"📝 {keywords_ar[:200]}")
    if prompt_en:
        cap_lines.append(f"🎬 {prompt_en[:220]}")
    cap_lines.append(f"scope:{scope} | kind:{kind} | origin:{eff_origin} | sfx:{audio_profile or 'none'} | src:{source}")
    caption = "\n".join(cap_lines)[:1000]

    try:
        with open(vp, "rb") as vf:
            r = requests.post(
                f"https://api.telegram.org/bot{tok}/sendVideo",
                data={"chat_id": cid, "caption": caption, "supports_streaming": "true", "disable_notification": "true"},
                files={"video": vf},
                timeout=120,
            )
        data = r.json() if r.status_code == 200 else {}
        if not data.get("ok"):
            print(f"❌ فشل رفع الشريحة ({clean_tag}): {r.text[:160]}", flush=True)
            return None

        msg = data["result"]
        vid_obj = msg.get("video") or msg.get("document") or {}
        file_id = vid_obj.get("file_id")
        msg_id = msg.get("message_id", 0)
        vid_dur = float(vid_obj.get("duration") or duration or _get_media_dur(vp, 8.0))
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
                origin=eff_origin,
                stock_id=stock_id,
                audio_profile=audio_profile,
                md5=md5,
                vhash=vhash,
                keywords_ar=keywords_ar,
                prompt_en=prompt_en,
                replace=replace,
            )
            save_bank_state(state)

        print(f"   ☁️ [Bank Upload] #{clean_tag} [{eff_origin}] -> محفوظ ({vid_dur:.1f}ث)", flush=True)
        return {"tag": clean_tag, "file_id": file_id, "msg_id": msg_id, "duration": vid_dur, "source": source, "origin": eff_origin}
    except Exception as e:
        print(f"⚠️ خطأ أثناء رفع {clean_tag} لتلجرام: {str(e)[:100]}", flush=True)
        return None


def merge_uploaded_records(records: list[dict]) -> int:
    if not records:
        return 0
    state = load_bank_state()
    added = 0
    for rec in records:
        tag = rec.get("tag")
        fid = rec.get("file_id")
        if tag and fid:
            before = len(state.get("clips", {}).get(tag, []))
            register_clip_entry(
                state,
                tag=tag,
                file_id=fid,
                msg_id=rec.get("msg_id", 0),
                duration=rec.get("duration", 8.0),
                source=rec.get("source", "ai"),
                origin=rec.get("origin", ""),
                stock_id=rec.get("stock_id", ""),
                audio_profile=rec.get("audio_profile", "none"),
                md5=rec.get("md5", ""),
                vhash=rec.get("vhash", ""),
                keywords_ar=rec.get("keywords_ar", ""),
                prompt_en=rec.get("prompt_en", ""),
            )
            if len(state.get("clips", {}).get(tag, [])) > before:
                added += 1
    if added > 0:
        save_bank_state(state)
    return added


def download_file_id(file_id: str, out_path: Path) -> bool:
    tok = _get_bot_token()
    if not tok or not file_id:
        return False
    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getFile",
            params={"file_id": file_id},
            timeout=20,
        )
        if r.status_code != 200 or not r.json().get("ok"):
            return False
        fpath = (r.json().get("result") or {}).get("file_path")
        if not fpath:
            return False

        dl = requests.get(f"https://api.telegram.org/file/bot{tok}/{fpath}", timeout=60, stream=True)
        if dl.status_code != 200:
            return False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "wb") as f:
            for chunk in dl.iter_content(32768):
                f.write(chunk)
        return out_path.exists() and out_path.stat().st_size > 10
    except Exception as e:
        print(f"⚠️ تعذر تنزيل الملف من تلجرام: {str(e)[:80]}", flush=True)
        return False


def sync_pinned_index_from_telegram() -> int:
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0
    state = load_bank_state()
    ignored = set(state.get("ignored_pinned_fids") or [])
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getChat", params={"chat_id": bank_cid}, timeout=20)
        if r.status_code != 200 or not r.json().get("ok"):
            return 0
        pinned = (r.json().get("result") or {}).get("pinned_message") or {}
        doc = pinned.get("document") or {}
        fid = doc.get("file_id") or ""
        fuid = doc.get("file_unique_id") or ""
        fname = (doc.get("file_name") or "").lower()
        if not fid or "bank_index" not in fname:
            return 0
        if fid in ignored or (fuid and fuid in ignored):
            return 0

        tmp_dir = Path(tempfile.mkdtemp(prefix="tg_idx_"))
        try:
            idx_path = tmp_dir / "bank_index.json"
            if not download_file_id(fid, idx_path):
                return 0
            data = json.loads(idx_path.read_text(encoding="utf-8"))
            recs = data if isinstance(data, list) else data.get("records", [])
            return merge_uploaded_records(recs)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        print(f"⚠️ فشل قراءة الفهرس المثبّت: {str(e)[:80]}", flush=True)
        return 0


def sync_from_bot_updates(prune_deleted: bool = False, auto_tagger=None) -> int:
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
            updates = r.json().get("result", [])
            for upd in updates:
                uid = int(upd.get("update_id", 0))
                if uid > state.get("last_update_id", 0):
                    state["last_update_id"] = uid
                msg = upd.get("channel_post") or upd.get("message") or {}
                chat_id = str((msg.get("chat") or {}).get("id", ""))
                chat_user = "@" + str((msg.get("chat") or {}).get("username") or "").lstrip("@")
                if bank_cid and bank_cid not in (chat_id, chat_user):
                    continue
                vid_obj = msg.get("video") or msg.get("document")
                if not vid_obj:
                    continue
                mime = str(vid_obj.get("mime_type") or "")
                if msg.get("document") and "video" not in mime:
                    continue
                fid = vid_obj.get("file_id")
                if not fid:
                    continue
                cap = msg.get("caption") or ""
                tags = re.findall(r"#([a-zA-Z0-9_]+)", cap)
                kw_ar = ""
                pr_en = ""
                ap = "none"

                if not tags and callable(auto_tagger):
                    tmp_dir = Path(tempfile.mkdtemp(prefix="tg_auto_"))
                    try:
                        vp = tmp_dir / "manual.mp4"
                        if download_file_id(fid, vp):
                            meta = auto_tagger(vp, cap) or {}
                            if meta.get("tag"):
                                tags = [re.sub(r"[^a-zA-Z0-9_]", "_", str(meta["tag"]).lower()).strip("_")]
                                kw_ar = str(meta.get("keywords_ar") or "")
                                pr_en = str(meta.get("prompt_en") or "")
                                ap = str(meta.get("audio_profile") or "none")
                    except Exception:
                        pass
                    finally:
                        shutil.rmtree(tmp_dir, ignore_errors=True)

                if not tags:
                    tags = [f"islamic_manual_{msg.get('message_id', uid)}"]

                for tg in tags:
                    before = len(state.get("clips", {}).get(tg, []))
                    register_clip_entry(
                        state,
                        tag=tg,
                        file_id=fid,
                        msg_id=msg.get("message_id", 0),
                        duration=float(vid_obj.get("duration") or 8.0),
                        source="telegram_sync",
                        origin="manual",
                        audio_profile=ap,
                        keywords_ar=kw_ar or cap[:160],
                        prompt_en=pr_en,
                    )
                    if len(state.get("clips", {}).get(tg, [])) > before:
                        added += 1
        save_bank_state(state)
    except Exception as e:
        print(f"⚠️ فشل مزامنة تحديثات تلجرام: {str(e)[:80]}", flush=True)
    return added


def fetch_clip_by_tag(
    tag: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> Path | None:
    state = load_bank_state()
    entries = state.get("clips", {}).get(tag)
    if isinstance(entries, dict):
        entries = [entries]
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
        fid_hash = hashlib.sha1(fid.encode("utf-8")).hexdigest()[:12]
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


def compose_world_with_fx(
    world_mp4: str | Path,
    out_mp4: str | Path,
    target_dur: float,
    fx_mp4: str | Path | None = None,
    fx_opacity: float = 0.72,
    w: int = VIDEO_W,
    h: int = VIDEO_H,
    fps: int = FPS,
) -> bool:
    wp = Path(world_mp4)
    op = Path(out_mp4)
    if not wp.exists():
        return False

    try:
        w_dur = _get_media_dur(wp, 8.0)
        if w_dur >= target_dur - 0.10:
            bg_expr = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
        else:
            pts_f = min(1.65, target_dur / max(1.0, w_dur))
            bg_expr = f"[0:v]setpts={pts_f:.4f}*PTS,framerate=fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=gbrp[bg]"

        cfr = _ffmpeg_cfr_args()
        if fx_mp4 and Path(fx_mp4).exists():
            fx_dur = _get_media_dur(Path(fx_mp4), 8.0)
            pts_fx = 1.0 if fx_dur >= target_dur - 0.10 else min(1.65, target_dur / max(1.0, fx_dur))
            fx_expr = (
                f"[1:v]setpts={pts_fx:.4f}*PTS,framerate=fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format=gbrp,"
                f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fx]"
            )
            fc = f"{bg_expr};{fx_expr};[bg][fx]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(wp), "-i", str(fx_mp4),
                "-filter_complex", fc, "-map", "[v]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", *cfr, "-an", str(op),
            ]
        else:
            fc = f"{bg_expr};[bg]format=yuv420p,setsar=1[v]"
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(wp),
                "-filter_complex", fc, "-map", "[v]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", *cfr, "-an", str(op),
            ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return op.exists() and op.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ فشل دمج الخلفية مع المؤثرات: {str(e)[:80]}", flush=True)
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "reset":
        reset_bank_completely()
        print("🧹 تم تصفير بنك تلجرام وتجاهل أي فهرس قديم عالق.", flush=True)
    elif cmd == "sync":
        added = sync_from_bot_updates()
        st = load_bank_state()
        print(f"🔄 تمت المزامنة: +{added} شريحة جديدة | إجمالي الوسوم المخزنة: {len(st.get('clips', {}))}", flush=True)
    else:
        st = load_bank_state()
        clips = st.get("clips", {})
        total_files = sum(len(v) if isinstance(v, list) else 1 for v in clips.values())
        print(f"📊 حالة بنك تلجرام: {len(clips)} وسم جاهز | {total_files} شريحة مخزنة", flush=True)
        for tg, vals in sorted(clips.items()):
            cnt = len(vals) if isinstance(vals, list) else 1
            print(f"   • #{tg}: {cnt} نسخة", flush=True)


if __name__ == "__main__":
    main()
