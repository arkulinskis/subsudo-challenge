from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import DrillTemplate
from ... import ss, state

HANDS = {"L": "left", "R": "right"}


class Drill(DrillTemplate):
    """Called rounds, ladder rounds, combinations and gym challenges all run through here.

    begin(start, save, rounds, rest, devices, next_text, next_href, on_done)
      start()              -> the script for one round from the server ({"ticket", "secs", "items", ...}) or None
      save(ticket, round)  -> the server's result ({"score", "script", "note", "ref", ...}) or None
      on_done(results)     -> called once after the last round; may return a line for the result screen"""

    def __init__(self, **properties):
        super().__init__(**properties)
        self.a: dict = {}
        self._rest, self.results, self.no = ss.loose(None), [], 0
        self._part("")

    def _part(self, which):
        for name, part in (("round", self.round_part), ("rest", self.rest_part), ("result", self.result_part)):
            part.visible = name == which
        if which != "round":
            self.recorder.stop()
        if which != "rest" and self._rest is not None:
            self._rest.destroy()
            self._rest = None

    def begin(self, start, save, rounds=1, rest=60, devices=("camera", "phone", "pads"), next_text="Back to training", next_href="#train",
              on_done=None):
        self.a = {"start": start, "save": save, "rounds": rounds, "rest": rest, "devices": devices, "on_done": on_done}
        self.dom_nodes["next_text"].textContent = next_text
        state.set_attr(self.next_link, "href", next_href)
        self.results, self.no = [], 0
        return self._round(False)

    def _round(self, auto):
        script = self.a["start"]()
        if not script:
            return False
        self.no += 1
        self._part("round")
        n = self.a["rounds"]
        self.round_no.visible = n > 1
        self.round_no.text = "Round %d of %d" % (self.no, n)
        self.recorder.start(self._keep, secs=script["secs"], devices=self.a["devices"], script=script, auto=auto, auto_keep=True)
        return True

    def _keep(self, rnd):
        if rnd.get("device") == "listen":
            self.results.append(None)
        else:
            r = self.a["save"](rnd.get("ticket"), rnd)
            if not r:
                return False
            self.results.append(r)
        if self.no < self.a["rounds"]:
            self._pause()
        else:
            self._finish()
        return True

    def _pause(self):
        last = self.results[-1]
        line = "Walk around. Slow breaths."
        if last:
            tip = (last.get("note") or {}).get("drill") or ""
            line = "Round %d: %s. %s" % (self.no, self._points(last), tip)
        self._part("rest")
        o = ss.js({"secs": self.a["rest"], "line": line})
        o.onDone = anvil.js.report_exceptions(lambda: self._round(True))
        o.onStop = anvil.js.report_exceptions(self._finish)
        self._rest = window.SS.rest(self.dom_nodes["rest_box"], o)

    @staticmethod
    def _points(r):
        return "%d of 100" % r["script"]["score"] if r.get("script") else "%d points" % r["score"]

    def _finish(self):
        self._part("result")
        done = [r for r in self.results if r]
        extra = self.a["on_done"](done) if self.a["on_done"] else None
        self.extra.text = extra or ""
        self.extra.visible = bool(extra)
        real = bool(done)
        self.score.visible = self.line.visible = self.ref_line.visible = real
        self.rounds_line.visible = len(done) > 1
        self.dom_nodes["strip"].innerHTML = ""
        self.note.note = None
        if not real:
            self.kicker.text = "%s done, nothing measured." % state.plural(len(self.results), "round")
            return
        r = max(done, key=lambda x: (x["script"]["score"] if x.get("script") else x["score"]))
        s = r.get("script")
        self.score.text = str(s["score"] if s else r["score"])
        state.heading(self.score, 1)
        if s:
            hand = (r.get("stats") or {}).get("hand")
            self.kicker.text = "out of 100" + (", your %s hand only" % HANDS[hand] if hand else "")
            self.line.text = "Order %d. %s" % (s["order"], ("Rhythm %d. " % s["rhythm"] if s.get("rhythm") is not None else "") +
                                               "%d of %d calls clean, %d%% on time." % (s["clean"], s["calls"], s["on_time"]))
            self.dom_nodes["strip"].innerHTML = "".join('<i class="%s"></i>' % x for x in s["items"])
            self.dom_nodes["strip"].setAttribute("aria-label", "Call by call: %d clean, %d partly, %d missed" % tuple(s["items"].count(k) for k in ("hit", "part", "miss")))
        else:
            self.kicker.text = "points"
            self.line.text = "%d punches, %d blocks, top %.1f m/s" % (r["stats"]["punches"], r["stats"]["blocks"], r["stats"]["top_speed"])
        self.rounds_line.text = "Round by round: " + ", ".join(self._points(x).replace(" of 100", "") for x in done)
        self.ref_line.text = r["ref"]["line"] or ""
        self.ref_line.role = ["ss-ref-line", "ref-" + (r["ref"]["verdict"] or "none")]
        self.note.note = r.get("note")
        window.scrollTo(0, 0)

    @handle("again_button", "click")
    def again_button_click(self, **event_args):
        self.results, self.no = [], 0
        self._round(False)

    def stop(self):
        self._part("")

    @handle("", "hide")
    def form_hide(self, **event_args):
        self._part("")
