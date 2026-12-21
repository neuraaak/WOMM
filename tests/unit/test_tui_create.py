"""Real Copier rendering and the confirmed creation-to-setup hand-off."""

import asyncio
import json
from dataclasses import replace
from threading import Event

import pytest
from textual.widgets import Checkbox, Input, Label, Select

from tests.unit.test_tui import run_app, settle
from womm.shared.results import ProjectCreationResult, ProjectSetupResult
from womm.tui.backend import CREATION_STEPS, Backend
from womm.tui.sample import sample_backend
from womm.tui.views.create import CreateView
from womm.tui.views.setup import SetupView
from womm.tui.widgets.confirm import ConfirmScreen
from womm.tui.widgets.steps import StepList, StepState
from womm.tui.widgets.template_form import TemplateForm


@pytest.mark.parametrize("language", ["python", "javascript"])
def test_form_renders_real_projects_with_native_answers(tmp_path, language):
    destination = tmp_path / "generated"
    requests = []

    def create(request, progress):
        requests.append(request)
        return Backend().create_project(request, progress)

    async def scenario(app, pilot):
        app.show("create")
        view = app.query_one(CreateView)
        view.query_one("#template", Select).value = language
        # The Select change handler remounts the form asynchronously; workers
        # finishing does not imply that this message handler has finished.
        async with asyncio.timeout(5):
            while view._form_template != language or view._form_loading:
                await pilot.pause()
        await settle(app, pilot)
        view.query_one("#destination", Input).value = str(destination)
        view.query_one("#then-setup", Checkbox).value = False
        view.query_one("#q-project_name", Input).value = (
            "acme-api" if language == "python" else "@scope/acme"
        )
        view.query_one("#q-with_tests", Checkbox).value = False
        view.query_one("#q-with_vscode", Checkbox).value = False
        if language == "python":
            view.query_one("#q-use_uv", Checkbox).value = False
            view.query_one("#q-use_src_layout", Checkbox).value = False
            view.query_one("#q-package_name", Input).value = "acme_module"
        else:
            view.query_one("#q-framework", Select).value = "vue"
            view.query_one("#q-typescript", Checkbox).value = True
        await pilot.pause()
        assert view.query_one(TemplateForm).invalid() == []
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        assert not destination.exists()
        await pilot.press("y")
        await settle(app, pilot)
        assert len(requests) == 1
        answers = dict(requests[0].answers)
        assert answers["with_tests"] is False
        assert "with_coverage" not in answers
        if language == "python":
            assert (destination / "acme_module" / "__init__.py").is_file()
            assert not (destination / "src").exists()
        else:
            assert answers["tooling"] == "eslint-prettier"
            assert answers["typescript"] is True
            assert (destination / "src" / "App.vue").is_file()
            assert (destination / "eslint.config.mjs").is_file()
            assert (
                json.loads((destination / "package.json").read_text())["name"]
                == "@scope/acme"
            )
        assert not (destination / ".vscode").exists()
        assert not (destination / "tests").exists()
        steps = view.query_one(StepList).steps
        assert [step.key for step in steps] == [key for key, _ in CREATION_STEPS]
        assert all(step.state is StepState.DONE for step in steps)
        assert all(step.elapsed is not None for step in steps)
        assert app.current_view.id == "create"

    backend = replace(
        sample_backend(),
        cwd=tmp_path,
        validate_creation=Backend().validate_creation,
        create_project=create,
    )
    run_app(scenario, backend)


def test_cancelled_create_never_writes_and_releases_setup(tmp_path):
    calls = []

    def create(request, _progress):
        calls.append(request)
        return ProjectCreationResult(True)

    async def scenario(app, pilot):
        app.show("create")
        view = app.query_one(CreateView)
        view.query_one("#destination", Input).value = str(tmp_path / "new")
        view.query_one("#q-project_name", Input).value = "new"
        view.action_run()
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        assert app.query_one("#setup #run").disabled
        await pilot.press("escape")
        assert calls == []
        assert not (tmp_path / "new").exists()
        assert not app.query_one("#setup #run").disabled
        assert not view.query_one("#create").disabled

    run_app(scenario, replace(sample_backend(), create_project=create))


def test_destination_occupied_after_confirmation_is_not_overwritten(
    tmp_path, monkeypatch
):
    destination = tmp_path / "new"
    from unittest.mock import Mock

    render = Mock()
    monkeypatch.setattr(
        "womm.services.project.copier_project_creation_service.CopierProjectCreationService.create",
        render,
    )
    setup_calls = []

    def setup(request, _progress):
        setup_calls.append(request)
        return ProjectSetupResult(True)

    async def scenario(app, pilot):
        app.show("create")
        view = app.query_one(CreateView)
        view.query_one("#destination", Input).value = str(destination)
        view.query_one("#q-project_name", Input).value = "new"
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        destination.mkdir()
        sentinel = destination / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        await pilot.press("y")
        await settle(app, pilot)
        render.assert_not_called()
        assert sentinel.read_text() == "keep"
        assert setup_calls == []
        assert not app.query_one("#setup #run").disabled
        assert "Failed" in str(view.query_one(".summary", Label).render())

    run_app(
        scenario,
        replace(
            sample_backend(),
            validate_creation=Backend().validate_creation,
            create_project=Backend().create_project,
            setup_project=setup,
        ),
    )


def test_create_freezes_answers_and_keeps_project_when_setup_fails(tmp_path):
    destination = tmp_path / "new"
    ready, release = Event(), Event()
    creates, setups = [], []

    def create(request, progress):
        creates.append(request)
        progress.plan(CREATION_STEPS)
        for key, _ in CREATION_STEPS:
            progress.start(key)
            if key == "render":
                ready.set()
                assert release.wait(10)
                destination.mkdir()
                (destination / "README.md").write_text("created", encoding="utf-8")
            progress.finish(key)
        return ProjectCreationResult(
            True, project_path=destination, project_type="official/python"
        )

    def setup(request, progress):
        setups.append(request)
        progress.plan([("check", "Check runtime")])
        progress.start("check")
        progress.finish("check", "failed", "runtime unavailable")
        return ProjectSetupResult(False, error="runtime unavailable")

    async def scenario(app, pilot):
        app.show("create")
        view = app.query_one(CreateView)
        view.query_one("#destination", Input).value = str(destination)
        view.query_one("#q-project_name", Input).value = "new"
        view.query_one("#q-with_vscode", Checkbox).value = False
        view.action_run()
        await settle(app, pilot)
        await pilot.press("y")
        try:
            assert await asyncio.to_thread(ready.wait, 5)
            assert view.query_one("#destination").disabled
            assert view.query_one("#q-project_name").disabled
            view.action_run()
            assert len(creates) == 1
            view.query_one(
                "#q-project_name", Input
            ).value = "changed-after-confirmation"
            view.query_one("#then-setup", Checkbox).value = False
        finally:
            release.set()
        await settle(app, pilot)
        await settle(app, pilot)
        assert len(setups) == 1
        assert dict(setups[0].template_answers)["project_name"] == "new"
        assert setups[0].setup_vscode is False
        assert (destination / "README.md").read_text() == "created"
        assert app.current_view.id == "setup"
        assert "Failed" in str(app.query_one("#setup .summary", Label).render())
        assert not app.query_one("#setup #run").disabled
        app.query_one(SetupView).action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("y")
        await settle(app, pilot)
        assert len(setups) == 2
        assert setups[1].template_answers == setups[0].template_answers

    run_app(
        scenario, replace(sample_backend(), create_project=create, setup_project=setup)
    )


def test_create_refuses_setup_when_the_setup_view_is_already_busy():
    async def scenario(app, pilot):
        setup = app.query_one(SetupView)
        assert setup.reserve_for_creation()
        try:
            app.show("create")
            view = app.query_one(CreateView)
            view.query_one("#q-project_name", Input).value = "new"
            view.action_run()
            await pilot.pause()
            assert not isinstance(app.screen, ConfirmScreen)
            assert not view.query_one("#create").disabled
        finally:
            setup.release_creation()

    run_app(scenario)


@pytest.mark.parametrize("phase", ["preflight", "render"])
def test_creation_errors_release_controls_and_never_start_setup(phase):
    calls = []

    def refuse(_request):
        raise ValueError("Destination unavailable")

    def broken(_request, _progress):
        raise RuntimeError("Copier unavailable")

    def setup(request, _progress):
        calls.append(request)
        return ProjectSetupResult(True)

    async def scenario(app, pilot):
        app.show("create")
        view = app.query_one(CreateView)
        view.query_one("#q-project_name", Input).value = "new"
        view.action_run()
        await settle(app, pilot)
        if phase == "render":
            assert isinstance(app.screen, ConfirmScreen)
            await pilot.press("y")
            await settle(app, pilot)
        else:
            assert not isinstance(app.screen, ConfirmScreen)
        assert calls == []
        assert not view.query_one("#create").disabled
        assert not app.query_one("#setup #run").disabled
        assert app.current_view.id == "create"
        assert "unavailable" in str(
            view.query_one(".summary", Label).render()
        ) or "Failed" in str(view.query_one(".summary", Label).render())

    backend = replace(sample_backend(), setup_project=setup)
    backend = (
        replace(backend, validate_creation=refuse)
        if phase == "preflight"
        else replace(backend, create_project=broken)
    )
    run_app(scenario, backend)
