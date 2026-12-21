"""TUI machine operations confirm frozen requests and never write on cancel."""

from dataclasses import replace

import pytest
from textual.widgets import DataTable, Input, Label, Select, Tree

from tests.unit.test_tui import run_app, settle
from womm.shared.results.base import BaseResult
from womm.tui.sample import sample_backend
from womm.tui.sample_machine import SampleMachine
from womm.tui.views.machine import MachineView
from womm.tui.widgets.confirm import ConfirmScreen


class RecordingMachine(SampleMachine):
    def __init__(self, context=False, supported=True, success=True):
        super().__init__(context)
        self.calls = []
        self.previews = []
        self.reads = []
        self.available = supported
        self.success = success

    def supported(self):
        return self.available

    def read(self, action="list", target=""):
        self.reads.append((action, target))
        return super().read(action, target)

    def preview(self, request):
        self.previews.append(request)
        return super().preview(request)

    def apply(self, plan):
        self.calls.append(plan.request)
        return BaseResult(
            self.success,
            message="updated" if self.success else "",
            error="denied" if not self.success else "",
        )


@pytest.mark.parametrize(
    "domain,action",
    [
        ("path", "add"),
        ("path", "remove"),
        ("path", "backup-create"),
        ("path", "backup-restore"),
        ("context", "register"),
        ("context", "unregister"),
        ("context", "quick-setup"),
        ("context", "backup-create"),
        ("context", "backup-restore"),
        ("context", "cherry-pick"),
    ],
)
def test_machine_mutations_require_confirmation_and_block_double_launch(domain, action):
    machine = RecordingMachine(context=domain == "context")
    backend = replace(sample_backend(), **{f"{domain}_actions": machine})

    async def scenario(app, pilot):
        app.show(domain)
        view = app.query_one(f"#{domain}", MachineView)
        view.query_one("#machine-action", Select).value = action
        view.query_one("#machine-target", Input).value = "selected"
        view.query_one("#machine-label", Input).value = "Label"
        await settle(app, pilot)
        assert machine.calls == []
        view.action_run()
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        assert len(machine.previews) == 1
        assert view.query_one("#machine-target").disabled
        await pilot.press("escape")
        assert machine.calls == []
        assert not view.query_one("#machine-target").disabled
        view.action_run()
        await settle(app, pilot)
        await pilot.press("y")
        await settle(app, pilot)
        assert len(machine.calls) == 1
        assert machine.calls[0].target == "selected"
        assert machine.calls[0].label == "Label"
        assert not view.query_one("#machine-run").disabled

    run_app(scenario, backend)


def test_context_is_explicitly_unavailable_off_windows():
    machine = RecordingMachine(context=True, supported=False)

    async def scenario(app, pilot):
        app.show("context")
        await settle(app, pilot)
        view = app.query_one("#context", MachineView)
        assert "Windows-specific" in str(
            view.query_one("#machine-status", Label).render()
        )
        assert view.query_one("#machine-run").disabled
        view.action_run()
        await settle(app, pilot)
        assert not machine.reads
        assert not machine.previews
        assert not machine.calls

    run_app(scenario, replace(sample_backend(), context_actions=machine))


def test_menu_inventory_uses_a_tree_and_failures_leave_controls_available():
    machine = RecordingMachine(context=True, success=False)

    async def scenario(app, pilot):
        app.show("context")
        await settle(app, pilot)
        view = app.query_one("#context", MachineView)
        assert view.query_one(Tree).display
        assert not view.query_one(DataTable).display
        view.query_one("#machine-action", Select).value = "unregister"
        await settle(app, pilot)
        view.query_one("#machine-target", Input).value = "womm"
        view.action_run()
        await settle(app, pilot)
        await pilot.press("y")
        await settle(app, pilot)
        assert "denied" in str(view.query_one("#machine-status", Label).render())
        assert not view.query_one("#machine-run").disabled

    run_app(scenario, replace(sample_backend(), context_actions=machine))
