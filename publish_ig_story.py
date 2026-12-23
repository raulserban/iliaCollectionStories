"""Re-post yesterday's story as an Instagram Story (iliaCollections | Stories).

Each morning the 9:16 image stories/NNN/story.jpg of the story posted the evening before
is published as an Instagram Story. Reads ig_story_schedule.json, posts the oldest entry
that is due and not yet posted, records it in posted_ig_stories.json. Independent of
publish.py (evening carousel), so neither can block the other.

Environment: IG_TOKEN, IG_USER_ID, IG_STORY_NUMBER (optional), DRY_RUN ("true" = no publish)
"""
import datetime
import json
import os
import urllib.parse
from zoneinfo import ZoneInfo

from publish import DRY_RUN, HERE, IG_USER_ID, REPO_RAW, api, log, wait_finished

TZ = ZoneInfo("Europe/Bucharest")
MAX_LATE = datetime.timedelta(hours=18)  # an older morning story would be stale
NUMBER = os.environ.get("IG_STORY_NUMBER", "").strip()


def due_at(s):
    d = datetime.date.fromisoformat(s["date"])
    hh, mm = map(int, s["time"].split(":"))
    return datetime.datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ)


def main():
    schedule = json.load(open(os.path.join(HERE, "ig_story_schedule.json")))
    path = os.path.join(HERE, "posted_ig_stories.json")
    posted = json.load(open(path)) if os.path.exists(path) else {}
    now = datetime.datetime.now(TZ)

    if NUMBER:
        item = next((s for s in schedule if s["number"] == int(NUMBER)), None)
        if not item:
            raise SystemExit(f"Story {NUMBER} not in ig_story_schedule.json")
    else:
        due = [s for s in schedule if due_at(s) <= now and s["id"] not in posted
               and now - due_at(s) <= MAX_LATE]
        if not due:
            nxt = next((s for s in sorted(schedule, key=due_at) if due_at(s) > now), None)
            log(f"No Instagram story due now ({now:%Y-%m-%d %H:%M} Bucharest). Next: "
                + (f"{nxt['id']} at {due_at(nxt):%Y-%m-%d %H:%M}" if nxt else "none"))
            return
        item = min(due, key=due_at)

    sid = item["id"]
    if sid in posted and not DRY_RUN:
        log(f"{sid} already posted. Skipping.")
        return
    log(f"{sid} - {item['title']} | dry_run={DRY_RUN}")

    url = f"{REPO_RAW}/{urllib.parse.quote(item['image'])}"
    c = api("POST", f"{IG_USER_ID}/media", {"image_url": url, "media_type": "STORIES"})
    log(f"  container {c['id']}")
    wait_finished(c["id"], sid)
    if DRY_RUN:
        log("DRY RUN OK - story container ready, nothing was published.")
        return

    media = api("POST", f"{IG_USER_ID}/media_publish", {"creation_id": c["id"]})
    try:
        info = api("GET", media["id"], {"fields": "permalink,timestamp"})
    except SystemExit:
        info = {}
    log(f"PUBLISHED {sid}: {info.get('permalink') or media['id']}")
    posted[sid] = {"title": item["title"], "media_id": media["id"],
                   "permalink": info.get("permalink"),
                   "timestamp": info.get("timestamp") or now.isoformat()}
    with open(path, "w") as f:
        json.dump(posted, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
