#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TUI - Textual interface of WOMM
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Textual interface of WOMM, opened by ``womm`` alone in a terminal.

It calls the same interfaces as the commands and renders their Result
objects in a full-screen application.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def main() -> None:
    """Run the full-screen interface until the person quits."""
    # Imported here: `womm --version` and `womm -h` must not load Textual.
    from .app import WommApp

    WommApp().run()


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["main"]
