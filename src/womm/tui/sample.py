#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SAMPLE - A fixed backend for tests and design captures
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""A backend that answers the same on every machine."""

from __future__ import annotations

import time

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from pathlib import Path

from ..shared.progress import LogStream, ProgressSink

# Local imports
from ..shared.results.dependency_results import DependencyCheckResult, DependencyProbe
from ..shared.results.doctor_results import DoctorResult
from ..shared.results.project_results import (
    ProjectCreationResult,
    ProjectDetectionResult,
    ProjectSetupResult,
)
from ..shared.results.system_results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)
from .backend import CREATION_STEPS, Backend, CreateRequest, SetupRequest
from .sample_machine import SampleMachine
from .sample_templates import SampleTemplates
from .system_backend import SystemActions

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def sample_doctor() -> DoctorResult:
    """A Windows workstation where `womm` is not on PATH yet."""
    return DoctorResult(
        success=True,
        message="Runtime diagnostic completed successfully",
        version="5.11.0",
        executable=r"C:\Users\dev\.local\bin\womm.exe",
        data_dir=r"C:\Users\dev\.womm",
        data_dir_writable=True,
        path_command=None,
        context_menu_status="4 entries (directory: 2, background: 2)",
    )


def sample_dependencies(detect_versions: bool) -> DependencyCheckResult:
    """Every tool found but pnpm."""

    def probe(name: str, path: str | None, version: str) -> DependencyProbe:
        return DependencyProbe(
            name=name,
            available=path is not None,
            path=path,
            version=version if detect_versions and path else None,
        )

    return DependencyCheckResult(
        success=True,
        message="Dependency check completed",
        runtime=[
            probe("python", r"C:\Python313\python.exe", "3.13.11"),
            probe("node", r"C:\Program Files\nodejs\node.exe", "24.11.1"),
            probe("git", r"C:\Program Files\Git\cmd\git.exe", "2.52.0"),
        ],
        package_managers=[
            probe("uv", r"C:\Users\dev\.local\bin\uv.exe", "0.11.32"),
            probe("pip", r"C:\Python313\Scripts\pip.exe", "25.3"),
            probe("npm", r"C:\Program Files\nodejs\npm.cmd", "11.6.2"),
            probe("pnpm", None, ""),
        ],
    )


def sample_detection(path: Path) -> ProjectDetectionResult:
    """A Python project wherever it looks."""
    del path
    return ProjectDetectionResult(
        success=True,
        message="Project detected",
        project_type="python",
        confidence=100.0,
        detected_files=["pyproject.toml", "uv.lock", ".venv", ".womm-template.json"],
    )


def sample_setup_plan(request: SetupRequest) -> list[tuple[str, str]]:
    """A deterministic plan that never reads or writes a destination."""
    steps = [("check", "Check runtime")]
    for key, label, enabled in (
        ("venv", "Virtual environment", request.virtual_env),
        ("deps", "Dependencies", request.install_deps),
        ("git", "Git repository", request.setup_git_hooks),
        ("vscode", "VS Code settings", request.setup_vscode),
    ):
        if enabled:
            steps.append((key, label))
    return steps


class SampleSystem(SystemActions):
    """Fixed machine report and no-op refresh for tests and captures."""

    def supports_refresh(self) -> bool:
        return True

    def detect(self) -> SystemDetectionResult:
        return SystemDetectionResult(
            True,
            system_data={
                "system_info": {
                    "platform": "Windows",
                    "platform_release": "11",
                    "architecture": "AMD64",
                    "python_version": "3.13.11",
                    "shell": "PowerShell",
                    "terminal": "Windows Terminal",
                },
                "package_managers": {
                    "winget": {"available": True, "version": "1.12"},
                    "scoop": {"available": False},
                },
                "dev_environments": {
                    "vscode": {"available": True, "name": "VS Code", "version": "1.108"}
                },
                "recommendations": {
                    "environment": "Open a new terminal after persistent PATH changes"
                },
            },
        )

    def refresh(self) -> tuple[EnvironmentRefreshResult, bool]:
        return EnvironmentRefreshResult(
            True,
            message="WOMM process PATH refreshed (sample)",
            platform="windows",
            refresh_method="registry",
            path_refreshed=True,
        ), True


def sample_backend(demo_speed: float = 0.0) -> Backend:
    """The fixed backend; demo steps are instant unless ``demo_speed`` > 0."""

    def setup(request: SetupRequest, progress: ProgressSink) -> ProjectSetupResult:
        steps = sample_setup_plan(request)
        progress.plan(steps)
        for key, _ in steps:
            progress.start(key)
            logs: dict[str, list[tuple[str, LogStream]]] = {
                "check": [
                    ("$ python --version", "command"),
                    ("Python 3.13.11", "stdout"),
                ],
                "venv": [("$ uv venv .venv", "command"), ("Created .venv", "stderr")],
                "deps": [
                    ("$ uv sync --group dev", "command"),
                    ("Installed 42 packages", "stderr"),
                ],
                "git": [
                    ("$ git init", "command"),
                    ("Initialized Git repository", "stdout"),
                ],
            }
            for line, stream in logs.get(key, []):
                progress.log(key, line, stream)
            time.sleep(demo_speed)
            progress.finish(key)
        return ProjectSetupResult(success=True)

    def create(request: CreateRequest, progress: ProgressSink) -> ProjectCreationResult:
        progress.plan(CREATION_STEPS)
        for key, _ in CREATION_STEPS:
            progress.start(key)
            time.sleep(demo_speed)
            progress.finish(key)
        return ProjectCreationResult(
            success=True,
            project_path=request.destination,
            project_type=f"official/{request.template}",
        )

    return Backend(
        version="5.11.0",
        diagnose=sample_doctor,
        check_dependencies=sample_dependencies,
        detect_project=sample_detection,
        validate_creation=lambda _request: None,
        create_project=create,
        plan_setup=sample_setup_plan,
        setup_project=setup,
        path_actions=SampleMachine(),
        context_actions=SampleMachine(context=True),
        template_actions=SampleTemplates(),
        system_actions=SampleSystem(),
        cwd=Path(r"E:\dev\acme-api"),
    )


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "sample_backend",
    "sample_dependencies",
    "sample_detection",
    "sample_doctor",
]
