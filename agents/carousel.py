#!/usr/bin/env python3
"""ORIGINAL CAROUSELS FOR INSTAGRAM (18 Nov 2026).

Account Status: "Your account and content can't be recommended to people who
don't follow you" - Contenido no original. Instagram counts every Kevin clip as
unoriginal however it is edited, and an account becomes eligible again "when
most of your recently posted reels, photos, and carousels are considered
original in a 30-day period". So for 30 days Instagram gets no Kevin reels and,
instead, 3 ORIGINAL carousels a day (the owner: "let's do 3 posts per day
original"): one lesson Kevin teaches, rewritten by Claude as our own short
framework, designed here as 8 slides. No footage, no frames of Kevin - type,
colour and our words only.

  python agents/carousel.py            # make + post one
  python agents/carousel.py --dry      # make one, save the slides to /tmp/carousel, post nothing
"""
import json
import os
import random
import re
import subprocess
import sys
import time

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import common as AC  # noqa: E402
import premium_slides  # noqa: E402  29 Dec 2026: live colour photos, charcoal and gold

A = os.path.join(ROOT, "factory", "assets")
STATE = os.path.join(ROOT, "state", "carousels.json")
MAN = os.path.join(ROOT, "state", "manifest.json")
HANDLE = os.environ.get("KT_HANDLE", "@thesuccessclubco")
W, H = 1080, 1350
G = "https://graph.facebook.com/v21.0"
THEMES = [  # background, accent, soft text
    ((11, 11, 13), (232, 190, 92), (205, 205, 205)),
    ((12, 20, 34), (232, 190, 92), (200, 208, 220)),
    ((18, 14, 10), (226, 176, 98), (214, 204, 190)),
    ((10, 24, 20), (214, 190, 120), (196, 214, 204)),
]
# 18 Dec 2026, the owner: "the carousels too have to match the offer". ONE
# offer everywhere: Kevin's audiobook Your Wish Is Your Command, free. Comment
# AUDIO -> agents/ig_replies.py DMs the link (it reads comments on every post).
CLUB = "🎧 Kevin’s audiobook “Your Wish Is Your Command” is FREE → comment AUDIO and I’ll send it to you, or tap the link in my bio ⬆️"
FB_CLUB = "🎧 Kevin’s audiobook “Your Wish Is Your Command” is FREE → link on my page ⬆️"


def font(name, size, w=None):
    f = ImageFont.truetype(os.path.join(A, name), size)
    if w:
        try:
            f.set_variation_by_axes([w])
        except Exception:
            pass
    return f


SANS = lambda s, w=700: font("Montserrat.ttf", s, w)  # noqa: E731
BLACK = lambda s: font("mont_black.ttf", s)  # noqa: E731
# 26 Dec 2026, the owner: "change the font too". Upright bold serif (the same as the
# reels' white-box titles) instead of the thin italic; Anton for the big offer words.
SER = lambda s: font("PlayfairDisplay.ttf", s, 800)  # noqa: E731


def ANTON(s):
    own = os.path.join(A, "Anton.ttf")
    if not os.path.exists(own):   # fetched once on the runner (same source as react.yml)
        try:
            import requests
            r = requests.get("https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf", timeout=30)
            if r.ok and len(r.content) > 50000:
                open(own, "wb").write(r.content)
        except Exception:
            pass
    for p in (os.path.join(A, "Anton.ttf"), "/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, s)
    return BLACK(s)


def wrap(d, text, f, width):
    out, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if line and d.textlength(t, font=f) > width:
            out.append(line)
            line = w
        else:
            line = t
    if line:
        out.append(line)
    return out


def block(d, text, f, y, fill, width=880, gap=1.3, x=100, center=False):
    for ln in wrap(d, text, f, width):
        xx = (W - d.textlength(ln, font=f)) / 2 if center else x
        d.text((xx, y), ln, font=f, fill=fill)
        y += int(f.size * gap)
    return y


def fit(d, text, mk, start, width, lines_max):
    s = start
    while s > 40:
        f = mk(s)
        if len(wrap(d, text, f, width)) <= lines_max:
            return f
        s -= 6
    return mk(40)


def canvas(theme, seed):
    bg, acc, soft = theme
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    r = random.Random(seed)
    glow = Image.new("RGB", (W, H), bg)
    gd = ImageDraw.Draw(glow)
    cx, cy = r.choice([(W * 0.85, H * 0.1), (W * 0.15, H * 0.9), (W * 0.9, H * 0.85)])
    for rad in range(700, 0, -20):
        k = (700 - rad) / 700 * 0.10
        col = tuple(int(bg[i] + (acc[i] - bg[i]) * k) for i in range(3))
        gd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col)
    im = Image.blend(im, glow.filter(ImageFilter.GaussianBlur(60)), 1.0)
    d = ImageDraw.Draw(im)
    d.rectangle((60, 60, W - 60, H - 60), outline=tuple(int(c * 0.35) for c in acc), width=2)
    return im, d


def footer(d, n, tot, theme):
    d.text((100, 1230), HANDLE, font=SANS(30, 600), fill=theme[2])
    s = f"{n}/{tot}"
    d.text((W - 100 - d.textlength(s, font=SANS(30, 600)), 1230), s, font=SANS(30, 600), fill=theme[2])


def render(c, out_dir, seed):
    theme = THEMES[seed % len(THEMES)]
    bg, acc, soft = theme
    pts = c["points"][:5]
    tot = len(pts) + 3
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    # 1 cover
    im, d = canvas(theme, seed)
    d.text((100, 300), "  ".join(c["kicker"].upper()), font=SANS(28, 700), fill=soft)
    d.line((100, 360, 300, 360), fill=acc, width=4)
    f = fit(d, c["title"], SER, 150, 880, 3)
    y = block(d, c["title"], f, 400, acc, gap=1.08, x=92)
    block(d, c["subtitle"], SANS(42, 500), y + 50, (240, 240, 240))
    d.text((W - 100 - d.textlength("Swipe  →", font=SANS(34, 700)), 1230), "Swipe  →", font=SANS(34, 700), fill=acc)
    d.text((100, 1230), HANDLE, font=SANS(30, 600), fill=soft)
    paths.append(im)
    # points
    for i, p in enumerate(pts):
        im, d = canvas(theme, seed + i + 1)
        d.text((90, 210), str(i + 1), font=SER(280), fill=acc)
        d.line((100, 600, 260, 600), fill=acc, width=4)
        fh = fit(d, p["head"], BLACK, 72, 880, 3)
        y = block(d, p["head"], fh, 650, (245, 245, 245), gap=1.18)
        block(d, p["body"], SANS(42, 500), y + 36, soft, gap=1.4)
        footer(d, i + 2, tot, theme)
        paths.append(im)
    # why
    im, d = canvas(theme, seed + 9)
    d.text((100, 280), "  ".join("WHY IT WORKS"), font=SANS(30, 700), fill=acc)
    d.line((100, 340, 260, 340), fill=acc, width=4)
    f = fit(d, c["why_head"], SER, 96, 880, 3)
    y = block(d, c["why_head"], f, 400, (245, 245, 245), gap=1.12)
    block(d, c["why_body"], SANS(42, 500), y + 46, soft, gap=1.4)
    footer(d, tot - 1, tot, theme)
    paths.append(im)
    # CTA
    im, d = canvas(theme, seed + 10)
    t = "  ".join("FREE FOR YOU")
    d.text(((W - d.textlength(t, font=SANS(30, 700))) / 2, 380), t, font=SANS(30, 700), fill=soft)
    d.line((W / 2 - 120, 440, W / 2 + 120, 440), fill=acc, width=4)
    for j, line in enumerate(["Kevin's audiobook,", "free"]):
        fl = SER(104)
        d.text(((W - d.textlength(line, font=fl)) / 2, 480 + j * 135), line, font=fl, fill=acc)
    block(d, "Your Wish Is Your Command", SANS(40, 600), 800, (240, 240, 240), center=True)
    block(d, "Comment AUDIO", BLACK(56), 930, (255, 255, 255), center=True)
    block(d, "or tap the link in my bio", SANS(34, 500), 1060, soft, center=True)
    footer(d, tot, tot, theme)
    paths.append(im)
    out = []
    for i, im in enumerate(paths):
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out


# ---------------------------------------------------------------- PHOTO CAROUSELS
# 18 Nov 2026, the owner: "photos of GIN and the events - post them in the
# carousel and talk about success, money, phrases that Kevin uses". The photos
# are the owner's own, from the Global Information Network events (agents/gin/).
# The words are Kevin's EXACT words, lifted from the transcript of one of his
# talks and checked word for word against it - nothing is put in his mouth.
GIN = os.path.join(HERE, "gin")
SERIES = os.path.join(ROOT, "factory", "kt_series.json")


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]+", " ", t.lower().replace("’", "'"))).strip()


def _srt_text(path):
    out = []
    for ln in open(path, encoding="utf-8", errors="ignore").read().splitlines():
        ln = ln.strip()
        if not ln or ln.isdigit() or "-->" in ln:
            continue
        out.append(ln)
    return " ".join(out)


def transcript(rng):
    series = json.load(open(SERIES))
    vids = sorted({v["source"][:-4] for v in series.values() if v.get("source")})
    rng.shuffle(vids)
    repo = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
    for vid in vids[:6]:
        enc, srt = f"/tmp/{vid}.srt.enc", f"/tmp/{vid}.srt"
        r = subprocess.run(["gh", "release", "download", "sources", "-R", repo, "-p", f"{vid}.srt.enc",
                            "-D", "/tmp", "--clobber"], capture_output=True)
        if r.returncode or not os.path.exists(enc):
            continue
        r = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", "env:FACTORY_KEY",
                            "-in", enc, "-out", srt], capture_output=True)
        if r.returncode:
            continue
        t = _srt_text(srt)
        if len(t) > 3000:
            return vid, t
    raise RuntimeError("no transcript could be read")


def write_photo(rng):
    sysmsg = ("You pick Kevin Trudeau's own words from a transcript of one of his talks for an Instagram "
              "carousel about success, money and mindset. Every quote must be copied EXACTLY from the "
              "transcript (you may only fix capitalisation and add end punctuation). Never pick lines that "
              "promise income, money results or health results, nothing about diseases, cures, medicine "
              "or any book about health. Return JSON only.")
    for _ in range(3):
        vid, text = transcript(rng)
        start = rng.randrange(0, max(1, len(text) - 14000))
        chunk = text[start:start + 14000]
        user = ("Transcript excerpt:\n" + chunk + "\n\n"
                "Choose 5 or 6 short, powerful, self-contained sentences he says about success, money, "
                "wealth, discipline or thinking - each 8 to 28 words, quoted exactly. Then: title (3-6 words, "
                "e.g. 'What Kevin Says About Money'), and caption: 3-4 sentences in our own words that open "
                "with a hook, say these are words Kevin Trudeau teaches, shown with moments from the Global "
                "Information Network events, end with a question to comment on, then 4 hashtags.\n"
                'Reply: {"title":"","quotes":[""],"caption":""}')
        c = AC.ask_json(sysmsg, user, max_tokens=2000)
        nt = _norm(chunk)
        good = [q.strip().strip('"“”') for q in c.get("quotes") or [] if len(_norm(q)) > 20 and _norm(q) in nt]
        AC.log(f"photo carousel: {len(good)}/{len(c.get('quotes') or [])} quotes verified in {vid}")
        if len(good) >= 4:
            c["quotes"] = good[:6]
            c["source"] = vid
            return c
    raise RuntimeError("could not find 4 exact quotes")


def pick_photos(state, n, rng, kind="gin"):
    # 26 Dec 2026: book_*.jpg = people holding / shots of "Your Wish Is Your Command"
    # (offer carousels); every other photo is an event photo (value carousels).
    allf = sorted(f for f in os.listdir(GIN) if f.endswith(".jpg")
                  and f not in ("book_01.jpg", "book_02.jpg"))   # collages crop badly full-width
    fs = [f for f in allf if f.startswith("book_") == (kind == "book")] or allf
    used = state.get("gin_used", [])
    fresh = [f for f in fs if f not in used] or fs
    rng.shuffle(fresh)
    big = [f for f in fresh if min(Image.open(os.path.join(GIN, f)).size) >= 1000]
    first = big[0] if big else fresh[0]
    rest = [f for f in fresh if f != first]
    rest += [f for f in fs if f not in rest and f != first]
    pick = [first] + rest[:n - 1]
    state["gin_used"] = (used + pick)[-30:]
    return [os.path.join(GIN, f) for f in pick]


def _cover_crop(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s) + 1, round(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, max(0, int((im.height - h) * 0.35))
    return im.crop((x, y, x + w, y + h))


def _fade(im, y0, y1, a1=255):
    sh = Image.new("L", (1, H), 0)
    for y in range(H):
        sh.putpixel((0, y), 0 if y < y0 else int(a1 * min(1.0, (y - y0) / max(1, y1 - y0))))
    blk = Image.new("RGB", (W, H), (8, 8, 10))
    return Image.composite(blk, im, sh.resize((W, H)))


RED = (200, 30, 36)


def label(d, text, x, y, fill=(235, 235, 235)):
    f = SANS(26, 600)
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + 7


PHOTO_SLIDES = int(os.environ.get("PHOTO_SLIDES", "2"))


def render_two(c, photos, out_dir):
    """20 Nov 2026, the owner: "only do 2 photos per post". Two full photos,
    one exact Kevin line on each; the second also points to the bio link."""
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for i, q in enumerate(c["quotes"][:2]):
        im = _cover_crop(Image.open(photos[i]).convert("RGB"), W, H)
        im = _fade(im, int(H * 0.30), int(H * 0.62), 242)
        d = ImageDraw.Draw(im)
        q2 = "“" + q.rstrip() + "”"
        fq = fit(d, q2, SER, 70, 860, 6)
        lines = wrap(d, q2, fq, 860)
        lh = int(fq.size * 1.26)
        y = (1130 if i else 1190) - len(lines) * lh
        label(d, "KEVIN TRUDEAU", 120, y - 62)
        d.rectangle((90, y + 8, 98, y + len(lines) * lh), fill=RED)
        for ln in lines:
            d.text((120, y), ln, font=fq, fill=(255, 255, 255))
            y += lh
        if i:
            d.text((120, y + 24), "Kevin's audiobook FREE · comment AUDIO", font=SANS(32, 700),
                   fill=(232, 190, 92))
        d.text((100, 1262), HANDLE, font=SANS(30, 600), fill=(210, 210, 210))
        t = "Swipe  →" if not i else "2/2"
        d.text((W - 100 - d.textlength(t, font=SANS(32, 700)), 1262), t, font=SANS(32, 700), fill=(255, 255, 255))
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out


def render_photo(c, photos, out_dir):
    if PHOTO_SLIDES <= 2:
        return render_two(c, photos, out_dir)
    os.makedirs(out_dir, exist_ok=True)
    quotes = c["quotes"]
    tot = len(quotes) + 2
    slides = []
    # 1 - cover: full photo, the student look
    im = _cover_crop(Image.open(photos[0]).convert("RGB"), W, H)
    im = _fade(im, int(H * 0.40), int(H * 0.78), 235)
    d = ImageDraw.Draw(im)
    title = c["title"].upper()
    f = fit(d, title, BLACK, 104, 860, 3)
    lines = wrap(d, title, f, 860)
    y = 1000 - len(lines) * int(f.size * 1.02)
    label(d, "KEVIN TRUDEAU", 120, y - 64)
    d.rectangle((90, y + 8, 98, y + len(lines) * int(f.size * 1.02) + 70), fill=RED)
    for ln in lines:
        d.text((120, y), ln, font=f, fill=(255, 255, 255))
        y += int(f.size * 1.02)
    d.text((120, y + 10), "In his own words.", font=SER(56), fill=(240, 236, 228))
    d.text((W - 100 - d.textlength("Swipe  →", font=SANS(34, 700)), 1240), "Swipe  →", font=SANS(34, 700),
           fill=(255, 255, 255))
    d.text((100, 1240), HANDLE, font=SANS(30, 600), fill=(210, 210, 210))
    slides.append(im)
    # quotes - the photo on top, his words under it
    for i, q in enumerate(quotes):
        ph = Image.open(photos[(i + 1) % len(photos)]).convert("RGB")
        top = _cover_crop(ph, W, 700)
        im = Image.new("RGB", (W, H), (8, 8, 10))
        im.paste(top, (0, 0))
        im = _fade(im, 520, 720)
        d = ImageDraw.Draw(im)
        label(d, "KEVIN TRUDEAU", 120, 690)
        q2 = "“" + q.rstrip() + "”"
        fq = fit(d, q2, SER, 66, 840, 6)
        yy = 750
        lines = wrap(d, q2, fq, 840)
        d.rectangle((90, yy + 10, 98, yy + len(lines) * int(fq.size * 1.28)), fill=RED)
        for ln in lines:
            d.text((120, yy), ln, font=fq, fill=(255, 255, 255))
            yy += int(fq.size * 1.28)
        footer(d, i + 2, tot, ((0, 0, 0), (0, 0, 0), (200, 200, 200)))
        slides.append(im)
    # last - invitation
    im = _cover_crop(Image.open(photos[-1]).convert("RGB"), W, H)
    im = _fade(im, int(H * 0.25), int(H * 0.60), 240)
    d = ImageDraw.Draw(im)
    label(d, "FREE AUDIOBOOK", 120, 820)
    d.rectangle((90, 880, 98, 1100), fill=RED)
    d.text((120, 870), "GET IT FREE", font=BLACK(92), fill=(255, 255, 255))
    d.text((120, 980), "Your Wish Is Your Command.", font=SER(62), fill=(240, 236, 228))
    d.text((120, 1070), "Comment AUDIO · link in my bio", font=SANS(44, 700), fill=(232, 190, 92))
    footer(d, tot, tot, ((0, 0, 0), (0, 0, 0), (200, 200, 200)))
    slides.append(im)
    out = []
    for i, im in enumerate(slides):
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out


# ---------------------------------------------------------------- PAIN CAROUSELS
# 9 Dec 2026, the owner: "finding pain" in people, then the last slide sells the
# book Your Wish Is Your Command. Each slide asks one honest question about a
# real struggle; the last slide names the book. No promises of money, health
# results or cures - the questions ask, the book slide only says what it is.
PAINS = [
    ("money", "Do you have money problems?"),
    ("relationships", "Are your relationships a struggle?"),
    ("more", "Do you feel there's more to life?"),
    ("health", "Do you want to take better care of your health?"),
    ("feel", "Do you want to feel better every day?"),
]
BOOK = os.environ.get("BOOK_TITLE", "Your Wish Is Your Command")


def write_pain(rng):
    sysmsg = ("You write ORIGINAL Instagram carousels for The Success Club, a self-improvement page that "
              "shares Kevin Trudeau's audiobook 'Your Wish Is Your Command', free. Warm, direct, plain words, "
              "second person. NEVER promise or imply results: no money, income, health, healing or cure "
              "claims, no 'this book will fix'. You only name the feeling honestly. Return JSON only.")
    pains = "\n".join(f"- {k}: {q}" for k, q in PAINS)
    user = ("Write a 'finding the pain' carousel. Cover: kicker (2-3 words, e.g. 'BE HONEST'), title "
            "(a short question, max 6 words, that stops the scroll), subtitle (max 7 words). Then one slide "
            "per pain below, in this order: 'q' = the question (you may reword it slightly, max 8 words) and "
            "'body' = ONE punchy line (max 8 words) that names how it feels, so the reader thinks "
            "'that's me' - no advice, no promise.\n" + pains + "\n"
            "Then caption: 3-4 sentences, opens with a question, names the feelings, says Kevin Trudeau's "
            "audiobook '" + BOOK + "' is about how he thinks about getting what you want in life (no promises), "
            "asks readers to comment which question hit home, then 4 relevant hashtags.\n"
            'Reply: {"kicker":"","title":"","subtitle":"","pains":[{"q":"","body":""}],"caption":""}')
    c = AC.ask_json(sysmsg, user, max_tokens=2000)
    if len(c.get("pains") or []) < 4:
        raise RuntimeError("pain carousel came back without enough slides")
    return c


PAIN_THEME = ((10, 20, 46), (234, 192, 96), (198, 210, 232))   # 9 Dec: owner chose navy + gold


def _navy(im, y0, y1, a1=245):
    """Fade the photo into navy from y0 down to y1 (and stay navy below)."""
    sh = Image.new("L", (1, H), 0)
    for y in range(H):
        sh.putpixel((0, y), 0 if y < y0 else int(a1 * min(1.0, (y - y0) / max(1, y1 - y0))))
    blk = Image.new("RGB", (W, H), PAIN_THEME[0])
    return Image.composite(blk, im, sh.resize((W, H)))


def _photo_bg(path, dim=0.0):
    im = _cover_crop(Image.open(path).convert("RGB"), W, H)
    if dim:
        im = Image.blend(im, Image.new("RGB", (W, H), PAIN_THEME[0]), dim)
    return im


def _foot(d, n, tot):
    acc, soft = PAIN_THEME[1], PAIN_THEME[2]
    d.text((80, 1262), HANDLE, font=SANS(28, 600), fill=soft)
    s = f"{n}/{tot}" if n < tot else ""
    if n == 1:
        s = "Swipe  →"
    if s:
        f = SANS(30, 700)
        d.text((W - 80 - d.textlength(s, font=f), 1260), s, font=f, fill=acc)


def render_pain(c, out_dir, seed, photos=None):
    """9 Dec 2026: fewer words, a photo on every slide (GIN events), navy + gold."""
    bg, acc, soft = PAIN_THEME
    pains = c["pains"][:5]
    tot = len(pains) + 2
    photos = list(photos or [])
    while len(photos) < tot:
        photos.append(photos[len(photos) % max(1, len(photos))] if photos else None)
    os.makedirs(out_dir, exist_ok=True)
    ims = []

    def base(i, y0=520, y1=900, dim=0.0):
        if photos[i]:
            im = _navy(_photo_bg(photos[i], dim), y0, y1)
        else:
            im, _ = canvas(PAIN_THEME, seed + i)
        return im, ImageDraw.Draw(im)

    # cover
    im, d = base(0, 430, 820)
    d.text((80, 760), "  ".join(c["kicker"].upper()), font=SANS(30, 800), fill=acc)
    f = fit(d, c["title"], SER, 140, 920, 3)
    y = block(d, c["title"], f, 820, (255, 255, 255), width=920, gap=1.05, x=78)
    if c.get("subtitle"):
        block(d, c["subtitle"], SANS(40, 600), y + 26, soft, width=920, x=80)
    _foot(d, 1, tot)
    ims.append(im)
    # one pain per slide: a big question, one short line
    for i, p in enumerate(pains):
        im, d = base(i + 1, 560, 900)
        fq = fit(d, p["q"], SER, 120, 920, 3)
        y = block(d, p["q"], fq, 860, acc, width=920, gap=1.06, x=78)
        if p.get("body"):
            block(d, p["body"], SANS(42, 600), y + 24, (245, 245, 245), width=920, x=80)
        _foot(d, i + 2, tot)
        ims.append(im)
    # the book: the sell
    im, d = base(tot - 1, 160, 640, dim=0.25)
    t = "  ".join("THE ANSWER STARTS HERE")
    d.text(((W - d.textlength(t, font=SANS(30, 800))) / 2, 560), t, font=SANS(30, 800), fill=soft)
    y = 620
    for line in ["Your Wish Is", "Your Command"]:
        fl = SER(124)
        d.text(((W - d.textlength(line, font=fl)) / 2, y), line, font=fl, fill=acc)
        y += 150
    block(d, "Kevin Trudeau's audiobook", SANS(40, 600), y + 10, (255, 255, 255), center=True)
    bw, bh, by = 640, 118, y + 110
    d.rounded_rectangle(((W - bw) / 2, by, (W + bw) / 2, by + bh), radius=59, fill=acc)
    bt, bf = "GET IT FREE", BLACK(52)
    d.text(((W - d.textlength(bt, font=bf)) / 2, by + 30), bt, font=bf, fill=bg)
    block(d, "Comment AUDIO or tap the link in my bio", SANS(38, 700), by + bh + 34, (255, 255, 255), center=True)
    _foot(d, tot, tot)
    ims.append(im)
    out = []
    for i, im in enumerate(ims):
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out

# 23 Dec 2026, the owner: "another set of slides promoting Your Wish Is Your Command
# for free". A carousel that is ALL about the gift. Fixed, reviewed words (no AI
# writing), a few versions that take turns. No promises: we say what the audiobook
# is ABOUT, never what it will do for you.
OFFERS = [
    {"kicker": "FREE GIFT", "title": "Why wishing alone never works", "subtitle": "Your Wish Is Your Command",
     "slides": [("Ever feel like wishing isn't enough?", "You set goals. You hope. Nothing moves."),
                ("There's a missing piece.", "Kevin calls it the 'secret' behind The Secret."),
                ("What's inside", "• How Kevin thinks about getting what you want\n• Why your thoughts and words matter\n"
                                  "• The missing key to the Law of Attraction\n• Mindset, energy and how to ask"),
                ("Listen anywhere.", "In the car, at the gym, on a walk."),
                ("It costs nothing.", "It's our gift to you for being here.")],
     "caption": "Have you ever wished for something, worked hard for it... and still felt stuck? 🤔\n\n"
                "Kevin Trudeau's audiobook \"Your Wish Is Your Command\" is about the piece he says most people "
                "miss: how your thoughts, words and energy connect to what you ask for in life.\n\n"
                "Comment WISH and I'll send it to you. 🎁\n\n"
                "#lawofattraction #mindset #manifestation #personalgrowth"},
    {"kicker": "FOR YOU", "title": "The secret behind The Secret", "subtitle": "No catch. Just listen.",
     "slides": [("Do you believe in the Law of Attraction?", "Most people try it. Few feel it work."),
                ("Kevin says something's missing.", "He spent years teaching what it is."),
                ("What you'll hear", "• The 'secret' behind The Secret\n• How to ask for what you want\n"
                                     "• Why belief and feeling matter\n• Kevin's own stories"),
                ("Hours of Kevin's teaching.", "Free. Yours to keep."),
                ("Who is it for?", "Anyone who feels there's more to life.")],
     "caption": "Most people have heard of the Law of Attraction. Few say it really worked for them. ✨\n\n"
                "In \"Your Wish Is Your Command\", Kevin Trudeau shares what he calls the missing key, the "
                "'secret' behind The Secret, in his own words.\n\n"
                "Comment WISH below and I'll send it to you. 🎧\n\n"
                "#lawofattraction #successmindset #selfimprovement #audiobook"},
    {"kicker": "SAVE THIS", "title": "What would you ask for?", "subtitle": "Kevin Trudeau's audiobook, free",
     "slides": [("What would you ask for?", "If you knew how to ask the right way."),
                ("Kevin's big idea", "Your thoughts and words are more powerful than you think."),
                ("Inside the audiobook", "• Kevin's view of how the mind works\n• Goals, desire and focus\n"
                                         "• Energy and frequency\n• The missing key to the Law of Attraction"),
                ("Put it on tonight.", "One chapter before bed."),
                ("Share it", "Send this to someone who needs it.")],
     "caption": "If you knew how to ask for what you want the right way, what would you ask for? 💭\n\n"
                "That's the question behind Kevin Trudeau's audiobook \"Your Wish Is Your Command\": his "
                "teaching on thoughts, words, focus and the Law of Attraction.\n\n"
                "Comment WISH and I'll send it to you. 🎁\n\n"
                "#manifestation #mindset #lawofattraction #motivation"},
]


def write_offer(state):
    n = sum(1 for x in state.get("posts", []) if str(x.get("file", "")).startswith("offer:"))
    o = dict(OFFERS[n % len(OFFERS)])
    o["v"] = n % len(OFFERS)
    o["caption"] = OFFER_FIRST + "\n\n" + o["caption"]
    return o


# 26 Dec 2026, copied from @kevin_trudeau_student: the offer is the FIRST caption line.
OFFER_FIRST = "Comment WISH and I\u2019ll send you Kevin\u2019s audiobook \u201cYour Wish Is Your Command\u201d \u2014 free right now 🎧👇"
NAVY = (10, 20, 46)
GOLD = (234, 192, 96)


def _wbox(d, text, f, y, maxw=900, pad=28):
    """Black serif on white boxes, one per line, centred (the reels' title look)."""
    lines = [l for part in text.split("\n") for l in wrap(d, part, f, maxw)]
    asc = f.getbbox("Hg")
    lh = int((asc[3] - asc[1]) * 1.55)
    for ln in lines:
        tw = d.textlength(ln, font=f); x = (W - tw) / 2
        d.rounded_rectangle((x - pad, y, x + tw + pad, y + lh - 14), radius=16, fill=(255, 255, 255))
        d.text((x, y + (lh - 14 - (asc[3] - asc[1])) / 2 - asc[1]), ln, font=f, fill=(0, 0, 0))
        y += lh
    return y


def _strip(d, kw="WISH"):
    """The offer on every slide: a gold strip along the bottom."""
    d.rectangle((0, H - 120, W, H), fill=GOLD)
    t = f"FREE AUDIOBOOK  \u2022  COMMENT {kw}"
    f = ANTON(48)
    d.text(((W - d.textlength(t, font=f)) / 2, H - 100), t, font=f, fill=NAVY)


def _photo_card(im, path, box):
    x0, y0, x1, y1 = box
    ph = _cover_crop(Image.open(path).convert("RGB"), x1 - x0, y1 - y0)
    m = Image.new("L", ph.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, ph.width - 1, ph.height - 1), radius=28, fill=255)
    im.paste(ph, (x0, y0), m)


def render_offer(c, out_dir, seed, photos=None, kw="WISH"):
    """26 Dec 2026 redesign, the owner: "making more as a offer, change the font".
    Navy, the reel look (short curiosity title in white boxes), a photo card, the
    free-audiobook strip on EVERY slide, and a last slide that is all offer."""
    sl = c["slides"]
    tot = len(sl) + 2
    photos = list(photos or [])
    os.makedirs(out_dir, exist_ok=True)
    ims = []

    def new():
        im = Image.new("RGB", (W, H), NAVY)
        return im, ImageDraw.Draw(im)

    def tag(d, t):
        f = SANS(28, 800); t = "  ".join(t.upper()); tw = d.textlength(t, font=f)
        d.text(((W - tw) / 2, 70), t, font=f, fill=GOLD)

    # 1. cover: tag, white-box title, photo, swipe
    im, d = new()
    tag(d, c["kicker"])
    y = _wbox(d, c["title"], SER(84), 140)
    if photos:
        _photo_card(im, photos[0], (90, y + 30, W - 90, H - 200))
    else:
        block(d, c["subtitle"], SANS(46, 700), y + 60, GOLD, center=True)
    f = SANS(30, 700); t = "Swipe  \u2192"
    d.text((W - 90 - d.textlength(t, font=f), H - 172), t, font=f, fill=(255, 255, 255))
    _strip(d, kw)
    ims.append(im)
    # 2..n: one idea per slide, short and big
    for i, (q, body) in enumerate(sl):
        im, d = new()
        tag(d, f"{i + 2} / {tot}")
        if photos and "\n" not in body and i + 1 < len(photos):
            _photo_card(im, photos[i + 1], (90, 150, W - 90, 800))
            y = 860
        else:
            y = 330 if "\n" in body else 460
        fq = fit(d, q, SER, 86, 900, 3)
        y = block(d, q, fq, y, (255, 255, 255), width=900, gap=1.12, center=True) + 30
        for line in body.split("\n"):
            y = block(d, line, SANS(48 if "\n" in body else 46, 600), y, GOLD if "\n" not in body else (225, 230, 240),
                      width=860, center="\n" not in body, x=110) + (34 if "\n" in body else 12)
        _strip(d, kw)
        ims.append(im)
    # last: the offer, nothing else
    im, d = new()
    f = ANTON(300); t = "FREE"
    d.text(((W - d.textlength(t, font=f)) / 2, 90), t, font=f, fill=GOLD)
    y = _wbox(d, "Your Wish Is\nYour Command", SER(80), 480)
    block(d, "Kevin Trudeau's audiobook", SANS(42, 600), y + 20, (255, 255, 255), center=True)
    bw, bh, by = 760, 150, y + 130
    d.rounded_rectangle(((W - bw) / 2, by, (W + bw) / 2, by + bh), radius=75, fill=(255, 255, 255))
    bt, bf = f"COMMENT \u201c{kw}\u201d", ANTON(84)
    d.text(((W - d.textlength(bt, font=bf)) / 2, by + 22), bt, font=bf, fill=NAVY)
    block(d, "and I'll send it to you", SANS(44, 700), by + bh + 36, (255, 255, 255), center=True)
    block(d, "Free right now  \u2022  or tap the link in my bio", SANS(34, 600), by + bh + 110, (190, 200, 222), center=True)
    d.text((80, H - 80), HANDLE, font=SANS(28, 600), fill=(190, 200, 222))
    ims.append(im)
    out = []
    for i, im in enumerate(ims):
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out


VALUE_END = ("🎧 Want Kevin\u2019s audiobook \u201cYour Wish Is Your Command\u201d free? "
             "Comment WISH and I\u2019ll send it to you.")


def render_value(c, out_dir, seed, photos=None):
    """26 Dec 2026, the owner: "2 types of carousel, one adding value, the other offers".
    The value one TEACHES: our own practical steps from one of Kevin's ideas, in the
    new look (navy, white-box title, bold serif). No offer bar; one soft line at the end."""
    pts = c["points"][:5]
    tot = len(pts) + 3
    photos = list(photos or [])
    os.makedirs(out_dir, exist_ok=True)
    ims = []
    soft = (190, 200, 222)

    def new():
        im = Image.new("RGB", (W, H), NAVY)
        return im, ImageDraw.Draw(im)

    def tag(d, t, y=70):
        f = SANS(28, 800); t = "  ".join(t.upper()); tw = d.textlength(t, font=f)
        d.text(((W - tw) / 2, y), t, font=f, fill=GOLD)

    def foot(d, n):
        d.text((80, H - 80), HANDLE, font=SANS(28, 600), fill=soft)
        s = "Swipe  \u2192" if n == 1 else (f"{n}/{tot}" if n < tot else "")
        if s:
            f = SANS(30, 700)
            d.text((W - 80 - d.textlength(s, font=f), H - 82), s, font=f, fill=GOLD)

    # 1. cover
    im, d = new()
    tag(d, c["kicker"])
    y = _wbox(d, c["title"], SER(84), 140)
    if photos:
        _photo_card(im, photos[0], (90, y + 30, W - 90, H - 260))
        block(d, c["subtitle"], SANS(36, 600), H - 225, (255, 255, 255), width=900, center=True)
    else:
        block(d, c["subtitle"], SANS(46, 600), y + 80, (255, 255, 255), width=900, center=True)
    foot(d, 1)
    ims.append(im)
    # 2..: one step per slide - big gold number, bold head, plain body
    for i, p in enumerate(pts):
        im, d = new()
        fn = ANTON(260)
        d.text((90, 250), str(i + 1), font=fn, fill=GOLD)
        fh = fit(d, p["head"], SER, 92, 900, 3)
        y = block(d, p["head"], fh, 660, (255, 255, 255), width=900, gap=1.12, x=90)
        block(d, p["body"], SANS(48, 500), y + 40, (225, 230, 240), width=900, gap=1.4, x=92)
        foot(d, i + 2)
        ims.append(im)
    # why it works
    im, d = new()
    tag(d, "WHY IT WORKS", 260)
    fw = fit(d, c["why_head"], SER, 88, 900, 3)
    y = block(d, c["why_head"], fw, 340, (255, 255, 255), width=900, gap=1.12, center=True)
    block(d, c["why_body"], SANS(44, 500), y + 50, (225, 230, 240), width=880, gap=1.4, center=True)
    foot(d, tot - 1)
    ims.append(im)
    # last: save + share, then one soft line about the gift
    im, d = new()
    y = _wbox(d, "Save this\nfor later", SER(96), 280)
    block(d, "Send it to someone who needs it today.", SANS(44, 600), y + 50, (255, 255, 255), width=880, center=True)
    d.line((W / 2 - 120, y + 230, W / 2 + 120, y + 230), fill=GOLD, width=4)
    block(d, "Free gift: Kevin\u2019s audiobook", SANS(40, 600), y + 280, soft, center=True)
    block(d, "Your Wish Is Your Command", SER(64), y + 345, GOLD, width=900, center=True)
    block(d, "Comment WISH and I\u2019ll send it", SANS(40, 700), y + 450, (255, 255, 255), center=True)
    foot(d, tot)
    ims.append(im)
    out = []
    for i, im in enumerate(ims):
        p = os.path.join(out_dir, f"s{i + 1}.jpg")
        im.save(p, "JPEG", quality=92)
        out.append(p)
    return out


def pick_source(state):
    man = json.load(open(MAN))
    used = {x["file"] for x in state.get("posts", [])}
    cands = [c for c in man["clips"] if c.get("posted_at") and c.get("caption") and c["file"] not in used
             and len(c.get("caption", "")) > 200]
    cands.sort(key=lambda c: c["posted_at"], reverse=True)
    if not cands:
        return None
    return random.Random(time.strftime("%Y%m%d%H")).choice(cands[:40])


def write(clip):
    cap = re.sub(r"#\w+", "", clip.get("caption", "")).replace("Ad:", "").strip()
    sysmsg = ("You write ORIGINAL Instagram carousels for The Success Club, a self-improvement page. "
              "You take one idea a teacher (Kevin Trudeau) talks about and turn it into OUR OWN short, "
              "practical framework in plain words: original structure, original examples, no quotes from "
              "him, no promises of money, health results or income. Return JSON only.")
    user = ("The idea, from a summary of one of his talks:\n" + cap[:1500] + "\n\n"
            "Write a carousel: kicker (2-4 words, e.g. 'THE PLAN OF THE DAY'), title (3-6 words, "
            "punchy), subtitle (one sentence, max 16 words), 5 points each with head (max 7 words, an "
            "action) and body (max 28 words, concrete), why_head (max 8 words), why_body (max 40 words), "
            "and caption: an original 3-5 sentence Instagram caption that opens with a hook question or "
            "statement, explains the idea in our words, credits 'an idea Kevin Trudeau teaches', ends with "
            "a question to comment on, then 4 relevant hashtags.\n"
            'Reply: {"kicker":"","title":"","subtitle":"","points":[{"head":"","body":""}],'
            '"why_head":"","why_body":"","caption":""}')
    c = AC.ask_json(sysmsg, user, max_tokens=2500)
    if len(c.get("points") or []) < 4:
        raise RuntimeError("carousel came back without enough points")
    return c


def upload(paths, slug):
    repo = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
    urls = []
    for i, p in enumerate(paths):
        name = f"carousel--{slug}--{i + 1}.jpg"
        dst = os.path.join("/tmp", name)
        subprocess.run(["cp", p, dst], check=True)
        subprocess.run(["gh", "release", "upload", "media", dst, "-R", repo, "--clobber"], check=True)
        urls.append(f"https://github.com/{repo}/releases/download/media/{name}")
    return urls


def ig_post(urls, caption):
    ig, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    kids = []
    for u in urls:
        r = requests.post(f"{G}/{ig}/media", data={"image_url": u, "is_carousel_item": "true",
                                                   "access_token": tok}, timeout=60).json()
        if not r.get("id"):
            raise RuntimeError(f"slide refused: {str(r)[:200]}")
        kids.append(r["id"])
    r = requests.post(f"{G}/{ig}/media", data={"media_type": "CAROUSEL", "children": ",".join(kids),
                                               "caption": caption[:2100], "access_token": tok},
                      timeout=60).json()
    if not r.get("id"):
        raise RuntimeError(f"carousel refused: {str(r)[:200]}")
    cid = r["id"]
    for _ in range(24):
        s = requests.get(f"{G}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=30).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"carousel error: {s}")
        time.sleep(5)
    p = requests.post(f"{G}/{ig}/media_publish", data={"creation_id": cid, "access_token": tok}, timeout=60).json()
    if not p.get("id"):
        raise RuntimeError(f"publish failed: {str(p)[:200]}")
    link = requests.get(f"{G}/{p['id']}", params={"fields": "permalink", "access_token": tok}, timeout=30).json()
    return p["id"], link.get("permalink")


def fb_post(urls, caption):
    """The same carousel on the Facebook Page as a multi-photo post (18 Nov 2026,
    the owner: "Let's improve Facebook"). Meta: Pages "receive the greatest
    distribution when they consist primarily of original content", and the
    same original content may go to every Page and profile you run."""
    page, tok = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_ACCESS_TOKEN")
    if not page or not tok:
        return None
    ids = []
    for u in urls:
        r = requests.post(f"{G}/{page}/photos", data={"url": u, "published": "false", "access_token": tok},
                          timeout=90).json()
        if not r.get("id"):
            raise RuntimeError(f"facebook photo refused: {str(r)[:200]}")
        ids.append(r["id"])
    data = {"message": caption.replace(CLUB, FB_CLUB).replace("link in my bio ⬆️", "link on my page ⬆️"),
            "access_token": tok}
    for i, pid in enumerate(ids):
        data[f"attached_media[{i}]"] = json.dumps({"media_fbid": pid})
    r = requests.post(f"{G}/{page}/feed", data=data, timeout=90).json()
    if not r.get("id"):
        raise RuntimeError(f"facebook post refused: {str(r)[:200]}")
    return r["id"]


SLOTS = [(13, 0)]   # New York. 28 Dec 2026, owner: "carousel 3 per week only, videos more"
DAYS = (0, 2, 4)    # Monday, Wednesday, Friday - midday, the weakest time for reels


def due(state):
    """18 Nov 2026: GitHub started the 13:00 carousel at 18:41 and the 19:30 one
    not at all. So the 10-minute post chain asks too: one carousel per slot
    already passed today (New York), at least 2 h apart."""
    from datetime import datetime, timezone, timedelta
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    now = datetime.now(ny)
    if now.weekday() not in DAYS:
        return False
    passed = sum(1 for h, m in SLOTS if (now.hour, now.minute) >= (h, m))
    today, last = 0, None
    for p in state.get("posts", []):
        try:
            t = datetime.strptime(p["at"], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).astimezone(ny)
        except Exception:
            continue
        today += t.date() == now.date()
        last = t if last is None or t > last else last
    if today >= passed:
        return False
    if last and now - last < timedelta(hours=2):
        return False
    return True


def main():
    dry = "--dry" in sys.argv
    state = json.load(open(STATE)) if os.path.exists(STATE) else {"posts": []}
    if "--due" in sys.argv and not due(state):
        print("carousel: nothing due")
        return 0
    # every other carousel is a PHOTO carousel (GIN events + Kevin's own words)
    photo = "--photo" in sys.argv or (os.path.isdir(GIN) and "--text" not in sys.argv
                                      and len(state.get("posts", [])) % 4 == 1)
    rng = random.Random(time.strftime("%Y%m%d%H"))
    # 23 Dec 2026: every 3rd carousel (and --offer by hand) is the free-audiobook offer
    # 26 Dec 2026 (owner: "like it"): every 2nd carousel is the offer.
    # 26 Dec, owner: "2 type of carousel one adding value the other one offers" -
    # in between comes a VALUE carousel (practical steps from one of Kevin's ideas).
    offer = "--offer" in sys.argv or ("--due" in sys.argv and len(state.get("posts", [])) % 2 == 0)
    value = not offer and "--photo" not in sys.argv and "--pain" not in sys.argv
    src = pick_source(state) if value else None
    if value and src:
        photo = False
    if offer:
        photo = False
        c = write_offer(state)
        clip = {"file": "offer:" + str(c["v"]) + time.strftime(":%Y%m%d%H")}
        slug = "offer-" + str(c["v"]) + time.strftime("-%m%d%H")
        pics = premium_slides.live_photos(len(c["slides"]) + 2, len(state.get("posts", [])))
        paths = premium_slides.render_offer(c, f"/tmp/carousel/{slug}", int(time.time()) // 3600, pics)
    elif value and src:
        c = write(src)
        clip = {"file": src["file"]}
        slug = "value-" + re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")[:34] + time.strftime("-%m%d%H")
        pics = premium_slides.live_photos(len(c["points"][:5]) + 3, len(state.get("posts", [])))
        paths = premium_slides.render_value(c, f"/tmp/carousel/{slug}", int(time.time()) // 3600, pics)
    elif photo:
        c = write_photo(rng)
        clip = {"file": "photo:" + c["source"] + time.strftime(":%Y%m%d%H")}
        slug = "gin-" + re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")[:34] + time.strftime("-%m%d%H")
        n = 2 if PHOTO_SLIDES <= 2 else len(c["quotes"]) + 2
        paths = render_photo(c, pick_photos(state, n, rng), f"/tmp/carousel/{slug}")
    else:
        c = write_pain(rng)   # 9 Dec 2026: text carousels are "finding pain" + the book
        clip = {"file": "pain:" + time.strftime("%Y%m%d%H")}
        slug = "pain-" + re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")[:34] + time.strftime("-%m%d%H")
        pics = pick_photos(state, len(c["pains"][:5]) + 2, rng) if os.path.isdir(GIN) else None
        paths = render_pain(c, f"/tmp/carousel/{slug}", int(time.time()) // 3600, pics)
    if offer:
        caption = c["caption"].strip() + "\n\n(Affiliate link.) #ad"
    elif value and src:
        caption = c["caption"].strip() + "\n\n" + VALUE_END
    elif photo:
        caption = c["caption"].strip() + "\n\n" + CLUB
    else:   # a sales post: say so (#ad), link in bio
        caption = (c["caption"].strip() + "\n\n" + CLUB + "\n\n#ad")
    try:  # 20 Nov 2026: one line from the audiobook too
        sys.path.insert(0, os.path.join(ROOT, "engine"))
        from poster import with_book
        caption = with_book(caption, c["title"])
    except Exception as e:
        AC.log(f"carousel: no book line ({e})")
    AC.log(f"carousel: '{c['title']}' from {clip['file']} ({len(paths)} slides)")
    if dry:
        print(json.dumps(c, indent=1, ensure_ascii=False))
        print(caption)
        if photo:  # look at it without posting
            print("\n".join(upload(paths, "dry-" + slug)))
        return 0
    urls = upload(paths, slug)
    time.sleep(5)
    mid, link = None, None
    try:
        mid, link = ig_post(urls, caption)
    except Exception as e:
        AC.log(f"carousel: Instagram failed: {e}")
    fid = None
    try:
        fid = fb_post(urls, caption)
    except Exception as e:
        AC.log(f"carousel: Facebook failed: {e}")
    if not mid and not fid:
        raise RuntimeError("carousel posted nowhere")
    state["posts"].append({"file": clip["file"], "title": c["title"], "at": time.strftime("%Y-%m-%dT%H:%M"),
                           "id": mid, "link": link, "fb": fid})
    json.dump(state, open(STATE, "w"), indent=1, ensure_ascii=False)
    AC.log(f"carousel posted: {link}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
