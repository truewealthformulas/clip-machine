#!/usr/bin/env python3
"""Put the new HD avatar into reels that already carry the old one (owner yes, 30 Dec 2026).
The avatar's strip is repainted. Kevin and the sound are not touched; the hook words and the
end card that sit on top of the avatar are drawn again at the same moments. The big black-and-
white titles are drawn again too (their white box used to cut the last line).

  (in a work folder with the voz*.mp4 lines, fonts and reactor_human.mp4)
  MANIFEST=... python -P factory/avatar_swap.py OUTDIR file1 [file2 ...]"""
import json, os, sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import react_template as T


def has_avatar(reel):
    """Some waiting files are plain Kevin videos (black below him): never paint a man there."""
    T.sh("ffmpeg", "-v", "error", "-y", "-ss", f"{T.dur(reel) / 2:.2f}", "-i", reel, "-frames:v", "1",
         "-vf", f"crop=500:400:290:{T.RY + 100},format=gray", "_chk.png")
    return float(T.np.array(T.Image.open("_chk.png")).mean()) > 25


def title_png(info):
    """None when the title is the newer serif kind, which is fine."""
    if info.get("title") or not info.get("hook"):
        return None
    T.big_layer(info["hook"], "_t.png")
    top = T.Image.new("RGB", (T.W, T.KY), T.BLACK); t = T.Image.open("_t.png").crop((0, 0, T.W, T.KY))
    top.paste(t, (0, 0), t); top.save("_t.png")
    return "_t.png"


def swap(reel, info, out, slot):
    tot = T.dur(reel)
    T.end_card("_end.png")
    ins, over, last = [], "", "b"
    n = info.get("intro")
    if n in T.INTROS and os.path.exists(f"voz{n:02d}.mp4"):
        v0, v1 = T.speech(f"voz{n:02d}.mp4"); hd = v1 - v0
        words, pngs = T.word_pngs(T.INTROS[n], "_w")
        L = [len(w) + 2 for w in words]; t = 0.08; st = []
        for l in L:
            st.append(t); t += (hd - 0.35) * l / sum(L)
        for i, p in enumerate(pngs):
            ins += ["-loop", "1", "-i", p]
            e = st[i + 1] if i + 1 < len(st) else hd
            over += f"[{last}][{i + 3}:v]overlay=0:0:enable='between(t,{st[i]:.3f},{e:.3f})'[w{i}];"; last = f"w{i}"
    r0 = (slot * 7.3) % max(1.0, T.dur("reactor_human.mp4") - 1)
    tp, tfc = title_png(info), ""
    if tp:
        k = 3 + sum(1 for x in ins if x == "-i"); ins += ["-loop", "1", "-i", tp]
        tfc = f"[{last}][{k}:v]overlay=0:0[tt];"; last = "tt"
    fc = (f"{T.card('1:v', 'r')};[0:v][r]overlay=0:{T.RY}:shortest=1[b];" + over + tfc
          + f"[{last}][2:v]overlay=0:0:enable='gte(t,{tot - 3.6:.2f})',format=yuv420p[v]")
    T.sh("ffmpeg", "-v", "error", "-y", "-i", reel, "-stream_loop", "-1", "-ss", f"{r0:.2f}", "-i", "reactor_human.mp4",
         "-loop", "1", "-i", "_end.png", *ins, "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-t", f"{tot:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-c:a", "copy", "-r", T.FPS, "-movflags", "+faststart", out)
    if abs(T.dur(out) - tot) > .3:
        raise SystemExit(f"{reel}: length changed {tot} -> {T.dur(out)}")


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    by = {c["file"]: c for c in json.load(open(os.environ["MANIFEST"]))["clips"]}
    done = {}
    for i, f in enumerate(sys.argv[2:]):
        a = f.replace("/", "--")
        T.sh("gh", "release", "download", "media", "-R", os.environ["GITHUB_REPOSITORY"], "-p", a, "--clobber")
        if not has_avatar(a):
            print("plain video, left alone:", f, flush=True); os.remove(a); continue
        swap(a, by[f].get("react") or {}, os.path.join(out, a), i)
        done[f] = os.path.getsize(os.path.join(out, a)); os.remove(a)
        print("swapped", f, flush=True)
        json.dump(done, open(os.path.join(out, "done.json"), "w"))
