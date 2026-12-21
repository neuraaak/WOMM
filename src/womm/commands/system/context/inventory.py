#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT INVENTORY - Listing and quick setup commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Live-state commands for the context menu.

``list`` shows the registry's live entries, summary first. The former
``status`` command was a projection of this listing and no longer exists.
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

# Local imports
from . import _check_windows, context_group

# Heavy imports stay in the callbacks: `womm -h` must not load them.

# ///////////////////////////////////////////////////////////////
# LISTING COMMANDS
# ///////////////////////////////////////////////////////////////


@context_group.command("list")
def context_list(
    ctx: typer.Context,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """List registered context menu entries."""
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import (
        render_context_entries_result,
    )

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    result = manager.list_entries()

    render_context_entries_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# QUICK SETUP COMMANDS
# ///////////////////////////////////////////////////////////////


@context_group.command("quick-setup")
def context_quick_setup(
    ctx: typer.Context,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Quick setup common WOMM tools in context menu."""
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import render_context_setup_result

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    result = manager.quick_setup_tools(verbose)

    render_context_setup_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["context_list", "context_quick_setup"]
