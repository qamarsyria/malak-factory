#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py
==============================
يشغّل «مصنع الشرائح» أوتوماتيكياً على Kaggle GPU بنظام الدفع السريع (1 دقيقة على GitHub Actions):
1) يسحب أي نتائج مكتملة من Kaggle ومن الفهرس المثبّت على تلجرام ويدمجها في state/telegram_bank.json.
2) إذا كانت هناك مهمة قيد التشغيل حالياً على Kaggle، ينتظر للدورة القادمة دون إرسال مهمة مكررة.
3) يختار الدفعة التالية ذات الأولوية، يدفعها كـ Private Kernel على Kaggle، يتحقق من بدء تشغيلها ثم يخرج فوراً.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bank_manifest
import telegram_bank

BATCH_SIZE = max(1, min(15, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "6"))))
WAIT_FOR_COMPLETION = os.getenv("KAGGLE_WAIT", "0") == "1"
POLL_INTERVAL_SEC = 30
MAX_WAIT_SEC = int(os.getenv("KAGGLE_BANK_MAX_WAIT_SEC", "3000"))
KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-worker").strip().lower()


def _setup_kaggle_auth() -> str:
    username = os.getenv("KAGGLE_USERNAME", "").strip()
    key = os.getenv("KAGGLE_KEY", "").strip()
    api_token = os.getenv("KAGGLE_API_TOKEN", "").strip()

    if not username:
        raise RuntimeError(
            "❌ يجب إضافة KAGGLE_USERNAME في GitHub Secrets (اسم حسابك على Kaggle)."
        )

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
                j = json.loads(api_token)
                key = j.get("key", "").strip()
            except Exception:
                pass
        elif ":" in api_token:
            _, k = api_token.split(":", 1)
            key = k.strip()

    if not key:
        raise RuntimeError(
            "❌ يجب إضافة KAGGLE_API_TOKEN (الذي يبدأ بـ KGAT_) أو KAGGLE_KEY في GitHub Secrets."
        )

    os.environ["KAGGLE_USERNAME"] = username
    os.environ["KAGGLE_KEY"] = key
    k_json = k_dir / "kaggle.json"
    k_json.write_text(json.dumps({"username": username, "key": key}), encoding="utf-8")
    os.chmod(k_json, 0o600)
    return username


def _ensure_kaggle_cli():
    print("📦 التأكد من أداة kaggle CLI...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "kaggle", "six"], check=True, timeout=120)


def _sync_previous_kaggle_output(kernel_ref: str) -> str:
    """يفحص حالة آخر مهمة على Kaggle ويسحب مخرجاتها إذا انتهت."""
    st_res = subprocess.run(
        ["kaggle", "kernels", "status", kernel_ref],
        capture_output=True, text=True, timeout=60,
    )
    out_txt = (st_res.stdout or st_res.stderr or "").strip()
    low = out_txt.lower()
    print(f"🔎 حالة Kaggle الحالية: {out_txt}", flush=True)

    if any(k in low for k in ("running", "queued")):
        return "busy"

    if "complete" in low or "error" in low:
        tmp_out = Path(tempfile.mkdtemp(prefix="kg_prev_"))
        try:
            subprocess.run(
                ["kaggle", "kernels", "output", kernel_ref, "-p", str(tmp_out)],
                capture_output=True, text=True, timeout=180,
            )
            rec_file = tmp_out / "kaggle_uploaded.json"
            if rec_file.exists():
                recs = json.loads(rec_file.read_text(encoding="utf-8"))
                added = telegram_bank.merge_uploaded_records(recs)
                print(f"📥 سُحب +{added} شريحة من مخرجات دفعة Kaggle السابقة!", flush=True)
        except Exception:
            pass
        finally:
            shutil.rmtree(tmp_out, ignore_errors=True)
    return "idle"


def _pick_batch(manifest: dict, bank_state: dict, limit: int) -> list[dict]:
    existing = bank_state.get("clips", {})
    items = manifest.get("items", [])

    # ترتيب الأولوية: 1) مؤثرات -> 2) رومانسية ودمشق + أيدي وفراشات -> 3) بورتريه/حركة الأطفال -> 4) العوالم المشتركة -> 5) الأرشيف الإسلامي -> 6) حيوانات الأطفال
    def _priority(it: dict) -> tuple[int, int]:
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        if sc == "shared" and kd == "overlay":
            return (0, 0)
        if sc == "romance" and kd == "overlay":
            return (1, 0)
        if sc == "romance":
            return (2, 0)
        if kd == "char_portrait":
            return (3, 0)
        if kd == "char_action":
            return (4, 0)
        if sc == "shared" and kd == "world":
            return (5, 0)
        if sc == "islamic":
            return (6, 0)
        return (7, 0)

    pending = [it for it in items if it.get("tag") not in existing]
    pending.sort(key=_priority)
    return pending[:limit]


def _build_kernel_dir(work: Path, username: str, batch: list[dict]) -> Path:
    kdir = work / "kernel"
    kdir.mkdir(parents=True, exist_ok=True)

    worker_src = _REPO_ROOT / "scripts" / "kaggle_bank_worker.py"
    code = worker_src.read_text(encoding="utf-8")

    runtime_payload = {
        "tasks": batch,
        "TELEGRAM_BOT_TOKEN": (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(),
        "TELEGRAM_BANK_CHAT_ID": (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip(),
        "HF_TOKEN": (os.getenv("HF_TOKEN") or "").strip(),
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
        "is_private": "true",
        "enable_gpu": "true",
        "enable_tpu": "false",
        "enable_internet": "true",
        "dataset_sources": [],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return kdir


def main():
    username = _setup_kaggle_auth()
    _ensure_kaggle_cli()
    kernel_ref = f"{username}/{KERNEL_SLUG}"

    # 1) مزامنة الفهرس المثبت على تلجرام + سحب مخرجات آخر تشغيل على Kaggle
    sync_added = telegram_bank.sync_from_bot_updates()
    if sync_added:
        print(f"🔄 تمت مزامنة +{sync_added} شريحة من تلجرام.", flush=True)

    kaggle_state = _sync_previous_kaggle_output(kernel_ref)
    manifest = bank_manifest.build_manifest()
    bank_state = telegram_bank.load_bank_state()

    if kaggle_state == "busy":
        print("⏳ دفعة Kaggle السابقة ما زالت قيد التنفيذ في الخلفية؛ سنجمع نتائجها في الدورة القادمة دون مزاحمتها.", flush=True)
        return

    batch = _pick_batch(manifest, bank_state, BATCH_SIZE)
    if not batch:
        print("🎉 مبروك! كل شرائح الكتالوج مخزنة وجاهزة بالفعل في بنك تلجرام!", flush=True)
        return

    print(f"📦 الدفعة المختارة للدفع إلى Kaggle ({len(batch)} شرائح):", flush=True)
    for it in batch:
        print(f"   • #{it['tag']} ({it['scope']} / {it['kind']})", flush=True)

    work = Path(tempfile.mkdtemp(prefix="kg_bank_"))
    try:
        kdir = _build_kernel_dir(work, username, batch)
        print(f"🚀 دفع المهمة الخاصة إلى Kaggle: {kernel_ref} ...", flush=True)
        push_res = subprocess.run(
            ["kaggle", "kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4"],
            capture_output=True, text=True, timeout=120,
        )
        if push_res.returncode != 0 and "accelerator" in (push_res.stderr or "").lower():
            push_res = subprocess.run(
                ["kaggle", "kernels", "push", "-p", str(kdir)],
                capture_output=True, text=True, timeout=120,
            )

        print(push_res.stdout.strip(), flush=True)
        if push_res.returncode != 0:
            raise RuntimeError(f"❌ فشل دفع مهمة Kaggle:\n{push_res.stderr}")

        # تحقق سريع (20 ثانية فقط) من أن Kaggle استلم المهمة وبدأها
        time.sleep(20)
        chk = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
        print(f"✅ تأكيد بدء Kaggle في الخلفية: {(chk.stdout or chk.stderr).strip()}", flush=True)

        if WAIT_FOR_COMPLETION:
            start_ts = time.time()
            while (time.time() - start_ts) < MAX_WAIT_SEC:
                time.sleep(POLL_INTERVAL_SEC)
                st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
                out_txt = (st_res.stdout or st_res.stderr or "").strip()
                low = out_txt.lower()
                print(f"   ⏳ [{int(time.time() - start_ts)}s] {out_txt}", flush=True)
                if "complete" in low or "error" in low or "cancel" in low:
                    _sync_previous_kaggle_output(kernel_ref)
                    telegram_bank.sync_from_bot_updates()
                    break
        else:
            print("⚡ سيعمل Kaggle في الخلفية ويرفع كل شريحة إلى تلجرام تلقائياً، وستُدمج في الفهرس بالدورة القادمة!", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
