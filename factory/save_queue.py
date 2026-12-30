"""Save what the factory just queued WITHOUT losing it (30 Dec 2026).

The posting robot commits state/manifest.json every ~11 minutes. The old save did
"git pull --rebase": both sides had touched the end of the same file, git reported a
conflict and the finished clip was thrown away. Here the newest manifest is taken from
GitHub and only our NEW clips are added to it, so there is nothing to conflict.

    python factory/save_queue.py
"""
import datetime, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = "state/manifest.json"


def git(*a, check=True):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.decode()[-300:]}")
    return r


def merge(newest, mine, base):
    """The newest list plus the clips that are ours alone. Returns how many were added."""
    old = {c["file"] for c in base["clips"]}
    have = {c["file"] for c in newest["clips"]}
    add = [c for c in mine["clips"] if c["file"] not in old and c["file"] not in have]
    newest["clips"].extend(add)
    return len(add)


def main():
    p = os.path.join(ROOT, MAN)
    mine = json.load(open(p))
    base = json.loads(git("show", f"HEAD:{MAN}").stdout)
    git("add", "-A", "state", "docs", "factory")
    names = git("diff", "--staged", "--name-only", "--diff-filter=AM", "-z").stdout.decode().split("\0")
    keep = {n: open(os.path.join(ROOT, n), "rb").read() for n in names if n and n != MAN and not n.startswith("state/")}
    for i in range(8):
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")
        for n, b in keep.items():
            os.makedirs(os.path.dirname(os.path.join(ROOT, n)), exist_ok=True)
            open(os.path.join(ROOT, n), "wb").write(b)
        man = json.load(open(p))
        n = merge(man, mine, base)
        if n:
            json.dump(man, open(p, "w"), indent=1)
        git("add", "-A", "state", "docs", "factory")
        if not git("diff", "--staged", "--quiet", check=False).returncode:
            print("nothing to save")
            return 0
        git("commit", "-q", "-m", f"factory: {n} clip(s) queued {datetime.datetime.utcnow():%FT%TZ}")
        if not git("push", "-q", "origin", "HEAD:main", check=False).returncode:
            print(f"saved: {n} new clip(s) in the queue")
            return 0
        time.sleep(3 + 2 * i)
    print("::error::could not save the queue after 8 tries")
    return 1


if __name__ == "__main__":
    sys.exit(main())
