from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import LadderTemplate
from ... import router, ss, state


class Ladder(LadderTemplate):
    """#ladder: the six weeks as a list with the next session on top. #ladder/2-1: one session: the figure, three cues,
    then either a guided hold (nothing counted) or called rounds. Finishing ticks it off (ladder_done)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._w, self.key = ss.loose(None), args[0] if args else None
        d = state.call("get_ladder")
        if not d:
            return
        self.weeks_data = d["weeks"]
        self.day = self._find(self.key)
        self._show("day" if self.day else "list")
        if self.day:
            self._draw_day()
        else:
            self._draw_list(d["state"])

    def _find(self, key):
        try:
            a, b = (int(x) for x in str(key).split("-"))
            return self.weeks_data[a - 1]["days"][b - 1] if a > 0 and b > 0 else None
        except (ValueError, IndexError):
            return None

    def _show(self, which):
        for name, part in (("list", self.list_part), ("day", self.day_part), ("hold", self.hold_part), ("done", self.done_part)):
            part.visible = name == which
        if self._w is not None:
            self._w.destroy()
            self._w = None
        window.scrollTo(0, 0)

    def _draw_list(self, st):
        state.heading(self.next_title, 2)
        done, nxt = set(st["done"]), st["next"]
        rows = []
        for wi, wk in enumerate(self.weeks_data):
            for di, day in enumerate(wk["days"]):
                key = "%d-%d" % (wi + 1, di + 1)
                rows.append({"title": day["title"], "text": "Week %d: %s" % (wi + 1, wk["title"]) if di == 0 else "", "done": key in done, "on": key == nxt,
                             "side": "done" if key in done else self._length(day), "href": router.href("ladder", key), "go": "Again" if key in done else "Open"})
        self.weeks.items = rows
        self.reset_button.visible = bool(done)
        if not nxt:
            self.next_title.text = "You climbed the whole ladder"
            self.next_text.text = "Eighteen sessions. Now throw a round at somebody."
            state.set_attr(self.next_link, "href", "#find")
            self.dom_nodes["next_go"].textContent = "Find a fight"
            return
        self.next_title.text = ("Rest today. Next: " if st["rest"] else "") + st["title"]
        self.next_text.text = "You trained in the last 20 hours. Tomorrow is soon enough." if st["rest"] else \
            "Session %d of %d. %s." % (len(done) + 1, st["total"], self._length(self._find(nxt)))
        state.set_attr(self.next_link, "href", router.href("ladder", nxt))
        self.next_link.classes["primary"] = not st["rest"]
        self.dom_nodes["next_go"].textContent = "Train anyway" if st["rest"] else "Start session"

    @staticmethod
    def _length(day):
        return "%d x %d s" % (day["rounds"], day["secs"])

    def _draw_day(self):
        d = self.day
        self.day_title.text = d["title"]
        state.heading(self.day_title, 1)
        self.day_sub.text = "%s, %s" % (self._length(d), "nothing is counted" if d["kind"] == "hold" else "60 seconds of rest, a voice calls")
        ol = self.dom_nodes["cues"]
        for c in d["cues"]:
            li = window.document.createElement("li")
            li.textContent = c
            ol.appendChild(li)
        box = self.dom_nodes["left"]
        box.checked = window.SS.stance() == "southpaw"
        box.addEventListener("change", self._left)
        self._demo()

    def _demo(self):
        if self.day["kind"] == "hold":
            self.figure.drill(self.day["move"])
        else:
            self.figure.loop(self.day["move"], 2200 + 450 * len(self.day["move"]))

    def _left(self, event):
        self.figure.stance(window.SS.setStance("southpaw" if self.dom_nodes["left"].checked else "orthodox"))

    @handle("warm_button", "click")
    def warm_button_click(self, **event_args):
        self._show("hold")
        o = ss.js({})
        o.onDone = anvil.js.report_exceptions(lambda whole: self._show("day"))
        self._w = window.SS.warmup(self.dom_nodes["hold_box"], o)

    @handle("start_button", "click")
    def start_button_click(self, **event_args):
        d = self.day
        if d["kind"] == "hold":
            self._show("hold")
            o = ss.js({k: d[k] for k in ("title", "move", "secs", "rounds", "cues")})
            o.onDone = anvil.js.report_exceptions(self._held)
            o.onStop = anvil.js.report_exceptions(lambda: self._show("day"))
            self._w = window.SS.hold(self.dom_nodes["hold_box"], o)
            return
        ok = self.drill.begin(lambda: state.call("ladder_start", self.key), lambda t, r: state.call("script_save", t, r), rounds=d["rounds"], rest=60,
                              devices=("camera", "phone", "listen", "pads"), next_text="Back to the ladder", next_href="#ladder", on_done=self._called)
        if ok:
            self._show("")

    def _tick(self):
        r = state.call("ladder_done", self.key)
        st = (r or {}).get("state") or {}
        if not st:
            return ""
        return "That was the last session. You climbed the whole ladder." if not st.get("next") else \
            "Ticked off. Rest a day, then: %s." % st["title"]

    def _held(self):
        text = self._tick()
        self._show("done")
        self.done_title.text = "Session done"
        state.heading(self.done_title, 1)
        self.done_text.text = text

    def _called(self, results):
        return self._tick()

    @handle("reset_button", "click")
    def reset_button_click(self, **event_args):
        if confirm("Your ticks go back to week 1. Your rounds stay.", title="Start again?", buttons=[("Keep them", False), ("Start again", True)], role="app-dialog"):
            r = state.call("ladder_reset")
            if r:
                self._draw_list(r["state"])

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._w is not None:
            self._w.destroy()
            self._w = None
