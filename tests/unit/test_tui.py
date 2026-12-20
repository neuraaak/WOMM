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

# Third-party imports
from textual.pilot import Pilot
from textual.widgets import Checkbox, DataTable, Input, Label

# Local imports
from womm import tui
from womm.tui.app import DESTINATIONS, WommApp
from womm.tui.backend import load_template_questions
from womm.tui.sample import sample_backend
from womm.tui.widgets.confirm import ConfirmScreen
from womm.tui.widgets.operation import OperationPanel
from womm.tui.widgets.steps import StepList, StepState
from womm.tui.widgets.template_form import TemplateForm, visible_questions

SIZE = (120, 36)


def run_app(scenario: Callable[[WommApp, Pilot[None]], Awaitable[None]]) -> None:
    """Run ``scenario`` against the app on the sample backend."""

    async def main() -> None:
        app = WommApp(sample_backend())
        async with app.run_test(size=SIZE) as pilot:
            await pilot.pause()
            await app.workers.wait_for_complete()
            await pilot.pause()
            await scenario(app, pilot)

    asyncio.run(main())


async def settle(app: WommApp, pilot: Pilot[None]) -> None:
    await app.workers.wait_for_complete()
    await pilot.pause()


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
        await settle(app, pilot)

        steps = app.query_one("#setup StepList", StepList).steps
        states = {step.key: step.state for step in steps}
        assert states["vscode"] is StepState.SKIPPED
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
