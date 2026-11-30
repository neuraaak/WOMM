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
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🩺 Report the installed runtime without changing user configuration."""
    from ezplog import LogLevel

    from ...interfaces import DoctorInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_doctor_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("Runtime Diagnostic")

    result = DoctorInterface().diagnose()
    render_doctor_result(result, verbose)


__all__ = ["doctor_cmd"]
