#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SAMPLE - A fixed backend for tests and design captures
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""A backend that answers the same on every machine."""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Local imports
from ..shared.results.dependency_results import DependencyCheckResult, DependencyProbe
from ..shared.results.doctor_results import DoctorResult
from .backend import Backend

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


def sample_backend(demo_speed: float = 0.0) -> Backend:
    """The fixed backend; demo steps are instant unless ``demo_speed`` > 0."""
    return Backend(
        version="5.11.0",
        diagnose=sample_doctor,
        check_dependencies=sample_dependencies,
        demo_speed=demo_speed,
    )


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["sample_backend", "sample_dependencies", "sample_doctor"]
