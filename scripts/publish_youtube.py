import json
import os
import sys
from pathlib import Path
import requests

HASHTAGS_BY_STORY = {
    "daily_fiqh": "#Shorts #فقه #فتاوى #سؤال_وجواب #أحكام_شرعية #اسلاميات #ملاك_المعرفة",
    "daily_hadith": "#Shorts #حديث #حديث_شريف #شرح_حديث #السنة_النبوية #اسلاميات #ملاك_المعرفة",
    "daily_quran": "#Shorts #قرآن #قرآن_كريم #آية_وحكاية #التفسير_الميسر #تلاوة #ملاك_المعرفة",
    "daily_adhkar": "#Shorts #أذكار #أذكار_الصباح #أذكار_المساء #حصن_المسلم #اسلاميات #ملاك_المعرفة",
    "daily_dua": "#Shorts #دعاء #أدعية #ادعية_مستجابة #اسلاميات #ملاك_المعرفة",
}


def get_access_token() -> str:
    cid = (os.getenv("YOUTUBE_CLIENT_ID") or os.getenv("YT_CLIENT_ID") or "").strip()
    csec = (os.getenv("YOUTUBE_CLIENT_SECRET") or os.getenv("YT_CLIENT_SECRET") or "").strip()
    rtok = (os.getenv("YOUTUBE_REFRESH_TOKEN") or os.getenv("YT_REFRESH_TOKEN") or "").strip()
    if not (cid and csec and rtok):
        raise RuntimeError("مفاتيح YOUTUBE_CLIENT_ID أو SECRET أو REFRESH_TOKEN غير موجودة في Secrets")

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


def build_meta_info(meta_path: Path | None) -> tuple[str, str, list[str]]:
    raw_title = "فائدة إيمانية يومية | ملاك المعرفة"
    story_id = ""
    snippet_lines = []

    if meta_path and meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            raw_title = str(data.get("title") or raw_title).strip()
            story_id = str(data.get("story_id") or "").strip()
            for seg in (data.get("segments") or []):
                if seg.get("type") in ("intro", "fiqh", "hadith", "adhkar", "dua", "summary"):
                    for ch in (seg.get("chunks") or [])[:1]:
                        t = str(ch.get("text") or "").strip()
                        if t:
                            snippet_lines.append(t)
                            break
        except Exception:
            pass

    suffix = " #Shorts"
    title = f"{raw_title[:100 - len(suffix)]}{suffix}"
    hashtags = HASHTAGS_BY_STORY.get(
        story_id,
        "#Shorts #اسلاميات #ملاك_المعرفة #قرآن #قصص_إسلامية #تذكير",
    )
    summary_text = "\n".join(snippet_lines[:2])
    description = (
        f"🕌 قناة ملاك المعرفة\n"
        f"📌 {raw_title}\n\n"
        f"{summary_text}\n\n"
        "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
        f"{hashtags}"
    ).strip()

    tags = ["ملاك المعرفة", "اسلاميات", "Shorts", "YouTube Shorts", "قرآن", "تذكير"]
    return title[:100], description[:4900], tags


def upload_video(video_path: Path, meta_path: Path | None) -> str:
    if not video_path.exists():
        raise FileNotFoundError(f"ملف الفيديو غير موجود: {video_path}")

    access_token = get_access_token()
    title, description, tags = build_meta_info(meta_path)
    file_size = video_path.stat().st_size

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
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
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
        raise RuntimeError(f"فشل رفع الفيديو لليوتيوب: {put_resp.status_code} - {put_resp.text}")

    video_id = put_resp.json()["id"]
    print(f"✅ تم النشر على يوتيوب بنجاح! https://youtube.com/shorts/{video_id}")
    return video_id


def main():
    if len(sys.argv) < 2:
        print("Usage: python publish_youtube.py <video.mp4> [meta.json]")
        sys.exit(1)

    video_path = Path(sys.argv[1])
    meta_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else None
    upload_video(video_path, meta_path)


if __name__ == "__main__":
    main()
