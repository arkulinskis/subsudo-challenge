from anvil import *
from anvil.js import window

from ._anvil_designer import ComboTemplate
from ... import lifetime, router, ss, state

NAMES = {"1": "Jab", "2": "Cross", "3": "Lead hook", "4": "Rear hook", "5": "Lead uppercut", "6": "Rear uppercut", "b": "Block"}


class Combo(ComboTemplate):
    """#combo (members): yours and your coach's. #combo/new: ten seconds of camera or pads -> steps to check -> a link.
    #combo/<token> (anyone): the figure shows it at the coach's own timing, then "throw it back" for 30 seconds."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.c = ss.loose(None)
        self.pace.items = [("As the coach threw it", "full"), ("A little slower", "easy"), ("Slow", "slow")]
        state.set_control_attr(self.pace, "aria-labelledby", "cb-p")
        state.set_control_attr(self.c_name, "maxlength", 50)
        state.set_control_attr(self.c_note, "maxlength", 200)
        arg = args[0] if args else ""
        if not arg and not state.me() or arg == "new" and not state.me():
            router.remember_after(window.location.hash)
            self._show("")
            window.setTimeout(lambda: router.go("auth"), 0)
        elif not arg:
            self._list()
        elif arg == "new":
            self._new()
        else:
            self._view(arg)

    def _show(self, which):
        for name, part in (("list", self.list_part), ("new", self.new_part), ("view", self.view_part), ("gone", self.gone_part)):
            part.visible = name == which
        window.scrollTo(0, 0)

    @staticmethod
    def _words(steps):
        return ", ".join(NAMES[s[1]] for s in steps)

    # ---- the list
    def _list(self):
        self._show("list")
        d = state.call("list_combos")
        if not d:
            return
        self.empty.visible = not d["mine"] and not d["coach"]
        self.rows.items = [{"title": c["title"], "text": self._words(c["steps"]), "side": "" if c["mine"] else "from " + c["by"], "href": router.href("combo", c["token"]),
                            "drop": "Delete" if c["mine"] else None, "on_drop": self._dropper(c)} for c in d["coach"] + d["mine"]]

    def _dropper(self, c):
        def drop():
            if confirm("Its link stops working.", title="Delete %s?" % c["title"], buttons=[("Keep it", False), ("Delete", True)], role="app-dialog"):
                if state.call("delete_combo", c["id"]):
                    self._list()
        return drop

    # ---- recording one
    def _new(self):
        self._show("new")
        self.record_part.visible, self.check_part.visible = True, False
        self.recorder.start(self._recorded, secs=10, devices=("camera", "pads"), keep_label="Use this", start_label="Record")

    def _recorded(self, rnd):
        r = state.call("combo_read", rnd, window.SS.stance())
        if not r:
            return False
        self._check(r["steps"])
        return True

    @handle("typed_button", "click")
    def typed_button_click(self, **event_args):
        m = [ch for ch in (self.typed.text or "").lower() if ch in NAMES][:8]
        if len(m) < 2:
            state.toast("Type 2 to 8 moves, for example 1 2 3.", "error")
            return
        self._check([[i * 500, k] for i, k in enumerate(m)])

    def _check(self, steps):
        self.recorder.stop()
        self.record_part.visible, self.check_part.visible = False, True
        self._set_steps(steps)

    def _set_steps(self, steps):
        t0 = steps[0][0] if steps else 0
        self._steps = [[t - t0, m] for t, m in steps]
        self.steps.items = [{"i": i, "t": s[0], "gap": s[0] - self._steps[i - 1][0] if i else 0, "m": s[1], "names": NAMES, "set": self._set_move, "drop": self._drop_move}
                            for i, s in enumerate(self._steps)]
        self._show_steps(self.check_figure, self._steps)

    @staticmethod
    def _show_steps(fig, steps):
        if steps:
            fig.loop("".join(s[1] for s in steps), steps[-1][0] + 2000, [s[0] for s in steps])

    def _set_move(self, i, m):
        self._steps[i][1] = m
        self._show_steps(self.check_figure, self._steps)

    def _drop_move(self, i):
        if len(self._steps) <= 2:
            state.toast("A combination has at least two moves.")
            return
        self._set_steps(self._steps[:i] + self._steps[i + 1:])

    @handle("redo_button", "click")
    def redo_button_click(self, **event_args):
        self._new()

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        r = state.call("save_combo", self.c_name.text or "", self.c_note.text or "", self._steps)
        if r:
            router.go("combo", r["combo"]["token"])
        elif lifetime.badge() and "extras" in str(self._limit()):
            lifetime.offer("More than two combinations")

    def _limit(self):
        d = state.call_quiet("list_combos")
        return "extras" if d and len(d["mine"]) >= d["free"] else ""

    # ---- one combination
    def _view(self, token):
        d = state.call_quiet("get_combo", token)
        if not isinstance(d, dict) or not d.get("ok"):
            self._show("gone")
            return
        self._show("view")
        c = self.c = d["combo"]
        self.c_title.text = c["title"]
        state.heading(self.c_title, 1)
        self.c_by.text = "Yours" if c["mine"] else "From " + c["by"]
        self.c_moves.text = self._words(c["steps"])
        self.c_text.text, self.c_text.visible = c["note"], bool(c["note"])
        self.tries.text = ("Your tries: " + ", ".join(str(t["score"]) for t in reversed(d["tries"]))) if d["tries"] else ""
        self.guest_note.visible = not state.me()
        self._show_steps(self.figure, c["steps"])

    @handle("pace", "change")
    def pace_change(self, **event_args):
        k = {"slow": .65, "easy": .8}.get(self.pace.selected_value, 1.0)
        self._show_steps(self.figure, [[int(s[0] / k), s[1]] for s in self.c["steps"]])

    @handle("link_button", "click")
    def link_button_click(self, **event_args):
        ss.copy(window.location.origin + window.location.pathname + router.href("combo", self.c["token"]))

    @handle("try_button", "click")
    def try_button_click(self, **event_args):
        c, pace = self.c, self.pace.selected_value
        ok = self.drill.begin(lambda: state.call("combo_start", c["token"], pace, 30, window.SS.stance()), lambda t, r: state.call("script_save", t, r),
                              devices=("camera", "phone", "pads"), next_text="All combinations" if state.me() else "Join, free",
                              next_href="#combo" if state.me() else "#auth/signup")
        if ok:
            self.view_part.visible = False
