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
    # 9 Dec 2026, the owner: "Comment BOOK" -> the free e-book link by private DM
    # (Instagram private reply to a comment; allowed once per comment, within 7 days).
    # 17 Dec 2026: the new videos end on "Comment AUDIO" (free audiobook). BOOK keeps
    # sending the e-book link. Each keyword has its own link and message.
    kws = [k.strip().upper() for k in os.environ.get("IG_DM_KW", "AUDIO,BOOK").split(",") if k.strip()]
    links = {"AUDIO": os.environ.get("AUDIO_URL", "").strip(), "BOOK": os.environ.get("OFFER_URL", "").strip()}
    kws = [k for k in kws if links.get(k) or os.environ.get("OFFER_URL")]
    if kws:
        hit = re.compile(r"\b(" + "|".join(re.escape(k) for k in kws) + r")\b", re.I)
        dm_state = set(state.get("dm", []))
        for c in [t for t in todo if hit.search(t["text"]) and t["id"] not in dm_state]:
            k = hit.search(c["text"]).group(1).upper()
            url = links.get(k) or os.environ.get("OFFER_URL", "").strip()
            es = bool(re.search(r"[áéíóúñ¿¡]|\b(gracias|quiero|libro|por favor|hola)\b", c["text"], re.I))
            # 22 Dec 2026, owner: "let's do the same" as the long welcome DM the official
            # Kevin account sends. Same shape, but honest: we are The Success Club (a fan
            # page), not Kevin's official account; no money figures, no "$500 value";
            # affiliate link disclosed. Both keywords get the same gift (AUDIO + e-book).
            msg = ((f"¡Bienvenido a The Success Club! \U0001F451\n\n"
                    f"Aquí compartimos cada día las enseñanzas de Kevin Trudeau, autor de bestsellers y una de "
                    f"las voces más conocidas en manifestación, mentalidad de riqueza y poder personal. Por "
                    f"décadas ha enseñado sobre éxito, abundancia y cómo liberar el potencial humano a "
                    f"personas de todo el mundo.\n\n"
                    f"Como regalo por ver nuestros videos, aquí tienes acceso GRATIS a la legendaria serie de "
                    f"audio y e-book de Kevin: \"Your Wish Is Your Command\" \U0001F3A7\U0001F4D6\n\n"
                    f"Es la llave que falta en la Ley de la Atracción: el 'secreto' detrás de 'El Secreto'. "
                    f"Kevin comparte principios de manifestación, mentalidad, energía y cómo crear la vida "
                    f"que de verdad deseas.\n\n"
                    f"\U0001F449 Recíbelo gratis aquí: {url}\n(Enlace de afiliado.)\n\n"
                    f"¿Qué idea del video te llegó más?") if es else
                   (f"Welcome to The Success Club! \U0001F451\n\n"
                    f"Every day we share the teachings of Kevin Trudeau, a bestselling author and one of the "
                    f"best-known voices in manifestation, wealth mindset and personal empowerment. For "
                    f"decades Kevin has taught success, abundance and unlocking human potential to people "
                    f"around the world.\n\n"
                    f"As a gift for watching, here is FREE access to Kevin's legendary audio series and "
                    f"e-book: \"Your Wish Is Your Command\" \U0001F3A7\U0001F4D6\n\n"
                    f"It holds the missing key to the Law of Attraction - the 'Secret' behind 'The Secret'. "
                    f"Inside, Kevin shares principles on manifestation, mindset, energy and creating the "
                    f"life you truly desire.\n\n"
                    f"\U0001F449 Get it free here: {url}\n(Affiliate link.)\n\n"
                    f"Which idea from the video hit you most?"))
            print(f"DM to @{c['user']} for comment {c['text'][:60]!r}")
            dm_state.add(c["id"])
            done.add(c["id"])
            if DRY:
                continue
            r = requests.post(f"{G}/{ig}/messages", timeout=60, json={
                "recipient": {"comment_id": c["id"]}, "message": {"text": msg},
                "access_token": os.environ["IG_ACCESS_TOKEN"]}).json()
            if r.get("message_id") or r.get("recipient_id"):
                pub = "¡Te lo envié por mensaje! \U0001F4E9" if es else "Sent it to your messages! \U0001F4E9"
                requests.post(f"{G}/{c['id']}/replies", timeout=60,
                              data={"message": pub, "access_token": os.environ["IG_ACCESS_TOKEN"]})
                AC.log(f"dm sent to @{c['user']}")
            else:
                AC.log(f"dm refused: {str(r)[:200]}")
        state["dm"] = sorted(dm_state)[-3000:]
        todo = [t for t in todo if t["id"] not in dm_state]
    todo = todo[:MAX_PER_RUN]
    AC.log(f"ig replies: {len(todo)} new comment(s)")
    if not todo:
        if not DRY:
            json.dump(state, open(STATE, "w"), indent=0)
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
