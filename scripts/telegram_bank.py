#!/usr/bin/env python3
"""
scripts/telegram_bank.py
========================
مدير «بنك الشرائح الموحّد» على تلجرام لجميع المشاريع:
- قصص الأطفال (kids)
- قصص الأنبياء والقرآن والكوارث والجنة والنار (islamic)
- أسماء الله الحسنى والنبي محمد ﷺ بالخط القرآني المذهّب (islamic)
- الحديث والفقه ويوميات عدول والخلفيات السحرية (shared)

المزايا المحدّثة:
1) يقرأ الفهرس المثبّت (Pinned bank_index.json) في قناة تلجرام عبر getChat لضمان عدم ضياع أي file_id.
2) يلتقط أي شرائح مرفوعة يدوياً عبر getUpdates.
3) يستبدل النسخ القديمة المشوّهة بالنسخة الجديدة تلقائياً (replace=True) عند إعادة التوليد.
4) يحافظ على الصوت المتزامن للشريحة داخل compose_world_with_fx عند الدمج مع المؤثرات.
5) كاش ثابت عبر md5 بدل hash() العشوائي بين التشغيلات.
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


def _normalize_ar(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي")
    return text.lower().strip()


def _get_media_dur(path: Path, fallback: float = 5.0) -> float:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path),
            ],
            capture_output=True, text=True, timeout=15,
        )
        v = float(r.stdout.strip() or 0)
        return v if v > 0 else fallback
    except Exception:
        return fallback


def _has_audio_stream(path: Path) -> bool:
    try:
        r = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "a",
                "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path),
            ],
            capture_output=True, text=True, timeout=15,
        )
        return "audio" in (r.stdout or "").lower()
    except Exception:
        return False


def load_bank_state() -> dict:
    if BANK_STATE_FILE.exists():
        try:
            data = json.loads(BANK_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("clips", {})
                data.setdefault("last_update_id", 0)
                return data
        except Exception:
            pass
    return {"clips": {}, "last_update_id": 0}


def save_bank_state(state: dict):
    BANK_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    BANK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_bank_state():
    """تصفير فهرس البنك المحلي تماماً للبدء النظيف بعد حذف الشرائح القديمة."""
    save_bank_state({"clips": {}, "last_update_id": 0})
    print("🧹 تم تصفير state/telegram_bank.json بالكامل.", flush=True)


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


def register_clip_entry(
    state: dict,
    tag: str,
    file_id: str,
    msg_id: int = 0,
    duration: float = 5.0,
    source: str = "api_bank",
    replace: bool = False,
):
    clips = state.setdefault("clips", {})
    new_entry = {
        "file_id": file_id,
        "msg_id": int(msg_id or 0),
        "duration": round(float(duration or 5.0), 2),
        "source": source,
    }
    if replace:
        clips[tag] = [new_entry]
        return

    entries = clips.setdefault(tag, [])
    if isinstance(entries, dict):
        entries = [entries]
        clips[tag] = entries
    if any(e.get("file_id") == file_id for e in entries):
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
    replace: bool = True,
) -> dict | None:
    tok = _get_bot_token()
    cid = _get_bank_chat_id()
    vp = Path(video_path)
    if not tok or not cid or not vp.exists() or vp.stat().st_size < 10000:
        print("⚠️ تعذر الرفع للبنك: تأكد من TELEGRAM_BOT_TOKEN و TELEGRAM_BANK_CHAT_ID وملف الفيديو.", flush=True)
        return None

    clean_tag = re.sub(r"[^a-zA-Z0-9_]", "", tag.strip())
    caption = f"#{clean_tag} | scope:{scope} | kind:{kind} | src:{source}"

    try:
        with open(vp, "rb") as vf:
            r = requests.post(
                f"https://api.telegram.org/bot{tok}/sendVideo",
                data={"chat_id": cid, "caption": caption, "supports_streaming": "true"},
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
            )
            save_bank_state(state)

        print(f"   ☁️ [Bank Upload] #{clean_tag} -> file_id محفوظ ({vid_dur:.1f}ث)", flush=True)
        return {"tag": clean_tag, "file_id": file_id, "msg_id": msg_id, "duration": vid_dur, "source": source}
    except Exception as e:
        print(f"⚠️ خطأ أثناء رفع {clean_tag} لتلجرام: {str(e)[:100]}", flush=True)
        return None


def merge_uploaded_records(records: list[dict], replace_older: bool = False) -> int:
    if not records:
        return 0
    state = load_bank_state()
    added = 0
    for rec in records:
        tag = rec.get("tag")
        fid = rec.get("file_id")
        if tag and fid:
            existing_entries = state.get("clips", {}).get(tag, [])
            already_has = any(e.get("file_id") == fid for e in (existing_entries if isinstance(existing_entries, list) else [existing_entries]))
            register_clip_entry(
                state,
                tag=tag,
                file_id=fid,
                msg_id=rec.get("msg_id", 0),
                duration=rec.get("duration", 5.0),
                source=rec.get("source", "api_bank"),
                replace=replace_older,
            )
            if not already_has:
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
    """يقرأ الرسالة المثبّتة (bank_index.json) في قناة البنك لالتقاط الشرائح."""
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok or not bank_cid:
        return 0

    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getChat",
            params={"chat_id": bank_cid},
            timeout=20,
        )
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
            return merge_uploaded_records(recs)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        print(f"⚠️ فشل قراءة الفهرس المثبّت: {str(e)[:80]}", flush=True)
        return 0


def sync_from_bot_updates() -> int:
    """يزامن الرسالة المثبّتة + أي شرائح مرسلة يدوياً عبر getUpdates."""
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
        if r.status_code != 200 or not r.json().get("ok"):
            return added
        updates = r.json().get("result", [])
        for upd in updates:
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
            cap = msg.get("caption") or ""
            tags = re.findall(r"#([a-zA-Z0-9_]+)", cap)
            if fid and tags:
                for tg in tags:
                    entries = state.get("clips", {}).get(tg, [])
                    already = any(e.get("file_id") == fid for e in (entries if isinstance(entries, list) else [entries]))
                    register_clip_entry(
                        state,
                        tag=tg,
                        file_id=fid,
                        msg_id=msg.get("message_id", 0),
                        duration=float(vid_obj.get("duration") or 5.0),
                        source="telegram_sync",
                        replace=True,
                    )
                    if not already:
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
            fallback_prefixes = tag_prefixes or (("asma_", "nabawi_") if "islamic" in allowed_scopes else ("world_",))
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
    prefixes: tuple[str, ...] | None = None
    if category == "asma":
        prefixes = ("asma_",)
    elif category == "nabawi":
        prefixes = ("nabawi_",)
    return fetch_by_keywords(
        text_ar=text_ar,
        out_path=out_path,
        allowed_scopes=("islamic", "shared"),
        allowed_kinds=("world",),
        used_file_ids=used_file_ids,
        cache_dir=cache_dir,
        tag_prefixes=prefixes,
    )


def fetch_miracle_world(
    text_ar: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> tuple[str | None, Path | None]:
    return fetch_by_keywords(
        text_ar=text_ar,
        out_path=out_path,
        allowed_scopes=("shared",),
        allowed_kinds=("world",),
        used_file_ids=used_file_ids,
        cache_dir=cache_dir,
        tag_prefixes=("world_miracle_",),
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
    """
    يدمج فيديو خلفية مع طبقة المؤثرات (فراشات / نور ذهبي / يراعات) بوضع screen blend،
    ويحافظ تلقائياً على الصوت المتزامن للشريحة (إن وُجد) بتمديد/تلاشي ناعم دون أي طقطقة.
    """
    wp = Path(world_mp4)
    op = Path(out_mp4)
    if not wp.exists():
        return False

    try:
        w_dur = _get_media_dur(wp, 5.0)
        has_aud = keep_audio and _has_audio_stream(wp)
        fade_out_st = max(0.0, target_dur - 0.25)

        if w_dur >= target_dur - 0.10:
            bg_expr = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = (
                f"[0:a]atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )
        elif target_dur <= w_dur * 1.35:
            pts_f = target_dur / w_dur
            tempo_f = max(0.5, min(2.0, 1.0 / pts_f))
            bg_expr = f"[0:v]setpts={pts_f:.4f}*PTS,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[bg]"
            aud_expr = (
                f"[0:a]atempo={tempo_f:.4f},atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )
        else:
            bg_expr = (
                f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp[fwd];"
                f"[fwd]split[a][b];[b]reverse[rev];[a][rev]concat=n=2:v=1:a=0[pp];"
                f"[pp]loop=loop=-1:size=32767:start=0[bg]"
            )
            aud_expr = (
                f"[0:a]aloop=loop=-1:size=2000000000,atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.10,afade=t=out:st={fade_out_st:.3f}:d=0.25[a]"
            )

        if fx_mp4 and Path(fx_mp4).exists():
            fx_dur = _get_media_dur(Path(fx_mp4), 5.0)
            if fx_dur >= target_dur - 0.10:
                fx_expr = (
                    f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,"
                    f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fx]"
                )
            else:
                fx_expr = (
                    f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,"
                    f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fxf];"
                    f"[fxf]split[fa][fb];[fb]reverse[fxr];[fa][fxr]concat=n=2:v=1:a=0[fxp];"
                    f"[fxp]loop=loop=-1:size=32767:start=0[fx]"
                )
            fc = f"{bg_expr};{fx_expr};[bg][fx]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp), "-i", str(fx_mp4)]
        else:
            fc = f"{bg_expr};[bg]format=yuv420p,setsar=1[v]"
            inputs = ["-i", str(wp)]

        if has_aud:
            fc = f"{fc};{aud_expr}"
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr",
                "-c:a", "aac", "-b:a", "160k", "-ar", "44100", str(op),
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", fc, "-map", "[v]", "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an", str(op),
            ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return op.exists() and op.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ فشل دمج الخلفية مع المؤثرات: {str(e)[:80]}", flush=True)
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "reset":
        reset_bank_state()
    elif cmd == "sync":
        added = sync_from_bot_updates()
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
        print(f"📊 حالة بنك تلجرام: {len(clips)} وسم جاهز | {total_files} شريحة مخزنة", flush=True)
        for tg, vals in sorted(clips.items()):
            cnt = len(vals) if isinstance(vals, list) else 1
            print(f"   • #{tg}: {cnt} نسخة", flush=True)


if __name__ == "__main__":
    main()
