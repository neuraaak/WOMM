"""Creation CLI progress over real renders and a simulated setup boundary."""

import pytest
from typer.testing import CliRunner

from womm.cli import womm
from womm.shared.progress import step_output
from womm.shared.results import ProjectSetupResult


@pytest.mark.parametrize("setup_failure", [False, True])
def test_create_inline_chains_setup_and_keeps_output(
    tmp_path, monkeypatch, setup_failure
):
    destination = tmp_path / "acme"

    def setup(_self, project_path, **kwargs):
        progress = kwargs["progress"]
        assert (project_path / "pyproject.toml").is_file()
        progress.plan([("dependencies", "Install dependencies")])
        progress.start("dependencies")
        with step_output(progress, "dependencies"):
            from womm.shared.progress import COMMAND_OUTPUT

            COMMAND_OUTPUT.get()("installer output [literal]", "stdout")
        progress.finish("dependencies", "failed" if setup_failure else "ok")
        return ProjectSetupResult(
            success=not setup_failure,
            project_path=project_path,
            error="installer failed" if setup_failure else None,
        )

    monkeypatch.setattr(
        "womm.interfaces.project.setup_interface.ProjectSetupInterface.setup_project",
        setup,
    )
    result = CliRunner().invoke(
        womm,
        [
            "create",
            "official/python",
            str(destination),
            "--defaults",
            "--plain",
            "--setup",
            "--data",
            "project_name=acme",
            "--data",
            "package_name=acme",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Check destination" in result.output
    assert "Render with Copier" in result.output
    assert result.output.index("Create project") < result.output.index("Setup project")
    assert "[Install dependencies] installer output [literal]" in result.output
    assert "\x1b" not in result.output
    assert (destination / "pyproject.toml").is_file()
    if setup_failure:
        assert "Setup step failed: installer failed" in result.output
        assert "[warning]" in result.output


def test_create_inline_refuses_occupied_destination_and_never_runs_setup(
    tmp_path, monkeypatch
):
    keep = tmp_path / "keep.txt"
    keep.write_text("original")

    def unexpected(*_args, **_kwargs):
        pytest.fail("Setup must not run after failed creation")

    monkeypatch.setattr(
        "womm.interfaces.project.setup_interface.ProjectSetupInterface.setup_project",
        unexpected,
    )
    result = CliRunner().invoke(
        womm,
        [
            "create",
            "official/python",
            str(tmp_path),
            "--defaults",
            "--plain",
            "--setup",
        ],
    )
    assert result.exit_code == 1
    assert "failed" in result.output
    assert "Setup project" not in result.output
    assert keep.read_text() == "original"


def test_pretend_never_starts_setup(tmp_path, monkeypatch):
    destination = tmp_path / "pretend"

    def unexpected(*_args, **_kwargs):
        pytest.fail("Pretend must not run setup")

    monkeypatch.setattr(
        "womm.interfaces.project.setup_interface.ProjectSetupInterface.setup_project",
        unexpected,
    )
    result = CliRunner().invoke(
        womm,
        [
            "create",
            "official/python",
            str(destination),
            "--defaults",
            "--plain",
            "--pretend",
            "--setup",
            "--data",
            "project_name=pretend",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Simulated" in result.output
    assert "Setup project" not in result.output
    assert not destination.exists()


def test_live_phases_keep_both_plans(monkeypatch):
    from io import StringIO

    from rich.console import Console

    from womm.ui.common.inline_progress import SequentialProgress

    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    output = StringIO()
    console = Console(file=output, force_terminal=True, width=100)
    with SequentialProgress("acme", console=console) as progress:
        progress.plan([("render", "Render with Copier")])
        progress.start("render")
        progress.finish("render")
        progress.plan([("install", "Install dependencies")])
        progress.start("install")
        progress.log("install", "tool output")
        progress.finish("install")
    text = output.getvalue()
    assert "Create project" in text
    assert "Setup project" in text
    assert "Render with Copier" in text
    assert "Install dependencies" in text
    assert "tool output" in text
    assert console._live_stack == []
