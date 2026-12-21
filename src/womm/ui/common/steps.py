#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# STEPS - Step list of a long-running operation, as a Rich renderable
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Step list shared by the inline CLI and the Textual interface.

Every step of an operation is a row, shown from the start: the whole plan,
the step running (with a spinner), the time each step took, and how a failed
step ended. :class:`StepBoard` is a plain Rich renderable, so ``rich.live``
draws it inline in the shell and the Textual ``StepList`` widget draws the
same rows in its panel.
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
from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

# Local imports
from ...shared.progress import StepOutcome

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


# State a step ends in, for every outcome an interface reports.
OUTCOME_STATES: dict[StepOutcome, StepState] = {
    "ok": StepState.DONE,
    "warning": StepState.WARNING,
    "failed": StepState.FAILED,
    "skipped": StepState.SKIPPED,
}

# Icon and style of every finished or waiting state; RUNNING uses a spinner.
MARKS: dict[StepState, tuple[str, str]] = {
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

    @property
    def duration(self) -> str:
        """Time the step took, or has taken so far, as ``1.2s``."""
        elapsed = self.elapsed
        if self.state is StepState.RUNNING and self.started is not None:
            elapsed = time.monotonic() - self.started
        return "" if elapsed is None else f"{elapsed:.1f}s"


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class StepBoard:
    """Hold the steps of an operation and render them as a Rich table."""

    def __init__(self, steps: Iterable[tuple[str, str]] = ()) -> None:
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

    @property
    def running(self) -> bool:
        """Whether a step is running."""
        return any(step.state is StepState.RUNNING for step in self._steps.values())

    def get(self, key: str) -> Step:
        """The step ``key``, added at the end when the plan did not list it."""
        if key not in self._steps:
            self._steps[key] = Step(key, key)
        return self._steps[key]

    def reset(self, steps: Iterable[tuple[str, str]]) -> None:
        """Replace the plan with ``(key, label)`` pairs, all pending."""
        self._steps = {key: Step(key, label) for key, label in steps}

    def start(self, key: str, detail: str = "") -> Step:
        """Mark a step as running."""
        step = self.get(key)
        step.state = StepState.RUNNING
        step.detail = detail
        step.started = time.monotonic()
        return step

    def finish(
        self, key: str, state: StepState = StepState.DONE, detail: str = ""
    ) -> Step:
        """End a step with ``state`` and an optional one-line outcome."""
        step = self.get(key)
        if step.started is not None:
            step.elapsed = time.monotonic() - step.started
        step.state = state
        step.detail = detail or step.detail
        return step

    def skip_pending(self) -> None:
        """Mark every step that never started as skipped."""
        for step in self._steps.values():
            if step.state is StepState.PENDING:
                step.state = StepState.SKIPPED

    def table(self) -> Table:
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

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        """Render the table; Rich Live calls this at every refresh."""
        yield self.table()

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    @staticmethod
    def _row(step: Step, now: float) -> tuple[RenderableType, ...]:
        if step.state is StepState.RUNNING:
            mark: RenderableType = step.spinner.render(now)
            label = Text(step.label, style="bold")
        else:
            icon, style = MARKS[step.state]
            mark = Text(icon, style=style)
            dim = step.state in (StepState.PENDING, StepState.SKIPPED)
            label = Text(step.label, style="dim" if dim else "")
        return mark, label, step.detail, step.duration


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["MARKS", "OUTCOME_STATES", "Step", "StepBoard", "StepState"]
