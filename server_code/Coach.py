"""The coach's brain, with no database: the calls of a called round, a combination as a timed script, scoring an attempt
against that script (order and rhythm), the one thing to fix next, and the six-week beginner ladder.

A script is {secs, items: [{t, go, end, moves, at, say}]} in milliseconds from the bell:
  t      the call starts here          go   the first punch is expected here
  at     when each punch is expected   end  the window closes (the next call begins)
Moves are the gym's numbers: 1 jab, 2 cross, 3 lead hook, 4 rear hook, 5 lead uppercut, 6 rear uppercut, b block.
"Lead" is the left hand for an orthodox fighter and the right hand for a southpaw, so left-handed mode mirrors every
call by itself. The server builds a script from its settings, the browser only plays it, and the server builds it again
to score the log: nothing in the browser can change what was asked.
"""
import math
import random

MOVES = {"1": ("lead", "s", "Jab"), "2": ("rear", "s", "Cross"), "3": ("lead", "h", "Lead hook"),
         "4": ("rear", "h", "Rear hook"), "5": ("lead", "u", "Lead uppercut"), "6": ("rear", "u", "Rear uppercut"),
         "b": ("any", "b", "Block")}
# how long the recorded call of each move lasts (theme/assets/calls.mp3); ss-train.js has the same numbers
CLIP_MS = {"1": 420, "2": 520, "3": 620, "4": 620, "5": 760, "6": 760, "b": 600}

# react: silence between the end of the call and the first punch. step: between punches. rest: before the next call.
LEVELS: dict = {
    "rookie": {"name": "Rookie", "secs": 60, "rest_s": 60, "rounds": 2, "react": 1000, "step": 750, "rest": 2300,
               "line": "One or two straight punches, slow calls.", "combos": ["1", "1", "2", "11", "12", "12"]},
    "club": {"name": "Club", "secs": 120, "rest_s": 60, "rounds": 3, "react": 750, "step": 560, "rest": 1700,
             "line": "Two or three punches, hooks join in.", "combos": ["12", "112", "123", "23", "12b", "13"]},
    "pro": {"name": "Pro", "secs": 180, "rest_s": 60, "rounds": 3, "react": 550, "step": 460, "rest": 1300,
            "line": "Three or four punches, uppercuts too.", "combos": ["123", "1232", "125", "b23", "1123", "263"]},
    "champ": {"name": "Champion", "secs": 180, "rest_s": 60, "rounds": 3, "react": 400, "step": 390, "rest": 950,
              "line": "Four or five punches, short breaths.", "combos": ["1232", "12b2", "1256", "12363", "6323", "b1232"]},
}
LEVEL_ORDER = ("rookie", "club", "pro", "champ")
SCRIPT_SECS = (30, 45, 60, 90, 120, 180)
MAX_STEPS = 8
PACES = {"slow": 0.65, "easy": 0.8, "full": 1.0}


def valid_moves(text, limit=6):
    s = "".join(ch for ch in str(text or "") if ch in MOVES)
    return s[:limit]


def call_ms(moves):
    return sum(CLIP_MS[m] for m in moves) + 60 * max(0, len(moves) - 1)


def called_script(level, secs, seed, combos=None, pace=1.0):
    """The calls of one round. The same settings and seed always give the same script."""
    lv = LEVELS[level]
    rnd = random.Random("called-%s" % seed)
    pool = [c for c in (combos or lv["combos"]) if c]
    items, t, last = [], 1200, None
    while True:
        choices = [c for c in pool if c != last] or pool
        c = last = rnd.choice(choices)
        go = t + call_ms(c) + int(lv["react"] / pace)
        step = int(lv["step"] / pace)
        at = [go + i * step for i in range(len(c))]
        end = at[-1] + int(lv["rest"] / pace)
        if at[-1] + 700 > secs * 1000:
            break
        items.append({"t": t, "go": go, "end": min(end, secs * 1000), "moves": c, "at": at, "say": True})
        t = end
    return {"secs": secs, "items": items}


def combo_script(steps, secs, pace=1.0):
    """The coach's sequence over and over: the call and the figure the first two times, then only the 'go' beep.
    steps = [[ms from the first punch, move], ...]."""
    moves = "".join(s[1] for s in steps)
    offs = [int(s[0] / pace) for s in steps]
    items, t, n = [], 1200, 0
    while True:
        say = n < 2
        go = t + (call_ms(moves) + 700 if say else 900)
        at = [go + o for o in offs]
        end = at[-1] + 1900
        if at[-1] + 600 > secs * 1000:
            break
        items.append({"t": t, "go": go, "end": min(end, secs * 1000), "moves": moves, "at": at, "say": say})
        t, n = end, n + 1
    return {"secs": secs, "items": items}


def lead_hand(stance):
    return "R" if stance == "southpaw" else "L"


def expected(moves, at, lead):
    """[(ms, hand or None, type)] for a script item."""
    rear = "L" if lead == "R" else "R"
    out = []
    for m, t in zip(moves, at):
        side, typ, _name = MOVES[m]
        out.append((t, None if side == "any" else (lead if side == "lead" else rear), typ))
    return out


def _same(e, g):
    """How well one event of the log answers one expected move: 1 right, 0.5 right hand with another punch (the sensors
    can confuse a hook with a straight) or the right punch with the other hand, 0 otherwise."""
    if (e[2] == "b") != (g[2] == "b"):
        return 0.0
    hand, typ = e[1] is None or e[1] == g[1], e[2] == g[2]
    return 1.0 if hand and typ else (0.5 if hand or typ else 0.0)


def _align(exp, got):
    """Best match in order. Returns (sum of credits, [(expected index, got index, credit)])."""
    n, m = len(exp), len(got)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            c = _same(exp[i], got[j])
            best[i][j] = max(best[i + 1][j], best[i][j + 1], (c + best[i + 1][j + 1]) if c else 0.0)
    i = j = 0
    pairs = []
    while i < n and j < m:
        c = _same(exp[i], got[j])
        if c and abs(best[i][j] - (c + best[i + 1][j + 1])) < 1e-9:
            pairs.append((i, j, c))
            i, j = i + 1, j + 1
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    return best[0][0], pairs


def score_script(script, events, lead="L", only=None):
    """Compare a refereed log with its script. Returns {score 0..100, order, rhythm, on_time, asked, hit, clean, items,
    tempo, robot}. only = the fist that held the phone: just that hand's punches are asked for, the others can't be seen."""
    reps, order_sum, rhythm, starts, gaps, asked, hit, tempo = [], 0.0, [], [], [], 0, 0.0, []
    for it in script["items"]:
        exp = expected(it["moves"], it["at"], lead)
        if only:
            exp = [e for e in exp if e[1] in (None, only)]
        if not exp:
            continue
        got = [e for e in events if it["t"] + 250 <= e[0] < it["end"]]
        credit, pairs = _align(exp, got)
        frac = credit / float(max(len(exp), len(got)))   # extra punches cost as much as missing ones
        asked += len(exp)
        hit += credit
        order_sum += frac
        if pairs:
            i0, j0, _c = pairs[0]
            starts.append(got[j0][0] - exp[i0][0])
        for (i1, j1, _a), (i2, j2, _b) in zip(pairs, pairs[1:]):
            want, was = float(exp[i2][0] - exp[i1][0]), float(got[j2][0] - got[j1][0])
            if want > 0 and was > 0:
                rhythm.append(max(0.0, 1 - abs(math.log(was / want)) / math.log(2.2)))
                gaps.append(was - want)
                tempo.append(was / want)
        reps.append("hit" if frac >= 0.95 else ("part" if frac >= 0.45 else "miss"))
    n = len(reps)
    order = 100.0 * order_sum / n if n else 0.0
    late = [s for s in starts if -500 <= s <= 900]
    on_time = 100.0 * len(late) / n if n else 0.0
    rh = 100.0 * sum(rhythm) / len(rhythm) if rhythm else None
    feel = on_time if rh is None else (rh + on_time) / 2.0
    # rhythm only counts as far as the punches were there: silence has no rhythm
    score = 0.7 * order + 0.3 * feel * (order / 100.0)
    return {"score": int(round(score)), "order": int(round(order)), "rhythm": None if rh is None else int(round(rh)),
            "on_time": int(round(on_time)), "asked": asked, "hit": round(hit, 1), "calls": n,
            "clean": reps.count("hit"), "items": reps, "tempo": round(sum(tempo) / len(tempo), 2) if tempo else None,
            "robot": _robot(starts, gaps)}


def _spread(v):
    m = sum(v) / float(len(v))
    return (sum((x - m) ** 2 for x in v) / float(len(v))) ** 0.5


def _robot(starts, gaps):
    """Nobody answers ten calls within a hundredth of a second of each other. A script does."""
    return (len(starts) >= 8 and _spread(starts) < 14) or (len(gaps) >= 12 and _spread(gaps) < 9)


def steps_from_events(events, lead="L"):
    """A coach's recorded log -> steps. The first MAX_STEPS moves count; the pause before the first one is dropped."""
    names = {(side, typ): k for k, (side, typ, _n) in MOVES.items()}
    out: list = []
    for e in events[:MAX_STEPS]:
        k = "b" if e[2] == "b" else names[("lead" if e[1] == lead else "rear", e[2])]
        out.append([int(e[0]), k])
    if out:
        t0 = out[0][0]
        out = [[t - t0, k] for t, k in out]
    return out


def clean_steps(raw):
    """Steps typed or edited in the browser: 2 to 8 moves, 200 ms to 2.5 s apart. (steps, None) or (None, message)."""
    if not isinstance(raw, list) or not 2 <= len(raw) <= MAX_STEPS:
        return None, "A combination has 2 to %d moves." % MAX_STEPS
    out, last = [], None
    for s in raw:
        try:
            t, m = int(s[0]), str(s[1])
        except (TypeError, ValueError, IndexError, KeyError):
            return None, "That combination didn't come through. Record it again."
        if m not in MOVES:
            return None, "That combination has a move we don't know."
        t = 0 if last is None else max(last + 200, min(last + 2500, t))
        out.append([t, m])
        last = t
    prev: dict = {}
    for t, m in out:   # the same fist can't come back sooner than the recorder can see it
        side = MOVES[m][0]
        if side != "any" and side in prev and t - prev[side] < 340:
            return None, "The same hand punches twice within a third of a second. Leave it a little longer to come back."
        prev[side] = t
    return out, None


# ------------------------------------------------------------------------------------------------ what to fix next
THIN = {"key": "thin", "title": "Too little to go on", "text": "Fewer than 12 punches were counted. One note from so little would be a guess, so there is none.",
        "why": "", "drill": ""}


def script_note(s, found, thrown):
    """One note for a round that had calls: from the comparison with the calls, never from what a free round should have."""
    calls, items = int(s.get("calls") or 0), list(s.get("items") or [])
    miss, part = items.count("miss"), items.count("part")

    def add(weight, key, title, text, why, drill):
        found.append((weight, {"key": key, "title": title, "text": text, "why": why, "drill": drill}))

    if calls < 3 or not thrown:
        return dict(THIN, text="Hardly anything was counted, so there is no note.")
    if miss >= max(2, calls * 0.25):
        half = calls // 2
        later = miss >= 3 and items[half:].count("miss") >= 0.75 * miss
        add(2.5 + miss / float(calls), "missed", "Save something for the end" if later else "Catch every call",
            "You missed %d of %d calls%s." % (miss, calls, ", most of them in the second half" if later else ""),
            "A call counts as missed when less than half of it came back in order.",
            "Next round: set the speed to Easy, under Voice and speed.")
    if thrown > 1.25 * max(1, s["asked"]) and thrown - s["asked"] >= 4:
        add(2.4, "extra", "Only what was called", "You threw %d punches and blocks, the calls asked for %d." % (thrown, s["asked"]),
            "An extra punch costs as much as a missing one.", "Next round: after the last punch, hands home and wait.")
    if part >= max(2, calls * 0.3):
        add(2.0 + part / float(calls), "partly", "Right order, right hand", "%d of %d calls came back only partly right." % (part, calls),
            "Another hand or another punch than called. The sensors take a loose straight for a hook now and then, so not every one is yours.",
            "Next round: go slower and finish each punch before the next.")
    if s["on_time"] < 70:
        add(1.9, "late", "Start on the call", "%d%% of your answers started on time." % s["on_time"],
            "On time is from half a second before to 0.9 seconds after the moment the call asks for.", "Next round: hands up while the voice talks, go when it stops.")
    tempo = s.get("tempo")
    if tempo and tempo < 0.8:
        add(1.7, "rush", "Don't rush the combination", "Your punches came %d%% closer together than the call asked." % round((1 - tempo) * 100),
            "Rhythm and timing make 30 of the 100 points.", "Next round: let each hand come home before the other leaves.")
    elif tempo and tempo > 1.25:
        add(1.7, "slow", "Close the gaps", "Your punches came %d%% further apart than the call asked." % round((tempo - 1) * 100),
            "Rhythm and timing make 30 of the 100 points.", "Next round: send the second hand as the first comes home.")
    if not found:
        return {"key": "good", "title": "Nothing to fix here", "text": "The calls came back in order and on time.",
                "why": "%d of %d calls clean." % (items.count("hit"), calls), "drill": "Next round: one level up, or a longer combination."}
    found.sort(key=lambda x: -x[0])
    return found[0][1]


def fix_note(events, secs, device, stats=None, stance="orthodox"):
    """One note for one round, from what was really measured: which hand, which punch, when, how fast, and (camera only)
    how high the resting fist was. Feet, hips, chin, elbows and wrists aren't measured, so they are never mentioned.
    Returns {key, title, text, why, drill}."""
    stats = stats or {}
    events = sorted(events or [], key=lambda e: e[0])
    p = [e for e in events if e[2] != "b"]
    blocks = len(events) - len(p)
    n = len(p)
    script = stats.get("script")
    if not script and (n < 12 or not secs):
        return dict(THIN)
    lead = lead_hand(stance)
    side = {"L": "left", "R": "right"}
    found = []

    def add(weight, key, title, text, why, drill):
        found.append((weight, {"key": key, "title": title, "text": text, "why": why, "drill": drill}))

    guard = stats.get("guard") if device == "camera" else None
    for h in ("L", "R"):
        seen, low = (guard or {}).get(h) or (0, 0)
        if seen >= 8 and low / float(seen) >= 0.4:
            add(3.0 + low / float(seen), "guard", "Keep the %s hand up" % side[h],
                "When your %s hand punches, the %s one sinks." % (side["L" if h == "R" else "R"], side[h]),
                "Low in %d of the %d punches where the camera saw it, compared with where you held it at the start." % (low, seen),
                "Next round: touch your cheek with the resting glove on every punch.")
    if script:
        return script_note(script, found, len(events))
    left = len([e for e in p if e[1] == "L"])
    weak = "L" if left <= n - left else "R"
    share = min(left, n - left) / float(n)
    one_hand = bool(stats.get("hand"))
    if share < 0.28 and not one_hand:
        add(2.0 + (0.28 - share) * 6, "balance", "Let the %s hand work" % side[weak],
            "Your %s hand threw %d of %d punches." % (side[weak], min(left, n - left), n),
            "Both hands together also lift the score by a tenth, once each throws a quarter of the punches.",
            "Next round: answer every %s with one %s." % (("jab", "cross") if weak != lead else ("cross", "jab")))
    # fading: phone rounds change hands half way, so each hand's own time is compared
    parts = []
    if device == "phone" and not one_hand:
        half = secs * 500
        for a, b in ((0, half), (half, secs * 1000)):
            parts.append((a, b))
    else:
        parts.append((0, secs * 1000))
    early = late = 0
    for a, b in parts:
        third = (b - a) / 3.0
        early += len([e for e in p if a <= e[0] < a + third])
        late += len([e for e in p if b - third <= e[0] < b])
    if early >= 8 and late <= early * 0.65:
        add(1.8 + (0.65 - late / float(early)) * 3, "fade", "Save something for the end",
            "You threw %d punches in the first third and %d in the last." % (early, late),
            "Counted from the round's punch log" + (", for each hand's own half." if len(parts) == 2 else "."),
            "Next round: start at three quarters of your speed and stay there.")
    kinds = {k: len([e for e in p if e[2] == k]) for k in "suh"}
    top = max(kinds, key=lambda k: kinds[k])
    if kinds[top] >= 0.88 * n and n >= 16:
        word = {"s": "straights", "u": "uppercuts", "h": "hooks"}[top]
        other = {"s": "a hook", "u": "a jab", "h": "a jab"}[top]
        add(1.4, "variety", "Mix it up", "%d of your %d punches were %s." % (kinds[top], n, word),
            "The third judge looks at variety. A hook can be read as a straight now and then, so take this as a hint.",
            "Next round: end every second combination with %s." % other)
    if blocks == 0 and n >= 20:
        add(1.3, "blocks", "Bring the hands back up", "Not one block in %d seconds." % secs,
            "Blocks score, and the third judge counts them first.", "Next round: one block after every combination.")
    run = best = 1
    for a, b in zip(p, p[1:]):
        run = run + 1 if b[0] - a[0] <= 700 else 1
        best = max(best, run)
    if best < 3:
        add(1.6, "singles", "Put two and two together", "You threw one or two punches at a time.",
            "Three in a row, less than 0.7 seconds apart, count as a combination.", "Next round: jab, cross, jab, then breathe.")
    if not found:
        return {"key": "good", "title": "Nothing stands out", "text": "Both hands worked, the pace held and the punches were mixed.",
                "why": "%d punches, %d combinations." % (n, int(stats.get("combos") or 0)), "drill": "Next round: the same, 30 seconds longer."}
    found.sort(key=lambda x: -x[0])
    return found[0][1]


# ------------------------------------------------------------------------------------------------ the beginner ladder
# Technique follows England Boxing's Coaching Handbook Part 1, section 4.4 (stance p. 66, guard p. 67, footwork p. 68,
# punch principles p. 72, straight punches pp. 73-75, hook p. 77, uppercut p. 78, block p. 80). "Straight wrist" and
# "breathe out" are principles on p. 72, "no long combinations for novices" as well.
# kind: hold = follow the figure and the timer, nothing is counted; calls = a called round with these combinations.
LADDER = [
    {"title": "Stance and guard", "days": [
        {"title": "Stand like a boxer", "move": "guard", "kind": "hold", "secs": 45, "rounds": 2,
         "cues": ["Feet a little wider than your shoulders, knees slightly bent.", "One foot in front, both feet turned about 45 degrees.", "The back heel floats just off the floor."]},
        {"title": "Hands home", "move": "guard", "kind": "hold", "secs": 45, "rounds": 2,
         "cues": ["Drop your arms, then bend the elbows until the thumbs reach your cheekbones.", "Hands closed, not clenched. Forearms upright, elbows in.", "Chin down. Look through your eyebrows."]},
        {"title": "Move without falling over", "move": "step", "kind": "hold", "secs": 60, "rounds": 2,
         "cues": ["Forward: the front foot goes first. Back: the back foot goes first.", "Small sliding steps. Feet never cross or touch.", "Hands stay home while the feet work."]}]},
    {"title": "The jab", "days": [
        {"title": "One jab", "move": "1", "kind": "calls", "secs": 45, "rounds": 2, "level": "rookie", "combos": ["1"],
         "cues": ["Lead hand, straight out from the cheek and straight back.", "Fist, wrist and forearm make one straight line.", "The other hand stays at your chin. Breathe out as you punch."]},
        {"title": "Jab and home again", "move": "1", "kind": "calls", "secs": 60, "rounds": 2, "level": "rookie", "combos": ["1", "1", "11"],
         "cues": ["The way back is as fast as the way out.", "Turn the fist at the very end, so the palm faces the floor.", "Stop just short of a locked elbow."]},
        {"title": "Double jab", "move": "11", "kind": "calls", "secs": 60, "rounds": 2, "level": "rookie", "combos": ["11", "1", "11"],
         "cues": ["Two jabs, the second a touch longer.", "Bring the hand home between them.", "Shoulders loose. Stiff arms are slow arms."]}]},
    {"title": "The cross", "days": [
        {"title": "One cross", "move": "2", "kind": "calls", "secs": 45, "rounds": 2, "level": "rookie", "combos": ["2"],
         "cues": ["The back hand goes straight down the middle.", "Turn on the ball of the back foot: the hip starts the punch.", "Straight wrist, palm down at the end."]},
        {"title": "One-two", "move": "12", "kind": "calls", "secs": 60, "rounds": 2, "level": "rookie", "combos": ["12"],
         "cues": ["Jab first, cross right behind it.", "As one hand goes out, the other comes home.", "Don't lean in. Stay over your own feet."]},
        {"title": "Choose fast", "move": "12", "kind": "calls", "secs": 60, "rounds": 3, "level": "rookie", "combos": ["1", "2", "12", "11"],
         "cues": ["Listen to the whole call, then go.", "Late and tidy beats early and wild.", "Breathe out on every punch."]}]},
    {"title": "The lead hook", "days": [
        {"title": "One hook", "move": "3", "kind": "calls", "secs": 45, "rounds": 2, "level": "rookie", "combos": ["3"],
         "cues": ["Lift the lead elbow level with your shoulder.", "Let the hips turn the arm. The arm keeps its bend.", "The wrist stays in line with the forearm, palm to the floor."]},
        {"title": "Cross and hook", "move": "23", "kind": "calls", "secs": 60, "rounds": 2, "level": "rookie", "combos": ["2", "3", "23"],
         "cues": ["The cross turns you one way, the hook turns you back.", "Start from the guard. Don't draw the hand back first.", "Chin behind the shoulder."]},
        {"title": "One, two, three", "move": "123", "kind": "calls", "secs": 60, "rounds": 3, "level": "rookie", "combos": ["12", "123", "3"],
         "cues": ["Jab, cross, hook. Three moves, one breath each.", "Slow is fine. In order is what counts.", "Both hands home at the end."]}]},
    {"title": "Uppercut and block", "days": [
        {"title": "One uppercut", "move": "6", "kind": "calls", "secs": 45, "rounds": 2, "level": "rookie", "combos": ["6"],
         "cues": ["Bend the back knee a little and push up from the floor.", "A short punch. The forearm stays upright, palm towards you.", "Don't wind up and don't throw your head back."]},
        {"title": "Block and answer", "move": "b1", "kind": "calls", "secs": 60, "rounds": 2, "level": "rookie", "combos": ["b", "b1", "b2"],
         "cues": ["A block is small. The hand moves a few centimetres, not a metre.", "The elbow stays tucked in.", "Answer straight from the block."]},
        {"title": "Everything so far", "move": "126", "kind": "calls", "secs": 60, "rounds": 3, "level": "rookie", "combos": ["12", "123", "126", "b2"],
         "cues": ["Listen, breathe, answer.", "Reset your feet between calls.", "Drop out whenever you like. Nobody is counting."]}]},
    {"title": "Your first full round", "days": [
        {"title": "Ninety seconds", "move": "123", "kind": "calls", "secs": 90, "rounds": 2, "level": "rookie", "combos": ["1", "12", "123", "b2"],
         "cues": ["Start at three quarters of your speed.", "Hands come home, also when you're tired.", "Breathe out on every punch."]},
        {"title": "Quicker calls", "move": "1123", "kind": "calls", "secs": 90, "rounds": 2, "level": "club", "combos": ["12", "112", "123", "b2"],
         "cues": ["The calls come sooner now.", "Miss one? Let it go and wait for the next.", "Shoulders down."]},
        {"title": "The full round", "move": "123", "kind": "calls", "secs": 120, "rounds": 1, "level": "club", "combos": ["1", "12", "112", "123", "126", "b2"],
         "cues": ["Two minutes, every move you know.", "Easy first minute, honest second one.", "When the bell goes, you are done with the ladder."]}]},
]


def ladder_day(key):
    """'2-3' -> (week 2, day 3, the day's dict) or None."""
    try:
        w, d = (int(x) for x in str(key).split("-"))
        if w < 1 or d < 1:
            return None
        return w, d, LADDER[w - 1]["days"][d - 1]
    except (ValueError, IndexError):
        return None


LADDER_KEYS = ["%d-%d" % (w + 1, d + 1) for w, wk in enumerate(LADDER) for d in range(len(wk["days"]))]
