#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py (v2.1)
=====================================
مدير مصنع شرائح فيديو القصص على Kaggle GPU:
- يفحص كل الجلسات المفتوحة على الحساب (kaggle kernels list --mine --csv) ورصيد الـ GPU لكشف أي تعارض فوراً.
- يحافظ على دور الجلسة في الطابور ولا يحذفها إلا بعد تجاوز MAX_QUEUE_MIN (افتراضياً 360 دقيقة = 6 ساعات).
- يسحب النتائج فور انتهاء الجلسة ويدمجها مع فهرس تلجرام.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bank_manifest
import telegram_bank

DISPATCH_FILE = _REPO_ROOT / "state" / "kaggle_dispatch.json"

BATCH_SIZE = max(1, min(6, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "2") or "2")))
BATCH_MODE = (os.getenv("KAGGLE_BATCH_MODE", "auto") or "auto").strip().lower()
ACCELERATOR = (os.getenv("KAGGLE_ACCELERATOR", "NvidiaTeslaT4") or "NvidiaTeslaT4").strip()
FORCE_RESET = os.getenv("KAGGLE_FORCE_RESET", "0") == "1"
WAIT_FOR_COMPLETION = os.getenv("KAGGLE_WAIT", "1") == "1"
POLL_INTERVAL_SEC = 30
MAX_WAIT_SEC = int(os.getenv("KAGGLE_BANK_MAX_WAIT_SEC", "2400"))
MAX_QUEUE_SEC = int(os.getenv("KAGGLE_MAX_QUEUE_MIN", "360")) * 60
KERNEL_TIMEOUT_SEC = int(os.getenv("KAGGLE_KERNEL_TIMEOUT_SEC", "5400"))
KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-worker").strip().lower()


def _send_tg_report(text: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    rep_cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    print(f"📣 {text}", flush=True)
    if not bot_tok or not rep_cid:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendMessage",
            json={"chat_id": rep_cid, "text": text[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _load_dispatch() -> dict:
    if DISPATCH_FILE.exists():
        try:
            d = json.loads(DISPATCH_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def _save_dispatch(data: dict):
    DISPATCH_FILE.parent.mkdir(parents=True, exist_ok=True)
    DISPATCH_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _setup_kaggle_auth() -> str:
    username = os.getenv("KAGGLE_USERNAME", "").strip()
    key = os.getenv("KAGGLE_KEY", "").strip()
    api_token = os.getenv("KAGGLE_API_TOKEN", "").strip()

    if not username:
        raise RuntimeError("❌ يجب إضافة KAGGLE_USERNAME في GitHub Secrets.")

    k_dir = Path.home() / ".kaggle"
    k_dir.mkdir(parents=True, exist_ok=True)

    if api_token.startswith("KGAT_"):
        os.environ["KAGGLE_API_TOKEN"] = api_token
        os.environ["KAGGLE_USERNAME"] = username
        tok_file = k_dir / "access_token"
        tok_file.write_text(api_token, encoding="utf-8")
        os.chmod(tok_file, 0o600)
        return username

    if (not key) and api_token:
        if api_token.startswith("{"):
            try:
                key = json.loads(api_token).get("key", "").strip()
            except Exception:
                pass
        elif ":" in api_token:
            _, k = api_token.split(":", 1)
            key = k.strip()

    if not key:
        raise RuntimeError("❌ يجب إضافة KAGGLE_API_TOKEN (الذي يبدأ بـ KGAT_) أو KAGGLE_KEY في GitHub Secrets.")

    os.environ["KAGGLE_USERNAME"] = username
    os.environ["KAGGLE_KEY"] = key
    k_json = k_dir / "kaggle.json"
    k_json.write_text(json.dumps({"username": username, "key": key}), encoding="utf-8")
    os.chmod(k_json, 0o600)
    return username


def _ensure_kaggle_cli():
    print("📦 التأكد من أداة kaggle CLI...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "kaggle", "six"], check=True, timeout=120)


def _get_kernel_status(kernel_ref: str) -> tuple[str, str]:
    st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
    out_txt = (st_res.stdout or st_res.stderr or "").strip()
    low = out_txt.lower()
    if "running" in low:
        return "running", out_txt
    if "queued" in low:
        return "queued", out_txt
    if "complete" in low:
        return "complete", out_txt
    if "error" in low or "cancel" in low:
        return "error", out_txt
    if any(k in low for k in ("404", "not found", "kernels.get", "was denied", "403")):
        return "none", out_txt
    return "unknown", out_txt


def _preflight_account_probe(own_ref: str) -> tuple[list[str], str]:
    """يفحص كل النوتبوكات النشطة على الحساب ورصيد GPU لكشف أي نوتبوك آخر يحجز الكرت."""
    busy_others: list[str] = []
    quota_txt = ""
    try:
        qr = subprocess.run(["kaggle", "quota"], capture_output=True, text=True, timeout=30)
        quota_txt = (qr.stdout or qr.stderr or "").strip()
        if quota_txt:
            print(f"💳 رصيد Kaggle:\n{quota_txt}", flush=True)
    except Exception:
        pass

    try:
        lr = subprocess.run(
            ["kaggle", "kernels", "list", "--mine", "--csv", "--sort-by", "dateRun", "--page-size", "10"],
            capture_output=True, text=True, timeout=45,
        )
        reader = csv.DictReader(io.StringIO(lr.stdout or ""))
        for row in reader:
            ref = (row.get("ref") or "").strip()
            if not ref or "/" not in ref or ref.lower() == own_ref.lower():
                continue
            k_kind, k_raw = _get_kernel_status(ref)
            if k_kind in ("running", "queued"):
                busy_others.append(f"{ref} ({k_kind.upper()})")
                print(f"⚠️ نوتبوك منافس على نفس الحساب: {k_raw}", flush=True)
    except Exception:
        pass

    return busy_others, quota_txt


def _delete_kernel_and_cool(kernel_ref: str, reason: str):
    _send_tg_report(f"🧹 [معالج Kaggle] {reason}\nجاري حذف الجلسة {kernel_ref} والانتظار 60 ثانية لتحرير الكرت...")
    res = subprocess.run(["kaggle", "kernels", "delete", "-y", kernel_ref], capture_output=True, text=True, timeout=60)
    print((res.stdout or res.stderr or "").strip(), flush=True)
    time.sleep(60)


def _pull_previous_output(kernel_ref: str, status_kind: str, raw_status: str):
    tmp_out = Path(tempfile.mkdtemp(prefix="kg_prev_"))
    try:
        subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(tmp_out)], capture_output=True, text=True, timeout=180)
        rec_file = tmp_out / "kaggle_uploaded.json"
        if rec_file.exists():
            recs = json.loads(rec_file.read_text(encoding="utf-8"))
            added = telegram_bank.merge_uploaded_records(recs)
            if added:
                _send_tg_report(f"📥 [مزامنة Kaggle] تم استلام +{added} شريحة جديدة إلى فهرس المستودع.")

        if status_kind == "error":
            log_files = list(tmp_out.glob("*.log"))
            tail = ""
            if log_files:
                tail = log_files[0].read_text(encoding="utf-8", errors="ignore")[-1400:]
            _send_tg_report(
                f"⚠️ [تقرير Kaggle] الدفعة السابقة انتهت بحالة: {raw_status}\n"
                f"آخر سطور السجل:\n{tail or '(لم يتوفر ملف سجل)'}"
            )
    except Exception as e:
        print(f"⚠️ تعذر قراءة مخرجات Kaggle السابقة: {e}", flush=True)
    finally:
        shutil.rmtree(tmp_out, ignore_errors=True)


def _handle_existing_kernel(kernel_ref: str, dispatch: dict) -> str:
    kind, raw = _get_kernel_status(kernel_ref)
    print(f"🔎 حالة Kaggle الحالية: {raw}", flush=True)
    now = time.time()

    if FORCE_RESET and kind in ("queued", "running", "error", "unknown"):
        _delete_kernel_and_cool(kernel_ref, "تم تفعيل force_reset يدوياً.")
        dispatch.clear()
        _save_dispatch(dispatch)
        return "idle"

    if kind in ("complete", "error"):
        _pull_previous_output(kernel_ref, kind, raw)
        dispatch["last_status"] = kind
        dispatch["queued_since"] = 0
        _save_dispatch(dispatch)
        return "idle"

    if kind == "queued":
        q_since = float(dispatch.get("queued_since") or now)
        if not dispatch.get("queued_since"):
            dispatch["queued_since"] = q_since
            dispatch["last_status"] = "queued"
            _save_dispatch(dispatch)
        waited_min = (now - q_since) / 60.0
        if (now - q_since) >= MAX_QUEUE_SEC:
            _delete_kernel_and_cool(kernel_ref, f"الجلسة عالقة في QUEUED منذ {waited_min:.0f} دقيقة (> {MAX_QUEUE_SEC//60} د).")
            dispatch.clear()
            _save_dispatch(dispatch)
            return "idle"
        return "queued"

    if kind == "running":
        dispatch["last_status"] = "running"
        dispatch["queued_since"] = 0
        _save_dispatch(dispatch)
        return "running"

    return "idle"


def _pick_batch(manifest: dict, bank_state: dict, limit: int, mode: str) -> list[dict]:
    existing = bank_state.get("clips", {})
    all_pending = [it for it in manifest.get("items", []) if it.get("tag") not in existing]
    if not all_pending:
        return []

    if mode == "overlay":
        items = [it for it in all_pending if it.get("kind") == "overlay"]
    else:
        items = [
            it for it in all_pending
            if it.get("kind") == "world" and it.get("scope") in ("islamic", "shared")
        ]
        if not items:
            items = [it for it in all_pending if it.get("kind") in ("world", "story_elem")]

    wrath_kws = ("wrath", "hellfire", "hell", "fire", "flame", "punish", "storm", "thunder", "flood", "earthquake", "volcano", "tsunami", "غضب", "نار", "جهنم", "عذاب", "طوفان", "زلزال", "صاعقة")
    miracle_kws = ("miracle", "sea", "split", "light", "divine", "moon", "spring", "bush", "ark", "whale", "camel", "معجزة", "نور", "بحر", "انشقاق", "قمر", "زمزم", "سفينة", "ناقة")

    def _matches(it: dict, kws: tuple[str, ...]) -> bool:
        blob = f"{it.get('tag','')} {it.get('prompt_en','')} {it.get('keywords_ar','')}".lower()
        return any(k in blob for k in kws)

    if mode == "wrath":
        f = [it for it in items if _matches(it, wrath_kws)]
        if f:
            items = f
    elif mode == "miracles":
        f = [it for it in items if _matches(it, miracle_kws)]
        if f:
            items = f
    elif mode == "worlds":
        f = [it for it in items if it.get("scope") == "shared"]
        if f:
            items = f

    def _priority(it: dict) -> tuple[int, int]:
        sc = it.get("scope", "shared")
        tg = it.get("tag", "")
        if sc == "islamic" and _matches(it, miracle_kws):
            return (0, 0)
        if sc == "islamic" and _matches(it, wrath_kws):
            return (1, 0)
        if sc == "islamic":
            return (2, 0)
        if sc == "shared" and tg.startswith("world_"):
            return (3, 0)
        return (4, 0)

    items.sort(key=_priority)
    return items[:limit]


def _build_kernel_dir(work: Path, username: str, batch: list[dict]) -> Path:
    kdir = work / "kernel"
    kdir.mkdir(parents=True, exist_ok=True)

    worker_src = _REPO_ROOT / "scripts" / "kaggle_bank_worker.py"
    code = worker_src.read_text(encoding="utf-8")

    runtime_payload = {
        "tasks": batch,
        "TELEGRAM_BOT_TOKEN": (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(),
        "TELEGRAM_BANK_CHAT_ID": (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip(),
        "TELEGRAM_REPORT_CHAT_ID": (os.getenv("TELEGRAM_REPORT_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip(),
        "TELEGRAM_CHAT_ID": os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        "HF_TOKEN": os.getenv("HF_TOKEN", "").strip(),
    }
    b64 = base64.b64encode(json.dumps(runtime_payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
    code = code.replace('EMBEDDED_RUNTIME_B64 = ""', f'EMBEDDED_RUNTIME_B64 = "{b64}"', 1)
    (kdir / "kaggle_bank_worker.py").write_text(code, encoding="utf-8")

    meta = {
        "id": f"{username}/{KERNEL_SLUG}",
        "title": "Malak Factory Bank Worker",
        "code_file": "kaggle_bank_worker.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": True,
        "machine_shape": ACCELERATOR,
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return kdir


def _poll_until_done(kernel_ref: str, dispatch: dict, start_ts: float, busy_others: list[str]):
    while (time.time() - start_ts) < MAX_WAIT_SEC:
        time.sleep(POLL_INTERVAL_SEC)
        kind, raw = _get_kernel_status(kernel_ref)
        print(f"⏱ [{int((time.time()-start_ts)/60)}م] الحالة: {raw}", flush=True)

        if kind in ("complete", "error"):
            _pull_previous_output(kernel_ref, kind, raw)
            telegram_bank.sync_from_bot_updates()
            dispatch["last_status"] = kind
            dispatch["queued_since"] = 0
            _save_dispatch(dispatch)
            return

        if kind == "running" and dispatch.get("last_status") != "running":
            dispatch["last_status"] = "running"
            dispatch["queued_since"] = 0
            _save_dispatch(dispatch)

    kind, raw = _get_kernel_status(kernel_ref)
    if kind == "queued":
        q_since = float(dispatch.get("queued_since") or start_ts)
        waited_min = (time.time() - q_since) / 60.0
        extra = f"\n⚠️ ملاحظة: يوجد نوتبوك آخر مشغول على حسابك: {', '.join(busy_others)}" if busy_others else ""
        _send_tg_report(
            f"⏳ [Kaggle] الدفعة ما زالت في الطابور ({waited_min:.0f} دقيقة) — تم الإبقاء عليها لحفظ دورها حتى تبدأ وتكتمل تلقائياً.{extra}"
        )


def main():
    print("🚀 trigger_kaggle_bank v2.1 (Queue-Preserving + Account Probe)", flush=True)
    start_ts = time.time()
    username = _setup_kaggle_auth()
    _ensure_kaggle_cli()
    kernel_ref = f"{username}/{KERNEL_SLUG}"
    dispatch = _load_dispatch()

    sync_added = telegram_bank.sync_from_bot_updates()
    if sync_added:
        _send_tg_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة جديدة من الفهرس المثبّت.")

    busy_others, quota_txt = _preflight_account_probe(kernel_ref)
    kaggle_state = _handle_existing_kernel(kernel_ref, dispatch)
    manifest = bank_manifest.build_manifest()
    bank_state = telegram_bank.load_bank_state()

    if kaggle_state in ("running", "queued"):
        q_min = int((time.time() - float(dispatch.get("queued_since") or time.time())) / 60)
        extra = f"\n⚠️ نوتبوك منافس على نفس الحساب: {', '.join(busy_others)}" if busy_others else ""
        _send_tg_report(
            f"⏳ [Kaggle] الجلسة الحالية في حالة {kaggle_state.upper()} (منذ {q_min} د)؛ نتابعها ولا ندفع جلسة جديدة حتى لا يضيع الدور.{extra}"
        )
        if WAIT_FOR_COMPLETION:
            _poll_until_done(kernel_ref, dispatch, start_ts, busy_others)
        return

    if busy_others:
        _send_tg_report(
            f"⚠️ [تعارض حساب Kaggle] هناك جلسة أخرى شغالة أو معلقة على حساب {username}:\n"
            f"{', '.join(busy_others)}\n"
            f"سيتم دفع الدفعة، لكن قد تتأخر حتى تنتهي تلك الجلسة."
        )

    batch = _pick_batch(manifest, bank_state, BATCH_SIZE, BATCH_MODE)
    if not batch:
        _send_tg_report("🎉 [البنك] كل شرائح فيديو القصص مخزنة وجاهزة في بنك تلجرام!")
        return

    tags_str = " ، ".join(f"#{it['tag']}" for it in batch)
    work = Path(tempfile.mkdtemp(prefix="kg_bank_"))
    try:
        kdir = _build_kernel_dir(work, username, batch)
        push_cmd = [
            "kaggle", "kernels", "push", "-p", str(kdir),
            "-t", str(KERNEL_TIMEOUT_SEC),
            "--accelerator", ACCELERATOR,
        ]
        push_res = subprocess.run(push_cmd, capture_output=True, text=True, timeout=120)
        if push_res.returncode != 0 and ("timeout" in (push_res.stderr or "").lower() or "-t" in (push_res.stderr or "").lower()):
            push_res = subprocess.run(
                ["kaggle", "kernels", "push", "-p", str(kdir), "--accelerator", ACCELERATOR],
                capture_output=True, text=True, timeout=120,
            )

        print(push_res.stdout.strip(), flush=True)
        if push_res.returncode != 0:
            err_msg = (push_res.stderr or push_res.stdout or "")[:600]
            _send_tg_report(f"❌ [GitHub -> Kaggle] فشل دفع الدفعة:\n{err_msg}")
            raise RuntimeError(f"❌ فشل دفع مهمة Kaggle:\n{err_msg}")

        time.sleep(20)
        kind, raw = _get_kernel_status(kernel_ref)
        dispatch.update({
            "kernel_ref": kernel_ref,
            "pushed_at": time.time(),
            "queued_since": time.time() if kind == "queued" else 0,
            "last_status": kind,
            "batch_mode": BATCH_MODE,
            "accelerator": ACCELERATOR,
            "batch_tags": [it["tag"] for it in batch],
        })
        _save_dispatch(dispatch)

        q_line = f"\n💳 {quota_txt.splitlines()[-1]}" if quota_txt else ""
        _send_tg_report(
            f"📤 [GitHub -> Kaggle] تم دفع دفعة فيديو قصص ({len(batch)} شرائح | {ACCELERATOR}):\n{tags_str}\n"
            f"📌 الحالة الآن: {raw}\n"
            f"📊 الرصيد المخزّن حالياً: {len(bank_state.get('clips', {}))}/{manifest.get('total_clips', 0)}{q_line}"
        )

        if WAIT_FOR_COMPLETION:
            _poll_until_done(kernel_ref, dispatch, start_ts, busy_others)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
