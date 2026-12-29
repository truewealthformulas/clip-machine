"""Saved 29 Dec 2026, prototype - not wired into posting yet.
One premium cover look for every reel (owner 29 Dec 2026: 'a really good
profile... the same portadas... black and white and gray, premium').
Black-and-white Kevin, soft charcoal fade, small spaced 'KEVIN TRUDEAU', a thin
gold rule as our signature, a heavy white title and an italic serif line."""
import os
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIRS = [os.path.join(HERE, "assets"), "/tmp/v26/factory/assets",
             "/usr/share/fonts/truetype/google-fonts/ofl/montserrat"]
GOLD = (212, 175, 92)
CHAR = (14, 14, 16)


def font(name, size, wght=None):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            f = ImageFont.truetype(p, size)
            if wght:
                try:
                    f.set_variation_by_axes([wght])
                except Exception:
                    pass
            return f
    raise FileNotFoundError(name)


def frame(path, t):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                          "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3) if len(raw) == W * H * 3 else None


def best_face(path, score):
    """Sharpest, eyes-open, facing-camera frame after the hook title is gone."""
    best = None
    for t in np.arange(4.2, 24.0, 0.5):
        a = frame(path, float(t))
        if a is None:
            continue
        top = a[:1120]                          # above Kevin's spoken-word captions
        try:
            s, cy = score(top)
        except Exception:
            s, cy = 0.0, None
        if best is None or s > best[0]:
            best = (s, top, cy)
    return best


def build(photo_rgb, cy, bold, italic, out):
    # Kevin: rows above the captions, enlarged to fill the top of the cover
    src = Image.fromarray(photo_rgb)
    sc = 1300 / src.height
    src = src.resize((int(src.width * sc), 1300), Image.LANCZOS)
    x0 = (src.width - W) // 2 if cy is None else int(min(max(cy * sc - W / 2, 0), src.width - W))
    src = src.crop((x0, 0, x0 + W, 1300))
    g = src.convert("L")
    g = ImageEnhance.Contrast(g).enhance(1.22)
    g = ImageEnhance.Brightness(g).enhance(0.96)
    img = Image.merge("RGB", (g, g, g))
    canvas = Image.new("RGB", (W, H), CHAR)
    canvas.paste(img, (0, 200))
    canvas.paste(img.crop((0, 0, W, 1)).resize((W, 200)), (0, 0))
    # long soft fade into charcoal under the face, plus a light vignette
    arr = np.asarray(canvas).astype(np.float32)
    ys = np.ones(H, np.float32)
    a0, a1 = 1040, 1500
    ys[a0:a1] = (1 - np.linspace(0, 1, a1 - a0)) ** 1.5
    ys[a1:] = 0
    m = ys[:, None]
    yy, xx = np.mgrid[0:H, 0:W]
    vig = 1 - 0.35 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - 700) / (H * 0.7)) ** 2)
    m = m * np.clip(vig, 0.55, 1)[:, :]
    arr = arr * m[..., None] + np.array(CHAR, np.float32) * (1 - m[..., None])
    # fine film grain: keeps it photographic, not flat
    arr += np.random.default_rng(7).normal(0, 3.2, arr.shape[:2])[..., None]
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(canvas)
    X = 96
    # title block (inside Instagram's grid crop: rows 240-1680; the grid's view
    # counter sits in the bottom-left corner, so the block ends above ~1560)
    big = font("Montserrat.ttf", 96, 850)
    ws = bold.upper().split()
    if len(ws) >= 2:
        best = min(range(1, len(ws)), key=lambda k: max(d.textlength(" ".join(ws[:k]), font=big),
                                                        d.textlength(" ".join(ws[k:]), font=big)))
        bold = " ".join(ws[:best]) + "\n" + " ".join(ws[best:])
    lines, cur = [], ""
    lines = bold.upper().split("\n") if "\n" in bold else [bold.upper()]
    while max(d.textlength(l, font=big) for l in lines) > W - X - 90:
        big = font("Montserrat.ttf", big.size - 4, 850)
    it = font("PlayfairDisplay-Italic.ttf", 58)
    lh = 102
    y = 1555 - (34 + 28 + lh * 2 + 18 + 70)
    # eyebrow
    lab = font("Montserrat.ttf", 25, 600)
    x = X + 30
    for ch in "KEVIN TRUDEAU":
        d.text((x, y), ch, font=lab, fill=(205, 205, 205))
        x += d.textlength(ch, font=lab) + 6
    y += 34 + 28
    top = y
    for l in lines:
        d.text((X + 30, y), l, font=big, fill=(255, 255, 255))
        y += lh
    y += 18
    d.text((X + 32, y), italic, font=it, fill=GOLD)
    y += 70
    d.rectangle((X, top + 6, X + 5, y - 8), fill=GOLD)     # the gold rule
    canvas.save(out, quality=92)


if __name__ == "__main__":
    sys.path.insert(0, "/tmp/v26/factory")
