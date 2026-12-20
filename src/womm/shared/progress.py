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
from collections.abc import Sequence
from typing import Literal, Protocol

# ///////////////////////////////////////////////////////////////
# TYPES
# ///////////////////////////////////////////////////////////////

# How a step ended. "warning" means it ran but needs attention.
StepOutcome = Literal["ok", "warning", "failed", "skipped"]

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class ProgressSink(Protocol):
    """Receive the steps of an operation, in order."""

    def plan(self, steps: Sequence[tuple[str, str]]) -> None:
        """Announce every step as ``(key, label)`` pairs, before any runs."""

    def start(self, key: str, detail: str = "") -> None:
        """Mark the step ``key`` as running."""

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


NULL_PROGRESS: ProgressSink = _NullProgress()

# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["NULL_PROGRESS", "ProgressSink", "StepOutcome"]
