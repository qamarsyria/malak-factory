import os
import sys
import requests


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


def get_access_token() -> str:
    cid = (os.getenv("YOUTUBE_CLIENT_ID") or "").strip()
    csec = (os.getenv("YOUTUBE_CLIENT_SECRET") or "").strip()
    rtok = (os.getenv("YOUTUBE_REFRESH_TOKEN") or "").strip()
    if not (cid and csec and rtok):
        raise RuntimeError("مفاتيح YOUTUBE_CLIENT_ID أو SECRET أو REFRESH_TOKEN ناقصة")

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
        raise RuntimeError(f"فشل تجديد التوكن: {resp.status_code} - {resp.text}")
    return resp.json()["access_token"]


def get_channel_id(headers: dict) -> str:
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        headers=headers,
        params={"part": "id", "mine": "true"},
        timeout=20,
    )
    r.raise_for_status()
    items = r.json().get("items") or []
    if not items:
        raise RuntimeError("لم يتم العثور على قناة يوتيوب مرتبطة بهذا التوكن")
    return items[0]["id"]


def run_guard():
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    channel_id = get_channel_id(headers)

    to_hold: list[tuple[str, str, str]] = []
    page_token = None

    for _ in range(5):
        params = {
            "part": "snippet,replies",
            "allThreadsRelatedToChannelId": channel_id,
            "moderationStatus": "published",
            "maxResults": 100,
        }
        if page_token:
            params["pageToken"] = page_token

        r = requests.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            headers=headers,
            params=params,
            timeout=25,
        )
        if not r.ok:
            raise RuntimeError(f"فشل قراءة التعليقات: {r.status_code} - {r.text}")

        data = r.json()
        for th in data.get("items") or []:
            top = (th.get("snippet") or {}).get("topLevelComment") or {}
            if top.get("id"):
                sn = top.get("snippet") or {}
                to_hold.append((
                    top["id"],
                    str(sn.get("authorDisplayName") or "مستخدم"),
                    str(sn.get("textOriginal") or sn.get("textDisplay") or "").strip(),
                ))
            for rep in ((th.get("replies") or {}).get("comments") or []):
                if rep.get("id"):
                    rsn = rep.get("snippet") or {}
                    to_hold.append((
                        rep["id"],
                        str(rsn.get("authorDisplayName") or "مستخدم"),
                        str(rsn.get("textOriginal") or rsn.get("textDisplay") or "").strip(),
                    ))

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    if not to_hold:
        print("✅ لا توجد تعليقات منشورة جديدة.")
        return

    ids = list(dict.fromkeys(cid for cid, _, _ in to_hold))
    held_count = 0
    for i in range(0, len(ids), 50):
        batch = ids[i:i + 50]
        mr = requests.post(
            "https://www.googleapis.com/youtube/v3/comments/setModerationStatus",
            headers=headers,
            params={
                "id": ",".join(batch),
                "moderationStatus": "heldForReview",
            },
            timeout=25,
        )
        if mr.status_code in (200, 204):
            held_count += len(batch)
        else:
            print(f"⚠️ خطأ إخفاء دفعة تعليقات: {mr.status_code} - {mr.text}", file=sys.stderr)

    print(f"🛡️ تم إخفاء {held_count} تعليق إلى (في انتظار المراجعة).")
    if held_count > 0:
        preview = "\n".join(f"• {author}: {txt[:120]}" for _, author, txt in to_hold[:8])
        notify_telegram(
            f"🛡️ حارس يوتيوب: تم إخفاء {held_count} تعليق ونقله للمراجعة (تراه وحدك):\n\n{preview}"
        )


if __name__ == "__main__":
    run_guard()
