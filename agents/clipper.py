#!/usr/bin/env python3
"""AGENT 1 - the clipper.

Keeps the posting queue full. The factory already downloads Kevin's episodes
(HD, encrypted) and transcribes them; the one step that needed a human was
choosing WHICH moments become clips. This agent does that step:

  1. How many clips are queued? Target: TARGET_DAYS x POSTS_PER_DAY (7 x 5 = 35).
  2. Waits if a plan it wrote is still being built (no pile-up, no loop).
  3. Picks transcribed episodes that have no plan yet.
  4. Reads each transcript and asks Claude for 6-9 stand-alone clips
     (hook, caption, exact cut times) following agents/AGENT_RULES.md.
  5. Hands every clip to AGENT 2 (reviewer.py) - only approved clips survive.
  6. Writes factory/plans/<key>.json with ITS OWN brand folder per episode, so
     the scheduler can mix episodes and reach 5 posts a day (max 2 per folder).

The factory then renders, checks edges/captions/1080p, and queues the clips.

    python agents/clipper.py [--dry] [--max-episodes N]
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C      # noqa: E402
import offers as O      # noqa: E402
import reviewer as R    # noqa: E402

POSTS_PER_DAY = int(os.environ.get("POSTS_PER_DAY", "3"))
TARGET_DAYS = int(os.environ.get("TARGET_DAYS", "7"))
MAX_EPISODES = int(sys.argv[sys.argv.index("--max-episodes") + 1]) if "--max-episodes" in sys.argv \
    else int(os.environ.get("MAX_EPISODES_PER_RUN", "3"))
PENDING_GRACE_H = 3           # a factory build takes ~40 min; a plan still not built after 3h produced nothing and must not block
# ONE CLIP PER EPISODE (4 Nov 2026): Instagram shows the first clip from a
# recording and buries the rest (0-6 views vs 100-180), so each episode now
# gives ONE clip - the best one - and more episodes are planned instead.
KEEP_PER_EPISODE = int(os.environ.get("KEEP_PER_EPISODE", "1"))
CLIPS_PER_EPISODE = KEEP_PER_EPISODE   # what we expect on average, for the deficit maths
DRY = "--dry" in sys.argv
# TEST MODE: plans are rendered and checked but never posted (CLAUDE.md step 5).
# Turned on for the first run so the owner can watch the clips before they go live.
TEST = os.environ.get("AGENT_TEST_PLANS", "0") == "1" or "--test" in sys.argv

SYSTEM = """You are the clip editor for The Success Club, a channel that shares Kevin
Trudeau's teaching (with his permission) as short vertical videos. You read a full
episode transcript and choose the moments that will perform as stand-alone Shorts/Reels.

Follow the rulebook exactly. Above all:
- the transcript is ONE SENTENCE PER LINE: "[start-end] sentence". A clip is a run
  of consecutive lines. "in" MUST be the start time of its first line and "out" MUST
  be the end time of its last line - copy them exactly, never invent times.
- each clip STANDS ALONE: the first line sets up the idea (never a line starting
  with And / But / So / Because / That / Which / It / This that depends on what came
  before), and the last line is the payoff (the punchline / the lesson). Never end
  on a setup, a list in progress, or a question that is answered later.
- 20 to 45 seconds each (a complete method: up to 55), and 25-35 is best for the rest (28 Dec 2026: TikTok stops most videos
  at ~150 views because people don't watch to the end; our top reels were watched
  20-38 seconds). Start ON Kevin's strongest sentence, end right after the payoff,
  and never cut the vital part of the lesson to make it shorter. Prefer methods,
  stories, step-by-step teaching, memorable lines.
- WHAT OUR BEST REELS SHARE (15 Oct 2026 - 314/327 views vs ~1 for the rest):
  a PARADOX or a DIRECT QUESTION to the viewer as the caption's first line
  ("Every word he said was true. He still wasn't honest." / "Is there only one
  person on the planet meant for you?" / "Paying on time may not be enough for
  your credit score."), a surprise that flips common sense, and LOVE/RELATIONSHIPS
  or a money rule people get wrong as the topic. Write every first line that way.
- KEVIN TRUDEAU MUST BE THE ONE TALKING. Some episodes are interviews or other
  people teaching his ideas; the transcript does not say who speaks. Only use
  runs of lines that are clearly Kevin himself (first person about his own life,
  his books, "I" stories) - never the host's questions or a guest's answer.
  Every clip is also face-checked after rendering and dropped if it is not him.
- EMOTION DECIDES (21 Oct 2026, the owner, applying Kevin's own rule: "every
  decision you have ever made is based on emotion, and if you transfer that
  emotion to the person listening you can motivate them"). Stopping the scroll,
  watching to the end, commenting and following are all decisions, so:
  * choose moments where Kevin FEELS something and you can hear it - anger at
    a lie, pride in a comeback, fear of being broke, love, a story with stakes -
    over calm explanation. A clip that teaches without feeling is the last pick.
  * the hook names a FEELING or a desire the viewer already has (fear, regret,
    pride, being lied to, wanting more) - not a topic label.
  * the caption's first line makes the viewer feel it first, in plain words,
    before any explanation ("You were told debt is normal. It was never normal.").
  * the closing question asks about THEIR life and feeling ("When did you last
    feel completely sure of yourself?"), never a quiz about the clip.
- skip ads, product pitches, phone numbers, calls to buy, intros/outros, and anything
  whose main point is health/medical, or a promise of money to the viewer.
- MONEY HOOKS WITH TENSION WIN ON TIKTOK (28 Oct 2026, TikTok analytics - our
  top videos: "Mortgages Are a Scam (Do This Instead)" 460, "What's Blocking Your
  Path to Wealth?" 537, "They Are in Control" 538, "...Looking for the Gold" 570;
  calm hooks like "Why Your Voice Shapes Your Mind" sit far below). So:
  * pick MONEY / WEALTH / CONTROL / "what they don't tell you" moments FIRST -
    at least 6 of the clips - then success and mindset, then the rest.
  * the hook is a BOLD CLAIM, an ENEMY or a SECRET, plus a promise of the answer:
    "Mortgages Are a Scam", "What Banks Never Explain", "Why The Rich Never
    Save Money", "Stop Doing This With Your Paycheck", "The Debt Trap Nobody
    Explains". A "(Do This Instead)"-style payoff is good when the clip gives it.
  * ONLY what Kevin actually says in that clip - the hook may sharpen his words,
    never invent a claim, never promise the viewer money or income.
- NEW HOOK STYLE (9 Dec 2026, owner approved; copied from the Kevin fan page whose
  reels reach 284k-672k views): a BIG PROMISE in 2-6 words, often with a number or a
  time, or a curiosity word (secret, rule, revealed). Shorter is better - one strong
  idea the viewer wants. Examples: "Manifest Anything", "How To Think Like A
  Billionaire", "Kevin's 3-Step Money Rule", "How The Mind Works In 60 Sec", "The
  Secret Rule Of The Wealthy", "Attract Money In 4 Steps". Still ONLY what Kevin says
  in the clip; never an income promise ("$100,000 a week, no work" is banned), never
  fake urgency.
- #1 RULE - THE "ONE TRAIT" HOOK (21 Dec 2026, our own Instagram numbers, owner:
  "our mission is to go viral"). Our best reel by far - 1,243 views, 66 likes, 33
  saves, 17 shares, people watched 20 s of 32 s (normal: ~130 views, 6-9 s) - was
  "Only one trait was shared by 100 percent of history's success titans."
  It wins because it is a SURPRISING, SPECIFIC FACT (a number, "only one", "every",
  "100 percent", "nobody", a named famous person) that hides a SECRET the clip then
  reveals. So, for every clip:
  * pick moments where Kevin states such a fact or reveals "the one thing" -
    research, a famous name, a number, a list he counts down - FIRST, before others.
  * the caption's FIRST LINE follows that pattern in Kevin's own facts:
    "Only one trait was shared by 100 percent of history's success titans." /
    "Every millionaire Kevin met did this one thing before 8 a.m." /
    "Nobody taught you the one money rule the Rockefellers lived by."
    Never invent the number or the fact - it must be what Kevin says in the clip.
  * the clip OPENS on Kevin saying the surprising line or the question it answers
    (first 3 seconds decide the watch), and ends right after the reveal.
  * 25-35 seconds is the sweet spot; the winner was 32 s.
- #1 RULE FROM NOW ON - TEACH A METHOD (30 Dec 2026, owner: "we want to be really viral
  like this account"). We read the public numbers of the two Kevin fan pages that go
  viral. Their normal reels get only 400-800 views. Their giants are nearly all ONE kind:
  "How to shut off your mind" (489,000 views, 53 s, 4,591 sends), "How the Universe
  works, explained in 75 sec" (793,000), "Manifest Anything" (498,000), a named method
  "(The 70x7 method)" (340,000, 7,759 sends). People SEND and SAVE a method they can use
  tonight; they only scroll past an opinion. So:
  * at least HALF of the clips you give must be Kevin teaching something the viewer can
    DO or finally UNDERSTAND: a technique, steps, an exercise, a named method, "how X
    works". Look first for: quieting the mind, thoughts, focus, the subconscious,
    manifesting, attention, asking, goals written down, attraction, confidence.
  * give those clips a plain "How To ..." / "How ... Works" / "The ... Method" hook that
    says exactly what they will get ("How To Quiet Your Mind"). Never a vague title.
  * the first sentence names the problem everybody has ("You know that little voice in
    your head that never stops?"), then the method, then why it works.
  * a full method may run up to 55 seconds; never cut a step out to be shorter.
  * calm and focus are fine as a topic; curing, treating or any medical claim is not.
- hooks: max 6 words (plus an optional short "(Do This Instead)"), max 2 lines,
  Title Case. A bold statement may start with any word; a question starts with
  How/Why/What/When. No full stop. Never a riddle. EVERY hook carries one high-interest word:
  Money, Rich, Wealth, Success, Credit, Debt, Business, Mind, Habits, Secret, Love,
  Relationships, Health, Energy, Happiness, Freedom, Confidence, Goals, Fear.
  ("Health" names the topic only - never a cure, disease, weight or medical claim.)
- prefer moments ABOUT those topics: money, success, wealth, credit/debt, mindset and
  habits, love and relationships, healthy living habits. People stop for these.
- PREFER CONTRARIAN, DEBATE-STARTING MOMENTS (15 Oct 2026, from the fan page that
  does this best: its two top reels by far were "a mortgage is a racket" and "your
  house is too big" - 160-227 likes and 57 comments, vs ~10 for plain advice). Look
  for Kevin saying something most people believe is wrong, or telling a concrete
  story with a person, a place and a number. At least half the clips must be one
  of these. A comment section that argues is what makes Instagram show a reel.
- captions: the FIRST LINE is a scroll-stopping hook (40-90 characters, a promise or
  tension the clip pays off; never "Ad", never "Kevin Trudeau on"). Best: a concrete
  scene or Kevin's bold claim in plain words ("1,200 square feet. Four people. One
  bathroom." / "A mortgage is a racket."). The paragraphs RETELL the clip's story or
  argument in simple sentences, with Kevin in the third person ("Kevin Trudeau says..."). Then 2-4 short
  paragraphs separated by blank lines, ending with ONE question to the viewer. The
  LAST line is hashtags starting with #ad, e.g. "#ad #mindset #success". 300-700
  characters. No links, no @handles, no "comment X", no money amounts.

Reply with JSON only, no commentary:
{"topic": "ONE_WORD_TOPIC_IN_CAPS",
 "clips": [{"slug": "lowercaseletters", "in": 123.4, "out": 170.2,
            "hook": ["Line One", "Line Two"],
            "caption": "Hook line...\\n\\n...\\n\\n#ad #mindset", "cta_kind": "offer" or "question"}]}
Give 10 to 12 clips - the reviewer is strict and usually keeps about a third, so offer only moments you are sure stand alone. Alternate cta_kind: about one "offer" for every two "question"."""


def want_clips(man):
    return TARGET_DAYS * POSTS_PER_DAY - len(C.queued(man))


def pending_plans():
    done = C.done_plans()
    return [k for k in C.plan_files() if k not in done and C.plan_age_hours(k) < PENDING_GRACE_H]


MAX_PASSES = int(os.environ.get("CLIPPER_MAX_PASSES", "4"))
MAX_PASSES_HOT = int(os.environ.get("CLIPPER_MAX_PASSES_HOT", "10"))
HOT = re.compile(r"money|rich|wealth|million|billion|success|credit|debt|business|side hustle|mind|habit|"
                 r"luck|adversity|tough times|goal|time|winning|stuck|memory|remember|shark tank|"
                 r"manifest|wish|letting go|losers|crypto|bitcoin|marketing|books|meditat|subconscious|thoughts|"
                 r"focus|universe|attract|vibration|how to|method|steps", re.I)
COLD = re.compile(r"alien|brotherhood|secret societ|ritual|prayer|pray|karma|elite|dna|curse|"
                  r"health|supplement|arter|depress|biohack|young & fit|government|"
                  r"control|program you|banned|censored|exposes|disclosure", re.I)


SPOKEN_HEALTH = re.compile(r"\bcancer|\btumou?r|\bdiabet|\bdiseases?\b|\bcure[sd]?\b|\bchemo|\bherpes\b|(?<!great )\bdepress(ed|ion)\b|"
                           r"\banti-?depress|\blithium\b|\bmedications?\b|\bdrug compan|\bpharma|\billness|\bdeficienc", re.I)

# 30 Dec 2026: the reels that explode on the big fan pages teach a method.
METHOD = re.compile(r"\bhow\b|\bmethod\b|\bsteps?\b|\bformula\b|\btechnique\b|\bmanifest\b", re.I)


def used_ranges(vid):
    """[(in, out), ...] already planned from this episode, by any plan."""
    out = []
    for k in C.plan_files():
        try:
            p = C.load_plan(k)
        except Exception:
            continue
        if p.get("source", "")[:-4] != vid:
            continue
        out += [(float(c["in"]), float(c["out"])) for c in p.get("clips", []) if "in" in c]
    return sorted(out)


def passes(vid):
    n = 0
    for k in C.plan_files():
        try:
            n += C.load_plan(k).get("source", "")[:-4] == vid
        except Exception:
            pass
    return n


# EPISODES INSTAGRAM FLAGGED (26 Oct 2026). Every reel Instagram marked as
# "duplicate content or content you don't have the rights to" came from two
# recordings, so nothing new is planned from them. factory/flagged_sources.json.
try:
    FLAGGED = {k for k in json.load(open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "factory", "flagged_sources.json"))) if not k.startswith("_")}
except Exception:
    FLAGGED = set()


def candidates(idx):
    """Episodes to plan: never-planned ones first, then MORE PASSES on planned ones.

    19 Oct 2026: the queue ran dry. Each episode was planned once and gave ~3
    clips, while a 30-80 minute episode holds many more moments; with Rumble
    blocking new downloads there was nothing left to cut. An episode now gets up
    to MAX_PASSES plans, each told which minutes are already used.
    """
    planned = C.planned_sources()
    out = []
    for vid, e in idx.items():
        if e.get("status") != "stocked" or e.get("test") or not e.get("transcript"):
            continue
        title = e.get("title", "")
        # 20 Nov 2026: the episodes left unplanned were aliens, the Brotherhood,
        # prayer and health shows - 30+ clips a run were thrown out for the
        # rules. Those titles are not read any more; the success and money
        # episodes get more passes instead (owner: "fresh success and money").
        if COLD.search(title) and not HOT.search(title):
            continue
        cap = MAX_PASSES_HOT if HOT.search(title) else MAX_PASSES
        if vid in planned and (passes(vid) >= cap
                               or float(e.get("duration", 0)) < 20 * 60):
            continue
        if e.get("height", 1080) < 1080:
            continue
        if vid in FLAGGED:                     # Instagram rights match (26 Oct 2026)
            continue
        out.append((vid, e))
    # Best transcripts first (punctuation density decides how clean the edges are),
    # then the newest uploads.
    # Episodes whose title names a high-interest topic go first (10 Oct 2026, the
    # owner: money, health, success - "things that people will like to see").
    hot = HOT
    out.sort(key=lambda ve: (bool(hot.search(ve[1].get("title", ""))), ve[0] not in planned, -passes(ve[0]),
                             float(ve[1].get("stops_per_min") or 0) >= 8,
                             ve[1].get("uploaded", "")), reverse=True)
    return out


def brand_for(topic, taken):
    base = "KT_" + (re.sub(r"[^A-Z0-9]", "", (topic or "").upper())[:14] or "EP")
    name, n = base, 2
    while name in taken:
        name, n = f"{base}{n}", n + 1
    return name


def key_for(vid, topic):
    base = re.sub(r"[^a-z0-9]", "", (topic or "ep").lower())[:16] or "ep"
    key, n = f"{base}_{vid}", 2
    while os.path.exists(os.path.join(C.PLANS, f"{key}.json")):
        key, n = f"{base}_{vid}_p{n}", n + 1
    return key


def overlaps(c, used):
    return any(c["in"] < b - 2 and c["out"] > a + 2 for a, b in used)


# 9 Dec 2026: 88 of 126 clips were dropped for starting mid-thought ("And...",
# "So...", "Because..."). Before the review, a clip whose first line leans on
# what came before is pulled back a line or two to where the idea starts, and
# a last line that is only a setup (ends in ":" or "?") is carried one line on -
# as long as the clip stays within MAX_CLIP seconds.
MAX_CLIP = float(os.environ.get("CLIP_MAX_SECS", "57"))   # 30 Dec 2026: room for a complete method
LEANS = re.compile(r"^\W*(and|but|so|because|that|which|it|this|these|those|they|he|she|then|or|also|"
                   r"now|well|okay|ok|yeah|yes|no|oh|right|plus|anyway)\b", re.I)
LINE = re.compile(r"^\[(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\]\s*(.*)$")


def repair(c, text):
    rows = []
    for ln in text.splitlines():
        m = LINE.match(ln.strip())
        if m:
            rows.append((float(m[1]), float(m[2]), m[3]))
    if not rows:
        return c
    a, b = float(c["in"]), float(c["out"])
    i = min(range(len(rows)), key=lambda k: abs(rows[k][0] - a))
    j = min(range(len(rows)), key=lambda k: abs(rows[k][1] - b))
    if j < i:
        return c
    moved = 0
    while LEANS.match(rows[i][2]) and i > 0 and moved < 3 and rows[j][1] - rows[i - 1][0] <= MAX_CLIP:
        i -= 1
        moved += 1
    if rows[j][2].rstrip().endswith((":", "?")) and j + 1 < len(rows) and rows[j + 1][1] - rows[i][0] <= MAX_CLIP:
        j += 1
    if (i, j) != (None, None):
        c = dict(c, **{"in": round(rows[i][0], 2), "out": round(rows[j][1], 2)})
    return c


def write_plan(vid, entry, taken_brands):
    text = C.sentences(C.transcript(vid, entry))
    used = used_ranges(vid)
    if len(text) < 2000:
        C.log(f"  {vid}: transcript too short ({len(text)} chars) - skipped")
        return None
    user = (C.read("AGENT_RULES.md") +
            f"\n\n## Episode\nTitle: {entry.get('title', '')}\n"
            f"Duration: {float(entry.get('duration', 0)) / 60:.0f} min\n\n"
            + (("## ALREADY USED - these parts became clips before. Choose ONLY moments "
                "that do not overlap them:\n" + ", ".join(f"[{a:.0f}-{b:.0f}]" for a, b in used)
                + "\n\n") if used else "") +
            f"## Transcript (one sentence per line: [start-end seconds] sentence)\n{text}")
    try:
        got = C.ask_json(SYSTEM, user, max_tokens=8000)
    except Exception as e:
        C.log(f"  {vid}: unreadable reply ({e}) - skipped")
        return None
    topic = got.get("topic", "")
    brand = brand_for(topic, taken_brands)
    clips = []
    for c in got.get("clips", []):
        try:
            clips.append({"slug": re.sub(r"[^a-z0-9]", "", str(c["slug"]).lower())[:24],
                          "in": round(float(c["in"]), 2), "out": round(float(c["out"]), 2),
                          "hook": [str(h).strip() for h in c["hook"]][:3],
                          "caption": str(c["caption"]).strip(),
                          "cta_kind": c.get("cta_kind") if c.get("cta_kind") in ("offer", "question") else "question"})
        except (KeyError, TypeError, ValueError):
            continue
    clips = [c for c in clips if not overlaps(c, used)]
    clips = [repair(c, text) for c in clips]
    # 30 Dec 2026: the review reads titles and captions; this reads what Kevin SAYS.
    sick = [c["slug"] for c in clips if SPOKEN_HEALTH.search(R.excerpt(text, c["in"], c["out"]))]
    if sick:
        C.log(f"  {vid}: dropped {sick} - illness or cure in the spoken words")
        clips = [c for c in clips if c["slug"] not in sick]
    plan = {"source": f"{vid}.mp4", "brand": brand, "test": TEST, "clips": clips}
    # AGENT 2: nothing reaches the factory without passing the rules check.
    plan, report = R.review_plan(plan, transcript_text=text,
                                 use_model=not os.environ.get("AGENT_NO_REVIEW_MODEL"))
    # Point each clip at the highlight link that fits it (agents/offers.py).
    # 9 Dec 2026: AFTER the review - added before it, the reviewer counted the
    # machine's own line as a hand-written one and dropped 47 of 126 clips.
    for c in plan.get("clips") or []:
        c["caption"] = O.add(c["caption"], O.pick(" ".join(c.get("hook") or []), c["caption"], topic))
    if KEEP_PER_EPISODE and len(plan.get("clips") or []) > KEEP_PER_EPISODE:
        def score(c):
            h = " ".join(c.get("hook") or [])
            d = float(c.get("out", 0)) - float(c.get("in", 0))
            return (bool(METHOD.search(h)), bool(R.KEYWORDS.search(h)) or bool(R.KEYWORDS.search(c.get("caption", "")[:120])),
                    25 <= d <= 55, -abs(d - 38))
        best = sorted(plan["clips"], key=score, reverse=True)[:KEEP_PER_EPISODE]
        report.append(f"kept the best {len(best)} of {len(plan['clips'])} approved clip(s) "
                      f"(one per episode): {[' '.join(c.get('hook') or []) for c in best]}")
        plan["clips"] = best
    return key_for(vid, topic), plan, report


def main():
    man = C.manifest()
    need = want_clips(man)
    q = len(C.queued(man))
    C.log(f"queue: {q} clip(s) waiting; target {TARGET_DAYS} days x {POSTS_PER_DAY}/day "
          f"= {TARGET_DAYS * POSTS_PER_DAY}; need {max(need, 0)}")
    if need <= 0:
        C.log("queue is full enough - nothing to do")
        return 0
    pend = pending_plans()
    if pend:
        C.log(f"waiting for the factory to build {pend} - not planning more yet")
        return 0
    idx = C.sources_index()
    cands = candidates(idx)
    C.log(f"{len(cands)} transcribed episode(s) without a plan")
    if not cands:
        C.log("NO EPISODES LEFT TO PLAN - the factory needs to stock more (rumble_stock)")
        return 0
    n_eps = min(MAX_EPISODES, max(1, -(-need // CLIPS_PER_EPISODE)), len(cands))
    taken = C.used_brands()
    written = 0
    for vid, entry in cands[:n_eps]:
        C.log(f"- {vid}: {entry.get('title', '')[:70]}")
        try:
            res = write_plan(vid, entry, taken)
        except Exception as e:
            C.log(f"  {vid}: failed ({type(e).__name__}: {str(e)[:160]})")
            continue
        if not res:
            continue
        key, plan, report = res
        C.log("  " + "\n  ".join(report))
        if len(plan["clips"]) < 1:
            C.log(f"  {vid}: only {len(plan['clips'])} clip(s) approved - not worth a folder, skipped")
            continue
        taken.add(plan["brand"])
        C.log(f"  -> {key}.json  brand {plan['brand']}  {len(plan['clips'])} clip(s) approved")
        if DRY:
            print(json.dumps(plan, indent=1, ensure_ascii=False))
            continue
        os.makedirs(C.PLANS, exist_ok=True)
        with open(os.path.join(C.PLANS, f"{key}.json"), "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=1, ensure_ascii=False)
        R.write_report(key, report, plan)
        written += 1
    C.log(f"wrote {written} plan(s)")
    # Tell the workflow whether to start the factory.
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"written={written}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
