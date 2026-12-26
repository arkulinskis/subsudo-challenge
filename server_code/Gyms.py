"""A real gym on Subsudo: members, this week's challenge and the screen on the wall.

  gym_members.shown   nobody appears on the screen, not even as a number, until they have said yes themselves
  gyms.screen_key     the secret link of the screen (#screen/<key>); the coach can renew it, the old one goes dark
  gym_rounds          one row per handed-in round of a week's challenge. A round under review never gets one.

Free: the screen and the weekly 60-second round for a gym of up to FREE_MEMBERS. One payment per gym opens up to
MAX_MEMBERS, a combination or a called round as the challenge, and the last weeks' winners (CFG.GYM_PRICE).
Nothing here touches ratings, records, points or belts.
"""
import datetime as dt
import re
import secrets

import anvil.server
import anvil.tables as tables
from anvil.tables import app_tables

from . import common as C
from . import Boxing as B
from . import Coach as K
from . import Fights
from . import Lifetime
from . import Training as T
from . import lifetime_config as CFG

FREE_MEMBERS, MAX_MEMBERS = CFG.GYM_FREE_MEMBERS, CFG.GYM_MAX_MEMBERS
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I/L
PLAIN = {"kind": "round", "secs": 60}


def monday(when=None):
    d = (when or C.now()).astimezone(dt.timezone.utc).date()
    return (d - dt.timedelta(days=d.weekday())).isoformat()


def _code():
    while True:
        c = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
        if app_tables.gyms.get(code=c) is None:
            return c


def _purchase(session):
    row = app_tables.lifetime_purchases.get(session=session) if session else None
    return row is not None and Lifetime._active(row, Lifetime.settings())


def paid(gym):
    """Is the gym licence open? Always while payments are off."""
    if not Lifetime.gate_on():
        return True
    return C.is_admin(gym["owner"]) or _purchase(gym["paid"])


def challenge(gym):
    """The challenge in force, falling back to the free 60-second round if the licence or the combination is gone."""
    ch = dict(gym["challenge"] or PLAIN)
    if ch["kind"] != "round" and not paid(gym):
        return dict(PLAIN)
    if ch["kind"] == "combo" and C.row_by_id(app_tables.combos, ch.get("combo")) is None:
        return dict(PLAIN)
    return ch


def ch_key(ch):
    return "%s:%s" % (ch["kind"], ch.get("combo") or ch.get("level") or ch.get("secs"))


def ch_view(ch):
    if ch["kind"] == "combo":
        c: dict = dict(app_tables.combos.get_by_id(ch["combo"]) or {})
        return {"kind": "combo", "title": c["title"], "text": "The coach's combination for 30 seconds. Order first, then rhythm.",
                "unit": "of 100", "steps": c["steps"], "secs": 30, "combo": ch["combo"], "token": c["token"]}
    if ch["kind"] == "called":
        lv = K.LEVELS[ch["level"]]
        return {"kind": "called", "title": "Called round, %s" % lv["name"], "text": "%d seconds. Answer every call." % lv["secs"],
                "unit": "of 100", "secs": lv["secs"], "level": ch["level"]}
    return {"kind": "round", "title": "One round, %d seconds" % ch["secs"], "text": "Your best clean round this week counts.",
            "unit": "points", "secs": ch["secs"]}


def _mine(user):
    """My membership row (a fighter belongs to one gym at a time)."""
    rows = app_tables.gym_members.search(user=user)
    return next((m for m in rows if m["gym"] is not None), None)


def _member_name(m):
    """The name this person chose for the screen, else their public name. Never made from an email address."""
    return m["screen_name"] or Fights.public_name(m["user"])


def board(gym, week, key, limit=10):
    """Best round of each member who agreed to be shown. Nothing about anybody else."""
    shown = {m["user"].get_id(): m for m in app_tables.gym_members.search(gym=gym, shown=True) if m["user"] is not None}
    best: dict = {}
    n: dict = {}
    for r in app_tables.gym_rounds.search(tables.order_by("created", ascending=True), gym=gym, week=week, ch=key):
        uid = r["user"].get_id() if r["user"] is not None else None
        if uid not in shown:
            continue
        n[uid] = n.get(uid, 0) + 1
        if uid not in best or (r["score"] or 0) > (best[uid]["score"] or 0):
            best[uid] = r
    rows = sorted(best.items(), key=lambda x: (-(x[1]["score"] or 0), x[1]["created"]))
    return [{"rank": i + 1, "name": _member_name(shown[uid]), "score": int(r["score"] or 0), "device": r["device"], "tries": n[uid],
             "detail": r["detail"] or ""} for i, (uid, r) in enumerate(rows[:limit])], sum(n.values())


def _member_view(gym, m, me):
    ch = challenge(gym)
    wk, key = monday(), ch_key(ch)
    mine = [r["score"] or 0 for r in app_tables.gym_rounds.search(gym=gym, user=me, week=wk, ch=key)]
    rows, _n = board(gym, wk, key, 5)
    out = {"id": gym.get_id(), "name": gym["name"], "challenge": ch_view(ch), "best": int(max(mine)) if mine else None, "tries": len(mine),
           "shown": bool(m["shown"]), "screen_name": m["screen_name"] or "", "name_now": _member_name(m), "coach": gym["owner"] == me,
           "board": rows, "week": wk}
    return out


def _coach_view(gym, me):
    ms = sorted(app_tables.gym_members.search(gym=gym), key=lambda m: m["joined"])
    is_paid = paid(gym)
    combos = [T.combo_view(c, me) for c in app_tables.combos.search(owner=me)]
    past = []
    if is_paid:
        for i in range(1, 5):
            wk = (dt.date.fromisoformat(monday()) - dt.timedelta(days=7 * i)).isoformat()
            keys = {r["ch"] for r in app_tables.gym_rounds.search(gym=gym, week=wk)}
            for k in sorted(keys):
                rows, _n = board(gym, wk, k, 1)
                if rows:
                    past.append({"week": wk, "name": rows[0]["name"], "score": rows[0]["score"]})
    return {"code": gym["code"], "screen_key": gym["screen_key"], "paid": is_paid, "gate": Lifetime.gate_on(), "price": CFG.GYM_PRICE,
            "free_members": FREE_MEMBERS, "max_members": MAX_MEMBERS, "places": MAX_MEMBERS if is_paid else FREE_MEMBERS,
            "members": [{"id": m.get_id(), "name": Fights.public_name(m["user"]), "shown": bool(m["shown"]), "screen_name": m["screen_name"] or "",
                         "me": m["user"] == me, "joined": C.iso(m["joined"])} for m in ms if m["user"] is not None],
            "combos": combos, "levels": [{"key": l, "name": K.LEVELS[l]["name"]} for l in K.LEVEL_ORDER], "past": past,
            "now": dict(challenge(gym)), "test_mode": Lifetime.gate_on() and Lifetime.test_mode()}


def _view(me):
    m = _mine(me)
    if m is None:
        return C.ok(gym=None, price=CFG.GYM_PRICE, gate=Lifetime.gate_on(), free_members=FREE_MEMBERS, max_members=MAX_MEMBERS, name=Fights.public_name(me))
    g = m["gym"]
    v = _member_view(g, m, me)
    return C.ok(gym=v, coach=_coach_view(g, me) if v["coach"] else None)


def gym_line(me):
    """One line for the gym page: my gym and this week's challenge, or None."""
    m = _mine(me)
    if m is None:
        return None
    g = m["gym"]
    ch = challenge(g)
    mine = [r["score"] or 0 for r in app_tables.gym_rounds.search(gym=g, user=me, week=monday(), ch=ch_key(ch))]
    v = ch_view(ch)
    return {"name": g["name"], "title": v["title"], "unit": v["unit"], "best": int(max(mine)) if mine else None}


def _own(me):
    m = _mine(me)
    if m is None or m["gym"]["owner"] != me:
        raise anvil.server.PermissionDenied("Only the coach who opened this gym can do that.")
    return m["gym"]


def _screen_name(value):
    name = C.text(value, 24)
    if "@" in name:
        return None, "That looks like an email address. Pick a ring name for the screen."
    return name, None


# ------------------------------------------------------------------------------------------------ members
@anvil.server.callable(require_user=True)
def get_my_gym():
    return _view(C.require_user())


@anvil.server.callable(require_user=True)
@tables.in_transaction
def create_gym(name):
    me = C.require_user()
    name = C.text(name, 40)
    if len(name) < 2 or "@" in name:
        return C.fail("Give the gym a name.")
    if _mine(me) is not None:
        return C.fail("You are in a gym already. Leave it first.")
    g = app_tables.gyms.add_row(name=name, owner=me, code=_code(), screen_key=secrets.token_urlsafe(18), challenge=dict(PLAIN), created=C.now())
    app_tables.gym_members.add_row(gym=g, user=me, shown=False, screen_name="", joined=C.now())
    return _view(me)


@anvil.server.callable
def peek_gym(code):
    """The name behind a join code, so people see what they join."""
    if C.rate_limited("gym_code", 30, 3600):
        return C.fail("That's a lot of codes. Try again in an hour.")
    g = app_tables.gyms.get(code=C.text(code, 10).upper())
    return C.ok(name=g["name"]) if g is not None else C.fail("No gym has that code. Check it with your coach.")


@anvil.server.callable(require_user=True)
@tables.in_transaction
def join_gym(code, shown=False, screen_name=""):
    me = C.require_user()
    if C.rate_limited("gym_code", 30, 3600):
        return C.fail("That's a lot of codes. Try again in an hour.")
    g = app_tables.gyms.get(code=C.text(code, 10).upper())
    if g is None:
        return C.fail("No gym has that code. Check it with your coach.")
    if _mine(me) is not None:
        return C.fail("You are in a gym already. Leave it first.")
    name, err = _screen_name(screen_name)
    if err:
        return C.fail(err)
    if len(app_tables.gym_members.search(gym=g)) >= (MAX_MEMBERS if paid(g) else FREE_MEMBERS):
        return C.fail("This gym is full. Ask the coach to make room.")
    app_tables.gym_members.add_row(gym=g, user=me, shown=bool(shown), screen_name=name, joined=C.now())
    return _view(me)


@anvil.server.callable(require_user=True)
def set_gym_me(shown, screen_name):
    """Am I on the screen, and under which name? Takes effect at the screen's next refresh."""
    me = C.require_user()
    m = _mine(me)
    if m is None:
        return C.fail("You aren't in a gym.")
    name, err = _screen_name(screen_name)
    if err:
        return C.fail(err)
    m.update(shown=bool(shown), screen_name=name)
    return _view(me)


@anvil.server.callable(require_user=True)
def leave_gym():
    """Leaving takes your rounds off the gym's board too. A coach closes the gym instead."""
    me = C.require_user()
    m = _mine(me)
    if m is None:
        return C.fail("You aren't in a gym.")
    g = m["gym"]
    if g["owner"] == me:
        return C.fail("You opened this gym. Close it instead.")
    for r in list(app_tables.gym_rounds.search(gym=g, user=me)):
        r.delete()
    m.delete()
    return _view(me)


# ------------------------------------------------------------------------------------------------ the coach
@anvil.server.callable(require_user=True)
def remove_gym_member(member_id):
    me = C.require_user()
    g = _own(me)
    m = C.row_by_id(app_tables.gym_members, member_id)
    if m is None or m["gym"] != g or m["user"] == me:
        return C.fail("That isn't a member you can remove.")
    for r in list(app_tables.gym_rounds.search(gym=g, user=m["user"])):
        r.delete()
    m.delete()
    return _view(me)


@anvil.server.callable(require_user=True)
def renew_gym_link(which):
    """A new screen link (the old one goes dark) or a new join code."""
    me = C.require_user()
    g = _own(me)
    if which == "screen":
        g["screen_key"] = secrets.token_urlsafe(18)
    elif which == "code":
        g["code"] = _code()
    else:
        return C.fail("Nothing to renew.")
    return _view(me)


@anvil.server.callable(require_user=True)
def set_gym_challenge(ch):
    me = C.require_user()
    g = _own(me)
    ch = ch if isinstance(ch, dict) else {}
    kind = ch.get("kind")
    if kind == "round":
        new = {"kind": "round", "secs": ch.get("secs") if ch.get("secs") in B.ROUND_SECS else 60}
    elif kind in ("combo", "called"):
        if not paid(g):
            return C.fail("A combination or a called round as the challenge comes with the gym licence.")
        if kind == "combo":
            c = C.row_by_id(app_tables.combos, ch.get("combo"))
            if c is None or c["owner"] != me:
                return C.fail("Record the combination first, then pick it here.")
            new = {"kind": "combo", "combo": c.get_id()}
        else:
            if ch.get("level") not in K.LEVELS:
                return C.fail("Pick a level.")
            new = {"kind": "called", "level": ch["level"]}
    else:
        return C.fail("Pick a challenge.")
    g["challenge"] = new
    return _view(me)


@anvil.server.callable(require_user=True)
def close_gym():
    """Deletes the gym, its member list and its board. Members keep their accounts, bouts and own rounds."""
    me = C.require_user()
    g = _own(me)
    for r in list(app_tables.gym_rounds.search(gym=g)):
        r.delete()
    for m in list(app_tables.gym_members.search(gym=g)):
        m.delete()
    g.delete()
    return _view(me)


# ------------------------------------------------------------------------------------------------ rounds for the board
@anvil.server.callable(require_user=True)
def gym_start(stance=None):
    me = C.require_user()
    m = _mine(me)
    if m is None:
        return C.fail("Join a gym first.")
    if C.rate_limited("scripts", 80, 3600):
        return C.fail("That's a lot of rounds for one hour. Rest is training too.")
    g = m["gym"]
    ch = challenge(g)
    extra = {"gym": g.get_id(), "week": monday(), "ch": ch_key(ch)}
    st = T.stance_of(me, stance)
    if ch["kind"] == "combo":
        c: dict = dict(app_tables.combos.get_by_id(ch["combo"]) or {})
        return C.ok(**T.issue("gym", "combo", {"steps": c["steps"], "name": c["title"], "secs": 30, "pace": "full"}, st, extra))
    if ch["kind"] == "called":
        # everybody in the gym gets the same calls this week
        return C.ok(**T.issue("gym", "called", {"level": ch["level"], "secs": K.LEVELS[ch["level"]]["secs"], "pace": "full",
                                               "seed": "%s-%s" % (extra["gym"], extra["week"])}, st, extra))
    return C.ok(**T.issue("gym", "round", {"secs": ch["secs"], "name": "Gym challenge"}, st, extra))


@anvil.server.callable(require_user=True)
def gym_save(ticket, rnd):
    """A round for the board: phone or camera only, through the ref, and never one that is under review."""
    me = C.require_user()
    m = _mine(me)
    now = anvil.server.session.get("script")
    if m is None or not isinstance(now, dict) or now.get("row") != "gym" or now["extra"].get("gym") != m["gym"].get_id():
        return C.fail("Start the challenge from your gym's page.")
    if (rnd or {}).get("device") not in B.DEVICES:
        return C.fail("The gym's board takes phone and camera rounds, not taps.")
    got, err = T.redeem(ticket, rnd, pads=False)
    if got is None:
        return C.fail(err)
    t, clean, events, stats, score, flags = got
    out = T._result(t, clean, events, stats, score)
    stats["ref_id"] = "gym-" + t["extra"]["ch"]
    app_tables.rounds.add_row(user=me, side="gym", who=Fights.F.ring_name(me), device=clean["device"], secs=clean["secs"], stats=stats,
                              events=events, score=score, flags=flags, created=C.now(), is_demo=False)
    value = stats["script"]["score"] if stats.get("script") else score
    out["value"] = value
    if out["counts"]:
        sc = stats.get("script")
        detail = ("%d of %d calls clean" % (sc["clean"], sc["calls"])) if sc else "%d punches" % stats["punches"]
        app_tables.gym_rounds.add_row(gym=m["gym"], user=me, week=t["extra"]["week"], ch=t["extra"]["ch"], score=value,
                                      device=clean["device"], detail=detail, created=C.now())
    out["gym"] = _member_view(m["gym"], m, me)
    return C.ok(**out)


# ------------------------------------------------------------------------------------------------ the screen
@anvil.server.callable
def gym_screen(key):
    """Everything the TV shows. Whoever has the secret link sees exactly what hangs on the wall, nothing more."""
    if not isinstance(key, str) or not 16 <= len(key) <= 60:
        return C.fail("This screen link doesn't work. Ask the coach for the current one.")
    g = app_tables.gyms.get(screen_key=key)
    if g is None:
        return C.fail("This screen link was renewed. Ask the coach for the current one.")
    ch = challenge(g)
    wk = monday()
    rows, n = board(g, wk, ch_key(ch))
    left = (dt.datetime.fromisoformat(wk).replace(tzinfo=dt.timezone.utc) + dt.timedelta(days=7) - C.now()).total_seconds()
    lw = (dt.date.fromisoformat(wk) - dt.timedelta(days=7)).isoformat()
    last = []
    for k in sorted({r["ch"] for r in app_tables.gym_rounds.search(gym=g, week=lw)}):
        last += board(g, lw, k, 1)[0]
    v = ch_view(ch)
    v.pop("token", None)
    v.pop("combo", None)
    return C.ok(name=g["name"], challenge=v, rows=rows, rounds=n, code=g["code"], hours_left=max(0, int(left // 3600)),
                last=last[0]["name"] if len(last) == 1 else None, at=C.iso(C.now()))


# ------------------------------------------------------------------------------------------------ the licence
@anvil.server.callable(require_user=True)
def gym_checkout():
    """Stripe Checkout for this gym, once. Recorded with the other one-time purchases, so capture, cancel and refund
    work in Admin -> Lifetime sales; the gym remembers which payment is its own."""
    me = C.require_user()
    g = _own(me)
    s = Lifetime.settings()
    if not Lifetime.gate_on(s):
        return C.fail("Everything is free right now, so there is nothing to buy.")
    if paid(g):
        return C.fail("This gym already has its licence.")
    origin = (anvil.server.get_app_origin() or "").rstrip("/")
    fields = [("mode", "payment"), ("success_url", origin + "/#gym/paid/{CHECKOUT_SESSION_ID}"), ("cancel_url", origin + "/#gym"),
              ("client_reference_id", Lifetime.user_ref(me)), ("customer_email", me["email"] or ""), ("payment_method_types[0]", "card"),
              ("line_items[0][quantity]", "1"), ("line_items[0][price_data][currency]", s["currency"]),
              ("line_items[0][price_data][unit_amount]", str(int(round(float(CFG.GYM_PRICE) * 100)))),
              ("line_items[0][price_data][product_data][name]", "Subsudo: gym licence"),
              ("line_items[0][price_data][product_data][description]", "One gym, up to %d members, one payment." % MAX_MEMBERS),
              ("payment_intent_data[capture_method]", s["capture"]), ("payment_intent_data[description]", "Subsudo gym licence"),
              ("payment_intent_data[metadata][lifetime]", "1"), ("payment_intent_data[metadata][gym]", g.get_id()),
              ("metadata[lifetime]", "1"), ("metadata[gym]", g.get_id()), ("allow_promotion_codes", "true")]
    try:
        r = Lifetime._stripe("checkout/sessions", fields)
    except Exception as e:
        print("Gym checkout failed: %r" % (e,))
        return C.fail("We couldn't reach the payment page. Please try again in a minute.")
    url = str(r.get("url") or "") if isinstance(r, dict) else ""
    return C.ok(url=url) if url.startswith("https://") else C.fail("We couldn't reach the payment page.")


@anvil.server.callable(require_user=True)
def gym_paid(session_id):
    """Back from Stripe: check that this payment is for this gym, then open the licence."""
    me = C.require_user()
    g = _own(me)
    sid = C.text(session_id, 120)
    if not re.fullmatch(r"cs_(live|test)_\w+", sid) or not Lifetime.stripe_key():
        return C.fail("That payment link isn't valid.")
    try:
        session = Lifetime._stripe("checkout/sessions/" + sid, [("expand[]", "payment_intent")], method="GET")
    except Exception as e:
        print("Gym confirm failed: %r" % (e,))
        return C.fail("We couldn't check the payment yet. Refresh in a minute.")
    if (session.get("metadata") or {}).get("gym") != g.get_id():
        return C.fail("That payment belongs to something else.")
    pi = session.get("payment_intent") if isinstance(session.get("payment_intent"), dict) else None
    row = Lifetime._record(session, pi)
    if row is None:
        return C.fail("Stripe hasn't confirmed this payment. If you were charged, it will show up soon.")
    row["note"] = "Gym licence: " + g["name"]
    g["paid"] = sid
    return _view(me)
