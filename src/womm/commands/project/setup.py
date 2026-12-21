#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SETUP - Setup Commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Setup commands for WOMM CLI.

This module handles configuration of existing projects using the modular architecture.
Provides commands for setting up development environments in existing projects.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

# Third-party imports
import typer

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ...interfaces import ProjectManagerInterface

# Steps are drawn inline in a terminal; --plain prints one line per step.
PlainOption = Annotated[
    bool,
    typer.Option(
        "--plain",
        help="Print one plain line per step (automatic in a pipe or in CI)",
    ),
]

# ///////////////////////////////////////////////////////////////
# COMMAND GROUPS
# ///////////////////////////////////////////////////////////////


setup_group = typer.Typer(
    name="setup",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@setup_group.callback()
def _setup_group(
    ctx: typer.Context,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
    update_tools: Annotated[
        bool,
        typer.Option(
            "--update",
            help="Update official template tooling and reviewed configurations",
        ),
    ] = False,
    update_path: Annotated[
        Path,
        typer.Option("--path", exists=True, file_okay=False, help="Project to update"),
    ] = Path("."),
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Resolve and validate an update without changing the project",
        ),
    ] = False,
    allow_destructive_actions: Annotated[
        bool,
        typer.Option(
            "--allow-destructive-actions",
            help="Allow reviewed block moves and destructive configuration migrations",
        ),
    ] = False,
) -> None:
    """Configure existing projects with development tools."""
    # Configure verbose mode if requested
    if verbose:
        from ezplog import LogLevel

        from ...ui.common import set_log_level

        set_log_level(LogLevel.DEBUG.label)

    update_options = (
        dry_run
        or allow_destructive_actions
        or (source := ctx.get_parameter_source("update_path")) is not None
        and source.name == "COMMANDLINE"
    )
    if ctx.invoked_subcommand is not None and (update_tools or update_options):
        raise typer.BadParameter(
            "Update options cannot be combined with a setup subcommand"
        )
    if update_options and not update_tools:
        raise typer.BadParameter("These options require --update")
    if update_tools:
        from ...interfaces.project.tooling_update_interface import update_tooling
        from ...ui.common import ezprinter
        from ...ui.project.setup.tooling_update_display import print_tooling_update_plan

        def approve(result: Any) -> bool:
            print_tooling_update_plan(result)
            return typer.confirm("Apply this tooling update?", default=False)

        result = update_tooling(
            update_path,
            dry_run=dry_run,
            allow_destructive_actions=allow_destructive_actions,
            approve=approve,
        )
        if not result.success:
            typer.echo(f"Error: {result.error}", err=True)
            raise typer.Exit(1)
        if dry_run:
            print_tooling_update_plan(result)
        ezprinter.info(result.message)
        if result.backup_path:
            ezprinter.info(f"Backup: {result.backup_path}")
    elif ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


# ///////////////////////////////////////////////////////////////
# AUTO-DETECTION COMMANDS
# ///////////////////////////////////////////////////////////////


@setup_group.command("detect")
def setup_detect(
    project_path: Annotated[
        Path,
        typer.Option(
            "-p",
            "--path",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Path to the project directory",
        ),
    ] = Path("."),
    interactive: Annotated[
        bool,
        typer.Option(
            "-I", "--interactive", help="Run in interactive mode with guided setup"
        ),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Detect the project type and show the setup steps available for it.

    Use -I to run the guided setup on the detected type.
    """
    from ezplog import LogLevel

    from ...interfaces import ProjectManagerInterface
    from ...services.project.setup_profile_resolver import list_setup_identifiers
    from ...ui.common import ezprinter, set_log_level

    # Configure verbose mode if requested
    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    # Initialize project manager (lazy loading)
    project_manager = ProjectManagerInterface()

    try:
        # Detect project type using ProjectManagerInterface
        detection_result = project_manager.detect_project_type(project_path)
        detected_type = detection_result.project_type
        confidence = detection_result.confidence

        if detected_type == "unknown" or not detected_type:
            if not detection_result.success and detection_result.error:
                ezprinter.error(
                    f"Error detecting project type: {detection_result.error}"
                )
            else:
                ezprinter.error(
                    "No suitable project type detected in the specified directory"
                )
                known = ", ".join(
                    identifier for identifier, _description in list_setup_identifiers()
                )
                ezprinter.info(f"Supported project types: {known}")
            sys.exit(1)

        ezprinter.success(
            f"Detected project type: {detected_type} (confidence: {confidence}%)"
        )

        # Interactive mode
        if interactive:
            success = _run_interactive_setup(
                project_manager, detected_type, project_path
            )
            if not success:
                sys.exit(1)
            return

        # Non-interactive mode
        options: dict[str, Any] = {}
        success = _run_direct_setup(
            project_manager, detected_type, project_path, options
        )
        if not success:
            sys.exit(1)
        return

    except Exception as e:
        ezprinter.error(f"Error detecting project type: {e}")
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# PYTHON PROJECT COMMANDS
# ///////////////////////////////////////////////////////////////


@setup_group.command("python")
def setup_python(
    project_path: Annotated[
        Path,
        typer.Option(
            "-p",
            "--path",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Path to the Python project directory",
        ),
    ] = Path("."),
    interactive: Annotated[
        bool,
        typer.Option(
            "-I", "--interactive", help="Run in interactive mode with guided setup"
        ),
    ] = False,
    virtual_env: Annotated[
        bool, typer.Option("--virtual-env", help="Create virtual environment")
    ] = False,
    install_deps: Annotated[
        bool,
        typer.Option(
            "--install-deps", help="Install dependencies, development ones included"
        ),
    ] = False,
    setup_git_hooks: Annotated[
        bool,
        typer.Option(
            "--setup-git-hooks",
            help="Initialize the Git repository and install its pre-commit hooks",
        ),
    ] = False,
    setup_vscode: Annotated[
        bool,
        typer.Option(
            "--setup-vscode",
            help="Write the VS Code settings and recommended extensions",
        ),
    ] = False,
    plain: PlainOption = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Configure existing Python project with development environment.

    Every step is opt-in: pass the flags of the steps to run. Without any,
    the project is only checked and nothing is written.
    """
    from ezplog import LogLevel

    from ...interfaces import ProjectManagerInterface
    from ...ui.common import ezprinter, set_log_level

    # Configure verbose mode if requested
    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    # Initialize project manager
    project_manager = ProjectManagerInterface()

    try:
        # Interactive mode
        if interactive:
            success = _run_interactive_setup(
                project_manager, "python", project_path, plain=plain
            )
            if not success:
                sys.exit(1)
            return

        # Non-interactive mode
        options = {
            "virtual_env": virtual_env,
            "install_deps": install_deps,
            "setup_git_hooks": setup_git_hooks,
            "setup_vscode": setup_vscode,
        }
        success = _run_direct_setup(
            project_manager, "python", project_path, options, plain=plain
        )
        if not success:
            sys.exit(1)
        return

    except Exception as e:
        ezprinter.error(f"Error configuring Python project: {e}")
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# JAVASCRIPT PROJECT COMMANDS
# ///////////////////////////////////////////////////////////////


@setup_group.command("javascript")
def setup_javascript(
    project_path: Annotated[
        Path,
        typer.Option(
            "-p",
            "--path",
            exists=True,
            file_okay=False,
            dir_okay=True,
            help="Path to the JavaScript project directory",
        ),
    ] = Path("."),
    project_type: Annotated[
        Literal["javascript", "react", "vue"] | None,
        typer.Option(
            "-t",
            "--type",
            help="JavaScript project type (auto-detected if not specified)",
        ),
    ] = None,
    interactive: Annotated[
        bool,
        typer.Option(
            "-I", "--interactive", help="Run in interactive mode with guided setup"
        ),
    ] = False,
    install_deps: Annotated[
        bool,
        typer.Option(
            "--install-deps", help="Install dependencies, devDependencies included"
        ),
    ] = False,
    setup_git_hooks: Annotated[
        bool, typer.Option("--setup-git-hooks", help="Initialize the Git repository")
    ] = False,
    setup_vscode: Annotated[
        bool,
        typer.Option(
            "--setup-vscode",
            help="Write the VS Code settings and recommended extensions",
        ),
    ] = False,
    plain: PlainOption = False,
    verbose: Annotated[
        bool,
        typer.Option("-v", "--verbose", help="Enable verbose output (DEBUG level)"),
    ] = False,
) -> None:
    """Configure existing JavaScript project with development environment.

    Every step is opt-in: pass the flags of the steps to run. Without any,
    the project is only checked and nothing is written.
    """
    from ezplog import LogLevel

    from ...interfaces import ProjectManagerInterface
    from ...ui.common import ezprinter, set_log_level

    # Configure verbose mode if requested
    if verbose:
        set_log_level(LogLevel.DEBUG.label)

    # Initialize project manager
    project_manager = ProjectManagerInterface()

    try:
        # Auto-detect type if not specified
        if project_type is None:
            detection_result = project_manager.detect_project_type(project_path)
            detected_type = detection_result.project_type
            confidence = detection_result.confidence
            if detected_type in ["javascript", "react", "vue"]:
                project_type = detected_type
                ezprinter.info(
                    f"Auto-detected project type: {project_type} (confidence: {confidence}%)"
                )
            else:
                ezprinter.error("Could not auto-detect JavaScript project type")
                ezprinter.info("Please specify --type (javascript, react, vue)")
                sys.exit(1)

        if project_type is None:
            ezprinter.error("Project type is required for setup")
            sys.exit(1)
        project_type_value = cast(str, project_type)

        # Interactive mode
        if interactive:
            success = _run_interactive_setup(
                project_manager, project_type_value, project_path, plain=plain
            )
            if not success:
                sys.exit(1)
            return

        # Non-interactive mode
        options = {
            "install_deps": install_deps,
            "setup_git_hooks": setup_git_hooks,
            "setup_vscode": setup_vscode,
        }
        success = _run_direct_setup(
            project_manager, project_type_value, project_path, options, plain=plain
        )
        if not success:
            sys.exit(1)
        return

    except Exception as e:
        ezprinter.error(f"Error configuring JavaScript project: {e}")
        sys.exit(1)


# ///////////////////////////////////////////////////////////////
# HELPER FUNCTIONS - INTERACTIVE MODES
# ///////////////////////////////////////////////////////////////


def _run_interactive_setup(
    project_manager: ProjectManagerInterface,
    project_type: str,
    project_path: Path,
    *,
    plain: bool = False,
) -> bool:
    """Run interactive project setup."""
    from ...ui.common import ezprinter
    from ...ui.project import ProjectWizard

    # Get setup configuration
    config = ProjectWizard.run_interactive_setup_for_existing_project(
        project_type, project_path
    )
    if not config:
        ezprinter.error("Project setup cancelled")
        return False

    # Configure project
    options = config.get("options", {})
    if not isinstance(options, dict):
        ezprinter.error("Invalid options returned by wizard")
        return False

    return _setup_and_report(
        project_manager, project_type, project_path, options, plain=plain
    )


# ///////////////////////////////////////////////////////////////
# HELPER FUNCTIONS - DIRECT MODES
# ///////////////////////////////////////////////////////////////


def _run_direct_setup(
    project_manager: ProjectManagerInterface,
    project_type: str,
    project_path: Path,
    options: dict[str, Any] | None = None,
    *,
    plain: bool = False,
) -> bool:
    """Run direct project setup."""
    return _setup_and_report(
        project_manager, project_type, project_path, options or {}, plain=plain
    )


def _setup_and_report(
    project_manager: ProjectManagerInterface,
    project_type: str,
    project_path: Path,
    options: dict[str, Any],
    *,
    plain: bool = False,
) -> bool:
    """Run the requested setup steps, or point to their flags when none is.

    The steps are drawn inline while they run (plain lines with ``plain``,
    in a pipe or in CI), then one line says how the setup ended.
    """
    from ...services.project.setup_profile_resolver import resolve_setup_profile
    from ...ui.common import ezconsole, ezprinter
    from ...ui.common.inline_progress import open_progress
    from ...ui.project import print_setup_steps_hint

    def _coerce_bool(value: object) -> bool:
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y", "on"}
        return bool(value)

    steps = {
        name: _coerce_bool(options.get(name, False))
        for name in ("virtual_env", "install_deps", "setup_git_hooks", "setup_vscode")
    }

    if not any(steps.values()):
        # With no step, setup_project only checks the project: nothing is written.
        result = project_manager.setup_project(
            project_type=project_type, project_path=project_path, **steps
        )
    else:
        progress = open_progress(
            f"Setup {project_type} project",
            str(project_path.resolve()),
            plain=plain,
            console=ezconsole,
        )
        with progress:
            result = project_manager.setup_project(
                project_type=project_type,
                project_path=project_path,
                progress=progress,
                **steps,
            )
        if result.success:
            message = f"{project_type} project set up"
            if result.warnings:
                message = f"{project_type} project set up with problems"
            progress.done(message)
            for warning in result.warnings or []:
                ezprinter.warning(warning)

    if not result.success:
        ezprinter.error(f"Failed to configure {project_type} project: {result.error}")
        return False
    if not any(steps.values()):
        profile = resolve_setup_profile(project_type)
        language = profile.language if profile else "javascript"
        print_setup_steps_hint(language, project_path)
    return True
