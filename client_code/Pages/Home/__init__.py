from anvil import *
from anvil.js import window

from ._anvil_designer import HomeTemplate
from ... import lifetime, router, ss, state


class Home(HomeTemplate):
    """#home, the gym: who you are in one line, ONE thing to do now (_next picks it), your own bag with your belts on the
    wall and your last round to replay, the note from that round, four quiet ways to go on, and everything else folded.
    One call: get_gym. First it claims a guest bout fought on this device before signing up
    (Pages/Invite leaves the token in the browser's storage under 'claim') and the round played on #try
    (storage 'try_round', saved once as bag work)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._claim()
        d = state.call("get_gym")
        if d:
            self._draw(d)

    def _claim(self):
        self._claim_try()
        if not state.me().get("stance") and window.SS.stance() == "southpaw":
            state.call_quiet("set_stance", "southpaw")  # chosen before there was an account
        c = ss.store_dict("claim", None)
        if not c or not c.get("token"):
            return
        state.store_set("claim", None)
        r = state.call_quiet("claim_invite", c["token"], c.get("key"))
        if isinstance(r, dict) and r.get("ok") and not r.get("already"):
            state.toast("Your invite bout is on your record (+%s points)" % r.get("points", 0), "ok")

    def _claim_try(self):
        """The round played on #try before signing up (under 24 hours old) goes into bag work, once."""
        t = ss.try_round_saved()
        if not t or t.get("claimed"):
            return
        ss.try_round_mark(claimed=True)  # marked first: a failed call never saves it twice
        r = state.call_quiet("save_training", t["round"])
        if isinstance(r, dict) and r.get("ok"):
            state.toast("+%s point: your try-out round" % r["points"] if r.get("points") else
                        "Your try-out round is in your bag work", "ok")

    def _draw(self, d):
        me, rank = d["me"], d["rank"]
        self.d = d
        self.face.fighter = me
        self.ring.text = me["ring"]
        state.heading(self.ring, 1)
        r = me["record"]
        left = 3 - (me.get("fights") or 0)
        where = "%s to get ranked" % state.plural(left, "ranked bout") if me.get("provisional") else "#%s in the world" % rank["global"] if rank.get("global") else ""
        city = "#%s in %s" % (rank["city"], me["city"]) if rank.get("city") else me.get("city") or ""
        self.standing.text = "  ·  ".join(x for x in ["%s, %s" % (me["rating"], me["tier"]) if me.get("tier") else str(me["rating"]),
                                                          "%s-%s-%s" % (r["w"], r["l"], r["d"]), where, city] if x)
        state.set_attr(self.record_link, "href", router.href("fighter", me["id"]))
        self._next(d)
        belts = list(me.get("belts") or [])
        self.bag.setup(d["bag"], belts)
        lr = d.get("last_round")
        self.replay_button.visible = bool(lr)
        note = (lr or {}).get("note")
        self.note.note = note if note and note["key"] != "thin" else None
        self._looks(d["bag"])
        g, lad = d.get("gym"), d["ladder"]
        ways = [{"icon": "megaphone", "title": "Call someone out", "text": "Any fighter, any city.", "href": "#find"},
                {"icon": "send", "title": "Challenge a friend", "text": "Send a link. No account needed.", "href": "#fight/invite"},
                {"icon": "flag", "title": "Open call-out", "text": "Post a round. First taker fights it.", "href": "#fight/open"},
                {"icon": "bag", "title": "Training", "text": "Called rounds, combinations, the beginner ladder.",
                 "side": "%d of %d" % (len(lad["done"]), lad["total"]) if lad["started"] and lad["next"] else "", "href": "#train"}]
        if g:
            ways.append({"icon": "users", "title": g["name"], "text": "This week: " + g["title"], "side": "best %d" % g["best"] if g["best"] is not None else "", "href": "#gym"})
        self.ways.items = ways
        # everything else, folded
        rest = d["to_answer"][1:]
        self.corner_part.visible = bool(rest)
        self.dom_nodes["corner_sum"].textContent = "%d more call-outs waiting for you" % len(rest) if len(rest) != 1 else "One more call-out waiting for you"
        self.to_answer.items = [{"b": b} for b in rest]
        self.waiting_part.visible = bool(d["waiting"])
        self.dom_nodes["waiting_sum"].textContent = "Waiting for an answer (%d)" % len(d["waiting"])
        self.waiting.items = [{"b": b, "share": True} for b in d["waiting"]]
        self.recent_part.visible = bool(d["recent"])
        self.recent.items = [{"b": b, "words": False} for b in d["recent"]]
        self.fair_part.visible = bool(d["suggested"])
        self.suggested.items = d["suggested"]
        self.dom_nodes["city_sum"].textContent = me.get("city") or "Your city"
        self.city_board_part.visible = bool(d["city_top"])
        self.city_board.items = [{"i": i + 1, "f": f} for i, f in enumerate(d["city_top"])]
        self.city_note.visible = not d["city_top"]
        self.city_note.text = ("Nobody ranked in %s yet. Three ranked bouts and that belt could be yours." % me["city"]) if me.get("city") \
            else "Add your city to your fighter card to see your city's board."

    def _next(self, d):
        """The one thing to do now: answer somebody > set up the card > a started ladder > pick a face > find a fight."""
        lad = d["ladder"]
        state.heading(self.next_title, 2)
        if d["to_answer"]:
            b = d["to_answer"][0]
            who = ss.bout_name(b["a"])
            pick = (who + " called you out", "One round, %s seconds. Their score is sealed until you answer." % b["secs"], router.href("fight", "answer", b["id"]), "Fight back")
        elif d.get("needs_card"):
            pick = ("Pick a ring name and a city", "They put you on your city's board and let you call people out.", "#profile", "Fighter card")
        elif lad["started"] and lad["next"] and not lad["rest"]:
            pick = (lad["title"], "Beginner ladder, session %d of %d." % (len(lad["done"]) + 1, lad["total"]), router.href("ladder", lad["next"]), "Start session")
        elif not d["me"].get("avatar"):
            pick = ("Build your fighter", "The face, kit and gloves your opponents see.", "#locker", "Locker room")
        else:
            pick = ("Nobody is waiting for you", "Pick somebody close to your rating and throw the first round.", "#find", "Find a fight")
        self.next_title.text, self.next_text.text = pick[0], pick[1]
        state.set_attr(self.next_link, "href", pick[2])
        self.dom_nodes["next_go"].textContent = pick[3]

    # ---- your bag
    def _looks(self, now):
        box = self.dom_nodes["looks"]
        box.innerHTML = ""
        for b in self.d["bags"]:
            el = ss.loose(window.document.createElement("button"))
            el.type = "button"
            locked = not b["free"] and not self.d["extras"]
            el.className = "sg-swatch" + (" on" if b["key"] == now else "")
            el.style.background = window.SS.BAGS[b["key"]][0]
            el.setAttribute("aria-pressed", "true" if b["key"] == now else "false")
            el.setAttribute("aria-label", b["key"].title() + " leather" + (", part of the fighter's extras" if locked else ""))
            el.addEventListener("click", self._look_setter(b["key"], locked))
            box.appendChild(el)

    def _look_setter(self, key, locked):
        def pick(event):
            if locked and not lifetime.gate("This leather"):
                return
            if state.call("set_bag", key):
                self.bag.look(key)
                self._looks(key)
        return pick

    @handle("replay_button", "click")
    def replay_button_click(self, **event_args):
        if self.replay_button.text == "Stop":
            self.bag.stop_replay()
            self._replayed()
            return
        if self.bag.replay(self.d["last_round"]["events"], self._replayed):
            self.replay_button.text = "Stop"

    def _replayed(self, *args):
        self.replay_button.text = "Replay your last round"
