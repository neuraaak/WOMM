"""Project creation, `womm create` as a view."""

from __future__ import annotations

from rich.table import Table
from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input, Label, Select

from ..demo import create_plan
from ..widgets.confirm import ConfirmScreen
from ..widgets.operation import OperationPanel
from ..widgets.template_form import TemplateForm
from .base import View

_TEMPLATES = [("Python", "python"), ("JavaScript", "javascript")]


class CreateView(View):
    """Pick a template, answer all its questions on one screen, create."""

    TITLE = "Create project"
    DESCRIPTION = "Render an official template into a new directory."

    def compose(self) -> ComposeResult:
        yield Label(self.TITLE, classes="view-title")
        yield Label(self.DESCRIPTION, classes="view-description")
        with Horizontal(classes="split"):
            with Vertical(classes="form wide"):
                with Horizontal(classes="inline"):
                    with Vertical():
                        yield Label("Template", classes="field-label")
                        yield Select(
                            _TEMPLATES,
                            value="python",
                            allow_blank=False,
                            id="template",
                            compact=True,
                        )
                    with Vertical():
                        yield Label("Destination", classes="field-label")
                        yield Input(
                            value="./my-project", id="destination", compact=True
                        )
                yield Label("Template questions", classes="field-label")
                yield VerticalScroll(
                    TemplateForm(self.backend.template_questions("python")),
                    id="questions",
                )
                yield Button("Create (demo)", variant="primary", id="create")
            yield OperationPanel(id="operation")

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
            summary.add_row(key, str(value))

        def answered(confirmed: bool | None) -> None:
            if confirmed:
                self.query_one(OperationPanel).run(
                    self._plan(), self.backend.demo_speed
                )

        self.app.push_screen(ConfirmScreen("Create this project?", summary), answered)

    def _template(self) -> str:
        return str(self.query_one("#template", Select).value)

    def _destination(self) -> str:
        return self.query_one("#destination", Input).value or "."

    def _plan(self):  # noqa: ANN202 - DemoPlan
        return create_plan(self._template(), self._destination())
