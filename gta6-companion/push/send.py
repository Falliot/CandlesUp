#!/usr/bin/env python3
"""Sends the news alert for a new What's New item (Firebase Cloud Messaging).

  python3 tool/push/send.py NEW_news.json [OLD_news.json] [--dry-run]

Run by the "News alerts" workflow on the hosted-content repo after a merge
that changes gta6-companion/news.json (see tool/push/README.md). An item is
announced when it has "push": true and its id was not in OLD (no OLD: none
is announced, so a first run never floods phones). At most one alert per
run: the newest such item. The rest only show in the app.

Every language has its own topic (news_en, news_de, ...), so each phone
gets the item's title in the app's language, English where a translation
is missing. Tapping the alert opens What's New (data: {"news": id}).

The service account comes from the environment, never from a file in a
repository: FIREBASE_SERVICE_ACCOUNT holds the key's JSON text.
Needs: pip install google-auth requests
"""
import json
import os
import pathlib
import sys

# Languages the app ships (lib/l10n.dart). The topic uses the same code.
LANGS = [
    "en", "de", "es", "fr", "it", "pt", "ru", "uk", "pl", "ja", "ko",
    "nl", "tr", "vi", "el", "zh", "th", "id",
]
BODY_MAX = 170


def shorten(text, limit=BODY_MAX):
    """First sentences that fit: a lock-screen banner shows about 4 lines."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for mark in (". ", "。", "! ", "? "):
        i = cut.rfind(mark)
        if i >= limit // 2:
            return cut[: i + 1].strip()
    return cut[: cut.rfind(" ")].rstrip(",;:") + "…" if " " in cut else cut + "…"


def to_announce(new, old):
    """The newest item with "push": true that OLD did not have, or None."""
    if old is None:
        return None
    known = {i["id"] for i in old["items"]}
    fresh = [i for i in new["items"] if i.get("push") is True and i["id"] not in known]
    return max(fresh, key=lambda i: i["date"]) if fresh else None


def messages(item):
    """One FCM message per language topic."""
    out = []
    for lang in LANGS:
        t = item.get("tr", {}).get(lang, {})
        out.append({
            "topic": f"news_{lang}",
            "notification": {
                "title": t.get("title") or item["title"],
                "body": shorten(t.get("body") or item["body"]),
            },
            "data": {"news": item["id"]},
            "apns": {"payload": {"aps": {"sound": "default"}}},
            "android": {"notification": {"sound": "default"}},
        })
    return out


def send(batch):
    import google.auth.transport.requests
    import requests
    from google.oauth2 import service_account

    info = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/firebase.messaging"]
    )
    creds.refresh(google.auth.transport.requests.Request())
    url = f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send"
    failed = 0
    for message in batch:
        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {creds.token}"},
            json={"message": message},
            timeout=20,
        )
        if r.status_code != 200:
            failed += 1
            print(f"{message['topic']}: HTTP {r.status_code} {r.text[:200]}")
    return failed


def main(argv):
    dry = "--dry-run" in argv
    paths = [a for a in argv if not a.startswith("--")]
    new = json.loads(pathlib.Path(paths[0]).read_text())
    old = json.loads(pathlib.Path(paths[1]).read_text()) if len(paths) > 1 else None
    item = to_announce(new, old)
    if item is None:
        print("no new item with \"push\": true; nothing sent")
        return 0
    batch = messages(item)
    print(f"alert for {item['id']}: {batch[0]['notification']['title']!r}")
    if dry:
        print(json.dumps(batch[0], ensure_ascii=False, indent=1))
        return 0
    failed = send(batch)
    print(f"sent to {len(batch) - failed} of {len(batch)} topics")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
