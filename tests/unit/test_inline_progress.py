#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST INLINE PROGRESS - Steps drawn in the shell
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""Tests for the inline (Rich Live) and plain progress sinks."""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import io

# Third-party imports
import pytest
from rich.console import Console

# Local imports
from womm.ui.common.inline_progress import (
    LiveProgress,
    PlainProgress,
    open_progress,
)
from womm.ui.common.steps import StepState

# ///////////////////////////////////////////////////////////////
# TESTS
# ///////////////////////////////////////////////////////////////

PLAN = [("check", "Check Python"), ("deps", "Dependencies"), ("git", "Git")]


def _terminal(buffer: io.StringIO) -> Console:
    return Console(file=buffer, force_terminal=True, width=80, color_system=None)


def test_open_progress_prints_plain_lines_outside_a_terminal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    piped = Console(file=io.StringIO())
    terminal = _terminal(io.StringIO())

    assert isinstance(open_progress("Setup", console=piped), PlainProgress)
    assert isinstance(open_progress("Setup", console=terminal), LiveProgress)
    assert isinstance(
        open_progress("Setup", console=terminal, plain=True), PlainProgress
    )
    monkeypatch.setenv("CI", "true")
    assert isinstance(open_progress("Setup", console=terminal), PlainProgress)


def test_live_progress_leaves_the_final_steps_in_the_scrollback() -> None:
    buffer = io.StringIO()
    with LiveProgress(
        "Setup python project", "/work", console=_terminal(buffer)
    ) as progress:
        progress.plan(PLAN)
        progress.start("check")
        progress.finish("check", "ok", "python")
        progress.start("deps")
        progress.finish("deps", "failed", "uv sync failed")
    progress.done("python project set up with problems")

    output = buffer.getvalue()
    final = output[output.rindex("Setup python project") :]
    assert "2/3" in final
    assert "✔" in final and "python" in final
    assert "✘" in final and "uv sync failed" in final
    assert "○" in final  # git never ran
    assert "1/3 steps · 1 failed" in final


def test_live_progress_skips_pending_steps_when_interrupted() -> None:
    progress = LiveProgress("Setup", console=_terminal(io.StringIO()))
    with pytest.raises(KeyboardInterrupt), progress:
        progress.plan(PLAN)
        progress.start("check")
        raise KeyboardInterrupt

    states = [step.state for step in progress.board.steps]
    assert states == [StepState.RUNNING, StepState.SKIPPED, StepState.SKIPPED]


def test_plain_progress_numbers_one_line_per_finished_step() -> None:
    buffer = io.StringIO()
    progress = PlainProgress("Setup python project", "/work")
    progress.console = Console(file=buffer, no_color=True, width=200)
    with progress:
        progress.plan(PLAN)
        progress.start("check")
        progress.finish("check", "ok", "python")
        progress.finish("deps", "failed", "uv sync failed")
    progress.done("python project set up with problems")

    lines = buffer.getvalue().splitlines()
    assert lines[0] == "Setup python project /work"
    assert lines[1].startswith("[1/3] Check Python .. ok  python")
    assert lines[2].startswith("[2/3] Dependencies .. failed  uv sync failed")
    assert lines[3].startswith("failed: python project set up with problems")
    assert "\x1b" not in buffer.getvalue()


@pytest.mark.parametrize("progress_type", [LiveProgress, PlainProgress])
def test_step_logs_are_kept_literal_in_the_scrollback(progress_type) -> None:
    buffer = io.StringIO()
    console = Console(file=buffer, width=200, force_terminal=True, color_system=None)
    progress = progress_type("Setup", console=console)
    with progress:
        progress.plan(PLAN)
        progress.start("deps")
        progress.log("deps", "$ uv sync", "command")
        progress.log("deps", "[red]literal[/red]\x1b[31m output\x1b[0m\r")
        progress.log("deps", "resolver failed", "stderr")
        progress.finish("deps", "failed")
    from rich.text import Text

    output = Text.from_ansi(buffer.getvalue()).plain
    assert "[Dependencies] $ uv sync" in output
    assert "[red]literal[/red] output" in output
    assert "[Dependencies] stderr: resolver failed" in output
    if progress_type is PlainProgress:
        assert "\x1b" not in buffer.getvalue()
