"""Template inventory, version history and confirmed catalog operations."""

from __future__ import annotations

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    Label,
    LoadingIndicator,
    Log,
    RichLog,
    Select,
    SelectionList,
    Static,
)

from ...shared.models.template_source import TemplateEntry
from ...shared.results.base import BaseResult
from ...shared.results.template_results import TemplateInitResult, TemplateUpdateResult
from ...ui.common.terminal_size import MIN_HEIGHT, MIN_WIDTH, SIZE_HINT, allow_submit
from ..template_backend import TemplatePlan, TemplateRequest
from .base import View
from .setup import path_autocomplete


class TemplateConfirmation(ModalScreen[tuple[str, ...] | None]):
    BINDINGS = [("escape", "cancel", "Cancel"), ("y", "confirm", "Confirm")]
    DEFAULT_CSS = """
    TemplateConfirmation { align: center middle; }
    TemplateConfirmation > Vertical { width: 90%; max-width: 120;
        height: 90%; border: thick $primary; padding: 0 1; background: $panel; }
    TemplateConfirmation VerticalScroll { height: auto; max-height: 45%; }
    TemplateConfirmation #template-diff { height: 1fr; min-height: 3; border: solid $primary 35%; }
    TemplateConfirmation Static { height: auto; margin-bottom: 1; }
    TemplateConfirmation SelectionList { height: auto; max-height: 10; }
    TemplateConfirmation Horizontal { height: auto; margin-top: 1; }
    TemplateConfirmation Button { margin-right: 1; }
    TemplateConfirmation > .modal-size-warning { display: none; height: auto; max-width: 90%; }
    TemplateConfirmation.-too-small { background: $background; }
    TemplateConfirmation.-too-small > Vertical { display: none; }
    TemplateConfirmation.-too-small > .modal-size-warning { display: block; }
    """

    def __init__(self, plan: TemplatePlan) -> None:
        super().__init__()
        self.plan = plan

    def compose(self) -> ComposeResult:
        yield Label(SIZE_HINT, classes="modal-size-warning")
        with Vertical():
            with VerticalScroll():
                yield Static(Text(self.plan.summary))
                if self.plan.update is not None and self.plan.update.questions():
                    yield Label(
                        "Optional: take the project's version of selected files"
                    )
                    yield SelectionList(
                        *[
                            (
                                Text(f"{change.kind}: {change.source}"),
                                str(change.source),
                            )
                            for change in self.plan.update.questions()
                        ],
                        id="template-decisions",
                    )
            if self.plan.diff:
                yield Log(auto_scroll=False, highlight=False, id="template-diff")
            with Horizontal():
                yield Button("Cancel", id="template-cancel")
                yield Button("Confirm", variant="primary", id="template-confirm")

    def on_mount(self) -> None:
        if self.plan.diff:
            # Log draws the visible rows only and measures long lines in a
            # worker, instead of wrapping/layouting the entire diff in Static.
            self.query_one("#template-diff", Log).write_lines(
                self.plan.diff.splitlines()
            )

    def on_resize(self, event: Resize) -> None:
        self.set_class(
            event.size.width < MIN_WIDTH or event.size.height < MIN_HEIGHT, "-too-small"
        )

    @on(Button.Pressed, "#template-cancel")
    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#template-confirm")
    def action_confirm(self) -> None:
        if not allow_submit(self.app):
            return
        decisions = self.query(SelectionList)
        self.dismiss(tuple(decisions.first().selected) if decisions else ())


class TemplatesView(View):
    TITLE = "Templates"
    DEFAULT_CSS = """
    TemplatesView .template-toolbar { height: 1; margin-bottom: 1; }
    TemplatesView .template-toolbar Select { width: 22; margin: 0 1; }
    TemplatesView Input { margin-bottom: 1; }
    TemplatesView DataTable { height: 8; }
    TemplatesView RichLog { height: 1fr; min-height: 6; }
    TemplatesView #template-publish { margin-bottom: 1; }
    TemplatesView #template-status { height: auto; }
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._busy = False
        self._generation = 0
        self._entries: tuple[TemplateEntry, ...] = ()

    def compose(self) -> ComposeResult:
        with Horizontal(classes="template-toolbar"):
            yield Label("Templates", classes="view-title")
            yield Select(
                [
                    (label, label.lower())
                    for label in (
                        "List",
                        "Show",
                        "Add",
                        "Remove",
                        "Rollback",
                        "Update",
                        "Init",
                    )
                ],
                value="list",
                allow_blank=False,
                compact=True,
                id="template-action",
            )
            yield Button("Run  ^r", variant="primary", id="template-run", compact=True)
            yield Button("Refresh  r", id="template-refresh", compact=True)
        yield Input(
            placeholder="Identifier (or template directory for update)",
            compact=True,
            id="template-target",
        )
        source = Input(
            placeholder="Source directory (optional for update/init)",
            compact=True,
            id="template-source",
        )
        yield source
        destination = Input(
            placeholder="New or empty destination directory",
            compact=True,
            id="template-destination",
        )
        yield destination
        yield Input(
            placeholder="Stored version vN (blank: previous version)",
            compact=True,
            id="template-version",
        )
        project = Input(
            placeholder="Project to update from (optional)",
            compact=True,
            id="template-project",
        )
        yield project
        yield Input(
            value="my-template",
            placeholder="Template name",
            compact=True,
            id="template-name",
        )
        yield Input(
            value="A Copier template",
            placeholder="Description",
            compact=True,
            id="template-description",
        )
        yield Input(
            placeholder="Extraction exclusions, comma-separated",
            compact=True,
            id="template-excludes",
        )
        yield Checkbox(
            "Refresh WOMM's catalog copy after update",
            value=True,
            id="template-publish",
        )
        yield DataTable(cursor_type="row", zebra_stripes=True)
        yield RichLog(wrap=True, markup=False, max_lines=3000)
        yield Label("Loading…", id="template-status")
        yield LoadingIndicator(id="template-working")
        for widget in (source, destination, project):
            yield path_autocomplete(widget)

    def on_mount(self) -> None:
        self.query_one(DataTable).add_columns(
            "Identifier", "Version", "Stored", "Description"
        )
        self._fields()
        self.query_one("#template-working").display = False
        self.action_refresh()

    @on(Select.Changed, "#template-action")
    def _fields(self) -> None:
        action = self.query_one("#template-action", Select).value
        visible = {
            "target": action not in ("list", "init"),
            "source": action in ("add", "update", "init"),
            "destination": action == "init",
            "version": action == "rollback",
            "project": action == "update",
            "name": action == "init",
            "description": action == "init",
            "excludes": action == "init",
            "publish": action == "update",
        }
        for name, show in visible.items():
            self.query_one(f"#template-{name}").display = show
        self.query_one("#template-run", Button).label = (
            "Run  ^r" if action in ("list", "show") else "Preview  ^r"
        )

    @on(Button.Pressed, "#template-refresh")
    def action_refresh(self) -> None:
        if self._busy:
            return
        self._generation += 1
        self._read("", self._generation)

    @work(thread=True, exclusive=True, group="template-read")
    def _read(self, target: str, generation: int) -> None:
        try:
            entries = self.backend.template_actions.list()
            detail = self.backend.template_actions.show(target) if target else None
            self.app.call_from_thread(self._loaded, entries, detail, generation)
        except Exception as error:
            self.app.call_from_thread(self._read_failed, str(error), generation)

    def _read_failed(self, error: str, generation: int) -> None:
        if generation == self._generation and not self._busy:
            self.query_one("#template-status", Label).update(Text(error, style="red"))

    def _loaded(
        self,
        entries: tuple[TemplateEntry, ...],
        detail: TemplateEntry | None,
        generation: int,
    ) -> None:
        if self._busy or generation != self._generation:
            return
        self._entries = entries
        table = self.query_one(DataTable)
        table.clear()
        for index, entry in enumerate(entries):
            table.add_row(
                Text(entry.qualified_id),
                Text(entry.version),
                Text(f"v{entry.store_version}" if entry.store_version else "—"),
                Text(entry.description),
                key=str(index),
            )
        self.query_one("#template-status", Label).update(
            Text(f"{len(entries)} templates")
        )
        if detail:
            self._details(detail)

    def _details(self, entry: TemplateEntry) -> None:
        log = self.query_one(RichLog)
        log.clear()
        for line in (
            entry.qualified_id,
            entry.description,
            f"Source: {entry.source}",
            f"Copied from: {entry.copied_from or '—'}",
        ):
            log.write(Text(line))
        for version in entry.store_history:
            log.write(
                Text(
                    f"{'*' if version.number == entry.store_version else ' '} v{version.number} · {version.template_version} · {version.created}"
                )
            )

    @on(DataTable.RowSelected)
    def _selected(self, event: DataTable.RowSelected) -> None:
        if not self._busy and event.row_key.value is not None:
            entry = self._entries[int(event.row_key.value)]
            self.query_one("#template-target", Input).value = entry.qualified_id
            self._details(entry)

    def _request(self) -> TemplateRequest:
        def value(name: str) -> str:
            return self.query_one(f"#template-{name}", Input).value.strip()

        return TemplateRequest(
            action=str(self.query_one("#template-action", Select).value),
            target=value("target"),
            source=value("source"),
            destination=value("destination"),
            version=value("version"),
            project=value("project"),
            name=value("name"),
            description=value("description"),
            excludes=tuple(
                part.strip() for part in value("excludes").split(",") if part.strip()
            ),
            publish=self.query_one("#template-publish", Checkbox).value,
        )

    @on(Button.Pressed, "#template-run")
    def action_run(self) -> None:
        if self._busy:
            return
        request = self._request()
        if request.action in ("list", "show"):
            self._generation += 1
            self._read(
                request.target if request.action == "show" else "", self._generation
            )
            return
        self._generation += 1
        self._set_busy(True)
        self.query_one("#template-status", Label).update("Preparing preview…")
        self._preview(request)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.query_one("#template-working").display = busy
        for control in self.query("Button, Input, Select, Checkbox"):
            control.disabled = busy

    @work(thread=True, group="template-preview")
    def _preview(self, request: TemplateRequest) -> None:
        try:
            plan = self.backend.template_actions.preview(request)
            self.app.call_from_thread(self._confirm, plan)
        except Exception as error:
            self.app.call_from_thread(
                self._finished, BaseResult(False, error=str(error))
            )

    def _confirm(self, plan: TemplatePlan) -> None:
        self.query_one("#template-working").display = False
        self.query_one("#template-status", Label).update("Preview ready")

        def answer(selected: tuple[str, ...] | None) -> None:
            if selected is None:
                self._set_busy(False)
                self.query_one("#template-status", Label).update("Preview cancelled")
            else:
                self.query_one("#template-working").display = True
                self.query_one("#template-status", Label).update(
                    "Applying confirmed changes…"
                )
                self._apply(plan, selected)

        self.app.push_screen(TemplateConfirmation(plan), answer)

    @work(thread=True, group="template-apply")
    def _apply(self, plan: TemplatePlan, selected: tuple[str, ...]) -> None:
        try:
            result = self.backend.template_actions.apply(plan, selected)
        except Exception as error:
            result = BaseResult(False, error=str(error))
        self.app.call_from_thread(self._finished, result)

    def _finished(self, result: BaseResult) -> None:
        self._set_busy(False)
        message = result.message if result.success else result.error
        log = self.query_one(RichLog)
        log.write(Text(message, style="green" if result.success else "red"))
        for warning in getattr(result, "warnings", None) or []:
            log.write(Text(warning, style="yellow"))
        if isinstance(result, TemplateInitResult) and result.extraction is not None:
            report = result.extraction
            log.write(
                Text(
                    f"Extracted from the project: {len(report.copied)} copied · {len(report.transformed)} transformed · {len(report.excluded)} excluded"
                )
            )
            for warning in report.warnings:
                log.write(Text(warning, style="yellow"))
            if report.residuals:
                log.write(
                    Text(
                        f"{len(report.residuals)} lines still mention the project name",
                        style="yellow",
                    )
                )
            log.write(
                Text(
                    "Name replacement is heuristic: review the template before sharing it",
                    style="yellow",
                )
            )
        if isinstance(result, TemplateUpdateResult):
            if result.store_error:
                log.write(
                    Text(
                        f"Template updated; store refresh failed: {result.store_error}",
                        style="yellow",
                    )
                )
            if result.outcome:
                log.write(
                    Text(
                        f"Written: {len(result.outcome.written)} · removed: {len(result.outcome.removed)} · pending: {len(result.outcome.pending)}"
                    )
                )
        self.query_one("#template-status", Label).update(Text(message))
        if result.success:
            self.action_refresh()
