#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SHARED PROGRESS - Step reporting of long-running operations
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Progress contract between interfaces and whatever renders them.

An interface running several steps announces them through a
:class:`ProgressSink`: first the whole plan, then each step as it starts and
ends. The interface never draws anything; the CLI renders the steps inline
(Rich Live, or plain lines in a pipe) and the Textual interface in its step
list. Without a sink, :data:`NULL_PROGRESS` swallows the calls.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal, Protocol

# ///////////////////////////////////////////////////////////////
# TYPES
# ///////////////////////////////////////////////////////////////

# How a step ended. "warning" means it ran but needs attention.
StepOutcome = Literal["ok", "warning", "failed", "skipped"]
LogStream = Literal["command", "stdout", "stderr"]
OutputCallback = Callable[[str, LogStream], None]
COMMAND_OUTPUT: ContextVar[OutputCallback | None] = ContextVar(
    "command_output", default=None
)


@dataclass(frozen=True)
class StepLog:
    """One command or output line, attached to its setup step."""

    key: str
    line: str
    stream: LogStream = "stdout"


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class ProgressSink(Protocol):
    """Receive the steps of an operation, in order."""

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Announce every step as ``(key, label)`` pairs, before any runs."""

    def start(self, key: str, detail: str = "") -> None:
        """Mark the step ``key`` as running."""

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        """Receive a command or output line for the step."""

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        """End the step ``key`` with ``outcome`` and a one-line detail."""


class _NullProgress:
    """A sink that ignores every call."""

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Ignore the plan."""

    def start(self, key: str, detail: str = "") -> None:
        """Ignore the start."""

    def finish(self, key: str, outcome: StepOutcome = "ok", detail: str = "") -> None:
        """Ignore the end."""

    def log(self, key: str, line: str, stream: LogStream = "stdout") -> None:
        """Ignore command output."""


NULL_PROGRESS: ProgressSink = _NullProgress()

# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "COMMAND_OUTPUT",
    "NULL_PROGRESS",
    "LogStream",
    "OutputCallback",
    "ProgressSink",
    "StepLog",
    "StepOutcome",
    "step_output",
]


@contextmanager
def step_output(progress: ProgressSink, key: str) -> Generator[None]:
    """Route this thread's commands to one step, restoring nested scopes."""
    callback = (
        None
        if progress is NULL_PROGRESS
        else lambda line, stream: progress.log(key, line, stream)
    )
    token = COMMAND_OUTPUT.set(callback)
    try:
        yield
    finally:
        COMMAND_OUTPUT.reset(token)
