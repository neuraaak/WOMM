#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# OPERATION - Step list, progress bar and log of one operation
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The panel that shows a running operation.

Three parts stacked: the overall progress bar, the step list, and the log
of the commands the steps run. The log stays after the operation ends, so
the person can scroll back through what happened, which the transient
layered progress of the CLI could not offer.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import time

# Third-party imports
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import Label, ProgressBar, RichLog
from textual.worker import get_current_worker

# Local imports
from ..demo import DemoPlan, DemoStep
from .steps import StepList, StepState

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class OperationPanel(Vertical):
    """Run a plan and show its progress."""

    DEFAULT_CSS = """
    OperationPanel { height: auto; }
    OperationPanel > #plan {
        height: auto;
        border: round $primary 35%;
        border-title-color: $primary;
        border-title-style: bold;
        padding: 0 1;
    }
    OperationPanel ProgressBar { height: 1; }
    OperationPanel ProgressBar > Bar { width: 1fr; }
    OperationPanel .summary { height: auto; }
    OperationPanel > RichLog {
        height: 1fr;
        min-height: 6;
        border: round $panel-lighten-2;
        border-title-color: $text-muted;
        background: $surface;
        padding: 0 1;
    }
    """

    class Finished(Message):
        """Posted once the last step of the plan ended."""

        def __init__(self, failed: bool) -> None:
            super().__init__()
            self.failed = failed

    def compose(self) -> ComposeResult:
        with Vertical(id="plan"):
            yield ProgressBar(total=1, show_eta=False)
            yield StepList()
            yield Label("", classes="summary")
        log = RichLog(markup=False, highlight=False, wrap=True)
        log.border_title = "Log"
        log.border_subtitle = "kept after the run"
        yield log

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    def load(self, plan: DemoPlan) -> None:
        """Show the plan with every step pending."""
        self.query_one("#plan").border_title = plan.title
        self.query_one(StepList).reset(plan.rows)
        self.query_one(ProgressBar).update(total=len(plan.steps), progress=0)
        self.query_one(".summary", Label).update("")
        log = self.query_one(RichLog)
        log.clear()
        log.write(Text("Nothing run yet. ctrl+r runs the plan above.", style="dim"))

    @work(thread=True, exclusive=True, group="operation")
    def run(self, plan: DemoPlan, speed: float = 1.0) -> None:
        """Play the plan off the UI thread; ``speed`` 0 makes it instant."""
        worker = get_current_worker()
        call = self.app.call_from_thread
        call(self.load, plan)
        call(self.query_one(RichLog).clear)
        failed = False
        for step in plan.steps:
            if worker.is_cancelled:
                return
            call(self._start, step)
            if step.outcome is not StepState.SKIPPED:
                for line in step.log:
                    time.sleep(step.seconds * speed / max(len(step.log), 1))
                    call(self._log, line)
            failed = failed or step.outcome is StepState.FAILED
            call(self._finish, step)
        call(self._done, failed)

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    def _start(self, step: DemoStep) -> None:
        self.query_one(StepList).start(step.key)

    def _finish(self, step: DemoStep) -> None:
        self.query_one(StepList).finish(step.key, step.outcome, step.detail)
        self.query_one(ProgressBar).advance(1)

    def _log(self, line: str) -> None:
        style = "bold cyan" if line.startswith("$") else ""
        self.query_one(RichLog).write(Text(line, style=style))

    def _done(self, failed: bool) -> None:
        steps = self.query_one(StepList).steps
        warned = sum(step.state is StepState.WARNING for step in steps)
        skipped = sum(step.state is StepState.SKIPPED for step in steps)
        text = Text()
        if failed:
            text.append("✘ Failed. ", style="bold red")
        else:
            text.append("✔ Done. ", style="bold green")
        text.append(
            f"{len(steps) - skipped} steps run, {skipped} skipped, {warned} to review.",
            style="dim",
        )
        self.query_one(".summary", Label).update(text)
        self.post_message(self.Finished(failed))


__all__ = ["OperationPanel"]
