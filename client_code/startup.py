"""The app starts here (anvil.yaml: startup module). One server call to learn who is signed in (Anvil's loading
spinner shows meanwhile), the Privacy & Terms kit, the engine's link back to Python (toasts), then the page for the
address in the browser bar."""
import anvil.server
from anvil.js import window

from . import legal, router, state
from . import session_guard

session_guard.start()  # an expired server session reloads quietly instead of "Session expired, refresh now"

LEGAL_THEME = {"accent": "#111111", "accentInk": "#FFE500"}  # colours for the Privacy & Terms page (match --c-brand in app.css)


def _toast(message, kind=""):
    state.toast(message, kind or None)


# The JS engine (ss-core.js / ss-motion.js) shows its messages through Python's toasts.
window.SS_HOST = window.Object()
window.SS_HOST.toast = _toast


def _save_stance(stance):
    """Left-handed mode was switched in the recorder or a lesson: keep it on the account too."""
    if state.me():
        r = state.call_quiet("set_stance", stance)
        if isinstance(r, dict) and r.get("ok"):
            state.me()["stance"] = stance


window.SS_HOST.stance = _save_stance

legal.setup(LEGAL_THEME)
state.set_me(anvil.server.call("get_me"))
if state.me():
    legal.refresh_soon()
from . import lifetime  # one-time unlock: free until the App Secret stripe_secret_key is set
lifetime.handle_return()
router.start()
