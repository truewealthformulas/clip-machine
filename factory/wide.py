"""THE WIDE LOOK FOR INSTAGRAM (31 Dec 2026, owner "yes", 7-day test).

Our own numbers for December: the wide reels (Kevin in a 16:9 strip on black) were watched
12.5 s on average, the full-screen zoomed ones 5.3 s, the avatar ones 4.7 s. The 489,000-view
reel of @kevin_trudeau_student has the same look: black, one small white title, Kevin wide.

Made from the clip we already have (the strip is inside it), so nothing is cut again:
  * Kevin's strip, bigger words and all, from his first word - no spoken intro, no avatar;
  * one plain title in white boxes right above him, the whole time;
  * a small "Comment AUDIO" line under him for the last seconds.
Only Instagram gets it (ig_file). The old cut stays in ig_full: `python factory/wide.py undo`
puts everything that has not posted yet back.

    python factory/wide.py make N     # in a work dir with Playfair.ttf, Inter.ttf, Anton.ttf
    python factory/wide.py save       # point the queue at the new files
    python factory/wide.py undo
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import react_template as T  # noqa: E402

MAN = os.path.join(os.path.dirname(HERE), "state", "manifest.json")
REPO = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
OUT = "/tmp/wide"
TOP = 676                       # first row of Kevin's strip
PLAIN = re.compile(r"^(how|why|what|when|where|the|a|an|\d+|stop|never)\b", re.I)


def needs(c):
    """Clips that can still reach Instagram and do not have the wide look yet."""
    if c.get("ig_look") == "wide" or c.get("dropped") or not c.get("file", "").startswith("KT_"):
        return False
    if not c.get("cine_v") or (c.get("react_v") and int(c["react_v"]) < 2):
        return False
    if not c.get("posted_at"):
        return not c.get("done")
    st = str((c.get("status") or {}).get("instagram") or "")
    return (not st or st.startswith(("held", "could not fetch"))) and "flagged" not in st \
        and "__coverP" in str(c.get("cover") or "")


def title_for(c, hooks):
    brand, name = c["file"].split("/", 1)
    slug = re.sub(r"^\d+_(?:\d+_)?|_\d+s\.mp4$", "", name)
    h = hooks.get((brand, slug), "")
    h = re.sub(r"\s*\([^)]*\)", "", h).strip()
    if h and PLAIN.match(h):
        return h
    r = c.get("react") if isinstance(c.get("react"), dict) else {}
    return r.get("title") or h or T.short_title((c.get("caption") or "").strip().split("\n")[0])


def layer(title, path, cta=False):
    im = T.Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0)); d = T.ImageDraw.Draw(im)
    if cta:
        for y, s, sz, wt in ((TOP + 608 + 44, "Comment AUDIO", 62, 800),
                             (TOP + 608 + 124, "and I\u2019ll send you Kevin\u2019s free audiobook", 38, 500)):
            f = T.font(sz, T.INTER)
            try:
                f.set_variation_by_axes([wt])
            except Exception:
                pass
            d.text(((T.W - d.textlength(s, font=f)) / 2, y), s, font=f, fill=T.WHITE)
        im.save(path)
        return
    for sz in (74, 68, 62, 56, 50):
        f = T.font(sz, T.SERIF)
        try:
            f.set_variation_by_axes([800])
        except Exception:
            pass
        lines = T.wrap(d, title.split(), f, T.W - 260)
        if len(lines) <= 2:
            break
    lh = int(sz * 1.42); y = TOP - 34 - len(lines) * lh
    for ln in lines:
        s = " ".join(ln); tw = d.textlength(s, font=f); x = (T.W - tw) / 2
        d.rounded_rectangle([x - 26, y, x + tw + 26, y + int(sz * 1.40)], radius=14, fill=T.WHITE)
        d.text((x, y + int(sz * 0.06)), s, font=f, fill=T.BLACK)
        y += lh
    im.save(path)


def point_end(p):
    """Kevin's whole point: up to the last pause, which is where the YouTube end card starts."""
    d = T.dur(p)
    log = T.subprocess.run(["ffmpeg", "-i", p, "-af", "silencedetect=n=-32dB:d=0.30", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    s = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    return s[-1] if s and d - 6 <= s[-1] <= d - 2 else d - 3.6


def make(src, c, out, hooks, cta=True):
    r = c.get("react") if isinstance(c.get("react"), dict) else {}
    if c.get("react_v"):                       # avatar version: skip his spoken opening
        top, h = T.KY, 608
        # + 0.13: the avatar version opens Kevin's part with a white flash
        t0 = max(0.0, float(r.get("total_s", 0)) - float(r.get("kevin_s", 0)) + 0.13) if r.get("kevin_s") else 0.0
        end = T.dur(src)
    else:
        top, h = T.strip_rows(src)
        t0, end = 0.0, point_end(src)
    title = title_for(c, hooks)
    layer(title, "_wt.png"); layer("", "_wc.png", cta=True)
    if not cta:                                # YouTube: nobody answers comments with a message there
        T.Image.new("RGBA", (T.W, T.H), (0, 0, 0, 0)).save("_wc.png")
    kd = end - t0
    fc = (f"color=c=black:s={T.W}x{T.H}:r={T.FPS}[bk];[0:v]crop=1080:{h}:0:{top},setsar=1,fps={T.FPS},setpts=PTS-STARTPTS[k];"
          f"[bk][k]overlay=0:{TOP + (608 - h) // 2}:shortest=1[a];[a][1:v]overlay=0:0[b];"
          f"[b][2:v]overlay=0:0:enable='gte(t,{kd - 4.5:.2f})',format=yuv420p[v];[0:a]loudnorm=I=-14:TP=-1.5[au]")
    T.sh("ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-t", f"{kd:.3f}", "-i", src, "-loop", "1", "-i", "_wt.png",
         "-loop", "1", "-i", "_wc.png", "-filter_complex", fc, "-map", "[v]", "-map", "[au]", "-t", f"{kd:.3f}",
         *T.ENC, "-movflags", "+faststart", out)
    return title, round(kd, 1)


def series():
    d = json.load(open(os.path.join(HERE, "kt_series.json")))
    return {(v.get("brand"), k.get("slug")): " ".join(k.get("hook") or []) for v in d.values() for k in v.get("clips", [])}


def main(n):
    man = json.load(open(MAN)); hooks = series(); os.makedirs(OUT, exist_ok=True)
    q = [c for c in man["clips"] if needs(c)]
    q = (sorted([c for c in q if not c.get("posted_at")], key=lambda c: c.get("scheduled_at") or "9")
         + sorted([c for c in q if c.get("posted_at")], key=lambda c: (bool(c.get("react_v")), c["posted_at"]), reverse=True))[:n]
    print(f"wide look: {len(q)} clip(s)"); made = {}
    for c in q:
        a = c["file"].replace("/", "--"); name = a[:-4] + "__igw.mp4"; out = os.path.join(OUT, name)
        try:
            T.sh("gh", "release", "download", "media", "-R", REPO, "-p", a, "--clobber")
            print(name, make(a, c, out, hooks), flush=True)
            T.sh("gh", "release", "upload", "media", out, "-R", REPO, "--clobber")
            made[c["file"]] = name
        except Exception as e:
            print("  skipped, the old cut stays:", c["file"], str(e)[-200:], flush=True)
        for p in (a, out):
            if os.path.exists(p):
                os.remove(p)
    json.dump(made, open(os.path.join(OUT, "made.json"), "w"))


def save(undo=False):
    p = os.path.join(OUT, "made.json")
    made = json.load(open(p)) if os.path.exists(p) and not undo else {}
    man = json.load(open(MAN)); n = 0
    for c in man["clips"]:
        if undo:
            st = str((c.get("status") or {}).get("instagram") or "")
            if c.get("ig_look") == "wide" and (not c.get("posted_at") or st.startswith("held")):
                c["ig_file"] = c.pop("ig_full", None)
                if not c["ig_file"]:
                    c.pop("ig_file")
                c.pop("ig_look"); n += 1
        elif c["file"] in made and needs(c):
            if c.get("ig_file"):
                c["ig_full"] = c["ig_file"]
            c["ig_file"], c["ig_look"] = made[c["file"]], "wide"; n += 1
    json.dump(man, open(MAN, "w"), indent=1, ensure_ascii=True)
    print(f"{'undone' if undo else 'wide'}: {n} clip(s)")


if __name__ == "__main__":
    {"make": lambda: main(int(sys.argv[2])), "save": save, "undo": lambda: save(True)}[sys.argv[1]]()
