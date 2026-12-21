#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST CREATE SETUP MATRIX - Every official profile through `create --setup`
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""
Run every official profile through ``womm create --setup``, natively.

``test_official_template_tooling`` installs the generated profiles directly
with uv or npm. That proves the templates work, not that WOMM's own setup
orchestrates them. Here the real CLI renders and prepares each profile in a
subprocess; the project's toolchain then runs from the environment that
setup produced, without installing anything else.

These tests are ``e2e``: they run in the full native CI on Linux and
Windows, never in the fast suite.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

# Third-party imports
import pytest

# ///////////////////////////////////////////////////////////////
# PROFILES
# ///////////////////////////////////////////////////////////////

# 12 uv profiles, plus pip once: setup takes another installation path there.
PYTHON_PROFILES = [
    pytest.param(
        framework, tooling, checker, True, id=f"{framework}-{checker}-{tooling}"
    )
    for framework in ("none", "django")
    for checker in ("ty", "mypy", "pyright")
    for tooling in ("ruff", "black-isort")
] + [pytest.param("none", "ruff", "ty", False, id="pip-none-ty-ruff")]

# 10 JavaScript profiles: 5 framework/tooling pairs, with and without TS.
JAVASCRIPT_PROFILES = [
    pytest.param(
        framework, tooling, typescript, id=f"{typescript}-{framework}-{tooling}"
    )
    for framework, tooling in (
        ("none", "biome"),
        ("none", "eslint-prettier"),
        ("react", "biome"),
        ("react", "eslint-prettier"),
        ("vue", "eslint-prettier"),
    )
    for typescript in (False, True)
]

# ///////////////////////////////////////////////////////////////
# HELPERS
# ///////////////////////////////////////////////////////////////


def _environment(womm_home: Path) -> dict[str, str]:
    """Isolate the subprocess from WOMM's own venv and the user's data."""
    env = {key: value for key, value in os.environ.items() if key != "VIRTUAL_ENV"}
    env["WOMM_HOME"] = str(womm_home)
    env["PYTHONIOENCODING"] = "utf-8"
    env["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(50)
    return env


def _run(command: list[str], cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        check=False,
    )
    output = f"{command}:\n{result.stdout}\n{result.stderr}"
    assert result.returncode == 0, output
    return output


def _create_with_setup(
    tmp_path: Path, template: str, answers: dict[str, object]
) -> tuple[Path, dict[str, str]]:
    """Render and set up through the CLI; fail on any setup warning."""
    env = _environment(tmp_path / "womm-home")
    data = [f"--data={key}={value}" for key, value in answers.items()]
    output = _run(
        [
            sys.executable,
            "-m",
            "womm",
            "create",
            template,
            "acme",
            "--defaults",
            "--data=project_name=acme",
            *data,
            "--setup",
        ],
        tmp_path,
        env,
    )
    # Setup failures do not fail the creation; they surface as warnings.
    assert "Setup step failed" not in output, output
    assert "WARNING" not in output, output
    return tmp_path / "acme", env


def _venv_tool(project: Path, name: str) -> str:
    """Path of a console script installed in the project's own venv."""
    scripts = project / ".venv" / ("Scripts" if os.name == "nt" else "bin")
    tool = shutil.which(name, path=str(scripts))
    assert tool is not None, f"{name} is not installed in {scripts}"
    return tool


# ///////////////////////////////////////////////////////////////
# TESTS
# ///////////////////////////////////////////////////////////////


@pytest.mark.native_shard("python")
@pytest.mark.e2e
@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
@pytest.mark.parametrize(
    ("framework", "tooling", "type_checker", "use_uv"), PYTHON_PROFILES
)
def test_python_profile_is_ready_after_create_setup(
    tmp_path: Path, framework: str, tooling: str, type_checker: str, use_uv: bool
) -> None:
    project, env = _create_with_setup(
        tmp_path,
        "official/python",
        {
            "framework": framework,
            "tooling": tooling,
            "type_checker": type_checker,
            "use_uv": str(use_uv).lower(),
            "use_src_layout": str(tooling == "ruff").lower(),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        },
    )

    assert (project / ".git").is_dir()
    assert (project / ".git/hooks/pre-commit").is_file()
    assert (project / ".vscode/settings.json").is_file()
    assert (project / "uv.lock").is_file() is use_uv

    def tool(name: str, *args: str) -> None:
        _run([_venv_tool(project, name), *args], project, env)

    tool("ruff", "check", ".")
    if tooling == "ruff":
        tool("ruff", "format", "--check", ".")
    else:
        tool("isort", "--check-only", ".")
        tool("black", "--check", ".")
    tool(type_checker, *(["check", "."] if type_checker == "ty" else []))
    tool("pytest")
    if framework == "django":
        _run([_venv_tool(project, "python"), "manage.py", "check"], project, env)


@pytest.mark.native_shard("javascript-setup")
@pytest.mark.e2e
@pytest.mark.skipif(shutil.which("npm") is None, reason="npm is not installed")
@pytest.mark.parametrize(("framework", "tooling", "typescript"), JAVASCRIPT_PROFILES)
def test_javascript_profile_is_ready_after_create_setup(
    tmp_path: Path, framework: str, tooling: str, typescript: bool
) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    version = subprocess.check_output([node, "--version"], text=True).strip()
    if int(version.removeprefix("v").split(".")[0]) < 24:
        pytest.skip("The JavaScript template requires Node.js 24 or newer")

    project, env = _create_with_setup(
        tmp_path,
        "official/javascript",
        {
            "framework": framework,
            "tooling": tooling,
            "typescript": str(typescript).lower(),
            "with_knip": "true",
            "with_coverage": "true",
        },
    )

    assert (project / "node_modules").is_dir()
    assert (project / "package-lock.json").is_file()
    assert (project / ".git").is_dir()
    npm = shutil.which("npm")
    assert npm is not None
    for script in (
        "format:check",
        "lint",
        "check:unused",
        "type-check",
        "test:coverage",
        "build",
    ):
        if script != "type-check" or typescript:
            _run([npm, "run", script], project, env)
