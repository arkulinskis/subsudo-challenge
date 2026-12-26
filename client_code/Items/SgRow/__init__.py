from anvil import *

from ._anvil_designer import SgRowTemplate
from ... import state


class SgRow(SgRowTemplate):
    """One quiet line in a list. item = {title, text, side, icon, on (highlight), href + go (a link), act + on_act (a
    button), drop + on_drop (a second, quiet button)}; everything but the title is optional."""

    def __init__(self, **properties):
        super().__init__(**properties)
        i = self.item
        self.title.text = i["title"]
        self.text.text, self.text.visible = i.get("text") or "", bool(i.get("text"))
        self.side.text, self.side.visible = i.get("side") or "", bool(i.get("side"))
        self.icon.visible = bool(i.get("icon"))
        if i.get("icon"):
            self.icon.classes.add("ic-" + i["icon"])
        self.row.classes["on"] = bool(i.get("on"))
        self.row.classes["done"] = bool(i.get("done"))
        self.go.visible = bool(i.get("href"))
        if i.get("href"):
            state.set_attr(self.go, "href", i["href"])
            self.dom_nodes["go_text"].textContent = i.get("go") or "Open"
            state.set_attr(self.go, "aria-label", "%s: %s" % (i.get("go") or "Open", i["title"]))
        for b, key in ((self.act, "act"), (self.drop, "drop")):
            b.visible = bool(i.get(key))
            if i.get(key):
                b.text = i[key]
                state.set_control_attr(b, "aria-label", "%s: %s" % (i[key], i["title"]))

    @handle("act", "click")
    def act_click(self, **event_args):
        self.item["on_act"]()

    @handle("drop", "click")
    def drop_click(self, **event_args):
        self.item["on_drop"]()
