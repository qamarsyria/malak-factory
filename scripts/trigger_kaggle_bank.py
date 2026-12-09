#!/usr/bin/env python3
"""
scripts/trigger_kaggle_bank.py
==============================
المشغل المتكامل على Kaggle GPU (بدون تعارض مع المتصفح وبدون ضياع دور الطابور):
- يستخدم Slug مخصصاً للـ API (malak-factory-bank-api) لمنع التصادم مع أي جلسة متصفح.
- يتخصص أولاً في الشرائح التي تحتاج الذكاء الاصطناعي (جهنم، الكفار المعذبين، يأجوج ومأجوج،
  سفينة نوح، جيش فرعون، قارون، المعجزات) حتى لا يكرر عمل المصنع المباشر.
- يدفع دفعة متجانسة داخل جلسة GPU واحدة (تولّد وترفع شريحة تلو الأخرى بتقارير حية فورية)
  لتفادي دخول طابور كاجل 4 مرات منفصلة.
- يحفظ دور الطابور إن تأخر، ويراقب الجلسة لحظياً بمجرد بدء التنفيذ.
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

BATCH_SIZE = max(1, min(6, int(os.getenv("KAGGLE_BANK_BATCH_SIZE", "4"))))
BATCH_MODE = os.getenv("KAGGLE_BATCH_MODE", "auto").strip().lower()
FORCE_RESET_STUCK = os.getenv("KAGGLE_FORCE_RESET", "0").strip().lower() in ("1", "true", "yes")
WAIT_FOR_COMPLETION = os.getenv("KAGGLE_WAIT", "1").strip().lower() not in ("0", "false", "no")

POLL_INTERVAL_SEC = 25
QUEUE_GRACE_SEC = int(os.getenv("KAGGLE_QUEUE_GRACE_SEC", "600"))          # ينتظر 10 د فإن لم يبدأ يحفظ الدور ويخرج
RUN_BUDGET_SEC = int(os.getenv("KAGGLE_RUN_BUDGET_SEC", "2700"))           # 45 دقيقة سقف آمن داخل GitHub Actions
STALE_RUNNING_SEC = int(os.getenv("KAGGLE_STALE_RUNNING_SEC", "3300"))     # 55 دقيقة
STALE_QUEUED_SEC = int(os.getenv("KAGGLE_STALE_QUEUED_SEC", "10800"))      # 3 ساعات قبل اعتبار الطابور ميتاً
MAX_ROTATIONS = 2

BASE_KERNEL_SLUG = os.getenv("KAGGLE_KERNEL_SLUG", "malak-factory-bank-api").strip().lower()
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

# الشرائح التي تعتمد على AI وتخصّ كاجل أولاً (غير متوفرة بدقة قرآنية على مواقع الستوك)
AI_ONLY_WRATH_PRIORITY = [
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
    "islamic_ababil_elephant",
    "islamic_yunus_whale",
    "islamic_khandaq_trench",
    "islamic_hud_wind",
    "islamic_lut_upside_stones",
    "islamic_sea_parting",
    "islamic_moon_splitting",
    "islamic_earthquake_earth_split",
    "islamic_mountains_crumbling",
    "islamic_kingdom_ruins_collapse",
    "islamic_okhdood_trench",
]

# وسوم تتوفر مجاناً وبجودة ممتازة عبر المصنع المباشر (تُؤخَّر في كاجل لآخر الأولوية)
STOCK_COVERED_TAGS = {
    "islamic_volcano_eruption", "world_volcano_canyon", "islamic_hellfire_warning",
    "islamic_thunderstorm_saiqah", "islamic_tsunami_boiling_seas",
    "islamic_saba_gardens_dam", "islamic_super_tornado_hurricane",
    "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm",
    "islamic_cosmic_explosion", "islamic_stars_planets_collision",
    "islamic_solar_flare_collapse", "islamic_desert_spring",
    "islamic_ayyub_healing_spring", "islamic_adam_clay_garden",
    "islamic_ibrahim_stars_moon_sun", "islamic_quran_night_qadr",
    "islamic_yusuf_egypt_granaries", "islamic_uhud_mountain_archers",
    "islamic_hudaybiyyah_tree_oath", "islamic_fire_to_roses",
    "islamic_paradise_gates", "islamic_angels_light",
    "world_enchanted_forest", "world_crystal_waterfall", "world_desert_oasis",
    "world_desert_sunrise", "world_ocean_day", "world_ocean_night",
    "world_starry_aurora", "world_mosque_courtyard", "world_tasbih_beads",
    "world_lantern_courtyard", "world_fruit_orchard", "world_golden_wheat",
    "world_rainy_mist", "world_calm_river", "world_library_sunlit",
    "story_ant_leaf", "story_hoopoe_flight", "story_whale_ocean",
    "story_elephants_valley", "story_crow_hillside", "story_kitten_fountain",
    "story_songbirds_garden", "story_dog_oasis", "story_sheep_meadow",
    "story_camel_canyon", "story_wooden_boat", "story_fruit_picnic",
    "romance_puddle_lanterns", "romance_rose_arch_rain",
}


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

    # الانتقال النظيف إلى الـ Slug المخصص للـ API
    if not str(base.get("active_slug") or "").startswith(BASE_KERNEL_SLUG):
        base["active_slug"] = BASE_KERNEL_SLUG
        base["pushed_at"] = 0
        base["first_seen_at"] = 0
        base["rotation_count"] = 0
        base["last_tags"] = []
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
        actions.append("توقفت الجلسة؛ إعادة الجدولة")
    else:
        actions.append("تسجيل الخطأ وإعادة المحاولة")

    if "queued" not in low and "cancel" not in low:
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
        snippet = log_text[-800:] if log_text else "(لم يُنتج كاجل سجل أخطاء)"
        _send_tg_report(
            f"🩺 [تشخيص Kaggle] ✅ وصل: {len(succeeded)} | ❌ لم يصل: {', '.join('#'+t for t in missing)}\n"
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
                _send_tg_report(f"📥 [مزامنة Kaggle] استُلمت +{added} شريحة جديدة إلى فهرس المستودع.")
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
            print(f"🧹 تم حذف الجلسة ({kernel_ref}): {out}", flush=True)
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
            _send_tg_report(f"🛠️ [المعالج الذاتي] الجلسة {kernel_ref} في {'RUNNING' if is_running else 'QUEUED'} ({reason}). جاري الإنقاذ والإزالة...")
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


def _pick_batch(manifest: dict, bank_state: dict, dispatch: dict, limit: int, mode: str = "auto") -> list[dict]:
    existing = bank_state.get("clips", {})
    pending = [
        it for it in manifest.get("items", [])
        if it.get("tag")
        and not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))
        and it.get("tag") not in existing
    ]
    if not pending:
        return []

    if mode == "miracles":
        filtered = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")]
        pending = filtered or pending
    elif mode == "overlay":
        filtered = [it for it in pending if it.get("kind") == "overlay"]
        pending = filtered or pending
    elif mode == "wrath":
        wrath_keys = ("hellfire", "zaqqum", "ark_flood", "yajuj", "pharaoh", "qarun", "earthquake", "volcano", "tsunami", "tornado", "thunder")
        filtered = [it for it in pending if any(k in str(it.get("tag", "")).lower() for k in wrath_keys)]
        pending = filtered or pending

    fail_counts = dispatch.get("fail_counts") or {}

    def _priority(it: dict) -> tuple[int, int, str]:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        fails = int(fail_counts.get(tg, 0))
        quarantine = 1 if fails >= 3 else 0

        if tg in AI_ONLY_WRATH_PRIORITY:
            rank = AI_ONLY_WRATH_PRIORITY.index(tg)
        elif tg.startswith("world_miracle_"):
            rank = 30
        elif sc == "islamic" and tg not in STOCK_COVERED_TAGS:
            rank = 35
        elif kd == "overlay":
            rank = 45
        elif kd == "char_portrait":
            rank = 55
        elif tg not in STOCK_COVERED_TAGS:
            rank = 65
        else:
            rank = 90
        return (quarantine, rank, tg)

    pending.sort(key=_priority)

    first_is_i2v = pending[0].get("kind") in ("char_portrait", "char_action")
    if first_is_i2v:
        homogeneous = [it for it in pending if it.get("kind") in ("char_portrait", "char_action")]
    else:
        homogeneous = [it for it in pending if it.get("kind") not in ("char_portrait", "char_action")]

    return (homogeneous or pending)[:limit]


def _build_kernel_dir(work: Path, username: str, slug: str, batch: list[dict], adaptive: dict) -> Path:
    kdir = work / "kernel"
    kdir.mkdir(parents=True, exist_ok=True)

    worker_src = _REPO_ROOT / "scripts" / "kaggle_bank_worker.py"
    code = worker_src.read_text(encoding="utf-8")

    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    rep_cid = bank_cid or (os.getenv("TELEGRAM_REPORT_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()

    runtime_payload = {
        "tasks": batch,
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
        ["kaggle", "kernels", "push", "-p", str(kdir), "-t", "3600", "--accelerator", "NvidiaTeslaT4"],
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
        if not any(flag in err_low for flag in ("unrecognized arguments", "no such option", "accelerator", "-t")):
            return res
    return last_res


def _monitor_active_kernel(kernel_ref: str, dispatch: dict, run_t0: float, queue_grace_sec: int) -> str:
    """
    يراقب الجلسة بعد الدفع:
    - لو ظلت QUEUED بعد مهلة الحماية، لا يحذفها (يحفظ الدور في الطابور!) ويعيد 'queued_preserved'.
    - لو دخلت RUNNING، يتابعها لحظياً حتى COMPLETE أو ERROR ويعيد 'finished'.
    """
    wait_start = time.time()
    last_status = ""
    entered_running = False

    while (time.time() - run_t0) < RUN_BUDGET_SEC:
        time.sleep(POLL_INTERVAL_SEC)
        st_res = subprocess.run(["kaggle", "kernels", "status", kernel_ref], capture_output=True, text=True, timeout=60)
        out_txt = (st_res.stdout or st_res.stderr or "").strip()
        low = out_txt.lower()
        if out_txt != last_status:
            print(f"   ⏱️ ({(time.time()-wait_start)/60:.1f} د) -> {out_txt}", flush=True)
            last_status = out_txt

        if any(k in low for k in ("complete", "error", "cancel")):
            log_txt = _rescue_kernel_artifacts(kernel_ref)
            telegram_bank.sync_from_bot_updates(prune_deleted=False)
            _verify_last_batch_delivery(dispatch, out_txt, log_txt)
            dispatch["pushed_at"] = 0
            dispatch["first_seen_at"] = 0
            _save_dispatch(dispatch)
            return "finished_error" if ("error" in low or "cancel" in low) else "finished_ok"

        if "running" in low:
            entered_running = True
        elif "queued" in low and (not entered_running) and (time.time() - wait_start) >= queue_grace_sec:
            _send_tg_report(
                f"⏳ [Kaggle] الدفعة لا تزال في طابور كاجل (QUEUED) — تم حفظ دورها ولن تُحذف كي لا يضيع الدور.\n"
                f"📌 ستبدأ تلقائياً فور توفر GPU، وسنستلم نتائجها في المراجعة القادمة (أو بمجرد انتهائها)."
            )
            return "queued_preserved"

    return "budget_reached"


def main():
    run_t0 = time.time()
    username = _setup_kaggle_auth()
    dispatch = _load_dispatch()
    active_slug = (dispatch.get("active_slug") or BASE_KERNEL_SLUG).strip().lower()
    kernel_ref = f"{username}/{active_slug}"

    sync_added = telegram_bank.sync_from_bot_updates(prune_deleted=True)
    if sync_added:
        _send_tg_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة جديدة من القناة.")

    kaggle_state, age_sec = _inspect_and_heal_kaggle(kernel_ref, dispatch)
    manifest = _build_merged_manifest()

    if kaggle_state in ("running", "queued"):
        age_mins = int(age_sec / 60)
        if kaggle_state == "queued":
            _send_tg_report(
                f"⏳ [Kaggle] الجلسة السابقة تحفظ دورها في الطابور منذ {age_mins} دقيقة (فحص سريع 5 د)..."
            )
            res = _monitor_active_kernel(kernel_ref, dispatch, run_t0, queue_grace_sec=300)
        else:
            _send_tg_report(
                f"🎬 [Kaggle] الجلسة السابقة قيد التنفيذ الفعلي (RUNNING) منذ {age_mins} د — متابعة حية حتى التسليم..."
            )
            res = _monitor_active_kernel(kernel_ref, dispatch, run_t0, queue_grace_sec=QUEUE_GRACE_SEC)
        if res in ("queued_preserved", "budget_reached"):
            return

    elif kaggle_state == "stale_delete_failed":
        rot = int(dispatch.get("rotation_count") or 0)
        if rot < MAX_ROTATIONS:
            rot += 1
            active_slug = f"{BASE_KERNEL_SLUG}-r{rot}"
            kernel_ref = f"{username}/{active_slug}"
            dispatch["rotation_count"] = rot
            _send_tg_report(f"🔄 تعذر حذف القديم، الانتقال تلقائياً إلى Slug جديد: {active_slug}")
        else:
            _send_tg_report(f"❌ تعذر حذف الجلسة العالقة وبلغنا حد التدوير ({rot}/{MAX_ROTATIONS}).")
            return
    elif kaggle_state in ("healed", "idle"):
        if active_slug != BASE_KERNEL_SLUG:
            active_slug = BASE_KERNEL_SLUG
            kernel_ref = f"{username}/{active_slug}"
        dispatch["rotation_count"] = 0

    while (time.time() - run_t0) < (RUN_BUDGET_SEC - 900):
        bank_state = telegram_bank.load_bank_state()
        batch = _pick_batch(manifest, bank_state, dispatch, BATCH_SIZE, mode=BATCH_MODE)
        if not batch:
            _send_tg_report("🎉 [البنك] مبروك! كل شرائح الكتالوج مخزنة وجاهزة بالفعل في بنك تلجرام!")
            break

        tags_str = " ، ".join(f"#{it['tag']}" for it in batch)
        adap = dispatch["adaptive"]
        work = Path(tempfile.mkdtemp(prefix="kg_bank_"))
        try:
            kdir = _build_kernel_dir(work, username, active_slug, batch, adap)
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
                _send_tg_report(f"❌ [Kaggle] فشل دفع الدفعة ({kernel_ref}):\n{err_txt[:500]}")
                if any(k in err_txt.lower() for k in ("maximum", "concurrent", "limit")):
                    break
                raise RuntimeError(f"❌ فشل دفع مهمة Kaggle:\n{err_txt}")

            dispatch.update({
                "active_slug": active_slug,
                "pushed_at": int(time.time()),
                "first_seen_at": int(time.time()),
                "last_tags": [it["tag"] for it in batch],
            })
            _save_dispatch(dispatch)

            _send_tg_report(
                f"📤 [Kaggle API] تم دفع دفعة ({len(batch)} شرائح AI متتالية داخل نفس الجلسة):\n"
                f"{tags_str}\n"
                f"📊 المخزن: {len(bank_state.get('clips', {}))}/{manifest.get('total_clips', 0)} | الرصيد: {_get_kaggle_quota_text()}\n"
                f"🔗 https://www.kaggle.com/code/{kernel_ref}"
            )

            if not WAIT_FOR_COMPLETION:
                break

            res = _monitor_active_kernel(kernel_ref, dispatch, run_t0, queue_grace_sec=QUEUE_GRACE_SEC)
            if res != "finished_ok":
                break
        finally:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
