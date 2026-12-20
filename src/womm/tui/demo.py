#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# DEMO - Simulated operations of the prototype
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Simulated setup and create operations.

The prototype shows how a long operation reads in Textual without touching
a project: each step waits, logs the commands the real service would run,
then ends. Wiring the real ``SetupInterface`` means giving it a progress
callback that emits the same events (see design/tui/README.md).
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from dataclasses import dataclass, field

# Local imports
from .widgets.steps import StepState

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


@dataclass(frozen=True)
class DemoStep:
    """One simulated step: its row, its log lines and how it ends."""

    key: str
    label: str
    seconds: float
    log: tuple[str, ...] = ()
    outcome: StepState = StepState.DONE
    detail: str = ""


@dataclass(frozen=True)
class DemoPlan:
    """The steps of one simulated operation."""

    title: str
    steps: tuple[DemoStep, ...] = field(default_factory=tuple)

    @property
    def rows(self) -> list[tuple[str, str]]:
        """``(key, label)`` pairs for a StepList."""
        return [(step.key, step.label) for step in self.steps]


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def setup_plan(
    path: str,
    *,
    language: str,
    virtual_env: bool,
    install_deps: bool,
    git_hooks: bool,
    vscode: bool,
) -> DemoPlan:
    """Build the steps `womm setup <language>` would run on ``path``."""
    python = language == "python"
    steps = [
        DemoStep(
            "detect",
            "Detect project",
            0.6,
            (
                f"$ inspect {path}",
                f"{language} project, pyproject.toml found"
                if python
                else f"{language} project, package.json found",
            ),
            detail=f"{language} project",
        ),
        DemoStep(
            "venv",
            "Create virtual environment",
            1.2,
            (
                "$ uv venv .venv",
                "Using CPython 3.13.11",
                "Creating virtual environment at: .venv",
            ),
            StepState.DONE if virtual_env else StepState.SKIPPED,
            ".venv (CPython 3.13)" if virtual_env else "not requested",
        )
        if python
        else DemoStep(
            "runtime",
            "Check Node.js runtime",
            0.4,
            ("$ node --version", "v24.11.1"),
            detail="node 24.11.1",
        ),
        DemoStep(
            "deps",
            "Install dependencies",
            2.4,
            (
                "$ uv sync --all-groups",
                "Resolved 42 packages in 312ms",
                "Installed 42 packages in 1.8s",
            )
            if python
            else ("$ npm install", "added 187 packages in 4s"),
            StepState.DONE if install_deps else StepState.SKIPPED,
            "42 packages" if install_deps else "not requested",
        ),
        DemoStep(
            "hooks",
            "Install pre-commit hooks",
            1.0,
            (
                "$ git init",
                "$ .venv/bin/pre-commit install",
                "pre-commit installed at .git/hooks/pre-commit",
            ),
            StepState.DONE if git_hooks else StepState.SKIPPED,
            ".git/hooks/pre-commit" if git_hooks else "not requested",
        ),
        DemoStep(
            "vscode",
            "Write VS Code settings",
            0.5,
            (
                "write .vscode/settings.json",
                ".vscode/extensions.json exists: kept, review it",
            ),
            StepState.WARNING if vscode else StepState.SKIPPED,
            "extensions.json kept" if vscode else "not requested",
        ),
        DemoStep(
            "verify",
            "Verify environment",
            0.7,
            (
                "$ uv run ruff --version",
                "ruff 0.17.2",
                "$ uv run pytest --collect-only -q",
                "3 tests collected",
            ),
            detail="tools respond",
        ),
    ]
    return DemoPlan(f"Setup {language} project", tuple(steps))


def create_plan(template: str, destination: str) -> DemoPlan:
    """Build the steps `womm create <template> <destination>` would run."""
    return DemoPlan(
        f"Create {template} project",
        (
            DemoStep(
                "check",
                "Check destination",
                0.3,
                (f"{destination} is empty",),
                detail=destination,
            ),
            DemoStep(
                "render",
                "Render template",
                1.5,
                (
                    f"copier copy official/{template} {destination}",
                    "create pyproject.toml",
                    "create src/",
                    "create tests/",
                    "create README.md",
                ),
                detail="23 files",
            ),
            DemoStep(
                "answers",
                "Save template answers",
                0.3,
                ("write .copier-answers.yml",),
                detail=".copier-answers.yml",
            ),
            DemoStep(
                "git",
                "Initialise Git repository",
                0.5,
                ("$ git init", "$ git add -A"),
                detail="main",
            ),
        ),
    )


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["DemoPlan", "DemoStep", "create_plan", "setup_plan"]
