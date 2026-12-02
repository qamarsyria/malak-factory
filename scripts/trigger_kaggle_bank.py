#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py
==============================
يشغّل «مصنع الشرائح» أوتوماتيكياً على Kaggle GPU من خلال GitHub Actions:
1) يزامن أي شرائح مرفوعة على تلجرام عبر telegram_bank.sync_from_bot_updates().
2) يبني كتالوج النواقص عبر bank_manifest.build_manifest().
3) يختار دفعة (افتراضياً 8 شرائح) بأولوية للعوالم والمؤثرات المشتركة ثم قصص الأطفال والأنبياء.
4) يدفع نسخة خاصة (Private) من kaggle_bank_worker.py إلى Kaggle، يراقب تنفيذها،
   ثم يستورد سجل file_id إلى state/telegram_bank.json.
"""

from __future__ import annotations

import base64
import json
import os
import re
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

BATCH_SIZE = max(1, min(20, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "8"))))
POLL_INTERVAL_SEC = 30
MAX_WAIT_SEC = int(os.getenv("KAGGLE_BANK_MAX_WAIT_SEC", "3000"))  # ~50 دقيقة
KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-worker").strip().lower()


def _setup_kaggle_auth() -> str:
    username = os.getenv("KAGGLE_USERNAME", "").strip()
    key = os.getenv("KAGGLE_KEY", "").strip()

    # دعم صيغة موحدة مثل username:key إذا وضعها المستخدم في متغير واحد
    tok = os.getenv("KAGGLE_API_TOKEN", "").strip()
    if (not username or not key) and tok:
        if tok.startswith("{"):
            try:
                j = json.loads(tok)
                username = username or j.get("username", "").strip()
                key = key or j.get("key", "").strip()
            except Exception:
                pass
        elif ":" in tok:
            u, k = tok.split(":", 1)
            username = username or u.strip()
            key = key or k.strip()

    if not username or not key:
        raise RuntimeError(
            "❌ يجب إضافة KAGGLE_USERNAME و KAGGLE_KEY في GitHub Secrets "
            "(من إعدادات حسابك في Kaggle -> API -> Create New Token)."
        )

    os.environ["KAGGLE_USERNAME"] = username
    os.environ["KAGGLE_KEY"] = key

    k_dir = Path.home() / ".kaggle"
    k_dir.mkdir(parents=True, exist_ok=True)
    k_json = k_dir / "kaggle.json"
    k_json.write_text(json.dumps({"username": username, "key": key}), encoding="utf-8")
    os.chmod(k_json, 0o600)
    return username


def _ensure_kaggle_cli():
    if shutil.which("kaggle"):
        return
    print("📦 تثبيت أداة kaggle CLI...", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "kaggle"], check=True, timeout=120)


def _pick_batch(manifest: dict, bank_state: dict, limit: int) -> list[dict]:
    existing = bank_state.get("clips", {})
    items = manifest.get("items", [])

    # ترتيب الأولوية: 1) مؤثرات مشتركة -> 2) عوالم مشتركة -> 3) بورتريهات وحركة الأطفال -> 4) عوالم الأنبياء -> 5) عناصر قصص الأطفال
    def _priority(it: dict) -> tuple[int, int]:
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        if sc == "shared" and kd == "overlay":
            return (0, 0)
        if sc == "shared" and kd == "world":
            return (1, 0)
        if kd == "char_portrait":
            return (2, 0)
        if kd == "char_action":
            return (3, 0)
        if sc == "prophets":
            return (4, 0)
        return (5, 0)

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
    sync_added = telegram_bank.sync_from_bot_updates()
    if sync_added:
        print(f"🔄 تمت مزامنة +{sync_added} شريحة جديدة من تلجرام.", flush=True)

    manifest = bank_manifest.build_manifest()
    bank_state = telegram_bank.load_bank_state()
    batch = _pick_batch(manifest, bank_state, BATCH_SIZE)

    if not batch:
        print("🎉 مبروك! كل شرائح الكتالوج مخزنة وجاهزة بالفعل في بنك تلجرام!", flush=True)
        return

    print(f"📦 الدفعة المختارة للتوليد على Kaggle ({len(batch)} شرائح):", flush=True)
    for it in batch:
        print(f"   • #{it['tag']} ({it['scope']} / {it['kind']})", flush=True)

    username = _setup_kaggle_auth()
    _ensure_kaggle_cli()

    work = Path(tempfile.mkdtemp(prefix="kg_bank_"))
    try:
        kdir = _build_kernel_dir(work, username, batch)
        kernel_ref = f"{username}/{KERNEL_SLUG}"

        print(f"🚀 دفع المهمة الخاصة إلى Kaggle: {kernel_ref} ...", flush=True)
        push_res = subprocess.run(
            ["kaggle", "kernels", "push", "-p", str(kdir)],
            capture_output=True, text=True, timeout=120,
        )
        print(push_res.stdout.strip(), flush=True)
        if push_res.returncode != 0:
            raise RuntimeError(f"❌ فشل دفع مهمة Kaggle:\n{push_res.stderr}")

        start_ts = time.time()
        final_status = "unknown"
        while (time.time() - start_ts) < MAX_WAIT_SEC:
            time.sleep(POLL_INTERVAL_SEC)
            st_res = subprocess.run(
                ["kaggle", "kernels", "status", kernel_ref],
                capture_output=True, text=True, timeout=60,
            )
            out_txt = (st_res.stdout or st_res.stderr or "").strip()
            low = out_txt.lower()
            elapsed = int(time.time() - start_ts)
            print(f"   ⏳ [{elapsed}s] حالة Kaggle: {out_txt}", flush=True)

            if "complete" in low:
                final_status = "complete"
                break
            if any(bad in low for bad in ("error", "cancel")):
                final_status = "error"
                break

        out_dir = work / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["kaggle", "kernels", "output", kernel_ref, "-p", str(out_dir)],
            capture_output=True, text=True, timeout=180,
        )

        rec_file = out_dir / "kaggle_uploaded.json"
        if rec_file.exists():
            recs = json.loads(rec_file.read_text(encoding="utf-8"))
            added = telegram_bank.merge_uploaded_records(recs)
            print(f"✅ تم استيراد +{added} شريحة جديدة إلى state/telegram_bank.json!", flush=True)
        else:
            # محاولة مزامنة التحديثات من تلجرام مباشرة كخيار احتياطي
            added_sync = telegram_bank.sync_from_bot_updates()
            print(f"ℹ️ لم يُعثر على kaggle_uploaded.json؛ تمت المزامنة المباشرة: +{added_sync}", flush=True)

        if final_status == "error":
            log_files = list(out_dir.glob("*.log"))
            if log_files:
                print("📄 آخر أسطر من سجل Kaggle:", flush=True)
                print(log_files[0].read_text(encoding="utf-8", errors="ignore")[-1200:], flush=True)
            raise RuntimeError("❌ توقفت مهمة Kaggle بخطأ؛ راجع السجل أعلاه.")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
