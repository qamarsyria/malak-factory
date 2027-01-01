import argparse
import json
import os
import sys
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smart_seo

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


def build_metadata(meta_path: Path | None = None) -> tuple[str, str, list[str]]:
    if meta_path and meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            raw_title = str(data.get("title") or "مقطع إيماني").strip()
            story_id = str(data.get("story_id") or "").strip()
            dur = float(data.get("total_duration") or 0)
            return smart_seo.build_youtube_seo(
                story_id=story_id,
                raw_title=raw_title,
                is_short=(dur <= 175.0),
                license_footer=LICENSE_FOOTER,
            )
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
        ayahs = str(malak_info.get("ayahs") or "")
        passage_id = str(malak_info.get("passage_id") or "")
        return smart_seo.build_youtube_seo(
            surah_ar=surah_ar,
            ayahs=ayahs,
            passage_id=passage_id,
            is_short=True,
            license_footer=LICENSE_FOOTER,
        )

    return smart_seo.build_youtube_seo(
        surah_ar="القرآن الكريم",
        is_short=True,
        license_footer=LICENSE_FOOTER,
    )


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
    print(f"   🏷️ كلمات البحث ({len(tags)}): {', '.join(tags[:6])}...")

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
