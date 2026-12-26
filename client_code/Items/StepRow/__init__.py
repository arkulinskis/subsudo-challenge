from anvil import *

from ._anvil_designer import StepRowTemplate
from ... import state


class StepRow(StepRowTemplate):
    """One move of a combination being checked: when it came, which move it was, and a way to take it out."""

    def __init__(self, **properties):
        super().__init__(**properties)
        i = self.item
        self.when.text = "Start" if i["i"] == 0 else "+%.2f s" % (i["gap"] / 1000.0)
        self.move.items = [(v, k) for k, v in i["names"].items()]
        self.move.selected_value = i["m"]
        state.set_control_attr(self.move, "aria-label", "Move %d" % (i["i"] + 1))

    @handle("move", "change")
    def move_change(self, **event_args):
        self.item["set"](self.item["i"], self.move.selected_value)

    @handle("drop", "click")
    def drop_click(self, **event_args):
        self.item["drop"](self.item["i"])
