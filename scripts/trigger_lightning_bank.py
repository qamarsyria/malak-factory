#!/usr/bin/env python3
"""
scripts/trigger_lightning_bank.py
=================================
المشغل التلقائي الكامل عبر GitHub Actions -> Lightning AI GPU:
- بدون بطاقة بنكية وبدون طابور انتظار.
- يبدأ أولاً على CPU المجاني ($0/ساعة) لتحديث المستودع وتجهيز البيئة.
- ينتقل إلى GPU (T4 أو L4) لتشغيل scripts/continuous_bank_worker.py تلقائياً.
- يرفع الشرائح المتتالية لتلجرام ثم يوقف الكرت (studio.stop) فوراً لتوفير الرصيد المجاني.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
import time
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import bank_manifest
import telegram_bank

try:
    import bank_extra_catalog
except Exception:
    bank_extra_catalog = None

BATCH_SIZE = max(1, min(15, int(os.getenv("LIGHTNING_BATCH_SIZE", "6"))))
INCLUDE_CHARS = os.getenv("LIGHTNING_INCLUDE_CHARS", "0").strip().lower() in ("1", "true", "yes")
STUDIO_NAME = os.getenv("LIGHTNING_STUDIO_NAME", "malak-bank-studio").strip()
MACHINE_TYPE = os.getenv("LIGHTNING_MACHINE", "T4").strip().upper()
REPO_URL = os.getenv("GITHUB_REPO_URL", "").strip()
if not REPO_URL:
    repo_slug = os.getenv("GITHUB_REPOSITORY", "").strip()
    REPO_URL = f"https://github.com/{repo_slug}.git" if repo_slug else "https://github.com/qamarsyria/malak-factory.git"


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


def _count_pending() -> tuple[int, int]:
    manifest = bank_manifest.build_manifest()
    items = list(manifest.get("items", []))
    if bank_extra_catalog is not None:
        seen = {it.get("tag") for it in items if it.get("tag")}
        for extra in bank_extra_catalog.get_extra_items():
            tg = extra.get("tag")
            if tg and tg not in seen:
                items.append(extra)
                seen.add(tg)
    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    pending = [it for it in items if it.get("tag") not in existing]
    return len(pending), len(items)


def main():
    user = os.getenv("LIGHTNING_AI_USERNAME", "").strip()
    user_id = os.getenv("LIGHTNING_USER_ID", "").strip()
    api_key = os.getenv("LIGHTNING_API_KEY", "").strip()
    teamspace = os.getenv("LIGHTNING_TEAMSPACE", "").strip()

    if not api_key or not user_id:
        raise RuntimeError("❌ يجب إضافة LIGHTNING_USER_ID و LIGHTNING_API_KEY (و LIGHTNING_AI_USERNAME) في GitHub Secrets.")

    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    rep_cid = (os.getenv("TELEGRAM_REPORT_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or bank_cid).strip()
    hf_tok = os.getenv("HF_TOKEN", "").strip()

    # مزامنة أي شرائح مرفوعة مسبقاً من تلجرام قبل البدء
    sync_before = telegram_bank.sync_from_bot_updates()
    if sync_before:
        _send_tg_report(f"🔄 [تلجرام] تمت مزامنة +{sync_before} شريحة من الفهرس المثبّت.")

    pending_cnt, total_cnt = _count_pending()
    if pending_cnt == 0:
        _send_tg_report("🎉 [البنك] كل الشرائح مكتملة ومرفوعة بالفعل في تلجرام!")
        return

    from lightning_sdk import Machine, Studio

    studio_kwargs = {"name": STUDIO_NAME, "create_ok": True}
    if teamspace:
        studio_kwargs["teamspace"] = teamspace
    elif user:
        studio_kwargs["user"] = user

    gpu_machine = getattr(Machine, MACHINE_TYPE, Machine.T4)

    _send_tg_report(
        f"⚡ [GitHub -> Lightning AI] تشغيل الاستوديو ({STUDIO_NAME}) تلقائياً بدون طابور...\n"
        f"📦 المتبقي: {pending_cnt}/{total_cnt} | الدفعة: {BATCH_SIZE} شرائح | الكرت: {MACHINE_TYPE}"
    )

    studio = Studio(**studio_kwargs)
    t_start = time.time()

    try:
        # 1) التجهيز على CPU المجاني ($0/ساعة) للحفاظ على رصيد الـ GPU كاملاً
        studio.start(Machine.CPU)

        repo_name = REPO_URL.rstrip("/").split("/")[-1].removesuffix(".git")
        setup_cmd = (
            f"if [ ! -d {shlex.quote(repo_name)} ]; then "
            f"git clone {shlex.quote(REPO_URL)} {shlex.quote(repo_name)}; "
            f"else cd {shlex.quote(repo_name)} && git fetch --all && git reset --hard origin/HEAD; fi"
        )
        out, code = studio.run_with_exit_code(setup_cmd)
        if code != 0:
            raise RuntimeError(f"فشل سحب المستودع داخل Lightning:\n{out[-800:]}")

        deps_cmd = (
            "python -c 'import diffusers, transformers, accelerate, bitsandbytes' 2>/dev/null || "
            "pip install -q -U 'diffusers>=0.33.0' 'transformers>=4.46.0' 'accelerate>=0.34.0' "
            "bitsandbytes ftfy sentencepiece imageio-ffmpeg requests"
        )
        out, code = studio.run_with_exit_code(deps_cmd)
        if code != 0:
            raise RuntimeError(f"فشل تثبيت المكتبات على CPU:\n{out[-800:]}")

        # تمرير متغيرات تلجرام بأمان للاستوديو
        env_map = {
            "TELEGRAM_BOT_TOKEN": bot_tok,
            "TELEGRAM_BANK_CHAT_ID": bank_cid,
            "TELEGRAM_REPORT_CHAT_ID": rep_cid,
        }
        if hf_tok:
            env_map["HF_TOKEN"] = hf_tok

        env_loaded_via_sdk = False
        try:
            studio.set_env(env_map)
            env_loaded_via_sdk = True
        except Exception:
            env_loaded_via_sdk = False

        # 2) التبديل إلى كرت GPU الفعلي (بدون طابور) وتشغيل الحلقة التلقائية
        studio.switch_machine(gpu_machine)

        char_flag = "--include-chars" if INCLUDE_CHARS else ""
        if env_loaded_via_sdk:
            run_cmd = (
                f"cd {shlex.quote(repo_name)} && "
                f"python -u scripts/continuous_bank_worker.py --limit {BATCH_SIZE} {char_flag}"
            )
        else:
            env_prefix = " ".join(f"{k}={shlex.quote(v)}" for k, v in env_map.items() if v)
            run_cmd = (
                f"cd {shlex.quote(repo_name)} && "
                f"{env_prefix} python -u scripts/continuous_bank_worker.py --limit {BATCH_SIZE} {char_flag}"
            )

        out, code = studio.run_with_exit_code(run_cmd)
        print((out or "")[-3000:], flush=True)
        if code != 0:
            _send_tg_report(f"⚠️ [Lightning] انتهت الجلسة برمز خروج {code}:\n{(out or '')[-800:]}")

    finally:
        # إيقاف الكرت فوراً بعد الانتهاء لحفظ الرصيد
        try:
            studio.stop()
            print("🛑 تم إيقاف Lightning Studio تلقائياً لحفظ الرصيد.", flush=True)
        except Exception as e:
            print(f"⚠️ تعذر إيقاف الاستوديو تلقائياً: {e}", flush=True)

    # 3) مزامنة الفهرس النهائي من تلجرام إلى state/telegram_bank.json
    sync_after = telegram_bank.sync_from_bot_updates()
    mins = (time.time() - t_start) / 60.0
    rem_cnt, _ = _count_pending()
    _send_tg_report(
        f"✅ [GitHub <- Lightning] اكتملت الدورة التلقائية خلال {mins:.1f} دقيقة.\n"
        f"📥 شرائح جديدة مضافة للفهرس: +{sync_after} | المتبقي الكلي: {rem_cnt}/{total_cnt}"
    )


if __name__ == "__main__":
    main()
