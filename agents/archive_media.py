"""Moves finished clips' files out of the full 'media' release (18 Dec 2026).

GitHub allows 1,000 files per release. On 18 Dec the media release was at
1,000, and the factory built 65 good clips but could not upload one of them
(HTTP 422 "file_count limited"), so nothing new was queued.
200 files a run keeps inside the hourly GitHub API limit; it runs daily.

A clip whose video is posted on Instagram, Facebook, YouTube AND TikTok (or
that was dropped) never needs its files again. This COPIES each such file to
the 'media-archive' release, checks the copy is there with the same size, and
only then removes it from 'media'. Nothing is lost: the archive keeps it.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRY = "--dry" in sys.argv
LIMIT = int(os.environ.get("ARCHIVE_LIMIT", "200"))
ARCH = "media-archive"
OK = re.compile(r"^(posted|sent to buffer|in your tiktok inbox)", re.I)


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def assets(tag):
    r = gh("api", f"repos/{REPO}/releases/tags/{tag}")
    if r.returncode:
        return None, {}
    rid = json.loads(r.stdout)["id"]
    out = gh("api", "--paginate", f"repos/{REPO}/releases/{rid}/assets?per_page=100",
             "--jq", '.[] | "\\(.id)\t\\(.name)\t\\(.size)"').stdout
    return rid, {n: (i, int(s)) for i, n, s in (l.split("\t") for l in out.splitlines() if l.strip())}


def stale(clips):
    """31 Dec 2026: 989 of 1,000 files. Single files nobody will ask for again, even when
    the clip still waits for another platform: older cover versions once the club cover is
    in place, and the Instagram / YouTube copy after that platform posted it."""
    out = []
    for c in clips:
        a, st = c["file"].replace("/", "--")[:-4], c.get("status") or {}
        if "__coverP3" in str(c.get("cover") or ""):
            out += [f"{a}__cover{x}.jpg" for x in ("", *range(12, 21), "P1", "P2")]
        if OK.match(str(st.get("instagram") or "")):
            out += [a + "__ig.mp4", a + "__igw.mp4"]
        if OK.match(str(st.get("youtube") or "")) or (c.get("react_v") and not c.get("yt_file")):
            out.append(a + "__yt.mp4")
        if OK.match(str(st.get("youtube") or "")):
            out.append(a + "__ytw.mp4")
    return out


def main():
    man = json.load(open(os.path.join(ROOT, "state", "manifest.json")))
    _, media = assets("media")
    if gh("release", "view", ARCH, "-R", REPO).returncode and not DRY:
        gh("release", "create", ARCH, "-R", REPO, "--title", ARCH,
           "--notes", "Files of clips already posted everywhere (moved out of 'media').")
    _, arch = assets(ARCH)
    keep = set()
    move = []
    for c in man.get("clips", []):
        st = c.get("status") or {}
        names = [c["file"].replace("/", "--"), c.get("cover"), c.get("tiktok_file"), c.get("yt_file")]
        names = [n for n in names if n]
        done = c.get("dropped") or all(OK.match(str(st.get(p) or ""))
                                       for p in ("instagram", "facebook", "youtube", "tiktok"))
        if done:
            move += names
        else:
            keep.update(names)
    move = [n for n in dict.fromkeys(stale(man.get("clips", [])) + move) if n in media and n not in keep]
    print(f"media has {len(media)} files; {len(move)} belong to finished clips; "
          f"archive has {len(arch)}")
    if DRY:
        return
    room = 1000 - len(arch)
    todo = move[:min(LIMIT, room)]
    moved = 0
    with tempfile.TemporaryDirectory() as d:
        for n in todo:
            mid, size = media[n]
            if n not in arch:
                f = os.path.join(d, n)
                if gh("release", "download", "media", "-R", REPO, "-p", n, "-D", d,
                      "--clobber").returncode or not os.path.exists(f) \
                        or os.path.getsize(f) != size:
                    print("download failed, kept in media:", n)
                    continue
                if gh("release", "upload", ARCH, f, "-R", REPO, "--clobber").returncode:
                    print("upload failed, kept in media:", n)
                    continue
                os.remove(f)
            elif arch[n][1] != size:
                print("archive copy differs, kept in media:", n)
                continue
            if gh("api", "-X", "DELETE", f"repos/{REPO}/releases/assets/{mid}").returncode == 0:
                moved += 1
        _, arch = assets(ARCH)
        missing = [n for n in todo if n not in arch]
        if missing:
            print("WARNING not found in archive after the run:", missing[:20])
    print(f"moved {moved} file(s) to {ARCH}; media now has about {len(media) - moved}")


if __name__ == "__main__":
    main()
