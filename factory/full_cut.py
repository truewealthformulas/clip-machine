"""THE FULL ENDING BACK (31 Dec 2026, owner: "did you fix this").

The avatar step cut every clip at 34 s at the latest, so many stop before Kevin finishes.
The wide Instagram video was made from that short copy. Here the clip is cut again from the
HD episode - his whole point, setup to payoff - and only its wide video is replaced.

    python factory/full_cut.py list N        # -> matrix, count (GITHUB_OUTPUT)
    python factory/full_cut.py one <file>    # /tmp/full_out/<asset>__igw.mp4
    python factory/full_cut.py save <dir>    # mark them on the freshest queue

FULL_FOR=yt makes the YouTube copy instead: a complete point of 30-57 s (over 60 s Content ID
can block a Short), <asset>__ytw.mp4, marked as yt_wide.
"""
import glob, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
MAN = os.path.join(os.path.dirname(HERE), "state", "manifest.json")
OUT = "/tmp/full_out"
YT = os.environ.get("FULL_FOR") == "yt"


def short(c):
    if YT:
        if not c.get("cine_v") or c.get("yt_secs") or c.get("dropped") or not c.get("file", "").startswith("KT_"):
            return False
        if c.get("react_v") and int(c["react_v"]) < 2:
            return False
        if not c.get("posted_at"):
            return not c.get("done")
        # older ones: only those YouTube can still get and that carry the new look
        return c.get("ig_look") == "wide" and str((c.get("status") or {}).get("youtube") or "held").startswith("held")
    if c.get("ig_look") != "wide" or not c.get("react_v") or c.get("ig_full_point") or c.get("dropped"):
        return False
    if not c.get("posted_at"):
        return not c.get("done")
    return str((c.get("status") or {}).get("instagram") or "held").startswith(("held", "could not fetch"))


def lister(n):
    man = json.load(open(MAN))
    q = [c for c in man["clips"] if short(c)]
    q = (sorted([c for c in q if not c.get("posted_at")], key=lambda c: (not c.get("hold_until"), c.get("scheduled_at") or "9"))
         + sorted([c for c in q if c.get("posted_at")], key=lambda c: c["posted_at"], reverse=True))[:n]
    files = [c["file"] for c in q]
    print(len(files), files)
    with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as fh:
        fh.write(f"matrix={json.dumps(files)}\ncount={len(files)}\n")


def one(f):
    # a complete point, but no padding to 62 s; only the main strip is needed
    env = dict(os.environ, CINE_YT="0", CINE_IG="0", CINE_TT_CLASSIC="0", POINT_MIN_S="30" if YT else "35", POINT_MAX_S="57" if YT else "85")
    subprocess.run([sys.executable, os.path.join(HERE, "cinematic.py"), "one", f], env=env, check=True)
    asset = f.replace("/", "--"); src = os.path.join("/tmp/cine_out", "CINE__" + asset)
    if not os.path.exists(src):
        print("no clear point found, the short cut stays:", f)
        return
    import wide as W
    c = next(c for c in json.load(open(MAN))["clips"] if c["file"] == f)
    held = json.load(open(os.path.join(HERE, "held_clips.json")))
    os.makedirs(OUT, exist_ok=True); name = asset[:-4] + ("__ytw.mp4" if YT else "__igw.mp4"); out = os.path.join(OUT, name)
    title, secs = W.make(src, dict(c, react_v=None), out, W.series(), cta=not YT)
    if secs < 20:
        raise SystemExit(f"only {secs} s - not used")
    repo = os.environ["GITHUB_REPOSITORY"]
    if os.environ.get("NO_UPLOAD") != "1":
        subprocess.run(["gh", "release", "upload", "media", out, "-R", repo, "--clobber"], check=True)
    row = {"file": f, "secs": secs, "title": title}
    if isinstance(held.get(f), dict) and not YT:          # held for its ending: every platform gets the full one
        main = os.path.join("/tmp", asset)
        os.replace(out, main)
        subprocess.run(["gh", "release", "upload", "media", main, "-R", repo, "--clobber"], check=True)
        row["bytes"] = os.path.getsize(main)
    json.dump(row, open(os.path.join(OUT, asset + ".json"), "w"))
    for p in glob.glob(os.path.join(OUT, "*.mp4")):
        os.remove(p)
    print(row)


def save(d):
    rows = {r["file"]: r for r in (json.load(open(p)) for p in glob.glob(os.path.join(d, "**", "*.json"), recursive=True))}
    man = json.load(open(MAN)); n = 0
    for c in man["clips"]:
        r = rows.get(c["file"])
        if r and short(c):
            c["yt_wide" if YT else "ig_full_point"] = c["file"].replace("/", "--")[:-4] + "__ytw.mp4" if YT else r["secs"]
            if YT:
                c["yt_secs"] = r["secs"]
            n += 1
            if r.get("bytes"):
                c["bytes"] = r["bytes"]
    json.dump(man, open(MAN, "w"), indent=1, ensure_ascii=True)
    print(f"{'youtube copy' if YT else 'full ending'}: {n} clip(s)")


if __name__ == "__main__":
    {"list": lambda: lister(int(sys.argv[2])), "one": lambda: one(sys.argv[2]), "save": lambda: save(sys.argv[2])}[sys.argv[1]]()
