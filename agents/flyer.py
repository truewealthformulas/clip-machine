"""Saved 29 Dec 2026 (owner: "save everything"). Usage: python agents/flyer.py <photo> <out.jpg> [face_x 0-1]
Elite / opulent offer flyer (owner 28 Dec 2026: 'too chill, make it look elite').
Deep navy, metallic gold foil type, double gold frame, Didone serif, spotlight on Kevin."""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageChops

W, H = 1080, 1350
import os
A = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "factory", "assets") + "/"
MONT = A + "Montserrat.ttf"
DEEP = (5, 10, 26)
NAVY = (11, 20, 48)
CREAM = (246, 238, 220)


def mont(s, w=500):
    f = ImageFont.truetype(MONT, s)
    try:
        f.set_variation_by_axes([w])
    except Exception:
        pass
    return f


def play(s, italic=False, w=None):
    f = ImageFont.truetype(A + ("PlayfairDisplay-Italic.ttf" if italic else "PlayfairDisplay.ttf"), s)
    if w:
        try:
            f.set_variation_by_axes([w])
        except Exception:
            pass
    return f


def gold_fill(size, flip=False):
    """Metallic foil: vertical bands of light and dark gold plus fine grain."""
    stops = [(0, (252, 236, 178)), (.28, (222, 180, 84)), (.5, (150, 108, 34)),
             (.62, (204, 160, 66)), (.8, (246, 220, 140)), (1, (170, 124, 42))]
    w, h = size
    g = Image.new("RGB", (1, 256))
    for y in range(256):
        t = y / 255
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                k = (t - a) / (b - a)
                g.putpixel((0, y), tuple(int(ca[i] + (cb[i] - ca[i]) * k) for i in range(3)))
                break
    g = g.resize((w, h), Image.BICUBIC)
    # diagonal sheen
    sheen = Image.linear_gradient("L").rotate(35, expand=True).resize((w, h))
    sheen = sheen.point(lambda v: max(0, 70 - abs(v - 128)) * 2)
    g = Image.composite(Image.new("RGB", (w, h), (255, 248, 220)), g, sheen)
    return g


def gold_text(im, xy, text, font, anchor="la", shadow=True, spacing=0):
    d = ImageDraw.Draw(im)
    m = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(m)
    if spacing:
        x, y = xy
        total = sum(md.textlength(c, font=font) for c in text) + spacing * (len(text) - 1)
        if anchor[0] == "m":
            x -= total / 2
        for c in text:
            md.text((x, y), c, font=font, fill=255, anchor="l" + anchor[1])
            x += md.textlength(c, font=font) + spacing
    else:
        md.text(xy, text, font=font, fill=255, anchor=anchor)
    bb = m.getbbox()
    if not bb:
        return
    if shadow:
        sh = m.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * .75))
        sh = ImageChops.offset(sh, 0, 5)
        im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), sh)
    fill = Image.new("RGB", im.size)
    fill.paste(gold_fill((bb[2] - bb[0], bb[3] - bb[1])), bb[:2])
    im.paste(fill, (0, 0), m)
    return bb


def spaced(d, xy, text, font, fill, spacing, anchor="m"):
    x, y = xy
    total = sum(d.textlength(c, font=font) for c in text) + spacing * (len(text) - 1)
    if anchor == "m":
        x -= total / 2
    for c in text:
        d.text((x, y), c, font=font, fill=fill)
        x += d.textlength(c, font=font) + spacing
    return total


def build(photo, out, fx=0.52, kw="WISH"):
    im = Image.new("RGB", (W, H), DEEP)
    # spotlight behind Kevin
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((420, 80, 1180, 980), fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    im = Image.composite(Image.new("RGB", (W, H), (34, 52, 104)), im, glow)
    # photo, graded: a little less colour, deeper shadows, warm highlights
    p = Image.open(photo).convert("RGB")
    ph_w, ph_h = 720, 1180
    s = max(ph_w / p.width, ph_h / p.height)
    p = p.resize((int(p.width * s), int(p.height * s)), Image.LANCZOS)
    left = int((p.width - ph_w) * fx)
    p = p.crop((left, 0, left + ph_w, ph_h))
    p = ImageEnhance.Color(p).enhance(0.82)
    p = ImageEnhance.Contrast(p).enhance(1.12)
    warm = Image.new("RGB", p.size, (40, 28, 6))
    p = ImageChops.add(p, warm, 1, 0)
    import numpy as np
    xs = np.clip(np.arange(ph_w) / 420.0, 0, 1) ** 1.8
    ys = np.ones(ph_h)
    ys[-380:] = np.linspace(1, 0, 380) ** 1.3
    ys[:110] = np.linspace(0, 1, 110)
    mask = Image.fromarray((np.outer(ys, xs) * 255).astype("uint8"), "L")
    im.paste(p, (W - ph_w + 10, 40), mask)
    # vignette
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse((-260, -200, W + 260, H + 200), fill=255)
    v = ImageChops.invert(v.filter(ImageFilter.GaussianBlur(170))).point(lambda x: int(x * .85))
    im.paste(Image.new("RGB", (W, H), DEEP), (0, 0), v)
    # left text column darkening for legibility
    cx = np.clip(1 - np.arange(W) / 700.0, 0, 1) * 0.6
    cm = Image.fromarray((np.tile(cx, (H, 1)) * 255).astype("uint8"), "L")
    im.paste(Image.new("RGB", (W, H), DEEP), (0, 0), cm)

    d = ImageDraw.Draw(im)
    for box in ((0, 0, W, 28), (0, H - 28, W, H), (0, 0, 28, H), (W - 28, 0, W, H)):
        d.rectangle(box, fill=DEEP)
    # double gold frame
    fr = gold_fill((W, H))
    fm = Image.new("L", (W, H), 0)
    fd = ImageDraw.Draw(fm)
    fd.rectangle((28, 28, W - 29, H - 29), outline=255, width=3)
    fd.rectangle((40, 40, W - 41, H - 41), outline=170, width=1)
    for cx, cy in ((40, 40), (W - 41, 40), (40, H - 41), (W - 41, H - 41)):   # corner diamonds
        fd.polygon([(cx, cy - 12), (cx + 12, cy), (cx, cy + 12), (cx - 12, cy)], fill=255)
    im.paste(fr, (0, 0), fm)
    d = ImageDraw.Draw(im)

    X = 92
    # eyebrow
    f = mont(22, 600)
    t = "A COMPLIMENTARY GIFT"
    gold_text(im, (X, 108), t, f, spacing=7, shadow=False)
    d.line((X, 150, X + 70, 150), fill=(200, 160, 70), width=2)
    # headline
    gold_text(im, (X - 4, 175), "How to", play(78, italic=True))
    gold_text(im, (X - 6, 275), "MANIFEST", play(104, w=900))
    d.text((X, 430), "Your Desires", font=play(82, italic=True), fill=CREAM)
    # divider with diamond
    y = 560
    d.line((X, y, X + 190, y), fill=(200, 160, 70), width=2)
    d.polygon([(X + 205, y - 8), (X + 213, y), (X + 205, y + 8), (X + 197, y)], fill=(230, 196, 110))
    d.line((X + 220, y, X + 410, y), fill=(200, 160, 70), width=2)
    # the book
    spaced(d, (X, 600), "KEVIN TRUDEAU'S AUDIOBOOK", mont(21, 600), (205, 212, 230), 5, anchor="l")
    d.text((X, 640), "Your Wish Is", font=play(56, w=700), fill=(255, 255, 255))
    d.text((X, 704), "Your Command", font=play(56, w=700), fill=(255, 255, 255))
    # credentials
    y = 820
    for line in ("New York Times best-selling author",
                 "Founder of the Global Information Network",
                 "The missing secrets, in his own voice"):
        d.polygon([(X, y + 14), (X + 9, y + 5), (X + 18, y + 14), (X + 9, y + 23)], fill=(230, 196, 110))
        d.text((X + 36, y), line, font=mont(27, 500), fill=(232, 235, 245))
        y += 54
    # CTA: metallic gold plaque
    bx0, by0, bx1, by1 = 92, H - 300, W - 92, H - 150
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((bx0, by0 + 10, bx1, by1 + 10), radius=8, fill=200)
    im.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), sh.filter(ImageFilter.GaussianBlur(16)))
    pm = Image.new("L", (W, H), 0)
    ImageDraw.Draw(pm).rounded_rectangle((bx0, by0, bx1, by1), radius=8, fill=255)
    pl = Image.new("RGB", (W, H))
    pl.paste(gold_fill((bx1 - bx0, by1 - by0)), (bx0, by0))
    im.paste(pl, (0, 0), pm)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((bx0 + 8, by0 + 8, bx1 - 8, by1 - 8), radius=5, outline=(120, 86, 22), width=1)
    INK = (10, 16, 38)
    t1 = f"COMMENT \u201c{kw}\u201d"
    f1 = play(60, w=900)
    d.text((W / 2, by0 + 62), t1, font=f1, fill=INK, anchor="mm")
    spaced(d, (W / 2, by0 + 104), "AND RECEIVE YOUR COPY BY PRIVATE MESSAGE", mont(19, 700), INK, 4)
    # signature line
    spaced(d, (W / 2, H - 100), "@THESUCCESSCLUBCO", mont(20, 600), (200, 170, 100), 8)
    im.save(out, "JPEG", quality=94)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.52)
