#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# PATH - PATH Inspection and Backup Commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""User-facing PATH inspection, backup and restore commands."""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ...interfaces import SystemPathInterface

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

_CANCELLED = "Restoration cancelled"

# ///////////////////////////////////////////////////////////////
# COMMAND GROUPS
# ///////////////////////////////////////////////////////////////


path_group = typer.Typer(
    name="path",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@path_group.callback()
def _path_group(ctx: typer.Context) -> None:
    """🧭 PATH utilities: inspect, back up and restore your PATH."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


path_backup_group = typer.Typer(
    name="backup",
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)
path_group.add_typer(path_backup_group, name="backup")


@path_backup_group.callback()
def _path_backup_group() -> None:
    """💾 Manage PATH backups."""


# ///////////////////////////////////////////////////////////////
# PATH INSPECTION
# ///////////////////////////////////////////////////////////////


@path_group.command("list")
def path_list(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """📋 List the entries of your current PATH."""
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_entries_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("Current PATH")
    result = SystemPathInterface().list_path_entries()
    render_path_entries_result(result)
    if not result.success:
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# PATH MODIFICATION
# ///////////////////////////////////////////////////////////////


@path_group.command("add", no_args_is_help=True)
def path_add(
    directory: Annotated[Path, typer.Argument(metavar="DIRECTORY")],
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """➕ Add a directory to your PATH.

    DIRECTORY must exist and hold at least one executable. The current PATH
    is backed up before the change, so 'backup restore' undoes it.
    """
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_operation_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Entry Addition")
    result = SystemPathInterface().add_to_path(directory)
    render_path_operation_result(result, context="add")
    if not result.success:
        sys.exit(1)


@path_group.command("remove", no_args_is_help=True)
def path_remove(
    directory: Annotated[Path, typer.Argument(metavar="DIRECTORY")],
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """➖ Remove a directory from your PATH.

    DIRECTORY does not have to exist — dropping the entry of an uninstalled
    tool is the usual reason to run this. The current PATH is backed up
    before the change.
    """
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_operation_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Entry Removal")
    result = SystemPathInterface().remove_from_path(directory)
    render_path_operation_result(result, context="remove")
    if not result.success:
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# BACKUP MANAGEMENT
# ///////////////////////////////////////////////////////////////


@path_backup_group.command("create")
def path_backup_create(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """💾 Create a backup of your current PATH."""
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_backup_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Backup Creation")
    result = SystemPathInterface().create_backup()
    render_path_backup_result(result)
    if not result.success:
        sys.exit(1)


@path_backup_group.command("list")
def path_backup_list(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """📋 List available PATH backups."""
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_backup_list_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Backup List")
    result = SystemPathInterface().list_backups()
    render_path_backup_list_result(result)
    if not result.success:
        sys.exit(1)


@path_backup_group.command("show", no_args_is_help=True)
def path_backup_show(
    name: Annotated[str, typer.Argument(metavar="NAME")],
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🔍 Show the content of a PATH backup (file name, not a path)."""
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter
    from ...ui.system import render_path_backup_content_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Backup Content")
    result = SystemPathInterface().read_backup(name)
    render_path_backup_content_result(result)
    if not result.success:
        sys.exit(1)


@path_backup_group.command("restore")
def path_backup_restore(
    name: Annotated[str | None, typer.Argument(metavar="NAME")] = None,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🔄 Restore your PATH from a backup.

    NAME is a bare backup file name, as listed by 'backup list'. Without
    NAME, a backup is chosen interactively.
    """
    from ezplog import LogLevel

    from ...interfaces import SystemPathInterface
    from ...ui.common import ezpl, ezprinter

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("PATH Restoration")
    manager = SystemPathInterface()
    if name:
        _restore_named_backup(manager, name)
    else:
        _run_path_restore(manager)


# ///////////////////////////////////////////////////////////////
# RESTORE
# ///////////////////////////////////////////////////////////////


def _confirm_restore() -> bool:
    """Ask for an explicit confirmation before writing the user's PATH."""
    from ...ui.common import InteractiveMenu

    confirm_menu = InteractiveMenu(title="Confirm Restoration", border_style="yellow")
    return confirm_menu.confirm_action("Proceed with restoration?", default_yes=True)


def _restore_named_backup(manager: SystemPathInterface, name: str) -> None:
    """Restore the PATH from an explicitly named backup.

    The name stays bare on the whole path: ``read_backup()`` and
    ``restore_backup()`` each confine it inside the backup directory, and
    the readability check runs first so an unusable name stops before the
    confirmation prompt.
    """
    from ...ui.common import ezprinter
    from ...ui.system import (
        render_path_backup_content_result,
        render_path_operation_result,
    )

    content = manager.read_backup(name)
    if not content.success:
        render_path_backup_content_result(content)
        ezprinter.info("Run 'womm path backup list' to see available names")
        sys.exit(1)

    ezprinter.info(f"Backup: {name} ({len(content.entries or [])} PATH entries)")

    if not _confirm_restore():
        ezprinter.system(_CANCELLED)
        return

    restore_result = manager.restore_backup(name)
    render_path_operation_result(restore_result, context="restore")
    if not restore_result.success:
        sys.exit(1)


def _run_path_restore(manager: SystemPathInterface) -> None:
    """Interactively select a PATH backup and restore it."""
    from ...ui.common import InteractiveMenu, ezprinter, format_backup_item
    from ...ui.system import (
        render_path_backup_list_result,
        render_path_operation_result,
    )

    list_result = manager.list_backups()
    if not list_result.success:
        render_path_backup_list_result(list_result)
        sys.exit(1)

    backups = list_result.backups or []
    if not backups:
        ezprinter.system("No PATH backups found")
        return

    table = ezprinter.create_table(
        title="Available PATH Backups",
        columns=[
            ("Index", "cyan", True),
            ("Backup File", "green", False),
            ("Date", "yellow", False),
            ("Size", "blue", False),
            ("PATH Entries", "magenta", False),
        ],
    )
    for index, backup in enumerate(backups, 1):
        table.add_row(
            str(index),
            backup.name,
            backup.modified,
            f"{backup.size} bytes",
            str(backup.path_entries),
        )
    ezprinter.console.print(table)
    ezprinter.console.print("")

    # The menu carries the bare name, not the path: restore_backup() confines
    # the name inside the backup directory itself.
    menu_items = [
        {
            "file": Path(backup.path),
            "name": backup.name,
            "path_entries": backup.path_entries,
        }
        for backup in backups
    ]
    menu = InteractiveMenu(title="Select Backup to Restore", border_style="cyan")
    selected = menu.select_from_list(menu_items, display_func=format_backup_item)
    if selected is None:
        ezprinter.system(_CANCELLED)
        return

    if not _confirm_restore():
        ezprinter.system(_CANCELLED)
        return

    restore_result = manager.restore_backup(selected["name"])
    render_path_operation_result(restore_result, context="restore")
    if not restore_result.success:
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["path_group"]
