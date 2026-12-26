from anvil import *
from anvil.js import window

from ._anvil_designer import FigureTemplate

VIEWS = ("side", "front", "back")


class Figure(FigureTemplate):
    """The coach's figure on the page. Lead glove yellow, rear glove red; a left-hander sees the exact mirror image."""

    def __init__(self, **properties):
        super().__init__(**properties)
        self._f, self._v = None, 0

    def fig(self):
        if self._f is None:
            self._f = window.SS.figure(self.dom_nodes["host"], {"stance": window.SS.stance()})
        return self._f

    def loop(self, moves, every=2600, gaps=None):
        self.fig().loop(moves, every, list(gaps) if gaps else None)

    def throw(self, moves, gaps):
        self.fig().throwMoves(moves, list(gaps))

    def drill(self, name):
        self.fig().drill(name)

    def stance(self, value):
        self.fig().setStance(value)

    def turn_click(self, event):
        self._v = (self._v + 1) % len(VIEWS)
        self.fig().setView(VIEWS[self._v])

    @handle("", "hide")
    def form_hide(self, **event_args):
        if self._f is not None:
            self._f.destroy()
            self._f = None
