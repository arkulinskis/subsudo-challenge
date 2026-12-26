from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import BagSceneTemplate
from ... import ss


class BagScene(BagSceneTemplate):
    """The bag to hit on the first screen and in the member's gym: count and the bag's own speed, nothing saved."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self._b, self._opts, self._on = ss.loose(None), {}, None

    def setup(self, look="black", belts=(), on_punch=None):
        self._opts = {"look": look, "belts": list(belts)}
        self._on = on_punch
        self._start()

    def _start(self):
        maker = getattr(window.SS, "bag", None)
        if self._b is not None or maker is None:
            return
        o = ss.js(self._opts)
        o.onPunch = anvil.js.report_exceptions(self._punch)
        self._b = maker(self.dom_nodes["root"], o)

    def _punch(self, n):
        if n == 1:
            self.tip.visible = False
        if self._on:
            self._on(int(n))

    def look(self, name):
        if self._b is not None:
            self._b.setLook(name)

    def replay(self, events, done):
        self.tip.visible = False
        return bool(self._b is not None and self._b.replay(ss.js(events), anvil.js.report_exceptions(done)))

    def stop_replay(self):
        if self._b is not None:
            self._b.stopReplay()

    @handle("", "show")
    def form_show(self, **event_args):
        if self._opts:
            self._start()

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._b is not None:
            self._b.destroy()
            self._b = None
