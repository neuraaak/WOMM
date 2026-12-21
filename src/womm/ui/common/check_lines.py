#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CHECK LINES - Compact report of checks, inline in the shell
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
One line per check, a mark in front, then a one-line footer.

Read-only commands (``womm doctor``, ``womm deps``) print their findings
this way: aligned columns and the marks of the step list in a terminal, and
plain ``ok``/``warning``/``failed`` words with ``--plain``, in a pipe or in
CI. The marks mean the same as everywhere else in WOMM.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

# Third-party imports
from rich.console import Console
from rich.table import Table
from rich.text import Text

# Local imports
from .steps import MARKS, OUTCOME_STATES

# ///////////////////////////////////////////////////////////////
# MODELS
# ///////////////////////////////////////////////////////////////

# Marks and words of a check; "info" is a line with nothing to judge.
_INFO_MARK = ("·", "dim")
_WORDS = {
    "ok": "ok",
    "warning": "warning",
    "failed": "failed",
    "skipped": "skipped",
    "info": "-",
}


@dataclass(frozen=True)
class CheckLine:
    """One check: its state, its name, then any detail columns."""

    state: str
    name: str
    cells: tuple[str, ...] = ()


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def print_check_lines(
    lines: Sequence[CheckLine],
    *,
    console: Console,
    plain: bool,
    footer: str = "",
    hint: str = "",
) -> None:
    """Print ``lines`` aligned, then the footer and an optional hint."""
    if plain:
        _print_plain(lines, console, footer, hint)
        return

    table = Table.grid(padding=(0, 2))
    table.add_column(width=1, no_wrap=True)
    table.add_column(no_wrap=True, style="bold")
    columns = max((len(line.cells) for line in lines), default=0)
    for index in range(columns):
        last = index == columns - 1
        table.add_column(
            style="" if index == 0 else "dim",
            no_wrap=not last,
            overflow="fold" if last else "ellipsis",
        )
    for line in lines:
        cells = [*line.cells, *([""] * (columns - len(line.cells)))]
        table.add_row(_mark(line.state), line.name, *cells)
    console.print(table)
    if footer:
        console.print(Text(footer, style="dim"))
    if hint:
        console.print(Text.assemble(_mark("warning"), " ", hint))


def summarize(lines: Sequence[CheckLine], elapsed: float | None = None) -> str:
    """Footer counting the states: ``5 ok, 1 to check · 0.2s``."""
    counts = Counter(line.state for line in lines)
    parts = []
    if counts["ok"]:
        parts.append(f"{counts['ok']} ok")
    if counts["warning"]:
        parts.append(f"{counts['warning']} to check")
    if counts["failed"]:
        parts.append(f"{counts['failed']} failed")
    footer = ", ".join(parts) or f"{len(lines)} entries"
    if elapsed is not None:
        footer += f" · {elapsed:.1f}s"
    return footer


def _mark(state: str) -> Text:
    outcome = OUTCOME_STATES.get(state)  # type: ignore[call-overload]
    icon, style = MARKS[outcome] if outcome is not None else _INFO_MARK
    return Text(icon, style=style)


def _print_plain(
    lines: Sequence[CheckLine], console: Console, footer: str, hint: str
) -> None:
    rows = [
        (_WORDS.get(line.state, line.state), line.name, *line.cells) for line in lines
    ]
    widths = [
        max((len(row[index]) for row in rows if index < len(row)), default=0)
        for index in range(max((len(row) for row in rows), default=0))
    ]
    for row in rows:
        text = "  ".join(
            cell.ljust(widths[index]) for index, cell in enumerate(row)
        ).rstrip()
        console.print(text, markup=False, highlight=False, soft_wrap=True)
    if footer:
        console.print(footer, markup=False, highlight=False)
    if hint:
        console.print(f"warning: {hint}", markup=False, highlight=False, soft_wrap=True)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["CheckLine", "print_check_lines", "summarize"]
