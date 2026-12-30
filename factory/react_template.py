"""REACT TEMPLATE (17 Dec 2026, owner: "love it").
Every clip becomes: owner's voice hook + big white/black headline, Kevin's strip,
the reactor (moving like the owner) below, "Comment AUDIO" end card.
Usage: python factory/react_template.py OUTDIR file1 [file2 ...]
Needs in CWD: reactor.mp4, voz01.mp4..voz20.mp4, Anton.ttf, Inter.ttf."""
import os, sys, json, re, hashlib, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, "24000/1001"
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
ANTON, INTER = "Anton.ttf", "Inter.ttf"
KY, RY, RH = 600, 1222, 698
KMIN, KMAX = 22.0, 34.0
TAG = "KEVIN TRUDEAU  \u2022  THE SUCCESS CLUB"
INTROS = {1: "This idea changed how I think about money. Listen.",
          2: "Most people get this backwards. Kevin explains it in twenty seconds.",
          3: "If you only remember one thing today, make it this.",
          4: "I wish someone had told me this ten years ago.",
          5: "This is the part nobody teaches you in school.",
          6: "Watch this before you set your next goal.",
          7: "Kevin says this is why most people stay stuck.",
          8: "Save this one. You'll want to hear it again.",
          9: "Here's a story I can't stop thinking about.",
          10: "Stop scrolling for twenty seconds. This is worth it.",
          12: "Most people never hear this. Now you will."}
KEYS = {"nobody": 1, "school": 1, "backwards": 1, "one": 1, "ten": 1, "money": 1, "story": 1,
        "stuck": 1, "save": 1, "stop": 1, "never": 1, "goal": 1, "remember": 1}


def sh(*a):
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout.strip() or 0)


def pick_intro(file, caption):
    t = (caption or "").lower()
    if re.search(r"\b(money|rich|wealth|millionaire|income|debt|broke|cash|bank)\b", t):
        return 1
    if re.search(r"\b(prison|years ago|when i was|story|told me|once)\b", t):
        return 9
    pool = [2, 3, 4, 5, 6, 7, 8, 10, 12]
    return pool[int(hashlib.md5(file.encode()).hexdigest(), 16) % len(pool)]


# 30 Dec 2026, owner "yes": the same man in HD with natural expressions (factory/avatar_human.py).
REACTORS = ["human"] if os.path.exists("reactor_human.mp4") else ["calm", "soft"]   # 27 Dec 2026, owner (screen recording): keep THIS avatar - the calm one, mouth closed


def pick_reactor(file, caption, intro, last=None):
    """The two versions of the calm reactor take turns - never the same twice in a row."""
    have = [x for x in REACTORS if os.path.exists(f"reactor_{x}.mp4")] or \
        [x for x in ("calm", "soft") if os.path.exists(f"reactor_{x}.mp4")] or ["blazer"]
    r = have[int(hashlib.md5(file.encode()).hexdigest(), 16) % len(have)]
    if r == last and len(have) > 1:
        r = have[(have.index(r) + 1) % len(have)]
    return r


def speech(p):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(float); w = 400
    e = np.array([np.sqrt((a[i:i + w] ** 2).mean()) for i in range(0, len(a) - w, w)])
    on = np.where(e > e.max() * 0.12)[0]
    return max(0, on[0] * w / 8000 - 0.12), min(len(a) / 8000, (on[-1] + 1) * w / 8000 + 0.2)


def strip_rows(p):
    """Where Kevin's video sits. Black bars above/below: use them. A blurred copy
    behind him instead (older clips): use the two sharp edges of his frame."""
    d, e, bars = dur(p), None, []
    for t in (0.25, 0.45, 0.65):
        sh("ffmpeg", "-v", "error", "-y", "-ss", f"{d * t:.2f}", "-i", p, "-frames:v", "1", "_f.png")
        a = np.array(Image.open("_f.png").convert("L")).astype(float)
        r = np.where(a.mean(1) > 10)[0]
        if len(r):
            bars.append((int(r.min()), int(r.max())))
        x = np.abs(np.diff(a, axis=0)).mean(1); e = x if e is None else e + x
    if bars:
        top = min(b[0] for b in bars); bot = max(b[1] for b in bars)
        if top > 200 and 450 <= bot - top + 1 <= 700:
            return top, 608
    best = None
    for i in range(300, 1300):
        for j in range(i + 450, min(i + 700, 1700)):
            sc = (e[i] + e[j]) * (1 - abs((j - i) - 608) / 608)
            if best is None or sc > best[0]:
                best = (sc, i + 1, j + 1)
    h = min(608, best[2] - best[1]); return best[1], h - h % 2


def cut_point(p):
    log = subprocess.run(["ffmpeg", "-i", p, "-af", "silencedetect=n=-32dB:d=0.30", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    ok = [s for s in starts if KMIN <= s <= KMAX]
    d = dur(p)
    return min(d, ok[-1] + 0.15) if ok else min(d, KMAX)


def font(sz, f=ANTON):
    return ImageFont.truetype(f, sz)


def shadow_text(d, xy, s, f, fill):
    d.text((xy[0] + 4, xy[1] + 6), s, font=f, fill=(0, 0, 0, 170)); d.text(xy, s, font=f, fill=fill)


def wrap(d, words, f, maxw):
    lines, cur = [], []
    for w in words:
        if cur and d.textlength(" ".join(cur + [w]), font=f) > maxw:
            lines.append(cur); cur = [w]
        else:
            cur.append(w)
    return lines + [cur]


TITLE_STYLE = os.environ.get("TITLE_STYLE", "box")   # 26 Dec 2026 owner yes: "box" | "big"
SERIF = "Playfair.ttf"
STOP = {"the", "a", "an", "to", "of", "and", "or", "on", "in", "for", "your", "is", "are", "that", "with", "at", "by", "my", "but"}


def short_title(hook, titles=None, file=None):
    """3-6 word curiosity title. From titles.json (made by the model in react.yml);
    if missing, the hook itself when short, else its first clause cut to 6 words."""
    t = (titles or {}).get(file or "")
    if t and 2 <= len(t.split()) <= 7:
        return t.strip()
    h = re.sub(r"\s+", " ", hook).strip()
    if len(h.split()) <= 6:
        return h
    first = re.split(r"[.?!:;,\u2014-]\s", h)[0]
    w = (first.split() if len(first.split()) >= 3 else h.split())[:6]
    while len(w) > 3 and w[-1].lower() in STOP:
        w.pop()
    return " ".join(w).rstrip(",;:")


def box_layer(title, path):
    """26 Dec 2026, copied from @kevin_trudeau_student: a short curiosity title,
    black serif on white boxes (one per line), on the black area above Kevin."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    words = title.split()
    for sz in (84, 76, 68, 60, 54):
        f = ImageFont.truetype(SERIF, sz)
        try:
            f.set_variation_by_axes([800])
        except Exception:
            pass
        lines = wrap(d, words, f, W - 200)
        if len(lines) <= 3:
            break
    lh = int(sz * 1.5)
    y = (KY - 40) - len(lines) * lh
    for ln in lines:
        s = " ".join(ln); tw = d.textlength(s, font=f); x = (W - tw) / 2
        d.rounded_rectangle([x - 30, y, x + tw + 30, y + int(sz * 1.36)], radius=16, fill=WHITE)
        d.text((x, y + int(sz * 0.10)), s, font=f, fill=BLACK)
        y += lh
    d.rectangle([0, RY - 6, W, RY], fill=(255, 255, 255, 230))
    im.save(path)


def big_layer(hook, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    words = hook.upper().split()
    for sz in (112, 100, 90, 80, 72, 64):
        f = font(sz); lines = wrap(d, words, f, W - 120); lh = int(sz * 1.14)
        if len(lines) <= 3 and len(lines) * lh <= 365:
            break
    y = 215 + (370 - len(lines) * lh) // 2
    for i, ln in enumerate(lines):
        s = " ".join(ln); tw = d.textlength(s, font=f); x = (W - tw) / 2
        if i == len(lines) - 1:
            # 30 Dec 2026: the box follows the real letters (it used to cut their feet off)
            _, t0, _, b0 = d.textbbox((x, y), "HX", font=f); dy = 6
            d.rounded_rectangle([x - 24, t0 + dy - 14, x + tw + 24, b0 + dy + 14], radius=14, fill=WHITE)
            d.text((x, y + dy), s, font=f, fill=BLACK)
        else:
            shadow_text(d, (x, y), s, f, WHITE)
        y += lh
    ft = font(30, INTER)
    try:
        ft.set_variation_by_axes([600])
    except Exception:
        pass
    tw = d.textlength(TAG, font=ft)
    d.rounded_rectangle([(W - tw) / 2 - 24, 140, (W + tw) / 2 + 24, 196], radius=28, fill=(0, 0, 0, 160))
    d.text(((W - tw) / 2, 150), TAG, font=ft, fill=WHITE)
    d.rectangle([0, RY - 6, W, RY], fill=(255, 255, 255, 230))
    im.save(path)


def top_layer(hook, path, title=None):
    if TITLE_STYLE == "box" and os.path.exists(SERIF):
        box_layer(title or short_title(hook), path)
    else:
        big_layer(hook, path)


def word_pngs(text, prefix):
    f = font(78); d0 = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    words = text.upper().split(); lines = wrap(d0, words, f, W - 140)
    pos, y = [], 1712 if len(lines) <= 2 else 1640
    for ln in lines:
        x = (W - d0.textlength(" ".join(ln), font=f)) / 2
        for w in ln:
            pos.append((w, x, y)); x += d0.textlength(w + " ", font=f)
        y += 90
    outs = []
    for k in range(len(words)):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for w, x, y in pos[:k + 1]:
            if re.sub(r"[^a-z]", "", w.lower()) in KEYS:
                ww = d.textlength(w, font=f)
                d.rounded_rectangle([x - 10, y + 8, x + ww + 10, y + 98], radius=10, fill=WHITE)
                d.text((x, y), w, font=f, fill=BLACK)
            else:
                shadow_text(d, (x, y), w, f, WHITE)
        p = f"{prefix}{k:02d}.png"; im.save(p); outs.append(p)
    return words, outs


def end_card(path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([70, 1660, W - 70, 1890], radius=34, fill=(255, 255, 255, 250))
    # 17 Dec 2026: one offer everywhere - works on every platform (bio / profile link, or the AUDIO DM)
    for y, s, f in ((1678, "GET KEVIN\u2019S AUDIOBOOK FREE", font(84)), (1790, "LINK ON MY PROFILE  \u2022  COMMENT \u201cAUDIO\u201d", font(50))):
        d.text(((W - d.textlength(s, font=f)) / 2, y), s, font=f, fill=BLACK)
    im.save(path)


def card(rv, out):
    """30 Dec 2026: the avatar in a clean charcoal frame with a thin gold line, like the
    covers. The old grain, muted colour, zoom and blurred sides made him look soft."""
    return (f"[{rv}]fps={FPS},scale=780:780:flags=lanczos,crop=780:{RH - 40}:0:8,eq=contrast=1.02,"
            f"pad=788:{RH - 32}:4:4:0xD4AF5C,pad={W}:{RH}:146:16:0x0E0E10,setsar=1[{out}]")


def base(kv, rv, top, h):
    fy = KY + (608 - h) // 2
    return (f"color=c=black:s={W}x{H}:r={FPS}[bk];[{kv}]crop=1080:{h}:0:{top},setsar=1[k];"
            f"{card(rv, 'r')};"
            f"[bk][k]overlay=0:{fy}:shortest=1[a];[a][r]overlay=0:{RY}:shortest=1[base]")


ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-r", FPS]


def make(clip, file, caption, out, slot, last_reactor=None, titles=None):
    top, h = strip_rows(clip)
    hook = (caption or "").strip().split("\n")[0].strip() or "Kevin Trudeau"
    n = pick_intro(file, caption); voice = f"voz{n:02d}.mp4"
    v0, v1 = speech(voice); hd = v1 - v0
    kend = cut_point(clip); kd = kend
    title = short_title(hook, titles, file)
    top_layer(hook, "_top.png", title); end_card("_end.png")
    words, pngs = word_pngs(INTROS[n], "_w")
    rx = pick_reactor(file, caption, n, last_reactor)
    rfile = f"reactor_{rx}.mp4" if os.path.exists(f"reactor_{rx}.mp4") else "reactor.mp4"
    rd = dur(rfile); r0 = (slot * 7.3) % max(1.0, rd - 1)
    sh("ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", f"{r0:.2f}", "-i", rfile,
       "-t", f"{hd + kd + 1:.2f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "_r.mp4")
    L = [len(w) + 2 for w in words]; tot = sum(L); t = 0.08; st = []
    for l in L:
        st.append(t); t += (hd - 0.35) * l / tot
    broll = max(0.0, dur(clip) * 0.5)
    ins = ["-ss", f"{broll:.2f}", "-t", f"{hd:.3f}", "-i", clip, "-i", "_r.mp4", "-loop", "1", "-i", "_top.png"]
    for p in pngs:
        ins += ["-loop", "1", "-i", p]
    fc = base("0:v", "1:v", top, h) + ";[base][2:v]overlay=0:0[b0];"; last = "b0"
    for i, s0 in enumerate(st):
        e = st[i + 1] if i + 1 < len(st) else hd + 1
        fc += f"[{last}][{i + 3}:v]overlay=0:0:enable='between(t,{s0:.3f},{e:.3f})'[b{i + 1}];"; last = f"b{i + 1}"
    k = len(pngs) + 3
    fc += (f"[{last}]format=yuv420p[v];[{k}:a]atrim={v0:.3f}:{v1:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
           f"pan=stereo|c0=c0|c1=c0,loudnorm=I=-14:TP=-1.5[au]")
    sh("ffmpeg", "-v", "error", "-y", *ins, "-i", voice, "-filter_complex", fc, "-map", "[v]", "-map", "[au]",
       "-t", f"{hd:.3f}", *ENC, "_p1.mp4")
    sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=0.4:c=pink:a=0.5:r=48000", "-af",
       "highpass=f=400,lowpass=f=6000,afade=t=in:d=0.25,afade=t=out:st=0.25:d=0.15,volume=0.3,pan=stereo|c0=c0|c1=c0",
       "_wh.wav")
    fc = (base("0:v", "1:v", top, h) + ";[base][2:v]overlay=0:0[b1];"
          f"[b1][3:v]overlay=0:0:enable='gte(t,{kd - 3.6:.2f})',fade=t=in:st=0:d=0.10:color=white,format=yuv420p[v];"
          "[0:a]loudnorm=I=-14:TP=-1.5[kk];[4:a][kk]amix=inputs=2:duration=longest:normalize=0[au]")
    sh("ffmpeg", "-v", "error", "-y", "-t", f"{kd:.3f}", "-i", clip, "-ss", f"{hd:.3f}", "-i", "_r.mp4",
       "-loop", "1", "-i", "_top.png", "-loop", "1", "-i", "_end.png", "-i", "_wh.wav", "-filter_complex", fc,
       "-map", "[v]", "-map", "[au]", "-t", f"{kd:.3f}", *ENC, "_p2.mp4")
    open("_l.txt", "w").write("file _p1.mp4\nfile _p2.mp4\n")
    sh("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "_l.txt", "-c", "copy",
       "-movflags", "+faststart", out)
    return {"intro": n, "reactor": rx, "hook": hook, "title": title, "kevin_s": round(kd, 1), "total_s": round(dur(out), 1)}


# 29 Dec 2026, owner yes (weekly report): people left the avatar reels after ~5 s
# (72% skipped early) but stayed ~13 s on plain clips, because Kevin only started
# ~3 s in. LAYOUT "pip": the plain clip exactly as cut (Kevin talks from second 0,
# its own hook title), and the avatar as a small round reaction bottom-left.
LAYOUT = os.environ.get("REACT_LAYOUT", "full")
PIP_D, PIP_X, PIP_Y = 300, 44, 1300


def pip_mask(path, ring=False):
    big = PIP_D * 4
    im = Image.new("L" if not ring else "RGBA", (big, big), 0)
    d = ImageDraw.Draw(im)
    if ring:
        d.ellipse([0, 0, big - 1, big - 1], outline=(255, 255, 255, 255), width=28)
    else:
        d.ellipse([0, 0, big - 1, big - 1], fill=255)
    im.resize((PIP_D, PIP_D), Image.LANCZOS).save(path)


def make_pip(clip, file, caption, out, slot, last_reactor=None, titles=None):
    hook = (caption or "").strip().split("\n")[0].strip() or "Kevin Trudeau"
    rx = pick_reactor(file, caption, 1, last_reactor)
    rfile = f"reactor_{rx}.mp4" if os.path.exists(f"reactor_{rx}.mp4") else "reactor.mp4"
    kd = dur(clip); rd = dur(rfile); r0 = (slot * 7.3) % max(1.0, rd - 1)
    pip_mask("_pm.png"); pip_mask("_pr.png", ring=True); end_card("_end.png")
    sh("ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", f"{r0:.2f}", "-i", rfile,
       "-t", f"{kd + 0.5:.2f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "_r.mp4")
    c = PIP_D + 40   # the face sits a little above the middle of the avatar frame
    fc = (f"[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[k];"
          f"[1:v]fps={FPS},scale=560:560,crop=430:430:75:15,scale={PIP_D}:{PIP_D},"
          f"format=rgba[rc];[2:v]format=gray,scale={PIP_D}:{PIP_D}[mk];"
          f"[rc][mk]alphamerge[rp];"
          f"[k][rp]overlay={PIP_X}:{PIP_Y}:shortest=1[a];[a][3:v]overlay={PIP_X}:{PIP_Y}[b];"
          f"[b][4:v]overlay=0:0:enable='gte(t,{kd - 3.6:.2f})',format=yuv420p[v];"
          "[0:a]loudnorm=I=-14:TP=-1.5[au]")
    sh("ffmpeg", "-v", "error", "-y", "-i", clip, "-i", "_r.mp4", "-loop", "1", "-i", "_pm.png",
       "-loop", "1", "-i", "_pr.png", "-loop", "1", "-i", "_end.png", "-filter_complex", fc,
       "-map", "[v]", "-map", "[au]", "-t", f"{kd:.3f}", *ENC, "-movflags", "+faststart", out)
    return {"layout": "pip", "reactor": rx, "hook": hook, "kevin_s": round(kd, 1), "total_s": round(dur(out), 1)}


if __name__ == "__main__":
    outdir = sys.argv[1]; os.makedirs(outdir, exist_ok=True)
    man = json.load(open(os.environ.get("MANIFEST", "state/manifest.json")))["clips"]
    by = {c["file"]: c for c in man}
    report = {}
    last = None
    titles = json.load(open("titles.json")) if os.path.exists("titles.json") else {}
    for i, f in enumerate(sys.argv[2:]):
        c = by[f]; asset = f.replace("/", "--")
        src = asset
        if LAYOUT == "pip" and c.get("react_v"):
            # the media copy is already the old avatar version: start from the plain cut
            src = c.get("tiktok_file") or asset.replace(".mp4", "__tt.mp4")
        sh("gh", "release", "download", "media", "-R", os.environ["GITHUB_REPOSITORY"], "-p", src, "--clobber")
        out = os.path.join(outdir, asset)
        maker = make_pip if LAYOUT == "pip" else make
        report[f] = maker(src, f, c.get("caption"), out, i, last, titles)
        last = report[f].get("reactor")
        print(f, report[f], flush=True)
    json.dump(report, open(os.path.join(outdir, "report.json"), "w"), indent=1)
