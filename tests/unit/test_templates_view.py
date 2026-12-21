"""Template operations require confirmation and freeze the reviewed request."""

from dataclasses import replace

import pytest
from textual.widgets import DataTable, Input, RichLog, Select, SelectionList

from tests.unit.test_template_update import _git, _write
from tests.unit.test_tui import run_app, settle
from womm.tui.sample import sample_backend
from womm.tui.sample_templates import SampleTemplates
from womm.tui.template_backend import TemplateActions
from womm.tui.views.templates import TemplateConfirmation, TemplatesView


@pytest.mark.parametrize("action", ["add", "remove", "rollback", "update", "init"])
def test_template_mutations_confirm_cancel_and_freeze_requests(action):
    calls = []

    class Actions(SampleTemplates):
        def apply(self, plan, selected=()):
            calls.append((plan.request, selected))
            return super().apply(plan, selected)

    async def scenario(app, pilot):
        app.show("templates")
        view = app.query_one(TemplatesView)
        await settle(app, pilot)
        assert view.query_one(DataTable).row_count == 3
        view.query_one("#template-action", Select).value = action
        view.query_one("#template-target", Input).value = "user/acme"
        view.query_one("#template-source", Input).value = "/source"
        view.query_one("#template-destination", Input).value = "/destination"
        await pilot.pause()
        view.action_run()
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, TemplateConfirmation)
        assert calls == []
        await pilot.press("escape")
        assert not view._busy
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, TemplateConfirmation)
        view.query_one("#template-target", Input).value = "changed-after-preview"
        if action == "update":
            app.screen.query_one(SelectionList).select("config.txt")
        await pilot.press("y")
        await settle(app, pilot)
        assert len(calls) == 1
        request, decisions = calls[0]
        assert request.target == "user/acme"
        assert request.action == action
        assert decisions == (("config.txt",) if action == "update" else ())
        assert not view._busy

    run_app(scenario, replace(sample_backend(), template_actions=Actions()))


@pytest.mark.parametrize("extract", [False, True])
def test_real_template_init_after_confirmation(tmp_path, monkeypatch, extract):
    monkeypatch.setenv("WOMM_HOME", str(tmp_path / "home"))
    destination = tmp_path / "new-template"
    project = tmp_path / "project"
    if extract:
        project.mkdir()
        _git(project, "init", "-q")
        _write(project / "pyproject.toml", '[project]\nname="acme"\n')
        _git(project, "add", "-A")

    async def scenario(app, pilot):
        app.show("templates")
        view = app.query_one(TemplatesView)
        view.query_one("#template-action", Select).value = "init"
        view.query_one("#template-destination", Input).value = str(destination)
        if extract:
            view.query_one("#template-source", Input).value = str(project)
        await settle(app, pilot)
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, TemplateConfirmation)
        assert not destination.exists()
        await pilot.press("y")
        await settle(app, pilot)
        assert (destination / "copier.yml").is_file()
        if extract:
            assert any(
                "heuristic" in line.text for line in view.query_one(RichLog).lines
            )
        assert not view._busy

    run_app(scenario, replace(sample_backend(), template_actions=TemplateActions()))


def test_template_preview_failure_releases_controls():
    class Actions(SampleTemplates):
        def preview(self, _request):
            raise ValueError("Source is missing")

    async def scenario(app, pilot):
        app.show("templates")
        view = app.query_one(TemplatesView)
        view.query_one("#template-action", Select).value = "add"
        await pilot.pause()
        view.action_run()
        await settle(app, pilot)
        assert not isinstance(app.screen, TemplateConfirmation)
        assert not view._busy

    run_app(scenario, replace(sample_backend(), template_actions=Actions()))
