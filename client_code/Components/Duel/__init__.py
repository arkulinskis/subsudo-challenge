from anvil import *
from anvil.js import window

from ._anvil_designer import DuelTemplate
from ... import ss


class Duel(DuelTemplate):
    """Both attempts next to each other: two figures replay the logs, two lines show the count. No video exists."""

    def __init__(self, **properties):
        self._d, self._bout = ss.loose(None), None
        super().__init__(**properties)

    @property
    def bout(self):
        return self._bout

    @bout.setter
    def bout(self, b):
        self._bout = b
        if b and b["a"].get("events") and b["b"].get("events"):
            self.show_pair(*[{"name": ss.bout_name(b[k]), "sub": "%s points" % b[k].get("score", 0), "events": b[k]["events"],
                              "stance": self._stance(b[k])} for k in ("a", "b")], secs=b["secs"])

    @staticmethod
    def _stance(side):
        f = side.get("fighter") or {}
        return f.get("stance") or ("southpaw" if (side.get("stats") or {}).get("first") == "L" else "orthodox")

    def show_pair(self, a, b, secs):
        self.stop()
        self._d = window.SS.duel(self.dom_nodes["host"], ss.js({"a": a, "b": b, "secs": secs}))

    def stop(self):
        if self._d is not None:
            self._d.destroy()
            self._d = None

    @handle("", "hide")
    def form_hide(self, **event_args):
        self.stop()
