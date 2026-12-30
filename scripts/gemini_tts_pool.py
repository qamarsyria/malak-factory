#!/usr/bin/env python3
"""
scripts/gemini_tts_pool.py
==========================
مشترك بين «همسات ملك» ومشروع «القصص الدينية» و«اليوميات»:
- يحافظ على الصوت الافتراضي Charon وتقسيم النصوص الطويلة _split_text لمشروع القصص.
- يدعم style الخفيف لأصوات Gemini 3.8 Flash TTS.
- محسّن بالانتظار لكل مفتاح على حدة (بدل إيقاف كل المفاتيح) لتسريع التوليد أضعافاً.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import time
import wave
from pathlib import Path
import requests

MODEL_CACHE_FILE = "out/tts_models_cache.json"
MODEL_CACHE_TTL = 12 * 3600
_key_last_request: dict[str, float] = {}


def _wait_for_rate_limit(key: str = "", min_gap: float = 0.85):
    now = time.time()
    last = _key_last_request.get(key, 0.0)
    elapsed = now - last
    if elapsed < min_gap:
        time.sleep(min_gap - elapsed)
    _key_last_request[key] = time.time()


def _log(msg: str) -> None:
    print(f"[gemini-tts] {msg}", flush=True)


class GeminiKeyPool:
    def __init__(self) -> None:
        raw = (
            os.getenv("GEMINI_API_KEYS", "").strip()
            or os.getenv("GEMINI_API_KEY", "").strip()
            or os.getenv("GOOGLE_API_KEY", "").strip()
        )
        keys = [k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20]
        self.keys = list(dict.fromkeys(keys))
        if not self.keys:
            raise RuntimeError("❌ لا مفاتيح GEMINI_API_KEYS صالحة.")
        self.current_index = 0
        self.cooldowns: dict[str, float] = {}
        self.dead_keys: set[str] = set()
        _log(f"🔑 محمّل {len(self.keys)} مفتاح Gemini")

    def alive_count(self) -> int:
        return len(self.keys) - len(self.dead_keys)

    def _available_key(self) -> str | None:
        now = time.time()
        for _ in range(len(self.keys)):
            key = self.keys[self.current_index]
            if key not in self.dead_keys and now >= self.cooldowns.get(key, 0):
                return key
            self.current_index = (self.current_index + 1) % len(self.keys)
        return None

    def get_current(self) -> str:
        if len(self.dead_keys) >= len(self.keys):
            raise RuntimeError("🚫 جميع مفاتيح Gemini غير صالحة!")
        for _ in range(8):
            key = self._available_key()
            if key:
                return key
            live_cooldowns = {k: v for k, v in self.cooldowns.items() if k not in self.dead_keys}
            if not live_cooldowns:
                raise RuntimeError("🚫 جميع مفاتيح Gemini مستنفدة.")
            soonest = min(live_cooldowns.values())
            wait = max(1, int(soonest - time.time()))
            if wait > 120:
                raise RuntimeError("🚫 كل مفاتيح Gemini في تهدئة طويلة.")
            _log(f"⏳ انتظار {wait}ث لتوفر مفتاح...")
            time.sleep(min(wait + 1, 15))
        raise RuntimeError("❌ تعذر الحصول على مفتاح متاح")

    def advance(self) -> None:
        self.current_index = (self.current_index + 1) % len(self.keys)

    def _advance(self) -> None:
        self.advance()

    def mark_failed(self, cooldown_seconds: int = 20) -> None:
        key = self.keys[self.current_index]
        self.cooldowns[key] = time.time() + cooldown_seconds
        self.advance()

    def mark_dead(self, reason: str = "401") -> None:
        key = self.keys[self.current_index]
        self.dead_keys.add(key)
        _log(f"🗑️ استبعاد مفتاح معطوب ({reason}) — السليمة: {self.alive_count()}")
        if self.alive_count() <= 0:
            raise RuntimeError("🚫 جميع مفاتيح Gemini معطوبة!")
        self.advance()


_pool: GeminiKeyPool | None = None


def get_pool() -> GeminiKeyPool:
    global _pool
    if _pool is None:
        _pool = GeminiKeyPool()
    return _pool


def _tts_rank(name: str) -> tuple:
    n = name.lower()
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
    ver = float(m.group(1)) if m else 0.0
    if "flash" in n and "lite" not in n:
        kind = 0
    elif "lite" in n:
        kind = 1
    elif "pro" in n:
        kind = 2
    else:
        kind = 3
    is_preview = 1 if "preview" in n else 0
    return (-ver, is_preview, kind, n)


def discover_tts_models() -> list[str]:
    cache_path = Path(MODEL_CACHE_FILE)
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            if (time.time() - cache.get("timestamp", 0)) < MODEL_CACHE_TTL and cache.get("models"):
                return cache["models"]
        except Exception:
            pass

    fallback = [
        "gemini-3.8-flash-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-2.5-flash-preview-tts",
    ]
    try:
        pool = get_pool()
        for _ in range(min(5, len(pool.keys))):
            key = pool.get_current()
            r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={key}", timeout=15)
            if r.status_code in (401, 403):
                pool.mark_dead(str(r.status_code))
                continue
            if r.status_code == 200:
                tts_models = []
                for m in r.json().get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    methods = m.get("supportedGenerationMethods", [])
                    if "generateContent" in methods and "tts" in name.lower() and "pro" not in name.lower():
                        tts_models.append(name)
                if tts_models:
                    tts_models.sort(key=_tts_rank)
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    cache_path.write_text(
                        json.dumps({"models": tts_models, "timestamp": time.time()}, ensure_ascii=False),
                        encoding="utf-8",
                    )
                    return tts_models
            break
    except Exception:
        pass
    return fallback


def _split_text(text: str, max_chars: int = 360) -> list[str]:
    text = text.strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!؟])\s+", text)
    chunks, buf = [], ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(part) > max_chars:
            if buf:
                chunks.append(buf)
                buf = ""
            sub_parts = re.split(r"(?<=[،؛,:])\s+", part)
            sub_buf = ""
            for sp in sub_parts:
                if len(sub_buf) + len(sp) + 1 <= max_chars:
                    sub_buf = f"{sub_buf} {sp}".strip()
                else:
                    if sub_buf:
                        chunks.append(sub_buf)
                    sub_buf = sp
            if sub_buf:
                chunks.append(sub_buf)
        elif len(buf) + len(part) + 1 <= max_chars:
            buf = f"{buf} {part}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = part
    if buf:
        chunks.append(buf)
    return chunks


def _sanitize_tts_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ، ", text)
    clean = re.sub(r"[^\u0621-\u064A\u064B-\u065F\u0670\s،؛؟!.:…]", " ", text)
    return re.sub(r"\s+", " ", clean).strip()


def _save_audio_bytes(raw: bytes, out_wav: Path) -> None:
    if raw[:4] == b"RIFF":
        tmp = out_wav.with_suffix(".raw_in.wav")
        tmp.write_bytes(raw)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp), "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
            check=True, capture_output=True, timeout=30,
        )
        tmp.unlink(missing_ok=True)
    else:
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(raw)


def _clean_chunk(input_wav: Path, output_wav: Path) -> bool:
    try:
        af = (
            "silenceremove=start_periods=1:start_duration=0:start_threshold=-46dB,"
            "areverse,"
            "silenceremove=start_periods=1:start_duration=0:start_threshold=-46dB,"
            "areverse,"
            "afade=t=in:st=0:d=0.015"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(input_wav), "-af", af,
             "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(output_wav)],
            check=True, capture_output=True, timeout=60,
        )
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(output_wav)],
            capture_output=True, text=True, timeout=10,
        )
        dur = float(probe.stdout.strip() or 0)
        if dur > 0.15:
            tmp_fade = output_wav.with_name(output_wav.stem + "_f.wav")
            st = max(0.0, dur - 0.025)
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(output_wav), "-af", f"afade=t=out:st={st:.3f}:d=0.025",
                 "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp_fade)],
                check=True, capture_output=True, timeout=60,
            )
            tmp_fade.replace(output_wav)
        return output_wav.exists() and output_wav.stat().st_size > 1000
    except Exception:
        return False


def _tts_single(text: str, out_wav: Path, voice: str, key: str, style: str = "") -> bool | str:
    cleaned = _sanitize_tts_text(text)
    if not cleaned:
        return False

    for model in discover_tts_models():
        part: dict = {"text": cleaned}
        if style and ("3.8" in model or "4." in model):
            part["speechMetadata"] = {"style": style}

        voice_variants = [
            {"prebuiltVoiceConfig": {"voiceName": voice}},
            {"voice": voice},
        ]

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        for vc in voice_variants:
            body = {
                "contents": [{"role": "user", "parts": [part]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": vc},
                },
            }
            try:
                _wait_for_rate_limit(key)
                r = requests.post(url, json=body, timeout=(12, 35))
                if r.status_code == 401 or (r.status_code == 403 and "api key" in r.text.lower()):
                    return "INVALID_KEY"
                if r.status_code == 429:
                    if "limit: 0" in r.text.lower() or '"limit":0' in r.text.lower():
                        break
                    return "RATE_LIMIT"
                if r.status_code == 400 and "speechMetadata" in part:
                    part = {"text": cleaned}
                    continue
                if r.status_code == 400:
                    _log(f"⚠️ {model} (400): {r.text[:140]}")
                    continue
                if r.status_code in (404, 503):
                    _log(f"⚠️ {model}: HTTP {r.status_code}")
                    break
                if r.status_code != 200:
                    _log(f"⚠️ {model}: HTTP {r.status_code}")
                    break

                data = r.json()
                cands = data.get("candidates") or []
                parts = (cands[0].get("content") or {}).get("parts") or [] if cands else []
                audio_b64 = None
                for p in parts:
                    inline = p.get("inlineData") or {}
                    if inline.get("data"):
                        audio_b64 = inline["data"]
                        break
                if not audio_b64:
                    break

                _save_audio_bytes(base64.b64decode(audio_b64), out_wav)
                probe = subprocess.run(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(out_wav)],
                    capture_output=True, text=True, timeout=10,
                )
                if float(probe.stdout.strip() or 0) < 0.25:
                    out_wav.unlink(missing_ok=True)
                    break
                _log(f"✅ [Gemini TTS] model={model} | voice={voice}")
                return True
            except Exception as ex:
                _log(f"⚠️ {model} استثناء: {str(ex)[:80]}")
                break
    return False


def _edge_fallback(text: str, out_wav: Path, voice_gender: str = "male") -> bool:
    try:
        import edge_tts
        clean = _sanitize_tts_text(text)
        edge_voice = "ar-SA-ZariyahNeural" if voice_gender == "female" else "ar-SA-HamedNeural"
        _log(f"⚠️ [FALLBACK] تعذر Gemini TTS، تشغيل Edge TTS ({edge_voice})")
        tmp_mp3 = out_wav.with_suffix(".edge.mp3")

        async def _run():
            comm = edge_tts.Communicate(clean, edge_voice, rate="-6%")
            await comm.save(str(tmp_mp3))

        asyncio.run(_run())
        if tmp_mp3.exists() and tmp_mp3.stat().st_size > 1000:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
                check=True, capture_output=True, timeout=30,
            )
            tmp_mp3.unlink(missing_ok=True)
            return out_wav.exists()
    except Exception as e:
        _log(f"⚠️ فشل احتياط Edge TTS: {e}")
    return False


def gemini_tts_with_pool(
    text: str,
    out_path: str,
    voice: str = "Charon",
    style: str = "",
    gender_hint: str = "male",
) -> str:
    """الافتراضي voice='Charon' بدون style لحماية صوت السرد في مشروع القصص الدينية."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    work_dir = out_p.parent / f"_tts_{int(time.time() * 1000)}"
    work_dir.mkdir(exist_ok=True)

    try:
        chunks = _split_text(text)
        if not chunks:
            raise RuntimeError("❌ نص فارغ.")
        wav_parts: list[Path] = []
        pool = get_pool()

        for idx, chunk in enumerate(chunks):
            wav_path = work_dir / f"part_{idx:03d}.wav"
            success = False
            for _ in range(max(len(pool.keys) * 2, 6)):
                key = pool.get_current()
                res = _tts_single(chunk, wav_path, voice, key, style=style)
                if res == "INVALID_KEY":
                    pool.mark_dead("401/403")
                    continue
                if res == "RATE_LIMIT":
                    pool.mark_failed(20)
                    continue
                if res is True:
                    pool.advance()
                    success = True
                    break
                pool.mark_failed(12)

            if not success:
                if not _edge_fallback(chunk, wav_path, voice_gender=gender_hint):
                    raise RuntimeError(f"❌ فشل توليد المقطع الصوتي {idx + 1}")

            cleaned = work_dir / f"part_{idx:03d}_clean.wav"
            wav_parts.append(cleaned if _clean_chunk(wav_path, cleaned) else wav_path)

        merged_wav = work_dir / "merged.wav"
        if len(wav_parts) == 1:
            shutil.copy2(wav_parts[0], merged_wav)
        else:
            concat_txt = work_dir / "concat.txt"
            concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in wav_parts), encoding="utf-8")
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                 "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(merged_wav)],
                check=True, capture_output=True, timeout=60,
            )

        if out_p.suffix.lower() == ".wav":
            shutil.copy2(merged_wav, out_p)
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(merged_wav), "-codec:a", "libmp3lame", "-b:a", "192k", str(out_p)],
                check=True, capture_output=True, timeout=120,
            )
        return str(out_p)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
