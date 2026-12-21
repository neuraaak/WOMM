"""Runtime and package manager probe, `womm deps` as a view."""

from __future__ import annotations

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Checkbox, DataTable, Label, LoadingIndicator

from ...shared.results.dependency_results import DependencyCheckResult
from .base import View
from .marks import mark


class DepsView(View):
    """List every runtime and package manager WOMM relies on."""

    TITLE = "Dependencies"
    DESCRIPTION = "runtimes and package managers on this machine"

    def compose(self) -> ComposeResult:
        with Horizontal(classes="title-row"):
            yield Label(self.TITLE, classes="view-title")
            yield Label(self.DESCRIPTION, classes="view-description")
            yield Label("", classes="spacer")
            yield Checkbox("versions (runs each tool)", value=True, id="versions")
        yield LoadingIndicator()
        table: DataTable[str | Text] = DataTable(cursor_type="row", zebra_stripes=True)
        table.add_column("", width=1)
        table.add_columns("Tool", "Version", "Kind", "Path")
        yield table

    def on_mount(self) -> None:
        self.action_refresh()

    @on(Checkbox.Changed, "#versions")
    def _versions_changed(self) -> None:
        self.action_refresh()

    def action_refresh(self) -> None:
        """Probe again, with versions when the box is checked."""
        self.query_one(LoadingIndicator).display = True
        self._probe(self.query_one("#versions", Checkbox).value)

    @work(thread=True, exclusive=True)
    def _probe(self, detect_versions: bool) -> None:
        result = self.backend.check_dependencies(detect_versions)
        self.app.call_from_thread(self._show, result)

    def _show(self, result: DependencyCheckResult) -> None:
        table = self.query_one(DataTable)
        table.clear()
        for kind, entries in (
            ("runtime", result.runtime),
            ("manager", result.package_managers),
        ):
            for entry in entries:
                table.add_row(
                    mark("ok" if entry.available else "failed"),
                    entry.name,
                    entry.version or ("–" if entry.available else "missing"),
                    kind,
                    entry.path or "–",
                )
        self.query_one(LoadingIndicator).display = False
