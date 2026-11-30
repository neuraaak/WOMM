#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT REGISTRATION - Register and unregister commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Registration commands for the context menu.

Behaviour is unchanged from the single-module version: these commands only
moved file.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING, Annotated

# Third-party imports
import typer

# Local imports
from . import _check_windows, context_group

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ....services.context import ContextParameters

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _resolve_registration_target(
    target_path: str | None,
    label: str | None,
    icon: str,
    root: bool,
    file: bool,
    files: bool,
    background: bool,
    file_types: Sequence[str] | None,
    extensions: Sequence[str] | None,
    interactive: bool,
) -> tuple[str, str, str, ContextParameters] | None:
    """Resolve the (target, label, icon, context_params) tuple for registration.

    Runs the interactive wizard or validates the non-interactive flags.

    Returns:
        The resolved tuple, or None if the user cancelled (interactive) or a
        required option is missing (non-interactive).
    """
    from ....services.context import ContextParameters
    from ....ui.common import ezprinter
    from ....ui.context import ContextMenuWizard

    if interactive:
        wizard_target, wizard_label, wizard_icon, context_params = (
            ContextMenuWizard.run_setup()
        )
        if not wizard_target or not wizard_label or context_params is None:
            return None
        resolved_icon = (
            wizard_icon if isinstance(wizard_icon, str) and wizard_icon else "auto"
        )
        return wizard_target, wizard_label, resolved_icon, context_params

    if not target_path:
        ezprinter.error("Missing required option: --target")
        ezprinter.info("Use --interactive for guided setup")
        return None
    if not label:
        ezprinter.error("Missing required option: --label")
        ezprinter.info("Use --interactive for guided setup")
        return None

    resolved_icon = icon if isinstance(icon, str) and icon else "auto"
    context_params = ContextParameters.from_flags(
        root=root,
        file=file,
        files=files,
        background=background,
        file_types=list(file_types) if file_types else None,
        extensions=list(extensions) if extensions else None,
    )
    return target_path, label, resolved_icon, context_params


# ///////////////////////////////////////////////////////////////
# REGISTRATION COMMANDS
# ///////////////////////////////////////////////////////////////


@context_group.command("register", no_args_is_help=True)
def context_register(
    target_path: Annotated[
        str | None,
        typer.Option(
            "--target", help="Script or executable to register in context menu"
        ),
    ] = None,
    label: Annotated[
        str | None,
        typer.Option("-l", "--label", help="Label to display in context menu"),
    ] = None,
    icon: Annotated[
        str,
        typer.Option(
            "--icon", help="Icon path or 'auto' for auto-detection (default: auto)"
        ),
    ] = "auto",
    root: Annotated[
        bool, typer.Option("--root", help="Register for root directories (drives) only")
    ] = False,
    file: Annotated[
        bool, typer.Option("--file", help="Register for single file selection")
    ] = False,
    files: Annotated[
        bool, typer.Option("-F", "--files", help="Register for multiple file selection")
    ] = False,
    background: Annotated[
        bool, typer.Option("--background", help="Register for background context only")
    ] = False,
    file_types: Annotated[
        list[str] | None,
        typer.Option(
            "--file-types",
            help="File types to register for (e.g., image, text, archive)",
        ),
    ] = None,
    extensions: Annotated[
        list[str] | None,
        typer.Option("--extension", help="Custom file extensions (e.g., .py, .js)"),
    ] = None,
    interactive: Annotated[
        bool,
        typer.Option("-I", "--interactive", help="Interactive mode - guided setup"),
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Verbose mode")
    ] = False,
) -> None:
    """📝 Register scripts in Windows context menu."""
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import ezpl, ezprinter, ezwizard
    from ....ui.context.display import render_script_registration_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("Context Menu Registration")

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        ezprinter.info("Consider using symbolic links or aliases on Unix systems")
        sys.exit(1)

    resolved = _resolve_registration_target(
        target_path,
        label,
        icon,
        root,
        file,
        files,
        background,
        file_types,
        extensions,
        interactive,
    )
    if resolved is None:
        if interactive:
            ezprinter.info("Registration cancelled")
            return
        sys.exit(1)
    resolved_target, resolved_label, resolved_icon, context_params = resolved

    if verbose:
        ezprinter.info(f"Target: {resolved_target}")
        ezprinter.info(f"Label: {resolved_label}")
        ezprinter.info(f"Icon: {resolved_icon}")
        if context_params:
            ezprinter.info(f"Context: {context_params.get_description()}")

    backup_dir = manager.get_backup_directory()
    backup_file = str(backup_dir / "context_menu_backup_before_register.json")
    with ezwizard.spinner_with_status("Creating backup before registration...") as (
        progress,
        task,
    ):
        progress.update(task, status="Creating backup...")
        backup_result = manager.backup_entries(backup_file)

    if not backup_result.success:
        ezprinter.error(f"Backup failed: {backup_result.error}")
        sys.exit(1)

    if verbose:
        ezprinter.info(f"Backup created: {backup_file}")

    with ezwizard.spinner_with_status("Registering script in context menu...") as (
        progress,
        task,
    ):
        progress.update(task, status="Adding registry entries...")
        result = manager.register_script(
            resolved_target, resolved_label, resolved_icon, False, context_params
        )

    render_script_registration_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# UNREGISTRATION COMMANDS
# ///////////////////////////////////////////////////////////////


@context_group.command("unregister", no_args_is_help=True)
def context_unregister(
    remove_key: Annotated[
        str,
        typer.Option("--remove", help="Key name to remove (as stored in registry)"),
    ],
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """🗑️ Unregister scripts from Windows context menu."""
    from ezplog import LogLevel

    from ....interfaces import ContextMenuInterface
    from ....ui.common import ezpl, ezprinter, ezwizard
    from ....ui.context.display import render_script_unregistration_result

    if verbose:
        ezpl.set_level(LogLevel.DEBUG.label)

    ezprinter.print_header("Context Menu Unregistration")

    manager = ContextMenuInterface()

    if not _check_windows(manager):
        return

    if verbose:
        ezprinter.info(f"Removing key: {remove_key}")

    with ezwizard.spinner_with_status("Unregistering script from context menu...") as (
        progress,
        task,
    ):
        progress.update(task, status="Removing registry entries...")
        result = manager.unregister_script(remove_key)

    render_script_unregistration_result(result)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["context_register", "context_unregister"]
