"""Status glyphs shared by every view: one meaning each, everywhere."""

from __future__ import annotations

from rich.text import Text

# state -> (glyph, style)
MARKS: dict[str, tuple[str, str]] = {
    "ok": ("✔", "bold green"),
    "warning": ("▲", "bold yellow"),
    "failed": ("✘", "bold red"),
    "pending": ("○", "dim"),
    "skipped": ("–", "dim"),
}


def mark(state: str) -> Text:
    """The glyph of ``state``, styled."""
    glyph, style = MARKS[state]
    return Text(glyph, style=style)
