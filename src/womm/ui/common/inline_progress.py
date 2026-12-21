#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# INLINE PROGRESS - Steps of a command, rendered in the shell
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Progress sinks for commands run straight from the shell.

- :class:`LiveProgress` draws the step list inline with Rich Live, under the
  command line, and leaves the final rows in the scrollback. Textual's own
  inline mode is not used: it does not run on Windows.
- :class:`PlainProgress` prints one line per finished step, with no colour
  and no cursor movement, for ``--plain``, a pipe or CI.

:func:`open_progress` picks one of them.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import os
import time
from collections import deque
from collections.abc import Sequence
from threading import RLock
from types import TracebackType

# Third-party imports
from rich.console import Console, Group, RenderableType
from rich.live import Live
from rich.table import Table
from rich.text import Text

# Local imports
from ...shared.progress import LogStream, StepOutcome
from .command_log import command_log_text
from .inline_input import InlineKeys
from .steps import MARKS, OUTCOME_STATES, StepBoard, StepState

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class _BaseProgress:
    """Keep the board and the clock; subclasses decide how to draw them."""

    console: Console

    def __init__(self, title: str, subject: str = "") -> None:
        self.title = title
        self.subject = subject
        self.board = StepBoard()
        self._started = time.monotonic()

    @property
    def elapsed(self) -> float:
        """Seconds since the operation started."""
        return time.monotonic() - self._started

    @property
    def failed(self) -> int:
        """How many steps failed."""
        return sum(step.state is StepState.FAILED for step in self.board.steps)

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Show every step, pending."""
        self.board.reset(steps)

    def start(self, key: str, detail: str = "") -> None:
        """Mark a step as running."""
        self.board.start(key, detail)

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        """End a step."""
        self.board.finish(key, OUTCOME_STATES[outcome], detail)

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        """Keep every command line in the shell, tagged with its step."""
        self.console.print(
            command_log_text(
                self.board.get(key).label,
                line,
                stream,
                plain=isinstance(self, PlainProgress),
            )
        )

    def summary(self) -> str:
        """One line on how the operation ended."""
        steps = self.board.steps
        done = sum(step.state is StepState.DONE for step in steps)
        parts = [f"{done}/{len(steps)} steps"]
        if self.failed:
            parts.append(f"{self.failed} failed")
        parts.append(f"{self.elapsed:.1f}s")
        return " · ".join(parts)


class LiveProgress(_BaseProgress):
    """Draw the steps inline with Rich Live while the operation runs."""

    def __init__(
        self, title: str, subject: str = "", *, console: Console | None = None
    ) -> None:
        super().__init__(title, subject)
        self.console = console or Console()
        self._keys = InlineKeys()
        self._journal: deque[Text] = deque(maxlen=1000)
        self._journal_lock = RLock()
        self._expanded = False
        self._accept_keys = True
        self._live = Live(
            self,
            console=self.console,
            refresh_per_second=12,
            transient=False,
        )

    def __enter__(self) -> LiveProgress:
        self._accept_keys = True
        self._keys.start()
        try:
            self._live.start()
        except BaseException:
            self._keys.stop()
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._accept_keys = False
        if exc_type is not None:
            self.board.skip_pending()
        try:
            self._live.refresh()
        finally:
            try:
                self._live.stop()
            finally:
                self._keys.stop()

    def __rich__(self) -> RenderableType:
        """Header line with the count and the clock, then the steps."""
        header = Table.grid(expand=True, padding=(0, 1))
        header.add_column(no_wrap=True)
        header.add_column(ratio=1, style="dim", no_wrap=True, overflow="ellipsis")
        header.add_column(justify="right", style="dim", no_wrap=True)
        total = len(self.board.steps)
        header.add_row(
            Text(self.title, style="bold cyan"),
            self.subject,
            f"{self.board.finished}/{total} · {self.elapsed:.1f}s",
        )
        for key in self._keys.poll() if self._accept_keys else "":
            if key.lower() == "l":
                self._expanded = not self._expanded
        rows: list[RenderableType] = [header, self.board]
        if self._keys.active and self._accept_keys:
            rows.append(
                Text(
                    "l: hide journal" if self._expanded else "l: show journal",
                    style="dim",
                )
            )
        if self._expanded:
            with self._journal_lock:
                # Leave room for steps even on short terminals. Full output stays
                # in scrollback; this is a bounded view of the recent journal.
                count = max(1, min(10, self.console.size.height - total - 5))
                lines = list(self._journal)[-count:]
            rows.append(Text("Recent command output", style="bold"))
            for line in lines:
                line = line.copy()
                line.truncate(self.console.size.width, overflow="ellipsis")
                rows.append(line)
            if not lines:
                rows.append(Text("No command output yet", style="dim"))
        return Group(*rows)

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        """Retain literal recent output as well as printing it to scrollback."""
        entry = command_log_text(self.board.get(key).label, line, stream)
        with self._journal_lock:
            self._journal.append(entry)
        super().log(key, line, stream)

    def done(self, message: str) -> None:
        """Print the closing line under the steps."""
        state = StepState.FAILED if self.failed else StepState.DONE
        icon, style = MARKS[state]
        self.console.print(
            Text.assemble((f"{icon} ", style), message, (f"  {self.summary()}", "dim"))
        )


class PlainProgress(_BaseProgress):
    """Print one plain line per finished step."""

    def __init__(
        self, title: str, subject: str = "", *, console: Console | None = None
    ) -> None:
        super().__init__(title, subject)
        self.console = console or Console(
            no_color=True, highlight=False, soft_wrap=True
        )

    def __enter__(self) -> PlainProgress:
        self.console.print(f"{self.title} {self.subject}".rstrip(), markup=False)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        """End a step and print its line."""
        super().finish(key, outcome, detail)
        steps = self.board.steps
        step = self.board.get(key)
        index = steps.index(step) + 1
        width = max(len(item.label) for item in steps) + 3
        label = f"{step.label} ".ljust(width, ".")
        line = f"[{index}/{len(steps)}] {label} {outcome}"
        if step.detail:
            line += f"  {step.detail}"
        if step.duration:
            line += f"  ({step.duration})"
        self.console.print(line, markup=False)

    def done(self, message: str) -> None:
        """Print the closing line."""
        status = "failed" if self.failed else "ok"
        self.console.print(f"{status}: {message} · {self.summary()}", markup=False)


class SequentialProgress:
    """Render creation and setup as successive phases, retaining both plans."""

    def __init__(
        self, subject: str, *, plain: bool = False, console: Console | None = None
    ) -> None:
        self.subject = subject
        self.plain = plain
        self.console = console
        self._phase: LiveProgress | PlainProgress | None = None
        self._phase_count = 0

    def __enter__(self) -> SequentialProgress:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._phase is not None:
            self._phase.__exit__(exc_type, exc, traceback)

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Close the preceding live display before opening the next one."""
        if self._phase is not None:
            self._phase.__exit__(None, None, None)
        title = "Create project" if self._phase_count == 0 else "Setup project"
        self._phase_count += 1
        self._phase = open_progress(
            title, self.subject, plain=self.plain, console=self.console
        )
        self._phase.plan(steps)
        self._phase.__enter__()

    def start(self, key: str, detail: str = "") -> None:
        if self._phase is not None:
            self._phase.start(key, detail)

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        if self._phase is not None:
            self._phase.log(key, line, stream)

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        if self._phase is not None:
            self._phase.finish(key, outcome, detail)


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def wants_plain(plain: bool, console: Console) -> bool:
    """Whether to print plain lines: asked for, piped, dumb terminal or CI."""
    return (
        plain
        or not console.is_terminal
        or console.is_dumb_terminal
        or bool(os.environ.get("CI"))
    )


def open_progress(
    title: str,
    subject: str = "",
    *,
    plain: bool = False,
    console: Console | None = None,
) -> LiveProgress | PlainProgress:
    """The sink that fits the terminal: Rich Live, or plain lines."""
    console = console or Console()
    if wants_plain(plain, console):
        return PlainProgress(title, subject)
    return LiveProgress(title, subject, console=console)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "LiveProgress",
    "PlainProgress",
    "SequentialProgress",
    "open_progress",
    "wants_plain",
]
