#!/usr/bin/env python3
"""Post a team's daily pack to its Instagram account: the video as a reel, which also shows
in the feed, and as a story.

Usage: instagram.py palmeiras out/times/palmeiras-YYYY-MM-DD [--publish] [--only story|reels] [--again]
--again posts even if one already went out today (with EDITION, in this half of the day).
Without --publish it only checks the account, the files and what is already there.

Token: IG_TOKEN_<TEAM> (a system user's token, with instagram_content_publish). The id says
which account it is, whatever its name is now, and what already went out today is skipped, so the
job can run again. The publish call is never repeated: after a network error the post may be out.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://graph.facebook.com/v27.0"
UPLOAD = "https://rupload.facebook.com/ig-api-upload/v27.0"
SAME_CONTAINER = 2  # uploads to a container before a new one: when the second failed, the third and fourth did too
UPLOAD_MINUTES = 30
ZONE = ZoneInfo("America/Sao_Paulo")
ACCOUNTS = {  # team: (username, Instagram id)
    "palmeiras": ("resenhas.fc.palmeiras", "17841480758830280"),
    "corinthians": ("resenhas.fc.corinthians", "17841460480708679"),
    "flamengo": ("resenhas.fc.flamengo", "17841443854625248"),
    "vasco": ("resenhas.fc.vasco", "17841415990872464"),
    "sao-paulo": ("resenhas.fc.saopaulo", "17841478065149510"),
    "santos": ("resenhas.fc.santos", "17841440749009224"),
    "novelas": ("resenhas.novelas", "17841457075093132"),
    "fofocas": ("resenhas.fofocas", "17841432480125148"),
    "bolsa": ("resenha.bolsa", "17841460357865197"),
    "mundo": ("resenhas.news", "17841441066198668"),
    "brasil": ("resenhas.brasil", "17841477643543815"),
}


class Refused(Exception):
    pass


def call(method, path, token, **params):
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{API}/{path}" + (f"?{query}" if method == "GET" else ""), method=method,
                                 data=query.encode() if method == "POST" else None,
                                 headers={"Authorization": f"Bearer {token}"})
    for attempt in range(4 if method == "GET" else 1):  # only reads are repeated
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            error = json.loads(e.read() or b"{}").get("error", {})
            text = f"{path}: HTTP {e.code} {error.get('message', '')} {error.get('error_user_msg', '')}".strip()
            if e.code < 500:
                raise Refused(text) from None
            problem = text
        except OSError as e:
            problem = f"{path}: {e}"
        time.sleep(5 * attempt + 2)
    raise RuntimeError(problem)


def wait(container, token, minutes=15):
    end = time.time() + minutes * 60
    while time.time() < end:
        r = call("GET", container, token, fields="status_code,status")
        if r["status_code"] == "FINISHED":
            return
        if r["status_code"] != "IN_PROGRESS":
            raise RuntimeError(f"Instagram refused the media: {r}")
        time.sleep(6)
    raise RuntimeError("Instagram took too long; nothing was published")


def video(ig, token, path, **params):
    """A container with the video, ready to publish.

    Meta processes the file inside the upload request and gives up after some 35 s ("ProcessingFailedError"),
    which a one-minute video often takes. The work done stays in the container: the same file sent again to
    the same container is accepted in seconds. A new container would start from zero.
    """
    data = path.read_bytes()
    end, box, sent, attempt = time.time() + UPLOAD_MINUTES * 60, None, 0, 0
    while True:
        attempt += 1
        if box is None:
            box, sent = call("POST", f"{ig}/media", token, upload_type="resumable", **params)["id"], 0
        req = urllib.request.Request(f"{UPLOAD}/{box}", data=data, method="POST", headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data)),
            "Content-Type": "application/octet-stream"})
        started = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                answer = r.read().decode()
        except urllib.error.HTTPError as e:
            answer = e.read().decode(errors="replace")
        except OSError as e:
            answer = str(e)
        sent += 1
        print(f"upload {attempt}, container {box}, {time.time() - started:.0f} s: {answer[:200]}".replace(token, "[token]"), flush=True)
        if '"success":true' in answer.replace(" ", ""):
            return box
        try:  # it may have finished by itself, and then it takes no more uploads
            status = call("GET", box, token, fields="status_code")["status_code"]
        except (Refused, RuntimeError) as e:
            status = str(e)
        if status == "FINISHED":
            return box
        if time.time() > end:
            raise RuntimeError(f"upload: {answer[:300]}")
        if status != "IN_PROGRESS" or sent == SAME_CONTAINER:
            box = None
            time.sleep(5)


def main():
    team, pack, publish = sys.argv[1], Path(sys.argv[2]), "--publish" in sys.argv
    if team not in ACCOUNTS:
        print(f"{team}: no Instagram account yet, nothing to post")
        return
    username, ig = ACCOUNTS[team]
    token = os.environ.get(f"IG_TOKEN_{team.upper().replace('-', '_')}", "").strip()
    if not token:
        raise SystemExit(f"{team}: the token is missing")
    now = call("GET", ig, token, fields="username")["username"]
    if now != username:  # the id is the account's for good: the owner only changed its name
        print(f"{team}: @{username} is now @{now}: update ACCOUNTS", flush=True)
        username = now
    caption = (pack / "legenda.txt").read_text().strip()
    cover = (pack / "capa.txt").read_text().strip() if (pack / "capa.txt").exists() else "2500"
    today = datetime.now(ZONE).date()

    def is_today(m):
        at = datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z").astimezone(ZONE)
        # the news accounts have two editions a day (editions.py): one in each half
        return at.date() == today and ("EDITION" not in os.environ or (at.hour < 14) == (os.environ["EDITION"] == "manha"))

    media = call("GET", f"{ig}/media", token, fields="media_type,media_product_type,timestamp", limit=25).get("data", [])
    stories = call("GET", f"{ig}/stories", token, fields="media_type,timestamp").get("data", [])
    done = {"reels": any(m.get("media_product_type") == "REELS" and is_today(m) for m in media),
            "story": any(m["media_type"] == "VIDEO" and is_today(m) for m in stories)}
    steps = {"reels": lambda: video(ig, token, pack / "reels.mp4", media_type="REELS", caption=caption,
                                    share_to_feed="true", thumb_offset=cover),
             "story": lambda: video(ig, token, pack / "story.mp4", media_type="STORIES")}
    if "--only" in sys.argv:
        steps = {n: steps[n] for n in [sys.argv[sys.argv.index("--only") + 1]]}
    failed = False
    for name, prepare in steps.items():
        if done[name] and "--again" not in sys.argv:
            print(f"@{username} {name}: already out today")
            continue
        if not publish:
            print(f"@{username} {name}: ready (no --publish)")
            continue
        try:
            box = prepare()
            wait(box, token)
        except (Refused, RuntimeError, OSError) as e:
            print(f"@{username} {name}: ERROR, not published: {e}".replace(token, "[token]"))
            failed = True
            continue
        try:
            post = call("POST", f"{ig}/media_publish", token, creation_id=box)["id"]
        except (Refused, RuntimeError) as e:
            print(f"@{username} {name}: ERROR when publishing, check the profile: {e}".replace(token, "[token]"))
            failed = True
            continue
        try:
            link = call("GET", post, token, fields="permalink").get("permalink", post)
        except (Refused, RuntimeError):
            link = post
        print(f"@{username} {name}: PUBLISHED {link}", flush=True)
    sys.exit(failed)


main()
