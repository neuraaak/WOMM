"""Project setup, `womm setup python|javascript` as a view."""

from __future__ import annotations

from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Checkbox, Input, Label, RadioButton, RadioSet

from ..demo import setup_plan
from ..widgets.operation import OperationPanel
from .base import View

_OPTIONS = (
    ("virtual_env", "Create virtual environment", True),
    ("install_deps", "Install dependencies", True),
    ("git_hooks", "Install Git pre-commit hooks", True),
    ("vscode", "Write VS Code settings", False),
)


class SetupView(View):
    """Choose the setup steps, then follow them live."""

    TITLE = "Setup project"
    DESCRIPTION = "Prepare an existing project: environment, dependencies, hooks."

    def compose(self) -> ComposeResult:
        yield Label(self.TITLE, classes="view-title")
        yield Label(self.DESCRIPTION, classes="view-description")
        with Horizontal(classes="split"):
            with Vertical(classes="form"):
                yield Label("Project directory", classes="field-label")
                yield Input(value=".", id="path", compact=True)
                yield Label("Language", classes="field-label")
                with RadioSet(id="language"):
                    yield RadioButton("Python", value=True, id="python")
                    yield RadioButton("JavaScript", id="javascript")
                yield Label("Steps", classes="field-label")
                for key, label, value in _OPTIONS:
                    yield Checkbox(label, value=value, id=key)
                yield Button("Run setup (demo)", variant="primary", id="run")
            yield OperationPanel(id="operation")

    def on_mount(self) -> None:
        self.query_one(OperationPanel).load(self._plan())

    @on(Checkbox.Changed)
    @on(RadioSet.Changed)
    def _options_changed(self) -> None:
        self.query_one(OperationPanel).load(self._plan())

    @on(Button.Pressed, "#run")
    def action_run(self) -> None:
        """Play the setup plan."""
        self.query_one(OperationPanel).run(self._plan(), self.backend.demo_speed)

    def _plan(self):  # noqa: ANN202 - DemoPlan, kept local to the demo module
        radio = self.query_one("#language", RadioSet).pressed_button
        language = radio.id if radio is not None and radio.id else "python"
        return setup_plan(
            self.query_one("#path", Input).value or ".",
            language=language,
            **{
                key: self.query_one(f"#{key}", Checkbox).value for key, _, _ in _OPTIONS
            },
        )
