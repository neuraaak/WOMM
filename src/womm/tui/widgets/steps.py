#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# STEPS - Live step list of a long-running operation
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Live step list: the Textual replacement for ezplog's layered progress.

The rows come from :class:`womm.ui.common.steps.StepBoard`, the renderable
the inline CLI draws with Rich Live: the shell and the interface show the
same steps, marks and timings.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from collections.abc import Iterable

# Third-party imports
from rich.console import RenderableType
from textual.widget import Widget

# Local imports
from ...ui.common.steps import Step, StepBoard, StepState

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class StepList(Widget):
    """Render the steps of an operation and animate the running one."""

    DEFAULT_CSS = """
    StepList {
        height: auto;
        padding: 0 1;
    }
    """

    def __init__(
        self,
        steps: Iterable[tuple[str, str]] = (),
        *,
        name: str | None = None,
        id: str | None = None,  # noqa: A002 - Textual's own parameter name
        classes: str | None = None,
    ) -> None:
        super().__init__(name=name, id=id, classes=classes)
        self._board = StepBoard(steps)

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    @property
    def steps(self) -> list[Step]:
        """The steps, in display order."""
        return self._board.steps

    @property
    def finished(self) -> int:
        """How many steps have ended, whatever their outcome."""
        return self._board.finished

    def reset(self, steps: Iterable[tuple[str, str]]) -> None:
        """Replace the plan with ``(key, label)`` pairs, all pending."""
        self._board.reset(steps)
        self.refresh(layout=True)

    def start(self, key: str, detail: str = "") -> None:
        """Mark a step as running."""
        self._board.start(key, detail)
        self.refresh()

    def finish(
        self, key: str, state: StepState = StepState.DONE, detail: str = ""
    ) -> None:
        """End a step with ``state`` and an optional one-line outcome."""
        self._board.finish(key, state, detail)
        self.refresh()

    # ------------------------------------------------
    # TEXTUAL HOOKS
    # ------------------------------------------------

    def on_mount(self) -> None:
        """Animate the spinner of the running step."""
        self.set_interval(1 / 12, self._tick)

    def render(self) -> RenderableType:
        """Build the Rich table of the steps."""
        return self._board.table()

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    def _tick(self) -> None:
        if self._board.running:
            self.refresh()


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["Step", "StepList", "StepState"]
