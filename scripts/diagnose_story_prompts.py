#!/usr/bin/env python3
"""
scripts/diagnose_story_prompts.py
=================================
ملف تشخيصي واحد (Dry-Run) يكشف مصدر أي شرائح في البنك ويحاكي فهم القصة وأوامر الرسم.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))


def _send_tg_summary(text: str):
    tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    for k in ("TELEGRAM_REPORT_CHAT_ID", "TELEGRAM_CHAT_ID", "TELEGRAM_BANK_CHAT_ID"):
        cid = (os.getenv(k) or "").strip()
        if tok and cid:
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{tok}/sendMessage",
                    json={"chat_id": cid, "text": text[:3900], "disable_web_page_preview": True},
                    timeout=15,
                )
                if r.status_code == 200 and r.json().get("ok"):
                    return
            except Exception:
                pass


def build_diverse_test_episode() -> dict:
    return {
        "story_id": "diag-diverse-test",
        "title": "من آيات الله في الخلق والقصص: الجان والأنبياء والعبر",
        "era": "عصور الأنبياء وما قبل خلق آدم",
        "series": "اختبار الفهم العميق",
        "segments": [
            {
                "type": "narration",
                "chunks": [
                    {
                        "text": "خلق الله الجان من قبل آدم من نار السموم الحارة في أرض قاحلة صامتة قبل أن تطأها قدم بشر، يسبحون في أرجاء الأرض الخالية بين الجبال الصخرية السوداء.",
                        "duration": 12.0,
                    }
                ],
            },
            {
                "type": "quran",
                "surah": 78,
                "surah_name": "النبأ",
                "chunks": [
                    {
                        "surah": 78,
                        "ayah_numbers": [6, 7],
                        "text": "أَلَمْ نَجْعَلِ الْأَرْضَ مِهَادًا وَالْجِبَالَ أَوْتَادًا",
                        "_plain_ar": "ألم نجعل الأرض مهادا والجبال أوتادا",
                        "duration": 13.0,
                    }
                ],
            },
            {
                "type": "narration",
                "chunks": [
                    {
                        "text": "وسار موسى بأهله في ليل سيناء البارد حتى أبصر من جانب الطور ناراً تشتعل في شجرة خضراء في الوادي المقدس طوى دون أن تحترق ورقة واحدة.",
                        "duration": 12.0,
                    }
                ],
            },
            {
                "type": "narration",
                "chunks": [
                    {
                        "text": "إن الصبر عند الشدائد يثبت القلب على اليقين، ومن توكل على الله كفاه وفتح له أبواب الفرج من حيث لا يحتسب.",
                        "duration": 11.0,
                    }
                ],
            },
            {
                "type": "quran",
                "surah": 11,
                "surah_name": "هود",
                "chunks": [
                    {
                        "surah": 11,
                        "ayah_numbers": [42],
                        "text": "وَهِيَ تَجْرِي بِهِمْ فِي مَوْجٍ كَالْجِبَالِ",
                        "_plain_ar": "وهي تجري بهم في موج كالجبال",
                        "duration": 13.0,
                    }
                ],
            },
            {
                "type": "narration",
                "chunks": [
                    {
                        "text": "أما الكافرون الطغاة فمصيرهم إلى جهنم السوداء المظلمة ذات الشرر كالقصر والدخان الكثيف والقيود الحديدية المحرقة جزاء كفرهم وتكبرهم.",
                        "duration": 12.0,
                    }
                ],
            },
        ],
    }


def main():
    lines: list[str] = []

    def log(s: str = ""):
        print(s, flush=True)
        lines.append(s)

    log("=" * 72)
    log("🔍 تقرير فحص فهم القصة وأوامر الرسم (Dry-Run — بدون توليد صور/فيديو)")
    log("=" * 72)

    hf_raw = os.getenv("HF_TOKENS", "") or os.getenv("HF_TOKEN", "")
    gem_raw = os.getenv("GEMINI_API_KEYS", "") or os.getenv("GEMINI_API_KEY", "")
    gem_cnt = len([x for x in re.split(r"[\s,;]+", gem_raw) if len(x) > 15])
    hf_cnt = len([x for x in re.split(r"[\s,;]+", hf_raw) if x.strip()])
    has_deapi = bool((os.getenv("DEAPI_API_KEY") or "").strip())
    has_pxl = bool((os.getenv("PEXELS_API_KEY") or "").strip())
    has_pb = bool((os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or "").strip())
    allow_stock_env = os.getenv("ALLOW_STOCK_FALLBACK", "غير مضبوط (الافتراضي)")

    log(f"🔑 مفاتيح Gemini: {gem_cnt} | 🤗 توكنات HF: {hf_cnt} | DEAPI: {has_deapi}")
    log(f"🎞️ PEXELS: {has_pxl} | PIXABAY: {has_pb} | ALLOW_STOCK_FALLBACK={allow_stock_env}")

    import telegram_bank
    ch_info = telegram_bank.inspect_bank_channel()
    log(f"📡 قناة البنك الفعلية (TELEGRAM_BANK_CHAT_ID): '{ch_info['title']}' (@{ch_info['username']}) | pinned_index={ch_info['has_pinned_index']} ({ch_info['pinned_name']})")

    if os.getenv("RESET_TELEGRAM_BANK") == "1":
        telegram_bank.reset_bank_completely()
        log("🧹 تم تنفيذ RESET_TELEGRAM_BANK=1: فك التثبيت وتصفير الفهرس والتحديثات!")

    import cinema_engine
    ua = cinema_engine.UA_HEADER.get("User-Agent", "")
    log(f"✅ cinema_engine: CINEMA_AVAILABLE={cinema_engine.CINEMA_AVAILABLE} | {ua}")

    bank_state = cinema_engine._sync_bank_once()
    clips = bank_state.get("clips") or {}
    total_versions = sum(len(v) if isinstance(v, list) else 1 for v in clips.values())
    log(f"📦 حالة بنك تلجرام الحالية: {len(clips)} وسم | إجمالي النسخ: {total_versions}")

    pool, breaker, models = cinema_engine._get_gemini_pool_and_models()
    models_str = ", ".join(models) if models else "لا يوجد!"
    log(f"🤖 نماذج Gemini المكتشفة ({len(models)}): {models_str}")

    gemini_calls = []
    orig_call_gemini = cinema_engine._call_gemini_json

    def _spy_gemini(parts, timeout=45, max_tokens=4096, **kwargs):
        res = orig_call_gemini(parts, timeout=timeout, max_tokens=max_tokens, **kwargs)
        gemini_calls.append({
            "ok": bool(res),
            "think": kwargs.get("think", False),
            "keys": list(res.keys()) if isinstance(res, dict) else [],
            "raw_sample": json.dumps(res, ensure_ascii=False)[:600] if res else "None (FAILED -> FALLBACK!)",
        })
        return res

    cinema_engine._call_gemini_json = _spy_gemini

    test_ep = build_diverse_test_episode()
    log("\n" + "-" * 72)
    log("🧠 تشغيل plan_episode_shots على القصة المتنوعة...")
    plan = cinema_engine.plan_episode_shots(test_ep, audio_path=None)

    log(f"\n📡 ملخص استدعاءات Gemini ({len(gemini_calls)} استدعاء):")
    for idx, gc in enumerate(gemini_calls, 1):
        status = "✅ نجح" if gc["ok"] else "❌ فشل (سقط إلى Fallback!)"
        log(f"  [{idx}] {status} | think={gc['think']} | keys={gc['keys']}")
        log(f"      مقتطف الرد: {gc['raw_sample']}")

    log("\n" + "=" * 72)
    log("🎯 تحليل كل شريحة وما سيُرسل لمحركات الرسم والتحريك:")
    log("=" * 72)
    log(f"🌍 episode_anchor: {plan.get('episode_anchor', '')}")
    log(f"📖 holistic_summary: {plan.get('holistic_summary', '')}")

    seen_bank_tags = []
    for seg_idx, seg in enumerate(test_ep["segments"]):
        stype = seg["type"]
        for c_idx, ch in enumerate(seg["chunks"]):
            ck = f"{seg_idx}_{c_idx}"
            shots = plan["chunks"].get(ck, [])
            log(f"\n📌 المقطع [{ck}] ({stype} | {ch['duration']}ث): {ch['text']}")
            for s_idx, sh in enumerate(shots):
                mood = sh.get("mood", "ancient_civilization")
                allow_h = bool(sh.get("allow_humans", False))
                allow_a = bool(sh.get("allow_animals", False))
                expected_scene = str(sh.get("prompt_en", ""))
                style_suffix = cinema_engine.CINEMATIC_HUMAN_STYLE if allow_h else cinema_engine.STYLE_BY_MOOD.get(mood, "")
                full_draw_prompt = f"{expected_scene}, {style_suffix}"
                neg = cinema_engine.SHARIA_NEGATIVE_BASE
                if not allow_a:
                    neg = cinema_engine.NO_ANIMALS_NEGATIVE + neg
                if not allow_h:
                    neg = cinema_engine.NO_HUMANS_NEGATIVE + neg

                bts = sh.get("bank_tags") or []
                dtag = sh.get("draw_tag", "")
                matched_in_bank = [t for t in [*bts, dtag] if t and t in clips]
                dup_flag = [t for t in matched_in_bank if t in seen_bank_tags]
                seen_bank_tags.extend(matched_in_bank)
                warn_dup = "⚠️ مكررة!" if dup_flag else ""
                motion_val = sh.get("motion_en", "(غير موجود)")

                log(f"  ├─ لقطة #{s_idx} ({sh.get('duration')}ث | {sh.get('shot_type')} | {sh.get('camera_move')} | mood={mood} | sfx={sh.get('sfx_type')})")
                log(f"  │  • draw_tag={dtag} | bank_tags={bts} | موجودة بالبنك={matched_in_bank} {warn_dup}")
                log(f"  │  • 📝 أمر الرسم: {full_draw_prompt}")
                log(f"  │  • 🎬 أمر التحريك: {motion_val}")

    out_dir = _REPO_ROOT / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "prompt_diagnosis_report.txt").write_text("\n".join(lines), encoding="utf-8")

    gem_ok = sum(1 for g in gemini_calls if g["ok"])
    gem_fail = sum(1 for g in gemini_calls if not g["ok"])
    _send_tg_summary(
        f"🔍 [تشخيص الفهم وأوامر الرسم]\n"
        f"• القناة: {ch_info['title']} | pinned_index={ch_info['has_pinned_index']}\n"
        f"• البنك بعد المزامنة: {len(clips)} وسم ({total_versions} نسخة)\n"
        f"• Gemini: ✅ {gem_ok} | ❌ {gem_fail}"
    )


if __name__ == "__main__":
    main()
