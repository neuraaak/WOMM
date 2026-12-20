#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT - Context Menu Command Group
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Context menu commands for WOMM CLI.

Wires the ``context`` group and its ``backup`` subgroup. The commands
themselves live in the sibling modules, grouped by responsibility.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from typing import TYPE_CHECKING

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ....interfaces import ContextMenuInterface

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

_NON_WINDOWS_MESSAGE = "Context menu management is Windows-specific"

# ///////////////////////////////////////////////////////////////
# COMMAND GROUPS
# ///////////////////////////////////////////////////////////////


context_group = typer.Typer(
    name="context",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@context_group.callback()
def _context_group(ctx: typer.Context) -> None:
    """Windows context menu management."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


context_backup_group = typer.Typer(
    name="backup",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)
context_group.add_typer(context_backup_group, name="backup")


@context_backup_group.callback()
def _context_backup_group(ctx: typer.Context) -> None:
    """Manage context menu backups."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _check_windows(manager: ContextMenuInterface) -> bool:
    """Print the non-Windows notice and report support status.

    Args:
        manager: Interface used to detect the platform.

    Returns:
        True when running on Windows, False otherwise.
    """
    from ....ui.common.machine_display import print_notice

    if manager.is_windows():
        return True
    print_notice(_NON_WINDOWS_MESSAGE)
    return False


# The command modules register themselves on the groups above at import
# time; they must be imported after the groups exist.
from . import backup, inventory, registration  # noqa: E402,F401

# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["context_backup_group", "context_group"]
