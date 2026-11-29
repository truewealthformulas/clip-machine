"""Keeps the 'media' release under GitHub's 1,000-file limit.

29 Nov 2026: the release hit exactly 1,000 files and every NEW upload was
refused (HTTP 422) - no carousel from 26 to 29 Nov. The owner said "do it" to
deleting what nothing uses any more:
  * carousel slides older than 2 days (Instagram and Facebook keep their own copy)
  * cover images the manifest no longer points at (replaced by newer versions)
  * test renders (CINETEST*, carousel--dry-*)
Videos and the covers / TikTok cuts in use are never touched.
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys

REPO = os.environ.get("GITHUB_REPOSITORY", "truewealthformulas/clip-machine")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRY = "--dry" in sys.argv


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def main():
    rel = json.loads(gh("api", f"repos/{REPO}/releases/tags/media").stdout)
    out = gh("api", "--paginate", f"repos/{REPO}/releases/{rel['id']}/assets?per_page=100",
             "--jq", '.[] | "\\(.id)\\t\\(.name)\\t\\(.created_at)"').stdout
    assets = [l.split("\t") for l in out.splitlines() if l.strip()]
    man = json.load(open(os.path.join(ROOT, "state", "manifest.json")))
    ref = set()
    for c in man.get("clips", []):
        ref.add(c["file"].replace("/", "--"))
        for k in ("cover", "tiktok_file"):
            if c.get(k):
                ref.add(c[k])
    cut = (dt.datetime.utcnow() - dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    gone = []
    for aid, name, created in assets:
        old = created[:16] < cut
        if (name.startswith("carousel--") and (old or "--dry-" in name)) \
                or name.startswith(("CINETEST", "carousel--dry-")) \
                or (re.search(r"__cover\d*\.jpg$", name) and name not in ref and old):
            gone.append((aid, name))
    print(f"{len(assets)} files in the release; {len(gone)} to delete")
    n = 0
    for aid, name in gone:
        if DRY:
            continue
        if gh("api", "-X", "DELETE", f"repos/{REPO}/releases/assets/{aid}").returncode == 0:
            n += 1
    print(f"deleted {n}; {len(assets) - n} left")


if __name__ == "__main__":
    main()
