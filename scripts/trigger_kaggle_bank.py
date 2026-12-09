#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py
==============================
المشغل المتسلسل الحي على Kaggle GPU (شريحة واحدة في كل مرحلة بدون انتظار):
- يتحقق أولاً من الشرائح الموجودة فعلياً في قناة تلجرام ويحذف المحذوف من الفهرس.
- يدفع شريحة واحدة فقط في كل مرحلة، ويراقبها كل 20 ثانية حتى يصدر تقرير النجاح أو الفشل،
  ثم ينتقل مباشرة لتوليد الشريحة التالية في نفس التشغيل بدون انتظار ساعات!
- يرسل جميع تقاريره لقناة المخزن (TELEGRAM_BANK_CHAT_ID).
- يركز على شرائح جهنم والعذاب وتجسيد الكفار بالشر المطلق ويأجوج ومأجوج وسفينة نوح.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import re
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

STAGES_COUNT = max(1, min(10, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "4"))))
BATCH_MODE = os.getenv("KAGGLE_BATCH_MODE", "auto").strip().lower()
FORCE_RESET_STUCK = os.getenv("KAGGLE_FORCE_RESET", "0").strip().lower() in ("1", "true", "yes")
WAIT_FOR_COMPLETION = os.getenv("KAGGLE_WAIT", "1").strip().lower() not in ("0", "false", "no")

POLL_INTERVAL_SEC = 20
STAGE_MAX_WAIT_SEC = int(os.getenv("KAGGLE_STAGE_MAX_WAIT_SEC", "1680"))   # 28 دقيقة كحد أقصى للشريحة الواحدة
STAGE_MAX_QUEUE_SEC = int(os.getenv("KAGGLE_STAGE_MAX_QUEUE_SEC", "1200")) # 20 دقيقة كحد أقصى للطابور
RUN_BUDGET_SEC = int(os.getenv("KAGGLE_RUN_BUDGET_SEC", "2700"))           # 45 دقيقة سقف آمن داخل GitHub Actions
STALE_RUNNING_SEC = int(os.getenv("KAGGLE_STALE_RUNNING_SEC", "2100"))     # 35 دقيقة للجلسة السابقة العالقة
STALE_QUEUED_SEC = int(os.getenv("KAGGLE_STALE_QUEUED_SEC", "3600"))       # ساعة واحدة لطابور الجلسة السابقة
MAX_ROTATIONS = 2

BASE_KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-worker").strip().lower()
DISPATCH_FILE = _REPO_ROOT / "state" / "kaggle_dispatch.json"

DEFAULT_ADAPTIVE = {
    "width": 480,
    "height": 832,
    "num_frames": 81,
    "num_inference_steps": 24,
    "sequential_offload": False,
    "consecutive_ok": 0,
    "last_diagnosis": "",
}

AI_WRATH_PRIORITY = [
    "islamic_hellfire_black_darkness",
    "islamic_hellfire_chains_abyss",
    "islamic_hellfire_faces_tar",
    "islamic_hellfire_sparks_smoke",
    "islamic_hellfire_zaqqum_boiling",
    "islamic_hellfire_gates_zamharir",
    "islamic_ark_flood",
    "islamic_yajuj_majuj_swarm",
    "islamic_pharaoh_army_drowning",
    "islamic_qarun_swallowed_earth",
    "islamic_sirat_bridge_light",
    "islamic_sea_parting",
    "islamic_moon_splitting",
    "islamic_earthquake_earth_split",
    "islamic_mountains_crumbling",
    "islamic_kingdom_ruins_collapse",
    "islamic_okhdood_trench",
    "islamic_lut_upside_stones",
    "islamic_ababil_elephant",
    "islamic_yunus_whale",
]


def _send_tg_report(text: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    rep_cid = (
        os.getenv("TELEGRAM_BANK_CHAT_ID")
        or os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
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
    base = {
        "active_slug": BASE_KERNEL_SLUG,
        "pushed_at": 0,
        "first_seen_at": 0,
        "rotation_count": 0,
        "last_tags": [],
        "fail_counts": {},
        "adaptive": dict(DEFAULT_ADAPTIVE),
    }
    if DISPATCH_FILE.exists():
        try:
            d = json.loads(DISPATCH_FILE.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                base.update(d)
                adap = dict(DEFAULT_ADAPTIVE)
                adap.update(d.get("adaptive") or {})
                if int(adap.get("num_frames", 81)) > 81:
                    adap["num_frames"] = 81
                    adap["num_inference_steps"] = 24
                    adap["width"] = 480
                    adap["height"] = 832
                base["adaptive"] = adap
                base["fail_counts"] = dict(d.get("fail_counts") or {})
        except Exception:
            pass
    return base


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
        raise RuntimeError("❌ يجب إضافة KAGGLE_API_TOKEN أو KAGGLE_KEY في GitHub Secrets.")

    os.environ["KAGGLE_USERNAME"] = username
    os.environ["KAGGLE_KEY"] = key
    k_json = k_dir / "kaggle.json"
    k_json.write_text(json.dumps({"username": username, "key": key}), encoding="utf-8")
    os.chmod(k_json, 0o600)
    return username


def _get_kaggle_quota_text() -> str:
    try:
        r = subprocess.run(["kaggle", "quota"], capture_output=True, text=True, timeout=30)
        txt = (r.stdout or r.stderr or "").strip()
        return txt[:250] if txt else "غير متوفر"
    except Exception:
        return "تعذر الفحص"


def _get_kernel_last_run_epoch(kernel_ref: str) -> float:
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
    items = [it for it in manifest.get("items", []) if not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    seen = {it.get("tag") for it in items if it.get("tag")}
    if bank_extra_catalog is not None:
        added = 0
        for extra in bank_extra_catalog.get_extra_items():
            tg = str(extra.get("tag") or "")
            if tg and not tg.startswith(("asma_", "nabawi_")) and tg not in seen:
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
    else:
        manifest["items"] = items
        manifest["total_clips"] = len(items)
    return manifest


def _extract_error_text(tmp_out: Path, kernel_ref: str) -> str:
    dbg = tmp_out / "worker_debug.log"
    if dbg.exists():
        txt = dbg.read_text(encoding="utf-8", errors="ignore").strip()
        if txt:
            return txt[-1400:]

    for lf in tmp_out.glob("*.log"):
        txt = lf.read_text(encoding="utf-8", errors="ignore").strip()
        if txt:
            return txt[-1400:]

    html_f = tmp_out / "__results__.html"
    if html_f.exists():
        raw = html_f.read_text(encoding="utf-8", errors="ignore")
        clean = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
        clean = re.sub(r"<[^>]+>", " ", clean)
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean:
            return clean[-1400:]

    try:
        lg = subprocess.run(["kaggle", "kernels", "logs", kernel_ref], capture_output=True, text=True, timeout=45)
        txt = (lg.stdout or lg.stderr or "").strip()
        if txt:
            return txt[-1400:]
    except Exception:
        pass
    return ""


def _auto_adapt_from_failure(dispatch: dict, status_text: str, log_text: str) -> str:
    adap = dispatch["adaptive"]
    adap["consecutive_ok"] = 0
    low = (status_text + "\n" + log_text).lower()
    actions: list[str] = []

    if any(k in low for k in ("out of memory", "oom", "killed", "exit 137", "cannot allocate", "cuda error")):
        adap["sequential_offload"] = True
        adap["num_frames"] = 65
        adap["num_inference_steps"] = 20
        actions.append("تخفيف الذاكرة إلى 65 فريم + 20 خطوة + sequential_offload")
    elif any(k in low for k in ("timeout", "time limit", "الوقت الآمن", "إيقاف آمن")):
        adap["num_inference_steps"] = 20
        adap["num_frames"] = 65
        actions.append("تسريع التوليد إلى 20 خطوة و 65 فريم")
    elif "cancel" in low or "queued" in low:
        actions.append("أُلغيت الجلسة/تأخر الطابور؛ الانتقال للتالية")
    else:
        actions.append("تسجيل الفشل والانتقال للشريحة التالية")

    if "queued" not in low:
        for tg in dispatch.get("last_tags") or []:
            fc = dispatch["fail_counts"]
            fc[tg] = int(fc.get(tg, 0)) + 1
            if fc[tg] >= 3:
                actions.append(f"تأجيل #{tg} مؤقتاً بعد {fc[tg]} إخفاقات")

    diag = " | ".join(actions)
    adap["last_diagnosis"] = diag
    return diag


def _verify_last_batch_delivery(dispatch: dict, status_text: str, log_text: str) -> tuple[list[str], list[str]]:
    last_tags = dispatch.get("last_tags") or []
    if not last_tags:
        return [], []

    bank_state = telegram_bank.load_bank_state()
    stored = bank_state.get("clips", {})
    missing = [tg for tg in last_tags if tg not in stored]
    succeeded = [tg for tg in last_tags if tg in stored]

    if succeeded:
        for tg in succeeded:
            dispatch["fail_counts"].pop(tg, None)
        adap = dispatch["adaptive"]
        adap["consecutive_ok"] = int(adap.get("consecutive_ok", 0)) + 1
        if adap["consecutive_ok"] >= 2:
            adap["width"] = 480
            adap["height"] = 832
            adap["num_frames"] = 81
            adap["num_inference_steps"] = 24
            adap["sequential_offload"] = False

    if missing:
        diag = _auto_adapt_from_failure(dispatch, status_text, log_text)
        snippet = log_text[-700:] if log_text else "(لم يكتب كاجل سجل أخطاء)"
        _send_tg_report(
            f"❌ [تقرير فشل مرحلة Kaggle] {', '.join('#'+t for t in missing)}\n"
            f"📌 الحالة: {status_text}\n"
            f"🔧 التكيّف: {diag}\n"
            f"📄 المقتطف:\n{snippet}"
        )

    dispatch["last_tags"] = []
    return succeeded, missing


def _rescue_kernel_artifacts(kernel_ref: str) -> str:
    tmp_out = Path(tempfile.mkdtemp(prefix="kg_prev_"))
    try:
        subprocess.run(["kaggle", "kernels", "output", kernel_ref, "-p", str(tmp_out)], capture_output=True, text=True, timeout=120)
        rec_file = tmp_out / "kaggle_uploaded.json"
        if rec_file.exists():
            recs = json.loads(rec_file.read_text(encoding="utf-8"))
            added = telegram_bank.merge_uploaded_records(recs, replace_older=True)
            if added:
                print(f"📥 [مزامنة Kaggle] استُلمت +{added} شريحة إلى فهرس المستودع.", flush=True)
        return _extract_error_text(tmp_out, kernel_ref)
    except Exception:
        return ""
    finally:
        shutil.rmtree(tmp_out, ignore_errors=True)


def _delete_stuck_kernel(kernel_ref: str) -> bool:
    for cmd in (
        ["kaggle", "kernels", "delete", kernel_ref, "--yes"],
        ["kaggle", "kernels", "delete", kernel_ref, "-y"],
    ):
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        out = ((res.stdout or "") + " " + (res.stderr or "")).strip()
        if res.returncode == 0 or "not found" in out.lower() or "404" in out.lower():
            print(f"🧹 تم حذف الجلسة العالقة ({kernel_ref}): {out}", flush=True)
            return True
        if "unrecognized arguments" not in out.lower() and "no such option" not in out.lower():
            print(f"⚠️ تعذر حذف {kernel_ref}: {out}", flush=True)
            return False
    return False


def _inspect_and_heal_kaggle(kernel_ref: str, dispatch: dict) -> tuple[str, float]:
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
        stale_limit = STALE_RUNNING_SEC if is_running else STALE_QUEUED_SEC

        if FORCE_RESET_STUCK or age_sec >= stale_limit:
            reason = "Force Reset يدوي" if FORCE_RESET_STUCK else f"عالقة منذ {age_mins:.0f} دقيقة"
            _send_tg_report(f"🛠️ [المعالج الذاتي] الجلسة السابقة {kernel_ref} في {'RUNNING' if is_running else 'QUEUED'} ({reason}). جاري الإنقاذ والإزالة...")
            log_txt = _rescue_kernel_artifacts(kernel_ref)
            telegram_bank.sync_from_bot_updates(prune_deleted=False)
            _verify_last_batch_delivery(dispatch, out_txt, log_txt)

            deleted = _delete_stuck_kernel(kernel_ref)
            dispatch["pushed_at"] = 0
            dispatch["first_seen_at"] = 0
            _save_dispatch(dispatch)

            if deleted:
                time.sleep(6)
                return "healed", age_sec
            return "stale_delete_failed", age_sec

        return ("running" if is_running else "queued"), age_sec

    if any(k in low for k in ("complete", "error", "cancel")):
        log_txt = _rescue_kernel_artifacts(kernel_ref)
        telegram_bank.sync_from_bot_updates(prune_deleted=False)
        _verify_last_batch_delivery(dispatch, out_txt, log_txt)
        dispatch["pushed_at"] = 0
        dispatch["first_seen_at"] = 0
        _save_dispatch(dispatch)

    return "idle", 0.0


def _pick_single_next_task(
    manifest: dict,
    bank_state: dict,
    dispatch: dict,
    mode: str = "auto",
    exclude_tags: set[str] | None = None,
) -> dict | None:
    existing = bank_state.get("clips", {})
    excl = exclude_tags or set()
    items = [
        it for it in manifest.get("items", [])
        if it.get("tag")
        and not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))
        and it["tag"] not in existing
        and it["tag"] not in excl
    ]
    if not items:
        return None

    if mode == "miracles":
        filtered = [it for it in items if str(it.get("tag", "")).startswith("world_miracle_")]
        items = filtered or items
    elif mode == "overlay":
        filtered = [it for it in items if it.get("kind") == "overlay"]
        items = filtered or items
    elif mode == "wrath":
        wrath_keys = ("hellfire", "zaqqum", "ark_flood", "yajuj", "pharaoh", "qarun", "earthquake", "volcano", "tsunami", "tornado", "thunder")
        filtered = [it for it in items if any(k in str(it.get("tag", "")).lower() for k in wrath_keys)]
        items = filtered or items

    fail_counts = dispatch.get("fail_counts") or {}

    def _priority(it: dict) -> tuple[int, int, str]:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        fails = int(fail_counts.get(tg, 0))
        quarantine = 1 if fails >= 3 else 0

        if tg in AI_WRATH_PRIORITY:
            rank = AI_WRATH_PRIORITY.index(tg)
        elif tg.startswith("world_miracle_"):
            rank = 30
        elif sc == "islamic":
            rank = 40
        elif sc == "shared" and kd == "world":
            rank = 50
        elif kd == "story_elem":
            rank = 60
        elif kd == "overlay":
            rank = 70
        elif kd == "char_portrait":
            rank = 80
        else:
            rank = 90
        return (quarantine, rank, tg)

    items.sort(key=_priority)
    return items[0]


def _build_kernel_dir(work: Path, username: str, slug: str, task: dict, adaptive: dict) -> Path:
    kdir = work / "kernel"
    kdir.mkdir(parents=True, exist_ok=True)

    worker_src = _REPO_ROOT / "scripts" / "kaggle_bank_worker.py"
    code = worker_src.read_text(encoding="utf-8")

    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    rep_cid = bank_cid or (os.getenv("TELEGRAM_REPORT_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    runtime_payload = {
        "tasks": [task],  # شريحة واحدة فقط في كل مرحلة
        "adaptive": adaptive,
        "TELEGRAM_BOT_TOKEN": bot_tok,
        "TELEGRAM_BANK_CHAT_ID": bank_cid,
        "TELEGRAM_REPORT_CHAT_ID": rep_cid,
        "TELEGRAM_CHAT_ID": (os.getenv("TELEGRAM_CHAT_ID") or rep_cid).strip(),
        "HF_TOKEN": os.getenv("HF_TOKEN", "").strip(),
    }
    b64 = base64.b64encode(json.dumps(runtime_payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
    code = code.replace('EMBEDDED_RUNTIME_B64 = ""', f'EMBEDDED_RUNTIME_B64 = "{b64}"', 1)
    (kdir / "kaggle_bank_worker.py").write_text(code, encoding="utf-8")

    kernel_title = slug.replace("-", " ").title()
    meta = {
        "id": f"{username}/{slug}",
        "title": kernel_title,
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
        ["kaggle", "kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4"],
        ["kaggle", "kernels", "push", "-p", str(kdir)],
    ]
    last_res = None
    for cmd in attempts:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        last_res = res
        if res.returncode == 0:
            return res
        err_low = (res.stderr or "").lower()
        if not any(flag in err_low for flag in ("unrecognized arguments", "no such option", "accelerator")):
            return res
    return last_res


def _wait_for_single_stage(kernel_ref: str, tag: str, dispatch: dict) -> tuple[bool, str]:
    """يراقب الشريحة الواحدة حتى يصدر تقرير النجاح أو الفشل، ثم يرجع فوراً لتشغيل التالية."""
    stage_t0 = time.time()
    queued_since = 0.0
    last_status_txt = ""

    while True:
        time.sleep(POLL_INTERVAL_SEC)
        elapsed = time.time() - stage_t0
        st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
        out_txt = (st_res.stdout or st_res.stderr or "").strip()
        low = out_txt.lower()
        if out_txt != last_status_txt:
            print(f"   ⏱️ [{tag}] ({elapsed/60:.1f} د) -> {out_txt}", flush=True)
            last_status_txt = out_txt

        if any(k in low for k in ("complete", "error", "cancel")):
            log_txt = _rescue_kernel_artifacts(kernel_ref)
            telegram_bank.sync_from_bot_updates(prune_deleted=False)
            succ, _ = _verify_last_batch_delivery(dispatch, out_txt, log_txt)
            dispatch["pushed_at"] = 0
            dispatch["first_seen_at"] = 0
            _save_dispatch(dispatch)
            return (tag in succ), out_txt

        if "queued" in low:
            if queued_since <= 0:
                queued_since = time.time()
            if (time.time() - queued_since) >= STAGE_MAX_QUEUE_SEC:
                _send_tg_report(f"⏳ [Kaggle] تأخر طابور #{tag} أكثر من {STAGE_MAX_QUEUE_SEC//60} دقيقة — إيقاف والانتقال.")
                _delete_stuck_kernel(kernel_ref)
                dispatch["pushed_at"] = 0
                dispatch["first_seen_at"] = 0
                dispatch["last_tags"] = []
                _save_dispatch(dispatch)
                return False, "queue_timeout"
        else:
            queued_since = 0.0

        if elapsed >= STAGE_MAX_WAIT_SEC:
            _send_tg_report(f"⏱️ [Kaggle] تجاوزت #{tag} مهلة التنفيذ ({STAGE_MAX_WAIT_SEC//60} دقيقة) — إنقاذ وإغلاق.")
            log_txt = _rescue_kernel_artifacts(kernel_ref)
            telegram_bank.sync_from_bot_updates(prune_deleted=False)
            succ, _ = _verify_last_batch_delivery(dispatch, "stage_timeout", log_txt)
            _delete_stuck_kernel(kernel_ref)
            dispatch["pushed_at"] = 0
            dispatch["first_seen_at"] = 0
            _save_dispatch(dispatch)
            return (tag in succ), "stage_timeout"


def main():
    run_t0 = time.time()
    username = _setup_kaggle_auth()
    dispatch = _load_dispatch()
    active_slug = (dispatch.get("active_slug") or BASE_KERNEL_SLUG).strip().lower()
    kernel_ref = f"{username}/{active_slug}"

    # تنظيف أي شرائح محذوفة من قناة تلجرام أولاً لمنع التضارب والتكرار
    sync_added = telegram_bank.sync_from_bot_updates(prune_deleted=True)
    if sync_added:
        _send_tg_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة من القناة.")

    kaggle_state, age_sec = _inspect_and_heal_kaggle(kernel_ref, dispatch)
    manifest = _build_merged_manifest()

    if kaggle_state in ("running", "queued"):
        age_mins = int(age_sec / 60)
        if not WAIT_FOR_COMPLETION:
            _send_tg_report(f"⏳ [Kaggle] توجد جلسة سابقة نشطة ({kaggle_state}) منذ {age_mins} دقيقة.")
            return
        # في الوضع التفاعلي المستمر: ننتظر الجلسة الجارية أو نفكها إذا علقت ثم نكمل فوراً
        _send_tg_report(f"⏳ [Kaggle] متابعة الجلسة الجارية ({kaggle_state} منذ {age_mins} د) ثم استكمال الباقي فوراً...")
        prev_tags = list(dispatch.get("last_tags") or [])
        _wait_for_single_stage(kernel_ref, prev_tags[0] if prev_tags else "prev", dispatch)

    elif kaggle_state == "stale_delete_failed":
        rot = int(dispatch.get("rotation_count") or 0)
        if rot < MAX_ROTATIONS:
            rot += 1
            active_slug = f"{BASE_KERNEL_SLUG}-r{rot}"
            kernel_ref = f"{username}/{active_slug}"
            dispatch["rotation_count"] = rot
            _send_tg_report(f"🔄 تعذر حذف القديم، الانتقال إلى Slug جديد: {active_slug}")
        else:
            _send_tg_report(f"❌ تعذر حذف الجلسة العالقة وبلغنا حد التدوير ({rot}/{MAX_ROTATIONS}).")
            return
    elif kaggle_state in ("healed", "idle"):
        if active_slug != BASE_KERNEL_SLUG:
            active_slug = BASE_KERNEL_SLUG
            kernel_ref = f"{username}/{active_slug}"
        dispatch["rotation_count"] = 0

    attempted_in_run: set[str] = set()
    ok_list: list[str] = []
    fail_list: list[str] = []

    for stage_i in range(1, STAGES_COUNT + 1):
        if (time.time() - run_t0) >= RUN_BUDGET_SEC:
            _send_tg_report(f"⏱️ [Kaggle] الوصول للحد الآمن للتشغيل ({RUN_BUDGET_SEC//60} د) — حفظ النتائج والانتظار للدورة التالية.")
            break

        bank_state = telegram_bank.load_bank_state()
        task = _pick_single_next_task(manifest, bank_state, dispatch, mode=BATCH_MODE, exclude_tags=attempted_in_run)
        if not task:
            _send_tg_report("🎉 [البنك] مبروك! كل شرائح الكتالوج مخزنة وجاهزة بالفعل في بنك تلجرام!")
            break

        tag = task["tag"]
        attempted_in_run.add(tag)
        adap = dispatch["adaptive"]

        work = Path(tempfile.mkdtemp(prefix="kg_stage_"))
        try:
            kdir = _build_kernel_dir(work, username, active_slug, task, adap)
            push_res = None
            for p_try in range(3):
                push_res = _push_kernel(kdir)
                if push_res.returncode == 0:
                    break
                err_low = (push_res.stderr or push_res.stdout or "").lower()
                if "conflict" in err_low and p_try < 2:
                    time.sleep(12)
                    continue
                break

            print((push_res.stdout or "").strip(), flush=True)
            if push_res.returncode != 0:
                err_txt = (push_res.stderr or push_res.stdout or "").strip()
                _send_tg_report(f"❌ [Kaggle مرحلة {stage_i}/{STAGES_COUNT}] فشل دفع #{tag}:\n{err_txt[:450]}")
                fail_list.append(tag)
                if any(k in err_txt.lower() for k in ("maximum", "concurrent", "limit")):
                    break
                continue

            dispatch.update({
                "active_slug": active_slug,
                "pushed_at": int(time.time()),
                "first_seen_at": int(time.time()),
                "last_tags": [tag],
            })
            _save_dispatch(dispatch)

            _send_tg_report(
                f"📤 [Kaggle مرحلة {stage_i}/{STAGES_COUNT}] بدء توليد #{tag} ({adap['width']}x{adap['height']}, {adap['num_frames']}f)\n"
                f"📊 المخزن: {len(bank_state.get('clips', {}))}/{manifest.get('total_clips', 0)} | الرصيد: {_get_kaggle_quota_text()}"
            )

            if not WAIT_FOR_COMPLETION:
                break

            ok_stage, _ = _wait_for_single_stage(kernel_ref, tag, dispatch)
            if ok_stage:
                ok_list.append(tag)
            else:
                fail_list.append(tag)

            # راحة 5 ثوانٍ فقط لإتاحة إعادة دفع المرحلة التالية فوراً بدون أي انتظار طويل
            if stage_i < STAGES_COUNT:
                time.sleep(5)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    if WAIT_FOR_COMPLETION and (ok_list or fail_list):
        mins = (time.time() - run_t0) / 60.0
        _send_tg_report(
            f"🏁 [Kaggle] اكتملت المراحل ({mins:.1f} د) | ✅ نجح: {len(ok_list)} | ❌ فشل: {len(fail_list)}"
        )


if __name__ == "__main__":
    main()
