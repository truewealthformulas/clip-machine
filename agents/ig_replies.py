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


def send_dm(ig, recipient, text):
    """Instagram Send API. Tries the IG account endpoint, then the Facebook Page one
    (accounts connected through Facebook Login use the Page). Returns the answer."""
    body = {"recipient": recipient, "message": {"text": text}}
    tries = [(ig, os.environ["IG_ACCESS_TOKEN"])]
    page = os.environ.get("FB_PAGE_ID", "").strip()
    if page:
        tries += [(page, os.environ["IG_ACCESS_TOKEN"])]
        if os.environ.get("FB_ACCESS_TOKEN"):
            tries += [(page, os.environ["FB_ACCESS_TOKEN"])]
    r = {}
    for who, tok in tries:
        r = requests.post(f"{G}/{who}/messages", timeout=60, json=dict(body, access_token=tok)).json()
        if r.get("message_id") or r.get("recipient_id"):
            return r
    return r


def read_dms(ig):
    """{their_id: [(from_id, text, iso_time), ...newest first]} for recent Instagram
    conversations, or None when this login cannot read messages (then the DM goes
    out in one step, link included, so nobody is left without it)."""
    page = os.environ.get("FB_PAGE_ID", "").strip()
    tries = []
    if page:
        tries += [(page, os.environ["IG_ACCESS_TOKEN"])]
        if os.environ.get("FB_ACCESS_TOKEN"):
            tries += [(page, os.environ["FB_ACCESS_TOKEN"])]
    tries += [(ig, os.environ["IG_ACCESS_TOKEN"])]
    for who, tok in tries:
        try:
            d = requests.get(f"{G}/{who}/conversations", timeout=60, params={
                "platform": "instagram", "limit": 50, "access_token": tok,
                "fields": "participants,messages.limit(5){message,from,created_time}"}).json()
        except Exception:
            continue
        if "error" in d or "data" not in d:
            continue
        out = {}
        for cv in d["data"]:
            msgs = [(str((m.get("from") or {}).get("id", "")), m.get("message") or "", m.get("created_time") or "")
                    for m in (cv.get("messages") or {}).get("data", [])]
            for p in (cv.get("participants") or {}).get("data", []):
                if str(p.get("id")) not in (str(ig), page):
                    out[str(p["id"])] = msgs
        return out
    return None


def stat(state, key, n=1):
    """Weekly counters for the 77-members goal (read by the weekly report)."""
    wk = now_ny().strftime("%G-W%V")
    st = state.setdefault("stats", {}).setdefault(wk, {})
    st[key] = st.get(key, 0) + n


def info_first(es):
    # 31 Dec 2026, owner: "always talk about the benefits". Only what GIN's own site says
    # (member-benefits, faq, membership-levels); no health or money promises. No price here:
    # it goes up on 1 Jan 2027 and Jose tells it on the call. Instagram allows 1,000 bytes.
    if es:
        return ("¡Gracias por preguntar por GIN! \U0001F451\n\n"
                "Es el mejor club privado de éxito para miembros. Lo que recibes:\n"
                "\u2705 Entrenamiento de éxito paso a paso, nivel por nivel\n"
                "\u2705 Más de 100 lecciones en video y audio\n"
                "\u2705 4 grandes eventos al año (tu primera entrada es gratis)\n"
                "\u2705 Reuniones cada mes, en persona o en línea\n"
                "\u2705 Una comunidad de personas con tus mismas metas\n\n"
                "Para orientarte mejor, 2 preguntas rápidas:\n"
                "1) ¿A qué te dedicas?\n"
                "2) ¿Qué área de tu vida quieres mejorar más ahora mismo?")
    return ("Thanks for asking about GIN! \U0001F451\n\n"
            "It's the best private members club for success. What you get:\n"
            "\u2705 Step-by-step success training, one level at a time\n"
            "\u2705 100+ video and audio lessons\n"
            "\u2705 4 major events a year (your first ticket is free)\n"
            "\u2705 Monthly meetings, in person or online\n"
            "\u2705 A community of people with the same goals\n\n"
            "So I can point you to the right info, 2 quick questions:\n"
            "1) What do you do for work?\n"
            "2) What's the one area of your life you most want to improve right now?")


def info_second(es):
    link = os.environ.get("GIN_CALL_LINK", "").strip()
    if es:
        return ("¡Gracias por compartirlo! \U0001F64F\n\n"
                "El siguiente paso es una llamada de 30 minutos con Jose, para explicarte cómo funciona "
                "GIN y cuánto cuesta, y ver si es para ti. Sin compromiso. (Soy afiliado: puedo ganar una comisión.)\n\n" +
                (f"\U0001F449 Elige tu horario aquí: {link}" if link else
                 "Jose te escribirá personalmente aquí en las próximas 24 horas para coordinarla."))
    return ("Thank you for sharing that! \U0001F64F\n\n"
            "The next step is a 30-minute call with Jose. He'll explain how GIN works, what it costs and "
            "whether it's a fit for you. No pressure. (I'm an affiliate, so I may earn a commission.)\n\n" +
            (f"\U0001F449 Pick a time here: {link}" if link else
             "Jose will message you personally here within 24 hours to set it up."))


# 29 Dec 2026, the owner: free audio -> hardcover book / mentorship -> GIN training.
# Answers to one-word replies in the DMs. Facts and prices read on each official page
# that day; no money or health promises, affiliate link named, no countdown timers.
MENU = {
    "book": ("BOOK_URL",
             "Great choice! \U0001F4D6\n\nThis is the hardcover of \"Your Wish Is Your Command\": the expanded "
             "500-page edition, mailed to you, with the e-book included right away. It's $39.95 plus shipping "
             "and tax.\n\n\U0001F449 {url}\n(Affiliate link: I may earn a commission.)",
             "\u00a1Buena elecci\u00f3n! \U0001F4D6\n\nEs la edici\u00f3n de tapa dura de \"Your Wish Is Your Command\": "
             "500 p\u00e1ginas, te llega por correo y el e-book est\u00e1 incluido desde el primer momento. Cuesta $39.95 "
             "m\u00e1s env\u00edo e impuestos. (Est\u00e1 en ingl\u00e9s.)\n\n\U0001F449 {url}\n(Enlace de afiliado: puedo "
             "ganar una comisi\u00f3n.)"),
    "mentorship": ("MENTORSHIP_URL",
                   "Here it is! \U0001F399\ufe0f\n\nIt's a live group video call with Kevin every month: he teaches and "
                   "answers questions. You also get the recordings of past calls. It's $25 a month and you can cancel "
                   "anytime.\n\n\U0001F449 {url}\n(Affiliate link: I may earn a commission.)",
                   "\u00a1Aqu\u00ed est\u00e1! \U0001F399\ufe0f\n\nEs una videollamada en vivo y en grupo con Kevin cada mes: "
                   "ense\u00f1a y responde preguntas. Tambi\u00e9n tienes las grabaciones de llamadas anteriores. Cuesta $25 al "
                   "mes y puedes cancelar cuando quieras. (Es en ingl\u00e9s.)\n\n\U0001F449 {url}\n(Enlace de afiliado: "
                   "puedo ganar una comisi\u00f3n.)"),
}
MENU_WORD = re.compile(r"\b(book|libro|mentorship|mentoring|mentor[i\u00ed]a)\b", re.I)
GIN_WORD = re.compile(r"\binfo\b", re.I)
GIN_SHORT = re.compile(r"\b(training|entrenamiento|club|gin)\b", re.I)      # only in a short reply


def wants_gin(text):
    t = text or ""
    return bool(GIN_WORD.search(t) or (len(t.split()) <= 4 and GIN_SHORT.search(t)))


def menu_replies(ig, dms, pending, info, state, nowu):
    """BOOK or MENTORSHIP in a short DM -> that link, once per word per person a week."""
    seen = state.setdefault("menu", {})
    for uid, msgs in dms.items():
        mine = [m for m in msgs if m[0] == uid and m[2]]
        if not mine or uid in pending or (info.get(uid) or {}).get("stage") == 1:
            continue
        txt, t = mine[0][1] or "", dt.datetime.fromisoformat(mine[0][2].replace("+0000", "+00:00"))
        hit = MENU_WORD.search(txt)
        if not hit or len(txt.split()) > 6 or nowu - t > dt.timedelta(hours=23):
            continue
        k = "book" if hit.group(1).lower() in ("book", "libro") else "mentorship"
        env, en, spa = MENU[k]
        url = os.environ.get(env, "").strip()
        key = f"{uid}:{k}"
        if not url or (key in seen and t <= dt.datetime.fromisoformat(seen[key]) + dt.timedelta(days=7)):
            continue
        es = hit.group(1).lower() in ("libro", "mentoria", "mentor\u00eda") or bool(
            re.search(r"[\u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00bf\u00a1]|\b(hola|gracias|quiero)\b", txt, re.I)) or bool(
            (state.get("follow", {}).get(uid) or {}).get("es"))
        r = send_dm(ig, {"id": uid}, (spa if es else en).format(url=url))
        if r.get("message_id") or r.get("recipient_id"):
            seen[key] = nowu.isoformat()
            stat(state, k + "_sent")
            AC.log(f"{k} link sent")
        else:
            AC.log(f"{k} link refused: {str(r)[:160]}")
    for key in [x for x, v in seen.items() if nowu - dt.datetime.fromisoformat(v) > dt.timedelta(days=30)]:
        seen.pop(key)


def _theirs(dms, uid, after):
    return [m for m in dms.get(uid, []) if m[0] == uid and m[2] and
            dt.datetime.fromisoformat(m[2].replace("+0000", "+00:00")) > after]


def gin_path(ig, dms, info, state, nowu):
    """27 Dec 2026: the GIN path. A DM saying INFO (or a comment, handled in main) gets
    2 questions; their answer gets the call step and is saved as a lead for Jose."""
    win = dt.timedelta(hours=23)
    for uid, msgs in dms.items():
        mine = [m for m in msgs if m[0] == uid]
        if not mine or uid in info:
            continue
        t = dt.datetime.fromisoformat(mine[0][2].replace("+0000", "+00:00")) if mine[0][2] else None
        if t and nowu - t < win and wants_gin(mine[0][1]):
            es = bool(re.search(r"[áéíóúñ¿¡]|\b(hola|gracias|quiero)\b", mine[0][1], re.I))
            r = send_dm(ig, {"id": uid}, info_first(es))
            if r.get("message_id") or r.get("recipient_id"):
                info[uid] = {"t": nowu.isoformat(), "stage": 1, "es": es}
                stat(state, "info_asked")
                AC.log(f"INFO dm sent (they wrote INFO) to {uid}")
    for uid, pd in list(info.items()):
        if pd.get("stage") != 1:
            continue
        asked = dt.datetime.fromisoformat(pd["t"])
        ans = _theirs(dms, uid, asked)
        if not ans:
            if nowu - asked > dt.timedelta(days=7):
                pd["stage"] = 0
            continue
        r = send_dm(ig, {"id": uid}, info_second(pd.get("es")))
        # Their answers stay in Instagram only (this repo is public): Jose reads them in
        # the Instagram inbox. Only a count is kept here.
        pd.update(stage=2, at=nowu.isoformat(), link=bool(os.environ.get("GIN_CALL_LINK", "").strip()))
        stat(state, "info_answered")
        AC.log("GIN lead answered the 2 questions - see the Instagram inbox"
               + ("" if (r.get("message_id") or r.get("recipient_id")) else " (call message refused)"))


def gift_followups(ig, dms, follow, state, nowu):
    """27 Dec 2026: one follow-up about 20 h after the audiobook link, still inside
    Instagram's 24 h window from their last message. It also opens the GIN door (INFO)."""
    for uid, f in list(follow.items()):
        sent = dt.datetime.fromisoformat(f["t"])
        if f.get("done") or nowu - sent < dt.timedelta(hours=20):
            continue
        msgs = [m for m in dms.get(uid, []) if m[0] == uid and m[2]]
        last = max((dt.datetime.fromisoformat(m[2].replace("+0000", "+00:00")) for m in msgs), default=None)
        if not last or nowu - last > dt.timedelta(hours=23):
            follow.pop(uid)              # window closed: no message (Instagram rule)
            continue
        es = f.get("es")
        txt = ("\u00a1Hola! \U0001F44B \u00bfPudiste empezar el audio? \U0001F3A7 \u00bfQu\u00e9 es lo que m\u00e1s te gustar\u00eda "
               "crear este a\u00f1o?\n\nSi quieres ir m\u00e1s all\u00e1, responde con una palabra:\n"
               "\U0001F4D6 LIBRO: el libro de tapa dura\n"
               "\U0001F399\ufe0f MENTORIA: llamada mensual en vivo y en grupo con Kevin, $25 al mes\n"
               "\U0001F451 CLUB: c\u00f3mo funciona GIN, el club privado de miembros\n\n"
               "Sin prisa. El audio es tuyo de todas formas. (Soy afiliado: puedo ganar una comisi\u00f3n.)"
               if es else
               "Hi! \U0001F44B Did you get a chance to start the audio? \U0001F3A7 What's the one thing you'd most love to "
               "create this year?\n\nIf you'd like to go further, just reply with one word:\n"
               "\U0001F4D6 BOOK: the hardcover book\n"
               "\U0001F399\ufe0f MENTORSHIP: a live monthly group call with Kevin, $25 a month\n"
               "\U0001F451 TRAINING: Club training with GIN, the private members club\n\n"
               "No rush. The audio is yours to enjoy either way. (I'm an affiliate, so I may earn a commission.)")
        r = send_dm(ig, {"id": uid}, txt)
        f["done"] = nowu.isoformat()
        if r.get("message_id") or r.get("recipient_id"):
            stat(state, "followups")
            AC.log(f"follow-up sent to {f.get('user') or uid}")
    for uid in [u for u, f in follow.items() if f.get("done") and
                nowu - dt.datetime.fromisoformat(f["done"]) > dt.timedelta(days=30)]:
        follow.pop(uid)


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
    # 26 Dec 2026, owner: captions now open with a topic keyword (WISH, MONEY) like the
    # big Kevin fan page - they get the same free audiobook as AUDIO.
    for _k in ("WISH", "MONEY"):
        links[_k] = links["AUDIO"]
    # 27 Dec 2026, owner: goal of 77 GIN members by Dec 2027. INFO starts the GIN path:
    # 2 short questions, then the call link (GIN_CALL_LINK) or a personal message from Jose.
    links["INFO"] = "info"
    if "INFO" not in kws:
        kws.append("INFO")
    kws = [k for k in kws if links.get(k) or os.environ.get("OFFER_URL")]
    if kws:
        hit = re.compile(r"\b(" + "|".join(re.escape(k) for k in kws) + r")\b", re.I)
        dm_state = set(state.get("dm", []))
        dms = read_dms(ig) if os.environ.get("IG_DM_ASK", "1") == "1" else None
        AC.log("dm mode: " + ("ask first, link after their reply" if dms is not None else "link in the first message"))
        pending = state.get("pending", {})
        nowu = dt.datetime.now(dt.timezone.utc)
        info = state.get("info", {})
        follow = state.get("follow", {})
        if dms is not None and not DRY:
            menu_replies(ig, dms, pending, info, state, nowu)
            gin_path(ig, dms, info, state, nowu)
            gift_followups(ig, dms, follow, state, nowu)
        for uid, pd in list(pending.items()):
            asked = dt.datetime.fromisoformat(pd["t"])
            if nowu - asked > dt.timedelta(hours=23):     # Instagram's 24h reply window
                pending.pop(uid)
                continue
            if dms is None:
                continue
            theirs = [m for m in dms.get(uid, []) if m[0] == uid and
                      m[2] and dt.datetime.fromisoformat(m[2].replace("+0000", "+00:00")) > asked]
            if not theirs:
                continue
            said = theirs[0][1].strip().lower()
            pending.pop(uid)
            if re.match(r"^(no|nope|no thanks|no gracias|not now)\b", said):
                continue
            es2 = pd.get("es")
            link = (f"¡Aquí lo tienes! \U0001F381 \"Your Wish Is Your Command\", la serie de audio y el e-book de "
                    f"Kevin, gratis:\n\U0001F449 {pd['url']}\n(Enlace de afiliado.)\n\n"
                    f"¡Disfrútalo! ¿Qué idea del video te llegó más?" if es2 else
                    f"Here it is! \U0001F381 \"Your Wish Is Your Command\" - Kevin's audio series and e-book, "
                    f"free:\n\U0001F449 {pd['url']}\n(Affiliate link.)\n\n"
                    f"Enjoy it! Which idea from the video hit you most?")
            print(f"link to @{pd.get('user')} (they replied {said[:40]!r})")
            if not DRY:
                r = send_dm(ig, {"id": uid}, link)
                AC.log(("link sent to @" if (r.get("message_id") or r.get("recipient_id")) else "link refused: ")
                       + (pd.get("user") or "") + ("" if r.get("message_id") else " " + str(r)[:160]))
                if r.get("message_id") or r.get("recipient_id"):
                    stat(state, "gift_sent")
                    follow[uid] = {"t": nowu.isoformat(), "their": theirs[0][2], "es": es2, "user": pd.get("user")}
        for c in [t for t in todo if hit.search(t["text"]) and t["id"] not in dm_state]:
            k = hit.search(c["text"]).group(1).upper()
            url = links.get(k) or os.environ.get("OFFER_URL", "").strip()
            es = bool(re.search(r"[áéíóúñ¿¡]|\b(gracias|quiero|libro|por favor|hola)\b", c["text"], re.I))
            # 22 Dec 2026, owner: do it like the official Kevin account - a welcome message
            # that ASKS "would you like it?", and the link once they answer. Honest version:
            # we are The Success Club (a fan page), no money figures, affiliate link disclosed.
            # Instagram allows one message per comment until the person writes back, so the
            # two steps are used only when this login can read the replies (dms is not None);
            # otherwise the link goes in the first message.
            ask = dms is not None
            if k == "INFO":
                msg = info_first(es)
                print(f"INFO DM to @{c['user']}")
                dm_state.add(c["id"])
                done.add(c["id"])
                if DRY:
                    continue
                r = send_dm(ig, {"comment_id": c["id"]}, msg)
                if r.get("recipient_id"):
                    info[str(r["recipient_id"])] = {"t": nowu.isoformat(), "stage": 1, "es": es}
                    pub = "¡Revisa tus mensajes! \U0001F4E9" if es else "Check your messages! \U0001F4E9"
                    requests.post(f"{G}/{c['id']}/replies", timeout=60,
                                  data={"message": pub, "access_token": os.environ["IG_ACCESS_TOKEN"]})
                    stat(state, "info_asked")
                    AC.log(f"INFO dm sent to @{c['user']}")
                else:
                    AC.log(f"INFO dm refused: {str(r)[:200]}")
                continue
            if es:
                intro = ("¡Bienvenido a The Success Club! \U0001F451\n\n"
                         "Aquí compartimos cada día las enseñanzas de Kevin Trudeau, autor de bestsellers y una de "
                         "las voces más conocidas en manifestación, mentalidad de riqueza y poder personal. Por "
                         "décadas ha enseñado sobre éxito, abundancia y cómo liberar el potencial humano a "
                         "personas de todo el mundo.\n\n"
                         "Como regalo especial por ver nuestros videos, queremos darte acceso GRATIS a la legendaria "
                         "serie de audio y e-book de Kevin: \"Your Wish Is Your Command\" \U0001F3A7\U0001F4D6\n\n"
                         "Es la llave que falta en la Ley de la Atracción: el 'secreto' detrás de 'El Secreto'. "
                         "Kevin comparte principios de manifestación, mentalidad, energía y cómo crear la vida "
                         "que de verdad deseas.\n\n")
                msg = intro + ("¿Quieres que te enviemos la serie de audio y el e-book como regalo? "
                               "Responde SÍ \U0001F447" if ask else
                               f"\U0001F449 Recíbelo gratis aquí: {url}\n(Enlace de afiliado.)\n\n"
                               "¿Qué idea del video te llegó más?")
            else:
                intro = ("Welcome to The Success Club! \U0001F451\n\n"
                         "Every day we share the teachings of Kevin Trudeau, a bestselling author and one of the "
                         "best-known voices in manifestation, wealth mindset and personal empowerment. For "
                         "decades Kevin has taught success, abundance and unlocking human potential to people "
                         "around the world.\n\n"
                         "As a special gift for watching, we'd like to give you FREE access to Kevin's legendary "
                         "audio series and e-book: \"Your Wish Is Your Command\" \U0001F3A7\U0001F4D6\n\n"
                         "It holds the missing key to the Law of Attraction - the 'Secret' behind 'The Secret'. "
                         "Inside, Kevin shares principles on manifestation, mindset, energy and creating the "
                         "life you truly desire.\n\n")
                msg = intro + ("Would you like us to send you the audio series and e-book as a gift? "
                               "Just reply YES \U0001F447" if ask else
                               f"\U0001F449 Get it free here: {url}\n(Affiliate link.)\n\n"
                               "Which idea from the video hit you most?")
            print(f"DM ({'ask' if ask else 'link'}) to @{c['user']} for comment {c['text'][:60]!r}")
            dm_state.add(c["id"])
            done.add(c["id"])
            if DRY:
                continue
            r = send_dm(ig, {"comment_id": c["id"]}, msg)
            if r.get("message_id") or r.get("recipient_id"):
                if ask and r.get("recipient_id"):
                    pending[str(r["recipient_id"])] = {"t": dt.datetime.now(dt.timezone.utc).isoformat(),
                                                       "es": es, "url": url, "user": c["user"]}
                pub = "¡Revisa tus mensajes! \U0001F4E9" if es else "Check your messages! \U0001F4E9"
                requests.post(f"{G}/{c['id']}/replies", timeout=60,
                              data={"message": pub, "access_token": os.environ["IG_ACCESS_TOKEN"]})
                AC.log(f"dm sent to @{c['user']}")
            else:
                AC.log(f"dm refused: {str(r)[:200]}")
        state["dm"] = sorted(dm_state)[-3000:]
        state["pending"] = pending
        state["info"] = info
        state["follow"] = follow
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
