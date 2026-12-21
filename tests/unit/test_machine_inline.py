"""Compact commands honour --plain without leaking mode between invocations."""

from unittest.mock import MagicMock

from rich.console import Console
from typer.testing import CliRunner

from womm.commands.core.path import path_group
from womm.commands.system.context import context_group
from womm.shared.results import ContextEntriesResult, PathOperationResult


def test_path_plain_is_literal_and_local_to_the_command(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    manager = MagicMock()
    manager.list_path_entries.return_value = PathOperationResult(
        True, path_entries=["/[red]bin[/red]"], message="PATH read"
    )
    monkeypatch.setattr("womm.interfaces.SystemPathInterface", lambda: manager)
    monkeypatch.setattr(
        "womm.ui.common.machine_display.ezconsole", Console(force_terminal=True)
    )
    runner = CliRunner()
    plain = runner.invoke(path_group, ["list", "--plain"])
    assert plain.exit_code == 0
    assert "[red]bin[/red]" in plain.output
    assert "warning" in plain.output
    assert "\x1b" not in plain.output
    assert "✔" not in plain.output and "▲" not in plain.output
    assert "╭" not in plain.output
    normal = runner.invoke(path_group, ["list"])
    assert normal.exit_code == 0
    assert "▲" in normal.output


def test_path_ci_uses_plain_text_even_on_a_terminal(monkeypatch):
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("TERM", "xterm-256color")
    manager = MagicMock()
    manager.list_path_entries.return_value = PathOperationResult(
        True, path_entries=["/[red]bin[/red]"], message="PATH read"
    )
    monkeypatch.setattr("womm.interfaces.SystemPathInterface", lambda: manager)
    monkeypatch.setattr(
        "womm.ui.common.machine_display.ezconsole", Console(force_terminal=True)
    )

    result = CliRunner().invoke(path_group, ["list"])

    assert result.exit_code == 0
    assert "[red]bin[/red]" in result.output
    assert "warning" in result.output
    assert "\x1b" not in result.output
    assert "✔" not in result.output and "▲" not in result.output
    assert "╭" not in result.output


def test_context_plain_uses_the_same_compact_rows(monkeypatch):
    manager = MagicMock()
    manager.is_windows.return_value = True
    manager.list_entries.return_value = ContextEntriesResult(
        True,
        entries={
            "background": [
                {
                    "key_name": "tool",
                    "display_name": "[red]Tool[/red]",
                    "command": '"tool.exe" "%V"',
                }
            ]
        },
    )
    monkeypatch.setattr("womm.interfaces.ContextMenuInterface", lambda: manager)
    monkeypatch.setattr(
        "womm.ui.common.machine_display.ezconsole", Console(force_terminal=True)
    )
    result = CliRunner().invoke(context_group, ["list", "--plain"])
    assert result.exit_code == 0
    assert "background" in result.output and "tool.exe" in result.output
    assert "[red]Tool[/red]" in result.output
    assert "\x1b" not in result.output and "✔" not in result.output
    assert "╭" not in result.output
