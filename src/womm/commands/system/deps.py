#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# DEPS COMMAND - Dependencies Diagnostic
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Dependencies command for Works On My Machine.

Read-only diagnostic across the 2-strata dependency model:
- Strata 1: Runtimes (python, node, git)
- Strata 2: Runtime package managers (pip, uv, npm, yarn)

Installation is intentionally out of scope: WOMM reports what is present on the
machine, it does not install runtimes for you. System package managers (winget,
homebrew, apt) and a project's own packages are out of scope too.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
import time
from contextlib import AbstractContextManager, nullcontext
from typing import TYPE_CHECKING, Annotated

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from rich.console import Console

PlainOption = Annotated[
    bool,
    typer.Option(
        "--plain",
        help="Print plain lines, no colour (automatic in a pipe or in CI)",
    ),
]

# ///////////////////////////////////////////////////////////////
# MAIN DEPS GROUP
# ///////////////////////////////////////////////////////////////


deps_group = typer.Typer(
    name="deps",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@deps_group.callback()
def _deps_group(ctx: typer.Context) -> None:
    """
    Inspect the runtimes and runtime package managers WOMM relies on.

    The dependency model has 2 hierarchical strata:

    \b
    Strata 1: Runtimes (python, node, git)
    Strata 2: Runtime package managers (pip, uv, npm, yarn)

    This command is read-only: it reports what is installed, it does not
    install anything. Use your OS package manager to install what is missing.
    """
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


# ///////////////////////////////////////////////////////////////
# COMMANDS
# ///////////////////////////////////////////////////////////////


@deps_group.command(name="check")
def deps_check(
    verbose: Annotated[
        bool,
        typer.Option(
            "-v", "--verbose", help="Show the version and path of each component."
        ),
    ] = False,
    plain: PlainOption = False,
) -> None:
    """
    Check availability of all dependencies across both strata.

    Probes the runtimes and the runtime package managers, then reports which
    are present. Exit status is 0 when every runtime is installed and at least
    one runtime package manager is available.

    \b
    Example:
        womm deps check
        womm deps check -v
    """
    from ezplog import LogLevel

    from ...interfaces import DepsInterface
    from ...ui.common import set_log_level
    from ...ui.system.compact_display import print_deps_check

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    console, plain = _output(plain)
    started = time.monotonic()
    with _probing(console, plain):
        result = DepsInterface().check_all(detect_versions=verbose)
    print_deps_check(
        result,
        console=console,
        plain=plain,
        elapsed=time.monotonic() - started,
        verbose=verbose,
    )
    if not result.success:
        sys.exit(1)
    sys.exit(0 if (result.runtime_ok and result.package_managers_ok) else 1)


@deps_group.command(name="status")
def deps_status(
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Also show the path of each component."),
    ] = False,
    plain: PlainOption = False,
) -> None:
    """
    Show a comprehensive dependency status table.

    Renders a table with the status of every component across the two
    strata, including versions and availability.

    \b
    Example:
        womm deps status
        womm deps status -v
    """
    from ezplog import LogLevel

    from ...interfaces import DepsInterface
    from ...ui.common import set_log_level
    from ...ui.system.compact_display import print_deps_status

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    console, plain = _output(plain)
    started = time.monotonic()
    with _probing(console, plain):
        result = DepsInterface().show_status(detect_versions=True)
    print_deps_status(
        result,
        console=console,
        plain=plain,
        elapsed=time.monotonic() - started,
        verbose=verbose,
    )
    sys.exit(0 if result.success else 1)


@deps_group.command(name="list")
def deps_list(
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Reserved for future use.")
    ] = False,
    plain: PlainOption = False,
) -> None:
    """
    List the dependencies WOMM knows about (static inventory).

    Shows the configured runtimes and runtime package managers, without
    probing the machine.

    \b
    Example:
        womm deps list
    """
    from ezplog import LogLevel

    from ...interfaces import DepsInterface
    from ...ui.common import set_log_level
    from ...ui.system.compact_display import print_deps_inventory

    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    console, plain = _output(plain)
    result = DepsInterface().list_all()
    print_deps_inventory(result, console=console, plain=plain)
    sys.exit(0 if result.success else 1)


# ///////////////////////////////////////////////////////////////
# HELPERS
# ///////////////////////////////////////////////////////////////


def _output(plain: bool) -> tuple[Console, bool]:
    """The console to print to, and whether to print plain lines."""
    from ...ui.common import ezconsole
    from ...ui.common.inline_progress import wants_plain

    return ezconsole, wants_plain(plain, ezconsole)


def _probing(console: Console, plain: bool) -> AbstractContextManager[object]:
    """A spinner while the machine is probed, in a terminal only."""
    if plain:
        return nullcontext()
    return console.status("Probing the runtimes and package managers…")


# ///////////////////////////////////////////////////////////////
# EXPORT
# ///////////////////////////////////////////////////////////////

__all__ = ["deps_group"]
