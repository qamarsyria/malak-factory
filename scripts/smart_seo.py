#!/usr/bin/env python3
"""scripts/smart_seo.py — محرك الكلمات الأكثر بحثاً والهاشتاغات الذكية المتوافقة مع خوارزميات 2026 لكل منصة."""
from __future__ import annotations

import json
import re
import urllib.parse
import requests

_AR_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_NON_WORD = re.compile(r"[^\w\u0600-\u06FF\s]")

# كلمات ممنوع دخولها في الهاشتاغات (كأسماء القراء أو كلمات السبام التي تضعف الوصول)
_BLOCKED_TERMS = {
    "المعيقلي", "السديس", "الدوسري", "عبد الباسط", "عبدالباسط", "القطامي",
    "المنشاوي", "الحصري", "العفاسي", "mp3", "تحميل", "مترجم", "بدون نت",
    "اكسبلور", "ريلز", "reels", "fyp", "foryou", "viral", "explorepage",
}

_INTENT_HOOKS_BY_MOOD = {
    "wrath": [
        "آيات تهز القلوب", "تلاوة خاشعة مبكية", "تذكير بالآخرة",
        "آيات الوعيد", "مواعظ قرآنية", "سكينة القلب",
    ],
    "mercy": [
        "آيات السكينة والطمأنينة", "راحة نفسية بالقرآن", "تلاوة تريح القلب",
        "آيات الرحمة", "طمأنينة القلب", "قرآن يريح النفس",
    ],
    "general": [
        "تلاوة خاشعة تريح القلب", "راحة نفسية", "قرآن كريم",
        "تلاوات خاشعة", "تدبر القرآن", "سكينة وطمأنينة",
    ],
}

_STORY_SEEDS = {
    "daily_fiqh": ["فتاوى شرعية", "أحكام فقهية", "سؤال وجواب ديني"],
    "daily_hadith": ["حديث نبوي صحيح", "شرح حديث شريف", "السنة النبوية"],
    "daily_quran": ["تفسير القرآن", "تلاوة خاشعة", "آية وتدبر"],
    "daily_adhkar": ["أذكار الصباح والمساء", "حصن المسلم", "ذكر الله"],
    "daily_dua": ["دعاء يريح القلب", "دعاء مستجاب", "أدعية مأثورة"],
}

_GLOBAL_DISCOVERY = ["QuranRecitation", "Quran", "IslamicReminders", "PeacefulQuran"]


def _clean_ar(text: str) -> str:
    t = _AR_DIACRITICS.sub("", text or "")
    t = _NON_WORD.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def to_hashtag(phrase: str) -> str:
    cleaned = _clean_ar(phrase)
    if not cleaned:
        return ""
    words = cleaned.split()[:4]
    joined = "_".join(words)
    if len(joined) < 3:
        return ""
    return f"#{joined}"


def fetch_youtube_autocomplete(seed: str, hl: str = "ar") -> list[str]:
    try:
        q = urllib.parse.quote_plus(seed.strip())
        url = f"https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl={hl}&q={q}"
        r = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=5,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
                return [str(x).strip() for x in data[1] if str(x).strip()]
    except Exception:
        pass
    return []


def _is_clean_keyword(kw: str) -> bool:
    low = _clean_ar(kw).lower()
    if len(low) < 4 or len(low) > 55:
        return False
    return not any(b in low for b in _BLOCKED_TERMS)


def detect_quran_mood(passage_id: str) -> str:
    pid = (passage_id or "").lower()
    if any(k in pid for k in ("hellfire", "humazah", "qariah", "buruj", "haqqah", "takwir", "infitar", "inshiqaq", "naba", "ghashiyah", "dukhan", "saffat", "ibrahim", "hajj", "muddathir", "waqiah_56_41", "maarij", "mursalat", "naml", "fatir", "fussilat", "yasin", "zalzalah", "thunder")):
        return "wrath"
    if any(k in pid for k in ("rahman", "insan", "waqiah_56_10", "hashr", "zumar", "fajr")):
        return "mercy"
    return "general"


def gather_live_keywords(
    surah_ar: str = "",
    passage_id: str = "",
    story_id: str = "",
    title: str = "",
) -> list[str]:
    mood = detect_quran_mood(passage_id)
    seeds: list[str] = []

    if surah_ar:
        clean_s = _clean_ar(surah_ar)
        seeds.extend([
            f"{clean_s} تلاوة",
            "تلاوة خاشعة",
            "قرآن يريح القلب" if mood != "wrath" else "تلاوة تهز القلوب",
            "quran recitation",
        ])
    elif story_id in _STORY_SEEDS:
        seeds.extend(_STORY_SEEDS[story_id])
        if title:
            seeds.append(" ".join(_clean_ar(title).split()[:4]))
    else:
        seeds.extend(["تلاوة خاشعة", "مواعظ إسلامية", "راحة نفسية قرآن"])

    collected: list[str] = []
    for sd in seeds[:4]:
        hl = "en" if sd.isascii() else "ar"
        for item in fetch_youtube_autocomplete(sd, hl=hl)[:6]:
            if _is_clean_keyword(item) and item not in collected:
                collected.append(item)

    # دمج كلمات النية والبحث الموثوقة
    defaults = _INTENT_HOOKS_BY_MOOD.get(mood, _INTENT_HOOKS_BY_MOOD["general"])
    if story_id in _STORY_SEEDS:
        defaults = _STORY_SEEDS[story_id] + defaults

    if surah_ar:
        collected.insert(0, _clean_ar(surah_ar))
    for d in defaults:
        if d not in collected:
            collected.append(d)
    for g in _GLOBAL_DISCOVERY:
        if g not in collected:
            collected.append(g)

    return list(dict.fromkeys(collected))


def build_youtube_seo(
    surah_ar: str = "",
    ayahs: str = "",
    passage_id: str = "",
    story_id: str = "",
    raw_title: str = "",
    is_short: bool = True,
    license_footer: str = "",
) -> tuple[str, str, list[str]]:
    keywords = gather_live_keywords(surah_ar=surah_ar, passage_id=passage_id, story_id=story_id, title=raw_title)
    mood = detect_quran_mood(passage_id)

    if surah_ar:
        hook = "تلاوة خاشعة تهز القلوب" if mood == "wrath" else ("تلاوة تبعث السكينة" if mood == "mercy" else "تلاوة خاشعة")
        ay_part = f" ({ayahs})" if ayahs else ""
        base_title = f"{hook} من {surah_ar}{ay_part} | ملاك المعرفة"
        suffix = " #Shorts" if is_short else ""
        title = f"{base_title[:100 - len(suffix)]}{suffix}"

        search_phrase_1 = next((k for k in keywords if not k.isascii() and k != _clean_ar(surah_ar)), "تلاوة خاشعة تريح القلب")
        search_phrase_2 = next((k for k in keywords if not k.isascii() and k not in (_clean_ar(surah_ar), search_phrase_1)), "قرآن كريم")

        # يوتيوب يفضّل 3 هاشتاغات فقط في الوصف مع كلمات بحثية طبيعية في السطور
        yt_tags_3 = [t for t in [
            "#Shorts" if is_short else "",
            to_hashtag(surah_ar),
            "#قرآن_كريم",
        ] if t][:3]

        desc = (
            f"📖 {surah_ar}{f' (الآيات {ayahs})' if ayahs else ''}\n"
            f"🕌 قناة ملاك المعرفة — {search_phrase_1} | {search_phrase_2}\n\n"
            "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
            f"{license_footer}\n\n"
            + " ".join(yt_tags_3)
        )
    else:
        suffix = " | ملاك المعرفة #Shorts" if is_short else " | ملاك المعرفة"
        title = f"{(raw_title or 'مقطع إيماني')[:100 - len(suffix)]}{suffix}"
        yt_tags_3 = [t for t in [
            "#Shorts" if is_short else "",
            to_hashtag(keywords[0]) if keywords else "#اسلاميات",
            "#ملاك_المعرفة",
        ] if t][:3]
        desc = (
            f"🕌 {raw_title or 'مقطع إيماني'}\n"
            "📺 قناة ملاك المعرفة\n\n"
            "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
            f"{license_footer}\n\n"
            + " ".join(yt_tags_3)
        )

    # حقل tags المخفي في YouTube API (حد أقصى 500 حرف)
    api_tags: list[str] = []
    total_len = 0
    seed_list = (["Shorts", "YouTube Shorts"] if is_short else []) + ["ملاك المعرفة"] + keywords
    for kw in seed_list:
        ckw = kw.strip()
        if not ckw or ckw in api_tags:
            continue
        if total_len + len(ckw) + 2 > 460:
            break
        api_tags.append(ckw)
        total_len += len(ckw) + 2

    return title[:100], desc[:4900], api_tags


def build_buffer_captions(
    surah_ar: str = "",
    ayahs: str = "",
    passage_id: str = "",
    story_id: str = "",
    raw_title: str = "",
    license_footer: str = "",
) -> dict[str, str]:
    keywords = gather_live_keywords(surah_ar=surah_ar, passage_id=passage_id, story_id=story_id, title=raw_title)
    mood = detect_quran_mood(passage_id)

    ar_kws = [k for k in keywords if not k.isascii()]
    en_kws = [k for k in keywords if k.isascii()]

    if surah_ar:
        hook_line = (
            f"📖 {surah_ar} (الآيات {ayahs}) — تلاوة خاشعة تهز القلوب"
            if mood == "wrath"
            else f"📖 {surah_ar} (الآيات {ayahs}) — تلاوة تبعث السكينة في القلب"
        )
        search_line = " • ".join(ar_kws[:3])
        cta_ig = "🤍 احفظ المقطع للعودة إليه وشاركه بنية الصدقة الجارية"
        surah_ht = to_hashtag(surah_ar)
    else:
        hook_line = f"🕌 {raw_title or 'مقطع إيماني'} | ملاك المعرفة"
        search_line = " • ".join(ar_kws[:3])
        cta_ig = "🤍 احفظ المقطع وشاركه لتعم الفائدة"
        surah_ht = to_hashtag(ar_kws[0]) if ar_kws else "#اسلاميات"

    # 1) Instagram: سقف صارم 5 هاشتاغات كحد أقصى (سياسة إنستغرام 2026)
    ig_pool = [
        surah_ht,
        to_hashtag(ar_kws[1]) if len(ar_kws) > 1 else "#تلاوة_خاشعة",
        to_hashtag(ar_kws[2]) if len(ar_kws) > 2 else "#راحة_نفسية",
        "#قرآن_كريم" if surah_ar else "#اسلاميات",
        "#ملاك_المعرفة",
    ]
    ig_tags = list(dict.fromkeys(t for t in ig_pool if t))[:5]
    ig_caption = (
        f"{hook_line}\n"
        f"{search_line}\n\n"
        f"{cta_ig}\n\n"
        f"{license_footer}\n\n"
        + " ".join(ig_tags)
    )

    # 2) TikTok: 4 هاشتاغات مركّزة (عربي + عالمي) + كلمات بحث داخل النص
    tt_pool = [
        "#قرآن_كريم" if surah_ar else "#اسلاميات",
        surah_ht,
        to_hashtag(ar_kws[1]) if len(ar_kws) > 1 else "#تلاوة_خاشعة",
        f"#{en_kws[0]}" if en_kws else "#QuranRecitation",
    ]
    tt_tags = list(dict.fromkeys(t for t in tt_pool if t))[:4]
    tt_caption = (
        f"{hook_line}\n"
        f"🔍 {search_line}\n\n"
        f"{license_footer}\n\n"
        + " ".join(tt_tags)
    )

    # 3) Facebook: 2 هاشتاغ فقط (توصية Meta الرسمية لفيسبوك ريلز)
    fb_pool = [surah_ht, "#قرآن_كريم" if surah_ar else "#اسلاميات"]
    fb_tags = list(dict.fromkeys(t for t in fb_pool if t))[:2]
    fb_caption = (
        f"{hook_line}\n\n"
        "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n"
        f"{cta_ig}\n\n"
        f"{license_footer}\n\n"
        + " ".join(fb_tags)
    )

    return {
        "instagram": ig_caption,
        "tiktok": tt_caption,
        "facebook": fb_caption,
        "default": ig_caption,
    }
