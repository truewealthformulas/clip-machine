"""Replies to new comments on @thesuccessclubco (Instagram), every 30 minutes.

29 Nov 2026, the owner said yes to: "every 30 minutes the system reads new
comments on reels and carousels and replies from @thesuccessclubco".
Instagram rewards conversation in the first hours after a post.

The rules the owner approved:
  * short, warm, ask something back; English, or Spanish when they wrote Spanish
  * NO links, NO promotion, NO "DM me", NO money or health promises
  * skip spam, insults, bots and emoji-only noise
  * comments from the last 48 hours only, ONE reply per comment, never to ourselves
  * quiet hours 23:00-07:00 New York, like the posting
"""
import datetime as dt
import json
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as AC  # noqa: E402

G = "https://graph.facebook.com/v21.0"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "ig_replied.json")
MAX_PER_RUN = int(os.environ.get("IG_REPLY_MAX", "15"))
DRY = "--dry" in sys.argv
BAN = re.compile(r"http|www\.|\.com|link|bio|dm\b|inbox|whatsapp|telegram|free|training|"
                 r"guarantee|cure|heal|disease|\$\d|earn|income|buy|discount|offer", re.I)


def now_ny():
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo("America/New_York"))


def get(path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.get(f"{G}/{path}", params=params, timeout=60)
    d = r.json()
    if "error" in d:
        raise RuntimeError(str(d["error"])[:200])
    return d


def main():
    h = now_ny().hour
    if (h >= 23 or h < 7) and "--force" not in sys.argv:
        print("quiet hours")
        return 0
    ig = os.environ["IG_USER_ID"]
    me = get(ig, fields="username").get("username", "").lower()
    state = json.load(open(STATE)) if os.path.exists(STATE) else {"replied": []}
    done = set(state["replied"])
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=48)
    todo = []
    for m in get(f"{ig}/media", fields="id,caption,timestamp,media_product_type", limit=25).get("data", []):
        if dt.datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00")) < since - dt.timedelta(days=5):
            continue
        cs = get(f"{m['id']}/comments", fields="id,text,username,timestamp,replies{username}", limit=50)
        for c in cs.get("data", []):
            if c["id"] in done or (c.get("username") or "").lower() == me:
                continue
            if dt.datetime.fromisoformat(c["timestamp"].replace("+0000", "+00:00")) < since:
                continue
            if any((r.get("username") or "").lower() == me for r in (c.get("replies") or {}).get("data", [])):
                done.add(c["id"])
                continue
            text = (c.get("text") or "").strip()
            if len(re.sub(r"[\W_]+", "", text)) < 2:          # emoji-only / empty
                done.add(c["id"])
                continue
            todo.append({"id": c["id"], "user": c.get("username"), "text": text[:400],
                         "post": (m.get("caption") or "")[:300]})
    todo = todo[:MAX_PER_RUN]
    AC.log(f"ig replies: {len(todo)} new comment(s)")
    if not todo:
        return 0
    sysmsg = ("You reply to Instagram comments for @thesuccessclubco, a page sharing Kevin Trudeau's "
              "teachings on success and money mindset. Write like a warm, real person: 1-2 short "
              "sentences, at most 1 emoji, and usually end with a short question that invites them "
              "to share more. Reply in Spanish if the comment is in Spanish, otherwise English. NEVER "
              "include links, never mention the bio, DMs, a training, a product, prices, or promise "
              "money, income or health results. For spam, insults, bots, scams or anything off-topic "
              "or hostile, return SKIP. Return JSON only.")
    user = "Comments (with the post they are on):\n" + json.dumps(todo, ensure_ascii=False) + \
        '\n\nReply: {"replies": [{"id": "...", "reply": "... or SKIP"}]}'
    out = AC.ask_json(sysmsg, user, max_tokens=3000)
    by = {r.get("id"): (r.get("reply") or "").strip() for r in out.get("replies") or []}
    sent = 0
    for c in todo:
        rep = by.get(c["id"], "SKIP")
        done.add(c["id"])
        if not rep or rep.upper().startswith("SKIP") or BAN.search(rep) or len(rep) > 300:
            continue
        print(f"@{c['user']}: {c['text'][:80]!r} -> {rep!r}")
        if DRY:
            continue
        r = requests.post(f"{G}/{c['id']}/replies", timeout=60,
                          data={"message": rep, "access_token": os.environ["IG_ACCESS_TOKEN"]}).json()
        if r.get("id"):
            sent += 1
        else:
            AC.log(f"reply refused: {str(r)[:200]}")
            if "permission" in str(r).lower():
                break
    state["replied"] = sorted(done)[-3000:]
    if not DRY:
        json.dump(state, open(STATE, "w"), indent=0)
    AC.log(f"ig replies: {sent} sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
