#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# DOCTOR - Runtime Diagnostics
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Read-only runtime diagnostics for the WOMM CLI.

This module owns the presentation (header, renderer) and drives the
interface, which returns a Result object.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Third-party imports
from typing import Annotated

import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.

# ///////////////////////////////////////////////////////////////
# COMMAND
# ///////////////////////////////////////////////////////////////


def doctor_cmd(
    plain: Annotated[
        bool,
        typer.Option(
            "--plain",
            help="Print plain lines, no colour (automatic in a pipe or in CI)",
        ),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Report the installed runtime without changing user configuration."""
    import time

    from ezplog import LogLevel

    from ...interfaces import DoctorInterface
    from ...ui.common import ezconsole, set_log_level
    from ...ui.common.inline_progress import wants_plain
    from ...ui.system.compact_display import print_doctor

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    plain = wants_plain(plain, ezconsole)
    started = time.monotonic()
    if plain:
        result = DoctorInterface().diagnose()
    else:
        with ezconsole.status("Diagnosing the runtime…", spinner="dots"):
            result = DoctorInterface().diagnose()
    print_doctor(
        result, console=ezconsole, plain=plain, elapsed=time.monotonic() - started
    )


__all__ = ["doctor_cmd"]
