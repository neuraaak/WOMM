#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# COMPACT DISPLAY - womm doctor and womm deps, inline in the shell
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Compact renderers of the read-only system commands.

``womm doctor`` and ``womm deps check|status|list`` print one line per
finding with the WOMM marks, then a one-line footer: no banner, no panel.
The Textual interface reads the same rows (:func:`doctor_checks`), so the
shell and the interface agree on what is ok and what needs a look.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from dataclasses import dataclass

# Third-party imports
from rich.console import Console

# Local imports
from ...shared.configs.dependencies import (
    RuntimeConfig,
    RuntimePackageManagerConfig,
)
from ...shared.results import (
    DependencyCheckResult,
    DependencyInventoryResult,
    DependencyStatusResult,
    DoctorResult,
)
from ...shared.results.dependency_results import DependencyProbe
from ..common.check_lines import CheckLine, print_check_lines, summarize

# ///////////////////////////////////////////////////////////////
# DOCTOR
# ///////////////////////////////////////////////////////////////


@dataclass(frozen=True)
class Check:
    """One line of the diagnostic."""

    name: str
    state: str
    short: str
    detail: str


def doctor_checks(result: DoctorResult) -> list[Check]:
    """Turn a diagnostic into checks, ``ok`` or ``warning`` or ``failed``."""
    context = result.context_menu_status
    context_ok = not context.startswith("unavailable")
    writable = "writable" if result.data_dir_writable else "read-only"
    return [
        Check("WOMM", "ok", result.version, result.version),
        Check(
            "Executable",
            "ok" if result.executable else "failed",
            result.executable or "not found",
            result.executable or "not found",
        ),
        Check(
            "Data directory",
            "ok" if result.data_dir_writable else "failed",
            writable,
            f"{result.data_dir} · {writable}",
        ),
        Check(
            "On PATH",
            "ok" if result.path_command else "warning",
            "found" if result.path_command else "not found",
            result.path_command or "not found · womm path add fixes it",
        ),
        Check(
            "Context menu",
            "ok" if context_ok else "warning",
            context.split(" (")[0],
            context,
        ),
    ]


def print_doctor(
    result: DoctorResult, *, console: Console, plain: bool, elapsed: float
) -> None:
    """Print the diagnostic, one line per check."""
    if not result.success:
        _print_failed_result(result, "Runtime diagnostic failed", console, plain)
        return
    lines = [
        CheckLine(check.state, check.name, (check.detail,))
        for check in doctor_checks(result)
    ]
    print_check_lines(
        lines, console=console, plain=plain, footer=summarize(lines, elapsed)
    )


# ///////////////////////////////////////////////////////////////
# DEPS
# ///////////////////////////////////////////////////////////////


def _probe_lines(
    result: DependencyCheckResult | DependencyStatusResult,
    *,
    with_path: bool,
    with_details: bool,
) -> list[CheckLine]:
    """One line per runtime then per package manager.

    A missing runtime fails the check; a missing package manager only needs a
    look, since one per runtime is enough.
    """
    lines = []
    for kind, missing_state, entries in (
        ("runtime", "failed", result.runtime),
        ("manager", "warning", result.package_managers),
    ):
        for entry in entries:
            lines.append(
                CheckLine(
                    "ok" if entry.available else missing_state,
                    entry.name,
                    _probe_cells(entry, kind, with_path, with_details),
                )
            )
    return lines


def _probe_cells(
    entry: DependencyProbe, kind: str, with_path: bool, with_details: bool
) -> tuple[str, ...]:
    version = entry.version or "" if entry.available else "not found"
    cells = [version, kind]
    if with_details:
        if kind == "runtime":
            cells.append(f"min {RuntimeConfig.RUNTIMES.get(entry.name, 'any')}")
        else:
            requires = RuntimePackageManagerConfig.RUNTIME_PACKAGE_MANAGERS.get(
                entry.name, "n/a"
            )
            cells.append(f"requires {requires}")
    if with_path:
        cells.append(entry.path or "")
    return tuple(cells)


def _missing_runtimes_hint(result: DependencyCheckResult) -> str:
    missing = [entry.name for entry in result.runtime if not entry.available]
    if not missing:
        return ""
    return (
        f"Missing runtimes: {', '.join(missing)}. WOMM does not install them: "
        "install them with your usual tooling. Installed but not found? "
        "womm path list shows the PATH."
    )


def print_deps_check(
    result: DependencyCheckResult,
    *,
    console: Console,
    plain: bool,
    elapsed: float,
    verbose: bool = False,
) -> None:
    """Print the probe of every runtime and package manager."""
    if not result.success:
        _print_failed_result(result, "Dependency check failed", console, plain)
        return
    lines = _probe_lines(result, with_path=verbose, with_details=False)
    print_check_lines(
        lines,
        console=console,
        plain=plain,
        footer=summarize(lines, elapsed),
        hint=_missing_runtimes_hint(result),
    )


def print_deps_status(
    result: DependencyStatusResult,
    *,
    console: Console,
    plain: bool,
    elapsed: float,
    verbose: bool = False,
) -> None:
    """Print the status of every component, with its requirement."""
    if not result.success:
        _print_failed_result(
            result, "Failed to generate dependency status", console, plain
        )
        return
    lines = _probe_lines(result, with_path=verbose, with_details=True)
    print_check_lines(
        lines, console=console, plain=plain, footer=summarize(lines, elapsed)
    )


def print_deps_inventory(
    result: DependencyInventoryResult, *, console: Console, plain: bool
) -> None:
    """Print the static inventory: nothing is probed, so nothing is judged."""
    if not result.success:
        _print_failed_result(result, "Failed to list dependencies", console, plain)
        return
    lines = [
        CheckLine("info", entry.name, (kind, entry.detail))
        for kind, entries in (
            ("runtime", result.runtime),
            ("manager", result.package_managers),
        )
        for entry in entries
    ]
    print_check_lines(
        lines,
        console=console,
        plain=plain,
        footer=f"{len(lines)} known · womm deps check probes them",
    )


# ///////////////////////////////////////////////////////////////
# PRIVATE HELPERS
# ///////////////////////////////////////////////////////////////


def _print_failed_result(
    result: DoctorResult
    | DependencyCheckResult
    | DependencyStatusResult
    | DependencyInventoryResult,
    fallback: str,
    console: Console,
    plain: bool,
) -> None:
    print_check_lines(
        [CheckLine("failed", result.message or fallback)],
        console=console,
        plain=plain,
        footer=result.error or "",
    )


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = [
    "Check",
    "doctor_checks",
    "print_deps_check",
    "print_deps_inventory",
    "print_deps_status",
    "print_doctor",
]
