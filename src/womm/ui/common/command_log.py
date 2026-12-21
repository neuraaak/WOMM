"""Literal command log lines shared by terminal and Textual rendering."""

from __future__ import annotations

from rich.text import Text

from ...shared.progress import LogStream


def command_log_text(
    label: str, line: str, stream: LogStream = "stdout", *, plain: bool = False
) -> Text:
    """Keep tool output readable without interpreting markup or controls."""
    clean = Text.from_ansi(line.replace("\r", "")).plain
    clean = "".join(
        char
        for char in clean
        if (char >= " " and not "\x7f" <= char <= "\x9f") or char in "\t\n"
    )
    text = Text()
    if label:
        text.append(f"[{label}] ", style="" if plain else "dim")
    if stream == "stderr":
        text.append("stderr: ", style="" if plain else "dim")
    text.append(clean, style="bold cyan" if stream == "command" and not plain else "")
    return text
