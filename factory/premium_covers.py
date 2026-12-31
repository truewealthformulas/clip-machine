#!/usr/bin/env python3
"""PREMIUM COVERS, live step (owner yes, 29 Dec 2026): one look for every reel.
Kevin in live colours, charcoal fade, small spaced KEVIN TRUDEAU, thin gold rule,
heavy white title (2 lines) and a gold italic line. Look first saved in grid_cover.py.

  python -P factory/premium_covers.py preview <n>   make covers in /tmp/prem, change nothing
  python -P factory/premium_covers.py apply <n>     upload the covers
  python -P factory/premium_covers.py save          point the queued clips at them

- Frame: from the clean full-screen cut (<asset>__tt.mp4), rows above the spoken
  captions, eyes open, facing camera, face not too big; the face must be KEVIN
  (SFace, same threshold as kevin_face.py). No good frame -> the old cover stays.
- Words: written by Claude from the clip's caption only; checked by rules; if they
  fail twice the old cover stays. No health, money or income promises.
- New asset name (__coverP<V>.jpg) because re-uploading over a name can serve the old file.
"""
import json, os, re, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.append(HERE); sys.path.append(os.path.join(ROOT, "agents"))
V = 3      # 3: the saved frame IS the checked frame. 2: Claude picks; Kevin on stage when none is good
W, H = 1080, 1920
ROWS = 1110                       # spoken captions start under this row
GOLD, CHAR = (212, 175, 92), (14, 14, 16)
MAN = os.path.join(ROOT, "state", "manifest.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
OUT = "/tmp/prem"
BAD = re.compile(r"\$|\d+ ?%|\b(guarantee\w*|cures?|cured|heal\w*|diseases?|cancer|income|get rich|earn\w*|"
                 r"make money|millionaire in|free|click|link)\b", re.I)


def font(name, size, wght=None):
    f = ImageFont.truetype(os.path.join(HERE, "assets", name), size)
    if wght:
        f.set_variation_by_axes([wght])
    return f


# ---------------------------------------------------------------- the frame
def frames(path, start=3.6, step=0.4, end=60):
    """(t, BGR 1080x1920) - one ffmpeg pass."""
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-i", path, "-t", str(end - start),
                          "-vf", f"fps={1/step},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE)
    n, i = W * H * 3, 0
    while True:
        raw = p.stdout.read(n)
        if len(raw) < n:
            break
        yield start + i * step, np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        i += 1
    p.wait()


def eye_open(cv2, gray, x, y, r):
    """How much dark/bright structure sits vertically around the eye point:
    an open eye has iris + white, a closed lid is flat skin with one line."""
    p = gray[max(0, int(y - r * .55)):int(y + r * .55), max(0, int(x - r)):int(x + r)]
    if p.size < 50:
        return 0.0
    p = cv2.resize(p, (48, 26)).astype(np.float32)
    p = (p - p.mean()) / (p.std() + 12)
    mid = p[7:19, 10:38]
    dark = (mid < -0.9).astype(np.float32)
    # iris: a dark blob several rows tall in the same columns
    return float(np.sort(dark.sum(0))[-8:].mean() / 12)


def best_frame(path, kevin):
    """kevin(img540, face) -> similarity. Returns (score, t, BGR, face box) or None."""
    import cv2
    det = cv2.FaceDetectorYN.create(os.path.join(HERE, "assets", "yunet.onnx"), "", (540, 960), 0.8)
    cands = []
    for t, a in frames(path):
        small = cv2.resize(a, (540, 960), interpolation=cv2.INTER_AREA)
        _, fs = det.detect(small)
        if fs is None:
            continue
        f = max(fs, key=lambda r: r[2] * r[3])
        x, y, w, h = [float(v) * 2 for v in f[:4]]
        if y < 20 or y + h > ROWS + 40 or w < 170 or x < 0 or x + w > W:
            continue
        re_, le, nose, mr, ml = [(float(f[4 + 2 * k]) * 2, float(f[5 + 2 * k]) * 2) for k in range(5)]
        ed = abs(le[0] - re_[0]) or 1
        yaw = abs((nose[0] - re_[0]) - (le[0] - nose[0])) / ed       # 0 = facing us
        mid_e, mid_m = (re_[1] + le[1]) / 2, (mr[1] + ml[1]) / 2
        pitch = (nose[1] - mid_e) / max(mid_m - mid_e, 1)            # ~0.55 level, higher = looking down
        g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
        op = min(eye_open(cv2, g, *re_, ed * .30), eye_open(cv2, g, *le, ed * .30))
        face = g[int(y):int(y + h), int(x):int(x + w)]
        sharp = min(cv2.Laplacian(cv2.resize(face, (200, 260)), cv2.CV_64F).var() / 400, 1)
        size = h / 440.0                                             # wanted face height in the frame
        s = (4.2 * op + 1.1 * sharp - 1.3 * yaw - 2.0 * abs(pitch - .56)
             - 2.2 * max(0, size - 1.15) - .6 * max(0, .75 - size))
        cands.append((s, t, (x, y, w, h), f, small,
                      cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 96])[1]))
    cands.sort(key=lambda c: -c[0])
    top = []
    for c in cands[:60]:                     # different moments, all of them Kevin
        if all(abs(c[1] - x[1]) >= .8 for x in top) and kevin(c[4], c[3]) >= 0.40:
            top.append(c)
        if len(top) == 9:
            break
    if not top:
        return None
    k = judge(top)
    if k is None:
        return None
    # The very frame that was checked. Seeking to its time again gave a frame up to
    # 0.2 s away - a blink or a blur (29 Dec 2026).
    s, t, box, _, _, enc = top[k]
    return s, t, cv2.imdecode(enc, cv2.IMREAD_COLOR)[:, :, ::-1].copy(), box


def judge(top):
    """Claude looks at the candidate frames, numbered on one sheet, and picks the most
    flattering one - or none. No answer -> none (then a stage photo is used)."""
    import base64
    import io
    import anthropic
    import common as AC
    sheet = Image.new("RGB", (3 * 330, -(-len(top) // 3) * 370), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    for i, (_, _, _, _, small, _) in enumerate(top):
        im = Image.fromarray(small[:600, :, ::-1].copy()).resize((324, 360), Image.LANCZOS)
        x, y = i % 3 * 330, i // 3 * 370
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + 46, y + 46), fill=(255, 220, 0))
        d.text((x + 12, y + 4), str(i + 1), fill=(0, 0, 0), font=font("Montserrat.ttf", 32, 800))
    b = io.BytesIO(); sheet.save(b, "JPEG", quality=90)
    try:
        r = anthropic.Anthropic().messages.create(
            model=AC.MODEL, max_tokens=8000, messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(b.getvalue()).decode()}},
                {"type": "text", "text": (
                    "Numbered video frames of one speaker. Pick the frame for a premium magazine cover. It MUST "
                    "have: both eyes clearly open, looking at or near the camera, face sharp, nothing covering "
                    "the face, mouth closed, smiling or only slightly open (never shouting or twisted). Prefer "
                    "the head fully in frame with some shoulders. If no frame meets all of that, answer 0. "
                    "Reply with ONLY the number.")}]}])
        t = "".join(getattr(x, "text", "") for x in r.content)
        n = int(re.search(r"\d+", t).group())
        print(f"    frames checked by eye: {len(top)}, picked {n}")
        return n - 1 if 1 <= n <= len(top) else None
    except Exception as e:
        print(f"    frame check failed ({type(e).__name__}: {str(e)[:150]})")
        return None


STAGE = ["gin_43.jpg", "gin_45.jpg", "gin_53.jpg", "gin_10.jpg", "gin_49.jpg"]


def stage(n):
    """Kevin on stage (our GIN photos) for a clip with no good frame: same shape as best_frame."""
    import cv2
    im = Image.open(os.path.join(ROOT, "agents", "gin", STAGE[n % len(STAGE)])).convert("RGB")
    det = cv2.FaceDetectorYN.create(os.path.join(HERE, "assets", "yunet.onnx"), "", im.size, 0.7)
    _, fs = det.detect(np.asarray(im)[:, :, ::-1].copy())
    if fs is None:
        return None
    x, y, w, h = [float(v) for v in max(fs, key=lambda r: r[2] * r[3])[:4]]
    s = max(ROWS / im.height, W / im.width, min(300 / h, 2.0))
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y, w, h = x * s, y * s, w * s, h * s
    l = int(min(max(x + w / 2 - W / 2, 0), im.width - W))
    t = int(min(max(y - 170, 0), im.height - ROWS))
    full = np.zeros((H, W, 3), np.uint8)
    full[:ROWS] = np.asarray(im.crop((l, t, l + W, t + ROWS)))
    return 0.0, -1.0, full, (x - l, y - t, w, h), True


# ---------------------------------------------------------------- the picture
def split2(d, text, f):
    ws = text.upper().split()
    if len(ws) < 2:
        return [" ".join(ws)]
    k = min(range(1, len(ws)), key=lambda k: max(d.textlength(" ".join(ws[:k]), font=f),
                                                 d.textlength(" ".join(ws[k:]), font=f)))
    return [" ".join(ws[:k]), " ".join(ws[k:])]


def build(rgb, box, bold, italic, out, wide=False):
    x, y, w, h = box
    # Same face size and place on every cover, as far as the frame allows.
    s = 1330 / ROWS if wide else min(max(470 / h, 1330 / ROWS), 1.75)
    src = Image.fromarray(rgb[:ROWS]).resize((int(W * s), int(ROWS * s)), Image.LANCZOS)
    left = int(min(max((x + w / 2) * s - W / 2, 0), src.width - W))
    top = int(min(max((y + h / 2) * s - (560 if wide else 760), -230), max(src.height - 1330, 0)))
    g = src.crop((left, max(top, 0), left + W, min(top + 1500, src.height)))
    if top < 0:        # keep the hair inside the grid's view: slide the photo down, soft wall above it
        b = np.asarray(g)
        wall = np.repeat(np.asarray(Image.fromarray(b[:6]).resize((9, 1)).resize((W, 1), Image.BICUBIC)), -top, 0)
        k = np.linspace(.25, 1, -top)[:, None, None]
        g = Image.fromarray(np.vstack([(wall * k).astype(np.uint8), b]))
    # Live colours (owner 29 Dec: "much better on color"). Bright and dark studios are
    # evened out on brightness only, gently, so skin keeps its real colour.
    a = np.asarray(g).astype(np.float32)
    lum = a @ np.array([.299, .587, .114], np.float32)
    fy, fx = int(y * s - top), int(x * s - left)
    face = lum[max(fy, 0):fy + int(h * s), max(fx, 0):fx + int(w * s)]
    k = float(np.clip(142 / max(np.median(face), 1), .82, 1.55))
    new = lum * k
    new = np.where(new > 205, 205 + (new - 205) * .4, new)
    a = a * (new / np.maximum(lum, 1))[..., None]
    g = ImageEnhance.Contrast(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))).enhance(1.06)
    g = ImageEnhance.Color(g).enhance(.8)       # calmer reds: studio lights push the skin too pink
    ph = np.zeros((H, W, 3), np.float32) + CHAR[0]
    ph[:g.height] = np.asarray(g)
    ys = np.ones(H, np.float32)
    end = min(g.height, 1480)
    a0 = max(end - 440, 900)
    ys[a0:end] = (1 - np.linspace(0, 1, end - a0)) ** 1.4
    ys[end:] = 0
    yy, xx = np.mgrid[0:H, 0:W]
    vig = np.clip(1.06 - .55 * (((xx - W / 2) / (W * .72)) ** 2 + ((yy - 690) / (H * .52)) ** 2), .22, 1)
    m = (ys[:, None] * vig)[..., None]
    arr = ph * m + np.array(CHAR, np.float32) * (1 - m)
    arr = arr + np.random.default_rng(7).normal(0, 3, (H, W))[..., None]
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    X, size = 96, 104
    while True:
        f = font("Montserrat.ttf", size, 850)
        lines = split2(d, bold, f)
        if max(d.textlength(l, font=f) for l in lines) <= W - X - 30 - 80 or size < 60:
            break
        size -= 4
    isz = 58
    while d.textlength(italic, font=font("PlayfairDisplay-Italic.ttf", isz)) > W - X - 30 - 80 and isz > 38:
        isz -= 2
    it, lab = font("PlayfairDisplay-Italic.ttf", isz), font("Montserrat.ttf", 26, 600)
    lh = int(size * 1.06)
    top = 1575 - (lh * len(lines) + 16 + 74)       # block ends above the grid's view counter
    xx_ = X + 32
    for ch in "KEVIN TRUDEAU":
        d.text((xx_, top - 58), ch, font=lab, fill=(208, 208, 208)); xx_ += d.textlength(ch, font=lab) + 7
    yy_ = top
    for l in lines:
        d.text((X + 30, yy_), l, font=f, fill=(255, 255, 255)); yy_ += lh
    d.text((X + 32, yy_ + 12), italic, font=it, fill=GOLD)
    d.rectangle((X, top + 8, X + 5, yy_ + 12 + 70), fill=GOLD)
    im.save(out, quality=93)


# ---------------------------------------------------------------- the words
def ok_words(b, i):
    return (2 <= len(b.split()) <= 5 and len(b) <= 30 and 2 <= len(i.split()) <= 6 and len(i) <= 36
            and not BAD.search(b + " " + i))


def words(clips):
    import common as AC
    todo, out = {c["file"]: c for c in clips}, {}
    for _ in range(3):
        left = [f for f in todo if f not in out]
        if not left:
            break
        r = AC.ask_json(
            "You write cover titles for short Kevin Trudeau clips. Each cover has a bold title (2-5 words, "
            "max 30 characters, a complete thought on its own) and a short italic line under it (2-6 words, max "
            "36 characters) that adds curiosity and never repeats the title. Calm, premium, book-cover "
            "tone. Use ONLY what the caption says: never invent facts or numbers. Never state an experiment, a "
            "spiritual idea or a claim as proven fact: ask it as a question or say Kevin tells it. No money, income or health "
            "promises, no emojis, no hashtags, no quotation marks. Italic line in sentence case, no full stop. "
            "Return JSON only.",
            "Clips:\n" + json.dumps([{"file": f, "caption": todo[f]["caption"].split("\n\n#")[0][:700]}
                                     for f in left], ensure_ascii=False)
            + '\n\nReply: {"covers": [{"file": "...", "title": "...", "line": "..."}]}', max_tokens=4000)
        for c in r.get("covers") or []:
            b, i = (c.get("title") or "").strip(" .\""), (c.get("line") or "").strip(" .\"")
            if c.get("file") in todo and ok_words(b, i):
                out[c["file"]] = (b, i)
    return out


def gh(*a):
    return subprocess.run(["gh", *a, "-R", REPO], capture_output=True, text=True)


def needs(c):
    """31 Dec 2026 (owner: "no cover"): judged by the cover the clip really carries, because
    cinematic.py put its own back after this job; and older clips that Instagram never got
    count too, because the posting robot brings those back (ig_backfill_pick)."""
    if c.get("done") and not c.get("posted_at") or c.get("dropped") or not c.get("file", "").startswith("KT_"):
        return False
    if f"__coverP{V}" in str(c.get("cover") or ""):
        return False
    st = str((c.get("status") or {}).get("instagram") or "")
    return not c.get("posted_at") or not st or st.startswith(("held", "could not fetch"))


def main(mode, n):
    import kevin_face as KF
    _, _, rec, ref = KF._load()

    def kevin(img, f):
        e = rec.feature(rec.alignCrop(img, f)).reshape(-1)
        return float((ref @ (e / (np.linalg.norm(e) or 1))).max())
    man = json.load(open(MAN))
    q = [c for c in man["clips"] if needs(c)]
    # the waiting ones first, then the older ones Instagram never got, newest first
    q = (sorted([c for c in q if not c.get("posted_at")], key=lambda c: c.get("scheduled_at") or "9")
         + sorted([c for c in q if c.get("posted_at")], key=lambda c: (bool(c.get("react_v")), c["posted_at"]), reverse=True))[:n]
    os.makedirs(OUT, exist_ok=True)
    print(f"premium covers: {len(q)} clip(s)")
    if not q:
        return
    w, made = words(q), {}
    turn = sum(1 for c in man["clips"] if c.get("posted_at"))      # stage photos take turns
    for c in q:
        a = c["file"].replace("/", "--")[:-4]
        if c["file"] not in w:
            print("  no safe words, old cover stays:", c["file"]); continue
        with tempfile.TemporaryDirectory() as td:
            v = os.path.join(td, "v.mp4")
            # 29 Dec: a clip without its clean cut gets Kevin on stage, so no reel
            # goes out without the club's cover.
            b = None if gh("release", "download", "media", "-p", a + "__tt.mp4", "-O", v).returncode else best_frame(v, kevin)
        if not b:
            b = stage(turn)
            turn += 1
            print("  no good frame in the clip, Kevin on stage instead:", c["file"])
        if not b:
            continue
        name = f"{a}__coverP{V}.jpg"
        build(b[2], b[3], *w[c["file"]], os.path.join(OUT, name), wide=len(b) == 5)
        print(f"  {name}  t={b[1]:.1f}  {w[c['file']]}")
        if mode == "apply":
            if gh("release", "upload", "media", os.path.join(OUT, name), "--clobber").returncode:
                print("  upload failed, old cover stays"); continue
            made[c["file"]] = name
    json.dump(made, open(os.path.join(OUT, "made.json"), "w"))


def save():
    """Point the queued clips at their new covers, on the freshest queue file."""
    p = os.path.join(OUT, "made.json")
    made = json.load(open(p)) if os.path.exists(p) else {}
    raw = open(MAN).read()
    man = json.loads(raw)
    for c in man["clips"]:
        if c["file"] in made and needs(c):
            c["cover"], c["prem_v"] = made[c["file"]], V
    with open(MAN, "w") as f:
        json.dump(man, f, indent=1, ensure_ascii=True)


if __name__ == "__main__":
    save() if sys.argv[1] == "save" else main(sys.argv[1], int(sys.argv[2]))
