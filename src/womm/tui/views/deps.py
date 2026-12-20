"""Runtime and package manager probe, `womm deps` as a view."""

from __future__ import annotations

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.widgets import Checkbox, DataTable, Label, LoadingIndicator

from ...shared.results.dependency_results import DependencyCheckResult
from .base import View


class DepsView(View):
    """List every runtime and package manager WOMM relies on."""

    TITLE = "Dependencies"
    DESCRIPTION = "Runtimes and package managers found on this machine."

    def compose(self) -> ComposeResult:
        yield Label(self.TITLE, classes="view-title")
        yield Label(self.DESCRIPTION, classes="view-description")
        yield Checkbox("Detect versions (slower: runs each tool)", id="versions")
        yield LoadingIndicator()
        table: DataTable[str | Text] = DataTable(cursor_type="row", zebra_stripes=True)
        table.add_columns("Kind", "Tool", "Status", "Version", "Path")
        yield table

    def on_mount(self) -> None:
        self.action_refresh()

    @on(Checkbox.Changed, "#versions")
    def _versions_changed(self) -> None:
        self.action_refresh()

    def action_refresh(self) -> None:
        """Probe again, with versions when the switch is on."""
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
            ("package manager", result.package_managers),
        ):
            for entry in entries:
                status = (
                    Text("✔ found", style="bold green")
                    if entry.available
                    else Text("✘ missing", style="bold red")
                )
                table.add_row(
                    kind, entry.name, status, entry.version or "–", entry.path or "–"
                )
        self.query_one(LoadingIndicator).display = False
