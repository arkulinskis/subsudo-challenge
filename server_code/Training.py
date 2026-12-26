"""Training around the bouts: called rounds, combinations, the beginner ladder, "then and now", left-handed mode and the
look of your bag. The thinking is in Coach.py (no database); this module stores and checks.

None of it touches ratings, records, points, belts or bests: the rows it writes to `rounds` have their own `side`
("called", "combo", "ladder", "gym"), and everything that counts bests or badges reads only sides a, b and train.

A round that follows a script needs a ticket: script_start() keeps what was asked in this session, script_save()
builds the same script again and scores the refereed log against it. A log that comes back before the bell could have
rung is refused, and one that answers every call like a machine goes under review like any other round.
"""
import secrets

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import Boxing as B
from . import Coach as K
from . import Fighters as F
from . import Fights
from . import Lifetime

SIDES = ("called", "combo", "ladder", "gym")
RECORD_SECS = 10            # the coach's recording
FREE_COMBOS, MAX_COMBOS = 2, 20
MAX_WORKOUTS = 12
TICKET_MINUTES = 15
BAGS = {"black": True, "yellow": True, "tan": False, "red": False, "chalk": False, "gold": False}  # True = free
FAKE_NOTE = "answers every call like a machine"


def extras(user):
    """The fighter's one-time extras. Always open while no Stripe key is set."""
    return Lifetime.unlocked(user) if user is not None else not Lifetime.gate_on()


def data(user):
    d = user["training"]
    return dict(d) if isinstance(d, dict) else {}


@tables.in_transaction
def _put(user, key, value):
    d = data(user)
    d[key] = value
    user["training"] = d


# ------------------------------------------------------------------------------------------------ scripts
def build(kind, opts, stance):
    """{secs, items, title, kind, ...} from checked settings (the same settings always give the same script)."""
    pace = K.PACES.get(opts.get("pace"), 1.0)
    if kind == "called":
        lv = K.LEVELS[opts["level"]]
        s = K.called_script(opts["level"], opts["secs"], opts["seed"], opts.get("combos"), pace)
        s["title"] = opts.get("name") or lv["name"]
    elif kind == "combo":
        s = K.combo_script(opts["steps"], opts["secs"], pace)
        s["title"] = opts["name"]
    else:  # a plain round for the gym's board
        s = {"secs": opts["secs"], "items": [], "title": opts.get("name") or "One round"}
    s["lead"] = K.lead_hand(stance)
    s["kind"] = kind
    return s


def issue(row_kind, script_kind, opts, stance, extra=None):
    """Open a ticket for one round and return what the browser plays."""
    s = build(script_kind, opts, stance)
    ticket = {"id": secrets.token_urlsafe(9), "row": row_kind, "kind": script_kind, "opts": opts, "stance": stance,
              "at": C.iso(C.now()), "extra": extra or {}}
    getattr(anvil.server, "session")["script"] = ticket
    s.update(ticket=ticket["id"])
    return s


def redeem(ticket_id, rnd, pads=True):
    """(ticket, clean round, events, stats, score, flags) or a message. Checks the ticket, the clock and the ref."""
    import datetime as dt
    t = anvil.server.session.get("script")
    if not isinstance(t, dict) or t.get("id") != ticket_id:
        return None, "This round was already handed in, or the page was reloaded. Start a new one."
    secs = int(t["opts"]["secs"])
    waited = (C.now() - dt.datetime.fromisoformat(t["at"])).total_seconds()
    if waited < secs - 1:
        return None, "That round came back before the bell. Start it again."
    if waited > TICKET_MINUTES * 60:
        return None, "That round is too old. Start a new one."
    lengths = B.ROUND_SECS if t["kind"] == "round" else K.SCRIPT_SECS
    if t["kind"] == "round" and secs not in lengths:
        lengths = K.SCRIPT_SECS
    clean, err = B.clean_round(rnd, secs, training=pads, lengths=lengths)
    if err:
        return None, err
    if t["kind"] != "round" and clean["device"] == "phone" and not clean.get("hand"):
        return None, "Tell us which fist holds the phone, then start again."
    result = None
    if t["kind"] != "round":
        s = build(t["kind"], t["opts"], t["stance"])
        result = K.score_script(s, clean["events"], s["lead"], clean.get("hand"))
        if result.pop("robot"):
            rep = clean["ref"]
            rep.update(verdict="review", counts=False, notes=list(rep.get("notes") or []) + [FAKE_NOTE])
            rep["line"] = B.ref_line(rep)
    events, stats, score, flags = B.round_record(clean)
    if result is not None:
        stats["script"] = result
    getattr(anvil.server, "session")["script"] = None
    return (t, clean, events, stats, score, flags), None


def _result(t, clean, events, stats, score):
    """What the page shows after a scripted round."""
    return {"score": score, "stats": stats, "script": stats.get("script"), "ref": {"line": stats["ref"]["line"], "verdict": stats["ref"]["verdict"]},
            "note": K.fix_note(events, clean["secs"], clean["device"], stats, t["stance"]), "device": clean["device"],
            "secs": clean["secs"], "counts": B.ref_counts(stats)}


def stance_of(user, asked=None):
    if asked in F.STANCES:
        return asked
    return (user["stance"] if user is not None else None) or "orthodox"


@anvil.server.callable(require_user=True)
def called_start(opts):
    """One round of a called workout: {level, pace, workout (own, optional), no}."""
    me = C.require_user()
    opts = opts if isinstance(opts, dict) else {}
    if C.rate_limited("scripts", 80, 3600):
        return C.fail("That's a lot of rounds for one hour. Rest is training too.")
    level = opts.get("level") if opts.get("level") in K.LEVELS else "rookie"
    clean = {"level": level, "secs": K.LEVELS[level]["secs"], "pace": opts.get("pace") if opts.get("pace") in K.PACES else "full",
             "seed": secrets.token_hex(4)}
    if opts.get("workout"):
        w = next((x for x in data(me).get("workouts") or [] if x["id"] == opts["workout"]), None)
        if w is None:
            return C.fail("That workout is gone. Pick another one.")
        if not extras(me):
            return C.fail("Your own workouts are part of the fighter's extras.")
        clean.update(level=w["level"], secs=w["secs"], combos=w["combos"], name=w["name"])
    return C.ok(**issue("called", "called", clean, stance_of(me, opts.get("stance"))))


@anvil.server.callable(require_user=True)
def ladder_start(day, stance=None):
    """One round of a ladder session."""
    me = C.require_user()
    got = K.ladder_day(day)
    if got is None or got[2]["kind"] != "calls":
        return C.fail("That session isn't on the ladder.")
    d = got[2]
    if C.rate_limited("scripts", 80, 3600):
        return C.fail("That's a lot of rounds for one hour. Rest is training too.")
    return C.ok(**issue("ladder", "called", {"level": d["level"], "secs": d["secs"], "combos": d["combos"], "seed": secrets.token_hex(4),
                                             "name": d["title"], "pace": "full"}, stance_of(me, stance), {"day": str(day)}))


@anvil.server.callable
def combo_start(token, pace="full", secs=30, stance=None):
    """Try a coach's combination. Anyone with its link may; only members' attempts are saved."""
    c = _combo(token)
    if c is None:
        return C.fail("This combination isn't here any more. Ask your coach for a new link.")
    if C.rate_limited("scripts", 80, 3600):
        return C.fail("That's a lot of rounds for one hour. Rest is training too.")
    secs = secs if secs in (30, 60) else 30
    return C.ok(**issue("combo", "combo", {"steps": c["steps"], "name": c["title"], "secs": secs, "pace": pace if pace in K.PACES else "full"},
                        stance_of(C.me(), stance), {"combo": c.get_id()}))


@anvil.server.callable
def script_save(ticket, rnd):
    """Hand in a called round, a ladder round or a try at a combination. Gym rounds go through Gyms.gym_save."""
    me = C.me()
    now = anvil.server.session.get("script")
    if isinstance(now, dict) and now.get("row") == "gym":
        return C.fail("That is a round for the gym's board. Hand it in there.")
    if me is None and not (isinstance(now, dict) and now.get("row") == "combo"):
        raise anvil.server.PermissionDenied("Please sign in first.")
    got, err = redeem(ticket, rnd)
    if got is None:
        return C.fail(err)
    t, clean, events, stats, score, flags = got
    out = _result(t, clean, events, stats, score)
    out["saved"] = me is not None
    if me is not None:
        side = t["row"]
        prev = [r for r in app_tables.rounds.search(user=me, side=side) if (r["stats"] or {}).get("ref_id") == _ref_id(t) and not B.ref_review(r["stats"])]
        out["best_before"] = max([((r["stats"] or {}).get("script") or {}).get("score", 0) for r in prev] or [0])
        stats["ref_id"] = _ref_id(t)
        app_tables.rounds.add_row(user=me, side=side, who=F.ring_name(me), device=clean["device"], secs=clean["secs"], stats=stats,
                                  events=events, score=score, flags=flags, created=C.now(), is_demo=False)
    return C.ok(**out)


def _ref_id(t):
    """What an attempt is compared with: the same level, ladder day or combination."""
    if t["row"] == "ladder":
        return "ladder-" + t["extra"]["day"]
    if t["row"] == "combo":
        return "combo-" + t["extra"]["combo"]
    return "called-" + (t["opts"].get("name") or t["opts"]["level"])


# ------------------------------------------------------------------------------------------------ own workouts (extras)
def _workout(w):
    lv = K.LEVELS[w["level"]]
    return dict(w, level_name=lv["name"])


@anvil.server.callable(require_user=True)
def save_workout(w):
    """Your own called workout: {name, level (the speed of the calls), secs, rounds, rest_s, combos: ["12", ...]}."""
    me = C.require_user()
    if not extras(me):
        return C.fail("Your own workouts are part of the fighter's extras.")
    w = w if isinstance(w, dict) else {}
    name = C.text(w.get("name"), 40)
    if len(name) < 2:
        return C.fail("Give the workout a name.")
    combos = [m for m in (K.valid_moves(x) for x in (w.get("combos") or [])[:12]) if m]
    if not combos:
        return C.fail("Add at least one combination, for example 1 2 for jab, cross.")
    try:
        secs, rounds, rest = int(w.get("secs") or 0), int(w.get("rounds") or 0), int(w.get("rest_s") or 0)
    except (TypeError, ValueError):
        return C.fail("Pick the round length, the rounds and the rest.")
    if secs not in (60, 90, 120, 180) or not 1 <= rounds <= 12 or rest not in (30, 60, 90):
        return C.fail("Rounds are 60 to 180 seconds, 1 to 12 of them, with 30, 60 or 90 seconds of rest.")
    mine = list(data(me).get("workouts") or [])
    if len(mine) >= MAX_WORKOUTS:
        return C.fail("%d workouts is the limit. Delete one first." % MAX_WORKOUTS)
    level = w.get("level") if w.get("level") in K.LEVELS else "club"
    mine.append({"id": secrets.token_hex(4), "name": name, "level": level, "secs": secs, "rounds": rounds, "rest_s": rest, "combos": combos})
    _put(me, "workouts", mine)
    return C.ok(workouts=[_workout(x) for x in mine])


@anvil.server.callable(require_user=True)
def delete_workout(workout_id):
    me = C.require_user()
    mine = [x for x in data(me).get("workouts") or [] if x["id"] != workout_id]
    _put(me, "workouts", mine)
    return C.ok(workouts=[_workout(x) for x in mine])


@anvil.server.callable(require_user=True)
def get_called():
    """The called-rounds page: the four levels with your best, and your own workouts."""
    me = C.require_user()
    best: dict = {}
    for r in app_tables.rounds.search(user=me, side="called"):
        st = r["stats"] or {}
        if not B.ref_review(st) and st.get("script"):
            k = st.get("ref_id") or ""
            best[k] = max(best.get(k, 0), st["script"]["score"])
    levels = [dict({k: K.LEVELS[l][k] for k in ("name", "secs", "rest_s", "rounds", "line")}, key=l,
                   best=best.get("called-" + K.LEVELS[l]["name"], best.get("called-" + l, 0))) for l in K.LEVEL_ORDER]
    return C.ok(levels=levels, workouts=[dict(_workout(w), best=best.get("called-" + w["name"], 0)) for w in data(me).get("workouts") or []],
                extras=extras(me), stance=stance_of(me))


# ------------------------------------------------------------------------------------------------ combinations
def _combo(token):
    if not isinstance(token, str) or not 6 <= len(token) <= 40:
        return None
    return app_tables.combos.get(token=token)


def combo_view(c, me=None):
    return {"id": c.get_id(), "token": c["token"], "title": c["title"], "note": c["note"] or "", "steps": c["steps"],
            "by": Fights.public_name(c["owner"]), "mine": me is not None and c["owner"] == me, "created": C.iso(c["created"])}


@anvil.server.callable(require_user=True)
def combo_read(rnd, stance=None):
    """The coach's 10-second recording -> steps to check and name. Nothing is stored."""
    me = C.require_user()
    clean, err = B.clean_round(rnd, RECORD_SECS, training=True, lengths=(RECORD_SECS,))
    if err:
        return C.fail(err)
    if clean["device"] == "phone":
        return C.fail("The phone feels one hand only. Record a combination with the camera or the pads.")
    if clean["ref"]["verdict"] == "review":
        return C.fail("The ref doesn't believe that recording. Throw it again.")
    steps = K.steps_from_events(clean["events"], K.lead_hand(stance_of(me, stance)))
    if len(steps) < 2:
        return C.fail("We counted fewer than two moves. Throw the combination once, both fists in the picture.")
    return C.ok(steps=steps)


@anvil.server.callable(require_user=True)
def save_combo(title, note, steps):
    me = C.require_user()
    title = C.text(title, 50)
    if len(title) < 2:
        return C.fail("Give the combination a name.")
    clean, err = K.clean_steps(steps)
    if err:
        return C.fail(err)
    n = len(app_tables.combos.search(owner=me))
    limit = MAX_COMBOS if extras(me) else FREE_COMBOS
    if n >= limit:
        return C.fail("You have %d combinations. Delete one first%s." % (n, "" if limit == MAX_COMBOS else ", or keep up to %d with the fighter's extras" % MAX_COMBOS))
    c = app_tables.combos.add_row(owner=me, title=title, note=C.text(note, 200), steps=clean, token=secrets.token_urlsafe(9), created=C.now())
    return C.ok(combo=combo_view(c, me))


@anvil.server.callable(require_user=True)
def delete_combo(combo_id):
    me = C.require_user()
    c = C.row_by_id(app_tables.combos, combo_id)
    if c is None or c["owner"] != me:
        return C.fail("That isn't one of your combinations.")
    for g in app_tables.gyms.search(owner=me):
        if (g["challenge"] or {}).get("combo") == c.get_id():
            return C.fail("This is %s's challenge right now. Pick another challenge there first." % g["name"])
    c.delete()
    return C.ok()


@anvil.server.callable(require_user=True)
def list_combos():
    """My combinations, and the ones from my gyms' coaches."""
    me = C.require_user()
    mine = [combo_view(c, me) for c in app_tables.combos.search(tables.order_by("created", ascending=False), owner=me)]
    theirs, seen = [], {me.get_id()}
    for m in app_tables.gym_members.search(user=me):
        o = m["gym"]["owner"] if m["gym"] is not None else None
        if o is None or o.get_id() in seen:
            continue
        seen.add(o.get_id())
        theirs += [combo_view(c, me) for c in app_tables.combos.search(owner=o)]
    return C.ok(mine=mine, coach=theirs, extras=extras(me), free=FREE_COMBOS, most=MAX_COMBOS)


@anvil.server.callable
def get_combo(token):
    """A combination by its link: anyone can look and try."""
    c = _combo(token)
    if c is None:
        return C.fail("This combination isn't here any more. Ask your coach for a new link.")
    me = C.me()
    tries = []
    if me is not None:
        for r in app_tables.rounds.search(tables.order_by("created", ascending=False), user=me, side="combo"):
            st = r["stats"] or {}
            if st.get("ref_id") == "combo-" + c.get_id() and st.get("script") and not B.ref_review(st):
                tries.append({"score": st["script"]["score"], "at": C.iso(r["created"])})
    return C.ok(combo=combo_view(c, me), tries=tries[:12], stance=stance_of(me))


# ------------------------------------------------------------------------------------------------ the ladder
def ladder_view(user):
    done = (data(user).get("ladder") or {}).get("done") or {}
    nxt = next((k for k in K.LADDER_KEYS if k not in done), None)
    last = max(done.values()) if done else None
    rest = False
    if last and nxt:
        import datetime as dt
        rest = (C.now() - dt.datetime.fromisoformat(last)).total_seconds() < 20 * 3600
    return {"done": sorted(done), "next": nxt, "rest": rest, "started": bool(done), "total": len(K.LADDER_KEYS),
            "title": K.ladder_day(nxt)[2]["title"] if nxt else None, "last": last}


@anvil.server.callable(require_user=True)
def get_ladder():
    me = C.require_user()
    return C.ok(weeks=K.LADDER, state=ladder_view(me), stance=stance_of(me))


@anvil.server.callable(require_user=True)
def ladder_done(day):
    """Tick a session off. It is the fighter's own word: no points, no rank, nothing to gain by cheating."""
    me = C.require_user()
    if K.ladder_day(day) is None:
        return C.fail("That session isn't on the ladder.")
    lad = dict(data(me).get("ladder") or {})
    done = dict(lad.get("done") or {})
    done.setdefault(str(day), C.iso(C.now()))
    lad["done"] = done
    _put(me, "ladder", lad)
    return C.ok(state=ladder_view(me))


@anvil.server.callable(require_user=True)
def ladder_reset():
    me = C.require_user()
    _put(me, "ladder", {})
    return C.ok(state=ladder_view(me))


# ------------------------------------------------------------------------------------------------ then and now
def _comparable(user):
    """The fighter's own rounds that can be laid over each other: phone or camera, not under review, oldest first."""
    rows = [r for s in ("a", "b", "train") for r in app_tables.rounds.search(user=user, side=s)]
    rows = [r for r in rows if r["device"] in ("phone", "camera") and r["events"] and not B.ref_review(r["stats"])]
    rows.sort(key=lambda r: r["created"])
    return rows


def _short(r):
    return {"id": r.get_id(), "at": C.iso(r["created"]), "device": r["device"], "secs": int(r["secs"] or 60), "score": int(r["score"] or 0),
            "kind": "Bag work" if r["side"] == "train" else "Bout"}


def _full(r, name):
    st = dict(r["stats"] or {})
    return dict(_short(r), name=name, events=r["events"] or [], stats=st, first=st.get("first") or "R")


@anvil.server.callable(require_user=True)
def then_now(first_id=None, second_id=None):
    """Two of your own rounds over each other. Free: your first and your latest round of the same kind (same device,
    same length). With the extras: any two rounds with the same device and length."""
    me = C.require_user()
    rows = _comparable(me)
    groups: dict = {}
    for r in rows:
        groups.setdefault((r["device"], int(r["secs"] or 60)), []).append(r)
    a = b = None
    if first_id and second_id:
        if not extras(me):
            return C.fail("Picking any two rounds is part of the fighter's extras.")
        a = next((r for r in rows if r.get_id() == first_id), None)
        b = next((r for r in rows if r.get_id() == second_id), None)
        if a is None or b is None or a == b:
            return C.fail("Pick two different rounds of your own.")
        if (a["device"], a["secs"]) != (b["device"], b["secs"]):
            return C.fail("Only rounds of the same length, recorded the same way, can be compared fairly.")
        if a["created"] > b["created"]:
            a, b = b, a
    else:
        best = max(groups.values(), key=len) if groups else []
        if len(best) >= 2:
            a, b = best[0], best[-1]
    out: dict = {"count": len(rows), "extras": extras(me), "stance": stance_of(me), "rounds": [_short(r) for r in reversed(rows)][:60]}
    if a is None or b is None:
        return C.ok(pair=None, **out)
    return C.ok(pair={"a": _full(a, "Then"), "b": _full(b, "Now")}, **out)


# ------------------------------------------------------------------------------------------------ small settings
@anvil.server.callable(require_user=True)
def set_stance(stance):
    """Left-handed mode: orthodox (left hand leads) or southpaw (right hand leads)."""
    me = C.require_user()
    if stance not in F.STANCES:
        return C.fail("Pick right-handed or left-handed.")
    me["stance"] = stance
    return C.ok(stance=stance)


@anvil.server.callable(require_user=True)
def set_bag(look):
    me = C.require_user()
    if look not in BAGS:
        return C.fail("We don't have that bag.")
    if not BAGS[look] and not extras(me):
        return C.fail("That leather is part of the fighter's extras.")
    _put(me, "bag", look)
    return C.ok(bag=look)


def last_round(user):
    """The newest round of any kind, for the bag on the gym page and its note."""
    rows = [r for s in ("a", "b", "train", "called", "combo") for r in list(app_tables.rounds.search(tables.order_by("created", ascending=False), user=user, side=s))[:1]]
    rows = [r for r in rows if r["events"]]
    if not rows:
        return None
    r = max(rows, key=lambda x: x["created"])
    st = r["stats"] or {}
    return {"at": C.iso(r["created"]), "secs": int(r["secs"] or 60), "device": r["device"], "events": r["events"], "punches": st.get("punches", 0),
            "top": st.get("top_speed", 0), "note": K.fix_note(r["events"], int(r["secs"] or 60), r["device"], st, stance_of(user))}


@anvil.server.callable(require_user=True)
def get_training():
    """The training page in one call."""
    me = C.require_user()
    train = [r for r in app_tables.rounds.search(user=me, side="train") if not B.ref_review(r["stats"])]
    last = last_round(me)
    d = data(me)
    return C.ok(ladder=ladder_view(me), best=max([r["score"] or 0 for r in train] or [0]), rounds=len(train), note=last["note"] if last else None,
                last_at=last["at"] if last else None, comparable=len(_comparable(me)), combos=len(app_tables.combos.search(owner=me)),
                bag=d.get("bag") or "black", bags=[{"key": k, "free": v} for k, v in BAGS.items()], extras=extras(me))
