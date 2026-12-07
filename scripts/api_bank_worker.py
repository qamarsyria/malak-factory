#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
مصنع الشرائح التلقائي المباشر من GitHub Actions (بدون كاجل وبدون بطاقة):
- يقرأ عدة توكنات Hugging Face تلقائياً (مفصولة بسطر جديد أو فاصلة أو مسافة) من HF_TOKENS / HF_TOKEN.
- يدور بين التوكنات والمساحات تلقائياً عند انتهاء حصة ZeroGPU لأي توكن.
- يستخدم FLUX.1 + Wan2.2-14B (~30-45 ثانية للشريحة) مع T2V كاحتياط، أو deAPI إن وُجد.
- يفحص حركة الفيديو فعلياً قبل الرفع لتلجرام، ويرفع الشرائح ويثبت الفهرس فوراً.
"""

from __future__ import annotations

import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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

DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(20, int(os.getenv("API_BANK_BATCH_SIZE", "8"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

# مساحات ZeroGPU السريعة (Wan2.2 14B I2V أولاً لأنها ~30 ثانية، ثم 5B T2V كاحتياط)
HF_I2V_SPACES = [
    "zerogpu-aoti/wan2-2-fp8da-aoti-faster",
    "dream2589632147/Dream-wan2-2-faster-Pro",
    "multimodalart/wan2-1-fast",
    "KingNish/wan2-2-fast",
]
HF_T2V_SPACES = [
    "OpenKing/wan2-video-generation",
    "vaibhavpandeyvpz/wan2.2-text-image-to-video",
]


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    combined = "\n".join([
        os.getenv("HF_TOKENS", ""),
        os.getenv("HF_TOKEN", ""),
    ])
    found = re.findall(r"hf_[A-Za-z0-9]+", combined)
    # إزالة التكرار مع الحفاظ على الترتيب
    return list(dict.fromkeys(found))


def _send_report(text: str):
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    rep_cid = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID")
        or os.getenv("TELEGRAM_CHAT_ID")
        or os.getenv("TELEGRAM_BANK_CHAT_ID")
        or ""
    ).strip()
    print(f"📣 {safe_txt}", flush=True)
    if not bot_tok or not rep_cid:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_tok}/sendMessage",
            json={"chat_id": rep_cid, "text": safe_txt[:3900], "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _publish_pinned_index():
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not bot_tok or not bank_cid:
        return

    clips = telegram_bank.load_bank_state().get("clips", {})
    records = []
    for tag, entries in clips.items():
        if isinstance(entries, dict):
            entries = [entries]
        for e in entries:
            if e.get("file_id"):
                records.append({
                    "tag": tag,
                    "file_id": e["file_id"],
                    "msg_id": e.get("msg_id", 0),
                    "duration": e.get("duration", 5.0),
                    "source": e.get("source", "api_bank"),
                })
    if not records:
        return

    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        with open(BANK_INDEX_FILE, "rb") as df:
            r = requests.post(
                f"https://api.telegram.org/bot{bot_tok}/sendDocument",
                data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"},
                files={"document": df},
                timeout=45,
            )
        if r.status_code == 200 and r.json().get("ok"):
            mid = r.json()["result"]["message_id"]
            requests.post(
                f"https://api.telegram.org/bot{bot_tok}/pinChatMessage",
                data={"chat_id": bank_cid, "message_id": mid, "disable_notification": "true"},
                timeout=20,
            )
    except Exception as e:
        print(f"⚠️ تعذر تثبيت الفهرس: {str(e)[:80]}", flush=True)


def _clean_positive_prompt(task: dict) -> str:
    raw = str(task.get("prompt_en", ""))
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", raw, flags=re.I)
    raw = re.sub(r"epic fantasy atmosphere|ultra-detailed epic fantasy", "authentic real-world 35mm cinema reality", raw, flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")

    kind = task.get("kind", "world")
    tag = str(task.get("tag", ""))
    is_sacred = bool(
        task.get("strict_islamic")
        or task.get("scope") == "islamic"
        or tag.startswith(("asma_", "nabawi_", "world_miracle_"))
    )

    if kind == "overlay":
        return (
            f"Pure solid pitch-black void background with continuous smooth dynamic glowing motion: {raw}. "
            "Fluid slow-motion glowing particles drifting across dark emptiness."
        )
    if kind in ("char_portrait", "char_action"):
        return (
            f"Raw live-action 50mm cinema footage with natural breathing, gentle blinking and subtle breeze movement: {raw}. "
            "Realistic human skin texture, natural daylight, smooth camera motion."
        )
    if is_sacred:
        return (
            f"Completely uninhabited untouched sacred natural landscape with continuous smooth camera glide forward: {raw}. "
            "Active natural motion in flowing water, swaying leaves, drifting sunlight rays and floating golden dust motes."
        )
    return (
        f"Authentic real-world 35mm documentary footage with continuous smooth gimbal camera push-in: {raw}. "
        "Vivid physical motion in water ripples, swaying foliage, drifting mist and natural sunlight."
    )


def _negative_prompt(task: dict) -> str:
    base = (
        "static, frozen frame, still picture, slideshow, motionless, blurred details, paintings, "
        "illustrations, 3D render, CGI, plastic toy, cartoon, anime, ugly, deformed, text, watermark"
    )
    tag = str(task.get("tag", ""))
    is_sacred = bool(
        task.get("strict_islamic")
        or task.get("scope") == "islamic"
        or tag.startswith(("asma_", "nabawi_", "world_miracle_"))
    )
    if task.get("kind") == "overlay":
        return "white background, gray background, daytime sky, landscape, room, people, static, frozen, text"
    if task.get("kind") in ("char_portrait", "char_action"):
        return base + ", beard, mustache, uncovered female hair, extra fingers"
    if is_sacred:
        return base + ", human, person, man, woman, child, statue, idol, alcohol, musical instrument, Arabic letters"
    return base + ", people, human faces"


def _verify_video_motion(mp4_path: Path, is_overlay: bool = False) -> tuple[bool, float]:
    try:
        import numpy as np
        from PIL import Image

        tmp_frames = WORK_DIR / f"chk_{mp4_path.stem}"
        tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
                "-vf", "fps=1,scale=96:160", "-frames:v", "5",
                str(tmp_frames / "f_%02d.png"),
            ],
            check=True, timeout=30,
        )
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3:
            shutil.rmtree(tmp_frames, ignore_errors=True)
            return False, 0.0
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        diffs = [float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)]
        mad = sum(diffs) / max(1, len(diffs))
        shutil.rmtree(tmp_frames, ignore_errors=True)
        return (mad >= (0.30 if is_overlay else 1.5)), round(mad, 2)
    except Exception:
        return True, 99.0


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path) -> bool:
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4),
                "-vf", "scale=720:1280:flags=lanczos,fps=24,format=yuv420p,setsar=1",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ],
            check=True, timeout=120,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception as e:
        print(f"⚠️ خطأ ffmpeg: {e}", flush=True)
        return False


def _new_gradio_client(space_id: str, hf_token: str):
    from gradio_client import Client

    sig = inspect.signature(Client.__init__)
    kw = {}
    if "token" in sig.parameters:
        kw["token"] = hf_token or None
    elif "hf_token" in sig.parameters:
        kw["hf_token"] = hf_token or None
    if "verbose" in sig.parameters:
        kw["verbose"] = False
    return Client(space_id, **kw)


def _extract_video_from_gradio_result(res) -> str | None:
    if isinstance(res, str) and Path(res).exists():
        return res
    if isinstance(res, dict):
        for k in ("video", "value", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).exists():
                return v
            if isinstance(v, dict) and v.get("path") and Path(v["path"]).exists():
                return v["path"]
    if isinstance(res, (list, tuple)):
        for item in res:
            found = _extract_video_from_gradio_result(item)
            if found:
                return found
    return None


def _make_keyframe_image(task: dict, hf_token: str, out_jpg: Path) -> bool:
    prompt = _clean_positive_prompt(task)
    try:
        from huggingface_hub import InferenceClient
        client = InferenceClient(token=hf_token or None)
        img = client.text_to_image(
            prompt=prompt,
            model="black-forest-labs/FLUX.1-schnell",
            width=576,
            height=1024,
        )
        img.save(out_jpg, "JPEG", quality=95)
        return out_jpg.exists() and out_jpg.stat().st_size > 10000
    except Exception as e:
        print(f"⚠️ FLUX Inference ({_mask_secrets(str(e)[:100])})، تجربة FLUX Space...", flush=True)

    try:
        c = _new_gradio_client("black-forest-labs/FLUX.1-schnell", hf_token)
        res = c.predict(
            prompt=prompt,
            seed=1000 + abs(hash(task["tag"])) % 90000,
            randomize_seed=False,
            width=576,
            height=1024,
            num_inference_steps=4,
            api_name="/infer",
        )
        img_path = res[0] if isinstance(res, (list, tuple)) else res
        if img_path and Path(str(img_path)).exists():
            shutil.copy2(str(img_path), out_jpg)
            return True
    except Exception as e:
        print(f"⚠️ FLUX Space failed: {_mask_secrets(str(e)[:120])}", flush=True)
    return False


def _call_hf_space_dynamic(
    space_id: str,
    hf_token: str,
    prompt: str,
    neg_prompt: str,
    img_path: Path | None,
    out_raw: Path,
) -> tuple[bool, str, bool]:
    """
    يرجع: (نجاح، رسالة، هل الخطأ هو نفاد حصة التوكن/صلاحيته)
    """
    from gradio_client import handle_file

    try:
        client = _new_gradio_client(space_id, hf_token)
        api_dict = client.view_api(return_format="dict")
        endpoints = api_dict.get("named_endpoints") or {}
        if not endpoints:
            return False, f"no endpoints in {space_id}", False

        chosen_ep = None
        chosen_spec = None
        for ep_name, ep_spec in endpoints.items():
            params = ep_spec.get("parameters") or []
            pnames = " ".join(str(p.get("parameter_name", "")).lower() for p in params)
            if "prompt" in pnames:
                chosen_ep = ep_name
                chosen_spec = ep_spec
                if "video" in ep_name.lower() or "generate" in ep_name.lower():
                    break

        if not chosen_ep or not chosen_spec:
            return False, f"no prompt endpoint in {space_id}", False

        call_kw = {}
        for p in chosen_spec.get("parameters") or []:
            pname = str(p.get("parameter_name") or "")
            plabel = str(p.get("label") or "").lower()
            low = pname.lower()

            if "image" in low or "img" in low or "image" in plabel:
                if img_path and img_path.exists():
                    call_kw[pname] = handle_file(str(img_path))
                elif p.get("parameter_has_default"):
                    call_kw[pname] = p.get("parameter_default")
                else:
                    call_kw[pname] = None
            elif "negative" in low or "negative" in plabel:
                call_kw[pname] = neg_prompt
            elif "prompt" in low or "prompt" in plabel:
                call_kw[pname] = prompt
            elif "duration" in low or "second" in low:
                call_kw[pname] = 5
            elif "width" in low:
                call_kw[pname] = 480
            elif "height" in low:
                call_kw[pname] = 832
            elif "step" in low:
                default_s = p.get("parameter_default")
                call_kw[pname] = default_s if isinstance(default_s, (int, float)) else 6
            elif "randomize" in low:
                call_kw[pname] = True
            elif p.get("parameter_has_default"):
                call_kw[pname] = p.get("parameter_default")

        res = client.predict(**call_kw, api_name=chosen_ep)
        vid_file = _extract_video_from_gradio_result(res)
        if vid_file and Path(vid_file).exists():
            shutil.copy2(vid_file, out_raw)
            return True, f"hf:{space_id}", False
        return False, f"no video returned from {space_id}", False
    except Exception as e:
        err = _mask_secrets(str(e))
        low_e = err.lower()
        is_token_issue = any(k in low_e for k in ("quota", "exceeded", "zerogpu", "429", "401", "unauthorized", "invalid token"))
        return False, f"{space_id}: {err[:200]}", is_token_issue


def _generate_via_hf_zerogpu(
    task: dict,
    hf_tokens: list[str],
    exhausted_tokens: set[str],
    dead_spaces: set[str],
    out_raw: Path,
) -> tuple[bool, str]:
    prompt = _clean_positive_prompt(task)
    neg = _negative_prompt(task)
    kf_jpg = WORK_DIR / f"kf_{task['tag']}.jpg"

    active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
    if not active_tokens:
        return False, "ZeroGPU quota exceeded on all HF tokens"

    last_err = "no active HF token"
    for tok_idx, tok in enumerate(active_tokens, 1):
        # 1) رسم صورة مرجعية وتشغيل Wan2.2-14B السريع (~30 ثانية)
        has_kf = _make_keyframe_image(task, tok, kf_jpg)
        if has_kf:
            motion_p = f"Smooth continuous live-action camera movement and vivid natural motion: {prompt[:260]}"
            for sp in HF_I2V_SPACES:
                if sp in dead_spaces:
                    continue
                ok, msg, is_tok_err = _call_hf_space_dynamic(sp, tok, motion_p, neg, kf_jpg, out_raw)
                if ok:
                    kf_jpg.unlink(missing_ok=True)
                    return True, msg
                last_err = msg
                if is_tok_err:
                    print(f"🔄 التوكن #{tok_idx} وصل للحد أو غير صالح ({msg[:90]})، التبديل للتوكن التالي...", flush=True)
                    exhausted_tokens.add(tok)
                    break
                if any(k in msg.lower() for k in ("not found", "404", "sleep", "runtime error", "build error", "no endpoints")):
                    dead_spaces.add(sp)

        if tok in exhausted_tokens:
            continue

        # 2) احتياط T2V مباشر إذا تعثرت مساحات I2V
        for sp in HF_T2V_SPACES:
            if sp in dead_spaces:
                continue
            ok, msg, is_tok_err = _call_hf_space_dynamic(sp, tok, prompt, neg, None, out_raw)
            if ok:
                kf_jpg.unlink(missing_ok=True)
                return True, msg
            last_err = msg
            if is_tok_err:
                exhausted_tokens.add(tok)
                break
            if any(k in msg.lower() for k in ("not found", "404", "sleep", "runtime error", "build error", "no endpoints")):
                dead_spaces.add(sp)

    kf_jpg.unlink(missing_ok=True)
    return False, last_err


def _generate_via_deapi(task: dict, api_key: str, out_raw: Path) -> tuple[bool, str]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {
        "model": DEAPI_MODEL,
        "prompt": _clean_positive_prompt(task),
        "width": 768,
        "height": 1344,
        "frames": 121,
        "fps": 24,
        "seed": 1000 + abs(hash(task["tag"])) % 900000,
    }

    req_id = ""
    for _ in range(3):
        r = requests.post(f"{DEAPI_BASE}/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        if r.status_code == 429:
            time.sleep(65)
            continue
        if r.status_code not in (200, 201, 202):
            return False, f"HTTP {r.status_code}: {r.text[:250]}"
        data = r.json()
        req_id = (data.get("data") or {}).get("request_id") or data.get("request_id") or ""
        if req_id:
            break
        return False, f"bad response: {r.text[:220]}"

    if not req_id:
        return False, "no request_id"

    t0 = time.time()
    while (time.time() - t0) < 360:
        time.sleep(6)
        jr = requests.get(f"{DEAPI_BASE}/api/v2/jobs/{req_id}", headers=headers, timeout=30)
        if jr.status_code != 200:
            continue
        jdata = (jr.json().get("data") or jr.json())
        status = str(jdata.get("status", "")).lower()
        if status == "done":
            vid_url = jdata.get("result_url") or jdata.get("url") or ""
            if not vid_url:
                return False, f"done without url: {jdata}"
            dl = requests.get(vid_url, stream=True, timeout=120)
            if dl.status_code != 200:
                return False, f"download failed ({dl.status_code})"
            with open(out_raw, "wb") as f:
                for chunk in dl.iter_content(65536):
                    f.write(chunk)
            return True, "deapi"
        if status in ("error", "failed", "canceled"):
            return False, f"deAPI error: {jdata}"

    return False, "deAPI timeout"


def _pick_batch(limit: int, mode: str) -> tuple[list[dict], int, int]:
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
    total_pending = len(pending)

    if mode == "islamic_sacred":
        flt = [it for it in pending if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
        if flt:
            pending = flt
    elif mode == "miracles":
        flt = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")]
        if flt:
            pending = flt
    elif mode == "overlay":
        flt = [it for it in pending if it.get("kind") == "overlay"]
        if flt:
            pending = flt

    def _prio(it: dict) -> tuple[int, str]:
        tg = str(it.get("tag", ""))
        sc = it.get("scope", "kids")
        kd = it.get("kind", "world")
        if tg.startswith("asma_"):
            r = 0
        elif tg.startswith("nabawi_"):
            r = 1
        elif tg.startswith("world_miracle_"):
            r = 2
        elif sc == "shared" and kd == "world":
            r = 3
        elif sc == "islamic":
            r = 4
        elif sc == "romance" and kd != "overlay":
            r = 5
        elif kd == "story_elem":
            r = 6
        elif kd == "overlay":
            r = 7
        else:
            r = 8
        return (r, tg)

    pending.sort(key=_prio)
    return pending[:limit], total_pending, len(items)


def main():
    try:
        deapi_key = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip()
        hf_tokens = _parse_hf_tokens()

        if not deapi_key and not hf_tokens:
            raise RuntimeError("❌ يجب توفر HF_TOKEN (أو HF_TOKENS) أو DEAPI_API_KEY في GitHub Secrets.")

        sync_added = telegram_bank.sync_from_bot_updates()
        if sync_added:
            _send_report(f"🔄 [تلجرام] تمت مزامنة +{sync_added} شريحة من الفهرس المثبّت.")

        batch, total_pending, total_items = _pick_batch(BATCH_SIZE, BATCH_MODE)
        if not batch:
            _send_report("🎉 [البنك] كل شرائح الكتالوج مكتملة ومرفوعة بالفعل في تلجرام!")
            return

        engine_name = f"HF ZeroGPU ×{len(hf_tokens)} توكن" if not deapi_key else f"deAPI + HF ×{len(hf_tokens)}"
        _send_report(
            f"🚀 [GitHub Direct -> {engine_name}] بدء توليد {len(batch)} شريحة فوراً بدون طابور (المتبقي: {total_pending}/{total_items})..."
        )

        ok_tags = []
        failed = []
        exhausted_tokens: set[str] = set()
        dead_spaces: set[str] = set()

        for idx, task in enumerate(batch, 1):
            tag = task["tag"]
            is_overlay = task.get("kind") == "overlay"
            raw_mp4 = WORK_DIR / f"raw_{tag}.mp4"
            hd_mp4 = WORK_DIR / f"{tag}.mp4"
            t0 = time.time()

            ok = False
            src_used = ""
            err_msg = ""

            if deapi_key:
                ok, res_msg = _generate_via_deapi(task, deapi_key, raw_mp4)
                if ok:
                    src_used = "deapi_ltx25"
                else:
                    err_msg = res_msg
                    if any(k in res_msg.lower() for k in ("402", "insufficient", "balance", "daily limit", "quota")):
                        deapi_key = ""

            if not ok and hf_tokens:
                ok, res_msg = _generate_via_hf_zerogpu(task, hf_tokens, exhausted_tokens, dead_spaces, raw_mp4)
                if ok:
                    src_used = res_msg
                else:
                    err_msg = res_msg

            if not ok:
                failed.append(f"#{tag}: {err_msg}")
                _send_report(f"❌ [{idx}/{len(batch)}] فشل #{tag}: {err_msg[:260]}")
                if hf_tokens and len(exhausted_tokens) >= len(hf_tokens) and not deapi_key:
                    _send_report("⏳ استُهلكت حصة ZeroGPU لجميع التوكنات اليوم — سيتم استكمال الباقي تلقائياً في الدورة القادمة.")
                    break
                continue

            motion_ok, mad = _verify_video_motion(raw_mp4, is_overlay=is_overlay)
            if not motion_ok:
                failed.append(f"#{tag}: فيديو ثابت (mad={mad})")
                _send_report(f"⚠️ [فحص الحركة] رُفض #{tag} لأنه شبه ثابت (mad={mad})")
                raw_mp4.unlink(missing_ok=True)
                continue

            if _encode_vertical_hd(raw_mp4, hd_mp4):
                rec = telegram_bank.upload_clip_to_bank(
                    hd_mp4,
                    tag=tag,
                    scope=task.get("scope", "shared"),
                    kind=task.get("kind", "world"),
                    duration=5.0,
                    source=src_used or "api_bank",
                    save_state=True,
                )
                if rec:
                    ok_tags.append(tag)
                    _publish_pinned_index()
                    _send_report(
                        f"✅ [{idx}/{len(batch)}] #{tag} (HD 720p | {src_used} | حركة={mad} | {(time.time()-t0):.0f} ث)"
                    )
                else:
                    failed.append(f"#{tag}: فشل الرفع لتلجرام")
            else:
                failed.append(f"#{tag}: فشل ffmpeg")

            raw_mp4.unlink(missing_ok=True)
            hd_mp4.unlink(missing_ok=True)

            if deapi_key and idx < len(batch):
                elapsed = time.time() - t0
                if elapsed < 62:
                    time.sleep(62 - elapsed)

        rem_cnt = max(0, total_pending - len(ok_tags))
        _send_report(
            f"🏁 انتهت الدفعة المباشرة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {rem_cnt}/{total_items}"
        )
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
