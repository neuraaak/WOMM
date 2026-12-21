"""Nonblocking terminal keys, with scoped POSIX terminal-mode restoration."""

from __future__ import annotations

import os
import sys
from contextlib import suppress
from typing import Any, TextIO


class InlineKeys:
    """Read keys only from an interactive stdin; never wait for input."""

    def __init__(self) -> None:
        self._stream: TextIO | None = None
        self._attributes: Any = None

    @property
    def active(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        """Enable character input, retaining the original terminal settings."""
        stream = sys.stdin
        try:
            if not stream.isatty():
                return
            if os.name != "nt":
                import termios
                import tty

                self._attributes = termios.tcgetattr(stream.fileno())
                self._stream = stream
                tty.setcbreak(stream.fileno())
            self._stream = stream
        except (OSError, ValueError, AttributeError):
            self.stop()

    def stop(self) -> None:
        """Restore stdin after success, interruption or an exception."""
        stream, self._stream = self._stream, None
        if stream is not None and self._attributes is not None:
            import termios

            with suppress(OSError, ValueError):
                termios.tcsetattr(stream.fileno(), termios.TCSADRAIN, self._attributes)
        self._attributes = None

    def poll(self) -> str:
        """Return currently available characters without blocking."""
        stream = self._stream
        if stream is None:
            return ""
        try:
            if os.name == "nt":
                import msvcrt

                keys = []
                while msvcrt.kbhit():
                    key = msvcrt.getwch()
                    if key in ("\x00", "\xe0"):
                        msvcrt.getwch()
                    else:
                        keys.append(key)
                return "".join(keys)
            import select

            descriptor = stream.fileno()
            if select.select([descriptor], [], [], 0)[0]:
                return os.read(descriptor, 64).decode(errors="replace")
        except (OSError, ValueError):
            self.stop()
        return ""
