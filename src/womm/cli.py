#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# WOMM CLI - Main CLI Entry Point
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""Typer entry point for Works On My Machine."""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import os
import sys

# Third-party imports
from typing import Annotated

import typer

# Local imports
from ._version import __version__
from .commands.core import docs_command, doctor_cmd, path_group
from .commands.project import create_command, setup_group, template_group
from .commands.system import context_group, deps_group, system_group

# ///////////////////////////////////////////////////////////////
# CONSOLE CONFIGURATION
# ///////////////////////////////////////////////////////////////


def _configure_windows_console() -> None:
    """Configure existing Windows console streams for UTF-8 output."""
    if sys.platform != "win32":
        return

    os.environ["PYTHONIOENCODING"] = "utf-8"
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


_configure_windows_console()


# ///////////////////////////////////////////////////////////////
# UPDATE NOTICE
# ///////////////////////////////////////////////////////////////

# Any non-empty value turns the PyPI release check off.
NO_UPDATE_CHECK_ENV = "WOMM_NO_UPDATE_CHECK"


def _update_check_enabled() -> bool:
    """Check for releases only for a person at a terminal, never in CI."""
    if os.environ.get(NO_UPDATE_CHECK_ENV) or os.environ.get("CI"):
        return False
    return sys.stderr.isatty()


# Any non-empty value keeps `womm` alone on the welcome screen.
NO_INTERFACE_ENV = "WOMM_NO_TUI"


def _interface_enabled() -> bool:
    """Open the full-screen interface only for a person at a terminal."""
    if os.environ.get(NO_INTERFACE_ENV) or os.environ.get("CI"):
        return False
    return sys.stdin.isatty() and sys.stdout.isatty()


def _report_update() -> None:
    """Print a one-line notice on stderr when a newer release exists."""
    # Imported here: deciding whether to check must cost nothing.
    from .services.system.update_service import check_for_update

    update = check_for_update(__version__)
    if update is not None:
        typer.secho(
            f"\nWOMM {update.latest} is available (installed: {update.current})."
            f" Upgrade with: {update.upgrade_command}",
            fg="yellow",
            err=True,
        )


def _version_status() -> tuple[str, str]:
    """Describe, for the welcome screen, whether WOMM is up to date.

    Returns:
        tuple[str, str]: The text to show and its color.
    """
    if not _update_check_enabled():
        return f"WOMM {__version__} (update check skipped).", "cyan"

    from .services.system.update_service import (
        is_newer,
        latest_release,
        upgrade_command,
    )

    latest = latest_release()
    if latest is None:
        return (
            f"WOMM {__version__}. PyPI could not be reached to check for updates.",
            "yellow",
        )
    if is_newer(latest, __version__):
        return (
            f"WOMM {latest} is available (installed: {__version__}).\n"
            f"Upgrade with: {upgrade_command()}",
            "yellow",
        )
    return f"WOMM {__version__} is up to date.", "green"


# ///////////////////////////////////////////////////////////////
# MAIN CLI FUNCTION
# ///////////////////////////////////////////////////////////////


womm = typer.Typer(
    name="womm",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
    pretty_exceptions_show_locals=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"WOMM, version {__version__}")
        raise typer.Exit()


@womm.callback()
def _womm(
    ctx: typer.Context,
    _version: Annotated[
        bool,
        typer.Option(
            "--version",
            "-v",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Works On My Machine - Universal development tools.

    Without a command, opens the interface in the terminal.
    """
    if ctx.invoked_subcommand is not None:
        if _update_check_enabled():
            # Runs once the command is done, failed runs included.
            ctx.call_on_close(_report_update)
    elif _interface_enabled():
        # Imported here: `womm --version` and `womm -h` must not load Textual.
        from .tui import main as run_interface

        run_interface()
    else:
        # Imported here: the logger setup must not slow down `--version`/`-h`.
        from rich.text import Text

        from .ui.common import ezprinter

        welcome = Text(
            r""" __      _____  __  __ __  __
 \ \    / / _ \|  \/  |  \/  |
  \ \/\/ / (_) | |\/| | |\/| |
   \_/\_/ \___/|_|  |_|_|  |_|""",
            style="cyan",
        )
        welcome.append("\n\nWorks On My Machine\n", style="bold white")
        welcome.append(
            "Development tools for Python and JavaScript.\n\n", style="white"
        )
        welcome.append(
            "womm --help   Commands       womm docs   Documentation", style="dim"
        )
        panel = ezprinter.create_panel(
            welcome,
            title="WOMM",
            title_align="left",
            border_style="cyan",
            padding=(1, 2),
        )
        ezprinter.console.print(panel)

        status, color = _version_status()
        ezprinter.console.print(
            ezprinter.create_info_panel(
                "Version", status, style=color, border_style=color
            )
        )


# ///////////////////////////////////////////////////////////////
# COMMAND REGISTRATION
# ///////////////////////////////////////////////////////////////


@womm.command("serve")
def _serve(
    port: Annotated[
        int,
        typer.Option("--port", "-p", min=1, max=65535, help="Local port to use."),
    ] = 8000,
    open_browser: Annotated[
        bool,
        typer.Option("--open/--no-open", help="Open the default browser."),
    ] = True,
) -> None:
    """Open the interface in a browser, on this machine only."""
    try:
        from .tui.web import HOST, serve
    except ModuleNotFoundError as error:
        if error.name not in ("aiohttp", "textual_serve"):
            raise
        from .services.system.update_service import install_extra_command

        typer.echo(
            "Error: womm serve needs optional dependencies.\n"
            f"Install them with: {install_extra_command('serve')}",
            err=True,
        )
        raise typer.Exit(1) from error

    try:
        serve(port, open_browser, typer.echo)
    except OSError as error:
        typer.echo(
            f"Error: cannot listen on {HOST}:{port} ({error.strerror}). "
            "Choose another port with --port.",
            err=True,
        )
        raise typer.Exit(1) from error


womm.command("docs")(docs_command)
womm.command("doctor")(doctor_cmd)
womm.command("create", no_args_is_help=True)(create_command)
for name, group in (
    ("path", path_group),
    ("system", system_group),
    ("context", context_group),
    ("setup", setup_group),
    ("template", template_group),
    ("deps", deps_group),
):
    womm.add_typer(group, name=name)


def main() -> None:
    """Run the WOMM command-line interface."""
    womm()


if __name__ == "__main__":
    main()
