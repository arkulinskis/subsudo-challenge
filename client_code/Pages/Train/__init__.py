from anvil import *

from ._anvil_designer import TrainTemplate
from ... import router, state


class Train(TrainTemplate):
    """#train: everything you can do alone. One suggestion on top (the next ladder session, or a called round), the
    rest as quiet rows, and the note from the last round. One call: get_training."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.next_title, 2)
        d = state.call("get_training")
        if not d:
            return
        lad = d["ladder"]
        on_ladder = bool(lad["next"]) and not lad["rest"]
        if on_ladder:
            self.next_title.text = lad["title"] if lad["started"] else "New to boxing? Start here"
            self.next_text.text = ("Beginner ladder, session %d of %d." % (len(lad["done"]) + 1, lad["total"])) if lad["started"] else \
                "Six weeks from how to stand to your first full round. Three short sessions a week."
            state.set_attr(self.next_link, "href", router.href("ladder", lad["next"]) if lad["started"] else "#ladder")
            self.dom_nodes["next_go"].textContent = "Start session" if lad["started"] else "See the ladder"
        else:
            self.next_title.text = "Rest day on the ladder" if lad["next"] else "Called rounds"
            self.next_text.text = "Muscles learn while you rest. If you feel fresh, an easy called round is fine." if lad["next"] else \
                "A voice calls, you answer. Rounds and rests like in the gym."
            state.set_attr(self.next_link, "href", "#called")
            self.dom_nodes["next_go"].textContent = "Pick a round"
        rows = [{"icon": "megaphone", "title": "Called rounds", "text": "A voice calls the punches, you answer. Four levels.", "href": "#called"},
                {"icon": "bag", "title": "Bag work", "text": "A free round, just for you.", "side": "best %d" % d["best"] if d["best"] else "", "href": "#fight/train"},
                {"icon": "glove", "title": "Combinations", "text": "Learn one from a coach, or record your own and send it.", "href": "#combo"},
                {"icon": "ranks", "title": "Then and now", "text": "Your first round next to your latest.", "href": "#then"}]
        if not on_ladder or lad["started"]:
            rows.append({"icon": "flag", "title": "Beginner ladder", "text": "Six weeks, from stance to a full round.",
                         "side": "%d of %d" % (len(lad["done"]), lad["total"]), "href": "#ladder"})
        rows.append({"icon": "users", "title": "My gym", "text": "This week's challenge and the screen on the wall.", "href": "#gym"})
        self.rows.items = rows
        self.note.note = d["note"] if d.get("note") and d["note"]["key"] != "thin" else None
