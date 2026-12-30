import argparse
import json
import os
import re
import sys
from pathlib import Path
import requests

LICENSE_FOOTER = (
    "♻️ يُسمح بمشاركة المقطع لنشر الخير مجاناً بشرط بقاء اسم وشعار قناة «ملاك المعرفة»، "
    "ويُمنع استغلاله تجارياً أو إعادة تسجيله في أنظمة الحقوق (Content ID).\n"
    "© جميع حقوق الإنتاج الصوتي والبصري محفوظة لقناة ملاك المعرفة."
)


def notify_telegram(text: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = (
        os.getenv("TELEGRAM_REPORT_CHAT_ID", "").strip()
        or os.getenv("TELEGRAM_CHAT_ID", "").strip()
    )
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=20,
        )
    except Exception as e:
        print(f"⚠️ تعذر إرسال إشعار تلجرام: {e}")


def get_surah_name_ar(surah_num: int) -> str:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah_num}", timeout=10)
        if r.status_code == 200 and r.json().get("code") == 200:
            name = str(r.json()["data"].get("name") or "").replace("سُورَةُ ", "").strip()
            if name:
                return f"سورة {name}"
    except Exception:
        pass
    return f"سورة رقم {surah_num}"


def _to_hashtag(text: str) -> str:
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "").strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = re.sub(r"[^\w\u0600-\u06FF_]", "", cleaned)
    return f"#{cleaned}" if cleaned else ""


def build_metadata(meta_path: Path | None = None) -> tuple[str, str, list[str]]:
    if meta_path and meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            raw_title = str(data.get("title") or "مقطع إيماني").strip()
            story_id = str(data.get("story_id") or "").strip()
            dur = float(data.get("total_duration") or 0)
            is_short = dur <= 175.0
            suffix = " | ملاك المعرفة #Shorts" if is_short else " | ملاك المعرفة"
            title = f"{raw_title[:100 - len(suffix)]}{suffix}"
            desc = (
                f"🕌 {raw_title}\n"
                "📺 القناة الرسمية: ملاك المعرفة\n\n"
                "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
                f"{LICENSE_FOOTER}\n\n"
                "#ملاك_المعرفة #اسلاميات #قرآن #حديث #أذكار #فقه #Shorts"
            )
            tags = ["ملاك المعرفة", "اسلاميات", "قرآن", "حديث", "فقه", "أذكار", story_id or "daily", "Shorts"]
            return title[:100], desc[:4900], [t for t in tags if t]
        except Exception:
            pass

    state_p = Path("state/quran_daily_state.json")
    malak_info = None
    if state_p.exists():
        try:
            st = json.loads(state_p.read_text(encoding="utf-8"))
            for item in reversed(st.get("history") or []):
                if isinstance(item, dict) and item.get("variant") == "malak":
                    malak_info = item
                    break
        except Exception:
            pass

    if malak_info and malak_info.get("surah"):
        surah_ar = get_surah_name_ar(int(malak_info["surah"]))
        ayahs = malak_info.get("ayahs", "")

        base_title = f"تلاوة خاشعة من {surah_ar} ({ayahs}) | ملاك المعرفة"
        suffix = " #Shorts #قرآن"
        title = f"{base_title[:100 - len(suffix)]}{suffix}"

        surah_ht = _to_hashtag(surah_ar)
        hashtags_line = " ".join(
            dict.fromkeys(
                h for h in [
                    "#Shorts", "#قرآن", "#قرآن_كريم", "#تلاوة_خاشعة",
                    "#تلاوات_خاشعة", "#تلاوة_مهيبة", surah_ht,
                    "#ملاك_المعرفة", "#اسلاميات", "#تدبر", "#آيات",
                ] if h
            )
        )

        desc = (
            f"📖 {surah_ar} (الآيات {ayahs})\n"
            "🕌 قناة ملاك المعرفة\n\n"
            "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
            f"{LICENSE_FOOTER}\n\n"
            f"{hashtags_line}"
        )
        tags = [
            "قرآن", "قرآن كريم", "تلاوة خاشعة", "تلاوات خاشعة",
            "تلاوة مهيبة", surah_ar, "ملاك المعرفة", "اسلاميات",
            "تدبر", "Shorts", "YouTube Shorts", "Quran", "Quran Recitation",
        ]
    else:
        title = "تلاوة قرآنية خاشعة ومهيبة | ملاك المعرفة #Shorts #قرآن"
        desc = (
            "🕌 قناة ملاك المعرفة\n"
            "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
            f"{LICENSE_FOOTER}\n\n"
            "#Shorts #قرآن #قرآن_كريم #تلاوة_خاشعة #تلاوات_خاشعة #ملاك_المعرفة #اسلاميات #تدبر"
        )
        tags = ["قرآن", "قرآن كريم", "تلاوة خاشعة", "ملاك المعرفة", "اسلاميات", "Shorts", "YouTube Shorts", "Quran"]

    return title[:100], desc[:4900], tags


def get_access_token() -> str:
    cid = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    csec = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    rtok = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        raise RuntimeError("مفاتيح YOUTUBE_CLIENT_ID أو SECRET أو REFRESH_TOKEN غير مضافة في GitHub Secrets")

    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"فشل تجديد توكن يوتيوب: {resp.status_code} - {resp.text}")
    return resp.json()["access_token"]


def upload_to_youtube(video_path: Path, meta_path: Path | None = None, privacy: str = "public") -> str:
    if not video_path.exists():
        raise FileNotFoundError(f"ملف الفيديو غير موجود: {video_path}")

    access_token = get_access_token()
    title, description, tags = build_metadata(meta_path=meta_path)
    file_size = video_path.stat().st_size
    synthetic = os.getenv("YT_SYNTHETIC_MEDIA", "true").strip().lower() in ("1", "true", "yes")

    print(f"📺 جاري رفع {video_path.name} ({file_size / (1024*1024):.1f} MB) إلى يوتيوب...")
    print(f"   📝 العنوان: {title}")

    init_resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        json={
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": "27",
                "defaultLanguage": "ar",
                "defaultAudioLanguage": "ar",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": synthetic,
            },
        },
        timeout=30,
    )
    if not init_resp.ok:
        raise RuntimeError(f"فشل بدء الرفع لليوتيوب: {init_resp.status_code} - {init_resp.text}")

    upload_url = init_resp.headers["Location"]
    with video_path.open("rb") as vf:
        put_resp = requests.put(
            upload_url,
            headers={
                "Content-Length": str(file_size),
                "Content-Type": "video/mp4",
            },
            data=vf,
            timeout=300,
        )
    if not put_resp.ok:
        raise RuntimeError(f"فشل رفع ملف الفيديو لليوتيوب: {put_resp.status_code} - {put_resp.text}")

    video_id = put_resp.json()["id"]
    print(f"✅ تم النشر على يوتيوب بنجاح! https://youtube.com/shorts/{video_id}")
    return video_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pos_video", nargs="?", default=None)
    parser.add_argument("pos_meta", nargs="?", default=None)
    parser.add_argument("--video", default="daily_quran_reel_malak.mp4")
    parser.add_argument("--meta", default="")
    parser.add_argument("--privacy", default="public")
    args = parser.parse_args()

    vid_path = Path(args.pos_video or args.video)
    meta_arg = args.pos_meta or args.meta
    meta_path = Path(meta_arg) if meta_arg else None

    try:
        vid = upload_to_youtube(vid_path, meta_path=meta_path, privacy=args.privacy)
        notify_telegram(f"📺✅ تم نشر الفيديو على يوتيوب بنجاح!\nhttps://youtube.com/shorts/{vid}")
    except Exception as exc:
        err = f"📺❌ فشل النشر على يوتيوب:\n{exc}"
        print(err, file=sys.stderr)
        notify_telegram(err)
        sys.exit(1)


if __name__ == "__main__":
    main()
