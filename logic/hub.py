"""EmberHub: the one object the UI tier talks to. It joins the logic mixins (core, orders, floor, back office)."""

from __future__ import annotations

from logic.back import BackMixin


class EmberHub(BackMixin):
    """Every business rule lives in the mixins; this class only gives them one name."""
