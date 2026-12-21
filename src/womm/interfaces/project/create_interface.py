#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# PROJECT CREATION INTERFACE - Project Creation Interface
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Project creation interface for WOMM CLI.

Orchestrates Copier template resolution, rendering, and optional environment
setup. This interface never raises: service exceptions are converted into a
typed ``ProjectCreationResult``.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import logging
from collections.abc import Mapping
from pathlib import Path

# Local imports
from ...exceptions.project import ProjectServiceError
from ...services.project.copier_project_creation_service import (
    CopierProjectCreationService,
    ProjectCreationRequest,
)
from ...services.project.destination_guard import check_destination
from ...services.project.template_store_service import TemplateStoreService
from ...shared.progress import NULL_PROGRESS, ProgressSink
from ...shared.results import ProjectCreationResult

# ///////////////////////////////////////////////////////////////
# LOGGER SETUP
# ///////////////////////////////////////////////////////////////

logger = logging.getLogger(__name__)

CREATION_STEPS = (
    ("validate", "Check destination"),
    ("resolve", "Resolve template"),
    ("render", "Render with Copier"),
)

# ///////////////////////////////////////////////////////////////
# MAIN CLASS
# ///////////////////////////////////////////////////////////////


class ProjectCreateInterface:
    """Orchestrate template resolution, rendering and optional setup."""

    def __init__(self) -> None:
        """Initialize the project creation interface."""
        self._store = TemplateStoreService()
        self._creator = CopierProjectCreationService()

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS
    # ///////////////////////////////////////////////////////////////

    def create_project(
        self,
        template: str,
        destination: Path,
        *,
        answers: Mapping[str, object],
        force: bool = False,
        pretend: bool = False,
        defaults: bool = False,
        setup: bool = False,
        progress: ProgressSink | None = None,
    ) -> ProjectCreationResult:
        """Create a project from a catalog template.

        Args:
            template: Qualified or short template identifier; ``ID@vN``
                renders a kept version of a user template.
            destination: Directory to render into.
            answers: Pre-filled Copier answers, values as raw strings.
            force: Allow a non-empty destination.
            pretend: Simulate without writing.
            defaults: Use template defaults instead of prompting.
            setup: Run the setup vertical after a successful render.
            progress: Optional sink for creation and the subsequent setup plan.

        Returns:
            ProjectCreationResult: Typed outcome, never raises.
        """
        progress = progress or NULL_PROGRESS
        progress.plan(CREATION_STEPS)
        current_step = "validate"
        try:
            progress.start(current_step)
            if not pretend:
                check_destination(destination, force=force)
            progress.finish(current_step)
            current_step = "resolve"
            progress.start(current_step)
            entry = self._store.resolve_version(template)
            progress.log(current_step, f"Template: {entry.qualified_id}")
            progress.finish(current_step, detail=entry.qualified_id)
            current_step = "render"
            progress.start(current_step)
            progress.log(current_step, f"Destination: {destination}")
            warnings = self._creator.create(
                ProjectCreationRequest(
                    template_source=entry.source,
                    destination=destination,
                    answers=dict(answers),
                    force=force,
                    pretend=pretend,
                    defaults=defaults,
                )
            )
            progress.finish(
                current_step,
                "warning" if warnings else "ok",
                "Simulated" if pretend else "Project files rendered",
            )
        except (ProjectServiceError, OSError, ValueError) as exc:
            progress.finish(current_step, "failed", str(exc))
            return ProjectCreationResult(
                success=False,
                error=str(exc),
                project_path=destination,
                project_name=destination.name,
            )

        if setup and not pretend:
            warnings += self._run_setup(
                destination, entry.qualified_id, answers, progress=progress
            )

        return ProjectCreationResult(
            success=True,
            message=f"Project created from {entry.qualified_id}"
            + (f"@v{entry.store_version}" if "@" in template else ""),
            project_path=destination,
            project_name=destination.name,
            project_type=entry.qualified_id,
            warnings=warnings or None,
        )

    # ///////////////////////////////////////////////////////////////
    # PRIVATE METHODS
    # ///////////////////////////////////////////////////////////////

    def _run_setup(
        self,
        destination: Path,
        project_type: str,
        template_answers: Mapping[str, object],
        *,
        progress: ProgressSink | None = None,
    ) -> list[str]:
        """Delegate environment setup to the setup vertical.

        Setup failures never fail the creation: the project is rendered, and
        the user is told what could not be prepared.

        Args:
            destination: Path to the rendered project.
            project_type: Qualified template id, used to select the setup
                path (e.g. "official/python").
            template_answers: Answers used to render the project.
            progress: Optional sink for setup steps and command output.

        Returns:
            list[str]: Warnings to surface, empty when setup succeeded.
        """
        from ...interfaces.project.setup_interface import ProjectSetupInterface

        result = ProjectSetupInterface().setup_project(
            destination,
            project_type=project_type,
            template_answers=template_answers,
            virtual_env=True,
            install_deps=True,
            setup_git_hooks=True,
            setup_vscode=True,
            progress=progress,
        )
        if result and result.success:
            return list(result.warnings or [])
        return [
            *(result.warnings or []),
            f"Setup step failed: {result.error or 'unknown error'}",
        ]


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["ProjectCreateInterface"]
