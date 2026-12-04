#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py
==============================
يشغّل «مصنع الشرائح» أوتوماتيكياً على Kaggle GPU بذكاء ذاتي:
- يدمج كتالوج الشرائح الجديد (أسماء الله الحسنى، النبي ﷺ، والطبيعة الخارقة) مع bank_manifest.json.
- يفرض مهلة ساعة واحدة (-t 3600) على Kaggle.
- إذا بقيت أي جلسة (RUNNING أو QUEUED) لأكثر من ساعة (> 3600 ثانية):
  يسحب أي مخرجات/سجلات جزئية، يوقف/يحذف الـ Kernel تلقائياً (kaggle kernels delete --yes)
  لتحرير الـ GPU، يبلّغ تلجرام، ويدفع الدفعة الجديدة فوراً في نفس التشغيل!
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
from datetime import datetime, timezone
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bank_manifest
import telegram_bank

try:
    import bank_extra_catalog
except Exception:
    bank_extra_catalog = None

BATCH_SIZE = max(1, min(12, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "3"))))
BATCH_MODE = os.getenv("KAGGLE_BATCH_MODE", "auto").strip().lower()
FORCE_RESET_STUCK = os.getenv("KAGGLE_FORCE_RESET", "0").strip().lower() in ("1", "true", "yes")
WAIT_FOR_COMPLETION = os.getenv("KAGGLE_WAIT", "0") == "1"
POLL_INTERVAL_SEC = 30
MAX_WAIT_SEC = int(os.getenv("KAGGLE_BANK_MAX_WAIT_SEC", "3000"))
BASE_KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-worker").strip().lower()

# الحد الأقصى لأي عملية شغالة أو منتظرة: ساعة واحدة (3600 ثانية)
STALE_ACTIVE_SEC = int(os.getenv("KAGGLE_STALE_SEC", "3600"))
KERNEL_TIMEOUT_SEC = int(os.getenv("KAGGLE_KERNEL_TIMEOUT_SEC", "3600"))
MAX_ROTATIONS = 2

DISPATCH_FILE = _REPO_ROOT / "state" / "kaggle_dispatch.json"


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
    return {"active_slug": BASE_KERNEL_SLUG, "pushed_at": 0, "first_seen_at": 0, "rotation_count": 0, "last_tags": []}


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


def _get_kaggle_quota_text() -> str:
    try:
        r = subprocess.run(["kaggle", "quota"], capture_output=True, text=True, timeout=30)
        txt = (r.stdout or r.stderr or "").strip()
        return txt[:300] if txt else "غير متوفر"
    except Exception:
        return "تعذر فحص الرصيد"


def _get_kernel_last_run_epoch(kernel_ref: str) -> float:
    """يقرأ آخر وقت تشغيل مسجل في Kaggle للـ Kernel كمرجع إضافي إذا لم يوجد سجل محلي."""
    try:
        slug_part = kernel_ref.split("/")[-1]
        r = subprocess.run(
            ["kaggle", "kernels", "list", "-m", "-s", slug_part, "-v", "--page-size", "10"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0 or not r.stdout:
            return 0.0
        reader = csv.DictReader(io.StringIO(r.stdout))
        for row in reader:
            if (row.get("ref") or "").strip().lower() == kernel_ref.lower():
                raw_ts = (row.get("lastRunTime") or "").strip()
                if not raw_ts:
                    return 0.0
                dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.timestamp()
    except Exception:
        pass
    return 0.0


def _build_merged_manifest() -> dict:
    manifest = bank_manifest.build_manifest()
    items = list(manifest.get("items", []))
    if bank_extra_catalog is not None:
        seen = {it.get("tag") for it in items if it.get("tag")}
        added = 0
        for extra in bank_extra_catalog.get_extra_items():
            tg = extra.get("tag")
            if tg and tg not in seen:
                items.append(extra)
                seen.add(tg)
                added += 1
        if added:
            manifest["items"] = items
            manifest["total_clips"] = len(items)
            telegram_bank.MANIFEST_FILE.parent.mkdir(parents=True, exist_ok=True)
            telegram_bank.MANIFEST_FILE.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"✨ تم دمج +{added} شريحة جديدة من bank_extra_catalog (الإجمالي: {len(items)}).", flush=True)
    return manifest


def _rescue_kernel_artifacts(kernel_ref: str, status_text: str, is_forced_stop: bool = False):
    """يسحب أي ملفات مرفوعة أو سجلات من كاجل قبل حذف/استبدال الجلسة."""
    tmp_out = Path(tempfile.mkdtemp(prefix="kg_prev_"))
    try:
        subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(tmp_out)], capture_output=True, text=True, timeout=120)
        rec_file = tmp_out / "kaggle_uploaded.json"
        if rec_file.exists():
            recs = json.loads(rec_file.read_text(encoding="utf-8"))
            added = telegram_bank.merge_uploaded_records(recs)
            if added:
                _send_tg_report(f"📥 [مزامنة Kaggle] تم استلام +{added} شريحة جديدة إلى فهرس المستودع.")

        low = status_text.lower()
        if "error" in low or "cancel" in low or is_forced_stop:
            log_files = list(tmp_out.glob("*.log"))
            tail = ""
            if log_files:
                tail = log_files[0].read_text(encoding="utf-8", errors="ignore")[-1200:]
            else:
                lg = subprocess.run(["kaggle", "kernels", "logs", kernel_ref], capture_output=True, text=True, timeout=45)
                tail = (lg.stdout or lg.stderr or "")[-1200:]
            if tail.strip():
                _send_tg_report(f"📄 [سجل Kaggle - {kernel_ref}]:\n{tail}")
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp_out, ignore_errors=True)


def _delete_stuck_kernel(kernel_ref: str) -> bool:
    """يوقف/يحذف الـ Kernel العالق لتحرير فتحة GPU في Kaggle."""
    for cmd in (
        ["kaggle", "kernels", "delete", kernel_ref, "--yes"],
        ["kaggle", "kernels", "delete", kernel_ref, "-y"],
    ):
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        out = ((res.stdout or "") + " " + (res.stderr or "")).strip()
        if res.returncode == 0 or "not found" in out.lower() or "404" in out.lower():
            print(f"🧹 تم حذف/إيقاف الجلسة العالقة ({kernel_ref}): {out}", flush=True)
            return True
        if "unrecognized arguments" not in out.lower() and "no such option" not in out.lower():
            print(f"⚠️ تعذر حذف {kernel_ref}: {out}", flush=True)
            return False
    return False


def _inspect_and_heal_kaggle(kernel_ref: str, dispatch: dict) -> tuple[str, float]:
    """
    يفحص حالة Kaggle؛ وإذا وُجدت جلسة عالقة لأكثر من ساعة (أو طلب المستخدم Force Reset)
    ينقذ مخرجاتها ويزامن تلجرام ثم يوقفها تلقائياً لتحرير الدور.
    """
    st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
    out_txt = (st_res.stdout or st_res.stderr or "").strip()
    low = out_txt.lower()
    print(f"🔎 حالة Kaggle ({kernel_ref}): {out_txt}", flush=True)

    if "404" in low or "not found" in low:
        return "idle", 0.0

    is_running = "running" in low
    is_queued = "queued" in low

    if is_running or is_queued:
        now = time.time()
        pushed_at = float(dispatch.get("pushed_at") or 0)
        first_seen = float(dispatch.get("first_seen_at") or 0)

        if pushed_at <= 0:
            # محاولة معرفة عمر الجلسة من Kaggle نفسه أو تثبيت أول لحظة رصد
            kaggle_run_ts = _get_kernel_last_run_epoch(kernel_ref)
            if kaggle_run_ts > 0:
                pushed_at = kaggle_run_ts
            elif first_seen > 0:
                pushed_at = first_seen
            else:
                dispatch["first_seen_at"] = int(now)
                _save_dispatch(dispatch)
                pushed_at = now

        age_sec = max(0.0, now - pushed_at)
        age_mins = age_sec / 60.0

        if FORCE_RESET_STUCK or age_sec >= STALE_ACTIVE_SEC:
            reason = "تفعيل Force Reset يدوياً" if FORCE_RESET_STUCK else f"تجاوزت الساعة ({age_mins:.0f} دقيقة)"
            _send_tg_report(
                f"🛠️ [المعالج الذاتي] جلسة Kaggle ({kernel_ref}) ما زالت في حالة "
                f"{'RUNNING' if is_running else 'QUEUED'} ({reason}).\n"
                f"⏳ جاري سحب السجلات، مزامنة تلجرام، ثم إيقاف/حذف الجلسة العالقة لإطلاق دفعة نظيفة..."
            )
            _rescue_kernel_artifacts(kernel_ref, out_txt, is_forced_stop=True)
            telegram_bank.sync_from_bot_updates()

            deleted = _delete_stuck_kernel(kernel_ref)
            dispatch["pushed_at"] = 0
            dispatch["first_seen_at"] = 0
            _save_dispatch(dispatch)

            if deleted:
                time.sleep(8)
                return "healed", age_sec
            return "stale_delete_failed", age_sec

        return ("running" if is_running else "queued"), age_sec

    # الحالة منتهية (complete / error / cancel)
    if any(k in low for k in ("complete", "error", "cancel")):
        _rescue_kernel_artifacts(kernel_ref, out_txt, is_forced_stop=False)
        dispatch["pushed_at"] = 0
        dispatch["first_seen_at"] = 0
        _save_dispatch(dispatch)

    return "idle", 0.0


def _pick_batch(manifest: dict, bank_state: dict, limit: int, mode: str = "auto") -> list[dict]:
    existing = bank_state.get("clips", {})
    items = manifest.get("items", [])
    pending = [it for it in items if it.get("tag") not in existing]
    if not pending:
        return []

    if mode == "islamic_sacred":
        filtered = [it for it in pending if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
        if filtered:
            pending = filtered
    elif mode == "miracles":
        filtered = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")]
        if filtered:
            pending = filtered
    elif mode == "overlay":
        filtered = [it for it in pending if it.get("kind") == "overlay"]
        if filtered:
            pending = filtered

    def _priority(it: dict) -> tuple[int, str]:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        if tg.startswith("asma_"):
            return (0, tg)
        if tg.startswith("nabawi_"):
            return (1, tg)
        if tg.startswith("world_miracle_"):
            return (2, tg)
        if kd == "char_portrait":
            return (3, tg)
        if sc == "shared" and kd == "world":
            return (4, tg)
        if kd == "char_action":
            return (5, tg)
        if sc == "islamic":
            return (6, tg)
        if sc == "romance" and kd != "overlay":
            return (7, tg)
        if kd == "story_elem":
            return (8, tg)
        return (9, tg)

    pending.sort(key=_priority)

    first_is_overlay = pending[0].get("kind") == "overlay"
    if first_is_overlay:
        homogeneous = [it for it in pending if it.get("kind") == "overlay"]
    else:
        homogeneous = [it for it in pending if it.get("kind") != "overlay"]

    return (homogeneous or pending)[:limit]


def _build_kernel_dir(work: Path, username: str, slug: str, batch: list[dict]) -> Path:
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
        "id": f"{username}/{slug}",
        "title": f"Malak Factory Bank Worker ({slug})",
        "code_file": "kaggle_bank_worker.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_tpu": False,
        "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4",
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return kdir


def _push_kernel(kdir: Path) -> subprocess.CompletedProcess:
    attempts = [
        ["kaggle", "kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4", "-t", str(KERNEL_TIMEOUT_SEC)],
        ["kaggle", "kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4"],
        ["kaggle", "kernels", "push", "-p", str(kdir), "-t", str(KERNEL_TIMEOUT_SEC)],
        ["kaggle", "kernels", "push", "-p", str(kdir)],
    ]
    last_res = None
    for cmd in attempts:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        last_res = res
        if res.returncode == 0:
            return res
        err_low = (res.stderr or "").lower()
        if not any(flag in err_low for flag in ("unrecognized arguments", "no such option", "accelerator", "timeout")):
            return res
    return last_res


def main():
    username = _setup_kaggle_auth()
    _ensure_kaggle_cli()

    dispatch = _load_dispatch()
    active_slug = (dispatch.get("active_slug") or BASE_KERNEL_SLUG).strip().lower()
    kernel_ref = f"{username}/{active_slug}"

    sync_added = telegram_bank.sync_from_bot_updates()
    if sync_added:
        _send_tg_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة جديدة من الفهرس المثبّت.")

    kaggle_state, age_sec = _inspect_and_heal_kaggle(kernel_ref, dispatch)
    manifest = _build_merged_manifest()
    bank_state = telegram_bank.load_bank_state()

    if kaggle_state in ("running", "queued"):
        age_mins = int(age_sec / 60)
        rem_mins = max(1, int((STALE_ACTIVE_SEC - age_sec) / 60))
        quota_txt = _get_kaggle_quota_text()
        label = "التنفيذ الفعلي (RUNNING)" if kaggle_state == "running" else "الطابور (QUEUED)"
        _send_tg_report(
            f"⏳ [GitHub -> Kaggle] الدفعة في {label} منذ {age_mins} دقيقة.\n"
            f"🛡 سيتم إيقافها/استبدالها تلقائياً إذا بقيت عالقة بعد {rem_mins} دقيقة.\n"
            f"📊 الرصيد: {quota_txt}\n"
            f"🔗 https://www.kaggle.com/code/{kernel_ref}"
        )
        return

    if kaggle_state == "stale_delete_failed":
        rot = int(dispatch.get("rotation_count") or 0)
        if rot < MAX_ROTATIONS:
            rot += 1
            active_slug = f"{BASE_KERNEL_SLUG}-r{rot}"
            kernel_ref = f"{username}/{active_slug}"
            dispatch["rotation_count"] = rot
            _send_tg_report(f"🔄 تعذر حذف القديم، الانتقال تلقائياً إلى Slug جديد: {active_slug}")
        else:
            _send_tg_report(
                f"❌ تعذر حذف الجلسة العالقة وبلغنا حد التدوير ({rot}/{MAX_ROTATIONS}).\n"
                f"🔗 https://www.kaggle.com/code/{kernel_ref}"
            )
            return
    elif kaggle_state in ("healed", "idle"):
        # بعد التنظيف أو الانتهاء الطبيعي نرجع للـ slug الأساسي النظيف
        if active_slug != BASE_KERNEL_SLUG:
            active_slug = BASE_KERNEL_SLUG
            kernel_ref = f"{username}/{active_slug}"
        dispatch["rotation_count"] = 0

    batch = _pick_batch(manifest, bank_state, BATCH_SIZE, mode=BATCH_MODE)
    if not batch:
        _send_tg_report("🎉 [البنك] مبروك! كل شرائح الكتالوج مخزنة وجاهزة بالفعل في بنك تلجرام!")
        return

    tags_str = " ، ".join(f"#{it['tag']}" for it in batch)
    work = Path(tempfile.mkdtemp(prefix="kg_bank_"))
    try:
        kdir = _build_kernel_dir(work, username, active_slug, batch)
        push_res = _push_kernel(kdir)
        print((push_res.stdout or "").strip(), flush=True)

        if push_res.returncode != 0:
            err_txt = (push_res.stderr or push_res.stdout or "").strip()
            quota_txt = _get_kaggle_quota_text()
            _send_tg_report(
                f"❌ [GitHub -> Kaggle] فشل دفع الدفعة ({kernel_ref}):\n{err_txt[:550]}\n"
                f"📊 الرصيد: {quota_txt}"
            )
            if "maximum" in err_txt.lower() or "concurrent" in err_txt.lower() or "limit" in err_txt.lower():
                return
            raise RuntimeError(f"❌ فشل دفع مهمة Kaggle:\n{err_txt}")

        dispatch.update({
            "active_slug": active_slug,
            "pushed_at": int(time.time()),
            "first_seen_at": int(time.time()),
            "last_tags": [it["tag"] for it in batch],
        })
        _save_dispatch(dispatch)

        time.sleep(20)
        chk = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
        st_txt = (chk.stdout or chk.stderr).strip()
        quota_txt = _get_kaggle_quota_text()
        _send_tg_report(
            f"📤 [GitHub -> Kaggle] تم دفع دفعة جديدة ({len(batch)} شرائح | مهلة {KERNEL_TIMEOUT_SEC//60} د):\n"
            f"{tags_str}\n"
            f"📌 الحالة الآن: {st_txt}\n"
            f"📊 المخزّن: {len(bank_state.get('clips', {}))}/{manifest.get('total_clips', 0)} | الرصيد: {quota_txt}\n"
            f"🔗 https://www.kaggle.com/code/{kernel_ref}"
        )

        if WAIT_FOR_COMPLETION:
            start_ts = time.time()
            while (time.time() - start_ts) < MAX_WAIT_SEC:
                time.sleep(POLL_INTERVAL_SEC)
                st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
                out_txt = (st_res.stdout or st_res.stderr or "").strip()
                low = out_txt.lower()
                if "complete" in low or "error" in low or "cancel" in low:
                    _inspect_and_heal_kaggle(kernel_ref, dispatch)
                    telegram_bank.sync_from_bot_updates()
                    break
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
