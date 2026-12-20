#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# STEPS - Live step list of a long-running operation
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Live step list: the Textual replacement for ezplog's layered progress.

Every step of an operation is a row, shown from the start: the person sees
the whole plan, the step running (with a spinner), the time each step took,
and how a failed step ended. The rows are a Rich table re-rendered by the
widget, so the same renderable could be printed by the plain CLI.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum

# Third-party imports
from rich.console import RenderableType
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text
from textual.widget import Widget

# ///////////////////////////////////////////////////////////////
# MODELS
# ///////////////////////////////////////////////////////////////


class StepState(Enum):
    """Lifecycle of one step."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    WARNING = "warning"
    FAILED = "failed"
    SKIPPED = "skipped"


# Icon and style of every finished or waiting state; RUNNING uses a spinner.
_MARKS: dict[StepState, tuple[str, str]] = {
    StepState.PENDING: ("○", "dim"),
    StepState.DONE: ("✔", "bold green"),
    StepState.WARNING: ("▲", "bold yellow"),
    StepState.FAILED: ("✘", "bold red"),
    StepState.SKIPPED: ("–", "dim"),
}


@dataclass
class Step:
    """One row of the step list."""

    key: str
    label: str
    state: StepState = StepState.PENDING
    detail: str = ""
    started: float | None = None
    elapsed: float | None = None
    spinner: Spinner = field(
        default_factory=lambda: Spinner("dots", style="bold cyan"), repr=False
    )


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
        self._steps: dict[str, Step] = {}
        self.reset(steps)

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    @property
    def steps(self) -> list[Step]:
        """The steps, in display order."""
        return list(self._steps.values())

    @property
    def finished(self) -> int:
        """How many steps have ended, whatever their outcome."""
        return sum(
            step.state not in (StepState.PENDING, StepState.RUNNING)
            for step in self._steps.values()
        )

    def reset(self, steps: Iterable[tuple[str, str]]) -> None:
        """Replace the plan with ``(key, label)`` pairs, all pending."""
        self._steps = {key: Step(key, label) for key, label in steps}
        self.refresh(layout=True)

    def start(self, key: str, detail: str = "") -> None:
        """Mark a step as running."""
        step = self._steps[key]
        step.state = StepState.RUNNING
        step.detail = detail
        step.started = time.monotonic()
        self.refresh()

    def finish(
        self, key: str, state: StepState = StepState.DONE, detail: str = ""
    ) -> None:
        """End a step with ``state`` and an optional one-line outcome."""
        step = self._steps[key]
        if step.started is not None:
            step.elapsed = time.monotonic() - step.started
        step.state = state
        step.detail = detail or step.detail
        self.refresh()

    # ------------------------------------------------
    # TEXTUAL HOOKS
    # ------------------------------------------------

    def on_mount(self) -> None:
        """Animate the spinner of the running step."""
        self.set_interval(1 / 12, self._tick)

    def render(self) -> RenderableType:
        """Build the Rich table of the steps."""
        table = Table.grid(padding=(0, 1), expand=True)
        table.add_column(width=2)
        label_width = max((len(step.label) for step in self._steps.values()), default=0)
        table.add_column(width=label_width, no_wrap=True)
        table.add_column(ratio=1, style="dim", no_wrap=True, overflow="ellipsis")
        table.add_column(width=6, justify="right", style="dim")

        now = time.monotonic()
        for step in self._steps.values():
            table.add_row(*self._row(step, now))
        return table

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    def _tick(self) -> None:
        if any(step.state is StepState.RUNNING for step in self._steps.values()):
            self.refresh()

    @staticmethod
    def _row(step: Step, now: float) -> tuple[RenderableType, ...]:
        if step.state is StepState.RUNNING:
            mark: RenderableType = step.spinner.render(now)
            label = Text(step.label, style="bold")
            elapsed = now - (step.started or now)
        else:
            icon, style = _MARKS[step.state]
            mark = Text(icon, style=style)
            label = Text(
                step.label,
                style="dim"
                if step.state
                in (
                    StepState.PENDING,
                    StepState.SKIPPED,
                )
                else "",
            )
            elapsed = step.elapsed
        duration = "" if elapsed is None else f"{elapsed:.1f}s"
        return mark, label, step.detail, duration


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["Step", "StepList", "StepState"]
