#!/usr/bin/env python3
"""Post a daily pack to its YouTube channel, as a Short (vertical, up to 3 minutes).

Usage: youtube.py palmeiras out/times/palmeiras-YYYY-MM-DD [--publish] [--again] [--title T] [--privacy public|unlisted|private]
Without --publish it only checks the channel and shows the title. What already went out in this half of the day (EDITION, or the
hour) is skipped, unless --again. The upload is never repeated: after an error the video may be there.

YT_CLIENT_ID, YT_CLIENT_SECRET: the Google project's. YT_CHANNELS: JSON, {"palmeiras": {"id": "UC...", "refresh_token": "..."}}.
A name that isn't there has no channel yet, and nothing is posted.
"""
import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com"
ZONE = ZoneInfo("America/Sao_Paulo")
START = date(2026, 12, 28)  # the first day it posts by itself
NEWS, SHOWS, SPORTS = "25", "24", "17"
CATEGORY = {"mundo": NEWS, "brasil": NEWS, "bolsa": NEWS, "fofocas": SHOWS, "novelas": SHOWS}


def call(url, data=None, headers=None, method=None, timeout=60, tries=1, missing=None):
    """Only reads take several tries. missing: what to answer to a 404."""
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, headers or {}, method=method), timeout=timeout) as r:
                return json.loads(r.read() or b"{}"), r.headers
        except urllib.error.HTTPError as e:
            if e.code == 404 and missing is not None:
                return missing, {}
            problem = f"HTTP {e.code} {e.read().decode(errors='replace')[:500]}"
            if e.code < 500 and e.code != 429:
                break
        except OSError as e:
            problem = str(e)
        if n < tries - 1:
            time.sleep(5 * (n + 1))
    raise SystemExit(f"YouTube: ERROR: {problem}")


def title_of(caption):
    """The strongest subject first, then what the video is, from the caption: up to 100 characters."""
    lines = [l.strip() for l in caption.splitlines() if l.strip()]
    head = lines[0].rstrip(":")
    if m := re.match(r"Curiosidade #\d+: (.+)", head):
        tag = next(iter(re.findall(r"#\w+", caption.split("\n", 1)[1])), "#futebol")
        parts, tail = [m[1]], f" {tag} #shorts"
    else:
        parts = [l[1:].strip() for l in lines if l.startswith("•")][:2] if re.search(r"\d\d/\d\d", head) else []
        head = re.sub(r"(\d\d/\d\d)/\d{4}", r"\1", head)
        parts, tail = (parts, f" | {head} #shorts") if parts else ([head], " #shorts")
    if len(parts) > 1 and len(" e ".join(parts) + tail) > 100 or len(parts) > 1 and ";" in "".join(parts):
        parts = parts[:1]
    room = 100 - len(tail)
    text = "; ".join(parts)
    if len(text) > room and len(parts) > 1:
        text = parts[0]
    return (text if len(text) <= room else text[:room - 1].rsplit(" ", 1)[0] + "…") + tail


def main():
    a = argparse.ArgumentParser()
    a.add_argument("name")
    a.add_argument("pack", type=Path)
    a.add_argument("--publish", action="store_true")
    a.add_argument("--again", action="store_true")
    a.add_argument("--title")
    a.add_argument("--privacy", default="public", choices=("private", "unlisted", "public"))
    a = a.parse_args()
    channel = json.loads(os.environ.get("YT_CHANNELS") or "{}").get(a.name)
    if not channel:
        return print(f"{a.name}: no YouTube channel yet, nothing to post")
    video, caption = a.pack / "reels.mp4", (a.pack / "legenda.txt").read_text().strip()
    title = a.title or title_of(caption)
    now = datetime.now(ZONE)
    token = call("https://oauth2.googleapis.com/token", urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"], "refresh_token": channel["refresh_token"],
        "grant_type": "refresh_token"}).encode(), tries=4)[0]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    found = call(f"{API}/youtube/v3/channels?part=snippet&mine=true", headers=auth, tries=4)[0]["items"][0]
    if found["id"] != channel["id"]:
        raise SystemExit(f"{a.name}: the token is of another channel ({found['snippet']['title']})")
    where = f"YouTube {found['snippet']['title']}"
    morning = os.environ["EDITION"] == "manha" if os.environ.get("EDITION") else now.hour < 14
    sent = call(f"{API}/youtube/v3/playlistItems?part=contentDetails&maxResults=20&playlistId=UU{channel['id'][2:]}", headers=auth, tries=4, missing={})[0].get("items", [])
    times = [datetime.fromisoformat(i["contentDetails"]["videoPublishedAt"].replace("Z", "+00:00")).astimezone(ZONE) for i in sent if i["contentDetails"].get("videoPublishedAt")]
    if any(t.date() == now.date() and (t.hour < 14) == morning for t in times) and not a.again:
        return print(f"{where}: already out in this edition")
    if not a.publish or now.date() < START and not a.again:
        return print(f"{where}: ready, not posted: {title!r}")
    body = {"snippet": {"title": title.replace("<", "").replace(">", ""), "description": caption[:4500].replace("<", "").replace(">", ""), "categoryId": CATEGORY.get(a.name, SPORTS),
                        "tags": [t[1:] for t in dict.fromkeys(re.findall(r"#[^\W\d]\w*", caption))][:15], "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
            "status": {"privacyStatus": a.privacy, "selfDeclaredMadeForKids": False}}
    size = str(video.stat().st_size)
    place = call(f"{API}/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status", json.dumps(body).encode(),
                 {**auth, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Length": size, "X-Upload-Content-Type": "video/mp4"})[1]["Location"]
    with video.open("rb") as f:
        done = call(place, f, {**auth, "Content-Type": "video/mp4", "Content-Length": size}, "PUT", 900)[0]
    state = done["status"]["privacyStatus"]
    print(f"{where}: PUBLISHED https://www.youtube.com/shorts/{done['id']} ({state}{'' if state == a.privacy else ', and not ' + a.privacy + ' as asked'})", flush=True)


if __name__ == "__main__":
    main()
