#!/usr/bin/env python3
"""
scripts/auto_bank_factory.py
============================
مصنع شرائح فيديو القصص التلقائي 100% (بدون كاجال وبدون عمل يدوي):
- يرسم صور مفتاح بجودة IMAX 70mm / ARRI Alexa 65 عبر:
  1) HF ZeroGPU (Z-Image-Turbo / FLUX.2-dev / FLUX.2-klein-9B / FLUX.1-dev) مع تدوير كل HF_TOKENS.
  2) Gemini Image (gemini-3.1-flash-image-preview / gemini-2.5-flash-image) مع تدوير GEMINI_API_KEYS.
  3) NVIDIA NIM (FLUX.1-dev) إذا وُجد NVIDIA_API_KEY.
- يفحص الصورة بالـ Vision Guard ثم يحرّكها عبر Wan 2.2 14B MoE على ZeroGPU (24fps + Lanczos).
- يرفع كل شريحة ناجحة لبنك تلجرام ويرسل ملخصاً فورياً على تلجرام.
"""

from __future__ import annotations

import base64
import hashlib
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bank_manifest
import cinema_engine
import telegram_bank

# ترقية قائمة السبيسات لأقوى نماذج الرسم و Wan 2.2 14B السريعة
cinema_engine._DEFAULT_IMAGE_SPACES = [
    "Tongyi-MAI/Z-Image-Turbo",
    "mrfakename/Z-Image-Turbo",
    "black-forest-labs/FLUX.2-dev",
    "black-forest-labs/FLUX.2-klein-9B",
    "black-forest-labs/FLUX.1-dev",
]
cinema_engine._DEFAULT_I2V_SPACES = [
    "dream2589632147/Dream-wan2-2-faster-Pro",
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "linoyts/wan2-2-i2v-rCM",
    "r3gm/wan2-2-fp8da-aoti-preview",
    "hf-Asdqqq/wan2-2-i2v-v3",
    "multimodalart/wan2-1-fast",
]

BATCH_SIZE = max(1, min(6, int(os.getenv("AUTO_BANK_BATCH_SIZE", "3") or "3")))
BATCH_MODE = (os.getenv("AUTO_BANK_MODE", "auto") or "auto").strip().lower()
USE_DEAPI_FB = os.getenv("AUTO_USE_DEAPI", "0") == "1"


def _send_tg_report(text: str):
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    candidates = []
    for k in ("TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "TELEGRAM_BANK_CHAT_ID"):
        v = (os.getenv(k) or "").strip()
        if v and v not in candidates:
            candidates.append(v)

    print(f"📣 {text}", flush=True)
    if not bot_tok or not candidates:
        return
    for cid in candidates:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_tok}/sendMessage",
                json={"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True},
                timeout=15,
            )
            if r.status_code == 200 and r.json().get("ok"):
                return
            print(f"⚠️ Telegram error ({cid}): {r.status_code} {r.text[:150]}", flush=True)
        except Exception as e:
            print(f"⚠️ Telegram exception ({cid}): {str(e)[:100]}", flush=True)


def _call_nvidia_nim_image(prompt: str, out_path: Path) -> bool:
    api_key = (os.getenv("NVIDIA_API_KEY") or "").strip()
    if not api_key:
        return False
    url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "mode": "base", "cfg_scale": 3.5, "width": 768, "height": 1344, "steps": 28, "seed": 42}
    try:
        r = requests.post(url, headers=headers, json=payload, timeout=75)
        if r.status_code == 200:
            arts = r.json().get("artifacts") or []
            if arts and arts[0].get("base64"):
                tmp = out_path.with_suffix(".nv.png")
                tmp.write_bytes(base64.b64decode(arts[0]["base64"]))
                ok = cinema_engine._normalize_generated_image(tmp, out_path, 720, 1280)
                tmp.unlink(missing_ok=True)
                return ok
    except Exception as e:
        print(f"   ⚠️ NVIDIA NIM warning: {str(e)[:90]}", flush=True)
    return False


def _pick_story_batch(manifest: dict, bank_state: dict, limit: int, mode: str) -> list[dict]:
    existing = bank_state.get("clips", {})
    pending = [
        it for it in manifest.get("items", [])
        if it.get("tag") not in existing
        and it.get("kind") == "world"
        and it.get("scope") in ("islamic", "shared")
    ]
    if not pending:
        return []

    wrath_kws = ("wrath", "hellfire", "hell", "fire", "flame", "punish", "storm", "thunder", "flood", "earthquake", "volcano", "tsunami", "غضب", "نار", "جهنم", "عذاب", "طوفان", "زلزال", "صاعقة")
    miracle_kws = ("miracle", "sea", "split", "light", "divine", "moon", "spring", "bush", "ark", "whale", "camel", "معجزة", "نور", "بحر", "انشقاق", "قمر", "زمزم", "سفينة", "ناقة")

    def _matches(it: dict, kws: tuple[str, ...]) -> bool:
        blob = f"{it.get('tag','')} {it.get('prompt_en','')} {it.get('keywords_ar','')}".lower()
        return any(k in blob for k in kws)

    if mode == "wrath":
        f = [it for it in pending if _matches(it, wrath_kws)]
        if f:
            pending = f
    elif mode == "miracles":
        f = [it for it in pending if _matches(it, miracle_kws)]
        if f:
            pending = f
    elif mode == "worlds":
        f = [it for it in pending if it.get("scope") == "shared"]
        if f:
            pending = f

    def _prio(it: dict) -> tuple[int, int]:
        sc = it.get("scope", "shared")
        if sc == "islamic" and _matches(it, miracle_kws):
            return (0, 0)
        if sc == "islamic" and _matches(it, wrath_kws):
            return (1, 0)
        if sc == "islamic":
            return (2, 0)
        return (3, 0)

    pending.sort(key=_prio)
    return pending[:limit]


def _infer_mood(task: dict) -> str:
    blob = f"{task.get('tag','')} {task.get('prompt_en','')}".lower()
    if any(k in blob for k in ("hellfire", "volcano", "earthquake", "tar", "chains", "zaqqum", "qarun", "okhdood", "torment")):
        return "wrath_torment"
    if any(k in blob for k in ("storm", "thunder", "tsunami", "flood", "hurricane", "sandstorm", "ark")):
        return "storm_trial"
    if any(k in blob for k in ("star", "galaxy", "moon", "cosmic", "solar")):
        return "cosmic_awe"
    if any(k in blob for k in ("paradise", "spring", "oasis", "waterfall", "forest", "river", "mosque")):
        return "serenity_quran"
    return "ancient_civilization"


def _build_worldclass_prompt(task: dict, mood: str) -> str:
    raw = str(task.get("prompt_en") or "").strip()
    if "IMAX" in raw and "ARRI" in raw:
        return raw
    style = cinema_engine.STYLE_BY_MOOD.get(mood, cinema_engine.STYLE_BY_MOOD["ancient_civilization"])
    return f"{raw}, {style}"


def main():
    t0 = time.time()
    cinema_engine._check_hf_token_once()
    telegram_bank.sync_from_bot_updates()
    manifest = bank_manifest.build_manifest()
    bank_state = telegram_bank.load_bank_state()

    batch = _pick_story_batch(manifest, bank_state, BATCH_SIZE, BATCH_MODE)
    if not batch:
        _send_tg_report("🎉 [المصنع التلقائي] كل شرائح فيديو القصص مخزنة وجاهزة في بنك تلجرام!")
        return

    tags_str = " ، ".join(f"#{it['tag']}" for it in batch)
    _send_tg_report(f"⚡ [المصنع التلقائي] بدء توليد {len(batch)} شرائح فيديو خارقة:\n{tags_str}")

    work_dir = Path(tempfile.mkdtemp(prefix="auto_bank_"))
    ok_tags: list[str] = []
    fail_notes: list[str] = []

    try:
        for idx, task in enumerate(batch, 1):
            tag = task["tag"]
            mood = _infer_mood(task)
            prompt_en = _build_worldclass_prompt(task, mood)
            neg_prompt = cinema_engine.NO_HUMANS_ADDON + cinema_engine.NO_ANIMALS_ADDON + cinema_engine.NEGATIVE_BY_MOOD.get(mood, "") + cinema_engine.BASE_NEGATIVE
            seed = int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % 2147483000

            kf_path = work_dir / f"kf_{tag}.jpg"
            print(f"\n🎨 [{idx}/{len(batch)}] رسم صورة مفتاح عالمية لـ #{tag}...", flush=True)

            drawn = False
            for attempt in range(2):
                s = seed + attempt * 7919
                if (
                    cinema_engine._call_zerogpu_image(prompt_en, neg_prompt, s, kf_path)
                    or cinema_engine._call_gemini_image(prompt_en, kf_path)
                    or _call_nvidia_nim_image(prompt_en, kf_path)
                    or cinema_engine._call_hf_inference_image(prompt_en, neg_prompt, kf_path)
                ):
                    ok_v, reason = cinema_engine._vision_guard_check(
                        kf_path,
                        allow_humans=False,
                        allow_animals=False,
                        expected_scene=prompt_en,
                        narration_ar=task.get("keywords_ar", ""),
                        require_gemini=False,
                    )
                    if ok_v and not cinema_engine._frames_have_burned_text([kf_path]):
                        drawn = True
                        break
                    print(f"   🛡️ رفض الحارس رسم #{tag} (محاولة {attempt+1}): {reason}", flush=True)
                    kf_path.unlink(missing_ok=True)

            if not drawn:
                # احتياط deAPI فيديو مباشر فقط إذا مفعّل
                if USE_DEAPI_FB:
                    de_mp4 = work_dir / f"de_{tag}.mp4"
                    if cinema_engine._call_deapi_video(prompt_en, seed, de_mp4) and cinema_engine._verify_video_motion(de_mp4):
                        rec = telegram_bank.upload_clip_to_bank(
                            de_mp4,
                            tag=tag,
                            scope=task.get("scope", "islamic"),
                            kind="world",
                            duration=5.0,
                            source="deapi_ltx25",
                            save_state=True,
                            audio_profile=task.get("audio_profile", "none"),
                            origin="ai_drawn",
                            keywords_ar=task.get("keywords_ar", "")[:160],
                        )
                        if rec:
                            ok_tags.append(tag)
                            continue
                fail_notes.append(f"#{tag} (تعذر رسم المفتاح — ربما نفدت حصص ZeroGPU/Gemini المؤقتة)")
                continue

            shot_obj = {
                "mood": mood,
                "prompt_en": prompt_en,
                "narration_ar": task.get("keywords_ar", ""),
                "draw_tag": tag,
                "sfx_type": task.get("audio_profile", "none"),
                "keywords_ar": task.get("keywords_ar", ""),
                "allow_humans": False,
                "allow_animals": False,
            }

            print(f"🎬 [{idx}/{len(batch)}] تحريك #{tag} عبر Wan 2.2 14B...", flush=True)
            vid_mp4 = cinema_engine.try_upgrade_hero_i2v(
                kf_path, shot_obj, f"auto_{tag}", target_dur=4.5, W=720, H=1280, work_dir=work_dir
            )
            if vid_mp4 and vid_mp4.exists():
                # try_upgrade_hero_i2v يرفعها تلقائياً عبر _store_clip_to_bank، ونتأكد من حفظها
                st_now = telegram_bank.load_bank_state()
                if tag not in st_now.get("clips", {}):
                    telegram_bank.upload_clip_to_bank(
                        vid_mp4,
                        tag=tag,
                        scope=task.get("scope", "islamic"),
                        kind="world",
                        duration=4.5,
                        source="auto_wan22",
                        save_state=True,
                        audio_profile=task.get("audio_profile", "none"),
                        origin="ai_drawn",
                        keywords_ar=task.get("keywords_ar", "")[:160],
                    )
                ok_tags.append(tag)
            else:
                fail_notes.append(f"#{tag} (نجح رسم الصورة وتعذر تحريك Wan 2.2)")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    final_st = telegram_bank.load_bank_state()
    mins = (time.time() - t0) / 60.0
    msg = (
        f"🏁 [المصنع التلقائي] انتهى خلال {mins:.1f} دقيقة\n"
        f"✅ تم إنتاج ورفع: {len(ok_tags)} ({', '.join('#'+t for t in ok_tags) or 'لا يوجد'})\n"
        f"📊 رصيد البنك الآن: {len(final_st.get('clips', {}))}/{manifest.get('total_clips', 0)}"
    )
    if fail_notes:
        msg += "\n⚠️ ملاحظات:\n" + "\n".join(fail_notes[:4])
    _send_tg_report(msg)


if __name__ == "__main__":
    main()
