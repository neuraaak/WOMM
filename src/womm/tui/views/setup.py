"""Project setup, `womm setup python|javascript` as a view."""

from __future__ import annotations

from pathlib import Path

from rich.table import Table
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.content import Content
from textual.widgets import Button, Checkbox, Input, Label, Select
from textual_autocomplete import PathAutoComplete

from ...shared.results.project_results import ProjectDetectionResult
from ..backend import SetupRequest
from ..widgets.confirm import ConfirmScreen
from ..widgets.operation import OperationPanel
from .base import View

_OPTIONS = (
    ("virtual_env", "venv", True),
    ("install_deps", "dependencies", True),
    ("git_hooks", "Git / hooks", True),
    ("vscode", "VS Code", False),
)

_LANGUAGES = [(name, name) for name in ("python", "javascript", "react", "vue")]


def path_autocomplete(target: Input) -> PathAutoComplete:
    """Directory and file completion for an input, without emoji icons."""
    return PathAutoComplete(
        target, folder_prefix=Content("▸ "), file_prefix=Content("  ")
    )


class SetupView(View):
    """One line of options, then the plan and its log, live."""

    TITLE = "Setup project"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._busy = False
        self._creation_reserved = False
        self._answers_path: Path | None = None
        self._source_type = ""
        self._template_answers: tuple[tuple[str, object], ...] = ()
        self._preview_revision = 0
        self._detect_revision = 0
        self._preview_request: SetupRequest | None = None
        self._preview_steps: list[tuple[str, str]] = []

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
        self._request_detection()
        self._options_changed()

    @on(Input.Submitted, "#project-path")
    def _path_submitted(self) -> None:
        self._request_detection()

    @on(Input.Changed, "#project-path")
    @on(Checkbox.Changed)
    @on(Select.Changed, "#language")
    def _options_changed(self) -> None:
        if not self._busy:
            self.query_one("#virtual_env", Checkbox).disabled = (
                self.query_one("#language", Select).value != "python"
            )
            self._preview_revision += 1
            self._preview(self._request(), self._preview_revision)

    @on(Button.Pressed, "#run")
    def action_run(self) -> None:
        """Confirm a frozen request before running the real setup."""
        if self._busy:
            return
        request = self._request()
        if request != self._preview_request:
            self.notify(
                "Wait for a valid setup plan before running.", severity="warning"
            )
            return
        steps = list(self._preview_steps)
        summary = Table.grid(padding=(0, 2))
        summary.add_row("directory", Text(str(request.path)))
        summary.add_row("type", request.project_type)
        for _, label in steps:
            summary.add_row("step", label)
        self._preview_revision += 1
        self._detect_revision += 1
        self._set_busy(True)

        def answered(confirmed: bool | None) -> None:
            if not confirmed:
                self._set_busy(False)
                return
            panel = self.query_one(OperationPanel)
            panel.prepare_setup(steps)
            panel.run_setup(request, self.backend.setup_project)

        self.app.push_screen(ConfirmScreen("Set up this project?", summary), answered)

    @on(OperationPanel.Finished)
    def _finished(self) -> None:
        self._set_busy(False)

    def action_toggle_log(self) -> None:
        """Give the retained command journal the whole view height."""
        panel = self.query_one(OperationPanel)
        panel.toggle_class("-log-expanded")
        panel.reveal()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for control in self.query("Input, Select, Checkbox, Button"):
            control.disabled = (busy and control.id != "log-step") or (
                control.id == "virtual_env"
                and self.query_one("#language", Select).value != "python"
            )

    @work(thread=True, exclusive=True, group="preview")
    def _preview(self, request: SetupRequest, revision: int) -> None:
        try:
            steps = self.backend.plan_setup(request)
            error = ""
        except Exception as exc:
            steps, error = [], str(exc)
        self.app.call_from_thread(self._show_preview, request, steps, error, revision)

    def _show_preview(
        self,
        request: SetupRequest,
        steps: list[tuple[str, str]],
        error: str,
        revision: int,
    ) -> None:
        if (
            self._busy
            or revision != self._preview_revision
            or request != self._request()
        ):
            return
        self._preview_request = None if error else request
        self._preview_steps = steps
        panel = self.query_one(OperationPanel)
        panel.query_one("#plan").border_title = "Setup project"
        panel.show_plan(steps)
        if error:
            panel.query_one(".summary", Label).update(Text(error, style="red"))

    def reserve_for_creation(self) -> bool:
        """Keep another setup from starting while a create awaits its result."""
        if self._busy:
            return False
        self._creation_reserved = True
        self._preview_revision += 1
        self._detect_revision += 1
        self._set_busy(True)
        return True

    def release_creation(self) -> None:
        """Release a cancelled or unsuccessful creation's reservation."""
        if self._creation_reserved:
            self._creation_reserved = False
            self._set_busy(False)

    def start_created(self, request: SetupRequest) -> None:
        """Run the setup already approved by the creation confirmation."""
        if not self._creation_reserved:
            return
        self._creation_reserved = False
        self._answers_path = request.path
        self._source_type = request.project_type
        self._template_answers = request.template_answers
        with self.prevent(Input.Changed, Select.Changed, Checkbox.Changed):
            self.query_one("#project-path", Input).value = str(request.path)
            self.query_one("#language", Select).value = request.project_type.rsplit(
                "/", 1
            )[-1]
            for key, value in (
                ("virtual_env", request.virtual_env),
                ("install_deps", request.install_deps),
                ("git_hooks", request.setup_git_hooks),
                ("vscode", request.setup_vscode),
            ):
                self.query_one(f"#{key}", Checkbox).value = value
        self._prepare_created(request)

    @work(thread=True, group="created-setup")
    def _prepare_created(self, request: SetupRequest) -> None:
        try:
            steps = self.backend.plan_setup(request)
        except Exception as error:
            self.app.call_from_thread(self._created_plan_failed, str(error))
            return
        self.app.call_from_thread(self._run_created, request, steps)

    def _created_plan_failed(self, error: str) -> None:
        self._set_busy(False)
        self.query_one(OperationPanel).query_one(".summary", Label).update(
            Text(error, style="red")
        )
        self.notify(
            error, severity="error", title="Project created; setup could not start"
        )

    def _run_created(self, request: SetupRequest, steps: list[tuple[str, str]]) -> None:
        self._preview_request = request
        self._preview_steps = steps
        panel = self.query_one(OperationPanel)
        panel.prepare_setup(steps)
        panel.run_setup(request, self.backend.setup_project)

    def set_path(self, path: str) -> None:
        """Point the view at another project, as after a create."""
        if self._busy:
            return
        self.query_one("#project-path", Input).value = path
        self._request_detection()

    def _request_detection(self) -> None:
        self._detect_revision += 1
        self._detect(self._request().path, self._detect_revision)

    @work(thread=True, exclusive=True, group="detect")
    def _detect(self, path: Path, revision: int) -> None:
        result = self.backend.detect_project(path)
        self.app.call_from_thread(self._show_detection, path, result, revision)

    def _show_detection(
        self, path: Path, result: ProjectDetectionResult, revision: int
    ) -> None:
        if (
            self._busy
            or revision != self._detect_revision
            or path != self._request().path
        ):
            return
        detected = self.query_one("#detected", Label)
        if result.project_type in dict(_LANGUAGES):
            self.query_one("#language", Select).value = result.project_type
            detected.update("detected")
        else:
            detected.update("not detected")
        self._options_changed()

    def _request(self) -> SetupRequest:
        language = str(self.query_one("#language", Select).value)
        path = (
            Path(self.query_one("#project-path", Input).value or ".")
            .expanduser()
            .resolve()
        )
        original = (
            path == self._answers_path
            and language == self._source_type.rsplit("/", 1)[-1]
        )
        return SetupRequest(
            path=path,
            project_type=self._source_type if original else language,
            template_answers=self._template_answers if original else (),
            virtual_env=language == "python"
            and self.query_one("#virtual_env", Checkbox).value,
            install_deps=self.query_one("#install_deps", Checkbox).value,
            setup_git_hooks=self.query_one("#git_hooks", Checkbox).value,
            setup_vscode=self.query_one("#vscode", Checkbox).value,
        )
