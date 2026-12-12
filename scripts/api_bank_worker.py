#!/usr/bin/env python3
"""
scripts/api_bank_worker.py
==========================
مصنع الشرائح الهجين لمخزن تلجرام:
- مصفوفة توافق صوتي شاملة + فحص ذكي يمنع رفض أصوات الطبيعة الحقيقية كضوضاء اصطناعية.
- منع تكرار الشرائح بصرياً عبر البصمة الإدراكية (vhash) + التصفح التلقائي للصفحات (1..3).
- مهلة قاطعة (35 ثانية) لتوليد الصورة المفتاحية عبر Gradio وإيقاف فوري للمفاتيح المنتهية.
- وسم تلقائي للشرائح اليدوية دون إخضاعها لفلاتر الرفض.
"""
from __future__ import annotations

import base64, hashlib, inspect, io, json, multiprocessing, os, random, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import requests

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "scripts"))

import bank_manifest
import telegram_bank

try:
    import bank_extra_catalog
except Exception:
    bank_extra_catalog = None
try:
    from config import PIXABAY_KEY as _CFG_PIXABAY_KEY, FREESOUND_API_KEY as _CFG_FREESOUND_KEY
except Exception:
    _CFG_PIXABAY_KEY, _CFG_FREESOUND_KEY = "", ""
try:
    from filters_loader import is_safe_tag as _repo_is_safe_tag
except Exception:
    _repo_is_safe_tag = None

UA_HEADER = {"User-Agent": "MalakAlMarifa/10.1 (https://github.com/qamarsyria/malak-factory)"}
DEAPI_BASE = "https://api.deapi.ai"
DEAPI_MODEL = os.getenv("DEAPI_VIDEO_MODEL", "Ltx2_5_22B_Dist_INT8").strip()
BATCH_SIZE = max(1, min(40, int(os.getenv("API_BANK_BATCH_SIZE", "12"))))
BATCH_MODE = os.getenv("API_BATCH_MODE", "auto").strip().lower()
REBUILD_WRATH = os.getenv("API_REBUILD_WRATH", "0").strip().lower() in ("1", "true", "yes")
ENABLE_SYNC_AUDIO = os.getenv("API_ENABLE_SYNC_AUDIO", "1").strip().lower() in ("1", "true", "yes")
RESET_BANK = os.getenv("API_RESET_BANK", "0").strip().lower() in ("1", "true", "yes")
HF_SPACE_TIMEOUT_SEC = max(60, int(os.getenv("HF_HARD_TIMEOUT_SEC", "95")))

WORK_DIR = Path(tempfile.mkdtemp(prefix="api_bank_"))
BANK_INDEX_FILE = WORK_DIR / "bank_index.json"
HF_I2V_SPACES = ["zerogpu-aoti/wan2-2-fp8da-aoti-faster", "r3gm/wan2-2-fp8da-aoti-preview", "Lightricks/LTX-2-3", "multimodalart/wan2-1-fast"]
HF_IMAGE_SPACES = ["black-forest-labs/FLUX.1-schnell", "multimodalart/FLUX.1-merged"]
HF_IMAGE_MODELS = ["black-forest-labs/FLUX.1-schnell", "stabilityai/stable-diffusion-3.5-large-turbo"]

STOCK_QUERY_MAP: dict[str, list[str]] = {
    "islamic_volcano_eruption": ["lava eruption", "molten lava", "volcano eruption"],
    "world_volcano_canyon": ["lava eruption", "molten lava", "volcano eruption"],
    "islamic_hellfire_warning": ["wildfire forest", "forest wildfire", "lava eruption"],
    "islamic_okhdood_trench": ["wildfire forest", "lava eruption", "molten lava"],
    "islamic_earthquake_earth_split": ["cracked dry earth", "volcanic fissure", "cracked canyon"],
    "islamic_mountains_crumbling": ["avalanche mountain", "rockslide cliff", "landslide rocks"],
    "islamic_lut_upside_stones": ["avalanche rocks", "volcanic ash eruption"],
    "islamic_kingdom_ruins_collapse": ["ancient desert ruins", "ruins sandstorm"],
    "islamic_thunderstorm_saiqah": ["lightning storm", "thunderstorm lightning", "lightning bolt"],
    "islamic_tsunami_boiling_seas": ["tsunami wave", "stormy ocean waves", "giant ocean wave"],
    "islamic_sea_parting": ["stormy ocean waves", "crashing ocean waves"],
    "islamic_saba_gardens_dam": ["raging flood", "flood water", "waterfall storm"],
    "islamic_super_tornado_hurricane": ["tornado storm", "hurricane storm"],
    "islamic_sandstorm_sarsar": ["sandstorm desert", "dust storm"],
    "islamic_hud_wind": ["sandstorm desert", "desert dust storm"],
    "islamic_blizzard_hailstorm": ["blizzard snow", "snowstorm mountains"],
    "islamic_cosmic_explosion": ["galaxy nebula", "supernova space"],
    "islamic_stars_planets_collision": ["asteroid meteor", "deep space stars"],
    "islamic_solar_flare_collapse": ["solar eclipse", "sun space"],
    "islamic_fire_to_roses": ["calm morning mist", "dying embers smoke"],
    "islamic_paradise_gates": ["emerald waterfall forest", "sunbeams forest stream"],
    "islamic_angels_light": ["sunbeams clouds sky", "golden light rays"],
    "islamic_desert_spring": ["desert oasis", "spring water"],
    "islamic_ayyub_healing_spring": ["mountain spring", "forest stream"],
    "islamic_adam_clay_garden": ["forest river", "flowing stream", "misty river"],
    "islamic_ibrahim_stars_moon_sun": ["moonlight desert", "sunrise mountains"],
    "islamic_quran_night_qadr": ["starry night", "milky way"],
    "islamic_yusuf_egypt_granaries": ["golden wheat", "nile river"],
    "islamic_uhud_mountain_archers": ["red mountains", "desert mountains"],
    "islamic_hudaybiyyah_tree_oath": ["acacia tree", "desert tree"],
    "world_enchanted_forest": ["sunbeams forest", "misty forest"],
    "world_crystal_waterfall": ["waterfall forest", "crystal waterfall"],
    "world_desert_oasis": ["desert oasis", "palm oasis"],
    "world_desert_sunrise": ["desert dunes", "sand dunes"],
    "world_ocean_day": ["turquoise ocean", "ocean waves"],
    "world_ocean_night": ["moonlight ocean", "night ocean"],
    "world_starry_aurora": ["aurora lights", "milky way"],
    "world_mosque_courtyard": ["mosque courtyard", "islamic architecture"],
    "world_tasbih_beads": ["prayer beads", "islamic beads"],
    "world_lantern_courtyard": ["islamic lantern", "brass lantern"],
    "world_fruit_orchard": ["grapevine orchard", "pomegranate garden"],
    "world_golden_wheat": ["golden wheat", "wheat sunset"],
    "world_rainy_mist": ["heavy rain", "rainstorm forest"],
    "world_calm_river": ["calm river", "lotus river"],
    "story_ant_leaf": ["ant leaf", "insect dew"],
    "story_hoopoe_flight": ["bird flying", "colorful bird"],
    "story_whale_ocean": ["whale ocean", "humpback whale"],
    "story_elephants_valley": ["elephant savannah", "wild elephant"],
    "story_crow_hillside": ["black crow", "raven nature"],
    "story_kitten_fountain": ["kitten garden", "tabby kitten"],
    "story_songbirds_garden": ["songbird blossoms", "small bird"],
    "story_dog_oasis": ["brown dog", "dog water"],
    "story_sheep_meadow": ["flock sheep", "sheep meadow"],
    "story_camel_canyon": ["camel desert", "camels dunes"],
    "story_wooden_boat": ["wooden sailboat", "sailboat ocean"],
    "story_fruit_picnic": ["dates figs", "pomegranates fruit"],
    "romance_puddle_lanterns": ["raindrops puddle", "rain night"],
    "romance_rose_arch_rain": ["red roses", "roses raindrops"],
}

TAG_REQUIRED_WORDS: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "world_volcano_canyon": {"lava", "volcano", "volcanic", "magma", "eruption", "crater"},
    "islamic_hellfire_warning": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption", "bushfire"},
    "islamic_okhdood_trench": {"wildfire", "lava", "volcano", "volcanic", "magma", "eruption"},
    "islamic_earthquake_earth_split": {"earthquake", "cracked", "fissure", "canyon", "desert", "dry", "ground"},
    "islamic_mountains_crumbling": {"avalanche", "rockslide", "landslide", "rocks", "cliff", "mountain"},
    "islamic_lut_upside_stones": {"avalanche", "rockslide", "rocks", "volcano", "ash", "eruption"},
    "islamic_thunderstorm_saiqah": {"lightning", "thunder", "thunderstorm", "bolt", "storm"},
    "islamic_tsunami_boiling_seas": {"tsunami", "wave", "waves", "ocean", "sea", "storm"},
    "islamic_sea_parting": {"wave", "waves", "ocean", "sea", "storm"},
    "islamic_saba_gardens_dam": {"flood", "waterfall", "raging", "river", "storm", "water"},
    "islamic_super_tornado_hurricane": {"tornado", "hurricane", "cyclone", "twister", "storm"},
    "islamic_sandstorm_sarsar": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_hud_wind": {"sandstorm", "dust", "desert", "sand", "storm"},
    "islamic_blizzard_hailstorm": {"blizzard", "snowstorm", "snow", "storm"},
    "islamic_cosmic_explosion": {"space", "galaxy", "nebula", "supernova", "cosmos", "stars"},
    "islamic_stars_planets_collision": {"space", "asteroid", "meteor", "stars", "galaxy", "planet"},
    "islamic_solar_flare_collapse": {"eclipse", "sun", "solar", "space"},
}
NON_NATURE_STOCK_TAGS = {"islamic_volcano_eruption", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_super_tornado_hurricane", "world_volcano_canyon", "world_mosque_courtyard", "world_tasbih_beads", "world_lantern_courtyard", "story_wooden_boat", "story_fruit_picnic", "islamic_okhdood_trench", "islamic_kingdom_ruins_collapse"}
TAG_EXTRA_FORBIDDEN: dict[str, set[str]] = {
    "islamic_volcano_eruption": {"fuji", "snow", "glacier", "winter", "ice", "tourist", "hiking"},
    "world_volcano_canyon": {"fuji", "snow", "glacier", "winter", "ice", "tourist", "hiking"},
    "islamic_hellfire_warning": {"fuji", "snow", "flower", "rose", "sunset", "sunrise"},
    "islamic_okhdood_trench": {"fuji", "snow", "flower", "rose"},
    "islamic_earthquake_earth_split": {"excavator", "construction", "road", "car", "farm", "tractor"},
    "islamic_mountains_crumbling": {"ski", "snowboard", "climber", "hiker", "tourist", "fuji"},
    "islamic_tsunami_boiling_seas": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool", "calm"},
    "islamic_sea_parting": {"surfer", "surfing", "yacht", "cruise", "beach", "resort", "bikini", "swim", "pool"},
    "islamic_thunderstorm_saiqah": {"city", "skyline", "building", "traffic", "highway", "neon"},
    "islamic_cosmic_explosion": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa", "hud"},
    "islamic_stars_planets_collision": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sci-fi", "sdo", "nasa"},
    "islamic_solar_flare_collapse": {"astronaut", "rocket", "satellite", "iss", "spaceship", "ufo", "sdo", "nasa", "wavelength"},
}
BAD_STOCK_WORDS = set("text title intro outro logo subscribe watermark news graphic chart infographic banner template promo typography letter word alphabet font subtitle caption sign billboard screen laptop phone animation cartoon 3d render briefing interview press military army soldier exercise idf war weapon satellite radar map forecast reporter bonfire campfire fireplace hearth candle candles wax wick match matches matchstick lighter sparkler firework fireworks cigarette cigar incense torch bbq grill kitchen stove macro closeup close-up birthday romantic cozy toy miniature model city traffic street car highway skyscraper office countdown timer number numbers digits clock sdo nasa book books notebook notepad diary journal paper pages library desk study pen pencil writing handwriting newspaper magazine".split())

BAD_AUDIO_GLOBAL = set("music song singing melody guitar piano synth synthesized synthetic artificial ai-generated pad drone chord vocal speech talking voice choir violin flute orchestra instrumental spoken pronunciation wiktionary narrator narration announcer woman female male girl boy man child baby laugh scream crowd people en-us- en-uk- en-gb- de- fr- es- ll-q tts reading alarm siren kitchen sink toilet bathtub shower tap faucet glass tram car traffic highway city indoor window windshield score soundtrack ost bgm binaural chime bell bells windchime gong harp cello string strings brass organ percussion drum beat bpm album band concert symphony sonata prelude nocturne jazz rock pop electronic techno lofi jingle musical melodic harmonic oscillator".split())
KNOWN_2CHAR_BADGES = {"4K", "8K", "2K", "HD", "SD", "TV", "CH", "FX", "AI", "3D", "2D", "VS", "NO", "ID"}
STROKE_NOISE_CHARS = set("Il1|i!.,-_'\";:ا١")

AUDIO_PROFILES: dict[str, dict] = {
    "hellfire": {"queries": ["fire roaring flames", "fire crackling close", "big fire burning", "wildfire fire"], "required": {"fire", "flame", "flames", "inferno", "wildfire", "blaze", "burning", "crackling", "roaring", "firewood"}, "forbidden": {"bird", "birds", "chirp", "water", "river", "stream", "rain", "ocean", "sea", "wave", "waterfall", "candle", "match", "lighter", "stove"}, "wiki_cats": ["Category:Sounds of burning"], "post_af": "lowpass=f=1800,bass=g=4:f=80", "allow_birds": False, "allow_water": False, "allow_fire": True},
    "volcano": {"queries": ["volcano eruption", "lava rumble", "deep fire rumble", "volcano magma"], "required": {"volcano", "volcanic", "lava", "magma", "eruption", "rumble", "fire"}, "forbidden": {"bird", "birds", "chirp", "water", "ocean", "wave", "river", "stream", "waterfall", "rain", "splash", "kettle", "fountain"}, "wiki_cats": ["Category:Sounds of burning"], "post_af": "lowpass=f=700,bass=g=6:f=65", "allow_birds": False, "allow_water": False, "allow_fire": True},
    "earthquake": {"queries": ["rockslide rocks", "avalanche landslide", "falling rocks", "earthquake rumble", "boulders crashing"], "required": {"earthquake", "avalanche", "rockslide", "landslide", "rocks", "boulders", "stone", "rumble", "collapse", "debris"}, "forbidden": {"bird", "birds", "chirp", "water", "rain", "ocean", "river", "stream", "waterfall", "train"}, "wiki_cats": [], "post_af": "lowpass=f=550,bass=g=6:f=60", "allow_birds": False, "allow_water": False, "allow_fire": False},
    "thunder": {"queries": ["thunderclap thunder", "thunderstorm rain", "thunder rumble", "lightning thunder"], "required": {"thunder", "thunderstorm", "thunderclap", "lightning"}, "forbidden": {"bird", "birds", "chirp", "tweet"}, "wiki_cats": ["Category:Audio files of thunder"], "post_af": "lowpass=f=1500,bass=g=4:f=80", "allow_birds": False, "allow_water": True, "allow_fire": False},
    "rain": {"queries": ["heavy rain outdoor", "rainstorm forest", "pouring rain nature", "rain falling"], "required": {"rain", "rainfall", "rainstorm", "downpour", "pouring"}, "forbidden": {"bird", "birds", "chirp", "umbrella", "roof", "tent"}, "wiki_cats": ["Category:Sounds of rain"], "post_af": "lowpass=f=3800", "allow_birds": False, "allow_water": True, "allow_fire": False},
    "wind": {"queries": ["howling wind", "strong wind gale", "desert windstorm", "blizzard wind"], "required": {"wind", "gale", "howl", "howling", "hurricane", "tornado", "blizzard", "sandstorm", "gust", "storm"}, "forbidden": {"bird", "birds", "chirp", "water", "rain", "door"}, "wiki_cats": ["Category:Recordings of wind"], "post_af": "lowpass=f=1400", "allow_birds": False, "allow_water": False, "allow_fire": False},
    "flood": {"queries": ["stormy ocean waves", "crashing sea waves", "roaring ocean surf", "raging flood river"], "required": {"ocean", "wave", "waves", "sea", "surf", "tsunami", "flood", "rapids"}, "forbidden": {"bird", "birds", "gull", "seagull", "chirp", "fire", "fountain", "stream", "brook"}, "wiki_cats": [], "post_af": "lowpass=f=2800,bass=g=4:f=90", "allow_birds": False, "allow_water": True, "allow_fire": False},
    "water_spring": {"queries": ["flowing brook stream", "mountain creek water", "gentle river stream", "natural water spring"], "required": {"stream", "brook", "creek", "river", "spring", "water"}, "forbidden": {"fire", "volcano", "ocean", "sea", "fountain", "pipe", "drain", "kettle"}, "wiki_cats": ["Category:Sounds of rivers and streams"], "post_af": "lowpass=f=3200", "allow_birds": True, "allow_water": True, "allow_fire": False},
    "waterfall": {"queries": ["waterfall nature", "waterfall cascade", "flowing waterfall"], "required": {"waterfall", "cascade"}, "forbidden": {"fire", "volcano"}, "wiki_cats": ["Category:Audio files of waterfalls"], "post_af": "lowpass=f=3400", "allow_birds": True, "allow_water": True, "allow_fire": False},
    "birds": {"queries": ["birds flock flying", "wild birds nature", "songbirds outdoor"], "required": {"bird", "birds", "songbird", "songbirds", "flock", "wings", "chirp"}, "forbidden": {"fire", "hell", "volcano", "earthquake", "thunder", "cage", "parrot"}, "wiki_cats": [], "post_af": "anull", "allow_birds": True, "allow_water": True, "allow_fire": False},
}
AUDIO_PROFILES["water_stream"] = AUDIO_PROFILES["water_spring"]

WRATH_KEYWORDS = ("hellfire", "zaqqum", "cosmic_explosion", "stars_planets", "solar_flare", "volcano", "earthquake", "mountains_crumbling", "tsunami", "tornado", "thunderstorm", "blizzard", "sandstorm", "ruins_collapse", "lut_upside", "qarun", "okhdood", "khandaq", "ark_flood", "sea_parting", "saba_gardens", "hud_wind", "yunus_whale", "sirat_bridge", "ababil", "yajuj", "pharaoh_army")


class _GeminiBankInspector:
    def __init__(self):
        raw = "\n".join([os.getenv("GEMINI_API_KEYS", ""), os.getenv("GEMINI_API_KEY", ""), os.getenv("GOOGLE_API_KEY", "")])
        self.keys = list(dict.fromkeys(k.strip() for k in re.split(r"[\s,;]+", raw) if len(k.strip()) > 20))
        self.idx, self.cooldowns, self.dead, self.dead_models = 0, {}, set(), set()
        self.models = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"]

    def available(self) -> bool:
        return len(self.keys) > len(self.dead)

    def _call(self, parts: list[dict]) -> dict | None:
        if not self.available():
            return None
        now = time.time()
        for _ in range(max(len(self.keys), 2)):
            key = None
            for _ in range(len(self.keys)):
                k = self.keys[self.idx]; self.idx = (self.idx + 1) % len(self.keys)
                if k not in self.dead and now >= self.cooldowns.get(k, 0.0):
                    key = k; break
            if not key:
                break
            for m in self.models:
                if m in self.dead_models:
                    continue
                try:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                        headers={"Content-Type": "application/json", "x-goog-api-key": key},
                        json={"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseMimeType": "application/json"}},
                        timeout=25,
                    )
                    if r.status_code in (401, 403):
                        self.dead.add(key); break
                    if r.status_code == 404:
                        self.dead_models.add(m); continue
                    if r.status_code == 429:
                        self.cooldowns[key] = time.time() + 30.0; break
                    if r.status_code == 200 and (txt := (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "").strip()):
                        return json.loads(re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.S).strip())
                except Exception:
                    continue
        return None

    def auto_tag_manual_clip(self, video_path: Path, raw_caption: str = "") -> dict | None:
        frames = _extract_check_frames(video_path)
        if not frames or not self.available():
            return {"tag": f"islamic_manual_{_file_md5(video_path)[:8]}", "scope": "islamic", "keywords_ar": raw_caption or "مشهد إسلامي يدوي", "audio_profile": "none", "prompt_en": "Manually curated Islamic clip"}
        try:
            from PIL import Image
            grid = Image.new("RGB", (540, 960), (0, 0, 0))
            for i, p in enumerate(frames[:4]):
                with Image.open(p) as im:
                    grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
            buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)
            manifest_tags = [f"{it['tag']}: {it.get('keywords_ar', '')}" for it in bank_manifest.build_manifest().get("items", []) if it.get("kind") == "world"][:90]
            prompt = (
                f"The owner manually uploaded and pre-approved this video clip to the Islamic bank.\n"
                f"User caption: '{raw_caption}'\nDO NOT reject it. Pick the closest tag from catalog OR create a new tag starting with 'islamic_manual_'.\n"
                f"Catalog tags:\n" + "\n".join(manifest_tags) + "\n"
                f'Return JSON: {{"tag": "islamic_...", "scope": "islamic|shared", "keywords_ar": "كلمات، عربية", "audio_profile": "hellfire|volcano|earthquake|thunder|rain|wind|flood|water_spring|waterfall|birds|none", "prompt_en": "short English description"}}'
            )
            res = self._call([{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}}])
            if isinstance(res, dict) and res.get("tag"):
                return res
        except Exception:
            pass
        finally:
            if frames:
                shutil.rmtree(frames[0].parent, ignore_errors=True)
        return {"tag": f"islamic_manual_{_file_md5(video_path)[:8]}", "scope": "islamic", "keywords_ar": raw_caption or "مشهد إسلامي يدوي", "audio_profile": "none", "prompt_en": "Manually curated Islamic clip"}

    def is_pure_natural_sfx(self, audio_path: Path, prof_name: str, scene_desc: str = "") -> bool:
        if prof_name not in AUDIO_PROFILES:
            return False
        if not self.available():
            return True
        prof = AUDIO_PROFILES[prof_name]
        tmp_mp3 = WORK_DIR / f"gchk_{audio_path.stem}.mp3"
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path), "-t", "8", "-ac", "1", "-ar", "22050", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp_mp3)], check=True, timeout=20)
            if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 3000:
                return False
            b64 = base64.b64encode(tmp_mp3.read_bytes()).decode("ascii")
            prompt = (
                f"Audit this outdoor nature recording for scene '{prof_name}' ({scene_desc[:120]}).\n"
                f"IMPORTANT: Real roaring fire, howling wind, thunder rumble, heavy rain, ocean waves, and falling rocks naturally sound like continuous broadband texture or deep rumble — DO NOT mark them as electronic/music!\n"
                f"RULES:\n"
                f"- has_music: true ONLY if actual musical notes, instruments, singing, chimes, bells, or rhythmic beats exist.\n"
                f"- has_speech: true if human talking/speech/singing exists.\n"
                f"- is_electronic_synth: true ONLY if obviously fake sci-fi laser or musical synth tone (false for normal fire/wind/thunder/rain/rock recordings).\n"
                f"- has_traffic_or_indoor: true if cars, city sirens, or indoor bathroom sink/toilet.\n"
                f"- has_birds, has_water, has_fire: true ONLY if clearly audible.\n"
                f"- matches_theme: true if plausible natural sound for '{prof_name}' (e.g. roaring fire for hellfire/volcano; deep rumble/rocks for earthquake/volcano; thunder/storm rain for thunder; heavy rain for rain; gale wind for wind; heavy waves for flood).\n"
                f'JSON: {{"has_music": false, "has_speech": false, "is_electronic_synth": false, "has_traffic_or_indoor": false, "has_birds": false, "has_water": false, "has_fire": false, "matches_theme": true, "heard": "short"}}'
            )
            res = self._call([{"text": prompt}, {"inlineData": {"mimeType": "audio/mp3", "data": b64}}])
            if not isinstance(res, dict):
                return True
            if res.get("has_music") is True or res.get("has_speech") is True or res.get("is_electronic_synth") is True or res.get("has_traffic_or_indoor") is True or (res.get("matches_theme") is False):
                print(f"   🚫🎵 رُفض صوت ({prof_name}): {res.get('heard', res)}", flush=True); return False
            if (not prof.get("allow_birds", False)) and (res.get("has_birds") is True):
                print(f"   🚫🐦 رُفض صوت لوجود طيور ({prof_name}): {res.get('heard', '')}", flush=True); return False
            if (not prof.get("allow_water", False)) and (res.get("has_water") is True):
                print(f"   🚫💧 رُفض صوت ماء متداخل ({prof_name}): {res.get('heard', '')}", flush=True); return False
            if (not prof.get("allow_fire", False)) and (res.get("has_fire") is True):
                print(f"   🚫🔥 رُفض صوت نار متداخل ({prof_name}): {res.get('heard', '')}", flush=True); return False
            print(f"   ✅🔊 صوت طبيعي نقي مطابق ({prof_name}): {res.get('heard', '')}", flush=True); return True
        except Exception:
            return True
        finally:
            tmp_mp3.unlink(missing_ok=True)

    def inspect_visual_media(self, img_or_frames: list[Path], task: dict, strict_literal: bool = True) -> tuple[bool, str]:
        if not self.available() or not img_or_frames:
            return True, ""
        try:
            from PIL import Image
            if len(img_or_frames) == 1:
                with Image.open(img_or_frames[0]) as im:
                    rgb = im.convert("RGB"); rgb.thumbnail((720, 1280), Image.Resampling.BILINEAR)
                    buf = io.BytesIO(); rgb.save(buf, "JPEG", quality=84)
            else:
                grid = Image.new("RGB", (540, 960), (0, 0, 0))
                for i, p in enumerate(img_or_frames[:4]):
                    with Image.open(p) as im:
                        grid.paste(im.convert("RGB").resize((270, 480), Image.Resampling.BILINEAR), ((i % 2) * 270, (i // 2) * 480))
                buf = io.BytesIO(); grid.save(buf, "JPEG", quality=80)

            allow_t = bool(task.get("allow_disbelievers_torment"))
            allow_kids = task.get("kind") in ("char_portrait", "char_action")
            if allow_t:
                h_rule = "Torment/wicked enemies ONLY: hideous disbelievers being tormented or wicked armies allowed; REJECT any prophet, angel, winged being, or calm modern people."
            elif allow_kids:
                h_rule = "Kids educational scene: modest clothed children expected; REJECT uncovered adult women."
            else:
                h_rule = "has_forbidden_humans MUST be true if ANY human, person, face, silhouette, hand, angel, winged creature, or statue appears."
            m_rule = "true ONLY if the image/frames accurately depict the expected physical elements." if strict_literal else "true if the natural elements fit the theme."

            prompt = (
                f"Strict Quality & Salafi Sharia Visual QA for scene '{task.get('tag')}'.\n"
                f"Expected scene: {str(task.get('prompt_en', ''))[:520]}\n"
                f"1. matches_description: {m_rule}\n"
                f"2. has_books_or_writing: true if ANY book, notebook, diary, paper, scroll, text, numbers, watermark, or logo appears.\n"
                f"3. has_forbidden_humans: {h_rule}\n"
                f"4. is_too_dark_or_deformed: true if mostly pitch-black solid darkness, or badly deformed/nonsensical objects.\n"
                f'JSON: {{"matches_description": true, "has_books_or_writing": false, "has_forbidden_humans": false, "is_too_dark_or_deformed": false, "fix_hint": "short English correction if rejected"}}'
            )
            res = self._call([{"text": prompt}, {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode("ascii")}}])
            if not isinstance(res, dict):
                return True, ""
            if res.get("has_books_or_writing") or res.get("has_forbidden_humans") or res.get("is_too_dark_or_deformed") or (res.get("matches_description") is False):
                hint = str(res.get("fix_hint") or res)
                print(f"   👁️🚫 رُفضت بصرياً (#{task.get('tag')}): {hint[:140]}", flush=True)
                return False, hint
            return True, ""
        except Exception:
            return True, ""


_GEMINI = _GeminiBankInspector()


def _stable_idx(tag: str, modulo: int) -> int:
    return int(hashlib.md5(tag.encode("utf-8")).hexdigest()[:8], 16) % modulo


def _file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_wrath_or_hellfire(tag: str) -> bool:
    return any(k in tag.lower() for k in WRATH_KEYWORDS)


def _is_wrath_task(task: dict) -> bool:
    return bool(task.get("is_wrath")) or _is_wrath_or_hellfire(str(task.get("tag", "")))


def _audio_profile_for_task(task: dict) -> str | None:
    if task.get("kind") in ("overlay", "char_portrait"):
        return None
    exp = str(task.get("audio_profile") or "").strip().lower()
    if exp == "none":
        return None
    if exp in AUDIO_PROFILES:
        return exp
    tag = str(task.get("tag", "")).lower()
    if "volcano" in tag: return "volcano"
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood", "sirat")): return "hellfire"
    if any(k in tag for k in ("earthquake", "earth_split", "mountains_crumbling", "ruins_collapse", "qarun", "lut_upside")): return "earthquake"
    if any(k in tag for k in ("thunder", "saiqah", "owner_two_gardens")): return "thunder"
    if any(k in tag for k in ("rain", "puddle")): return "rain"
    if any(k in tag for k in ("tornado", "sandstorm", "hud_wind", "blizzard", "khandaq", "yajuj")): return "wind"
    if any(k in tag for k in ("tsunami", "sea_parting", "ark_flood", "saba_gardens", "ocean", "sabbath", "pharaoh_army")): return "flood"
    if "waterfall" in tag: return "waterfall"
    if any(k in tag for k in ("spring", "ayyub", "twelve_springs", "calm_river", "paradise_gates", "oasis", "orchard")): return "water_spring"
    if any(k in tag for k in ("ababil", "hoopoe", "songbird")): return "birds"
    return None


def _is_space_dead_error(err_low: str) -> bool:
    return any(k in err_low for k in ("not found", "404", "sleep", "runtime error", "runtime_error", "invalid state", "build error", "build_error", "paused", "no endpoints"))


def _is_token_quota_error(err_low: str) -> bool:
    return any(k in err_low for k in ("quota", "exceeded", "zerogpu", "429", "401", "402", "403", "unauthorized", "invalid token", "depleted", "credit"))


def _mask_secrets(text: str) -> str:
    return re.sub(r"hf_[A-Za-z0-9]+", "hf_***", str(text or ""))


def _parse_hf_tokens() -> list[str]:
    return list(dict.fromkeys(re.findall(r"hf_[A-Za-z0-9]+", "\n".join([os.getenv("HF_TOKENS", ""), os.getenv("HF_TOKEN", "")]))))


def _get_pixabay_key() -> str: return (os.getenv("PIXABAY_API_KEY") or os.getenv("PIXABAY_KEY") or _CFG_PIXABAY_KEY or "").strip()
def _get_freesound_key() -> str: return (os.getenv("FREESOUND_API_KEY") or _CFG_FREESOUND_KEY or "").strip()
def _get_pexels_key() -> str: return (os.getenv("PEXELS_API_KEY") or os.getenv("PEXELS_KEY") or "").strip()


def _send_report(text: str):
    safe_txt = _mask_secrets(text)
    bot_tok = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    bank_cid = (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    print(f"📣 {safe_txt}", flush=True)
    if bot_tok and bank_cid:
        try:
            requests.post(f"https://api.telegram.org/bot{bot_tok}/sendMessage", json={"chat_id": bank_cid, "text": safe_txt[:3900], "disable_web_page_preview": True}, timeout=15)
        except Exception:
            pass


def _publish_pinned_index():
    bot_tok, bank_cid = (os.getenv("TELEGRAM_BANK_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip(), (os.getenv("TELEGRAM_BANK_CHAT_ID") or "").strip()
    if not bot_tok or not bank_cid:
        return
    clips, records = telegram_bank.load_bank_state().get("clips", {}), []
    for tag, entries in clips.items():
        if str(tag).startswith(("asma_", "nabawi_")):
            continue
        for e in (entries if isinstance(entries, list) else [entries]):
            if e.get("file_id"):
                records.append({"tag": tag, "file_id": e["file_id"], "file_unique_id": e.get("file_unique_id", ""), "md5": e.get("md5", ""), "vhash": e.get("vhash", ""), "stock_id": e.get("stock_id", ""), "audio_profile": e.get("audio_profile", ""), "origin": e.get("origin") or telegram_bank.infer_entry_origin(e, tag), "msg_id": e.get("msg_id", 0), "duration": e.get("duration", 5.0), "source": e.get("source", "api_bank")})
    if not records:
        return
    try:
        BANK_INDEX_FILE.write_text(json.dumps({"records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(3):
            with open(BANK_INDEX_FILE, "rb") as df:
                r = requests.post(f"https://api.telegram.org/bot{bot_tok}/sendDocument", data={"chat_id": bank_cid, "caption": f"📦 فهرس بنك تلجرام ({len(records)} شريحة)", "disable_notification": "true"}, files={"document": df}, timeout=45)
            if r.status_code == 429 and attempt < 2:
                time.sleep(min(20, int((r.json().get("parameters") or {}).get("retry_after", 4)))); continue
            if r.status_code == 200 and r.json().get("ok"):
                requests.post(f"https://api.telegram.org/bot{bot_tok}/pinChatMessage", data={"chat_id": bank_cid, "message_id": r.json()["result"]["message_id"], "disable_notification": "true"}, timeout=20)
            break
    except Exception:
        pass


def _purge_removed_sacred_tags():
    state = telegram_bank.load_bank_state(); clips = state.get("clips", {})
    removed = [tg for tg in list(clips.keys()) if str(tg).startswith(("asma_", "nabawi_"))]
    if removed:
        for tg in removed: del clips[tg]
        telegram_bank.save_bank_state(state)


def _is_clean_stock_metadata(text_blob: str, tag: str = "", no_people: bool = True) -> bool:
    low = (text_blob or "").lower()
    if _repo_is_safe_tag and text_blob:
        try:
            if not _repo_is_safe_tag(text_blob): return False
        except Exception: pass
    for bad in BAD_STOCK_WORDS | TAG_EXTRA_FORBIDDEN.get(tag, set()):
        if re.search(rf"\b{re.escape(bad)}\b", low): return False
    req = TAG_REQUIRED_WORDS.get(tag)
    if req and not (set(re.findall(r"[a-z]+", low)) & req) and not any(rw in low for rw in req): return False
    if no_people:
        for pw in ("woman", "girl", "man", "boy", "child", "kid", "bikini", "model", "selfie", "party", "beer", "wine", "alcohol", "crowd", "concert", "people", "person", "human", "face", "portrait", "couple", "hand", "finger"):
            if re.search(rf"\b{pw}\b", low): return False
    return True


def _extract_check_frames(mp4_path: Path) -> list[Path]:
    tmp_dir = mp4_path.parent / f"chk_{mp4_path.stem}_{random.randint(10,99)}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=0.8,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")], check=True, timeout=25)
        return sorted(tmp_dir.glob("f_*.jpg"))
    except Exception:
        return []


def _contains_human_or_face(mp4_path: Path) -> bool:
    try: import cv2
    except Exception: return False
    tmp_dir = mp4_path.parent / f"cv_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=480:-1", "-frames:v", "4", str(tmp_dir / "f_%02d.jpg")], check=True, timeout=25)
        fc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))
        pc = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_profileface.xml"))
        hog = cv2.HOGDescriptor(); hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        for p in sorted(tmp_dir.glob("f_*.jpg")):
            if (img := cv2.imread(str(p))) is None: continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if len(fc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0 or len(pc.detectMultiScale(g, 1.15, 5, minSize=(36, 36))) > 0: return True
            b, w = hog.detectMultiScale(img, winStride=(8, 8), padding=(8, 8), scale=1.05)
            if len(b) > 0 and any(float(x) > 0.70 for x in w): return True
        return False
    except Exception: return False
    finally: shutil.rmtree(tmp_dir, ignore_errors=True)


def _contains_burned_text(mp4_path: Path) -> bool:
    if not shutil.which("tesseract"): return False
    tmp_dir = mp4_path.parent / f"ocr_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=0.8,scale=720:-1", "-frames:v", "3", str(tmp_dir / "t_%02d.png")], check=True, timeout=20)
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=8).stdout or ""
        ocr_lang, cross = ("eng+ara" if "ara" in langs else "eng"), {}
        for f_idx, img_p in enumerate(sorted(tmp_dir.glob("t_*.png"))):
            res = subprocess.run(["tesseract", str(img_p), "stdout", "-l", ocr_lang, "--psm", "11", "tsv"], capture_output=True, text=True, timeout=12)
            aligned, spaced = [], []
            for line in (res.stdout or "").splitlines()[1:]:
                cols = line.split("\t")
                if len(cols) < 12: continue
                try: conf, y_px, w_px, h_px = float(cols[10]), int(cols[7]), int(cols[8]), int(cols[9])
                except Exception: continue
                raw = cols[11].strip(); c = re.sub(r"[^A-Za-z0-9\u0600-\u06FF]", "", raw)
                if h_px < 12 or w_px < 8: continue
                if conf >= 64.0 and h_px >= 14 and re.fullmatch(r"[A-Z0-9]", c): spaced.append(c)
                if len(c) < 2 or all(ch in STROKE_NOISE_CHARS for ch in c): continue
                if conf >= 86.0 and w_px >= 20 and (re.fullmatch(r"[A-Za-z\u0600-\u06FF]{3,}", c) or re.fullmatch(r"[0-9\u0660-\u0669]{3,}", c) or c.upper() in KNOWN_2CHAR_BADGES): return True
                if conf >= 76.0 and w_px >= 16 and re.search(r"[A-Za-z\u0600-\u06FF]{2,}", c): aligned.append({"raw": raw, "yc": y_px + h_px / 2.0, "h": h_px})
                if len(c) >= 3 and re.fullmatch(r"[a-z\u0600-\u06ff]{3,}", c.lower()) and conf >= 74.0:
                    cross.setdefault(c.lower(), set()).add(f_idx)
                    if len(cross[c.lower()]) >= 2: return True
            if len(spaced) >= 3: return True
            for i, t1 in enumerate(aligned):
                if sum(1 for j, t2 in enumerate(aligned) if i != j and abs(t1["yc"] - t2["yc"]) <= max(t1["h"], t2["h"]) * 0.7) >= 1: return True
        return False
    except Exception: return False
    finally: shutil.rmtree(tmp_dir, ignore_errors=True)


def _is_visible_wrath_clip(mp4_path: Path) -> bool:
    try:
        import numpy as np
        from PIL import Image
        tmp_dir = mp4_path.parent / f"dark_{mp4_path.stem}"; tmp_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=160:284", "-frames:v", "3", str(tmp_dir / "d_%02d.png")], check=True, timeout=20)
        vals = [float(np.mean(np.asarray(Image.open(p).convert("L"), dtype=np.float32))) for p in sorted(tmp_dir.glob("d_*.png"))]
        stds = [float(np.std(np.asarray(Image.open(p).convert("L"), dtype=np.float32))) for p in sorted(tmp_dir.glob("d_*.png"))]
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return not vals or (16.0 <= (sum(vals) / len(vals)) <= 190.0 and (sum(stds) / len(stds)) >= 9.0)
    except Exception: return True


def _download_valid_stock_mp4(url: str, out_raw: Path, task: dict, no_people: bool = True, is_wrath: bool = False, used_md5s: set[str] | None = None, used_vhashes: set[str] | None = None) -> tuple[bool, str]:
    tmp_dl = WORK_DIR / f"dl_{out_raw.stem}.mp4"
    try:
        r = requests.get(url, headers=UA_HEADER, timeout=50, stream=True)
        if r.status_code != 200: return False, ""
        with open(tmp_dl, "wb") as f:
            for ch in r.iter_content(65536): f.write(ch)
        if not tmp_dl.exists() or tmp_dl.stat().st_size < 70000: return False, ""
        dl_md5 = _file_md5(tmp_dl)
        if used_md5s is not None and dl_md5 in used_md5s: return False, ""
        info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(tmp_dl)], capture_output=True, text=True, timeout=15).stdout or "{}")
        dur, st0 = float((info.get("format") or {}).get("duration") or 0), (info.get("streams") or [{}])[0]
        if dur < 3.8 or max(int(st0.get("width") or 0), int(st0.get("height") or 0)) < 720: return False, ""
        ss = 1.0 if dur >= 7.0 else (0.4 if dur >= 5.8 else 0.0)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-i", str(tmp_dl), "-t", "5.20", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an", str(out_raw)], check=True, timeout=60)
        if not out_raw.exists() or out_raw.stat().st_size < 35000: return False, ""
        vh = telegram_bank.compute_video_vhash(out_raw)
        if vh and used_vhashes is not None and vh in used_vhashes:
            out_raw.unlink(missing_ok=True); return False, ""
        if (no_people and _contains_human_or_face(out_raw)) or _contains_burned_text(out_raw) or (is_wrath and not _is_visible_wrath_clip(out_raw)):
            out_raw.unlink(missing_ok=True); return False, ""
        frames = _extract_check_frames(out_raw)
        vis_ok, _ = _GEMINI.inspect_visual_media(frames, task, strict_literal=False)
        if frames: shutil.rmtree(frames[0].parent, ignore_errors=True)
        if not vis_ok:
            out_raw.unlink(missing_ok=True); return False, ""
        if used_md5s is not None: used_md5s.add(dl_md5)
        if vh and used_vhashes is not None: used_vhashes.add(vh)
        return True, vh
    except Exception: return False, ""
    finally: tmp_dl.unlink(missing_ok=True)


def _fetch_open_stock_clip(task: dict, out_raw: Path, used_urls: set[str], used_stock_ids: set[str], used_md5s: set[str], used_vhashes: set[str]) -> tuple[bool, str, str, str]:
    tag = str(task.get("tag", ""))
    if task.get("prefer_ai") or task.get("kind") in ("overlay", "char_portrait", "char_action"): return False, "", "", ""
    queries = STOCK_QUERY_MAP.get(tag) or task.get("stock_queries")
    if not queries: return False, "", "", ""
    no_people, is_wrath = (not task.get("allow_disbelievers_torment")), _is_wrath_task(task)
    if pexels_key := _get_pexels_key():
        for page in (1, 2, 3):
            for q in queries[:3]:
                try:
                    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": pexels_key}, params={"query": q, "orientation": "portrait", "per_page": 12, "page": page}, timeout=15)
                    for v in (r.json().get("videos", []) if r.status_code == 200 else []):
                        sid, dur = f"pexels:{v.get('id')}", float(v.get("duration") or 0)
                        if sid in used_stock_ids or dur < 4 or dur > 45 or not _is_clean_stock_metadata(v.get("url", ""), tag, no_people): continue
                        fs = sorted([f for f in (v.get("video_files") or []) if max(int(f.get("width") or 0), int(f.get("height") or 0)) >= 720], key=lambda x: abs(int(x.get("height") or 0) - 1280))
                        if fs and (u := fs[0].get("link")) and u not in used_urls:
                            ok_dl, vh = _download_valid_stock_mp4(u, out_raw, task, no_people, is_wrath, used_md5s, used_vhashes)
                            if ok_dl:
                                used_urls.add(u); used_stock_ids.add(sid); return True, "stock:pexels_hd", sid, vh
                except Exception: continue
    if pixabay_key := _get_pixabay_key():
        for page in (1, 2, 3):
            for q in queries[:3]:
                try:
                    params = {"key": pixabay_key, "q": q, "video_type": "film", "order": "popular", "safesearch": "true", "per_page": 15, "page": page, "min_width": 720, "min_height": 720} | ({"category": "nature"} if tag not in NON_NATURE_STOCK_TAGS else {})
                    r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=15)
                    for hit in (r.json().get("hits", [])[:12] if r.status_code == 200 else []):
                        sid, dur = f"pixabay:{hit.get('id')}", float(hit.get("duration") or 0)
                        if sid in used_stock_ids or dur < 4 or dur > 45 or not _is_clean_stock_metadata(hit.get("tags", ""), tag, no_people): continue
                        vs = hit.get("videos", {}); u = (vs.get("large") or {}).get("url") or (vs.get("medium") or {}).get("url")
                        if u and u not in used_urls:
                            ok_dl, vh = _download_valid_stock_mp4(u, out_raw, task, no_people, is_wrath, used_md5s, used_vhashes)
                            if ok_dl:
                                used_urls.add(u); used_stock_ids.add(sid); return True, "stock:pixabay_hd", sid, vh
                except Exception: continue
    return False, "", "", ""


def _clean_positive_prompt(task: dict, fix_hint: str = "") -> str:
    raw = re.sub(r",?\s*\bno\s+[a-zA-Z0-9_\-\s]+(?=,|$)", "", str(task.get("prompt_en", "")), flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")
    kind = task.get("kind", "world")
    extra = f" CRITICAL FIX: {fix_hint}." if fix_hint else ""
    if task.get("allow_disbelievers_torment"):
        return f"Photorealistic IMAX 70mm cinema: {raw}. Vivid firelight and rim illumination showing every foreground and background detail clearly (never pitch-black), vertical 9:16, zero books, zero text.{extra}"
    if _is_wrath_task(task):
        return f"Photorealistic IMAX 70mm documentary cinematography: {raw}. Clear dramatic volumetric storm/fire lighting revealing every physical detail, uninhabited, vertical 9:16, zero humans, zero books, zero text.{extra}"
    if kind == "overlay":
        return f"Pure solid pitch-black void background with vibrant luminous particles: {raw}. Zero text."
    if kind in ("char_portrait", "char_action"):
        return f"Live-action natural cinema film: {raw}. 100% realistic skin and modest linen textures, vertical 9:16, zero books, zero text.{extra}"
    return f"Photorealistic IMAX 70mm nature documentary: {raw}. Clear natural sunlight/moonlight revealing crisp physical realism, vertical 9:16, strictly zero humans, zero books, zero notebooks, zero text.{extra}"


def _motion_prompt_for_i2v(task: dict) -> str:
    if custom := str(task.get("motion_prompt_en") or "").strip(): return custom
    tag = str(task.get("tag", "")).lower()
    if any(k in tag for k in ("hellfire", "zaqqum", "okhdood")): return "Roaring hellfire flames and glowing amber sparks surging upward through dark ash smoke with bright fiery illumination."
    if any(k in tag for k in ("yajuj", "pharaoh_army")): return "Endless terrifying dark swarm or roaring black storm ocean walls crashing violently under bright storm lightning."
    if any(k in tag for k in ("cosmic_explosion", "stars_planets", "solar_flare")): return "Cosmic supernova shockwave tearing across deep space, shattering glowing worlds."
    if "volcano" in tag: return "Violent supervolcano eruption blasting fountains of glowing molten magma into ash plumes struck by lightning."
    if any(k in tag for k in ("earthquake", "earth_split", "qarun", "mountains_crumbling", "ruins_collapse")): return "Mega-earthquake ripping earth surface open as towering mountains and stone cliffs shatter into dust clouds."
    if any(k in tag for k in ("tsunami", "saba_gardens_dam")): return "Monstrous 300-foot ocean tsunami wave crashing across stormy seas illuminated by lightning."
    if "ark_flood" in tag: return "Colossal bare wooden Ark rising over mountain-high storm waves illuminated by lightning, zero flags or banners."
    if any(k in tag for k in ("tornado", "hud_wind", "sandstorm")): return "Supercell tornado vortex and towering desert sandstorm tearing across plains."
    if any(k in tag for k in ("thunderstorm", "saiqah", "owner_two_gardens")): return "Churning storm clouds split repeatedly by blinding jagged lightning bolts amidst torrential rain."
    if any(k in tag for k in ("spring", "ayyub", "twelve_springs", "waterfall")): return "Clear natural water gushing and flowing continuously over sunlit desert rock and stone."
    return "Smooth fluid continuous natural IMAX cinema motion with realistic wind, water, and atmospheric depth."


def _negative_prompt(task: dict) -> str:
    base = "book, books, notebook, diary, journal, paper, pages, writing, handwriting, text, letters, numbers, watermark, subtitle, logo, Arabic letters, toy, miniature, diorama, cartoon, anime, camera shake, static frozen frame, pitch-black underexposed"
    tag = str(task.get("tag", ""))
    if "ark_flood" in tag: base += ", flag, flags, banner, pennant, modern ship"
    if task.get("kind") == "overlay": return "white background, gray background, landscape, static, text, books"
    if task.get("kind") in ("char_portrait", "char_action"): return base + ", beard, mustache, uncovered female hair, extra fingers"
    if task.get("allow_disbelievers_torment"): return base + ", smiling, happy, angel, prophet"
    if task.get("strict_islamic") or task.get("scope") == "islamic" or tag.startswith("world_miracle_"): return base + ", human, person, man, woman, child, face, hand, bodies, angel, winged figure, prophet, statue, idol, alcohol, musical instrument"
    return base + ", modern cars, ugly face"


def _verify_video_motion(mp4_path: Path, is_overlay: bool = False) -> tuple[bool, float]:
    try:
        import numpy as np
        from PIL import Image
        tmp_frames = WORK_DIR / f"chk_{mp4_path.stem}"; tmp_frames.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", "fps=1,scale=96:160", "-frames:v", "5", str(tmp_frames / "f_%02d.png")], check=True, timeout=30)
        imgs = sorted(tmp_frames.glob("f_*.png"))
        if len(imgs) < 3: shutil.rmtree(tmp_frames, ignore_errors=True); return False, 0.0
        arrs = [np.asarray(Image.open(p).convert("L"), dtype=np.float32) for p in imgs]
        mad = sum(float(np.mean(np.abs(arrs[i + 1] - arrs[i]))) for i in range(len(arrs) - 1)) / max(1, len(arrs) - 1)
        shutil.rmtree(tmp_frames, ignore_errors=True); return (mad >= (0.30 if is_overlay else 1.1)), round(mad, 2)
    except Exception: return True, 99.0


def _get_audio_dur(path: Path) -> float:
    try: return float((subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=15).stdout or "").strip() or 0)
    except Exception: return 0.0


def _measure_band_mean(media_path: Path, af_filter: str) -> float:
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(media_path), "-t", "8", "-af", f"{af_filter},volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
        m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", r.stderr or "")
        return float(m.group(1)) if m else -99.0
    except Exception: return -99.0


def _passes_spectral_audit(media_path: Path, profile_cfg: dict) -> bool:
    return _measure_band_mean(media_path, "anull") > -52.0


def _encode_vertical_hd(src_mp4: Path, out_mp4: Path, is_overlay: bool = False, tag: str = "", force_wrath: bool = False) -> bool:
    color_fx = "format=yuv420p" if is_overlay else "unsharp=5:5:0.5:3:3:0.2,eq=contrast=1.08:brightness=0.02:gamma=1.10:saturation=1.15,format=yuv420p"
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_mp4), "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=24,{color_fx},setsar=1", "-map", "0:v", "-t", "5.0", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "2200k", "-bufsize", "4400k", "-movflags", "+faststart", "-fps_mode", "cfr", str(out_mp4)], check=True, timeout=120)
        return out_mp4.exists() and out_mp4.stat().st_size > 20000
    except Exception: return False


def _new_gradio_client(space_id: str, hf_token: str):
    from gradio_client import Client
    sig = inspect.signature(Client.__init__); kw = {"verbose": False} if "verbose" in sig.parameters else {}
    if "token" in sig.parameters: kw["token"] = hf_token or None
    elif "hf_token" in sig.parameters: kw["hf_token"] = hf_token or None
    return Client(space_id, **kw)


def _extract_media_from_gradio_result(res) -> str | None:
    if isinstance(res, str) and Path(res).exists(): return res
    if isinstance(res, dict):
        for k in ("video", "image", "audio", "value", "path", "url"):
            v = res.get(k)
            if isinstance(v, str) and Path(v).exists(): return v
            if isinstance(v, dict) and v.get("path") and Path(v["path"]).exists(): return v["path"]
    if isinstance(res, (list, tuple)):
        for item in res:
            if found := _extract_media_from_gradio_result(item): return found
    return None


def _mux_synced_audio_onto_video(video_mp4: Path, audio_media: Path, final_mp4: Path, profile_cfg: dict, prof_name: str, scene_desc: str = "") -> bool:
    if not _passes_spectral_audit(audio_media, profile_cfg) or not _GEMINI.is_pure_natural_sfx(audio_media, prof_name, scene_desc):
        return False
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_mp4), "-stream_loop", "-1", "-i", str(audio_media), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-af", f"{profile_cfg.get('post_af', 'anull')},loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:st=0:d=0.25:curve=hsin,afade=t=out:st=4.40:d=0.60:curve=hsin", "-movflags", "+faststart", "-shortest", str(final_mp4)], check=True, timeout=90)
        return final_mp4.exists() and final_mp4.stat().st_size > 25000
    except Exception: return False


def _meta_matches_audio_profile(meta_blob: str, prof: dict) -> bool:
    low = (meta_blob or "").lower()
    if any(re.search(rf"\b{re.escape(bw)}\b", low) for bw in BAD_AUDIO_GLOBAL) or any(re.search(rf"\b{re.escape(fw)}\b", low) for fw in prof.get("forbidden", set())): return False
    req = prof.get("required", set())
    return not req or any(re.search(rf"\b{re.escape(rw)}\b", low) for rw in req)


def _attach_sfx_from_freesound(video_mp4: Path, prof_name: str, out_mp4: Path, scene_desc: str = "") -> bool:
    fs_key, prof = _get_freesound_key(), AUDIO_PROFILES[prof_name]
    if not fs_key or not prof.get("queries"): return False
    checked = 0
    for lic in ('license:"Creative Commons 0" duration:[4 TO 180]', "duration:[4 TO 180]"):
        for q in prof["queries"]:
            try:
                r = requests.get("https://freesound.org/apiv2/search/text/", params={"query": q, "filter": lic, "sort": "downloads_desc", "fields": "id,name,previews,tags,description", "page_size": 40, "token": fs_key}, timeout=15)
                for s in (r.json().get("results") or [] if r.status_code == 200 else []):
                    if checked >= 22: return False
                    if not _meta_matches_audio_profile(f"{s.get('name', '')} {s.get('description', '')} {' '.join(s.get('tags') or [])}", prof): continue
                    if not (preview := (s.get("previews") or {}).get("preview-hq-mp3", "")): continue
                    checked += 1
                    tmp_mp3 = WORK_DIR / f"fs_{s['id']}.mp3"
                    try:
                        dl = requests.get(preview, timeout=20, stream=True)
                        if dl.status_code == 200:
                            with open(tmp_mp3, "wb") as f:
                                for ch in dl.iter_content(32768): f.write(ch)
                            if tmp_mp3.exists() and tmp_mp3.stat().st_size >= 20000 and _get_audio_dur(tmp_mp3) >= 3.0 and _mux_synced_audio_onto_video(video_mp4, tmp_mp3, out_mp4, prof, prof_name, scene_desc): return True
                    finally: tmp_mp3.unlink(missing_ok=True)
            except Exception: continue
    return False


def _attach_sfx_from_wikimedia(video_mp4: Path, prof_name: str, out_mp4: Path, scene_desc: str = "") -> bool:
    prof, urls = AUDIO_PROFILES[prof_name], []
    for cat in prof.get("wiki_cats") or []:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA_HEADER, params={"action": "query", "generator": "categorymembers", "gcmtitle": cat, "gcmtype": "file", "gcmlimit": "25", "prop": "imageinfo|categories", "iiprop": "url|mime|size", "cllimit": "30", "format": "json"}, timeout=15)
            for pg in ((r.json().get("query") or {}).get("pages", {}).values() if r.status_code == 200 else []):
                ii = (pg.get("imageinfo") or [{}])[0]; cats_t = " ".join(str(c.get("title") or "") for c in (pg.get("categories") or []))
                mime = str(ii.get("mime") or "").lower()
                if _meta_matches_audio_profile(f"{pg.get('title', '')} {cats_t}", prof) and (mime.startswith("audio/") or "ogg" in mime) and 25_000 <= int(ii.get("size") or 0) <= 12_000_000:
                    urls.append(ii["url"])
        except Exception: pass
    random.shuffle(urls)
    for idx, u in enumerate(urls[:6]):
        tmp_aud = WORK_DIR / f"wk_aud_{idx}"
        try:
            dl = requests.get(u, headers=UA_HEADER, timeout=20, stream=True)
            if dl.status_code == 200:
                with open(tmp_aud, "wb") as f:
                    for ch in dl.iter_content(32768): f.write(ch)
                if tmp_aud.exists() and tmp_aud.stat().st_size >= 25000 and _get_audio_dur(tmp_aud) >= 3.5 and _mux_synced_audio_onto_video(video_mp4, tmp_aud, out_mp4, prof, prof_name, scene_desc): return True
        except Exception: pass
        finally: tmp_aud.unlink(missing_ok=True)
    return False


def _gradio_img_worker(sp: str, tok: str, prompt: str, seed: int, out_jpg_str: str, q):
    try:
        cl = _new_gradio_client(sp, tok)
        eps = (cl.view_api(return_format="dict")).get("named_endpoints") or {}
        ep, spec = next(((en, es) for en, es in eps.items() if "prompt" in " ".join(str(p.get("parameter_name", "")).lower() for p in (es.get("parameters") or []))), (None, None))
        if not ep: q.put({"ok": False, "err": "no prompt ep", "dead": True, "tok_err": False}); return
        ckw = {}
        for p in spec.get("parameters") or []:
            pn = str(p.get("parameter_name") or ""); low = pn.lower()
            if "prompt" in low: ckw[pn] = prompt
            elif "width" in low: ckw[pn] = 768
            elif "height" in low: ckw[pn] = 1344
            elif "seed" in low and "random" not in low: ckw[pn] = seed
            elif "randomize" in low: ckw[pn] = False
            elif "step" in low: ckw[pn] = 4
            elif p.get("parameter_has_default"): ckw[pn] = p.get("parameter_default")
        img_p = _extract_media_from_gradio_result(cl.predict(**ckw, api_name=ep))
        if img_p and Path(str(img_p)).exists():
            shutil.copy2(str(img_p), out_jpg_str); q.put({"ok": True}); return
        q.put({"ok": False, "err": "empty image", "dead": False, "tok_err": False})
    except Exception as e:
        err = _mask_secrets(str(e)); low = err.lower()
        q.put({"ok": False, "err": err[:150], "dead": _is_space_dead_error(low), "tok_err": _is_token_quota_error(low)})


def _make_keyframe_image(task: dict, hf_tokens: list[str], out_jpg: Path, exhausted_tokens: set[str] | None = None, dead_spaces: set[str] | None = None) -> tuple[bool, str]:
    from huggingface_hub import InferenceClient
    ex_tok = exhausted_tokens if exhausted_tokens is not None else set()
    d_sp = dead_spaces if dead_spaces is not None else set()
    fix_hint, last_err = "", "HF tokens exhausted"
    ctx = multiprocessing.get_context("spawn")

    for attempt in range(2):
        prompt = _clean_positive_prompt(task, fix_hint)
        generated = False
        active = [t for t in hf_tokens if t not in ex_tok]
        for tok in active[:3]:
            for prov in ("hf-inference", None):
                for mdl in HF_IMAGE_MODELS:
                    try:
                        kw = {"token": tok, "timeout": 22}
                        if prov: kw["provider"] = prov
                        img = InferenceClient(**kw).text_to_image(prompt=prompt, model=mdl, width=768, height=1344, num_inference_steps=4)
                        img.save(out_jpg, "JPEG", quality=94)
                        if out_jpg.exists() and out_jpg.stat().st_size > 15000:
                            generated = True; break
                    except Exception as e:
                        err = _mask_secrets(str(e))
                        last_err = f"HF-Img({mdl}): {err[:120]}"
                        if _is_token_quota_error(err.lower()): ex_tok.add(tok); break
                if generated or tok in ex_tok: break
            if generated: break

        if not generated:
            active = [t for t in hf_tokens if t not in ex_tok]
            for sp in HF_IMAGE_SPACES:
                if sp in d_sp: continue
                for tok in (active[:2] or ([""] if not hf_tokens else [])):
                    q = ctx.Queue()
                    proc = ctx.Process(target=_gradio_img_worker, args=(sp, tok, prompt, 1000 + _stable_idx(task["tag"], 90000) + attempt * 73, str(out_jpg), q))
                    proc.start(); proc.join(timeout=35)
                    if proc.is_alive():
                        proc.terminate(); proc.join(4)
                        if proc.is_alive(): proc.kill()
                        last_err = f"Gradio({sp}) timeout 35s"; break
                    try: res = q.get_nowait()
                    except Exception: break
                    if res.get("ok") and out_jpg.exists() and out_jpg.stat().st_size > 15000:
                        generated = True; break
                    last_err = f"Gradio({sp}): {res.get('err', '')}"
                    if res.get("dead"): d_sp.add(sp); break
                    if res.get("tok_err") and tok: ex_tok.add(tok); continue
                    break
                if generated: break

        if not generated:
            print(f"   ⚠️ تعذر توليد الصورة المفتاحية (#{task['tag']}): {last_err}", flush=True)
            return False, last_err
        vis_ok, new_hint = _GEMINI.inspect_visual_media([out_jpg], task, strict_literal=True)
        if vis_ok: return True, ""
        fix_hint = new_hint; last_err = f"Vision QA rejected keyframe: {new_hint[:100]}"
        out_jpg.unlink(missing_ok=True)
    return False, last_err


def _animate_flux_image_to_cinema(kf_jpg: Path, out_raw: Path) -> bool:
    if not kf_jpg.exists(): return False
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", "5.0", "-i", str(kf_jpg), "-vf", "scale=1440:2560:flags=lanczos,zoompan=z='min(zoom+0.0015,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=120:s=720x1280:fps=24,format=yuv420p", "-t", "5.0", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-an", str(out_raw)], check=True, timeout=90)
        return out_raw.exists() and out_raw.stat().st_size > 35000
    except Exception: return False


def _call_hf_space_dynamic(space_id: str, hf_token: str, prompt: str, neg_prompt: str, img_path: Path | None, out_raw: Path) -> tuple[bool, str, bool]:
    from gradio_client import handle_file
    try:
        client = _new_gradio_client(space_id, hf_token)
        endpoints = (client.view_api(return_format="dict")).get("named_endpoints") or {}
        chosen_ep, chosen_spec = None, None
        for ep_name, ep_spec in endpoints.items():
            if "prompt" in " ".join(str(p.get("parameter_name", "")).lower() for p in (ep_spec.get("parameters") or [])):
                chosen_ep, chosen_spec = ep_name, ep_spec
                if (img_path and any(k in ep_name.lower() for k in ("image_to_video", "i2v", "generate_video"))) or ((not img_path) and "text_to_video" in ep_name.lower()): break
        if not chosen_ep: return False, f"no prompt endpoint in {space_id}", False
        tw, th = (512, 896) if "ltx" in space_id.lower() else (480, 832); call_kw = {}
        for p in chosen_spec.get("parameters") or []:
            pname, plabel, py_type = str(p.get("parameter_name") or ""), str(p.get("label") or "").lower(), str(p.get("python_type") or "").lower(); low = pname.lower()
            if "image" in low or "img" in low or "image" in plabel:
                call_kw[pname] = handle_file(str(img_path)) if (img_path and img_path.exists() and "end" not in low and "last" not in low and ("dict" in py_type or "filepath" in py_type or "image" in plabel)) else (p.get("parameter_default") if p.get("parameter_has_default") else None)
            elif low == "mode": call_kw[pname] = "image-to-video" if (img_path and img_path.exists()) else "text-to-video"
            elif "negative" in low or "negative" in plabel: call_kw[pname] = neg_prompt
            elif "prompt" in low or "prompt" in plabel: call_kw[pname] = prompt
            elif "duration" in low or "second" in low: call_kw[pname] = 3
            elif "width" in low: call_kw[pname] = tw
            elif "height" in low: call_kw[pname] = th
            elif "aspect" in low: call_kw[pname] = "9:16"
            elif "step" in low: ds = p.get("parameter_default"); call_kw[pname] = max(4, min(6, int(ds))) if isinstance(ds, (int, float)) else 6
            elif "randomize" in low: call_kw[pname] = True
            elif p.get("parameter_has_default"): call_kw[pname] = p.get("parameter_default")
        vid_file = _extract_media_from_gradio_result(client.predict(**call_kw, api_name=chosen_ep))
        if vid_file and Path(vid_file).exists(): shutil.copy2(vid_file, out_raw); return True, f"hf:{space_id}", False
        return False, f"no video from {space_id}", False
    except Exception as e:
        err = _mask_secrets(str(e)); return False, f"{space_id}: {err[:200]}", _is_token_quota_error(err.lower())


def _hf_single_space_worker(space_id: str, tok: str, prompt: str, neg: str, kf_str: str, out_raw_str: str, q):
    try:
        ok, msg, is_tok = _call_hf_space_dynamic(space_id, tok, prompt, neg, Path(kf_str) if kf_str else None, Path(out_raw_str))
        q.put({"ok": ok, "src": msg, "err": msg, "tok_err": is_tok, "dead": _is_space_dead_error(msg.lower()) and not ok})
    except Exception as e:
        q.put({"ok": False, "err": _mask_secrets(str(e)[:180]), "tok_err": False, "dead": False})


def _generate_via_hf_zerogpu(task: dict, hf_tokens: list[str], exhausted_tokens: set[str], dead_spaces: set[str], out_raw: Path) -> tuple[bool, str]:
    kf_jpg = WORK_DIR / f"kf_{task['tag']}.jpg"; motion_p, neg = _motion_prompt_for_i2v(task), _negative_prompt(task)
    has_kf, kf_err = _make_keyframe_image(task, hf_tokens, kf_jpg, exhausted_tokens, dead_spaces)
    ctx, last_err = multiprocessing.get_context("spawn"), kf_err or "ZeroGPU quota exhausted"
    if not has_kf:
        return False, last_err
    try:
        active_tokens = [t for t in hf_tokens if t not in exhausted_tokens]
        if active_tokens:
            space_jobs = [(sp, motion_p, str(kf_jpg)) for sp in HF_I2V_SPACES if sp not in dead_spaces]
            for sp, sp_prompt, kf_arg in space_jobs[:2]:
                for tok in list(active_tokens):
                    if tok in exhausted_tokens: continue
                    q = ctx.Queue(); proc = ctx.Process(target=_hf_single_space_worker, args=(sp, tok, sp_prompt, neg, kf_arg, str(out_raw), q))
                    proc.start(); proc.join(timeout=HF_SPACE_TIMEOUT_SEC)
                    if proc.is_alive():
                        proc.terminate(); proc.join(5)
                        if proc.is_alive(): proc.kill()
                        last_err = f"{sp} timeout ({HF_SPACE_TIMEOUT_SEC}s)"; break
                    try: res = q.get_nowait()
                    except Exception: continue
                    if res.get("dead"): dead_spaces.add(sp); break
                    if res.get("ok") and out_raw.exists() and out_raw.stat().st_size > 20000: return True, str(res.get("src") or f"hf:{sp}")
                    last_err = str(res.get("err") or last_err)
                    if res.get("tok_err"): exhausted_tokens.add(tok); continue
                    break
        if _animate_flux_image_to_cinema(kf_jpg, out_raw): return True, "flux_cinema_motion"
    finally: kf_jpg.unlink(missing_ok=True)
    return False, last_err


def _generate_via_deapi(task: dict, api_key: str, out_raw: Path) -> tuple[bool, str]:
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json", "Content-Type": "application/json"}
    payload = {"model": DEAPI_MODEL, "prompt": _clean_positive_prompt(task), "width": 768, "height": 1344, "frames": 120, "fps": 24, "seed": 1000 + _stable_idx(task["tag"], 900000)}
    req_id = ""
    for _ in range(2):
        try:
            r = requests.post(f"{DEAPI_BASE}/api/v2/videos/generations", headers=headers, json=payload, timeout=45)
        except Exception as e:
            return False, f"deAPI conn error: {str(e)[:120]}"
        if r.status_code == 429: time.sleep(25); continue
        if r.status_code not in (200, 201, 202):
            return False, f"deAPI HTTP {r.status_code}: {r.text[:160]}"
        if req_id := ((r.json().get("data") or {}).get("request_id") or r.json().get("request_id") or ""): break
    if not req_id: return False, "deAPI: no request_id"
    t0 = time.time()
    while (time.time() - t0) < 240:
        time.sleep(6); jr = requests.get(f"{DEAPI_BASE}/api/v2/jobs/{req_id}", headers=headers, timeout=30)
        if jr.status_code != 200: continue
        jdata = jr.json().get("data") or jr.json(); status = str(jdata.get("status", "")).lower()
        if status == "done":
            dl = requests.get(jdata.get("result_url") or jdata.get("url") or "", stream=True, timeout=120)
            if dl.status_code == 200:
                with open(out_raw, "wb") as f:
                    for ch in dl.iter_content(65536): f.write(ch)
                return True, "deapi"
            return False, "deAPI download failed"
        if status in ("error", "failed", "canceled"): return False, f"deAPI error: {jdata}"
    return False, "deAPI timeout"


def _build_pending_lists(mode: str) -> tuple[list[dict], list[dict], int]:
    items = [it for it in bank_manifest.build_manifest().get("items", []) if not str(it.get("tag", "")).startswith(("asma_", "nabawi_"))]
    seen = {it.get("tag") for it in items if it.get("tag")}
    if bank_extra_catalog is not None:
        for extra in bank_extra_catalog.get_extra_items():
            tg = str(extra.get("tag", ""))
            if tg and not tg.startswith(("asma_", "nabawi_")) and tg not in seen: items.append(extra); seen.add(tg)
    existing = set(telegram_bank.load_bank_state().get("clips", {}).keys())
    pending = [it for it in items if (_is_wrath_task(it) if REBUILD_WRATH else it.get("tag") not in existing)]
    gemini_tags = {it["tag"] for it in bank_manifest._load_gemini_catalog_items()}
    if mode == "gemini": pending = [it for it in pending if it.get("tag") in gemini_tags]
    elif mode == "stock": pending = [it for it in pending if (it.get("tag") in STOCK_QUERY_MAP or it.get("stock_queries"))] or pending
    elif mode == "wrath": pending = [it for it in pending if _is_wrath_task(it)] or pending
    elif mode == "miracles": pending = [it for it in pending if str(it.get("tag", "")).startswith("world_miracle_")] or pending
    elif mode == "overlay": pending = [it for it in pending if it.get("kind") == "overlay"] or pending
    else:
        po = ["islamic_volcano_eruption", "islamic_hellfire_warning", "islamic_okhdood_trench", "islamic_earthquake_earth_split", "islamic_mountains_crumbling", "islamic_thunderstorm_saiqah", "islamic_tsunami_boiling_seas", "islamic_super_tornado_hurricane", "islamic_sandstorm_sarsar", "islamic_blizzard_hailstorm", "islamic_cosmic_explosion", "islamic_stars_planets_collision", "islamic_solar_flare_collapse", "islamic_moon_splitting", "islamic_sea_parting", "islamic_saba_gardens_dam", "islamic_kingdom_ruins_collapse", "islamic_hellfire_black_darkness", "islamic_hellfire_sparks_smoke", "islamic_hellfire_zaqqum_boiling", "islamic_hellfire_chains_abyss", "islamic_hellfire_faces_tar", "islamic_hellfire_gates_zamharir", "islamic_ark_flood", "islamic_yajuj_majuj_swarm", "islamic_pharaoh_army_drowning", "islamic_qarun_swallowed_earth"]
        pending.sort(key=lambda x: (-1 if x["tag"] in gemini_tags else (po.index(x["tag"]) if x["tag"] in po else (30 if (x.get("scope") == "islamic" and x["tag"] in STOCK_QUERY_MAP) else (45 if x["tag"] in STOCK_QUERY_MAP else (60 if x.get("scope") == "islamic" else 80)))), x["tag"]))
    stock_pool = [it for it in pending if (it.get("tag") in STOCK_QUERY_MAP or it.get("stock_queries"))]
    return pending, stock_pool, len(items)


def main():
    try:
        deapi_key, hf_tokens = (os.getenv("DEAPI_API_KEY") or os.getenv("DEAPI_KEY") or "").strip(), _parse_hf_tokens()
        if not deapi_key and not hf_tokens and not (_get_pixabay_key() or _get_pexels_key()): raise RuntimeError("❌ لا توجد مفاتيح مصادر متاحة.")
        if RESET_BANK: telegram_bank.reset_bank_state()
        else:
            _purge_removed_sacred_tags()
            telegram_bank.sync_from_bot_updates(prune_deleted=True, auto_tagger=_GEMINI.auto_tag_manual_clip)
        pending_all, stock_pool, total_items = _build_pending_lists(BATCH_MODE)
        if not pending_all: _send_report("🎉 [المخزن] لا توجد شرائح معلقة!"); return
        has_ai = bool(deapi_key or hf_tokens); work_queue = list(pending_all) if (has_ai and BATCH_MODE != "stock") else list(stock_pool)
        if not work_queue: return
        _, used_md5s, used_stock_ids = telegram_bank.get_used_media_fingerprints()
        used_vhashes = telegram_bank.get_used_vhashes()
        used_stock_urls, exhausted_tokens, dead_spaces, ok_tags, failed, attempted_tags, idx = set(), set(), set(), [], [], set(), 0
        while work_queue and len(ok_tags) < BATCH_SIZE and idx < BATCH_SIZE * 2:
            ai_ok = bool(deapi_key) or (len(exhausted_tokens) < len(hf_tokens))
            task = work_queue.pop(0); tag = task["tag"]
            if tag in attempted_tags: continue
            if (not ai_ok or BATCH_MODE == "stock") and tag not in STOCK_QUERY_MAP and not task.get("stock_queries"):
                if BATCH_MODE == "gemini": break
                if rep := next((it for it in stock_pool if it["tag"] not in attempted_tags), None): task, tag = rep, rep["tag"]
                else: continue
            attempted_tags.add(tag); idx += 1; is_ov = task.get("kind") == "overlay"
            raw_mp4, hd_mp4, hd_av = WORK_DIR / f"raw_{tag}.mp4", WORK_DIR / f"{tag}.mp4", WORK_DIR / f"{tag}_av.mp4"; t0 = time.time()
            ok, src_used, stock_id, origin_tag, vhash = False, "", "", "ai_drawn", ""
            if BATCH_MODE != "stock":
                if deapi_key:
                    ok, res_msg = _generate_via_deapi(task, deapi_key, raw_mp4)
                    if ok: src_used = "deapi_ltx25"
                    else:
                        print(f"   ⚠️ فشل deAPI (#{tag}): {res_msg}", flush=True)
                        if any(k in res_msg.lower() for k in ("402", "401", "insufficient", "balance", "daily limit", "quota")): deapi_key = ""
                if not ok and len(exhausted_tokens) < len(hf_tokens):
                    ok, res_msg = _generate_via_hf_zerogpu(task, hf_tokens, exhausted_tokens, dead_spaces, raw_mp4)
                    if ok: src_used = res_msg
                    else: print(f"   ⚠️ فشل HF (#{tag}): {res_msg}", flush=True)
            if not ok and BATCH_MODE != "gemini":
                ok, src_used, stock_id, vhash = _fetch_open_stock_clip(task, raw_mp4, used_stock_urls, used_stock_ids, used_md5s, used_vhashes)
                if ok: origin_tag = "stock"
            if not ok: failed.append(f"#{tag}"); _send_report(f"❌ [{idx}] فشل #{tag}"); continue
            mot_ok, _ = _verify_video_motion(raw_mp4, is_overlay=is_ov)
            if not mot_ok or (not is_ov and _contains_burned_text(raw_mp4)):
                failed.append(f"#{tag}"); raw_mp4.unlink(missing_ok=True); continue
            if not is_ov and origin_tag == "ai_drawn" and src_used != "flux_cinema_motion":
                vframes = _extract_check_frames(raw_mp4)
                vis_ok, vis_msg = _GEMINI.inspect_visual_media(vframes, task, strict_literal=True)
                if vframes: shutil.rmtree(vframes[0].parent, ignore_errors=True)
                if not vis_ok:
                    failed.append(f"#{tag}"); raw_mp4.unlink(missing_ok=True); _send_report(f"🚫 [{idx}] رُفضت بصرياً #{tag}: {vis_msg[:120]}"); continue
            is_w = _is_wrath_task(task)
            if _encode_vertical_hd(raw_mp4, hd_mp4, is_overlay=is_ov, tag=tag, force_wrath=is_w):
                if not vhash:
                    vhash = telegram_bank.compute_video_vhash(hd_mp4)
                final_up, prof_name = hd_mp4, _audio_profile_for_task(task)
                badge = "✨ صامتة" if is_ov else ("🔇 صامت نقي" if not prof_name else "🔇 صامت نقي (بلا صوت مطابق)")
                s_desc = str(task.get("prompt_en", ""))[:180]
                if prof_name and ENABLE_SYNC_AUDIO:
                    if _attach_sfx_from_freesound(hd_mp4, prof_name, hd_av, s_desc): final_up, badge = hd_av, f"🔊 طبيعي مفحوص ({prof_name})"
                    elif _attach_sfx_from_wikimedia(hd_mp4, prof_name, hd_av, s_desc): final_up, badge = hd_av, f"🔊 طبيعي مفحوص ({prof_name})"
                if telegram_bank.upload_clip_to_bank(final_up, tag=tag, scope=task.get("scope", "shared"), kind=task.get("kind", "world"), duration=5.0, source=src_used or "api_bank", save_state=True, replace=REBUILD_WRATH, stock_id=stock_id, audio_profile=prof_name or "none", origin=origin_tag, vhash=vhash):
                    ok_tags.append(tag); _send_report(f"✅ [{len(ok_tags)}/{BATCH_SIZE}] #{tag} [{origin_tag}] ({src_used} | {badge} | {int(time.time()-t0)}ث)")
                else: failed.append(f"#{tag}")
            raw_mp4.unlink(missing_ok=True); hd_mp4.unlink(missing_ok=True); hd_av.unlink(missing_ok=True)
        if ok_tags: _publish_pinned_index()
        bank_manifest.build_manifest()
        _send_report(f"🏁 انتهت الدفعة! ✅ نجح: {len(ok_tags)} | ❌ فشل: {len(failed)} | المتبقي: {max(0, len(pending_all) - len(ok_tags))}/{total_items}")
    finally: shutil.rmtree(WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
