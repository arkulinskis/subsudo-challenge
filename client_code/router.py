"""Page addresses: #name/arg1/arg2 -> a page Form (open_form), with sign-in rules. The addresses are the same as the
JavaScript version had (#fight/answer/<id>, #bout/<id>, #invite/<token> ...), so shared links keep working.

Links in templates are plain <a href="#home">; code calls router.go("bout", id).

    PAGES[name] = (who may open it, browser-tab title)   who: None = anyone, "guest" = signed out only, "user", "admin"
    NAV = the main menu (header + phone tab bar, signed-in people): (page, label, icon). At most 4.
New page: add it to PAGES, to _form() and (if it belongs in the menu) to NAV.
"""
import anvil
import anvil.js
from anvil.js import window

from . import state

PAGES = {
    "landing": (None, "Virtual fight club, shadow-box and climb the ranks"),
    "auth": ("guest", "Sign in"),
    "home": ("user", "The gym"),
    "fight": ("user", "Fight"),
    "bout": (None, "Bout"),  # visitors see finished bouts read-only (shared posters, /b/<id> links)
    "find": ("user", "Find a fight"),
    "rankings": (None, "Rankings"),
    "mail": ("user", "Mail"),
    "fighter": (None, "Fighter"),
    "invite": (None, "You've been called out"),
    "locker": ("user", "Locker room"),
    "profile": ("user", "Your fighter card"),
    "admin": ("admin", "Admin"),
    "try": (None, "Try a round"),  # one round with no account (not in NAV)
    # training: reached from the gym page's one "Training" row, not from the menu
    "train": ("user", "Training"),
    "called": ("user", "Called rounds"),
    "ladder": ("user", "Beginner ladder"),
    "combo": (None, "Combinations"),
    "then": ("user", "Then and now"),
    "gym": ("user", "My gym"),
    "screen": (None, "Gym screen"),
    "fair": (None, "How rounds are scored"),
}
NAV = [("home", "Gym", "glove"), ("find", "Find", "megaphone"), ("rankings", "Ranks", "ranks"), ("mail", "Mail", "mail")]
APP_NAME = "Subsudo"
_r: dict = {"after": "", "listening": False}


def _form(name):
    """The page's Form class (imported when first needed, so start-up stays quick)."""
    if name == "landing":
        from .Pages.Landing import Landing
        return Landing
    if name == "auth":
        from .Pages.Auth import Auth
        return Auth
    if name == "home":
        from .Pages.Home import Home
        return Home
    if name == "fight":
        from .Pages.Fight import Fight
        return Fight
    if name == "bout":
        from .Pages.Bout import Bout
        return Bout
    if name == "find":
        from .Pages.Find import Find
        return Find
    if name == "rankings":
        from .Pages.Rankings import Rankings
        return Rankings
    if name == "mail":
        from .Pages.Mail import Mail
        return Mail
    if name == "fighter":
        from .Pages.Fighter import Fighter
        return Fighter
    if name == "invite":
        from .Pages.Invite import Invite
        return Invite
    if name == "locker":
        from .Pages.Locker import Locker
        return Locker
    if name == "profile":
        from .Pages.Profile import Profile
        return Profile
    if name == "try":
        from .Pages.Try import Try
        return Try
    if name == "train":
        from .Pages.Train import Train
        return Train
    if name == "called":
        from .Pages.Called import Called
        return Called
    if name == "ladder":
        from .Pages.Ladder import Ladder
        return Ladder
    if name == "combo":
        from .Pages.Combo import Combo
        return Combo
    if name == "then":
        from .Pages.Then import Then
        return Then
    if name == "gym":
        from .Pages.Gym import Gym
        return Gym
    if name == "screen":
        from .Pages.Screen import Screen
        return Screen
    if name == "fair":
        from .Pages.Fair import Fair
        return Fair
    from .Pages.Admin import Admin
    return Admin


def parse(hash_text):
    h = (hash_text or "").lstrip("#").lstrip("!").lstrip("/").split("?")[0]
    parts = [window.decodeURIComponent(p) for p in h.split("/") if p]
    return (parts[0] if parts else ""), parts[1:]


def href(name, *args):
    """'#name/arg1/arg2' with every part URL-encoded (row ids contain brackets and commas)."""
    return "#" + "/".join([name] + [window.encodeURIComponent(str(a)) for a in args if a not in (None, "")])


def home_page():
    return "home" if state.me() else "landing"


def show():
    """Open the page for the current address."""
    name, args = parse(window.location.hash)
    if name not in PAGES:
        name, args = home_page(), []
    who = PAGES[name][0]
    if who == "guest" and state.me():
        name, args = "home", []
        replace("home")
    elif who in ("user", "admin") and not state.me():
        _r["after"] = window.location.hash
        name, args = "auth", []
    elif who == "admin" and not state.is_admin():
        state.toast("That page is for admins only.", "error")
        name, args = "home", []
        replace("home")
    window.document.title = PAGES[name][1] + " · " + APP_NAME
    window.UI_READY = False
    page = _form(name)(args=args)
    anvil.open_form(page)
    shell = getattr(page, "layout", None)
    if shell is not None and hasattr(shell, "refresh"):
        shell.refresh(name)  # Anvil reuses the layout between pages: tell it who is signed in and which page is open
    window.scrollTo(0, 0)
    window.UI_READY = True  # tests and screenshots wait for this


def go(name, *args):
    """Go to a page. Same address again = reload the page."""
    target = href(name, *args)
    if window.location.hash == target:
        show()
    else:
        window.location.hash = target


def replace(name, *args):
    """Change the address without opening anything (a page that switches its own view)."""
    window.history.replaceState(None, "", href(name, *args))


def after_sign_in():
    """Where to go once someone signs in: the page they were heading for, or home."""
    target = _r["after"]
    _r["after"] = ""
    if target and target != window.location.hash:
        window.location.hash = target
    else:
        go("home")


def remember_after(target):
    _r["after"] = target


def _on_hash(event):
    show()


def start():
    if not _r["listening"]:
        window.addEventListener("hashchange", anvil.js.report_exceptions(_on_hash))
        _r["listening"] = True
    show()
