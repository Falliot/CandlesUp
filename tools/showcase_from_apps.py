#!/usr/bin/env python3
"""Writes my-apps-showcase.json from the one list of the maker's apps.

The source of truth is https://darumaalarm.com/apps.json (repo
Falliot/daruma-landing, file apps.json): edit that file, never this one's
output. This copy exists only for app builds that still read the older format
(CandlesUp, Imposter and Spinewick before they move to apps.json). The
"Showcase from apps.json" workflow runs it daily and on demand.

  python3 tools/showcase_from_apps.py [SOURCE] [OUT]

SOURCE is a URL or a file (default: the site), OUT the file to write
(default: my-apps-showcase.json next to this folder). Only `live` apps are
written. `lastUpdated` changes only when the list does, so an unchanged list
makes no commit. A source that does not read, or lists fewer than two live
apps, writes nothing and fails: a broken site never empties the apps' lists.
"""
import datetime
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = "https://darumaalarm.com/apps.json"
OUT = ROOT / "my-apps-showcase.json"
# The maker's provider token; ct names the list, as before.
STORE_URL = "https://apps.apple.com/us/app/id{id}?pt=127737477&ct=more_apps_list"


def read(source):
    if source.startswith("https://"):
        req = urllib.request.Request(source, headers={"Accept": "application/json", "User-Agent": "showcase-sync"})
        with urllib.request.urlopen(req, timeout=20) as res:
            return json.loads(res.read(64 * 1024 + 1)[: 64 * 1024 + 1])
    return json.loads(pathlib.Path(source).read_text())


def showcase(doc):
    apps = []
    for a in doc["apps"]:
        if not a.get("live", True):
            continue
        store = int(a["appStoreId"])
        if not a.get("id") or not a.get("name") or store <= 0:
            continue
        apps.append({
            "id": a["id"],
            "name": a["name"],
            "iconURL": a.get("icon") or "",
            "appStoreURL": STORE_URL.format(id=store),
        })
    return apps


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else SOURCE
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    apps = showcase(read(source))
    if len(apps) < 2:
        sys.exit(f"only {len(apps)} live apps in {source}: nothing written")
    old = json.loads(out.read_text()) if out.exists() else {}
    if old.get("apps") == apps:
        print("unchanged")
        return
    data = {"apps": apps, "lastUpdated": datetime.date.today().isoformat()}
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print("wrote", len(apps), "apps:", ", ".join(a["id"] for a in apps))


if __name__ == "__main__":
    main()
