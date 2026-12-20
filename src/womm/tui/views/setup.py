"""Project setup, `womm setup python|javascript` as a view."""

from __future__ import annotations

from pathlib import Path

from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.content import Content
from textual.widgets import Button, Checkbox, Input, Label, Select
from textual_autocomplete import PathAutoComplete

from ...shared.results.project_results import ProjectDetectionResult
from ..demo import DemoPlan, setup_plan
from ..widgets.operation import OperationPanel
from .base import View

_OPTIONS = (
    ("virtual_env", "venv", True),
    ("install_deps", "dependencies", True),
    ("git_hooks", "pre-commit", True),
    ("vscode", "VS Code", False),
)

_LANGUAGES = [("python", "python"), ("javascript", "javascript")]


def path_autocomplete(target: Input) -> PathAutoComplete:
    """Directory and file completion for an input, without emoji icons."""
    return PathAutoComplete(
        target, folder_prefix=Content("▸ "), file_prefix=Content("  ")
    )


class SetupView(View):
    """One line of options, then the plan and its log, live."""

    TITLE = "Setup project"

    def compose(self) -> ComposeResult:
        with Horizontal(classes="title-row toolbar"):
            yield Label(self.TITLE, classes="view-title")
            yield Label("in", classes="view-description")
            path = Input(value=str(self.backend.cwd), id="project-path", compact=True)
            yield path
            yield Select(
                _LANGUAGES,
                value="python",
                allow_blank=False,
                id="language",
                compact=True,
            )
            yield Label("", id="detected", classes="view-description")
            yield Button("Run  ^r", variant="primary", id="run", compact=True)
        with Horizontal(classes="row options"):
            for key, label, value in _OPTIONS:
                yield Checkbox(label, value=value, id=key)
        yield OperationPanel(id="operation")
        yield path_autocomplete(path)

    def on_mount(self) -> None:
        self._detect(self.backend.cwd)

    @on(Input.Submitted, "#project-path")
    def _path_submitted(self, event: Input.Submitted) -> None:
        self._detect(Path(event.value or "."))

    @on(Checkbox.Changed)
    @on(Select.Changed, "#language")
    def _options_changed(self) -> None:
        self.query_one(OperationPanel).load(self._plan())

    @on(Button.Pressed, "#run")
    def action_run(self) -> None:
        """Play the setup plan."""
        self.query_one(OperationPanel).run(self._plan(), self.backend.demo_speed)

    def set_path(self, path: str) -> None:
        """Point the view at another project, as after a create."""
        self.query_one("#project-path", Input).value = path
        self._detect(Path(path))

    @work(thread=True, exclusive=True, group="detect")
    def _detect(self, path: Path) -> None:
        result = self.backend.detect_project(path)
        self.app.call_from_thread(self._show_detection, result)

    def _show_detection(self, result: ProjectDetectionResult) -> None:
        detected = self.query_one("#detected", Label)
        if result.project_type in dict(_LANGUAGES):
            self.query_one("#language", Select).value = result.project_type
            detected.update("detected")
        else:
            detected.update("not detected")
        self.query_one(OperationPanel).load(self._plan())

    def _plan(self) -> DemoPlan:
        language = self.query_one("#language", Select).value
        return setup_plan(
            self.query_one("#project-path", Input).value or ".",
            language=str(language),
            **{
                key: self.query_one(f"#{key}", Checkbox).value for key, _, _ in _OPTIONS
            },
        )
