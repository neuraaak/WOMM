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
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Create a project from a catalog template."""
    from ...interfaces.project.create_interface import ProjectCreateInterface
    from ...ui.project import render_project_creation_result

    answers = parse_data_options(data)
    result = ProjectCreateInterface().create_project(
        template=template,
        destination=destination,
        answers=answers,
        force=force,
        pretend=pretend,
        defaults=defaults,
        setup=setup,
    )
    render_project_creation_result(
        result, verbose=verbose, suggest_setup=not (setup or pretend)
    )
    if not result.success:
        raise SystemExit(1)


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["create_command", "parse_data_options"]
