#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CREATE - Create Project Command
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Create project command for WOMM CLI.

Renders a project from a catalog template (Copier-backed). Language and
framework choices live entirely in the template's ``copier.yml`` — this
command only forwards generic arguments.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from pathlib import Path
from typing import Annotated

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.

# ///////////////////////////////////////////////////////////////
# HELPERS
# ///////////////////////////////////////////////////////////////


def parse_data_options(values: list[str] | tuple[str, ...] | None) -> dict[str, str]:
    """Parse repeated ``--data KEY=VALUE`` options.

    Values stay raw strings: casting is delegated to the declared Copier
    question type.

    Args:
        values: Raw option values.

    Returns:
        dict[str, str]: Answers keyed by question name.

    Raises:
        typer.BadParameter: If an entry has no "=" separator.
    """
    answers: dict[str, str] = {}
    for item in values or ():
        key, separator, value = item.partition("=")
        if not separator or not key:
            raise typer.BadParameter(
                f"Expected KEY=VALUE, got: {item}", param_hint="--data"
            )
        answers[key] = value
    return answers


# ///////////////////////////////////////////////////////////////
# COMMAND
# ///////////////////////////////////////////////////////////////


def create_command(
    template: Annotated[str, typer.Argument(metavar="TEMPLATE")],
    destination: Annotated[Path, typer.Argument(metavar="DESTINATION")],
    data: Annotated[
        list[str] | None,
        typer.Option(
            "--data",
            metavar="KEY=VALUE",
            help="Pre-fill a template answer. Repeatable.",
        ),
    ] = None,
    defaults: Annotated[
        bool,
        typer.Option("--defaults", help="Use template defaults instead of prompting."),
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Render into a non-empty destination.")
    ] = False,
    pretend: Annotated[
        bool,
        typer.Option(
            "--pretend", help="Simulate the rendering without writing anything."
        ),
    ] = False,
    setup: Annotated[
        bool,
        typer.Option(
            "--setup",
            help="Prepare the environment after rendering (virtualenv, dependencies, git).",
        ),
    ] = False,
    plain: Annotated[
        bool,
        typer.Option(
            "--plain", help="Print plain step output (automatic in pipes or CI)."
        ),
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Create a project from a catalog template."""
    from ...interfaces.project.create_interface import ProjectCreateInterface
    from ...ui.common import ezconsole
    from ...ui.common.command_log import command_log_text
    from ...ui.common.inline_progress import SequentialProgress, wants_plain

    answers = parse_data_options(data)
    # Copier owns the terminal while asking questions: avoid a competing Live.
    plain_output = wants_plain(plain, ezconsole)
    with SequentialProgress(
        str(destination.resolve()),
        plain=plain_output or not defaults,
        console=ezconsole,
    ) as progress:
        result = ProjectCreateInterface().create_project(
            template=template,
            destination=destination,
            answers=answers,
            force=force,
            pretend=pretend,
            defaults=defaults,
            setup=setup,
            progress=progress,
        )
    status = "failed" if not result.success else "warning" if result.warnings else "ok"
    message = result.error if not result.success else result.message
    ezconsole.print(
        command_log_text(
            status, message or "Project creation finished", plain=plain_output
        )
    )
    for warning in result.warnings or []:
        ezconsole.print(command_log_text("warning", warning, plain=plain_output))
    if result.success:
        ezconsole.print(
            command_log_text("path", str(destination.resolve()), plain=plain_output)
        )
        if verbose and result.project_type:
            ezconsole.print(
                command_log_text("template", result.project_type, plain=plain_output)
            )
        if not (setup or pretend):
            ezconsole.print(
                command_log_text(
                    "hint",
                    f'Prepare the environment with womm setup detect -p "{destination}"',
                    plain=plain_output,
                )
            )
    if not result.success:
        raise SystemExit(1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["create_command", "parse_data_options"]
