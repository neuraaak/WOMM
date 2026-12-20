"""Project creation, `womm create` as a view."""

from __future__ import annotations

from rich.table import Table
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Checkbox, Input, Label, Select

from ..demo import DemoPlan, create_plan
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
    """Pick a template, answer all its questions on one screen, create."""

    TITLE = "Create project"
    DESCRIPTION = "questions read from the template's copier.yml"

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
        self.query_one(OperationPanel).load(self._plan())

    @on(Select.Changed, "#template")
    async def _template_changed(self, event: Select.Changed) -> None:
        holder = self.query_one("#questions", VerticalScroll)
        await holder.remove_children()
        await holder.mount(
            TemplateForm(self.backend.template_questions(str(event.value)))
        )
        self.query_one(OperationPanel).load(self._plan())

    @on(Button.Pressed, "#create")
    def action_run(self) -> None:
        """Confirm the answers in a dialog, then play the create plan."""
        form = self.query_one(TemplateForm)
        refused = form.invalid()
        if refused:
            self.notify(
                f"Fix: {', '.join(refused)}", severity="error", title="Invalid answers"
            )
            return

        summary = Table.grid(padding=(0, 2))
        summary.add_column(style="dim")
        summary.add_column()
        summary.add_row("template", self._template())
        summary.add_row("destination", self._destination())
        for key, value in form.answers().items():
            summary.add_row(
                key, "yes" if value is True else "no" if value is False else str(value)
            )

        then_setup = self.query_one("#then-setup", Checkbox).value
        question = (
            "Create this project, then run setup?"
            if then_setup
            else "Create this project?"
        )

        def answered(confirmed: bool | None) -> None:
            if confirmed:
                self.query_one(OperationPanel).run(
                    self._plan(), self.backend.demo_speed
                )

        self.app.push_screen(ConfirmScreen(question, summary), answered)

    @on(OperationPanel.Finished)
    def _created(self, event: OperationPanel.Finished) -> None:
        if event.failed or not self.query_one("#then-setup", Checkbox).value:
            return
        setup = self.app.query_one("#setup", SetupView)
        setup.set_path(self._destination())
        show = getattr(self.app, "show", None)
        if show is not None:
            show("setup")
        setup.action_run()

    def _template(self) -> str:
        return str(self.query_one("#template", Select).value)

    def _destination(self) -> str:
        return self.query_one("#destination", Input).value or "."

    def _plan(self) -> DemoPlan:
        return create_plan(self._template(), self._destination())
