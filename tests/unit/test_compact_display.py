#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST COMPACT DISPLAY - womm doctor and womm deps, inline
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""Tests for the compact renderers of doctor and deps."""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import io

# Third-party imports
from rich.console import Console

# Local imports
from womm.shared.results import (
    DependencyCheckResult,
    DependencyInventoryResult,
    DependencyStatusResult,
    DoctorResult,
)
from womm.shared.results.dependency_results import (
    DependencyInventoryEntry,
    DependencyProbe,
)
from womm.ui.system.compact_display import (
    print_deps_check,
    print_deps_inventory,
    print_deps_status,
    print_doctor,
)

# ///////////////////////////////////////////////////////////////
# HELPERS
# ///////////////////////////////////////////////////////////////


def _console() -> tuple[Console, io.StringIO]:
    buffer = io.StringIO()
    return Console(file=buffer, width=120, color_system=None), buffer


def _plain_lines(buffer: io.StringIO) -> list[str]:
    return buffer.getvalue().splitlines()


DOCTOR = DoctorResult(
    success=True,
    version="6.0.0",
    executable="/usr/bin/womm",
    data_dir="/home/dev/.womm",
    data_dir_writable=True,
    path_command=None,
    context_menu_status="4 entries (directory: 2, background: 2)",
)

CHECK = DependencyCheckResult(
    success=True,
    runtime=[
        DependencyProbe(name="python", available=True, version="3.13.1", path="/py"),
        DependencyProbe(name="node", available=False),
    ],
    package_managers=[
        DependencyProbe(name="uv", available=True, version="0.11"),
        DependencyProbe(name="yarn", available=False),
    ],
)

# ///////////////////////////////////////////////////////////////
# TESTS
# ///////////////////////////////////////////////////////////////


def test_doctor_prints_one_line_per_check_and_a_footer() -> None:
    console, buffer = _console()

    print_doctor(DOCTOR, console=console, plain=False, elapsed=0.2)

    output = buffer.getvalue()
    assert "✔  WOMM" in output and "6.0.0" in output
    assert "▲  On PATH" in output and "womm path add fixes it" in output
    assert "/home/dev/.womm · writable" in output
    assert output.rstrip().endswith("4 ok, 1 to check · 0.2s")
    assert "╭" not in output  # no panel any more


def test_doctor_plain_lines_use_words_instead_of_marks() -> None:
    console, buffer = _console()

    print_doctor(DOCTOR, console=console, plain=True, elapsed=0.2)

    lines = _plain_lines(buffer)
    assert lines[0].split() == ["ok", "WOMM", "6.0.0"]
    assert lines[3].startswith("warning  On PATH")
    assert lines[-1] == "4 ok, 1 to check · 0.2s"
    assert "✔" not in buffer.getvalue()


def test_doctor_failure_is_one_failed_line() -> None:
    console, buffer = _console()

    print_doctor(
        DoctorResult(success=False, message="boom", error="detail"),
        console=console,
        plain=True,
        elapsed=0.0,
    )

    assert _plain_lines(buffer) == ["failed  boom", "detail"]


def test_deps_check_fails_missing_runtimes_and_flags_missing_managers() -> None:
    console, buffer = _console()

    print_deps_check(CHECK, console=console, plain=True, elapsed=0.3, verbose=True)

    lines = _plain_lines(buffer)
    assert lines[0].split() == ["ok", "python", "3.13.1", "runtime", "/py"]
    assert lines[1].split()[:4] == ["failed", "node", "not", "found"]
    assert lines[3].split()[:2] == ["warning", "yarn"]
    assert lines[4] == "2 ok, 1 to check, 1 failed · 0.3s"
    assert lines[5].startswith("warning: Missing runtimes: node.")


def test_deps_check_hides_the_hint_when_every_runtime_is_there() -> None:
    console, buffer = _console()
    result = DependencyCheckResult(
        success=True,
        runtime=[DependencyProbe(name="python", available=True)],
        package_managers=[DependencyProbe(name="uv", available=True)],
    )

    print_deps_check(result, console=console, plain=False, elapsed=0.1)

    assert "Missing runtimes" not in buffer.getvalue()


def test_deps_status_shows_what_each_component_requires() -> None:
    console, buffer = _console()
    result = DependencyStatusResult(
        success=True,
        runtime=CHECK.runtime,
        package_managers=CHECK.package_managers,
    )

    print_deps_status(result, console=console, plain=True, elapsed=0.1)

    output = buffer.getvalue()
    assert "min 3.13+" in output
    assert "requires python" in output


def test_deps_inventory_lists_without_judging() -> None:
    console, buffer = _console()
    result = DependencyInventoryResult(
        success=True,
        runtime=[DependencyInventoryEntry(name="python", detail="3.13+")],
        package_managers=[
            DependencyInventoryEntry(name="uv", detail="requires python")
        ],
    )

    print_deps_inventory(result, console=console, plain=True)

    lines = _plain_lines(buffer)
    assert lines[0].split() == ["-", "python", "runtime", "3.13+"]
    assert lines[1].split() == ["-", "uv", "manager", "requires", "python"]
    assert lines[2] == "2 known · womm deps check probes them"


def test_deps_failure_is_one_failed_line() -> None:
    console, buffer = _console()

    print_deps_check(
        DependencyCheckResult(success=False, message="boom", error="detail"),
        console=console,
        plain=True,
        elapsed=0.0,
    )

    assert _plain_lines(buffer) == ["failed  boom", "detail"]
