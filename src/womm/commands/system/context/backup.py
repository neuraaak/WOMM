#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT BACKUP - Backup file commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Backup commands for the context menu.

Everything under this group addresses backup *files*. Names are resolved
inside the backup directory and never treated as paths: ``restore`` writes
to the Windows registry, so an unresolved name must stop before it.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

# Third-party imports
import typer

# Local imports
from . import _check_windows, context_backup_group

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ....shared.results.context_results import BackupDataResult, BackupFileInfo

# ///////////////////////////////////////////////////////////////
# BACKUP CREATION
# ///////////////////////////////////////////////////////////////


@context_backup_group.command("create")
def context_backup_create(
    ctx: typer.Context,
    output: Annotated[
        str | None,
        typer.Option(
            "-o", "--output", help="Custom backup file path (default: auto-generated)"
        ),
    ] = None,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Create backup of current context menu entries."""
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import print_notice, render_context_backup_result

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    if output:
        target_backup = output
    else:
        backup_dir = manager.get_backup_directory()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_backup = str(backup_dir / f"context_menu_backup_{timestamp}.json")
    print_notice(f"Backup location: {target_backup}")

    result = manager.backup_entries(target_backup)

    render_context_backup_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# BACKUP INSPECTION
# ///////////////////////////////////////////////////////////////


@context_backup_group.command("list")
def context_backup_list(
    ctx: typer.Context,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """List available context menu backup files."""
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import (
        render_context_backup_list_result,
    )

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    result = manager.list_backups()

    render_context_backup_list_result(result)
    sys.exit(0 if result.success else 1)


@context_backup_group.command("show", no_args_is_help=True)
def context_backup_show(
    ctx: typer.Context,
    name: Annotated[str, typer.Argument(metavar="NAME")],
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Show the content of a context menu backup.

    NAME is a bare backup file name, as listed by 'backup list'.
    """
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import (
        render_context_backup_content_result,
    )

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    result = manager.read_backup(name)

    render_context_backup_content_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# RESTORE
# ///////////////////////////////////////////////////////////////


def _describe_resolved_backup(
    resolved: Path, content: BackupDataResult
) -> BackupFileInfo:
    """Describe an already resolved and readable backup file.

    Built from the confined path and the parsed content only: the backup
    listing is deliberately not consulted, so a readable backup whose name
    falls outside the listing glob stays restorable.

    Args:
        resolved: Confined path returned by ``resolve_backup_path``.
        content: Successful result returned by ``read_backup``.

    Returns:
        The metadata record expected by the restore confirmation prompt.
    """
    from ....shared.results.context_results import BackupFileInfo

    try:
        stat = resolved.stat()
        size_bytes = stat.st_size
        modified_time = datetime.fromtimestamp(stat.st_mtime)
    except OSError:
        size_bytes = 0
        modified_time = None

    return BackupFileInfo(
        filename=resolved.name,
        filepath=str(resolved),
        size_bytes=size_bytes,
        modified_time=modified_time,
        entry_count=(content.metadata or {}).get("total_entries", 0),
    )


@context_backup_group.command("restore")
def context_backup_restore(
    ctx: typer.Context,
    name: Annotated[str | None, typer.Argument(metavar="NAME")] = None,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Restore context menu entries from a backup.

    NAME is a bare backup file name, as listed by 'backup list'. Without
    NAME, a backup is chosen interactively.
    """
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import (
        print_notice,
        render_context_restore_result,
    )
    from ....ui.context import ContextMenuUI

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    if name:
        content = manager.read_backup(name)
        if not content.success:
            print_notice(str(content.error))
            print_notice("Run 'womm context backup list' to see available names")
            sys.exit(1)

        resolved = manager.resolve_backup_path(name)
        if resolved is None:
            print_notice(f"No readable backup named {name!r}")
            print_notice("Run 'womm context backup list' to see available names")
            sys.exit(1)

        selected = _describe_resolved_backup(resolved, content)
        target = str(resolved)
    else:
        listing = manager.list_backups()
        if not listing.success:
            print_notice(f"Could not list backups: {listing.error}")
            sys.exit(1)

        selected = ContextMenuUI.show_backup_selection_menu(listing.backups or [])
        if selected is None:
            print_notice("Restore cancelled")
            return
        target = selected.filepath

    if not ContextMenuUI.confirm_restore_operation(selected):
        print_notice("Restore cancelled")
        return

    result = manager.restore_entries(target)

    render_context_restore_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# CHERRY-PICK COMMANDS
# ///////////////////////////////////////////////////////////////


@context_backup_group.command("cherry-pick")
def context_cherry_pick(
    ctx: typer.Context,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colours")
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Cherry-pick specific context menu entries from backups."""
    from ....ui.common.machine_display import set_plain

    set_plain(plain, ctx)
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....shared.results.context_results import ContextCherryPickResult
    from ....ui.common import set_log_level
    from ....ui.common.machine_display import (
        print_notice,
        render_context_cherry_pick_result,
    )
    from ....ui.context import ContextMenuUI

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    backup_dir = manager.get_backup_directory()
    if not backup_dir.exists():
        print_notice("No backup directory found")
        print_notice("Create a backup first using 'womm context backup create'")
        sys.exit(1)

    all_entries = manager.collect_entries_from_backups()

    if not all_entries:
        print_notice("No context menu entries found in backups")
        sys.exit(1)

    current_keys = manager.get_current_entry_keys()
    available_entries = manager.filter_available_entries(all_entries, current_keys)

    if not available_entries:
        print_notice("All context menu entries from backups are already installed")
        result = ContextCherryPickResult(success=True, message="already_installed")
        render_context_cherry_pick_result(result)
        return

    selected_entries = ContextMenuUI.show_cherry_pick_menu(available_entries)
    if not selected_entries:
        print_notice("Cherry-pick cancelled")
        return

    results = manager.apply_cherry_picked_entries(selected_entries)

    success_count = sum(1 for success in results.values() if success)
    result = ContextCherryPickResult(
        success=success_count == len(selected_entries),
        success_count=success_count,
        total_selected=len(selected_entries),
        selected_entries=list(results.keys()),
    )
    render_context_cherry_pick_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "context_backup_create",
    "context_backup_list",
    "context_backup_restore",
    "context_backup_show",
    "context_cherry_pick",
]
