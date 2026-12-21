"""Native questionnaires preserve values and reject cancellation before execution."""

import asyncio
import io
import sys

import pytest
from textual.widgets import Checkbox, Input, Label, Select, SelectionList
from typer import BadParameter

from womm.ui.common import forms
from womm.ui.common.forms import FormField, Questionnaire
from womm.ui.common.interactive_menu import InteractiveMenu


def test_form_returns_only_a_valid_confirmed_snapshot():
    async def scenario():
        app = Questionnaire(
            "Setup [literal]",
            [
                FormField("name", "Name", "path", required=True),
                FormField("install", "Install dependencies", "bool", True),
                FormField(
                    "scope",
                    "Scope",
                    "select",
                    "directory",
                    (("Directory", "directory"), ("Files", "files")),
                ),
                FormField(
                    "items", "Backups", "multiple", [1], (("First", 1), ("Second", 2))
                ),
            ],
            validate=lambda answers: (
                "Name already taken" if answers["name"] == "taken" else None
            ),
        )
        async with app.run_test(size=(100, 40)) as pilot:
            app.submit()
            assert "Required" in str(app.query_one("#error", Label).render())
            app.query_one("#name", Input).value = "taken"
            app.submit()
            assert "Name already taken" in str(app.query_one("#error", Label).render())
            assert app.return_value is None
            app.query_one("#name", Input).value = "acme"
            app.query_one("#install", Checkbox).value = False
            app.query_one("#scope", Select).value = "files"
            app.query_one("#items", SelectionList).select(2)
            await pilot.click("#approve")
        assert app.return_value == {
            "name": "acme",
            "install": False,
            "scope": "files",
            "items": [1, 2],
        }

    asyncio.run(scenario())


@pytest.mark.parametrize("key", ["escape", "ctrl+c"])
def test_form_cancellation_returns_no_answers(key):
    async def scenario():
        app = Questionnaire("Setup", [FormField("install", "Install", "bool", True)])
        async with app.run_test() as pilot:
            await pilot.press(key)
        assert app.return_value is None

    asyncio.run(scenario())


def test_form_refuses_piped_input_without_reading_it(monkeypatch):
    stream = io.StringIO("secret input")
    monkeypatch.setattr(sys, "stdin", stream)
    with pytest.raises(BadParameter, match="require a terminal"):
        forms.run_form("Setup", [])
    assert stream.read() == "secret input"


def test_single_selection_keeps_duplicate_labels_distinct(monkeypatch):
    monkeypatch.setattr(forms, "run_form", lambda *_args, **_kwargs: {"choice": 1})
    items = [{"key": "first"}, {"key": "second"}]
    assert InteractiveMenu().select_from_list(items, lambda _item: "Same") is items[1]


def test_multiple_selection_excludes_disabled_items_and_preserves_checked(monkeypatch):
    def collect(_title, fields, **_kwargs):
        assert fields[0].choices == (("first", 0), ("third", 1))
        assert fields[0].default == [1]
        return {"choices": [1]}

    monkeypatch.setattr(forms, "run_form", collect)
    items = [{"key": key} for key in ("first", "second", "third")]
    result = InteractiveMenu().select_multiple_from_list(
        items,
        lambda item: item["key"],
        _checked_items=["third"],
        disabled_items=["second"],
    )
    assert result == [items[2]]


def test_cancelled_menu_never_uses_default_selection(monkeypatch):
    monkeypatch.setattr(forms, "run_form", lambda *_args, **_kwargs: None)
    menu = InteractiveMenu()
    assert menu.select_from_list([{"key": "first"}]) is None
    assert menu.select_multiple_from_list([{"key": "first"}]) is None
    assert not menu.confirm_action(default_yes=True)


def test_javascript_setup_form_has_no_virtual_environment(monkeypatch, tmp_path):
    from womm.ui.project import project_wizard

    def collect(_title, fields, **_kwargs):
        assert [field.key for field in fields] == [
            "install_deps",
            "setup_git_hooks",
            "setup_vscode",
        ]
        return None

    monkeypatch.setattr(project_wizard, "run_form", collect)
    assert (
        project_wizard.ProjectWizard.run_interactive_setup_for_existing_project(
            "javascript", tmp_path
        )
        is None
    )


def test_context_form_validates_before_accepting_a_registration(tmp_path, monkeypatch):
    from womm.ui.context import wizard

    script = tmp_path / "script.py"
    script.touch()

    def run(_title, fields, **kwargs):
        async def scenario():
            app = Questionnaire("Context", fields, **kwargs)
            async with app.run_test(size=(120, 45)) as pilot:
                app.query_one("#script", Input).value = str(tmp_path / "missing.py")
                app.query_one("#label", Input).value = "Run script"
                app.submit()
                assert "existing script" in str(app.query_one("#error", Label).render())
                app.query_one("#script", Input).value = str(script)
                app.query_one("#icon", Select).value = "custom"
                app.query_one("#icon-path", Input).value = str(tmp_path / "missing.ico")
                app.submit()
                assert "existing icon" in str(app.query_one("#error", Label).render())
                app.query_one("#icon", Select).value = "none"
                app.query_one("#scope", Select).value = "custom"
                app.query_one("#extensions", Input).value = "invalid"
                app.submit()
                assert "extensions" in str(app.query_one("#error", Label).render())
                app.query_one("#extensions", Input).value = ".py .js"
                app.submit()
                await pilot.pause()
            return app.return_value

        return asyncio.run(scenario())

    monkeypatch.setattr(wizard, "run_form", run)
    target, label, icon, params = wizard.ContextMenuWizard.run_setup()
    assert target == str(script)
    assert label == "Run script"
    assert icon == "none"
    assert params.custom_extensions == {".py", ".js"}
