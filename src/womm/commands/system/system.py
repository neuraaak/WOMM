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


@system_group.command("detect")
def system_detect(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🔍 Detect system information and available tools."""
    from ezplog import LogLevel
    from rich.progress import TaskID

    from ...interfaces import SystemDetectorInterface
    from ...ui.common import ezpl, ezprinter, ezwizard
    from ...ui.system import render_system_detection_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("System Detection")

    interface = SystemDetectorInterface()
    with ezwizard.spinner_with_status("Detecting system information...") as (
        progress,
        task,
    ):
        task_id = TaskID(task)
        progress.update(
            task_id,
            description="🔍 Detecting system information...",
            status="Scanning system...",
        )
        result = interface.detect_system()
        progress.update(task_id, status="Detection complete!")

    render_system_detection_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# ENVIRONMENT MANAGEMENT COMMANDS
# ///////////////////////////////////////////////////////////////


@system_group.command("refresh-env")
def system_refresh_env(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🔄 Refresh environment variables (Windows only)."""
    from ezplog import LogLevel
    from rich.progress import TaskID

    from ...interfaces import SystemEnvironmentInterface
    from ...ui.common import ezpl, ezprinter, ezwizard
    from ...ui.system import render_environment_refresh_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("Environment Refresh")

    interface = SystemEnvironmentInterface()
    with ezwizard.spinner_with_status("Refreshing environment variables...") as (
        progress,
        task,
    ):
        task_id = TaskID(task)
        progress.update(
            task_id,
            description="Refreshing environment variables...",
            status="Reading registry/system configuration...",
        )
        result = interface.refresh_environment()
        progress.update(
            task_id,
            status=(
                "Environment refreshed successfully!"
                if result.success
                else "Environment refresh failed."
            ),
        )

    accessible = interface.verify_environment_refresh() if result.success else False
    render_environment_refresh_result(result, accessible)
    sys.exit(0 if result.success else 1)
