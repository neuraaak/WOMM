"""Shared base of the views."""

from __future__ import annotations

from textual.containers import VerticalScroll

from ..backend import Backend


class View(VerticalScroll):
    """A sidebar destination: a title line, then the view's own content."""

    TITLE = ""
    DESCRIPTION = ""

    def __init__(self, backend: Backend, *, id: str) -> None:  # noqa: A002
        super().__init__(id=id, classes="view")
        self.backend = backend
