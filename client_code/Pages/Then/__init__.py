from anvil import *

from ._anvil_designer import ThenTemplate
from ... import lifetime, ss, state

DEVICE = {"phone": "phone", "camera": "camera"}


class Then(ThenTemplate):
    """#then: your first and your latest comparable round over each other (then_now). Any two rounds is an extra."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.set_control_attr(self.first, "aria-label", "Then")
        state.set_control_attr(self.second, "aria-label", "Now")
        d = state.call("then_now")
        if d:
            self._draw(d)

    def _draw(self, d):
        p = d["pair"]
        self.empty.visible = not p
        self.duel.visible = self.verdict.visible = bool(p)
        rows = d["rounds"]
        items = [("%s, %s, %d s, %d points" % (ss.date_text(r["at"]), DEVICE.get(r["device"], ""), r["secs"], r["score"]), r["id"]) for r in rows]
        self.first.items, self.second.items = items, items
        self.pick_box.visible = len(rows) > 2
        if not p:
            return
        a, b = p["a"], p["b"]
        self.first.selected_value, self.second.selected_value = a["id"], b["id"]
        self.duel.show_pair(*[{"name": x["name"], "sub": "%s, %d points" % (ss.date_text(x["at"]), x["score"]), "events": x["events"], "stance": d["stance"]}
                              for x in (a, b)], secs=a["secs"])
        self.verdict.text = self._words(a, b)

    @staticmethod
    def _words(a, b):
        s, t = a["stats"], b["stats"]
        out = []
        for key, one, fmt in (("punches", "punches", "%d"), ("combos", "combinations", "%d"), ("blocks", "blocks", "%d"), ("top_speed", "m/s at your fastest", "%.1f")):
            x, y = s.get(key) or 0, t.get(key) or 0
            if x != y:
                out.append(("%s to %s %s" % (fmt, fmt, one)) % (x, y))
        return ("From " + ", ".join(out) + ".") if out else "The two rounds measure the same."

    @handle("go_button", "click")
    def go_button_click(self, **event_args):
        if not lifetime.gate("Comparing any two rounds"):
            return
        d = state.call("then_now", self.first.selected_value, self.second.selected_value)
        if d:
            self._draw(d)
