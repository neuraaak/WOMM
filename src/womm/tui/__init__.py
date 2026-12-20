#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TUI - Textual prototype of the WOMM interface
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Textual prototype of the WOMM interface.

A second entry point beside the Typer CLI: it calls the same interfaces and
renders their Result objects in a full-screen application. Textual is an
optional dependency (the ``tui`` extra), so this module imports it only when
the application starts.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def main() -> None:
    """Start the Textual application, or explain how to install it."""
    try:
        from .app import WommApp
    except ModuleNotFoundError as error:
        if error.name is None or not error.name.startswith("textual"):
            raise
        sys.stderr.write(
            "The WOMM interface needs the 'tui' extra:\n"
            '  uv tool install "womm-cli[tui]"\n'
        )
        raise SystemExit(1) from error

    WommApp().run()


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["main"]
