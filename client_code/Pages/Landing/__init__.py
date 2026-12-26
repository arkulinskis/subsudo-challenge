from anvil import *

from ._anvil_designer import LandingTemplate
from ... import lifetime, state

# The app's video on the Addanapp YouTube channel (APP_MAKER/youtube/manifest.json), shown in the Watch section.
YT_VIDEO = "rh1LPpxX68w"
# The step-by-step how-to video (APP_MAKER/youtube/watch_both.py), the second frame in the Watch section.
YT_HOWTO = "u8qV9BK2Ycc"
GYM_PRICE = 149  # lifetime_config.GYM_PRICE (the server tests compare the two)


class Landing(LandingTemplate):
    """#landing (Persuade): the headline and one button next to the heavy bag anybody can hit at once; how a bout works;
    three lines about training and gyms; four questions; the videos. Nothing is loaded from the server."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        me = state.me()
        self.guest_cta.visible = not me
        self.member_cta.visible = bool(me)
        self.dom_nodes["yt_cover"].addEventListener("click", self._play)
        self.dom_nodes["yt_cover_howto"].addEventListener("click", self._play_howto)
        self.bag.setup("black", on_punch=self._punched)
        if lifetime.gate_on():
            s = lifetime.status()
            self.cost_text.text = ("Fighting, rankings, the ladder, called rounds and warm-ups are free. Extras for one fighter are $%d once, a gym licence is $%d once. "
                                   "No subscription, and nothing you buy changes a score or a rank." % (s.get("price") or 9, GYM_PRICE))

    def _punched(self, n):
        if n == 6:
            self.dom_nodes["try_text"].textContent = "Now try a counted round"

    def _play(self, event):
        """Swap the video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_VIDEO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Subsudo video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')


    def _play_howto(self, event):
        """Swap the how-to video's cover for YouTube's player (privacy-enhanced); nothing loads from YouTube before this click."""
        self.dom_nodes["yt_frame_howto"].innerHTML = (
            '<iframe src="https://www.youtube-nocookie.com/embed/' + YT_HOWTO + '?autoplay=1&rel=0&playsinline=1" '
            'title="Subsudo how-to video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen '
            'referrerpolicy="strict-origin-when-cross-origin"></iframe>')