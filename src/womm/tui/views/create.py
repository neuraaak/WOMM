"""Copier creation with a frozen confirmation and an optional setup hand-off."""

from __future__ import annotations

from pathlib import Path

from rich.table import Table
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Checkbox, Input, Label, Select

from ..backend import CREATION_STEPS, CreateRequest, SetupRequest
from ..widgets.confirm import ConfirmScreen
from ..widgets.operation import OperationPanel
from ..widgets.template_form import TemplateForm
from .base import View
from .setup import SetupView, path_autocomplete

_TEMPLATES = [
    ("python · Python, optional Django", "python"),
    ("javascript · JS / TS", "javascript"),
]


class CreateView(View):
    TITLE = "Create project"
    DESCRIPTION = "questions read from the template's copier.yml"

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._busy = False
        self._form_loading = False
        self._form_template = "python"
        self._confirmed_request: CreateRequest | None = None

    def compose(self) -> ComposeResult:
        with Horizontal(classes="title-row"):
            yield Label(self.TITLE, classes="view-title")
            yield Label(self.DESCRIPTION, classes="view-description")
        with Horizontal(classes="split"):
            with Vertical(classes="form"):
                with Vertical(classes="head-fields"):
                    yield Label("Template")
                    yield Select(
                        _TEMPLATES,
                        value="python",
                        allow_blank=False,
                        id="template",
                        compact=True,
                    )
                    yield Label("Destination")
                    destination = Input(
                        value=str(self.backend.cwd.parent / "my-project"),
                        id="destination",
                        compact=True,
                    )
                    yield destination
                yield VerticalScroll(
                    TemplateForm(self.backend.template_questions("python")),
                    id="questions",
                )
                with Horizontal(classes="row actions"):
                    yield Button(
                        "Create  ^r", variant="primary", id="create", compact=True
                    )
                    yield Checkbox("then run setup", value=True, id="then-setup")
            yield OperationPanel(id="operation")
        yield path_autocomplete(destination)

    def on_mount(self) -> None:
        self.query_one(OperationPanel).prepare_creation(CREATION_STEPS)

    @on(Select.Changed, "#template")
    async def _template_changed(self, event: Select.Changed) -> None:
        if self._busy:
            return
        self._form_loading = True
        self.query_one("#create", Button).disabled = True
        try:
            language = str(event.value)
            holder = self.query_one("#questions", VerticalScroll)
            await holder.remove_children()
            await holder.mount(
                TemplateForm(
                    self.backend.template_questions(language), language=language
                )
            )
            self._form_template = language
            self.query_one(OperationPanel).prepare_creation(CREATION_STEPS)
        finally:
            self._form_loading = False
            self.query_one("#create", Button).disabled = self._busy

    def _setup_view(self) -> SetupView:
        return self.app.query_one("#setup", SetupView)

    @on(Button.Pressed, "#create")
    def action_run(self) -> None:
        if (
            self._busy
            or self._form_loading
            or self._form_template != self.query_one("#template", Select).value
        ):
            return
        form = self.query_one(TemplateForm)
        refused = form.invalid()
        if refused:
            self.notify(
                f"Fix: {', '.join(refused)}", severity="error", title="Invalid answers"
            )
            return
        destination = self.query_one("#destination", Input).value
        if not destination.strip():
            self.notify("Choose a destination directory", severity="error")
            return
        request = CreateRequest(
            template=str(self.query_one("#template", Select).value),
            destination=Path(destination).expanduser().resolve(),
            answers=tuple(form.answers().items()),
            setup=self.query_one("#then-setup", Checkbox).value,
        )
        if request.setup and not self._setup_view().reserve_for_creation():
            self.notify(
                "Wait for the current setup to finish before creating with setup.",
                severity="warning",
            )
            return
        self._set_busy(True)
        self._preflight(request)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for control in self.query("Button, Input, Select, Checkbox"):
            control.disabled = busy and control.id != "log-step"

    @work(thread=True, group="create-preflight")
    def _preflight(self, request: CreateRequest) -> None:
        try:
            self.backend.validate_creation(request)
        except Exception as error:
            self.app.call_from_thread(self._refused, str(error))
            return
        self.app.call_from_thread(self._confirm, request)

    def _refused(self, error: str) -> None:
        self._set_busy(False)
        self._setup_view().release_creation()
        self.query_one(OperationPanel).query_one(".summary", Label).update(
            Text(error, style="red")
        )
        self.notify(error, severity="error", title="Creation refused")

    def _confirm(self, request: CreateRequest) -> None:
        summary = Table.grid(padding=(0, 2))
        summary.add_column(style="dim")
        summary.add_column()
        summary.add_row("template", Text(request.template))
        summary.add_row("destination", Text(str(request.destination)))
        for key, value in request.answers:
            summary.add_row(
                Text(key),
                Text(
                    "yes" if value is True else "no" if value is False else str(value)
                ),
            )
        if request.setup:
            summary.add_row(
                "setup", "environment, dependencies, Git and declared hooks"
            )
            if dict(request.answers).get("with_vscode", True):
                summary.add_row("editor", "VS Code settings")

        def answered(confirmed: bool | None) -> None:
            if not confirmed:
                self._set_busy(False)
                self._setup_view().release_creation()
                return
            self._confirmed_request = request
            panel = self.query_one(OperationPanel)
            panel.prepare_creation(CREATION_STEPS)
            panel.run_creation(request, self.backend.create_project)

        question = (
            "Create this project, then run setup?"
            if request.setup
            else "Create this project?"
        )
        self.app.push_screen(ConfirmScreen(question, summary), answered)

    @on(OperationPanel.Created)
    def _created(self, event: OperationPanel.Created) -> None:
        event.stop()
        request = self._confirmed_request
        self._confirmed_request = None
        self._set_busy(False)
        if request is None or not request.setup or not event.result.success:
            self._setup_view().release_creation()
            return
        setup = SetupRequest(
            path=request.destination,
            project_type=event.result.project_type or request.template,
            virtual_env=request.template == "python",
            install_deps=True,
            setup_git_hooks=True,
            setup_vscode=bool(dict(request.answers).get("with_vscode", True)),
            template_answers=request.answers,
        )
        self._setup_view().start_created(setup)
        show = getattr(self.app, "show", None)
        if show is not None:
            show("setup")

    def action_toggle_log(self) -> None:
        panel = self.query_one(OperationPanel)
        panel.toggle_class("-log-expanded")
        panel.reveal()
