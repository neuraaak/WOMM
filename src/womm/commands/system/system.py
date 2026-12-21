#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SYSTEM - System Commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
System commands for WOMM CLI.

This module handles system detection and environment refresh. It owns the
presentation (headers, spinners, renderers) and drives the interfaces, which
return Result objects.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from typing import Annotated

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.

# ///////////////////////////////////////////////////////////////
# COMMAND GROUPS
# ///////////////////////////////////////////////////////////////


system_group = typer.Typer(
    name="system",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@system_group.callback()
def _system_group(ctx: typer.Context) -> None:
    """System detection and prerequisites."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


# ///////////////////////////////////////////////////////////////
# SYSTEM DETECTION COMMANDS
# ///////////////////////////////////////////////////////////////


PlainOption = Annotated[
    bool,
    typer.Option(
        "--plain", help="Plain output without colors (automatic in pipes or CI)."
    ),
]


@system_group.command("detect")
def system_detect(
    plain: PlainOption = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Detect system information and available tools."""
    from ...interfaces import SystemDetectorInterface
    from ...ui.common import ezconsole
    from ...ui.system.system_report import detection_rows, print_system_rows

    _verbose(verbose)
    result = SystemDetectorInterface().detect_system()
    print_system_rows(detection_rows(result), console=ezconsole, plain=plain)
    sys.exit(0 if result.success else 1)


@system_group.command("refresh-env")
def system_refresh_env(
    plain: PlainOption = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Reload PATH for the WOMM process on Windows; the parent shell is unchanged."""
    from ...interfaces import SystemEnvironmentInterface
    from ...ui.common import ezconsole
    from ...ui.system.system_report import print_system_rows, refresh_rows

    _verbose(verbose)
    interface = SystemEnvironmentInterface()
    result = interface.refresh_environment()
    accessible = (
        interface.verify_environment_refresh()
        if result.success and result.path_refreshed
        else False
    )
    print_system_rows(refresh_rows(result, accessible), console=ezconsole, plain=plain)
    sys.exit(0 if result.success else 1)


def _verbose(enabled: bool) -> None:
    if enabled:
        from ezplog import LogLevel

        from ...ui.common import set_log_level

        set_log_level(LogLevel.DEBUG.label)
