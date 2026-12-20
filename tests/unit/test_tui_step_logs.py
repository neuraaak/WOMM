"""Step journals remain usable during execution and after completion."""

from __future__ import annotations

import asyncio
import sys
from dataclasses import replace
from threading import Event

from textual.widgets import Checkbox, RichLog, Select

from tests.unit.test_tui import run_app, settle
from womm.interfaces.project.setup_interface import ProjectSetupInterface
from womm.services.common.command_runner_service import CommandRunnerService
from womm.services.project.python_environment_service import PythonEnvironmentService
from womm.shared.results import ProjectCreationResult, ProjectSetupResult
from womm.tui.backend import Backend
from womm.tui.sample import sample_backend
from womm.tui.views.setup import SetupView
from womm.tui.widgets.operation import OperationPanel


def rendered(log: RichLog) -> str:
    return "\n".join(strip.text for strip in log.lines)


def test_journal_filters_during_run_and_expands_after_completion() -> None:
    ready, release = Event(), Event()

    def execute(_request, progress):
        progress.plan([("deps", "Dependencies"), ("git", "Git repository")])
        progress.start("deps")
        progress.log("deps", "$ uv sync", "command")
        progress.log("deps", "42 packages installed")
        progress.log("deps", "a diagnostic", "stderr")
        progress.finish("deps")
        progress.start("git")
        progress.log("git", "$ git init", "command")
        progress.log("git", "repository initialized")
        ready.set()
        assert release.wait(10)
        progress.finish("git")
        return ProjectSetupResult(success=True)

    async def scenario(app, pilot):
        app.show("setup")
        await pilot.pause()
        app.query_one(SetupView).action_run()
        await pilot.pause()
        await pilot.press("y")
        try:
            assert await asyncio.to_thread(ready.wait, 5)
            panel = app.query_one("#setup OperationPanel", OperationPanel)
            select = panel.query_one("#log-step", Select)
            assert not select.disabled
            select.value = "deps"
            await pilot.pause()
            log = panel.query_one(RichLog)
            assert "42 packages installed" in rendered(log)
            assert "a diagnostic" in rendered(log)
            assert "repository initialized" not in rendered(log)
            assert len(panel.journal) == 5
        finally:
            release.set()
        await settle(app, pilot)
        assert len(panel.journal) == 5
        select.value = ""
        await pilot.pause()
        assert "repository initialized" in rendered(log)
        height = log.size.height
        app.query_one("#sidebar").focus()
        await pilot.press("l")
        await pilot.pause()
        assert panel.has_class("-log-expanded")
        assert log.size.height > height
        await pilot.press("l")
        assert not panel.has_class("-log-expanded")
        app.show("doctor")
        assert app.check_action("toggle_log", ()) is False

    run_app(scenario, replace(sample_backend(), setup_project=execute))


def test_real_setup_routes_command_output_to_its_step(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(ProjectSetupInterface, "_check_dependencies", lambda *_args: "")

    def install(_self, path):
        result = CommandRunnerService().run(
            [
                sys.executable,
                "-u",
                "-c",
                "import sys; print('installed'); print('diagnostic',file=sys.stderr)",
            ],
            cwd=path,
        )
        assert result.returncode == 0
        return ProjectCreationResult(success=True)

    monkeypatch.setattr(PythonEnvironmentService, "install_dev_dependencies", install)
    backend = replace(
        sample_backend(),
        cwd=tmp_path,
        plan_setup=Backend().plan_setup,
        setup_project=Backend().setup_project,
    )

    async def scenario(app, pilot):
        app.show("setup")
        app.query_one("#setup #virtual_env", Checkbox).value = False
        app.query_one("#setup #git_hooks", Checkbox).value = False
        await settle(app, pilot)
        app.query_one(SetupView).action_run()
        await pilot.pause()
        await pilot.press("y")
        await settle(app, pilot)
        panel = app.query_one("#setup OperationPanel", OperationPanel)
        assert [entry.stream for entry in panel.journal].count("command") == 1
        assert all(entry.key == "deps" for entry in panel.journal)
        assert any(
            entry.line == "installed" and entry.stream == "stdout"
            for entry in panel.journal
        )
        assert any(
            entry.line == "diagnostic" and entry.stream == "stderr"
            for entry in panel.journal
        )
        assert "installed" in rendered(panel.query_one(RichLog))
        # A new confirmed run replaces the previous operation's journal.
        app.query_one(SetupView).action_run()
        await pilot.pause()
        await pilot.press("y")
        await settle(app, pilot)
        assert len(panel.journal) == 3

    run_app(scenario, backend)
