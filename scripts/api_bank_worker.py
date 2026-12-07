#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
مصنع الشرائح الخارق (HF ZeroGPU 11 توكن + deAPI):
- عوالم سحرية من الخيال بتصوير واقعي سينمائي (IMAX 65mm Photorealistic Magical Realism).
- محرك خط عربي قرآني أصيل (Amiri + Pango/HarfBuzz) لأسماء الله الحسنى واسم النبي ﷺ:
  يرسم الاسم بتشكيل قرآني سليم 100% بمعدن ذهبي 3D + زخرفة إسلامية + بريق ضوئي متحرك فوق خلفية نورانية فخمة.
"""

from __future__ import annotations

import inspect
import json
import math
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
BATCH_SIZE = max(1, min(30, int(os.getenv("API_BANK_BATCH_SIZE", "8"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_SACRED = os.getenv("API_REBUILD_SACRED", "0").strip().lower() in ("1", "true", "yes")

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"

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

# قاموس أسماء الله الحسنى بالتشكيل القرآني الكامل الدقيق
ASMA_AR_MAP = {
    "allah": "ٱللَّهُ",
    "rahman": "ٱلرَّحْمَـٰنُ",
    "rahim": "ٱلرَّحِيمُ",
    "malik": "ٱلْمَلِكُ",
    "quddus": "ٱلْقُدُّوسُ",
    "salam": "ٱلسَّلَامُ",
    "mumin": "ٱلْمُؤْمِنُ",
    "muhaymin": "ٱلْمُهَيْمِنُ",
    "aziz": "ٱلْعَزِيزُ",
    "jabbar": "ٱلْجَبَّارُ",
    "mutakabbir": "ٱلْمُتَكَبِّرُ",
    "khaliq": "ٱلْخَالِقُ",
    "bari": "ٱلْبَارِئُ",
    "musawwir": "ٱلْمُصَوِّرُ",
    "ghaffar": "ٱلْغَفَّارُ",
    "qahhar": "ٱلْقَهَّارُ",
    "wahhab": "ٱلْوَهَّابُ",
    "razzaq": "ٱلرَّزَّاقُ",
    "fattah": "ٱلْفَتَّاحُ",
    "alim": "ٱلْعَلِيمُ",
    "qabid": "ٱلْقَابِضُ",
    "basit": "ٱلْبَاسِطُ",
    "khafid": "ٱلْخَافِضُ",
    "rafi": "ٱلرَّافِعُ",
    "muizz": "ٱلْمُعِزُّ",
    "mudhill": "ٱلْمُذِلُّ",
    "sami": "ٱلسَّمِيعُ",
    "basir": "ٱلْبَصِيرُ",
    "hakam": "ٱلْحَكَمُ",
    "adl": "ٱلْعَدْلُ",
    "latif": "ٱللَّطِيفُ",
    "khabir": "ٱلْخَبِيرُ",
    "halim": "ٱلْحَلِيمُ",
    "azim": "ٱلْعَظِيمُ",
    "ghafur": "ٱلْغَفُورُ",
    "shakur": "ٱلشَّكُورُ",
    "ali": "ٱلْعَلِيُّ",
    "kabir": "ٱلْكَبِيرُ",
    "hafiz": "ٱلْحَفِيظُ",
    "muqit": "ٱلْمُقِيتُ",
    "hasib": "ٱلْحَسِيبُ",
    "jalil": "ٱلْجَلِيلُ",
    "karim": "ٱلْكَرِيمُ",
    "raqib": "ٱلرَّقِيبُ",
    "mujib": "ٱلْمُجِيبُ",
    "wasi": "ٱلْوَاسِعُ",
    "hakim": "ٱلْحَكِيمُ",
    "wadud": "ٱلْوَدُودُ",
    "majid": "ٱلْمَجِيدُ",
    "baith": "ٱلْبَاعِثُ",
    "shahid": "ٱلشَّهِيدُ",
    "haqq": "ٱلْحَقُّ",
    "wakil": "ٱلْوَكِيلُ",
    "qawi": "ٱلْقَوِيُّ",
    "matin": "ٱلْمَتِينُ",
    "wali": "ٱلْوَلِيُّ",
    "hamid": "ٱلْحَمِيدُ",
    "muhsi": "ٱلْمُحْصِي",
    "mubdi": "ٱلْمُبْدِئُ",
    "muid": "ٱلْمُعِيدُ",
    "muhyi": "ٱلْمُحْيِي",
    "mumit": "ٱلْمُمِيتُ",
    "hayy": "ٱلْحَيُّ",
    "qayyum": "ٱلْقَيُّومُ",
    "wajid": "ٱلْوَاجِدُ",
    "wahid": "ٱلْوَاحِدُ",
    "ahad": "ٱلْأَحَدُ",
    "samad": "ٱلصَّمَدُ",
    "qadir": "ٱلْقَادِرُ",
    "muqtadir": "ٱلْمُقْتَدِرُ",
    "muqaddim": "ٱلْمُقَدِّمُ",
    "muakhkhir": "ٱلْمُؤَخِّرُ",
    "awwal": "ٱلْأَوَّلُ",
    "akhir": "ٱلْآخِرُ",
    "zahir": "ٱلظَّاهِرُ",
    "batin": "ٱلْبَاطِنُ",
    "mutaali": "ٱلْمُتَعَالِي",
    "barr": "ٱلْبَرُّ",
    "tawwab": "ٱلتَّوَّابُ",
    "muntaqim": "ٱلْمُنْتَقِمُ",
    "afuww": "ٱلْعَفُوُّ",
    "rauf": "ٱلرَّءُوفُ",
    "muqsit": "ٱلْمُقْسِطُ",
    "jami": "ٱلْجَامِعُ",
    "ghani": "ٱلْغَنِيُّ",
    "mughni": "ٱلْمُغْنِي",
    "mani": "ٱلْمَانِعُ",
    "darr": "ٱلضَّارُّ",
    "nafi": "ٱلنَّافِعُ",
    "noor": "ٱلنُّورُ",
    "nur": "ٱلنُّورُ",
    "hadi": "ٱلْهَادِي",
    "badi": "ٱلْبَدِيعُ",
    "baqi": "ٱلْبَاقِي",
    "warith": "ٱلْوَارِثُ",
    "rashid": "ٱلرَّشِيدُ",
    "sabur": "ٱلصَّبُورُ",
}


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    combined = "\n".join([
        os.getenv("HF_TOKENS", ""),
        os.getenv("HF_TOKEN", ""),
    ])
    found = re.findall(r"hf_[A-Za-z0-9]+", combined)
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


def _resolve_sacred_calligraphy(task: dict) -> tuple[str, str] | None:
    """يرجع (الاسم العربي بالتشكيل القرآني، العبارة التكميلية) إذا كانت الشريحة من أسماء الله أو السيرة النبوية."""
    tag = str(task.get("tag", "")).lower()
    if tag.startswith("asma_"):
        parts = [p for p in tag.split("_") if p not in ("asma", "allah", "al", "ar", "as", "ash", "az", "ad", "an", "at")]
        for p in parts:
            if p in ASMA_AR_MAP:
                return ASMA_AR_MAP[p], "جَلَّ جَلَالُهُ"
        # احتياط: قراءة أول كلمة عربية من keywords_ar
        kws = [k.strip() for k in re.split(r"[،,]+", str(task.get("keywords_ar", ""))) if k.strip()]
        for kw in kws:
            if kw.startswith("ال") and len(kw) <= 16:
                return kw, "جَلَّ جَلَالُهُ"
        return "ٱللَّهُ جَلَّ جَلَالُهُ", "لَهُ ٱلْأَسْمَاءُ ٱلْحُسْنَىٰ"

    if tag.startswith("nabawi_"):
        if "isra" in tag or "miraj" in tag:
            return "مُحَمَّدٌ ﷺ", "رَحْمَةً لِّلْعَالَمِينَ"
        return "مُحَمَّدٌ رَسُولُ ٱللَّهِ", "صَلَّى ٱللَّهُ عَلَيْهِ وَسَلَّمَ"

    return None


def _render_mask_with_pango(text: str, font_desc: str, width_px: int, out_png: Path) -> bool:
    if not shutil.which("pango-view"):
        return False
    try:
        subprocess.run(
            [
                "pango-view", "--no-display",
                "--background=transparent",
                "--foreground=#FFFFFF",
                f"--font={font_desc}",
                "--align=center",
                f"--width={width_px}",
                f"--text={text}",
                f"--output={out_png}",
            ],
            check=True, capture_output=True, timeout=20,
        )
        return out_png.exists() and out_png.stat().st_size > 200
    except Exception:
        return False


def _draw_islamic_star_frame(draw, cx: int, cy: int, radius: int):
    """يرسم زخرفة نجمة ثمانية وهالة إسلامية ذهبية فخمة حول الخط العربي."""
    for rot_deg, col, w in [(0, (255, 224, 145, 130), 2), (22.5, (218, 165, 55, 90), 2)]:
        pts = []
        for i in range(4):
            ang = math.radians(rot_deg + i * 90)
            pts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang)))
        pts.append(pts[0])
        draw.line(pts, fill=col, width=w)
    # دوائر هالة رقيقة متداخلة
    for r, col in [(int(radius * 1.05), (255, 215, 120, 80)), (int(radius * 0.86), (255, 236, 170, 65))]:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=2)


def _build_luxury_calligraphy_assets(title_ar: str, subtitle_ar: str) -> tuple[Path, Path, Path] | None:
    """
    ينتج 3 ملفات PNG بدقة 720x1280:
    1) callig.png: الخط العربي الذهبي 3D + الزخرفة الإسلامية + الهالة النورانية
    2) text_stencil.png: قناع أسود يترك حروف الخط فقط شفافة لتمرير البريق الذهبي داخلها
    3) glint.png: شريط ضوء ذهبي مائل ناعم
    """
    try:
        import numpy as np
        from PIL import Image, ImageDraw, ImageFilter

        W, H = 720, 1280
        m1_path = WORK_DIR / "mask_title.png"
        m2_path = WORK_DIR / "mask_sub.png"

        # خط قرآن كريم / أميري عريض
        title_size = 116 if len(title_ar) <= 14 else 88
        ok1 = _render_mask_with_pango(title_ar, f"Amiri Bold {title_size}", 640, m1_path)
        if not ok1:
            return None

        _render_mask_with_pango(subtitle_ar, "Amiri 44", 620, m2_path)

        m1 = Image.open(m1_path).convert("RGBA")
        # تجميع قناع النص الأبيض الكامل في منتصف الشاشة
        alpha_canvas = Image.new("L", (W, H), 0)
        t_x = (W - m1.width) // 2
        t_y = (H // 2) - (m1.height // 2) - 45
        alpha_canvas.paste(m1.split()[3], (t_x, t_y))

        if m2_path.exists():
            m2 = Image.open(m2_path).convert("RGBA")
            s_x = (W - m2.width) // 2
            s_y = t_y + m1.height + 24
            alpha_canvas.paste(m2.split()[3], (s_x, s_y))

        # 1) تدرج ذهبي معدني فاخر على النص
        grad_arr = np.zeros((H, W, 4), dtype=np.uint8)
        y_idx = np.linspace(0.0, 1.0, H)[:, None]
        # لمعة ذهبية علوية -> ذهب ملكي -> برونز عميق
        r_ch = (255 * (1 - 0.18 * np.sin(y_idx * math.pi * 6))).clip(185, 255)
        g_ch = (232 - 55 * np.abs(np.sin(y_idx * math.pi * 5))).clip(145, 245)
        b_ch = (155 - 95 * np.abs(np.sin(y_idx * math.pi * 5))).clip(35, 185)
        grad_arr[:, :, 0] = r_ch.astype(np.uint8)
        grad_arr[:, :, 1] = g_ch.astype(np.uint8)
        grad_arr[:, :, 2] = b_ch.astype(np.uint8)
        grad_arr[:, :, 3] = np.asarray(alpha_canvas, dtype=np.uint8)
        gold_text = Image.fromarray(grad_arr, "RGBA")

        # 2) ظل عميق ثلاثي الأبعاد + هالة نورانية دافئة خلف الحروف
        shadow_mask = alpha_canvas.filter(ImageFilter.GaussianBlur(radius=4))
        shadow_layer = Image.new("RGBA", (W, H), (35, 18, 2, 0))
        shadow_layer.putalpha(shadow_mask.point(lambda p: int(p * 0.85)))

        glow_mask = alpha_canvas.filter(ImageFilter.GaussianBlur(radius=22))
        glow_layer = Image.new("RGBA", (W, H), (255, 195, 70, 0))
        glow_layer.putalpha(glow_mask.point(lambda p: int(p * 0.72)))

        # 3) دمج الزخرفة والهالة والظل والذهب في لوحة callig.png
        callig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        frame_draw = ImageDraw.Draw(callig, "RGBA")
        _draw_islamic_star_frame(frame_draw, W // 2, H // 2 - 15, 315)
        callig = Image.alpha_composite(callig, glow_layer)
        shadow_shifted = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow_shifted.paste(shadow_layer, (0, 5))
        callig = Image.alpha_composite(callig, shadow_shifted)
        callig = Image.alpha_composite(callig, gold_text)

        callig_png = WORK_DIR / "callig.png"
        callig.save(callig_png, "PNG")

        # 4) text_stencil.png: قناع أسود يفتح الحروف فقط لتمرير البريق داخلها
        stencil_arr = np.zeros((H, W, 4), dtype=np.uint8)
        stencil_arr[:, :, 3] = 255 - np.asarray(alpha_canvas, dtype=np.uint8)
        stencil_png = WORK_DIR / "text_stencil.png"
        Image.fromarray(stencil_arr, "RGBA").save(stencil_png, "PNG")

        # 5) glint.png: شريط بريق ذهبي أبيض مائل بعرض 300px
        gw, gh = 300, H
        gx = np.linspace(-1.0, 1.0, gw)[None, :]
        gy = np.linspace(-0.35, 0.35, gh)[:, None]
        diag = np.exp(-((gx + gy) ** 2) * 8.5)
        glint_arr = np.zeros((gh, gw, 4), dtype=np.uint8)
        glint_arr[:, :, 0] = 255
        glint_arr[:, :, 1] = 248
        glint_arr[:, :, 2] = 210
        glint_arr[:, :, 3] = (diag * 215).clip(0, 215).astype(np.uint8)
        glint_png = WORK_DIR / "glint.png"
        Image.fromarray(glint_arr, "RGBA").save(glint_png, "PNG")

        return callig_png, stencil_png, glint_png
    except Exception as e:
        print(f"⚠️ تعذر رسم الخط العربي الفخم: {e}", flush=True)
        return None


def _compose_sacred_calligraphy_video(bg_mp4: Path, title_ar: str, subtitle_ar: str, out_mp4: Path) -> bool:
    assets = _build_luxury_calligraphy_assets(title_ar, subtitle_ar)
    if not assets:
        return _encode_vertical_hd(bg_mp4, out_mp4)

    callig_png, stencil_png, glint_png = assets
    try:
        fc = (
            "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,"
            "eq=brightness=-0.06:contrast=1.08,format=rgba[bg];"
            "[1:v]format=rgba,fade=t=in:st=0:d=0.8:alpha=1[cal];"
            "[bg][cal]overlay=x=0:y='8*sin(2*PI*t/4.5)':shortest=1[with_cal];"
            "color=c=black:s=720x1280:r=24:d=5.0,format=rgba[blk];"
            "[blk][2:v]overlay=x='-300+(1020)*clip((t-0.5)/3.2,0,1)':y=0:shortest=1[mv_glint];"
            "[mv_glint][3:v]overlay=x=0:y='8*sin(2*PI*t/4.5)':shortest=1,format=rgb24[sheen];"
            "[with_cal]format=rgb24[base_rgb];"
            "[base_rgb][sheen]blend=all_mode=screen:shortest=1,format=yuv420p,setsar=1[v]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(bg_mp4),
                "-loop", "1", "-t", "5.0", "-i", str(callig_png),
                "-loop", "1", "-t", "5.0", "-i", str(glint_png),
                "-loop", "1", "-t", "5.0", "-i", str(stencil_png),
                "-filter_complex", fc,
                "-map", "[v]", "-t", "5.0",
                "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-fps_mode", "cfr", "-an",
                str(out_mp4),
            ],
            check=True, timeout=150,
        )
        return out_mp4.exists() and out_mp4.stat().st_size > 30000
    except Exception as e:
        print(f"⚠️ فشل دمج الخط الفخم ({e})، fallback للخلفية الصافية...", flush=True)
        return _encode_vertical_hd(bg_mp4, out_mp4)


def _clean_positive_prompt(task: dict) -> str:
    raw = str(task.get("prompt_en", ""))
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", raw, flags=re.I)
    raw = re.sub(
        r"raw real-life 35mm National Geographic documentary film footage|epic fantasy atmosphere|ultra-detailed epic fantasy",
        "breathtaking magical photorealistic IMAX 65mm live-action cinema",
        raw,
        flags=re.I,
    )
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")

    kind = task.get("kind", "world")
    tag = str(task.get("tag", ""))
    is_sacred_name = tag.startswith(("asma_", "nabawi_"))
    is_sacred_world = bool(task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith("world_miracle_"))

    if is_sacred_name:
        # خلفية نورانية سحرية فخمة صافية بدون حروف حتى نركب عليها خط القرآن المذهّب بدقة 100%
        return (
            "Pure majestic ethereal celestial sanctuary background, swirling golden stardust nebula and warm emerald-gold divine volumetric light beams "
            "drifting through luminous cosmic mist, peaceful sacred atmosphere, smooth continuous camera drift, photorealistic IMAX 65mm optics, "
            "pure empty light composition with clean central space and zero text or letters."
        )
    if kind == "overlay":
        return (
            f"Pure solid pitch-black void background with continuous smooth magical glowing particle motion: {raw}. "
            "Shimmering luminous crystals, iridescent light trails and slow-motion magic dust drifting in darkness."
        )
    if kind in ("char_portrait", "char_action"):
        return (
            f"Magical photorealistic IMAX live-action cinema footage, natural gentle breathing and blinking, warm glowing fairy-dust sunbeams in enchanted atmosphere: {raw}. "
            "Real skin and fabric textures infused with dreamy golden cinematic luminescence."
        )
    if is_sacred_world:
        return (
            f"Otherworldly breathtaking magical paradise landscape filmed as real IMAX 65mm live-action cinema, completely uninhabited: {raw}. "
            "Glowing bioluminescent flowers, shimmering crystal waterfalls, swirling golden mist and radiant volumetric god rays."
        )
    return (
        f"Surreal enchanted fantasy world filmed with photorealistic IMAX 65mm live-action optics, smooth sweeping cinema gimbal camera: {raw}. "
        "Luminous bioluminescent glow, floating golden magic dust motes, shimmering mist and breathtaking dreamlike cinema lighting."
    )


def _negative_prompt(task: dict) -> str:
    base = (
        "static, frozen frame, still picture, slideshow, motionless, blurred details, paintings, "
        "illustrations, 3D render, CGI, plastic toy, cartoon, anime, ugly, deformed, text, letters, calligraphy, watermark"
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
        return base + ", human, person, man, woman, child, statue, idol, alcohol, musical instrument, Arabic letters, gibberish text"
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
        has_kf = _make_keyframe_image(task, tok, kf_jpg)
        if has_kf:
            motion_p = f"Smooth continuous magical cinema camera movement and vivid ethereal physical motion: {prompt[:260]}"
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
    if REBUILD_SACRED:
        pending = [it for it in items if str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    else:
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
            f"🚀 [GitHub Direct -> {engine_name}] بدء توليد {len(batch)} شريحة خيالية سحرية (المتبقي: {total_pending}/{total_items})..."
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

            sacred_txt = _resolve_sacred_calligraphy(task)
            if sacred_txt:
                title_ar, sub_ar = sacred_txt
                encoded_ok = _compose_sacred_calligraphy_video(raw_mp4, title_ar, sub_ar, hd_mp4)
                style_tag = "خط قرآني مذهّب"
            else:
                encoded_ok = _encode_vertical_hd(raw_mp4, hd_mp4)
                style_tag = "خيال سحري واقعي 720p"

            if encoded_ok:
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
                        f"✅ [{idx}/{len(batch)}] #{tag} ({style_tag} | {src_used} | حركة={mad} | {(time.time()-t0):.0f} ث)"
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
            f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {rem_cnt}/{total_items}"
        )
    finally:
        shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
