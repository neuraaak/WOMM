"""Placeholder of a view the prototype does not build yet."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Label, Markdown

from ..backend import Backend
from .base import View


class PlannedView(View):
    """Describe a planned view in Markdown."""

    def __init__(
        self,
        backend: Backend,
        *,
        id: str,
        title: str,
        plan: str,  # noqa: A002
    ) -> None:
        super().__init__(backend, id=id)
        self._title = title
        self._plan = plan

    def compose(self) -> ComposeResult:
        yield Label(self._title, classes="view-title")
        yield Label(
            "Planned: not part of the prototype yet.", classes="view-description"
        )
        yield Markdown(self._plan)
