"""PATH and Windows menu forms, inventory and confirmed operations."""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    Label,
    Select,
    SelectionList,
    Tree,
)

from ...shared.models.machine import (
    MachineActions,
    MachinePlan,
    MachineRequest,
    MachineRow,
)
from ...shared.results.base import BaseResult
from ...ui.common.machine_display import result_rows
from ..widgets.confirm import ConfirmScreen
from .base import View

_READS = {"list", "backup-list", "backup-show", "candidates"}
_COMMON = [
    ("List entries", "list"),
    ("Create backup", "backup-create"),
    ("List backups", "backup-list"),
    ("Show backup", "backup-show"),
    ("Restore backup", "backup-restore"),
]


def preview_table(plan: MachinePlan) -> Group:
    table = Table(expand=True)
    table.add_column("Before", ratio=1)
    table.add_column("After (requested)", ratio=1)
    count = max(len(plan.before), len(plan.after))
    for index in range(count):

        def cell(rows: tuple[MachineRow, ...], position: int = index) -> Text:
            if position >= len(rows):
                return Text("—", style="dim")
            row = rows[position]
            return Text(
                " · ".join(filter(None, (row.group, row.key, row.value, row.detail)))
            )

        table.add_row(cell(plan.before), cell(plan.after))
    return Group(Text(plan.description), table)


class MachineView(View):
    DOMAIN = "path"
    TITLE = "PATH"
    DEFAULT_CSS = """
    MachineView .machine-toolbar { height: 1; margin-bottom: 1; }
    MachineView .machine-toolbar Select { width: 25; margin: 0 1; }
    MachineView .machine-toolbar Button { margin-left: 1; }
    MachineView .machine-fields { height: auto; }
    MachineView .machine-fields Input { margin-bottom: 1; }
    MachineView .context-options { height: auto; margin-bottom: 1; }
    MachineView DataTable, MachineView Tree { height: 1fr; min-height: 6; max-height: 18; }
    MachineView SelectionList { height: 8; }
    MachineView #machine-types { height: 4; }
    MachineView .machine-status { height: auto; margin-top: 1; }
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._busy = False
        self._available = True
        self._generation = 0
        self._rows: tuple[MachineRow, ...] = ()
        self._display_action = "list"

    @property
    def actions(self) -> MachineActions:
        return (
            self.backend.path_actions
            if self.DOMAIN == "path"
            else self.backend.context_actions
        )

    def compose(self) -> ComposeResult:
        options = (
            [("Add directory", "add"), ("Remove directory", "remove")]
            if self.DOMAIN == "path"
            else [
                ("Register script", "register"),
                ("Unregister key", "unregister"),
                ("Quick setup WOMM", "quick-setup"),
                ("Cherry-pick backups", "cherry-pick"),
            ]
        )
        with Horizontal(classes="machine-toolbar"):
            yield Label(self.TITLE, classes="view-title")
            yield Select(
                [*_COMMON, *options],
                value="list",
                allow_blank=False,
                compact=True,
                id="machine-action",
            )
            yield Button("Run  ^r", variant="primary", id="machine-run", compact=True)
            yield Button("Refresh  r", id="machine-refresh", compact=True)
        with Vertical(classes="machine-fields"):
            yield Input(
                placeholder="Directory / backup file name / registry key",
                id="machine-target",
                compact=True,
            )
            yield Input(placeholder="Menu label", id="machine-label", compact=True)
            yield Input(
                value="auto",
                placeholder="Icon path or auto",
                id="machine-icon",
                compact=True,
            )
            with Horizontal(classes="context-options", id="machine-contexts"):
                for name in ("directory", "background", "file", "files", "root"):
                    yield Checkbox(
                        name,
                        value=name in ("directory", "background"),
                        id=f"context-{name}",
                    )
            yield Label("Limit file scopes (optional)", id="machine-filter-label")
            yield SelectionList[str](
                *[
                    (name, name)
                    for name in (
                        "image",
                        "text",
                        "archive",
                        "document",
                        "media",
                        "code",
                    )
                ],
                id="machine-types",
            )
            yield Input(
                placeholder="Extensions, comma-separated (.py, .js)",
                id="machine-extensions",
                compact=True,
            )
        yield SelectionList[str](id="machine-candidates")
        yield DataTable(id="machine-table", cursor_type="row", zebra_stripes=True)
        yield Tree("Context menu", id="machine-tree")
        yield Label("Loading…", id="machine-status", classes="machine-status")

    def on_mount(self) -> None:
        self.query_one(DataTable).add_columns(
            "Group", "Entry / backup", "Status / label", "Detail"
        )
        self._fields()
        self.action_refresh()

    @on(Select.Changed, "#machine-action")
    def _action_changed(self) -> None:
        if self._busy or not self._available:
            return
        self._fields()
        self.action_refresh()

    def _fields(self) -> None:
        action = str(self.query_one("#machine-action", Select).value)
        register = action == "register"
        self.query_one("#machine-run", Button).label = (
            "Run  ^r" if action in _READS else "Preview  ^r"
        )
        self.query_one("#machine-target", Input).placeholder = (
            "Script or executable"
            if register
            else "Backup file name"
            if action.startswith("backup-")
            else "Registry key"
            if action == "unregister"
            else "Directory"
        )
        self.query_one("#machine-target").display = action in {
            "add",
            "remove",
            "register",
            "unregister",
            "backup-show",
            "backup-restore",
        } or (self.DOMAIN == "context" and action == "backup-create")
        for name in ("label", "icon", "contexts"):
            self.query_one(f"#machine-{name}").display = register
        file_scope = register and any(
            self.query_one(f"#context-{name}", Checkbox).value
            for name in ("file", "files")
        )
        self.query_one("#machine-filter-label").display = file_scope
        self.query_one("#machine-types").display = file_scope
        self.query_one("#machine-extensions").display = file_scope
        self.query_one("#machine-candidates", SelectionList).display = (
            action == "cherry-pick"
        )

    @on(Checkbox.Changed)
    def _context_changed(self, event: Checkbox.Changed) -> None:
        if self._busy or event.checkbox.id not in ("context-file", "context-files"):
            return
        if event.value:
            other = "files" if event.checkbox.id == "context-file" else "file"
            self.query_one(f"#context-{other}", Checkbox).value = False
        self._fields()

    def _request(self) -> MachineRequest:
        def value(name: str) -> str:
            return self.query_one(f"#machine-{name}", Input).value.strip()

        def values(name: str) -> tuple[str, ...]:
            return tuple(
                part.strip() for part in value(name).split(",") if part.strip()
            )

        return MachineRequest(
            action=str(self.query_one("#machine-action", Select).value),
            target=value("target"),
            label=value("label"),
            icon=value("icon") or "auto",
            contexts=tuple(
                name
                for name in ("directory", "background", "file", "files", "root")
                if self.query_one(f"#context-{name}", Checkbox).value
            ),
            file_types=tuple(self.query_one("#machine-types", SelectionList).selected)
            if self.query_one("#machine-types").display
            else (),
            extensions=values("extensions")
            if self.query_one("#machine-extensions").display
            else (),
            selected=tuple(
                self.query_one("#machine-candidates", SelectionList).selected
            ),
        )

    @on(Button.Pressed, "#machine-refresh")
    def action_refresh(self) -> None:
        if self._busy or not self._available:
            return
        action = str(self.query_one("#machine-action", Select).value)
        read = (
            "backup-list"
            if action.startswith("backup-")
            else "candidates"
            if action == "cherry-pick"
            else "list"
        )
        self._generation += 1
        self._read(read, "", self._generation)

    @work(thread=True, exclusive=True, group="inventory")
    def _read(self, action: str, target: str, generation: int) -> None:
        try:
            if not self.actions.supported():
                self.app.call_from_thread(self._unsupported)
                return
            result = self.actions.read(action, target)
        except Exception as error:
            result = BaseResult(False, error=str(error))
        self.app.call_from_thread(self._show_result, result, action, generation)

    def _unsupported(self) -> None:
        self._available = False
        self.query_one("#machine-status", Label).update(
            "Context menu management is Windows-specific"
        )
        for control in self.query("Button, Select, Input, Checkbox, SelectionList"):
            control.disabled = True
        self.query_one(Tree).display = False
        self.query_one(DataTable).display = False

    def _show_result(self, result: BaseResult, action: str, generation: int) -> None:
        if generation != self._generation or self._busy:
            return
        status = self.query_one("#machine-status", Label)
        if not result.success:
            status.update(Text(result.error or result.message, style="red"))
            return
        self._display_action = action
        self._rows = result_rows(result)
        table = self.query_one(DataTable)
        table.clear()
        for index, row in enumerate(self._rows):
            table.add_row(
                *(Text(value) for value in (row.group, row.key, row.value, row.detail)),
                key=str(index),
            )
        tree = self.query_one(Tree)
        tree.clear()
        groups = {}
        for row in self._rows:
            if row.group not in groups:
                groups[row.group] = tree.root.add(Text(row.group), expand=True)
            node = groups[row.group].add(
                Text(f"{row.key} · {row.value}"), data=row, expand=True
            )
            if row.detail:
                node.add_leaf(Text(row.detail), data=row)
        tree.root.expand()
        use_tree = self.DOMAIN == "context" and action in {"list", "backup-show"}
        tree.display = use_tree
        table.display = not use_tree
        if action == "candidates":
            candidates = self.query_one("#machine-candidates", SelectionList)
            candidates.clear_options()
            candidates.add_options(
                [(Text(f"{row.key} · {row.value}"), row.key) for row in self._rows]
            )
        status.update(Text(f"{len(self._rows)} entries · {result.message}"))

    @on(DataTable.RowSelected)
    def _row_selected(self, event: DataTable.RowSelected) -> None:
        action = str(self.query_one("#machine-action", Select).value)
        if (
            not self._busy
            and event.row_key.value is not None
            and (self._display_action == "backup-list" or action in ("add", "remove"))
        ):
            self.query_one("#machine-target", Input).value = self._rows[
                int(event.row_key.value)
            ].key

    @on(Tree.NodeSelected)
    def _node_selected(self, event: Tree.NodeSelected) -> None:
        if (
            not self._busy
            and self.query_one("#machine-action", Select).value == "unregister"
            and isinstance(event.node.data, MachineRow)
        ):
            self.query_one("#machine-target", Input).value = event.node.data.key

    @on(Button.Pressed, "#machine-run")
    def action_run(self) -> None:
        if self._busy or not self._available:
            return
        request = self._request()
        if request.action in _READS:
            self._generation += 1
            self._read(request.action, request.target, self._generation)
            return
        self._generation += 1
        self._set_busy(True)
        self._prepare(request)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for control in self.query("Button, Select, Input, Checkbox, SelectionList"):
            control.disabled = busy

    @work(thread=True, group="preview")
    def _prepare(self, request: MachineRequest) -> None:
        try:
            plan = self.actions.preview(request)
        except Exception as error:
            self.app.call_from_thread(
                self._finished, BaseResult(False, error=str(error))
            )
            return
        self.app.call_from_thread(self._confirm, plan)

    def _confirm(self, plan: MachinePlan) -> None:
        def answered(confirmed: bool | None) -> None:
            if confirmed:
                self._apply(plan)
            else:
                self._set_busy(False)

        self.app.push_screen(
            ConfirmScreen("Apply this change?", preview_table(plan)), answered
        )

    @work(thread=True, group="apply")
    def _apply(self, plan: MachinePlan) -> None:
        try:
            result = self.actions.apply(plan)
        except Exception as error:
            result = BaseResult(False, error=str(error))
        self.app.call_from_thread(self._finished, result)

    def _finished(self, result: BaseResult) -> None:
        self._set_busy(False)
        message = (
            (result.error or result.message or "Operation failed")
            if not result.success
            else result.message or "Operation completed"
        )
        self.query_one("#machine-status", Label).update(
            Text(message, style="green" if result.success else "red")
        )
        if result.success:
            self.notify(message)
            self.action_refresh()


class PathView(MachineView):
    DOMAIN = "path"
    TITLE = "PATH"


class ContextView(MachineView):
    DOMAIN = "context"
    TITLE = "Context menu"
