"""Publish a combo Reel on Instagram (iliaCollections | Stories), one every 3 days at noon.

Reads reel_schedule.json (id, date, time, video, caption), posts the oldest reel that is due
and not yet posted, records it in posted_reels.json. Independent of the evening carousel
(publish.py) and the morning story (publish_ig_story.py).

Environment: IG_TOKEN, IG_USER_ID, REEL_ID (optional, e.g. R03), DRY_RUN ("true" = no publish)
"""
import datetime
import json
import os
import time
import urllib.parse
from zoneinfo import ZoneInfo

from publish import DRY_RUN, HERE, IG_USER_ID, REPO_RAW, api, log

TZ = ZoneInfo("Europe/Bucharest")
MAX_LATE = datetime.timedelta(hours=30)   # a reel may be late, but not days late
REEL_ID = os.environ.get("REEL_ID", "").strip().upper()


def due_at(s):
    d = datetime.date.fromisoformat(s["date"])
    hh, mm = map(int, s["time"].split(":"))
    return datetime.datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ)


def wait_video(container_id, label):
    for _ in range(80):                       # up to ~13 minutes
        st = api("GET", container_id, {"fields": "status_code"}).get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise SystemExit(f"{label}: container status {st}")
        time.sleep(10)
    raise SystemExit(f"{label}: video not ready in time")


def main():
    schedule = json.load(open(os.path.join(HERE, "reel_schedule.json")))
    path = os.path.join(HERE, "posted_reels.json")
    posted = json.load(open(path)) if os.path.exists(path) else {}
    now = datetime.datetime.now(TZ)

    if REEL_ID:
        item = next((s for s in schedule if s["id"] == REEL_ID), None)
        if not item:
            raise SystemExit(f"Reel {REEL_ID} not in reel_schedule.json")
    else:
        due = [s for s in schedule if due_at(s) <= now and s["id"] not in posted
               and now - due_at(s) <= MAX_LATE]
        if not due:
            nxt = next((s for s in sorted(schedule, key=due_at) if due_at(s) > now), None)
            log(f"No reel due now ({now:%Y-%m-%d %H:%M} Bucharest). Next: "
                + (f"{nxt['id']} at {due_at(nxt):%Y-%m-%d %H:%M}" if nxt else "none"))
            return
        item = min(due, key=due_at)

    rid = item["id"]
    if rid in posted and not DRY_RUN:
        log(f"{rid} already posted: {posted[rid].get('permalink')}. Skipping.")
        return
    log(f"{rid} - {item['title']} | dry_run={DRY_RUN}")

    url = f"{REPO_RAW}/{urllib.parse.quote(item['video'])}"
    c = api("POST", f"{IG_USER_ID}/media", {"media_type": "REELS", "video_url": url,
                                             "caption": item["caption"], "share_to_feed": "true"})
    log(f"  container {c['id']}")
    wait_video(c["id"], rid)
    if DRY_RUN:
        log("DRY RUN OK - reel container ready, nothing was published.")
        return

    media = api("POST", f"{IG_USER_ID}/media_publish", {"creation_id": c["id"]})
    try:
        info = api("GET", media["id"], {"fields": "permalink,timestamp"})
    except SystemExit:
        info = {}
    log(f"PUBLISHED {rid}: {info.get('permalink') or media['id']}")
    posted[rid] = {"title": item["title"], "media_id": media["id"],
                   "permalink": info.get("permalink"),
                   "timestamp": info.get("timestamp") or now.isoformat()}
    with open(path, "w") as f:
        json.dump(posted, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
