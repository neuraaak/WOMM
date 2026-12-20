"""Placeholder of a view not built yet."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Label, Markdown

from ..backend import Backend
from .base import View


class PlannedView(View):
    """Describe a planned view in Markdown."""

    def __init__(
        self,
        backend: Backend,
        *,
        id: str,  # noqa: A002 - Textual's own parameter name
        title: str,
        plan: str,
    ) -> None:
        super().__init__(backend, id=id)
        self._title = title
        self._plan = plan

    def compose(self) -> ComposeResult:
        with Horizontal(classes="title-row"):
            yield Label(self._title, classes="view-title")
            yield Label("planned view", classes="view-description")
        yield Markdown(self._plan, classes="card -muted")
