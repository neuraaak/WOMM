#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TUI MAIN - The interface as a child process of `womm serve`
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The interface as ``womm serve`` starts it: ``python -m womm.tui``.

It talks to the server through its standard streams instead of a terminal.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import os
import sys

# Third-party imports
from textual import messages
from textual.drivers.web_driver import WebDriver

# Local imports
from .app import WommApp

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class ServedDriver(WebDriver):
    """Textual's web driver, with a redraw packet and an end-of-input exit."""

    def on_meta(self, packet_type: str, payload: dict[str, object]) -> None:
        """Draw the whole screen again for a browser tab that just attached."""
        if packet_type == "redraw":
            self._app.call_later(self._app.refresh, layout=True)
        else:
            super().on_meta(packet_type, payload)

    def run_input_thread(self) -> None:
        """Read the server's packets; their end means the server stopped."""
        super().run_input_thread()
        if not self.exit_event.is_set():
            self._app.post_message(messages.ExitApp())


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _keep_streams_private() -> None:
    """Reserve the server's pipes for the driver.

    The commands WOMM runs inherit descriptors 0 and 1. Left on the pipes,
    they would swallow key presses and write into the packet stream.
    """
    # os.dup returns descriptors that child processes do not inherit.
    sys.__stdin__ = os.fdopen(os.dup(0), encoding="utf-8")
    sys.__stdout__ = os.fdopen(os.dup(1), "w", encoding="utf-8")
    with open(os.devnull, "rb") as nothing:
        os.dup2(nothing.fileno(), 0)
    os.dup2(2, 1)


def main() -> None:
    """Run the interface for the server that started this process."""
    _keep_streams_private()
    app = WommApp()
    app.driver_class = ServedDriver
    app.run()


# ///////////////////////////////////////////////////////////////
# EXECUTION ENTRY POINT
# ///////////////////////////////////////////////////////////////

if __name__ == "__main__":
    main()
