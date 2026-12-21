"""User-facing guidance of `womm setup`: opt-in steps and visible flags."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.core import TyperCommand, TyperGroup, TyperOption
from typer.main import get_command
from typer.testing import CliRunner

from womm.cli import womm
from womm.commands.project.setup import setup_group
from womm.shared.results import ProjectCreationResult
from womm.ui.project.create import create_completion_summaries
from womm.ui.project.setup import setup_completion_summaries
from womm.ui.project.setup.setup_completion_summaries import SETUP_STEP_FLAGS

# Options that select no setup step.
NON_STEP_OPTIONS = {
    "project_path",
    "interactive",
    "verbose",
    "help",
    "project_type",
    "plain",
}


def _python_project(path: Path) -> Path:
    (path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0"\n', encoding="utf-8"
    )
    return path


@pytest.fixture
def printed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Capture what the setup summaries print, whatever console they bind."""
    lines: list[str] = []

    def record(*renderables: object, **_kwargs: object) -> None:
        for renderable in renderables:
            lines.append(str(getattr(renderable, "renderable", renderable)))

    monkeypatch.setattr(setup_completion_summaries.ezconsole, "print", record)
    return lines


@pytest.mark.parametrize(
    ("language", "command"),
    [("python", "python"), ("javascript", "javascript")],
)
def test_the_hint_lists_exactly_the_step_flags_of_the_command(
    language: str, command: str
) -> None:
    flags = [
        next(opt for opt in param.opts if opt.startswith("--"))
        for param in get_command(setup_group).commands[command].params
        if isinstance(param, TyperOption) and param.name not in NON_STEP_OPTIONS
    ]

    assert flags == [flag for flag, _description in SETUP_STEP_FLAGS[language]]


@pytest.mark.parametrize("subcommand", ["python", "detect"])
def test_setup_without_flags_writes_nothing_and_shows_the_flags(
    tmp_path: Path, printed: list[str], subcommand: str
) -> None:
    project = _python_project(tmp_path)

    result = CliRunner().invoke(womm, ["setup", subcommand, "-p", str(project)])

    assert result.exit_code == 0, result.output
    assert sorted(path.name for path in project.iterdir()) == ["pyproject.toml"]
    hint = "\n".join(printed)
    assert "nothing was changed" in hint
    for flag, _description in SETUP_STEP_FLAGS["python"]:
        assert flag in hint


def test_setup_vscode_flag_writes_the_vscode_configuration(tmp_path: Path) -> None:
    project = _python_project(tmp_path)

    result = CliRunner().invoke(
        womm, ["setup", "python", "-p", str(project), "--setup-vscode"]
    )

    assert result.exit_code == 0, result.output
    assert (project / ".vscode" / "settings.json").is_file()
    # Outside a terminal, every step is one plain line.
    assert re.search(r"\[2/2\] VS Code settings \.+ ok", result.output)
    assert "ok: python project set up" in result.output


def test_setup_plain_lines_report_a_failed_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from womm.services import PythonEnvironmentService

    project = _python_project(tmp_path)
    monkeypatch.setattr(
        PythonEnvironmentService,
        "setup_git_repository",
        lambda _self, _path: SimpleNamespace(success=False),
    )

    result = CliRunner().invoke(
        womm, ["setup", "python", "-p", str(project), "--setup-git-hooks", "--plain"]
    )

    assert result.exit_code == 0, result.output
    assert re.search(r"\[2/2\] Git repository \.+ failed  setup failed", result.output)
    assert "failed: python project set up with problems" in result.output


def test_every_command_accepts_short_help() -> None:
    def walk(command: TyperCommand, path: list[str]):
        yield path
        if isinstance(command, TyperGroup):
            for name, sub in command.commands.items():
                yield from walk(sub, [*path, name])

    for path in walk(get_command(womm), []):
        result = CliRunner().invoke(womm, [*path, "-h"])
        assert result.exit_code == 0, f"womm {' '.join(path)} -h: {result.output}"
        assert not re.search("[\U0001f000-\U0001faff\ufe0f]", result.output)


@pytest.mark.parametrize("suggest_setup", [True, False])
def test_create_points_to_setup_only_when_it_did_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suggest_setup: bool
) -> None:
    infos: list[str] = []
    monkeypatch.setattr(
        create_completion_summaries.ezprinter,
        "info",
        lambda message: infos.append(message),
    )
    monkeypatch.setattr(
        create_completion_summaries.ezprinter, "success", lambda _message: None
    )

    create_completion_summaries.render_project_creation_result(
        ProjectCreationResult(success=True, project_path=tmp_path),
        suggest_setup=suggest_setup,
    )

    assert any("womm setup detect" in info for info in infos) is suggest_setup


@pytest.mark.parametrize("write_vscode", [True, False])
def test_interactive_setup_vscode_question_controls_written_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    write_vscode: bool,
) -> None:
    from womm.ui.project import project_wizard

    project = _python_project(tmp_path)
    snapshots = []

    def collect(_title, fields, **_kwargs):
        snapshots.append(fields)
        return {
            "virtual_env": False,
            "install_deps": False,
            "setup_git_hooks": False,
            "setup_vscode": write_vscode,
        }

    monkeypatch.setattr(project_wizard, "run_form", collect)
    result = CliRunner().invoke(womm, ["setup", "python", "-I", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert [field.key for field in snapshots[0]] == [
        "virtual_env",
        "install_deps",
        "setup_git_hooks",
        "setup_vscode",
    ]
    assert all(field.kind == "bool" for field in snapshots[0])
    assert (project / ".vscode").exists() is write_vscode
    if write_vscode:
        assert (project / ".vscode/settings.json").is_file()
        assert (project / ".vscode/extensions.json").is_file()
    else:
        assert sorted(path.name for path in project.iterdir()) == ["pyproject.toml"]


def test_cancelled_interactive_setup_writes_nothing(tmp_path, monkeypatch):
    from womm.ui.project import project_wizard

    project = _python_project(tmp_path)
    monkeypatch.setattr(project_wizard, "run_form", lambda *_args, **_kwargs: None)
    result = CliRunner().invoke(womm, ["setup", "python", "-I", "--path", str(project)])
    assert result.exit_code == 1
    assert sorted(path.name for path in project.iterdir()) == ["pyproject.toml"]
