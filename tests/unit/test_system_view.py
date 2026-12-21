"""System detection, confirmed refresh and non-Windows no-op behavior."""

from dataclasses import replace

import pytest
from textual.widgets import Button, DataTable, Label
from typer.testing import CliRunner

from tests.unit.test_tui import run_app, settle
from womm.cli import womm
from womm.shared.results.system_results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)
from womm.tui.sample import SampleSystem, sample_backend
from womm.tui.system_backend import SystemActions
from womm.tui.views.system import SystemView
from womm.tui.widgets.confirm import ConfirmScreen


@pytest.mark.parametrize(
    "success,accessible", [(True, True), (True, False), (False, False)]
)
def test_system_refresh_confirms_cancels_and_blocks_duplicates(success, accessible):
    calls = []

    class Actions(SampleSystem):
        def refresh(self):
            calls.append("refresh")
            return EnvironmentRefreshResult(
                success,
                message="Process PATH refreshed",
                error="registry denied" if not success else "",
                platform="windows",
                path_refreshed=success,
            ), accessible

    async def scenario(app, pilot):
        await pilot.press("9")
        await settle(app, pilot)
        view = app.query_one(SystemView)
        assert app.current_view.id == "system"
        assert view.query_one(DataTable).row_count > 5
        view.action_run()
        view.action_run()
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        assert calls == []
        await pilot.press("escape")
        assert calls == []
        assert not view._busy
        view.action_run()
        await pilot.press("y")
        await settle(app, pilot)
        assert calls == ["refresh"]
        output = str(view.query_one("#system-refresh-result", Label).render())
        assert ("registry denied" in output) is (not success)
        if success:
            assert ("not verified" in output) is (not accessible)
            assert "parent terminal" in output
        assert not view._busy

    run_app(scenario, replace(sample_backend(), system_actions=Actions()))


def test_non_windows_never_starts_refresh():
    class Actions(SampleSystem):
        def supports_refresh(self):
            return False

        def refresh(self):
            pytest.fail("Non-Windows refresh must not execute")

    async def scenario(app, pilot):
        app.show("system")
        await settle(app, pilot)
        view = app.query_one(SystemView)
        assert view.query_one("#system-refresh", Button).disabled
        view.action_run()
        assert not isinstance(app.screen, ConfirmScreen)
        assert "new shell" in str(
            view.query_one("#system-refresh-result", Label).render()
        )

    run_app(scenario, replace(sample_backend(), system_actions=Actions()))


def test_detection_exception_releases_controls_and_rerun_replaces_rows():
    class Actions(SampleSystem):
        failed = True

        def detect(self):
            if self.failed:
                raise RuntimeError("probe failed")
            return super().detect()

    actions = Actions()

    async def scenario(app, pilot):
        app.show("system")
        await settle(app, pilot)
        view = app.query_one(SystemView)
        assert view.query_one(DataTable).row_count == 1
        assert not view._busy
        actions.failed = False
        view.action_refresh()
        await settle(app, pilot)
        assert view.query_one(DataTable).row_count > 1

    run_app(scenario, replace(sample_backend(), system_actions=actions))


def test_backend_refresh_skips_verification_after_failure_or_noop():
    class Environment:
        def refresh_environment(self):
            return EnvironmentRefreshResult(True, path_refreshed=False)

        def verify_environment_refresh(self):
            pytest.fail("No PATH refresh to verify")

    result, accessible = SystemActions(environment=Environment).refresh()
    assert result.success and not accessible


@pytest.mark.parametrize("success", [True, False])
def test_system_detect_cli_plain_is_literal_and_sets_exit_status(monkeypatch, success):
    monkeypatch.setattr(
        "womm.interfaces.SystemDetectorInterface.detect_system",
        lambda _self: SystemDetectionResult(
            success,
            error="probe denied" if not success else "",
            system_data={"system_info": {"shell": "[red]literal[/red]\x1b[31m clean"}},
        ),
    )
    result = CliRunner().invoke(womm, ["system", "detect", "--plain"])
    assert result.exit_code == (0 if success else 1), result.output
    assert "\x1b" not in result.output
    assert ("[red]literal[/red] clean" if success else "probe denied") in result.output


def test_refresh_cli_reports_process_scope_and_verification_warning(monkeypatch):
    monkeypatch.setattr(
        "womm.interfaces.SystemEnvironmentInterface.refresh_environment",
        lambda _self: EnvironmentRefreshResult(
            True,
            platform="windows",
            path_refreshed=True,
            message="Process PATH refreshed",
        ),
    )
    monkeypatch.setattr(
        "womm.interfaces.SystemEnvironmentInterface.verify_environment_refresh",
        lambda _self: False,
    )
    result = CliRunner().invoke(womm, ["system", "refresh-env", "--plain"])
    assert result.exit_code == 0
    assert "parent terminal" in result.output
    assert "not verified" in result.output
    assert "\x1b" not in result.output
