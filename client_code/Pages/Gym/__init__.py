from anvil import *
from anvil.js import window

from ._anvil_designer import GymTemplate
from ... import router, ss, state


class Gym(GymTemplate):
    """#gym: join or open a gym; then this week's challenge, the board and "am I on the screen"; for its coach also the
    code, the screen link, the challenge, members and the licence. #gym/join/<code> opens the join question,
    #gym/paid/<session> comes back from Stripe."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.g, self.co, self.code = ss.loose(None), ss.loose(None), ""
        for b in (self.join_name, self.me_name):
            state.set_control_attr(b, "maxlength", 24)
        state.set_control_attr(self.name_box, "maxlength", 40)
        state.set_control_attr(self.code_box, "maxlength", 6)
        state.set_control_attr(self.ch_pick, "aria-label", "Challenge")
        for h, n in ((self.join_title, 1), (self.gym_name, 1), (self.ch_title, 2)):
            state.heading(h, n)
        self._show("")
        if args and args[0] == "paid" and len(args) > 1:
            r = state.call("gym_paid", args[1])
            router.replace("gym")
            if r:
                state.toast("Thank you. The gym licence is on.", "ok")
        d = state.call("get_my_gym")
        if not d:
            return
        if args and args[0] == "join" and len(args) > 1 and not d["gym"]:
            self._ask(args[1])
        else:
            self._draw(d)

    def _show(self, which):
        for name, part in (("none", self.none_part), ("join", self.join_part), ("gym", self.gym_part)):
            part.visible = name == which

    def _draw(self, d):
        if not d:
            return
        self.drill.stop()
        g = self.g = d["gym"]
        self.co = d.get("coach")
        if not g:
            self._show("none")
            self.offer_text.text = "Free for up to %d members: the weekly round, the board and the screen." % d["free_members"] + (
                " More members and your own combinations as the challenge: $%d once per gym." % d["price"] if d["gate"] else " A combination or a called round as the challenge too.")
            return
        self._show("gym")
        self.gym_name.text = g["name"]
        ch = g["challenge"]
        self.ch_title.text = "This week: " + ch["title"]
        self.ch_text.text = ch["text"] + " Phone or camera."
        self.ch_mine.text = ("Your best: %d %s, %s." % (g["best"], ch["unit"], state.plural(g["tries"], "try", "tries"))) if g["best"] is not None else "You haven't tried yet."
        self.ch_fig_box.visible = ch["kind"] == "combo"
        if ch["kind"] == "combo":
            st = ch["steps"]
            self.ch_figure.loop("".join(s[1] for s in st), st[-1][0] + 2000, [s[0] for s in st])
        self.board.items = [{"title": "%d. %s" % (r["rank"], r["name"]), "side": str(r["score"])} for r in g["board"]]
        self.board_empty.visible = not g["board"]
        self.dom_nodes["me_sum"].textContent = "You are on the screen as %s" % g["name_now"] if g["shown"] else "You are not on the screen"
        self.me_shown.checked, self.me_name.text = g["shown"], g["screen_name"]
        self.leave_button.visible = not g["coach"]
        self.coach_part.visible = bool(self.co)
        if self.co:
            self._draw_coach(self.co)

    def _draw_coach(self, c):
        self.coach_rows.items = [
            {"icon": "ranks", "title": "The screen", "text": "Open this link on the TV. Only people who agreed are on it.", "act": "Copy the link", "on_act": self._copy_screen,
             "drop": "New link", "on_drop": self._renewer("screen", "The old screen link goes dark at once.")},
            {"icon": "users", "title": "Join code: " + c["code"], "text": "%d of %d places taken." % (len(c["members"]), c["places"]), "act": "Copy the invite", "on_act": self._copy_join,
             "drop": "New code", "on_drop": self._renewer("code", "The old code stops working. Members stay.")}]
        items = [("One round, %d seconds" % s, "round:%d" % s) for s in (30, 60, 90)]
        tag = "" if c["paid"] else " (gym licence)"
        items += [("Called round, %s%s" % (l["name"], tag), "called:" + l["key"]) for l in c["levels"]]
        items += [("Your combination: %s%s" % (x["title"], tag), "combo:" + x["id"]) for x in c["combos"]]
        self.ch_pick.items = items
        now = c["now"]
        want = "%s:%s" % (now["kind"], now.get("combo") or now.get("level") or now.get("secs"))
        self.ch_pick.selected_value = want if want in [i[1] for i in items] else items[0][1]
        self.dom_nodes["mem_sum"].textContent = "Members (%d)" % len(c["members"])
        self.members.items = [{"title": m["name"] + (" (you)" if m["me"] else ""), "text": ("On the screen as " + (m["screen_name"] or m["name"])) if m["shown"] else "Not on the screen",
                               "drop": None if m["me"] else "Remove", "on_drop": self._remover(m)} for m in c["members"]]
        self.past_box.visible = bool(c["past"])
        self.past.items = [{"title": p["name"], "text": "Week of " + ss.date_text(p["week"]), "side": str(p["score"])} for p in c["past"]]
        self.licence_box.visible = c["gate"]
        self.buy_button.visible = not c["paid"]
        self.lic_test.visible = bool(c["test_mode"]) and not c["paid"]
        self.lic_title.text = "This gym has its licence" if c["paid"] else "$%d once for this gym" % c["price"]
        self.lic_text.text = "Up to %d members, any challenge." % c["max_members"] if c["paid"] else \
            "Up to %d members instead of %d, your own combinations and called rounds as the challenge, and the best of the last four weeks. No subscription." % (c["max_members"], c["free_members"])

    # ---- joining and opening
    def _ask(self, code):
        r = state.call("peek_gym", code)
        if not r:
            d = state.call("get_my_gym")
            self._draw(d)
            return
        self.code = code
        self.join_title.text = "Join %s?" % r["name"]
        self._show("join")

    @handle("code_box", "pressed_enter")
    @handle("find_button", "click")
    def find_button_click(self, **event_args):
        if (self.code_box.text or "").strip():
            self._ask(self.code_box.text.strip())

    @handle("join_button", "click")
    def join_button_click(self, **event_args):
        r = state.call("join_gym", self.code, bool(self.join_shown.checked), self.join_name.text or "")
        if r:
            router.replace("gym")
            self._draw(r)

    @handle("open_button", "click")
    def open_button_click(self, **event_args):
        self._draw(state.call("create_gym", self.name_box.text or ""))

    # ---- the challenge
    @handle("go_button", "click")
    def go_button_click(self, **event_args):
        self._after = ss.loose(None)

        def save(ticket, rnd):
            r = state.call("gym_save", ticket, rnd)
            self._after = r
            return r

        def done(results):
            r = self._after
            if not r:
                return ""
            if not r["counts"]:
                return "The ref wants a second look at this one, so it isn't on the board."
            return "On the board: your best this week is %d." % r["gym"]["best"] + ("" if r["gym"]["shown"] else " Only you can see it: you are not on the screen.")

        if self.drill.begin(lambda: state.call("gym_start", window.SS.stance()), save, devices=("camera", "phone"), next_text="Back to the gym", next_href="#gym", on_done=done):
            self._show("")
            window.scrollTo(0, 0)

    # ---- me on the screen
    @handle("me_save", "click")
    def me_save_click(self, **event_args):
        r = state.call("set_gym_me", bool(self.me_shown.checked), self.me_name.text or "")
        if r:
            state.toast("Saved. The screen follows within half a minute.", "ok")
            self._draw(r)

    @handle("leave_button", "click")
    def leave_button_click(self, **event_args):
        if confirm("Your rounds come off this gym's board.", title="Leave %s?" % self.g["name"], buttons=[("Stay", False), ("Leave", True)], role="app-dialog"):
            self._draw(state.call("leave_gym"))

    # ---- the coach
    def _base(self):
        return window.location.origin + window.location.pathname

    def _copy_screen(self):
        ss.copy(self._base() + router.href("screen", self.co["screen_key"]))

    def _copy_join(self):
        ss.copy(self._base() + router.href("gym", "join", self.co["code"]))

    def _renewer(self, which, text):
        def renew():
            if confirm(text, title="Make a new one?", buttons=[("Keep it", False), ("Make a new one", True)], role="app-dialog"):
                r = state.call("renew_gym_link", which)
                if r:
                    state.toast("Done. Copy the new one.", "ok")
                    self._draw(r)
        return renew

    def _remover(self, m):
        def remove():
            if confirm("Their rounds come off the board too.", title="Remove %s?" % m["name"], buttons=[("Keep them", False), ("Remove", True)], role="app-dialog"):
                self._draw(state.call("remove_gym_member", m["id"]))
        return remove

    @handle("ch_save", "click")
    def ch_save_click(self, **event_args):
        kind, v = str(self.ch_pick.selected_value).split(":", 1)
        ch = {"kind": "round", "secs": int(v)} if kind == "round" else {"kind": "called", "level": v} if kind == "called" else {"kind": "combo", "combo": v}
        r = state.call("set_gym_challenge", ch)
        if r:
            state.toast("That's this week's challenge.", "ok")
            self._draw(r)

    @handle("buy_button", "click")
    def buy_button_click(self, **event_args):
        r = state.call("gym_checkout")
        if r:
            window.location.href = r["url"]

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        if confirm("The gym, its member list and its board are deleted. Everybody keeps their own account, bouts and rounds.", title="Close %s?" % self.g["name"],
                   buttons=[("Keep it open", False), ("Close it", True)], role="app-dialog"):
            self._draw(state.call("close_gym"))
