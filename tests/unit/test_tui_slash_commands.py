"""Slash shortcuts navigate without consuming path input or confirming writes."""

import pytest
from textual.command import CommandPalette
from textual.widgets import Input

from tests.unit.test_tui import run_app
from womm.tui.app import DESTINATIONS
from womm.tui.widgets.confirm import ConfirmScreen


@pytest.mark.parametrize("command,view", [(d.command, d.id) for d in DESTINATIONS])
def test_slash_command_opens_its_view(command, view):
    async def scenario(app, pilot):
        app.set_focus(None)
        await pilot.press("slash")
        await pilot.pause()
        assert isinstance(app.screen, CommandPalette)
        assert app.screen.query_one(Input).value == "/"
        await pilot.press(*command[1:])
        await pilot.pause(0.3)
        await pilot.press("enter")
        await pilot.pause()
        assert not isinstance(app.screen, CommandPalette)
        assert app.current_view.id == view

    run_app(scenario)


def test_slashes_remain_literal_in_project_paths_and_escape_preserves_answers():
    async def scenario(app, pilot):
        app.show("create")
        path = app.query_one("#destination", Input)
        path.value = "/work/projects"
        path.focus()
        await pilot.press("end", "slash")
        assert path.value == "/work/projects/"
        assert not isinstance(app.screen, CommandPalette)
        app.set_focus(None)
        await pilot.press("slash")
        await pilot.pause()
        await pilot.press("escape")
        assert app.current_view.id == "create"
        assert path.value == "/work/projects/"

    run_app(scenario)


def test_slash_shortcut_does_not_replace_a_pending_confirmation():
    async def scenario(app, pilot):
        app.show("setup")
        app.action_run_view()
        await pilot.pause()
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("slash")
        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("escape")
        assert app.current_view.id == "setup"

    run_app(scenario)


def test_slash_palette_works_in_a_small_terminal_and_unknown_commands_stay_open():
    async def scenario(app, pilot):
        await pilot.resize_terminal(60, 18)
        app.set_focus(None)
        await pilot.press("slash")
        await pilot.pause()
        palette = app.screen
        assert isinstance(palette, CommandPalette)
        field = palette.query_one(Input)
        assert field.region.right <= 60
        assert field.region.bottom <= 18
        field.value = "/unknown-command"
        await pilot.pause(0.3)
        await pilot.press("enter")
        assert app.screen is palette
        assert app.current_view.id == "home"
        await pilot.press("escape")
        assert app.current_view.id == "home"

    run_app(scenario)
