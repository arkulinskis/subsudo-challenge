from anvil import *

from ._anvil_designer import FairTemplate


class Fair(FairTemplate):
    """#fair (anyone): the scoring notes. Every number here is a constant in server_code/Boxing.py or Coach.py; the
    server tests compare them, so the page can't drift away from the rules."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
