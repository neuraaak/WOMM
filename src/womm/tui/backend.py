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
from ..interfaces import DepsInterface, DoctorInterface, ProjectDetectionInterface
from ..shared.results.dependency_results import DependencyCheckResult
from ..shared.results.doctor_results import DoctorResult
from ..shared.results.project_results import ProjectDetectionResult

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
class Backend:
    """The WOMM calls of the interface, replaceable as a whole."""

    version: str = __version__
    diagnose: Callable[[], DoctorResult] = _diagnose
    check_dependencies: Callable[[bool], DependencyCheckResult] = _check_dependencies
    template_questions: Callable[[str], dict[str, Any]] = load_template_questions
    detect_project: Callable[[Path], ProjectDetectionResult] = _detect_project
    cwd: Path = field(default_factory=Path.cwd)
    # Seconds the demo steps last; 0 in tests.
    demo_speed: float = 1.0


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["OFFICIAL_TEMPLATES_DIR", "Backend", "load_template_questions"]
