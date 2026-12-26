from anvil import *
from anvil.js import window

from ._anvil_designer import CalledTemplate
from ... import lifetime, router, state


class Called(CalledTemplate):
    """#called: rounds with a caller. Four levels with real round and rest times, the caller's voice (our recordings or
    the device's) and speed, and own workouts (an extra). The server builds every script and scores the answer."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.voice.items = [("Our recorded coach", "coach"), ("This device's voice", "device"), ("No voice, words only", "off")]
        self.voice.selected_value = window.SS.caller()
        self.pace.items = [("Full speed", "full"), ("Easy", "easy"), ("Slow", "slow")]
        self.pace.selected_value = state.store_get("pace", "full")
        state.set_control_attr(self.voice, "aria-labelledby", "cl-v")
        state.set_control_attr(self.pace, "aria-labelledby", "cl-p")
        self.w_level.items = [("Rookie, slow", "rookie"), ("Club", "club"), ("Pro", "pro"), ("Champion, fast", "champ")]
        self.w_level.selected_value = "club"
        self.w_secs.items = [("1 minute", 60), ("90 seconds", 90), ("2 minutes", 120), ("3 minutes", 180)]
        self.w_secs.selected_value = 120
        self.w_rounds.items = [(str(n), n) for n in range(1, 13)]
        self.w_rounds.selected_value = 3
        self.w_rest.items = [("30 seconds", 30), ("1 minute", 60), ("90 seconds", 90)]
        self.w_rest.selected_value = 60
        for c, label in ((self.w_level, "Calls like"), (self.w_secs, "Round length"), (self.w_rounds, "Rounds"), (self.w_rest, "Rest")):
            state.set_control_attr(c, "aria-label", label)
        state.set_control_attr(self.w_name, "maxlength", 40)
        self._data = state.call("get_called")
        if self._data:
            self._draw(self._data)

    @staticmethod
    def _times(w):
        m = "%d min" % (w["secs"] // 60) if w["secs"] % 60 == 0 else "%d s" % w["secs"]
        return "%d x %s, %d s rest" % (w["rounds"], m, w["rest_s"])

    def _draw(self, d):
        self.levels.items = [{"title": l["name"], "text": l["line"] + " " + self._times(l) + ".", "side": "best %d" % l["best"] if l["best"] else "",
                              "act": "Start", "on_act": self._starter({"level": l["key"]}, l)} for l in d["levels"]]
        self._draw_own(d["workouts"])

    def _draw_own(self, rows):
        self.own.items = [{"title": w["name"], "text": "%s. %s" % (self._times(w), ", ".join(w["combos"])), "act": "Start",
                           "on_act": self._starter({"workout": w["id"]}, w), "drop": "Delete", "on_drop": self._dropper(w)} for w in rows]

    def _starter(self, opts, w):
        def go():
            if opts.get("workout") and not lifetime.gate("Your own workouts"):
                return
            pace = self.pace.selected_value
            state.store_set("pace", pace)
            ok = self.drill.begin(lambda: state.call("called_start", dict(opts, pace=pace)), lambda t, r: state.call("script_save", t, r),
                                  rounds=w["rounds"], rest=w["rest_s"], devices=("camera", "phone", "listen", "pads"), next_href="#train")
            if ok:
                self.list_part.visible = False
                window.scrollTo(0, 0)
        return go

    def _dropper(self, w):
        def drop():
            r = state.call("delete_workout", w["id"])
            if r:
                self._draw_own(r["workouts"])
        return drop

    @handle("voice", "change")
    def voice_change(self, **event_args):
        window.SS.setCaller(self.voice.selected_value)

    @handle("hear", "click")
    def hear_click(self, **event_args):
        window.SS.unlockAudio()
        window.SS.loadCalls()  # Anvil waits for the file here
        window.SS.callMoves("12", 0)

    @handle("w_save", "click")
    def w_save_click(self, **event_args):
        if not lifetime.gate("Your own workouts"):
            return
        combos = [x for x in (self.w_combos.text or "").replace(",", "\n").split("\n") if x.strip()]
        r = state.call("save_workout", {"name": self.w_name.text or "", "level": self.w_level.selected_value, "secs": self.w_secs.selected_value,
                                        "rounds": self.w_rounds.selected_value, "rest_s": self.w_rest.selected_value, "combos": combos})
        if r:
            self.w_name.text = self.w_combos.text = ""
            self._draw_own(r["workouts"])
            state.toast("Saved.", "ok")
