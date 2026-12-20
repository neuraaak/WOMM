"""Forward operation progress from a worker to the Textual event loop."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..shared.progress import LogStream, StepOutcome
from ..ui.common.steps import OUTCOME_STATES

if TYPE_CHECKING:
    from .widgets.operation import OperationPanel


class OperationProgress:
    """The same progress sink the CLI consumes, rendered in a panel."""

    def __init__(self, panel: OperationPanel) -> None:
        self.panel = panel

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Replace the preview with the interface's execution plan."""
        self.panel.app.call_from_thread(self.panel.show_plan, steps)

    def start(self, key: str, detail: str = "") -> None:
        """Start a step on the event loop."""
        self.panel.app.call_from_thread(self.panel.start_step, key, detail)

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        """Finish a step on the event loop."""
        self.panel.app.call_from_thread(
            self.panel.finish_step, key, OUTCOME_STATES[outcome], detail
        )

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        """Append one line to its step's retained journal."""
        self.panel.app.call_from_thread(self.panel.log_step, key, line, stream)
