#!/usr/bin/env python3
"""
scripts/auto_bank_factory.py
============================
مصنع شرائح فيديو القصص واليوميات التلقائي 100%:
- يختار المشاهد المدققة شرعياً من bank_manifest.py + مشاهد عالم أفاتار السحري الهادئ لليوميات والأذكار.
- يرسم بأعلى دقة (Z-Image-Turbo / FLUX.2 / Gemini Image / NVIDIA NIM)، يفحصها بالـ Vision Guard،
  ويحرّكها بـ Wan 2.2 14B، ثم يرفعها لبنك تلجرام بكابشن كامل واضح.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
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

AVATAR_STYLE_PROMPT = (
    "Avatar Pandora-inspired photorealistic magical nature cinema still, shot on IMAX 70mm ARRI Alexa 65 lens, "
    "lush hyper-detailed realistic nature with delicate bioluminescent cyan-gold accents and volumetric sunbeams, "
    "serene healing atmosphere, vertical 9:16 portrait composition, 8k raw cinema photograph, no text, no watermark"
)

AVATAR_WORLD_TASKS = [
    {
        "tag": "islamic_avatar_emerald_waterfall_mist",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "waterfall",
        "is_avatar": True,
        "keywords_ar": "شلال زمردي سحري يتدفق وسط غابة خضراء مضيئة بضوء الفجر والضباب",
        "prompt_en": "lush emerald waterfall cascading down moss-covered cliffs into a crystal turquoise lagoon, soft golden morning sunbeams piercing through mist, glowing firefly light motes drifting over water",
    },
    {
        "tag": "islamic_avatar_bioluminescent_forest_stream",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "water_spring",
        "is_avatar": True,
        "keywords_ar": "جدول ماء متلألئ ليلاً وسط غابة سحرية مضيئة بأزهار متوهجة ويراعات ذهبية",
        "prompt_en": "crystal mountain stream flowing smoothly through a tranquil ancient forest at twilight, soft bioluminescent turquoise moss and glowing tiny flowers along the mossy banks, golden fireflies drifting",
    },
    {
        "tag": "islamic_avatar_aurora_crystal_lake",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "water_spring",
        "is_avatar": True,
        "keywords_ar": "بحيرة صافية تعكس الشفق القطبي والنجوم وسط جبال هادئة وضباب ناعم",
        "prompt_en": "mirror-still alpine crystal lake reflecting vibrant emerald-violet aurora borealis and starry night sky, misty mountain silhouettes and softly glowing shoreline pebbles",
    },
    {
        "tag": "islamic_avatar_sunlit_enchanted_grove",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "none",
        "is_avatar": True,
        "keywords_ar": "غابة هادئة بأشعة شمس ذهبية تخترق الضباب وأوراق متوهجة مريحة للنفس",
        "prompt_en": "ancient towering moss-draped trees in a peaceful misty valley, warm volumetric golden sunrays streaming through canopy mist, floating luminous pollen motes in calm air",
    },
    {
        "tag": "islamic_avatar_blossom_canyon_river",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "water_spring",
        "is_avatar": True,
        "keywords_ar": "وادي أزهار وردية هادئ ينساب فيه نهر فيروزي تحت سماء غروب ذهبية",
        "prompt_en": "serene blossom-lined valley with soft pink-gold petals drifting gently over a clear turquoise river, warm pastel sunset sky reflected in calm ripples",
    },
    {
        "tag": "islamic_avatar_glowing_canyon_oasis",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "water_spring",
        "is_avatar": True,
        "keywords_ar": "واحة سحرية صافية بين صخور مغطاة بالنباتات المتوهجة وشلال خفيف",
        "prompt_en": "hidden lush canyon oasis surrounded by hanging vines and softly glowing turquoise spring water under warm twilight mist, tranquil healing nature",
    },
    {
        "tag": "islamic_avatar_starlit_sea_bioluminescence",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "flood",
        "is_avatar": True,
        "keywords_ar": "أمواج بحر هادئة تتلألأ بنور أزرق طبيعي تحت سماء مليئة بالنجوم",
        "prompt_en": "gentle calm ocean waves glowing with soft natural cyan bioluminescence lapping onto a dark serene shore under a crisp milky way starry sky",
    },
    {
        "tag": "islamic_avatar_heavenly_clouds_sunrise",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "wind",
        "is_avatar": True,
        "keywords_ar": "بحر غيوم وردية وذهبية فوق قمم جبلية عالية وقت الشروق الهادئ",
        "prompt_en": "vast sea of luminous rose-gold and ivory clouds drifting slowly around majestic misty mountain peaks bathed in peaceful dawn sunlight",
    },
    {
        "tag": "islamic_avatar_rain_glowing_lotus_pond",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "rain",
        "is_avatar": True,
        "keywords_ar": "قطرات مطر ناعمة على بحيرة زنابق هادئة وسط ضباب وأضواء دافئة",
        "prompt_en": "gentle raindrops creating calm concentric ripples on a serene emerald lotus pond surrounded by misty ferns and warm twilight glow",
    },
    {
        "tag": "islamic_avatar_moonlit_misty_pine_valley",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "wind",
        "is_avatar": True,
        "keywords_ar": "وادي صنوبر ضبابي تحت ضوء القمر الفضي ونجوم متلألئة",
        "prompt_en": "tranquil misty pine valley illuminated by soft silver-blue moonlight and distant starlight, drifting low valley fog over calm dark water",
    },
    {
        "tag": "islamic_avatar_golden_meadow_fireflies",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "none",
        "is_avatar": True,
        "keywords_ar": "مرج أخضر ناعم عند الغسق تتطاير فوقه أنوار اليراعات الهادئة",
        "prompt_en": "velvety emerald meadow and wildflowers at dusk filled with hundreds of warm golden fireflies floating gently through soft evening mist",
    },
    {
        "tag": "islamic_avatar_turquoise_cave_spring",
        "scope": "shared",
        "kind": "world",
        "audio_profile": "water_spring",
        "is_avatar": True,
        "keywords_ar": "ينبوع ماء فيروزي مضيء داخل كهف صخري مفتوح على السماء والأشجار",
        "prompt_en": "open-roof mossy stone grotto illuminated by soft cyan water reflections from a crystal spring pool and sunbeams falling through lush vines above",
    },
]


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
    avatar_pending = [it for it in AVATAR_WORLD_TASKS if it["tag"] not in existing]
    if mode == "avatar":
        return avatar_pending[:limit]

    pending = [
        it for it in manifest.get("items", [])
        if it.get("tag") not in existing
        and it.get("kind") == "world"
        and it.get("scope") in ("islamic", "shared")
    ]
    if not pending:
        return avatar_pending[:limit]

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
            pending = avatar_pending + f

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
    if mode == "auto" and avatar_pending and limit >= 2:
        return [avatar_pending[0]] + pending[:limit - 1]
    return pending[:limit]


def _infer_mood(task: dict) -> str:
    if task.get("is_avatar"):
        return "serenity_quran"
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


def _refine_task_with_camera_lens(task: dict, mood: str) -> tuple[str, str, str, str]:
    base_tag = re.sub(r"[^a-z0-9_]", "_", str(task.get("tag") or "").lower()).strip("_")
    base_ar = str(task.get("keywords_ar") or "").strip()
    base_en = str(task.get("prompt_en") or "").strip()

    if task.get("is_avatar"):
        cam_p = f"{base_en}, {AVATAR_STYLE_PROMPT}"
        mot_p = "slow serene forward camera glide, gentle water and mist flow, softly drifting luminous light motes, keeping landscape stable"
        return base_tag, base_ar, cam_p, mot_p

    prompt = f"""أنت مخرج أفلام وثائقية إسلامية. راجع هذا المشهد لصناعة شريحة فيديو مستقلة عالية الدقة للمخزن:
الوسم الأساسي: "{base_tag}"
الموضوع بالعربي: "{base_ar}"
الوصف الأولي: "{base_en}"

أخرج JSON فيه:
1. detailed_tag: نفس الوسم الأساسي أو نسخة أوضح وأكثر تفصيلاً بالإنجليزية بحروف صغيرة وشرطة سفلية (يصف المشهد بدقة، مثلاً: islamic_musa_sinai_burning_bush_night).
2. scene_ar: جملة عربية واضحة ومفصلة تصف ما في الرسمة بالضبط (تُحفظ تحت الفيديو في تلجرام).
3. camera_prompt_en: وصف بصري مادي تلتقطه عدسة كاميرا سينمائية IMAX 70mm (ممنوع تماماً الكلمات المعنوية مثل miracle/wrath/divine/holy/curse/doom، وممنوع وجود بشر أو وجوه أو نساء أو ملائكة أو حيوانات نهائياً).
4. motion_en: وصف حركة العناصر الموجودة فعلاً داخل camera_prompt_en فقط (ثبات الصخور والمباني بدون اختراع أي عناصر جديدة).

JSON فقط:
{{"detailed_tag": "...", "scene_ar": "...", "camera_prompt_en": "...", "motion_en": "..."}}"""

    res = cinema_engine._call_gemini_json([{"text": prompt}], timeout=30, max_tokens=1024, think=True)
    style = cinema_engine.STYLE_BY_MOOD.get(mood, cinema_engine.STYLE_BY_MOOD["ancient_civilization"])
    if isinstance(res, dict) and res.get("camera_prompt_en"):
        d_tag = base_tag or re.sub(r"[^a-z0-9_]", "_", str(res.get("detailed_tag") or "").lower()).strip("_")
        s_ar = str(res.get("scene_ar") or base_ar).strip()
        cam_p = f"{str(res['camera_prompt_en']).strip()}, {style}"
        mot_p = str(res.get("motion_en") or "steady cinematic camera glide keeping all solid structures stable").strip()
        return d_tag, s_ar, cam_p, mot_p

    cam_p = base_en if "IMAX" in base_en else f"{base_en}, {style}"
    mot_p = "steady smooth cinematic camera glide over the exact existing landscape without morphing"
    return base_tag, base_ar, cam_p, mot_p


def main():
    t0 = time.time()
    cinema_engine._check_hf_token_once()
    telegram_bank.sync_from_bot_updates()
    manifest = bank_manifest.build_manifest()
    bank_state = telegram_bank.load_bank_state()

    batch = _pick_story_batch(manifest, bank_state, BATCH_SIZE, BATCH_MODE)
    if not batch:
        _send_tg_report("🎉 [المصنع التلقائي] كل شرائح فيديو القصص وأفاتار مخزنة وجاهزة في بنك تلجرام!")
        return

    tags_str = " ، ".join(f"#{it['tag']}" for it in batch)
    _send_tg_report(f"⚡ [المصنع التلقائي] بدء توليد {len(batch)} شرائح فيديو خارقة:\n{tags_str}")

    work_dir = Path(tempfile.mkdtemp(prefix="auto_bank_"))
    ok_tags: list[str] = []
    fail_notes: list[str] = []

    try:
        for idx, task in enumerate(batch, 1):
            mood = _infer_mood(task)
            tag, scene_ar, prompt_en, motion_en = _refine_task_with_camera_lens(task, mood)
            neg_prompt = cinema_engine.NO_HUMANS_NEGATIVE + cinema_engine.NO_ANIMALS_NEGATIVE + cinema_engine.SHARIA_NEGATIVE_BASE
            seed = int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % 2147483000

            kf_path = work_dir / f"kf_{tag}.jpg"
            print(f"\n🎨 [{idx}/{len(batch)}] رسم #{tag} | {scene_ar}", flush=True)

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
                        narration_ar=scene_ar,
                        require_gemini=(not task.get("is_avatar")),
                    )
                    if ok_v and not cinema_engine._frames_have_burned_text([kf_path]):
                        drawn = True
                        break
                    print(f"   🛡️ رفض الحارس رسم #{tag} (محاولة {attempt+1}): {reason}", flush=True)
                    kf_path.unlink(missing_ok=True)

            if not drawn:
                if USE_DEAPI_FB:
                    de_mp4 = work_dir / f"de_{tag}.mp4"
                    if cinema_engine._call_deapi_video(prompt_en, seed, de_mp4, target_dur=10.0) and cinema_engine._verify_video_motion(de_mp4):
                        rec = telegram_bank.upload_clip_to_bank(
                            de_mp4,
                            tag=tag,
                            scope=task.get("scope", "islamic"),
                            kind="world",
                            duration=round(cinema_engine._get_vid_dur(de_mp4) or 8.0, 1),
                            source="deapi_ltx25",
                            save_state=True,
                            audio_profile=task.get("audio_profile", "none"),
                            origin="ai_drawn",
                            keywords_ar=scene_ar[:200],
                            prompt_en=prompt_en[:260],
                        )
                        if rec:
                            ok_tags.append(tag)
                            continue
                fail_notes.append(f"#{tag} (تعذر رسم المفتاح — ربما نفدت حصص ZeroGPU/Gemini المؤقتة)")
                continue

            shot_obj = {
                "mood": mood,
                "prompt_en": prompt_en,
                "motion_en": motion_en,
                "narration_ar": scene_ar,
                "draw_tag": tag,
                "sfx_type": task.get("audio_profile", "none"),
                "keywords_ar": scene_ar,
                "allow_humans": False,
                "allow_animals": False,
            }

            print(f"🎬 [{idx}/{len(batch)}] تحريك #{tag} عبر Wan 2.2 14B (تمديد ناعم 8-10ث)...", flush=True)
            old_skip = os.getenv("SKIP_TELEGRAM_BANK", "0")
            os.environ["SKIP_TELEGRAM_BANK"] = "1"
            try:
                vid_mp4 = cinema_engine.try_upgrade_hero_i2v(
                    kf_path, shot_obj, f"auto_{tag}", target_dur=8.0, W=720, H=1280, work_dir=work_dir
                )
            finally:
                os.environ["SKIP_TELEGRAM_BANK"] = old_skip

            if vid_mp4 and vid_mp4.exists():
                final_mp4 = work_dir / f"bank_{tag}.mp4"
                cinema_engine._render_seamless_video_subclip(
                    vid_mp4, final_mp4, render_dur=9.0, W=720, H=1280, fallback_img=kf_path, move="dolly_in", seed=seed
                )
                upload_p = final_mp4 if (final_mp4.exists() and final_mp4.stat().st_size > 20000) else vid_mp4
                rec = telegram_bank.upload_clip_to_bank(
                    upload_p,
                    tag=tag,
                    scope=task.get("scope", "islamic"),
                    kind="world",
                    duration=round(cinema_engine._get_vid_dur(upload_p) or 9.0, 1),
                    source="auto_wan22_14b",
                    save_state=True,
                    audio_profile=task.get("audio_profile", "none"),
                    origin="ai_drawn",
                    keywords_ar=scene_ar[:200],
                    prompt_en=prompt_en[:260],
                )
                if rec:
                    ok_tags.append(tag)
                else:
                    fail_notes.append(f"#{tag} (فشل الرفع لتلجرام)")
            else:
                fail_notes.append(f"#{tag} (نجح رسم الصورة وتعذر تحريك Wan 2.2)")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    final_st = telegram_bank.load_bank_state()
    mins = (time.time() - t0) / 60.0
    total_manifest = max(len(final_st.get('clips', {})), int(manifest.get('total_clips', 0)))
    msg = (
        f"🏁 [المصنع التلقائي] انتهى خلال {mins:.1f} دقيقة\n"
        f"✅ تم إنتاج ورفع: {len(ok_tags)} ({', '.join('#'+t for t in ok_tags) or 'لا يوجد'})\n"
        f"📊 رصيد البنك الآن: {len(final_st.get('clips', {}))}/{total_manifest}"
    )
    if fail_notes:
        msg += "\n⚠️ ملاحظات:\n" + "\n".join(fail_notes[:4])
    _send_tg_report(msg)


if __name__ == "__main__":
    main()
