"""Inline journal hotkeys and terminal restoration."""

import io
import os
import sys

import pytest
from rich.console import Console

from womm.ui.common.inline_input import InlineKeys
from womm.ui.common.inline_progress import LiveProgress, PlainProgress, open_progress


def _settings(terminal: int) -> list:
    """Return the terminal attributes, without what the macOS kernel reports.

    macOS raises PENDIN by itself when canonical mode comes back: it is the
    state of the input queue, not a setting that was left behind.
    """
    import termios

    attributes = termios.tcgetattr(terminal)
    if sys.platform == "darwin":
        attributes[3] &= ~0x20000000
    return attributes


def test_journal_toggle_retains_literal_recent_lines(monkeypatch):
    keys = iter(["", "l", "l"])
    progress = LiveProgress("Setup", console=Console(file=io.StringIO(), width=120))
    monkeypatch.setattr(progress._keys, "poll", lambda: next(keys))
    progress.plan([("deps", "Dependencies")])
    progress.log("deps", "[red]literal[/red]\x1b[31m output\x1b[0m")
    progress.log("deps", "tool failed", "stderr")
    output = io.StringIO()
    console = Console(file=output, width=120, color_system=None)
    console.print(progress)
    assert "Recent command output" not in output.getvalue()
    output.seek(0)
    output.truncate()
    console.print(progress)
    assert "Recent command output" in output.getvalue()
    assert "[red]literal[/red] output" in output.getvalue()
    assert "[Dependencies] stderr: tool failed" in output.getvalue()
    output.seek(0)
    output.truncate()
    console.print(progress)
    assert "Recent command output" not in output.getvalue()


@pytest.mark.skipif(os.name == "nt", reason="POSIX pseudo-terminal")
@pytest.mark.parametrize("interrupt", [False, True])
def test_posix_keys_are_nonblocking_and_restore_terminal(monkeypatch, interrupt):
    import termios

    master, slave = os.openpty()
    try:
        with os.fdopen(os.dup(slave), "r") as stream:
            monkeypatch.setattr(sys, "stdin", stream)
            before = _settings(slave)
            progress = LiveProgress("Setup", console=Console(file=io.StringIO()))
            progress._live.auto_refresh = False
            if interrupt:
                with pytest.raises(KeyboardInterrupt), progress:
                    assert progress._keys.active
                    raise KeyboardInterrupt
            else:
                with progress:
                    assert progress._keys.active
                    assert not termios.tcgetattr(slave)[3] & termios.ICANON
                    os.write(master, b"l")
                    # No newline is necessary in cbreak mode.
                    assert progress._keys.poll() == "l"
                    assert progress._keys.poll() == ""
            assert _settings(slave) == before
            assert not progress._keys.active
    finally:
        os.close(master)
        os.close(slave)


def test_redirected_stdin_is_never_read(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("l"))
    keys = InlineKeys()
    keys.start()
    assert not keys.active
    assert keys.poll() == ""
    assert sys.stdin.read() == "l"
    keys.stop()


@pytest.mark.parametrize("mode", ["plain", "pipe", "ci"])
def test_noninteractive_modes_do_not_start_keys(monkeypatch, mode):
    def unexpected(_self):
        pytest.fail("Noninteractive output must not read keys")

    monkeypatch.setattr(InlineKeys, "start", unexpected)
    monkeypatch.delenv("CI", raising=False)
    if mode == "ci":
        monkeypatch.setenv("CI", "true")
    console = Console(file=io.StringIO(), force_terminal=mode != "pipe")
    with open_progress("Setup", plain=mode == "plain", console=console) as progress:
        assert isinstance(progress, PlainProgress)
        progress.plan([("deps", "Dependencies")])
        progress.finish("deps")


def test_windows_keys_use_nonblocking_console_api(monkeypatch):
    from types import SimpleNamespace

    from womm.ui.common import inline_input

    class Terminal(io.StringIO):
        def isatty(self):
            return True

    pending = ["\xe0", "K", "l"]
    monkeypatch.setattr(inline_input, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(sys, "stdin", Terminal())
    monkeypatch.setitem(
        sys.modules,
        "msvcrt",
        SimpleNamespace(kbhit=lambda: bool(pending), getwch=lambda: pending.pop(0)),
    )
    keys = InlineKeys()
    keys.start()
    assert keys.active
    assert keys.poll() == "l"
    assert keys.poll() == ""
    keys.stop()
    assert not keys.active


@pytest.mark.skipif(os.name == "nt", reason="POSIX pseudo-terminal")
def test_failed_live_start_restores_terminal(monkeypatch):
    master, slave = os.openpty()
    try:
        with os.fdopen(os.dup(slave), "r") as stream:
            monkeypatch.setattr(sys, "stdin", stream)
            before = _settings(slave)
            progress = LiveProgress("Setup", console=Console(file=io.StringIO()))

            def fail():
                raise RuntimeError("display unavailable")

            monkeypatch.setattr(progress._live, "start", fail)
            with pytest.raises(RuntimeError, match="display unavailable"), progress:
                pytest.fail("Live startup should fail")
            assert _settings(slave) == before
            assert not progress._keys.active
    finally:
        os.close(master)
        os.close(slave)
