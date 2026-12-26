from anvil import *

from ._anvil_designer import CoachNoteTemplate
from ... import state


class CoachNote(CoachNoteTemplate):
    """One note per round: {key, title, text, why, drill} from Coach.fix_note. Hidden while there is no note. When the
    round was too short to say anything, it says exactly that."""

    def __init__(self, **properties):
        super().__init__(**properties)
        state.heading(self.title, 3)
        self.note = None

    @property
    def note(self):
        return self._note

    @note.setter
    def note(self, n):
        self._note = n
        self.box.visible = bool(n)
        if n:
            self.dom_nodes["head"].textContent = "What we saw" if n["key"] in ("good", "thin") else "Fix this next"
            for label, key in ((self.title, "title"), (self.text, "text"), (self.drill, "drill"), (self.why, "why")):
                label.text = n.get(key) or ""
                label.visible = bool(n.get(key))
