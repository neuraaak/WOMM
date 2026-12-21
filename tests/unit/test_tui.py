#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST TUI - Textual prototype
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""Headless tests of the Textual prototype, on the sample backend."""

from __future__ import annotations

# Standard library imports
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import replace
from threading import Event

import pytest

# Third-party imports
from textual.pilot import Pilot
from textual.widgets import Checkbox, DataTable, Input, Label

# Local imports
from womm import tui
from womm.shared.progress import ProgressSink
from womm.shared.results.project_results import ProjectSetupResult
from womm.tui.app import DESTINATIONS, WommApp
from womm.tui.backend import Backend, SetupRequest, load_template_questions
from womm.tui.sample import sample_backend
from womm.tui.views.setup import SetupView
from womm.tui.widgets.confirm import ConfirmScreen
from womm.tui.widgets.operation import OperationPanel
from womm.tui.widgets.steps import StepList, StepState
from womm.tui.widgets.template_form import TemplateForm, visible_questions

SIZE = (120, 36)


def run_app(
    scenario: Callable[[WommApp, Pilot[None]], Awaitable[None]],
    backend: Backend | None = None,
) -> None:
    """Run ``scenario`` against the app on the sample backend."""

    async def main() -> None:
        app = WommApp(backend or sample_backend())
        async with app.run_test(size=SIZE) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
            await scenario(app, pilot)

    asyncio.run(main())


async def settle(app: WommApp, pilot: Pilot[None]) -> None:
    # Input events and worker callbacks can themselves start a new worker.
    # Drain both queues, rather than waiting only for the initial snapshot.
    await pilot.pause()
    for _ in range(10):
        await app.workers.wait_for_complete()
        await pilot.pause()
        if not len(app.workers):
            return
    raise AssertionError("TUI workers did not settle")


# ///////////////////////////////////////////////////////////////
# ENTRY POINT
# ///////////////////////////////////////////////////////////////


def test_womm_alone_opens_the_interface_only_at_a_terminal(monkeypatch) -> None:
    from womm import cli

    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv(cli.NO_INTERFACE_ENV, raising=False)
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    assert cli._interface_enabled()

    monkeypatch.setenv(cli.NO_INTERFACE_ENV, "1")
    assert not cli._interface_enabled()

    monkeypatch.delenv(cli.NO_INTERFACE_ENV)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: False, raising=False)
    assert not cli._interface_enabled()


def test_womm_alone_runs_the_interface(monkeypatch) -> None:
    from typer.testing import CliRunner

    from womm import cli

    started: list[bool] = []
    monkeypatch.setattr(cli, "_interface_enabled", lambda: True)
    monkeypatch.setattr(tui, "main", lambda: started.append(True))

    result = CliRunner().invoke(cli.womm, [])

    assert result.exit_code == 0
    assert started == [True]


# ///////////////////////////////////////////////////////////////
# TEMPLATE FORM
# ///////////////////////////////////////////////////////////////


def test_visible_questions_leave_hidden_and_yaml_questions_to_copier() -> None:
    questions = visible_questions(load_template_questions("python"))

    assert "template_version" not in questions
    assert "tool_versions" not in questions
    assert not any(key.startswith("_") for key in questions)
    assert {"project_name", "with_tests", "with_coverage"} <= questions.keys()


# ///////////////////////////////////////////////////////////////
# VIEWS
# ///////////////////////////////////////////////////////////////


def test_every_destination_has_a_view_and_a_palette_command() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        titles = {command.title for command in app.get_system_commands(app.screen)}
        for destination in DESTINATIONS:
            app.show(destination.id)
            await pilot.pause()
            assert app.current_view.id == destination.id
            assert any(title.endswith(destination.label) for title in titles)

    run_app(scenario)


def test_number_keys_open_the_sidebar_entries() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        await pilot.press("5")
        await pilot.pause()
        assert app.current_view.id == "doctor"
        assert str(app.query_one("#crumb", Label).render()) == "System › Doctor"
        assert str(app.query_one("#alerts", Label).render()) == "▲ 1"

    run_app(scenario)


def test_doctor_and_deps_render_the_interface_results() -> None:
    async def scenario(app: WommApp, _pilot: Pilot[None]) -> None:
        doctor = app.query_one("#doctor DataTable", DataTable)
        deps = app.query_one("#deps DataTable", DataTable)

        assert doctor.row_count == 5
        assert deps.row_count == 7
        missing = [
            str(deps.get_row_at(i)[1])
            for i in range(deps.row_count)
            if str(deps.get_row_at(i)[0]) == "✘"
        ]
        assert missing == ["pnpm"]

    run_app(scenario)


def test_run_binding_is_shown_only_on_views_with_an_operation() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("doctor")
        await pilot.pause()
        assert app.check_action("run_view", ()) is False
        assert app.check_action("refresh_view", ()) is True

        app.show("setup")
        await pilot.pause()
        assert app.check_action("run_view", ()) is True

    run_app(scenario)


def test_setup_runs_its_plan_and_skips_unrequested_steps() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("setup")
        await pilot.pause()
        await pilot.press("ctrl+r")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("y")
        await settle(app, pilot)

        steps = app.query_one("#setup StepList", StepList).steps
        states = {step.key: step.state for step in steps}
        assert "vscode" not in states
        assert states["deps"] is StepState.DONE
        summary = app.query_one("#setup OperationPanel .summary", Label)
        assert "Done" in str(summary.render())

    run_app(scenario)


def test_create_refuses_an_invalid_project_name() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("create")
        await pilot.pause()

        await pilot.press("ctrl+r")
        await pilot.pause()

        assert not isinstance(app.screen, ConfirmScreen)
        assert app.query_one(TemplateForm).invalid() == ["project_name"]

    run_app(scenario)


def test_create_confirms_then_runs_the_plan() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("create")
        await pilot.pause()
        app.query_one("#q-project_name", Input).value = "acme-api"

        await pilot.press("ctrl+r")
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)

        await pilot.press("y")
        await settle(app, pilot)
        steps = app.query_one("#create StepList", StepList).steps
        assert all(step.state is StepState.DONE for step in steps)

    run_app(scenario)


def test_conditional_question_follows_its_checkbox() -> None:
    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("create")
        await pilot.pause()
        form = app.query_one(TemplateForm)
        assert "with_coverage" in form.answers()

        app.query_one("#q-with_tests", Checkbox).value = False
        await pilot.pause()

        assert "with_coverage" not in form.answers()

    run_app(scenario)


def test_operation_panel_loads_a_plan_with_every_step_pending() -> None:
    async def scenario(app: WommApp, _pilot: Pilot[None]) -> None:
        steps = app.query_one("#setup OperationPanel", OperationPanel).query_one(
            StepList
        )
        assert steps.finished == 0
        assert all(step.state is StepState.PENDING for step in steps.steps)

    run_app(scenario)


@pytest.mark.parametrize(
    "mode", ["ok", "early_failure", "step_failure", "warning", "exception"]
)
def test_setup_reports_real_results_and_finalizes_unfinished_steps(mode: str) -> None:
    calls: list[SetupRequest] = []

    def execute(request: SetupRequest, progress: ProgressSink) -> ProjectSetupResult:
        calls.append(request)
        progress.plan([("check", "Check runtime"), ("deps", "Dependencies")])
        progress.start("check")
        if mode == "exception":
            raise OSError("setup unavailable")
        progress.finish("check", "failed" if mode == "early_failure" else "ok")
        if mode == "early_failure":
            return ProjectSetupResult(success=False, error="runtime missing")
        progress.start("deps", "installing")
        progress.finish("deps", "failed" if mode == "step_failure" else "ok")
        return ProjectSetupResult(
            success=True,
            warnings=["dependencies need attention"]
            if mode in ("warning", "step_failure")
            else [],
        )

    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("setup")
        await pilot.pause()
        view = app.query_one(SetupView)
        view.action_run()
        await pilot.pause()
        assert calls == []
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("y")
        await settle(app, pilot)
        assert len(calls) == 1
        assert calls[0].install_deps
        assert calls[0].setup_git_hooks
        assert not calls[0].setup_vscode
        steps = app.query_one("#setup StepList", StepList).steps
        assert not any(
            step.state in (StepState.PENDING, StepState.RUNNING) for step in steps
        )
        summary = str(app.query_one("#setup .summary", Label).render())
        if mode in ("early_failure", "step_failure", "exception"):
            assert "Failed" in summary
        elif mode == "warning":
            assert "warnings" in summary
        else:
            assert "Done" in summary
        assert not app.query_one("#setup #run").disabled
        if mode in ("early_failure", "exception"):
            assert steps[1].state is StepState.SKIPPED
        if mode == "ok":
            assert all(step.elapsed is not None for step in steps)

    run_app(scenario, replace(sample_backend(), setup_project=execute))


def test_setup_cancel_and_double_run_never_start_extra_operations() -> None:
    calls: list[SetupRequest] = []
    started, release = Event(), Event()

    def execute(request: SetupRequest, progress: ProgressSink) -> ProjectSetupResult:
        calls.append(request)
        progress.plan([("check", "Check runtime")])
        progress.start("check")
        started.set()
        assert release.wait(10)
        progress.finish("check")
        return ProjectSetupResult(success=True)

    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("setup")
        await pilot.pause()
        view = app.query_one(SetupView)
        view.action_run()
        view.action_run()
        await pilot.pause()
        await pilot.press("escape")
        assert calls == []
        assert not app.query_one("#setup #run").disabled
        view.action_run()
        await pilot.pause()
        await pilot.press("y")
        try:
            assert await asyncio.to_thread(started.wait, 5)
            view.action_run()
            assert app.query_one("#setup #project-path").disabled
            assert app.query_one("#setup #install_deps").disabled
            app.show("doctor")
            await pilot.pause()
            assert app.current_view.id == "doctor"
            app.show("setup")
            view.action_run()
            assert len(calls) == 1
        finally:
            release.set()
        await settle(app, pilot)
        assert len(calls) == 1
        assert not app.query_one("#setup #run").disabled

    run_app(scenario, replace(sample_backend(), setup_project=execute))


def test_setup_invalid_destination_cannot_be_confirmed() -> None:
    def invalid(_request: SetupRequest) -> list[tuple[str, str]]:
        raise ValueError("Project directory does not exist")

    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("setup")
        await pilot.pause()
        app.query_one(SetupView).action_run()
        await pilot.pause()
        assert not isinstance(app.screen, ConfirmScreen)
        assert "does not exist" in str(app.query_one("#setup .summary", Label).render())

    run_app(scenario, replace(sample_backend(), plan_setup=invalid))


def test_checked_create_runs_setup_with_the_confirmed_answers() -> None:
    calls: list[SetupRequest] = []

    def execute(request: SetupRequest, _progress: ProgressSink) -> ProjectSetupResult:
        calls.append(request)
        return ProjectSetupResult(success=True)

    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("create")
        await pilot.pause()
        app.query_one("#q-project_name", Input).value = "acme-api"
        assert not app.query_one("#then-setup", Checkbox).disabled
        await pilot.press("ctrl+r")
        await settle(app, pilot)
        await pilot.press("y")
        await settle(app, pilot)
        await settle(app, pilot)
        assert len(calls) == 1
        assert dict(calls[0].template_answers)["project_name"] == "acme-api"
        assert app.current_view.id == "setup"

    run_app(scenario, replace(sample_backend(), setup_project=execute))


def test_setup_uses_real_backend_for_an_existing_project(tmp_path, monkeypatch) -> None:
    from womm.interfaces.project.setup_interface import ProjectSetupInterface
    from womm.services.project.python_environment_service import (
        PythonEnvironmentService,
    )
    from womm.shared.results import ProjectCreationResult

    monkeypatch.setattr(ProjectSetupInterface, "_check_dependencies", lambda *_args: "")
    destinations = []

    def create_environment(_self, path):
        destinations.append(path)
        (path / ".venv").mkdir()
        return ProjectCreationResult(success=True)

    monkeypatch.setattr(
        PythonEnvironmentService, "setup_virtual_environment", create_environment
    )
    backend = replace(
        sample_backend(),
        cwd=tmp_path,
        plan_setup=Backend().plan_setup,
        setup_project=Backend().setup_project,
    )

    async def scenario(app: WommApp, pilot: Pilot[None]) -> None:
        app.show("setup")
        app.query_one("#setup #install_deps", Checkbox).value = False
        app.query_one("#setup #git_hooks", Checkbox).value = False
        await settle(app, pilot)
        app.query_one(SetupView).action_run()
        await pilot.pause()
        assert destinations == []
        await pilot.press("y")
        await settle(app, pilot)
        assert destinations == [tmp_path.resolve()]
        steps = app.query_one("#setup StepList", StepList).steps
        assert [step.key for step in steps] == ["check", "venv"]
        assert all(step.state is StepState.DONE for step in steps)
        assert (tmp_path / ".venv").is_dir()

    run_app(scenario, backend)
