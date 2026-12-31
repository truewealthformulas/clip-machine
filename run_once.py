#!/usr/bin/env python3
"""One scheduling pass. Publishes whatever is due, then exits.

WHY THIS EXISTS. 13 Sept 2026. The machine ran on Railway, which bills for a
service that is awake 24 hours a day so it can be useful for the few seconds a
day something is actually due. the owner's bill reached $13.79 against a $15 cap
with an estimate of $28.16, and he was clear: "im already paying you 20$ a
month, that already its my limit."

GitHub Actions is free without limit on a public repository - verified, not
assumed - so the same work costs nothing if it runs as a cron job instead of a
daemon. That is the whole change: `while True` becomes one pass, and the state
that lived on a Railway volume is committed back to the repository.

The media moves too. Instagram's API will not take bytes; it fetches from a
URL, which is why a server was needed at all. GitHub Releases serve public
files for free, so a release asset replaces the Railway media route.

WHAT IS DELIBERATELY UNCHANGED: every posting rule, the spacing, the source
mixing, the keyword freezing, the fence between the two accounts. All of that
is hard-won and lives in engine/. This file only decides when it runs and where
the files are.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))

STATE = os.path.join(HERE, "state", "manifest.json")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _yt_norm(t):
    import re as _re
    t = _re.sub(r"#\w+", "", (t or "").split("\n")[0]).lower()
    return _re.sub(r"[^a-z0-9]+", " ", t.replace("ad:", "")).strip()[:60]


def _yt_dupe(clip, board):
    """True when this clip (or one with the same first line) is already on YouTube."""
    me, base = _yt_norm(clip.get("caption")), (clip.get("file") or "").split("/")[-1]
    for c in board:
        if c is clip or c.get("file") == clip.get("file") and c.get("posted_at") == clip.get("posted_at"):
            continue
        if not str((c.get("status") or {}).get("youtube") or "").lower().startswith("posted"):
            continue
        if (c.get("file") or "").split("/")[-1] == base or (me and _yt_norm(c.get("caption")) == me):
            return True
    return False


def main():
    # BEFORE the import, not after. engine/main.py reads KT_DATA at module level
    # and creates the directory as it loads, so setting the attribute afterwards
    # is too late - on a runner it tries to mkdir /data and dies read-only.
    os.environ.setdefault("KT_DATA", os.path.join(HERE, "state"))
    os.environ["KT_MEDIA_REMOTE"] = "1"      # videos are release assets, not files
    os.makedirs(os.path.join(HERE, "state"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "media"), exist_ok=True)

    import main as engine                                   # noqa: E402
    import poster                                           # noqa: E402

    # Point the engine at the repository instead of a Railway volume.
    engine.MANIFEST = STATE
    engine.MEDIA = os.path.join(HERE, "media")

    # And at GitHub Releases instead of the Railway media route. Release assets
    # have no folders, so a clip's path becomes its filename with a separator
    # that survives a URL untouched.
    owner = os.environ["GH_REPO"]                # e.g. truewealthformulas/clip-machine
    tag = os.environ.get("MEDIA_TAG", "media")

    def media_url(rel):
        return (f"https://github.com/{owner}/releases/download/{tag}/"
                + rel.replace("/", "--"))
    engine.media_url = media_url

    # DRY RUN. Railway is still live during the changeover, and two schedulers
    # both seeing a clip as due would publish it twice - the duplicate-post
    # failure this project has already paid for. So the new machine proves it
    # can read the state, resolve credentials and reach the media BEFORE it is
    # ever allowed to publish anything.
    dry = os.environ.get("DRY_RUN") == "1"

    man = engine.load()
    if not man.get("clips"):
        log("no clips in state - nothing to do")
        return 0

    # RELEASE A LOCK NOBODY IS HOLDING.
    #
    # 14 Sept 2026, the owner: "today felt like it was less posting". It was: three
    # posts instead of five, and his queue was empty behind them. Two clips -
    # KT_MED/13 and KT_RICH/05 - were carrying posting=True with an empty status
    # and no posted_at, one of them since 8 September.
    #
    # The flag is set just before publishing and cleared by record(). A run that
    # dies in between - a timed-out upload, a cancelled job, a runner killed
    # mid-step - leaves it set, and due_clips() then skips that clip FOREVER.
    # Nothing reports it. The clip is simply never posted again and the day
    # quietly gets shorter, which is exactly what he noticed.
    #
    # A lock is only meaningful while the run holding it is alive. This one is
    # stamped, and anything older than an hour is assumed dead - the job itself
    # times out at 25 minutes, so an hour cannot be a live run.
    freed = 0
    for c in man["clips"]:
        if not c.get("posting") or c.get("posted_at"):
            continue
        t = c.get("posting_at")
        if t and (time.time() - t) < 3600:
            continue                      # a live run really is holding it
        c.pop("posting", None)
        c.pop("posting_at", None)
        c.pop("stale", None)
        c.pop("scheduled_at", None)       # that slot is long past; re-plan it
        freed += 1
        log(f"released a dead posting lock: {c['file']}")
    if freed:
        engine.save(man)

    # MISSED SLOTS ARE RE-PLANNED, NOT LOST (4 Nov 2026). due_clips() marks a
    # clip "stale" when its slot passed by more than STALE_AFTER (GitHub's timer
    # often runs this job late), and plan() never touches a clip that still has
    # a slot - so a stale clip sat in the queue forever. Five did; that is part
    # of why the day had ~3.5 posts instead of 6. Give them a new slot instead.
    # REPLAN_V: bumping it clears every future booking once, so the whole queue
    # is re-planned under new rules (v2: one clip per recording + rest days).
    REPLAN_V = 3       # v3: 5 posts a day (5 Nov 2026)
    replan = (man.get("replan_v") or 1) < REPLAN_V
    cleared = 0
    for c in man["clips"]:
        if c.get("done") or c.get("posted_at") or c.get("posting") or not c.get("scheduled_at"):
            continue
        if c.get("stale") or replan:
            c.pop("stale", None)
            c.pop("scheduled_at", None)
            cleared += 1
    if replan:
        man["replan_v"] = REPLAN_V
    if cleared or replan:
        log(f"re-planning {cleared} clip(s)" + (" (new rules)" if replan else " (missed slots)"))
        engine.save(man)

    fixed = repair_held_but_live(man)
    if fixed:
        engine.save(man)
        log(f"repaired {fixed} platform status(es) that said held but were live")
    try:       # clips that must never post, with the reason (30 Dec 2026)
        held = json.load(open(os.path.join(HERE, "factory", "held_clips.json")))
        n = 0
        for c in man["clips"]:
            if isinstance(held.get(c["file"]), str) and not c.get("done") and not c.get("posted_at"):
                c["done"], c["scheduled_at"] = True, None
                n += 1
        if n:
            engine.save(man)
            log(f"held for good: {n} clip(s) (factory/held_clips.json)")
    except Exception as e:
        log(f"held list skipped: {e}")
    changed = engine.plan(man)
    if changed:
        log(f"scheduled {changed} clip(s)")
    try:
        nf = new_look_first(man, engine)
        if nf:
            log(f"new look first: {nf} clip(s) moved up the queue")
    except Exception as e:
        log(f"new look first skipped: {e}")
    try:
        sw = prime_time(man, engine, poster)
        if sw:
            log(f"prime time: {sw} strong clip(s) moved to the evening slots")
    except Exception as e:
        log(f"prime time skipped: {e}")

    try:
        mf = method_first(man, engine)
        if mf:
            log(f"how-to first: {mf} clip(s) moved to the Instagram hours")
    except Exception as e:
        log(f"how-to first skipped: {e}")
    try:       # clips on hold until a date (being re-cut): {"until": "...", "why": "..."}
        now = engine.now_local().strftime("%Y-%m-%dT%H:%M")
        held = json.load(open(os.path.join(HERE, "factory", "held_clips.json")))
        for c in man["clips"]:
            u = held[c["file"]].get("until", "") if isinstance(held.get(c["file"]), dict) else ""
            if u > now and not c.get("posted_at") and (c.get("scheduled_at") or "")[:16] < u:
                c["scheduled_at"] = c["hold_until"] = u
                engine.save(man)
                log(f"on hold until {u}: {c['file']}")
            elif c.get("hold_until") and c["hold_until"] <= now:
                c.pop("hold_until")
    except Exception as e:
        log(f"timed hold skipped: {e}")

    idxs, moved = engine.due_clips(man)
    if dry:
        import urllib.request
        log(f"DRY RUN - would publish {len(idxs)} clip(s)")
        missing = 0
        for c in man["clips"]:
            if c.get("posted_at") or c.get("done") or not c.get("scheduled_at"):
                continue
            u = media_url(c["file"])
            try:
                r = urllib.request.urlopen(urllib.request.Request(u, method="HEAD"),
                                           timeout=30)
                ok = r.status == 200
            except Exception:
                ok = False
            if not ok:
                missing += 1
                log(f"  MEDIA MISSING: {c['file']}")
        log(f"credentials visible: " + ", ".join(
            k for k in ("IG_ACCESS_TOKEN", "FB_ACCESS_TOKEN", "YT_REFRESH_TOKEN",
                        "TT_REFRESH_TOKEN", "AR_IG_ACCESS_TOKEN")
            if os.environ.get(k)))
        log(f"scheduled clips whose media is unreachable: {missing}")
        for i in idxs:
            log(f"  would post now: {man['clips'][i]['file']}")
        return 1 if missing else 0
    if moved:
        log(f"pushed {moved} clip(s) past the spacing gap")
    # QUIET HOURS (26 Nov 2026, the owner: "maybe we are posting a lot at the
    # same time"). After the queue ran dry and refilled, the clips that were
    # overdue went out back to back through the night - ten TikTok drafts
    # between 00:04 and 10:29 on 26 Nov. Nothing posts between KT_QUIET_FROM
    # and KT_QUIET_TO (local); overdue clips wait for the day, not the night.
    if idxs and not dry:
        hr = engine.now_local().hour
        qf, qt = int(os.environ.get("KT_QUIET_FROM", "23")), int(os.environ.get("KT_QUIET_TO", "7"))
        if (hr >= qf or hr < qt) if qf > qt else (qf <= hr < qt):
            log(f"quiet hours ({qf}:00-{qt}:00) - {len(idxs)} clip(s) wait for the morning")
            idxs = []
    # INSTAGRAM BACKFILL (18 Dec 2026, owner: "yes do that"). 94 clips went to
    # Facebook/YouTube but were held on Instagram, and a clip with posted_at is
    # never looked at again - so on days the factory made nothing, nothing
    # posted. When nothing new is due, send ONE held clip to Instagram only
    # (new react format first), inside the same daily cap and gap.
    if not idxs and not dry and os.environ.get("IG_BACKFILL", "1") == "1" \
            and "instagram" in poster.ENABLED:
        try:
            pick = ig_backfill_pick(man)
        except Exception as e:
            pick = None
            log(f"instagram backfill skipped: {e}")
        if pick is not None:
            c = man["clips"][pick]
            c["retry_only"] = ["instagram"]
            c["ig_backfill"] = True
            c["done"] = False
            idxs = [pick]
            log(f"instagram backfill: {c['file']}")
    if not idxs:
        engine.save(man)
        log("nothing due this run")
        return 0

    for i in idxs:
        man["clips"][i]["posting"] = True
        man["clips"][i]["posting_at"] = int(time.time())
    engine.save(man)

    for i in idxs:
        clip = dict(engine.load()["clips"][i])
        path = os.path.join(engine.MEDIA, clip["file"])
        if not os.path.exists(path):
            # The bytes live in the release, not the repository. Fetch just the
            # one file that is about to be posted; a checkout carrying three
            # gigabytes of video on every run would be its own kind of waste.
            log(f"fetching {clip['file']}")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            import urllib.request
            try:
                urllib.request.urlretrieve(media_url(clip["file"]), path)
            except Exception as e:
                log(f"  could not fetch: {e}")
                continue
        # INSTAGRAM LIMIT, CHECKED AGAINST THE BOARD (26 Oct 2026). The counter
        # file in poster.py did not hold on the runner - six reels on 25 Oct and
        # two an hour apart overnight. This second gate counts what the board
        # itself says went to Instagram today, so it cannot drift.
        only = clip.get("retry_only")
        held = None
        cap = int(os.environ.get("IG_PER_DAY", "3") or 0)
        if cap > 0 and not only and "instagram" in poster.ENABLED:
            from datetime import datetime
            now = engine.now_local()
            today = now.strftime("%Y-%m-%d")
            ig = ig_times_today(engine.load()["clips"], today)
            last = max(ig) if ig else ""
            gap_h = float(os.environ.get("IG_MIN_GAP_H", "4"))
            mins = ((now.replace(tzinfo=None) - datetime.strptime(last[:16], "%Y-%m-%dT%H:%M"))
                    .total_seconds() / 60) if last else 1e9
            if not ig_window_ok(now):
                held = "held - Instagram reels go out 7 am - 1 pm New York (best hours)"
            elif len(ig) >= cap:
                held = f"held - Instagram limited to {cap} a day while under review"
            elif ig_prime_hold(ig, now, cap):
                held = "held - last Instagram spot saved for 7-10 pm New York"
            elif mins < gap_h * 60:
                held = f"held - Instagram spaced {gap_h:g}h apart while under review"
            log(f"instagram gate: {len(ig)} today, last {last or '-'}, "
                + (held or "allowed"))
            if held:
                only = [p for p in poster.ENABLED if p != "instagram"]
        # FLAGGED SOURCE -> NOT ON META (26 Oct 2026). Instagram flagged every
        # clip cut from two recordings (factory/flagged_sources.json). Clips from
        # them still in the queue skip Instagram and Facebook; TikTok and YouTube
        # still get them.
        meta_held = None
        try:
            flagged = {k for k in json.load(open(os.path.join(HERE, "factory", "flagged_sources.json")))
                       if not k.startswith("_")}
            series = json.load(open(os.path.join(HERE, "factory", "kt_series.json")))
            brand = clip["file"].split("/", 1)[0]
            srcs = {str(v.get("source", ""))[:-4] for v in series.values() if v.get("brand") == brand}
            if srcs & flagged and not clip.get("retry_only"):
                meta_held = "held - this source was flagged by Instagram (rights match)"
                only = [p for p in (poster.ENABLED if only is None else only) if p not in ("instagram", "facebook")]
                log(f"flagged source {sorted(srcs & flagged)}: skipping Instagram and Facebook")
        except Exception as e:
            log(f"flagged-source check skipped: {e}")
        # YOUTUBE + FACEBOOK: FEWER, NEVER TWICE (8 Nov 2026). Both went to ~0
        # views from 24 Oct: 229 Shorts in four weeks, the same reel uploaded up
        # to three times, the same footage other pages post. So each gets
        # YTFB_PER_DAY (default 3; owner 8 Nov: "3 a day") a day, YTFB_MIN_GAP_H apart, and a repost
        # (repost_of) never goes to them again - it was already there once.
        side_held = {}
        ycap = int(os.environ.get("YTFB_PER_DAY", "3") or 0)
        if ycap > 0 and not clip.get("retry_only"):
            from datetime import datetime
            now = engine.now_local()
            today = now.strftime("%Y-%m-%d")
            board = engine.load()["clips"]
            for plat in ("youtube", "facebook", "tiktok"):
                # 18 Nov 2026, the owner: "Let's post 10 times in YouTube reels".
                # YouTube gets its own cap (YT_PER_DAY, default 10) and a short
                # gap; Facebook keeps 3 a day, 5 h apart.
                if plat == "youtube":
                    cap = int(os.environ.get("YT_PER_DAY", "10") or 0)
                    gap = float(os.environ.get("YT_MIN_GAP_H", "0.5"))
                elif plat == "tiktok":
                    # 26 Nov 2026: TikTok gets FEWER, SPACED drafts - TT_PER_DAY
                    # (default 4), TT_MIN_GAP_H (default 3) apart, so each one
                    # gets its own test audience instead of fighting the last.
                    cap = int(os.environ.get("TT_PER_DAY", "4") or 0)
                    gap = float(os.environ.get("TT_MIN_GAP_H", "3"))
                    if cap <= 0:
                        continue
                else:
                    cap = ycap
                    gap = float(os.environ.get("YTFB_MIN_GAP_H", "5"))
                if plat not in poster.ENABLED:
                    continue
                if clip.get("repost_of") and plat != "tiktok":
                    side_held[plat] = f"held - repost, already on {plat.title()} once"
                    continue
                ok_word = ("posted", "in your tiktok inbox", "sent to buffer") if plat == "tiktok" else ("posted",)
                done = [c.get("posted_at") or "" for c in board
                        if str((c.get("status") or {}).get(plat) or "").lower().startswith(ok_word)
                        and (c.get("posted_at") or "").startswith(today)]
                if plat == "tiktok":   # 7 Dec: backlog fills count toward the TikTok cap
                    done += [str(c.get("tt_extra_at")) for c in board
                             if c.get("tt_extra") == "sent" and str(c.get("tt_extra_at") or "").startswith(today)]
                last = max(done) if done else ""
                mins = ((now.replace(tzinfo=None) - datetime.strptime(last[:16], "%Y-%m-%dT%H:%M"))
                        .total_seconds() / 60) if last else 1e9
                if len(done) >= cap:
                    side_held[plat] = f"held - {plat.title()} limited to {cap} a day"
                elif mins < gap * 60:
                    side_held[plat] = f"held - {plat.title()} spaced {gap:g}h apart"
                elif plat == "youtube" and _yt_dupe(clip, board):
                    # 26 Dec 2026: Studio showed the same Short uploaded twice
                    # (19-20 Dec). Never the same clip or the same hook twice.
                    side_held[plat] = "held - already on YouTube (same clip or same title)"
                elif plat == "youtube" and now.strftime("%H:%M") < os.environ.get("YT_EARLIEST", "00:00"):
                    side_held[plat] = "held - YouTube posts in the evening prime time"
                elif (plat == "youtube" and int(clip.get("react_v") or 0) and os.environ.get("YT_AVATAR", "0") != "1"
                      and not clip.get("yt_wide") and clip.get("ig_look") != "wide"):
                    # 31 Dec 2026, owner: YouTube gets normal videos only, no avatar.
                    side_held[plat] = "held - YouTube only gets videos without the avatar"
                elif (plat == "youtube" and os.environ.get("YT_NEED_REACT") == "1"
                      and int(clip.get("react_v") or 0) < 2
                      and any(int(c.get("react_v") or 0) >= 2 and not (c.get("status") or {}).get("youtube")
                              and not c.get("done") and c.get("file") != clip.get("file") for c in board)):
                    # 26 Dec 2026, owner "yes do all": YouTube only gets the avatar
                    # version (our face + reaction + white-box title = original content).
                    side_held[plat] = "held - YouTube waits for the avatar version"
                elif plat == "youtube" and os.environ.get("YT_PICK_STORIES", "1") == "1" and not clip.get("yt_wide"):
                    # 11 Dec 2026: YouTube keeps its spots for story clips with a
                    # full-screen short cut, while enough slots are left today.
                    weak = []
                    if poster.story_score(clip.get("caption") or "") < int(os.environ.get("YT_MIN_STORY", "2")):
                        weak.append("no story")
                    if not (clip.get("yt_file") or clip.get("tiktok_file")):
                        weak.append("no full-screen cut")
                    if weak:
                        hm = now.strftime("%H:%M")
                        left = sum(1 for t in os.environ.get("KT_SLOTS", "").split(",")
                                   if t.strip() and t.strip() > hm)
                        # 15 Dec 2026: only wait when a stronger clip is really queued
                        # (the 4-day check found YouTube held almost every clip).
                        minst = int(os.environ.get("YT_MIN_STORY", "2"))
                        better = [c for c in board
                                  if c.get("file") != clip.get("file")
                                  and not (c.get("status") or {}).get("youtube")
                                  and (c.get("yt_file") or c.get("tiktok_file"))
                                  and poster.story_score(c.get("caption") or "") >= minst]
                        if better and left >= cap - len(done):
                            side_held[plat] = ("held - YouTube saves its spot for a stronger clip ("
                                               + ", ".join(weak) + ")")
            if side_held:
                only = [p for p in (poster.ENABLED if only is None else only) if p not in side_held]
                log(f"youtube/facebook gate: {side_held}")
        # HELD EVERYWHERE -> WAIT (21 Dec 2026). An empty list used to mean "no
        # filter", so a clip held on all four platforms went out on all four
        # (9 TikTok, 8 Facebook, 7-8 YouTube a day on 19-20 Dec, recorded as
        # "held"). Now it keeps its place and goes out tomorrow at the same time.
        if only is not None and not [p for p in only if p in poster.ENABLED]:
            from datetime import timedelta
            m2 = engine.load()
            c2 = m2["clips"][i]
            c2.pop("posting", None)
            c2.pop("posting_at", None)
            c2["scheduled_at"] = (engine.now_local().replace(tzinfo=None)
                                  + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
            engine.save(m2)
            log(f"{clip['file']}: held on every platform - moved to {c2['scheduled_at']}")
            continue
        result, links = poster.publish(
            clip, path, media_url(clip["file"]), only=only)
        for plat, why in side_held.items():
            result[plat] = why
        if held:
            result["instagram"] = held
        if meta_held:
            result["instagram"] = result["facebook"] = meta_held
        m2 = engine.load()
        engine.record(m2, i, result, links)
        engine.save(m2)
        log(f"{clip['file']}: {result}")
    return 0


def repair_held_but_live(man):
    """21 Dec 2026: clips the limit bug posted while recording "held". A link
    for the platform means it is live: mark it posted, so the Instagram backfill
    and the TikTok backlog never send it twice."""
    n = 0
    for c in man["clips"]:
        st, links = c.get("status") or {}, c.get("links") or {}
        for p, v in list(st.items()):
            if str(v).startswith("held") and links.get(p):
                st[p] = "posted"
                n += 1
        if links.get("tiktok") and c.get("tt_extra") == "ready":
            c["tt_extra"] = "already live"
            n += 1
    return n


def new_look_first(man, engine):
    """NEW LOOK GOES FIRST (27 Dec 2026, the owner: "love it lets go live"). Clips
    made with the white-box title and the new avatar (react["title"] is set) take
    the earliest booked slots; the older clips keep the later ones, in order.
    Only clips booked at least 20 minutes ahead move. KT_NEW_FIRST=0 turns it off."""
    from datetime import timedelta
    if os.environ.get("KT_NEW_FIRST", "1") != "1":
        return 0
    soon = (engine.now_local().replace(tzinfo=None) + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M")
    idx = [i for i, c in enumerate(man["clips"])
           if (c.get("scheduled_at") or "")[:16] > soon and not c.get("posted_at")
           and not c.get("done") and not c.get("posting") and not c.get("retry_only")]
    if not idx:
        return 0
    idx.sort(key=lambda i: man["clips"][i]["scheduled_at"])
    slots = [man["clips"][i]["scheduled_at"] for i in idx]
    isnew = lambda i: isinstance(man["clips"][i].get("react"), dict) and bool(man["clips"][i]["react"].get("title"))  # noqa: E731
    order = [i for i in idx if isnew(i)] + [i for i in idx if not isnew(i)]
    moved = 0
    for i, t in zip(order, slots):
        if man["clips"][i]["scheduled_at"] != t:
            man["clips"][i]["scheduled_at"] = t
            moved += 1
    if moved:
        engine.save(man)
    return moved


def prime_time(man, engine, poster):
    """STRONGEST CLIPS AT 7-9:59 PM (18 Dec 2026, owner: "yes"). Reels get most
    of their reach in the first hours, and the evening is when the most people
    scroll. Within each day, the clips not yet posted swap times so the ones
    with the strongest hooks take that day's evening slots. Only clips booked
    at least 20 minutes ahead move, and only within their own day."""
    from datetime import timedelta
    lo, hi = os.environ.get("KT_PRIME", "19:00-21:59").split("-")
    now = engine.now_local().replace(tzinfo=None)
    soon = (now + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M")

    def strength(c):
        return poster.story_score(c.get("caption") or "") + (1 if c.get("react_v") else 0)

    days = {}
    for i, c in enumerate(man["clips"]):
        sa = (c.get("scheduled_at") or "")[:16]
        if not sa or sa <= soon or c.get("posted_at") or c.get("done") or c.get("posting") \
                or c.get("retry_only"):
            continue
        days.setdefault(sa[:10], []).append(i)
    moved = 0
    for d, idxs in days.items():
        if len(idxs) < 2:
            continue
        times = sorted(man["clips"][i]["scheduled_at"][:16] for i in idxs)
        prime = [t for t in times if lo <= t[11:16] <= hi]
        if not prime:
            continue
        rest = [t for t in times if t not in prime]
        ranked = sorted(idxs, key=lambda i: -strength(man["clips"][i]))
        want = dict(zip(ranked, prime + rest))
        for i, t in want.items():
            if man["clips"][i]["scheduled_at"][:16] != t:
                man["clips"][i]["scheduled_at"] = t
                moved += 1
    if moved:
        engine.save(man)
    return moved


METHOD = re.compile(r"\bhow to\b|^\W*how\b|\bmethods?\b|\bsteps?\b|\bformula\b|\btechnique|\brules?\b|\brecipe\b|"
                    r"\bexercise\b|\bmanifest\b", re.I)


def is_method(c, hooks={}):
    """Does this clip teach something you can do? Read from the title, the hook and the first caption line."""
    if not hooks:
        hooks["-"] = ""
        for v in json.load(open(os.path.join(HERE, "factory", "kt_series.json"))).values():
            for k in v.get("clips", []):
                hooks[(v.get("brand"), k.get("slug"))] = " ".join(k.get("hook") or [])
    brand, name = c["file"].split("/", 1)
    slug = re.sub(r"^\d+_(?:\d+_)?|_\d+s\.mp4$", "", name)
    r = c.get("react") if isinstance(c.get("react"), dict) else {}
    lines = [str(r.get("title") or ""), str(r.get("hook") or ""), hooks.get((brand, slug), ""),
             (c.get("caption") or "").strip().split("\n")[0]]
    return any(METHOD.search(x) for x in lines)


def method_first(man, engine):
    """HOW-TO CLIPS TAKE THE INSTAGRAM HOURS (30 Dec 2026, owner: "yes"). The giant reels
    on the big Kevin fan pages teach a method. Each such clip swaps places with the
    clip holding the next slot inside IG_WINDOWS. Only slots 20+ minutes ahead move."""
    from datetime import datetime, timedelta
    soon = (engine.now_local().replace(tzinfo=None) + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M")
    idx = [i for i, c in enumerate(man["clips"])
           if (c.get("scheduled_at") or "")[:16] > soon and not c.get("posted_at") and not c.get("done")
           and not c.get("posting") and not c.get("retry_only") and int(c.get("react_v") or 2) >= 2
           and not c.get("hold_until")]
    idx.sort(key=lambda i: man["clips"][i]["scheduled_at"])
    morning = [i for i in idx if ig_window_ok(datetime.strptime(man["clips"][i]["scheduled_at"][:16], "%Y-%m-%dT%H:%M"))]
    waiting = [i for i in idx if i not in morning and is_method(man["clips"][i])]
    free = [i for i in morning if not is_method(man["clips"][i])]
    moved = 0
    for i, j in zip(waiting, free):
        a, b = man["clips"][i], man["clips"][j]
        a["scheduled_at"], b["scheduled_at"] = b["scheduled_at"], a["scheduled_at"]
        moved += 1
    if moved:
        engine.save(man)
    return moved


def ig_prime_hold(ig, now, cap):
    """21 Dec 2026, owner yes: Instagram's 3 daily spots were all used by
    mid-afternoon, so prime time (7-10 pm New York) was never tested. Before
    7 pm, the LAST spot of the day waits for the evening unless a reel already
    went out in prime time today."""
    if os.environ.get("IG_SAVE_PRIME", "1") != "1" or cap < 2:
        return False
    lo, hi = os.environ.get("KT_PRIME", "19:00-21:59").split("-")
    hm = now.strftime("%H:%M")
    in_prime = [t for t in ig if lo <= t[11:16] <= hi]
    return len(ig) == cap - 1 and hm < lo and not in_prime


def ig_window_ok(now):
    """28 Dec 2026, owner yes: by real Instagram post time (ig_posted_at), every hit
    went out 7-11:30 am New York (one trait 1,250 at 7:14, beaker 818 at 11:27,
    DNA beliefs 535 at 11:24); 6-11 pm reels got 75-176. Reels only in IG_WINDOWS."""
    w = os.environ.get("IG_WINDOWS", "").strip()
    if not w:
        return True
    hm = now.strftime("%H:%M")
    for part in w.split(","):
        try:
            lo, hi = part.strip().split("-")
        except ValueError:
            continue
        if lo <= hm <= hi:
            return True
    return False


def ig_times_today(clips, today):
    """When Instagram got a reel today: new clips (posted_at) and backfills (ig_posted_at)."""
    out = []
    for c in clips:
        if (c.get("status") or {}).get("instagram") != "posted":
            continue
        # 28 Dec 2026: one reel per clip. A clip with ig_posted_at was counted twice
        # (posted_at too), so Instagram stopped at 4 reels on 27 Dec instead of 5.
        t = c.get("ig_posted_at") or c.get("posted_at") or ""
        if t.startswith(today):
            out.append(t)
    return out


def ig_backfill_pick(man):
    """One already-posted clip Instagram never got, if the cap and gap allow it now."""
    from datetime import datetime
    import main as engine                 # main() already put engine/ on sys.path
    hr = engine.now_local().hour
    qf, qt = int(os.environ.get("KT_QUIET_FROM", "23")), int(os.environ.get("KT_QUIET_TO", "7"))
    if (hr >= qf or hr < qt) if qf > qt else (qf <= hr < qt):
        return None
    now = engine.now_local()
    if not ig_window_ok(now):
        return None
    today = now.strftime("%Y-%m-%d")
    cap = int(os.environ.get("IG_PER_DAY", "3") or 0)
    gap_h = float(os.environ.get("IG_MIN_GAP_H", "4"))
    ig = ig_times_today(man["clips"], today)
    if cap > 0 and (len(ig) >= cap or ig_prime_hold(ig, now, cap)):
        return None
    if ig:
        last = datetime.strptime(max(ig)[:16], "%Y-%m-%dT%H:%M")
        if (now.replace(tzinfo=None) - last).total_seconds() < gap_h * 3600:
            return None
    if any(c.get("posting") or c.get("retry_only") for c in man["clips"]):
        return None
    flagged = {k for k in json.load(open(os.path.join(HERE, "factory", "flagged_sources.json")))
               if not k.startswith("_")}
    series = json.load(open(os.path.join(HERE, "factory", "kt_series.json")))
    bad_brands = {v.get("brand") for v in series.values()
                  if str(v.get("source", ""))[:-4] in flagged}
    cands = []
    for i, c in enumerate(man["clips"]):
        st = str((c.get("status") or {}).get("instagram") or "")
        if c.get("dropped") or not c.get("posted_at") or "flagged" in st:
            continue
        if c.get("react_v") and int(c.get("react_v") or 0) < 2:
            continue                     # 22 Dec 2026: old-avatar reels never post (owner)
        if st and not (st.startswith("held") or st.startswith("could not fetch")):
            continue
        if c["file"].split("/", 1)[0] in bad_brands:
            continue
        if "__coverP" not in str(c.get("cover") or ""):
            continue                     # 31 Dec 2026 (owner: "no cover"): its club cover comes first
        cands.append((1 if c.get("react_v") else 0, 1 if is_method(c) else 0, c.get("scheduled_at") or "", i))
    return max(cands)[-1] if cands else None


if __name__ == "__main__":
    sys.exit(main())
