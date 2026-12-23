import argparse
import base64
import json
import os
import re
import sys
import time
from pathlib import Path
import requests

BUFFER_GRAPHQL_URL = "https://api.buffer.com"
BUFFER_UPLOAD_URL = "https://uploads.buffer.com/uploads"

RECITERS_AR = {
    "dussary": "ياسر الدوسري",
    "abdulbasit": "عبد الباسط عبد الصمد",
    "sudais": "عبد الرحمن السديس",
    "qatami": "ناصر القطامي",
    "muaiqly": "ماهر المعيقلي",
}

HASHTAGS_BY_STORY = {
    "daily_fiqh": "#فقه #فتاوى #سؤال_وجواب #أحكام_شرعية #اسلاميات #ملاك_المعرفة #ريلز",
    "daily_hadith": "#حديث #حديث_شريف #شرح_حديث #السنة_النبوية #اسلاميات #ملاك_المعرفة #ريلز",
    "daily_quran": "#قرآن #قرآن_كريم #آية_وحكاية #التفسير_الميسر #تلاوة #ملاك_المعرفة #ريلز",
    "daily_adhkar": "#أذكار #أذكار_الصباح #أذكار_المساء #حصن_المسلم #اسلاميات #ملاك_المعرفة #ريلز",
    "daily_dua": "#دعاء #أدعية #ادعية_مستجابة #اسلاميات #ملاك_المعرفة #ريلز",
}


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
            json={"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": True},
            timeout=20,
        )
    except Exception as e:
        print(f"⚠️ تعذر إرسال إشعار تلجرام: {e}")


def gql(api_key: str, query: str) -> dict:
    resp = requests.post(
        BUFFER_GRAPHQL_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={"query": query},
        timeout=45,
    )
    if not resp.ok:
        raise RuntimeError(f"Buffer HTTP {resp.status_code}: {resp.text[:300]}")
    body = resp.json()
    if body.get("errors"):
        raise RuntimeError(f"Buffer GraphQL Error: {body['errors']}")
    return body.get("data") or {}


def get_org_and_channels(api_key: str) -> tuple[str, list[dict]]:
    org_data = gql(api_key, "query { account { organizations { id name } } }")
    orgs = (org_data.get("account") or {}).get("organizations") or []
    if not orgs:
        raise RuntimeError("لم يتم العثور على Organization في حساب Buffer")
    org_id = orgs[0]["id"]

    ch_data = gql(
        api_key,
        f'query {{ channels(input: {{ organizationId: {json.dumps(org_id)} }}) {{ id name service type }} }}',
    )
    channels = ch_data.get("channels") or []
    if not channels:
        raise RuntimeError("لا توجد قنوات مربوطة في Buffer")
    return org_id, channels


def upload_video_to_buffer(api_key: str, org_id: str, video_path: Path) -> str:
    file_size = video_path.stat().st_size
    fname_b64 = base64.b64encode(video_path.name.encode("utf-8")).decode("ascii")
    org_b64 = base64.b64encode(org_id.encode("utf-8")).decode("ascii")

    print(f"☁️⬆️ جاري رفع {video_path.name} ({file_size / (1024*1024):.1f} MB) إلى Buffer...", flush=True)
    with video_path.open("rb") as vf:
        resp = requests.post(
            BUFFER_UPLOAD_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Tus-Resumable": "1.0.0",
                "Content-Type": "application/offset+octet-stream",
                "Upload-Length": str(file_size),
                "Upload-Metadata": f"filename {fname_b64},organizationId {org_b64}",
            },
            data=vf,
            timeout=300,
        )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"فشل رفع الفيديو إلى Buffer: {resp.status_code} - {resp.text[:300]}")

    info = resp.json()
    asset_id = info.get("id")
    if not asset_id:
        raise RuntimeError(f"لم يرجع Buffer معرف asset_id: {resp.text[:300]}")
    print(f"✅ تم رفع الفيديو إلى Buffer بنجاح (asset_id={asset_id}, status={info.get('status')})", flush=True)
    return asset_id


def _to_hashtag(text: str) -> str:
    cleaned = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", text or "").strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    cleaned = re.sub(r"[^\w\u0600-\u06FF_]", "", cleaned)
    return f"#{cleaned}" if cleaned else ""


def _surah_name_ar(surah_num: int) -> str:
    try:
        r = requests.get(f"https://api.alquran.cloud/v1/surah/{surah_num}", timeout=10)
        if r.status_code == 200 and r.json().get("code") == 200:
            name = str(r.json()["data"].get("name") or "").replace("سُورَةُ ", "").strip()
            if name:
                return f"سورة {name}"
    except Exception:
        pass
    return f"سورة رقم {surah_num}"


def build_caption(meta_path: Path | None) -> str:
    if meta_path and meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            title = str(data.get("title") or "مقطع إيماني").strip()
            story_id = str(data.get("story_id") or "").strip()
            hashtags = HASHTAGS_BY_STORY.get(
                story_id,
                "#إسلاميات #ملاك_المعرفة #قرآن #تذكير #ريلز",
            )
            return (
                f"🕌 {title}\n\n"
                "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n"
                "ملاك المعرفة 🤍\n\n"
                f"{hashtags}"
            )
        except Exception:
            pass

    state_p = Path("state/quran_daily_state.json")
    if state_p.exists():
        try:
            st = json.loads(state_p.read_text(encoding="utf-8"))
            for item in reversed(st.get("history") or []):
                if isinstance(item, dict) and item.get("variant") == "malak" and item.get("surah"):
                    surah_ar = _surah_name_ar(int(item["surah"]))
                    ayahs = item.get("ayahs", "")
                    rec_ar = RECITERS_AR.get(item.get("reciter", ""), item.get("reciter", ""))
                    s_ht = _to_hashtag(surah_ar)
                    r_ht = _to_hashtag(rec_ar)
                    tags = " ".join(
                        dict.fromkeys(
                            t for t in [
                                "#قرآن", "#قرآن_كريم", "#تلاوة_خاشعة", "#تلاوات_خاشعة",
                                s_ht, r_ht, "#ملاك_المعرفة", "#اسلاميات", "#تدبر", "#ريلز"
                            ] if t
                        )
                    )
                    return (
                        f"📖 {surah_ar} (الآيات {ayahs})\n"
                        f"🎙️ بصوت القارئ: {rec_ar}\n"
                        "🕌 ملاك المعرفة\n\n"
                        "﴿وَنُنَزِّلُ مِنَ الْقُرْآنِ مَا هُوَ شِفَاءٌ وَرَحْمَةٌ لِّلْمُؤْمِنِينَ﴾\n\n"
                        f"{tags}"
                    )
        except Exception:
            pass

    return (
        "📖 تلاوة قرآنية خاشعة ومهيبة | ملاك المعرفة 🤍\n\n"
        "#قرآن #قرآن_كريم #تلاوة_خاشعة #ملاك_المعرفة #اسلاميات #ريلز"
    )


def publish_to_channel(api_key: str, ch: dict, asset_id: str, caption: str) -> tuple[bool, str]:
    service = str(ch.get("service") or "").lower()
    ch_type = str(ch.get("type") or "").lower()
    ch_id = ch["id"]
    ch_name = ch.get("name") or service

    if service not in ("facebook", "instagram", "tiktok"):
        return False, f"تم تخطي {ch_name} ({service})"

    sched_type = "notification" if (service == "instagram" and ch_type == "profile") else "automatic"
    meta_block = ""
    if service == "facebook":
        meta_block = ", metadata: { facebook: { type: reel } }"
    elif service == "instagram":
        meta_block = ", metadata: { instagram: { type: reel, shouldShareToFeed: true } }"

    text_for_net = caption[:2100] if service in ("instagram", "tiktok") else caption[:4800]

    mutation = (
        "mutation { createPost(input: { "
        f"text: {json.dumps(text_for_net, ensure_ascii=False)}, "
        f"channelId: {json.dumps(ch_id)}, "
        f"schedulingType: {sched_type}, "
        "mode: shareNow, "
        f"assets: [{{ video: {{ id: {json.dumps(asset_id)} }} }}]"
        f"{meta_block} "
        "}) { ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"
    )

    for attempt in range(1, 3):
        data = gql(api_key, mutation)
        res = data.get("createPost") or {}
        if res.get("post") and res["post"].get("id"):
            return True, f"✅ {service} ({ch_name}): تم الإرسال للنشر (ID={res['post']['id']})"
        msg = res.get("message") or str(res)
        if "processing" in msg.lower() and attempt == 1:
            print(f"⏳ الفيديو قيد المعالجة في Buffer، انتظار 12 ثانية ({service})...", flush=True)
            time.sleep(12)
            continue
        return False, f"❌ {service} ({ch_name}): {msg}"
    return False, f"❌ {service} ({ch_name}): فشل غير معروف"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True)
    parser.add_argument("--meta", default="")
    args = parser.parse_args()

    api_key = os.getenv("BUFFER_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("المتغير BUFFER_API_KEY غير مضاف في GitHub Secrets")

    video_path = Path(args.video)
    if not video_path.exists():
        raise FileNotFoundError(f"ملف الفيديو غير موجود: {video_path}")

    meta_path = Path(args.meta) if args.meta else None
    caption = build_caption(meta_path)

    org_id, channels = get_org_and_channels(api_key)
    target_channels = [c for c in channels if str(c.get("service") or "").lower() in ("facebook", "instagram", "tiktok")]
    if not target_channels:
        raise RuntimeError(f"لم يتم العثور على فيسبوك/إنستغرام/تيك توك في Buffer: {channels}")

    asset_id = upload_video_to_buffer(api_key, org_id, video_path)
    time.sleep(3)

    results = []
    any_ok = False
    for ch in target_channels:
        ok, msg = publish_to_channel(api_key, ch, asset_id, caption)
        print(msg, flush=True)
        results.append(msg)
        if ok:
            any_ok = True

    summary = "📣 <b>تقرير النشر عبر Buffer (فيسبوك + إنستغرام + تيك توك):</b>\n" + "\n".join(results)
    notify_telegram(summary.replace("<b>", "").replace("</b>", ""))
    if not any_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
