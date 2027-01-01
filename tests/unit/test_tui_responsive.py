"""Small-screen navigation, reachable controls and safe resizing of live flows."""

import asyncio
from dataclasses import replace
from threading import Event

import pytest
from textual.widgets import (
    Button,
    Checkbox,
    Input,
    Label,
    RichLog,
    Select,
    SelectionList,
)

from womm.shared.results import ProjectSetupResult
from womm.tui.app import DESTINATIONS, WommApp
from womm.tui.sample import sample_backend
from womm.tui.views.templates import TemplateConfirmation
from womm.tui.widgets.confirm import ConfirmScreen
from womm.tui.widgets.operation import OperationPanel
from womm.ui.common.forms import FormField, Questionnaire


def run_small(size, scenario, backend=None):
    async def main():
        app = WommApp(backend or sample_backend())
        async with app.run_test(size=size) as pilot:
            await app.workers.wait_for_complete()
            await pilot.pause()
            await scenario(app, pilot)

    asyncio.run(main())


def inside(widget, width, height):
    region = widget.region
    assert region.width > 0 and region.height > 0, (widget, region)
    assert region.x >= 0 and region.right <= width, (widget, region)
    assert region.y >= 0 and region.bottom <= height, (widget, region)


@pytest.mark.parametrize("size", [(96, 26), (80, 24), (60, 18), (120, 24)])
def test_all_destinations_and_controls_fit_or_scroll_into_view(size):
    async def scenario(app, pilot):
        assert app.query_one("#sidebar").display is (size[0] >= 100)
        for destination in DESTINATIONS:
            app.show(destination.id)
            await pilot.pause()
            assert app.current_view.id == destination.id
            if destination.id == "context":
                app.current_view.query_one("#machine-action", Select).value = "register"
                app.current_view.query_one("#context-file", Checkbox).value = True
                await pilot.pause()
            if destination.id == "templates":
                app.current_view.query_one("#template-action", Select).value = "init"
                await pilot.pause()
            for widget in app.current_view.query("Button, Input, Select, Checkbox"):
                if not widget.is_on_screen or not widget.region.width:
                    continue
                assert widget.region.x >= 0 and widget.region.right <= size[0], (
                    destination.id,
                    widget,
                    widget.region,
                )
        app.show("create")
        await pilot.pause()
        for selector in (
            "#template",
            "#destination",
            "#q-project_name",
            "#create",
            "#then-setup",
        ):
            widget = app.current_view.query_one(selector)
            widget.scroll_visible(animate=False)
            await pilot.pause()
            inside(widget, *size)
        panel = app.current_view.query_one(OperationPanel)
        panel.scroll_visible(top=True, animate=False)
        await pilot.pause()
        inside(panel.query_one(RichLog), *size)

    run_small(size, scenario)


def test_sidebar_menu_and_wide_resize_preserve_answers():
    async def scenario(app, pilot):
        app.show("create")
        value = app.current_view.query_one("#q-project_name", Input)
        value.value = "keep-this-name"
        await pilot.click("#nav-toggle")
        assert app.query_one("#sidebar").display
        await pilot.press("9")
        await pilot.pause()
        assert app.current_view.id == "system"
        assert not app.query_one("#sidebar").display
        await pilot.resize_terminal(120, 36)
        await pilot.pause()
        assert app.query_one("#sidebar").display
        app.show("create")
        assert value.value == "keep-this-name"
        await pilot.resize_terminal(60, 18)
        await pilot.pause()
        assert not app.query_one("#sidebar").display
        assert value.value == "keep-this-name"

    run_small((80, 24), scenario)


@pytest.mark.parametrize("size", [(80, 24), (60, 18)])
def test_confirmation_buttons_stay_visible_after_long_summary_and_resize(size):
    async def scenario(app, pilot):
        app.show("system")
        app.current_view.action_run()
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        inside(app.screen.query_one("#yes", Button), *size)
        inside(app.screen.query_one("#no", Button), *size)
        await pilot.resize_terminal(40, 12)
        await pilot.press("y")
        assert isinstance(app.screen, ConfirmScreen)
        assert app.screen.query_one(".modal-size-warning").display
        await pilot.resize_terminal(*size)
        await pilot.pause()
        inside(app.screen.query_one("#yes", Button), *size)
        await pilot.press("escape")
        assert not app.query_one("#system")._busy
        app.show("templates")
        view = app.current_view
        view.query_one("#template-action", Select).value = "update"
        view.query_one("#template-target", Input).value = "user/acme"
        await pilot.pause()
        view.action_run()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert isinstance(app.screen, TemplateConfirmation)
        inside(app.screen.query_one("#template-confirm", Button), *size)
        inside(app.screen.query_one("#template-cancel", Button), *size)
        app.screen.query_one(SelectionList).select("config.txt")
        await pilot.resize_terminal(40, 12)
        await pilot.press("y")
        assert isinstance(app.screen, TemplateConfirmation)
        await pilot.resize_terminal(*size)
        await pilot.pause()
        assert app.screen.query_one(SelectionList).selected == ["config.txt"]
        await pilot.press("escape")
        assert not view._busy

    run_small(size, scenario)


def test_too_small_state_disables_new_runs_without_losing_values():
    async def scenario(app, pilot):
        app.show("create")
        field = app.current_view.query_one("#q-project_name", Input)
        field.value = "kept"
        await pilot.resize_terminal(40, 12)
        await pilot.pause()
        assert app.query_one("#size-warning").display
        assert not app.query_one("#body").display
        assert not app.check_action("run_view", ())
        app.action_run_view()
        assert not isinstance(app.screen, ConfirmScreen)
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        assert field.value == "kept"
        assert app.query_one("#body").display

    run_small((80, 24), scenario)


def test_running_setup_keeps_journal_and_blocks_duplicates_across_resizes():
    started, release = Event(), Event()
    requests = []

    def setup(request, progress):
        requests.append(request)
        progress.plan([("deps", "Dependencies")])
        progress.start("deps")
        progress.log("deps", "output before resize")
        started.set()
        assert release.wait(15)
        progress.log("deps", "output after resize")
        progress.finish("deps")
        return ProjectSetupResult(True)

    async def scenario(app, pilot):
        try:
            app.show("setup")
            await pilot.pause()
            app.action_run_view()
            await pilot.press("y")
            assert await asyncio.to_thread(started.wait, 3)
            for size in [(60, 18), (40, 12)]:
                await pilot.resize_terminal(*size)
                await pilot.pause()
                app.action_run_view()
                assert app.query_one("#setup")._busy
            assert len(requests) == 1
        finally:
            release.set()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert not app.query_one("#body").display
        await pilot.resize_terminal(80, 24)
        await pilot.pause()
        panel = app.query_one("#setup OperationPanel", OperationPanel)
        assert [entry.line for entry in panel.journal] == [
            "output before resize",
            "output after resize",
        ]
        assert not app.query_one("#setup")._busy
        app.action_toggle_log()
        await pilot.pause()
        inside(panel.query_one(RichLog), 80, 24)

    run_small((80, 24), scenario, replace(sample_backend(), setup_project=setup))


@pytest.mark.parametrize("size", [(80, 24), (60, 18)])
def test_native_form_has_fixed_actions_and_keeps_fields_on_resize(size):
    async def scenario():
        app = Questionnaire(
            "Questionnaire",
            [
                FormField("name", "Name", required=True),
                *[
                    FormField(f"flag{i}", f"Option {i}", "bool", True)
                    for i in range(12)
                ],
            ],
        )
        async with app.run_test(size=size) as pilot:
            await pilot.pause()
            field = app.query_one("#name", Input)
            field.value = "kept"
            inside(app.query_one("#approve", Button), *size)
            last_flag = app.query_one("#flag11", Checkbox)
            last_flag.scroll_visible(animate=False)
            await pilot.pause()
            await pilot.click("#flag11")
            assert not last_flag.value
            await pilot.resize_terminal(40, 12)
            await pilot.pause()
            app.submit()
            assert app.return_value is None
            assert app.query_one("#form-size-warning", Label).display
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert field.value == "kept"
            await pilot.click("#approve")
        assert app.return_value["name"] == "kept"
        assert app.return_value["flag11"] is False

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "size,shown",
    [
        ((120, 36), True),
        ((100, 24), True),
        ((120, 23), False),
        ((80, 32), True),
        ((80, 31), False),
    ],
)
def test_overview_logo_leaves_room_for_the_cards(size, shown):
    async def scenario(app, pilot):  # noqa: ARG001
        assert app.query_one("#logo").display is shown
        for card in ("#card-runtime", "#card-toolchain", "#card-directory"):
            inside(app.query_one(card), *size)

    run_small(size, scenario)
