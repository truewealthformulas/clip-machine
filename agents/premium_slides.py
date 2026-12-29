"""PREMIUM CAROUSELS (owner yes, 29 Dec 2026): the reel covers' look on every slide.
Charcoal, black-and-white photos, thin gold rule, heavy white Montserrat, gold
Playfair italic. Same words and same slide order as before - only the look changed."""
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
import numpy as np

W, H = 1080, 1350
A = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "factory", "assets")
CHAR, GOLD, SOFT, WHITE = (14, 14, 16), (212, 175, 92), (176, 176, 180), (255, 255, 255)
X, TW = 126, 860
HANDLE = os.environ.get("KT_HANDLE", "@thesuccessclubco")


def F(name, s, w=None):
    f = ImageFont.truetype(os.path.join(A, name), s)
    if w:
        f.set_variation_by_axes([w])
    return f


def mont(s, w=500):
    return F("Montserrat.ttf", s, w)


def ital(s):
    return F("PlayfairDisplay-Italic.ttf", s)


def wrap(d, t, f, w):
    out, cur = [], ""
    for x in t.split():
        if cur and d.textlength(cur + " " + x, font=f) > w:
            out.append(cur); cur = x
        else:
            cur = (cur + " " + x).strip()
    return out + ([cur] if cur else [])


def fit(d, t, mk, size, w, n):
    while size > 40 and (len(wrap(d, t, mk(size), w)) > n
                         or max(d.textlength(x, font=mk(size)) for x in t.split()) > w):
        size -= 4
    return mk(size)


COLOR = os.environ.get("CAROUSEL_COLOR", "1") == "1"   # owner 29 Dec: "live colors"


def bg(photo=None, y0=430, y1=860, dim=1.0, ph=900):
    """Charcoal slide with a live photo in the top `ph` rows, fading out by y1."""
    im = Image.new("RGB", (W, H), CHAR)
    if photo:
        p = Image.open(photo).convert("RGB")
        p = ImageEnhance.Color(p).enhance(1.08 if COLOR else 0)
        s = max(W / p.width, ph / p.height)
        p = p.resize((int(p.width * s) + 1, int(p.height * s) + 1), Image.LANCZOS)
        fx = FOCUS.get(os.path.basename(photo), .5)
        l = int(min(max(p.width * fx - W / 2, 0), p.width - W))
        t = int((p.height - ph) * .2)
        p = ImageEnhance.Contrast(p.crop((l, t, l + W, t + ph))).enhance(1.1)
        a = np.zeros((H, W, 3), np.float32)
        a[:ph] = np.asarray(p) * .92 * dim
        m = np.ones(H, np.float32)
        m[y0:y1] = (1 - np.linspace(0, 1, y1 - y0)) ** 1.3
        m[y1:] = 0
        yy, xx = np.mgrid[0:H, 0:W]
        v = np.clip(1.08 - .4 * (((xx - W / 2) / (W * .7)) ** 2 + ((yy - ph * .46) / (H * .6)) ** 2), .3, 1)
        m = (m[:, None] * v)[..., None]
        a = a * m + np.array(CHAR, np.float32) * (1 - m)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    n = np.random.default_rng(7).normal(0, 2.4, (H, W))[..., None]
    return Image.fromarray(np.clip(np.asarray(im) + n, 0, 255).astype(np.uint8))


# where the person stands in the photo (0 left - 1 right), so the crop keeps them
FOCUS = {"gin_43.jpg": .66, "gin_10.jpg": .52, "gin_45.jpg": .53, "gin_53.jpg": .55, "gin_42.jpg": .57,
         "gin_49.jpg": .54, "gin_04.jpg": .66, "gin_46.jpg": .55, "gin_34.jpg": .76, "gin_30.jpg": .5,
         "gin_48.jpg": .52, "gin_35.jpg": .45, "gin_11.jpg": .5, "gin_44.jpg": .5, "gin_37.jpg": .6,
         "gin_47.jpg": .5}
KEVIN = ["gin_43.jpg", "gin_10.jpg", "gin_45.jpg", "gin_53.jpg", "gin_42.jpg", "gin_49.jpg"]     # Kevin, large
LIVE = ["gin_35.jpg", "gin_04.jpg", "gin_48.jpg", "gin_46.jpg", "gin_11.jpg", "gin_34.jpg",
        "gin_44.jpg", "gin_37.jpg", "gin_47.jpg", "gin_30.jpg"]                                   # the room


def live_photos(n, turn=0):
    """n different photos: Kevin opens, Kevin closes, room and Kevin alternate between.
    `turn` (how many carousels so far) rotates them so two in a row never match."""
    g = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gin")
    k = [KEVIN[(turn + i) % len(KEVIN)] for i in range(len(KEVIN))]
    r = [LIVE[(turn * 3 + i) % len(LIVE)] for i in range(len(LIVE))]
    first, last = k.pop(0), k.pop(0)
    mid = [x for pair in zip(r, k) for x in pair] + r[len(k):]
    return [os.path.join(g, f) for f in [first] + mid[:n - 2] + [last]]


def spaced(d, t, x, y, f, fill, gap=7):
    for ch in t.upper():
        d.text((x, y), ch, font=f, fill=fill); x += d.textlength(ch, font=f) + gap


def lines(d, t, f, y, fill, gap=1.1, w=TW):
    for l in wrap(d, t, f, w):
        d.text((X, y), l, font=f, fill=fill); y += int(f.size * gap)
    return y


def block(d, bottom, label, head, sub, size=92, nmax=3, subsize=50):
    """Label, heavy title, gold italic, gold rule - ending at row `bottom`."""
    fh = fit(d, head.upper(), lambda s: mont(s, 850), size, TW, nmax)
    fs = ital(subsize)
    n1, n2 = len(wrap(d, head.upper(), fh, TW)), len(wrap(d, sub, fs, TW)) if sub else 0
    h = int(n1 * fh.size * 1.08) + (18 + int(n2 * fs.size * 1.28) if n2 else 0)
    y = bottom - h
    if label:
        spaced(d, label, X + 2, y - 52, mont(24, 600), (208, 208, 208))
    e = lines(d, head.upper(), fh, y, WHITE, 1.08)
    if sub:
        e = lines(d, sub, fs, e + 14, GOLD, 1.28)
    d.rectangle((92, y + 8, 97, e - 2), fill=GOLD)
    return y


def foot(d, n, tot, offer=None):
    y = H - 92
    f = mont(26, 600)
    if offer:
        d.line((92, y - 28, W - 92, y - 28), fill=(70, 62, 42), width=2)
        d.text((92, y), f"Free audiobook  \u2022  Comment {offer}", font=mont(28, 700), fill=GOLD)
    else:
        d.text((92, y), HANDLE, font=f, fill=SOFT)
    s = "Swipe  \u2192" if n == 1 else f"{n} / {tot}"
    d.text((W - 92 - d.textlength(s, font=f), y), s, font=f, fill=WHITE if n == 1 else SOFT)


def save(ims, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for i, im in enumerate(ims):
        out.append(os.path.join(out_dir, f"s{i + 1}.jpg"))
        im.save(out[-1], "JPEG", quality=93)
    return out


def gift(n, tot, kw, photo=None):
    im = bg(photo, 330, 690, ph=720); d = ImageDraw.Draw(im)
    block(d, 960, "Our gift to you", "Your Wish Is Your Command", "Kevin Trudeau\u2019s audiobook, free", 84, 2, 54)
    d.rounded_rectangle((92, 1010, W - 92, 1140), radius=10, fill=GOLD)
    d.text((W / 2, 1075), f"COMMENT \u201c{kw}\u201d", font=mont(60, 850), fill=CHAR, anchor="mm")
    d.text((W / 2, 1182), "and I\u2019ll send it to you by private message", font=mont(31, 500), fill=(225, 225, 228), anchor="mm")
    d.text((92, H - 92), HANDLE, font=mont(26, 600), fill=SOFT)
    return im


def render_offer(c, out_dir, seed=0, photos=None, kw="WISH"):
    sl, photos, ims = c["slides"], list(photos or []), []
    tot = len(sl) + 2
    im = bg(photos[0] if photos else None); d = ImageDraw.Draw(im)
    block(d, 1165, c["kicker"], c["title"], c["subtitle"], 100)
    foot(d, 1, tot, kw); ims.append(im)
    for i, (q, body) in enumerate(sl):
        if "\n" in body:
            im = bg(photos[i + 1] if i + 1 < len(photos) else None, 250, 640, ph=680); d = ImageDraw.Draw(im)
            y = lines(d, q.upper(), fit(d, q.upper(), lambda s: mont(s, 850), 84, TW, 2), 590, WHITE, 1.08)
            d.rectangle((92, 598, 97, y - 8), fill=GOLD)
            y += 44
            for b in body.split("\n"):
                b = b.lstrip("\u2022 ").strip()
                d.rectangle((X, y + 26, X + 26, y + 29), fill=GOLD)
                for l in wrap(d, b, mont(42, 500), TW - 60):
                    d.text((X + 54, y), l, font=mont(42, 500), fill=(232, 232, 235)); y += 54
                y += 22
        else:
            ph = photos[i + 1] if i + 1 < len(photos) else None
            im = bg(ph); d = ImageDraw.Draw(im)
            block(d, 1165 if ph else 860, None, q, body, 88)
        foot(d, i + 2, tot, kw); ims.append(im)
    ims.append(gift(tot, tot, kw, photos[tot - 1] if len(photos) >= tot else None))
    return save(ims, out_dir)


def render_value(c, out_dir, seed=0, photos=None, kw="WISH"):
    pts, photos, ims = c["points"][:5], list(photos or []), []
    tot = len(pts) + 3
    im = bg(photos[0] if photos else None); d = ImageDraw.Draw(im)
    block(d, 1165, c["kicker"], c["title"], c["subtitle"], 104, 3, 44)
    foot(d, 1, tot); ims.append(im)
    for i, p in enumerate(pts):
        im = bg(photos[i + 1] if i + 1 < len(photos) else None, 300, 690, ph=720); d = ImageDraw.Draw(im)
        d.text((X - 6, 505), f"{i + 1}", font=F("PlayfairDisplay-Italic.ttf", 170), fill=GOLD)
        y = lines(d, p["head"].upper(), fit(d, p["head"].upper(), lambda s: mont(s, 850), 74, TW, 2), 740, WHITE, 1.1)
        d.rectangle((92, 748, 97, y - 8), fill=GOLD)
        lines(d, p["body"], mont(41, 450), y + 30, (226, 226, 230), 1.4)
        foot(d, i + 2, tot); ims.append(im)
    im = bg(photos[tot - 2] if len(photos) >= tot else None, 300, 650, ph=680); d = ImageDraw.Draw(im)
    spaced(d, "Why it works", X + 2, 600, mont(24, 600), (208, 208, 208))
    y = lines(d, c["why_head"].upper(), fit(d, c["why_head"].upper(), lambda s: mont(s, 850), 74, TW, 2), 652, WHITE, 1.1)
    d.rectangle((92, 660, 97, y - 8), fill=GOLD)
    lines(d, c["why_body"], mont(40, 450), y + 30, (226, 226, 230), 1.4)
    foot(d, tot - 1, tot); ims.append(im)
    ims.append(gift(tot, tot, kw, photos[tot - 1] if len(photos) >= tot else None))
    return save(ims, out_dir)


def flyer(photo, out, kw="WISH", fx=.5):
    """The offer flyer in the same look: B&W Kevin, gold rule, gold button."""
    p = ImageEnhance.Color(Image.open(photo).convert("RGB")).enhance(1.08 if COLOR else 0)
    s = 860 / p.height
    p = p.resize((int(p.width * s), 860), Image.LANCZOS)
    l = int(min(max(p.width * fx - W / 2, 0), p.width - W))
    p = ImageEnhance.Contrast(p.crop((l, 0, l + W, 860))).enhance(1.14)
    m = np.ones(860, np.float32); m[430:] = (1 - np.linspace(0, 1, 430)) ** 1.25
    xx = np.arange(W)
    v = np.clip(1.08 - .5 * ((xx - W / 2) / (W * .62)) ** 2, .3, 1)
    a = np.zeros((H, W, 3), np.float32) + CHAR[0]
    k = (m[:, None] * v)[..., None]
    a[:860] = np.asarray(p) * .95 * k + CHAR[0] * (1 - k)
    a += np.random.default_rng(7).normal(0, 2.4, (H, W))[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle((30, 30, W - 31, H - 31), outline=GOLD, width=2)
    block(d, 1000, "Kevin Trudeau\u2019s audiobook, free", "How to manifest your desires", "Your Wish Is Your Command", 92, 2, 58)
    d.rounded_rectangle((92, 1064, W - 92, 1194), radius=10, fill=GOLD)
    d.text((W / 2, 1129), f"COMMENT \u201c{kw}\u201d", font=mont(60, 850), fill=CHAR, anchor="mm")
    d.text((W / 2, 1234), "and I\u2019ll send it to you by private message", font=mont(30, 500), fill=(225, 225, 228), anchor="mm")
    d.text((W / 2, 1284), HANDLE, font=mont(24, 600), fill=SOFT, anchor="mm")
    im.save(out, "JPEG", quality=94)
