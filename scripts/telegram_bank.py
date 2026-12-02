#!/usr/bin/env python3
"""
scripts/telegram_bank.py
========================
مدير «بنك الشرائح الموحّد» على تلجرام لجميع المشاريع:
- قصص الأطفال (kids)
- قصص الأنبياء (prophets)
- الحديث والفقه ويوميات عدول (shared: خلفيات + مؤثرات فقط بدون شخصيات)

المهام الرئيسية:
1) upload_clip_to_bank: رفع فيديو من Kaggle أو GitHub إلى قناة البنك وحفظ file_id.
2) sync_from_bot_updates: قراءة أي مقاطع مرسلة يدوياً لقناة البنك وفهرستها تلقائياً عبر الوسم #tag.
3) fetch_clip_by_tag / fetch_by_keywords: جلب الشريحة المطلوبة لأي مشروع في أقل من ثانية.
4) compose_world_with_fx: دمج طبقة المؤثرات ذات الخلفية السوداء (فراشات زجاجية/غبار طلع/يراعات)
   فوق أي فيديو خلفية عبر فلتر screen blend بدقة 720×1280 @ 24fps بدون تقطيع.
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys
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


def _load_manifest_items() -> list[dict]:
    if MANIFEST_FILE.exists():
        try:
            return json.loads(MANIFEST_FILE.read_text(encoding="utf-8")).get("items", [])
        except Exception:
            pass
    return []


def register_clip_entry(state: dict, tag: str, file_id: str, msg_id: int = 0, duration: float = 5.0, source: str = "kaggle"):
    clips = state.setdefault("clips", {})
    entries = clips.setdefault(tag, [])
    if isinstance(entries, dict):
        entries = [entries]
        clips[tag] = entries
    if any(e.get("file_id") == file_id for e in entries):
        return
    entries.append({
        "file_id": file_id,
        "msg_id": int(msg_id or 0),
        "duration": round(float(duration or 5.0), 2),
        "source": source,
    })


def upload_clip_to_bank(
    video_path: str | Path,
    tag: str,
    scope: str = "shared",
    kind: str = "world",
    duration: float = 5.0,
    source: str = "kaggle",
    save_state: bool = True,
) -> dict | None:
    """يرفع شريحة فيديو لقناة البنك على تلجرام ويسجلها بالوسم #tag."""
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
                data={
                    "chat_id": cid,
                    "caption": caption,
                    "supports_streaming": "true",
                },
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
            register_clip_entry(state, clean_tag, file_id, msg_id=msg_id, duration=vid_dur, source=source)
            save_bank_state(state)

        print(f"   ☁️ [Bank Upload] #{clean_tag} -> file_id محفوظ ({vid_dur:.1f}ث)", flush=True)
        return {"tag": clean_tag, "file_id": file_id, "msg_id": msg_id, "duration": vid_dur, "source": source}
    except Exception as e:
        print(f"⚠️ خطأ أثناء رفع {clean_tag} لتلجرام: {str(e)[:100]}", flush=True)
        return None


def merge_uploaded_records(records: list[dict]) -> int:
    """يدمج قائمة مخرجات من Kaggle في state/telegram_bank.json."""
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
                duration=rec.get("duration", 5.0),
                source=rec.get("source", "kaggle"),
            )
            after = len(state.get("clips", {}).get(tag, []))
            if after > before:
                added += 1
    if added > 0:
        save_bank_state(state)
    return added


def sync_from_bot_updates() -> int:
    """
    يلتقط أي فيديوهات أُرسلت للقناة أو للبوت يدوياً (مثل فيديوهات Google Flow)
    تحتوي على وسم #tag في الوصف ويضيفها للفهرس تلقائياً.
    """
    tok = _get_bot_token()
    bank_cid = _get_bank_chat_id()
    if not tok:
        return 0

    state = load_bank_state()
    offset = int(state.get("last_update_id") or 0)
    if offset > 0:
        offset += 1

    added = 0
    try:
        r = requests.get(
            f"https://api.telegram.org/bot{tok}/getUpdates",
            params={"offset": offset, "limit": 100, "allowed_updates": json.dumps(["channel_post", "message"])},
            timeout=20,
        )
        if r.status_code != 200 or not r.json().get("ok"):
            return 0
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
                    before = len(state.get("clips", {}).get(tg, []))
                    register_clip_entry(
                        state,
                        tag=tg,
                        file_id=fid,
                        msg_id=msg.get("message_id", 0),
                        duration=float(vid_obj.get("duration") or 5.0),
                        source="telegram_sync",
                    )
                    if len(state.get("clips", {}).get(tg, [])) > before:
                        added += 1
        save_bank_state(state)
    except Exception as e:
        print(f"⚠️ فشل مزامنة تحديثات تلجرام: {str(e)[:80]}", flush=True)
    return added


def download_file_id(file_id: str, out_path: Path) -> bool:
    """يحمل ملف فيديو من تلجرام عبر file_id (حتى 20 MB، يستغرق أقل من ثانية)."""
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
        return out_path.exists() and out_path.stat().st_size > 10000
    except Exception as e:
        print(f"⚠️ تعذر تنزيل الشريحة من تلجرام: {str(e)[:80]}", flush=True)
        return False


def fetch_clip_by_tag(
    tag: str,
    out_path: str | Path,
    used_file_ids: set[str] | None = None,
    cache_dir: Path | None = None,
) -> Path | None:
    """يجلب شريحة مطابقة للوسم tag مع التبديل بين النسخ المخزنة لتجنب التكرار."""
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
        cached = cache_dir / f"bank_{abs(hash(fid)) % 1000000}.mp4"
        if cached.exists() and cached.stat().st_size > 10000:
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        if download_file_id(fid, cached):
            shutil.copy2(cached, out_p)
            used.add(fid)
            return out_p
        return None

    if download_file_id(fid, out_p):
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
) -> tuple[str | None, Path | None]:
    """
    دالة ذكية تستخدمها مشاريع (الحديث والفقه ويوميات عدول والأنبياء والأطفال):
    تطابق النص العربي مع أنسب وسم متاح في البنك ضمن النطاق المسموح وتحمله محلياً.
    مثال للحديث/عدول: allowed_scopes=("shared",), allowed_kinds=("world",) -> لا يجلب بشراً أبداً!
    """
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
    ]
    if not candidates:
        # احتياط: أي وسم متاح في البنك يبدأ بـ world_ إذا طُلب عالم مشترك
        if "shared" in allowed_scopes and "world" in allowed_kinds:
            world_tags = [t for t in available_tags if t.startswith("world_")]
            if world_tags:
                tg = random.choice(world_tags)
                p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
                return (tg, p) if p else (None, None)
        return None, None

    text_low = (text_ar or "").lower()
    scored: list[tuple[int, dict]] = []
    for it in candidates:
        kws = [k.strip().lower() for k in re.split(r"[،,]+", it.get("keywords_ar", "")) if k.strip()]
        score = sum(1 for kw in kws if kw in text_low)
        scored.append((score, it))

    max_score = max(s for s, _ in scored)
    best_pool = [it for s, it in scored if s == max_score]
    chosen_item = random.choice(best_pool)
    tg = chosen_item["tag"]
    p = fetch_clip_by_tag(tg, out_path, used_file_ids=used_file_ids, cache_dir=cache_dir)
    return (tg, p) if p else (None, None)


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
    """
    يدمج فيديو خلفية مع طبقة مؤثرات ذات خلفية سوداء (مثل الفراشات الزجاجية وغبار الطلع)
    باستخدام FFmpeg screen blend بدون أي تقطيع وبحركة ناعمة 24fps.
    """
    wp = Path(world_mp4)
    op = Path(out_mp4)
    if not wp.exists():
        return False

    try:
        base_f = (
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"fps={fps},format=gbrp"
        )
        if fx_mp4 and Path(fx_mp4).exists():
            # Ping-pong بسيط أو تكرار سلس للخلفية + دمج طبقة الفراشات/اليراعات بوضع screen
            fc = (
                f"[0:v]{base_f}[bg];"
                f"[1:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=gbrp,"
                f"colorchannelmixer=rr={fx_opacity:.2f}:gg={fx_opacity:.2f}:bb={fx_opacity:.2f}[fx];"
                f"[bg][fx]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
            )
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(wp),
                "-stream_loop", "-1", "-i", str(fx_mp4),
                "-filter_complex", fc, "-map", "[v]",
                "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an",
                str(op),
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(wp),
                "-t", f"{target_dur:.3f}",
                "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-fps_mode", "cfr", "-an",
                str(op),
            ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
        return op.exists() and op.stat().st_size > 15000
    except Exception as e:
        print(f"⚠️ فشل دمج الخلفية مع المؤثرات: {str(e)[:80]}", flush=True)
        return False


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "sync":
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
