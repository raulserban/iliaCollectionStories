"""One-off: New Year 2027 greeting (feed post + Instagram Story). MODE=check prepares only; MODE=publish posts."""
import json, os, time, urllib.error, urllib.parse, urllib.request
G = "https://graph.facebook.com/v27.0"
T = os.environ["IG_TOKEN"].strip(); U = os.environ["IG_USER_ID"]; MODE = os.environ["MODE"]
RAW = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{os.environ['GITHUB_SHA']}/newyear2027"
CAPTION = open("newyear2027/caption.txt", encoding="utf-8").read().strip()

def api(method, path, **p):
    d = urllib.parse.urlencode({**p, "access_token": T})
    r = urllib.request.Request(f"{G}/{path}?{d}") if method == "GET" else urllib.request.Request(f"{G}/{path}", data=d.encode(), method="POST")
    try:
        with urllib.request.urlopen(r, timeout=90) as f: return json.load(f)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API error {e.code} on {method} {path}: {e.read().decode(errors='replace')}".replace(T, "***"))

def ready(cid, label):
    for _ in range(40):
        s = api("GET", cid, fields="status_code").get("status_code")
        if s == "FINISHED": print(label, "ready", flush=True); return
        if s in ("ERROR", "EXPIRED"): raise SystemExit(f"{label}: {s}")
        time.sleep(5)
    raise SystemExit(f"{label}: timeout")

print("ACCOUNT", api("GET", U, fields="username").get("username"), "MODE", MODE, flush=True)
dup = [m for m in api("GET", f"{U}/media", fields="caption,permalink", limit="8").get("data", []) if (m.get("caption") or "").strip() == CAPTION]
if dup: raise SystemExit(f"Already posted: {dup[0]['permalink']}. Nothing done.")
post = api("POST", f"{U}/media", image_url=f"{RAW}/post.jpg", caption=CAPTION)["id"]
story = api("POST", f"{U}/media", image_url=f"{RAW}/story.jpg", media_type="STORIES")["id"]
ready(post, "post"); ready(story, "story")
if MODE != "publish": print("CHECK OK - nothing published"); raise SystemExit(0)
for label, cid in (("POST", post), ("STORY", story)):
    m = api("POST", f"{U}/media_publish", creation_id=cid)["id"]
    print("PUBLISHED", label, m, flush=True)
    try: print("LINK", label, api("GET", m, fields="permalink").get("permalink"), flush=True)
    except SystemExit as e: print("link unavailable", e, flush=True)
