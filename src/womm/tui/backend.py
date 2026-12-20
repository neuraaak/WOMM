#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# BACKEND - What the interface reads from WOMM
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The calls the Textual interface makes into WOMM.

The views never call an interface directly: they receive a ``Backend``.
The default one calls the real interfaces; tests and the design captures
pass a fixed one, so their output does not depend on the machine.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Local imports
# Imported here, not in the workers: two threads importing the interfaces
# package for the first time at once deadlock on its circular imports.
from .._version import __version__
from ..interfaces import (
    DepsInterface,
    DoctorInterface,
    ProjectDetectionInterface,
    ProjectSetupInterface,
)
from ..shared.models.machine import MachineActions
from ..shared.progress import ProgressSink
from ..shared.results.dependency_results import DependencyCheckResult
from ..shared.results.doctor_results import DoctorResult
from ..shared.results.project_results import ProjectDetectionResult, ProjectSetupResult
from .context_backend import ContextActions
from .path_backend import PathActions

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

OFFICIAL_TEMPLATES_DIR = (
    Path(__file__).resolve().parent.parent / "assets" / ("copier/official")
)

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _diagnose() -> DoctorResult:
    return DoctorInterface().diagnose()


def _check_dependencies(detect_versions: bool) -> DependencyCheckResult:
    return DepsInterface().check_all(detect_versions=detect_versions)


def _detect_project(path: Path) -> ProjectDetectionResult:
    return ProjectDetectionInterface().detect_project_type(path)


def load_template_questions(language: str) -> dict[str, Any]:
    """Read the questions of an official Copier template.

    Args:
        language: The official template, ``python`` or ``javascript``.

    Returns:
        dict[str, Any]: The ``copier.yml`` content, settings included.
    """
    import yaml

    path = OFFICIAL_TEMPLATES_DIR / language / "copier.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


@dataclass(frozen=True)
class SetupRequest:
    """The exact destination and options confirmed before a setup."""

    path: Path
    project_type: str
    virtual_env: bool = False
    install_deps: bool = False
    setup_git_hooks: bool = False
    setup_vscode: bool = False

    @property
    def options(self) -> dict[str, bool]:
        """Options accepted by the setup interface."""
        return {
            "virtual_env": self.virtual_env,
            "install_deps": self.install_deps,
            "setup_git_hooks": self.setup_git_hooks,
            "setup_vscode": self.setup_vscode,
        }


def _plan_setup(request: SetupRequest) -> list[tuple[str, str]]:
    return ProjectSetupInterface().plan_setup(
        request.path, request.project_type, **request.options
    )


def _setup_project(request: SetupRequest, progress: ProgressSink) -> ProjectSetupResult:
    return ProjectSetupInterface().setup_project(
        project_path=request.path,
        project_type=request.project_type,
        progress=progress,
        virtual_env=request.virtual_env,
        install_deps=request.install_deps,
        setup_git_hooks=request.setup_git_hooks,
        setup_vscode=request.setup_vscode,
    )


@dataclass(frozen=True)
class Backend:
    """The WOMM calls of the interface, replaceable as a whole."""

    version: str = __version__
    diagnose: Callable[[], DoctorResult] = _diagnose
    check_dependencies: Callable[[bool], DependencyCheckResult] = _check_dependencies
    template_questions: Callable[[str], dict[str, Any]] = load_template_questions
    detect_project: Callable[[Path], ProjectDetectionResult] = _detect_project
    plan_setup: Callable[[SetupRequest], list[tuple[str, str]]] = _plan_setup
    setup_project: Callable[[SetupRequest, ProgressSink], ProjectSetupResult] = (
        _setup_project
    )
    path_actions: MachineActions = field(default_factory=PathActions)
    context_actions: MachineActions = field(default_factory=ContextActions)
    cwd: Path = field(default_factory=Path.cwd)
    # Seconds the demo steps last; 0 in tests.
    demo_speed: float = 1.0


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "OFFICIAL_TEMPLATES_DIR",
    "Backend",
    "SetupRequest",
    "load_template_questions",
]
