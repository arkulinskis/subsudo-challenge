import anvil.js
import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import ScreenTemplate
from ... import ss, state

EVERY_MS = 20000
HEAL_MS = 150000


class Screen(ScreenTemplate):
    """#screen/<key>: the gym's TV. No menu, no buttons, nothing to click. It asks for the board every 20 seconds, keeps the TV
    awake, keeps the last board up when the network drops and says how old it is, and goes dark when the coach renews
    the link. Only members who agreed are in what the server sends."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self.key, self._timer, self._fig, self._last, self._sig = (args[0] if args else ""), None, None, None, None
        self._born = window.Date.now()
        self._tick_js = anvil.js.report_exceptions(self._tick)
        self.live_part.visible, self.off_part.visible = False, False
        state.heading(self.gym_name, 1)
        state.heading(self.ch_title, 2)
        self._load()

    def _load(self):
        try:
            d = anvil.server.call_s("gym_screen", self.key)
        except Exception as e:  # the TV must survive a network drop: the board stays, the footer says how old it is
            print("The gym screen could not refresh: %r" % (e,))
            self._age()
            return
        if not d.get("ok"):
            self.live_part.visible, self.off_part.visible = False, True
            self.off_text.text = d.get("error") or ""
            return
        self._last = window.Date.now()
        self._draw(d)

    def _draw(self, d):
        self.live_part.visible, self.off_part.visible = True, False
        ch = d["challenge"]
        self.gym_name.text = d["name"]
        h = d["hours_left"]
        self.left.text = "%d days left" % (h // 24) if h >= 48 else "%d hours left" % h
        self.ch_title.text = ch["title"]
        self.ch_text.text = ch["text"]
        self.fig_box.visible = ch["kind"] == "combo"
        if ch["kind"] == "combo":
            st = ch["steps"]
            sig = str(st)
            if sig != self._sig:
                if self._fig is None:
                    self._fig = window.SS.figure(self.dom_nodes["fig"], {"dark": True, "label": "The coach's combination"})
                self._fig.loop("".join(s[1] for s in st), st[-1][0] + 2000, [s[0] for s in st])
                self._sig = sig
        ol = self.dom_nodes["rows"]
        ol.innerHTML = ""
        for r in d["rows"]:
            li = window.document.createElement("li")
            for cls, text in (("n", str(r["rank"])), ("w", r["name"]), ("d", r["detail"]), ("s", str(r["score"]))):
                el = window.document.createElement("span")
                el.className, el.textContent = cls, text
                li.appendChild(el)
            ol.appendChild(li)
        ol.className = "sg-tv-rows" + (" few" if len(d["rows"]) <= 5 else "")
        self.empty.visible = not d["rows"]
        self.join.text = "Join on subsudo.com with the code %s" % d["code"] + (". Last week: %s" % d["last"] if d.get("last") else "")
        self._age()

    def _age(self):
        if self._last is None:
            self.live_part.visible, self.off_part.visible = False, True
            self.off_text.text = "No connection yet. It tries again by itself."
            return
        s = int((window.Date.now() - self._last) / 1000)
        t = anvil.js.new(window.Date, self._last).toLocaleTimeString([], {"hour": "2-digit", "minute": "2-digit"})
        self.at.text = "Updated %s" % t if s < 60 else "No connection. Last update %s" % t

    def _tick(self, *args):
        if not anvil.js.get_dom_node(self).isConnected:
            return
        old = window.Date.now() - (self._last or self._born)
        if old > 60000:
            self._age()   # a dead connection can leave the call hanging without an error: say so meanwhile
        if old > HEAL_MS:
            self._heal()
        else:
            self._load()

    def _heal(self):
        """Nobody touches a TV: once the site answers again, the page starts itself afresh."""
        try:
            if ss.loose(window.fetch(window.location.pathname, {"cache": "no-store"})).ok:
                window.location.reload()
        except Exception as e:
            print("Still no connection: %r" % (e,))

    @handle("", "show")
    def form_show(self, **event_args):
        ss.loose(window.document.documentElement).classList.add("sg-tv-on")
        if self._timer is None:
            self._timer = window.setInterval(self._tick_js, EVERY_MS)
        window.SS.awake(True)

    @handle("", "hide")
    def form_hide(self, **event_args):
        ss.loose(window.document.documentElement).classList.remove("sg-tv-on")
        if self._timer is not None:
            window.clearInterval(self._timer)
        self._timer = None
        window.SS.awake(False)
        if self._fig is not None:
            self._fig.destroy()
            self._fig = None
