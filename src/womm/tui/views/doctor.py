"""Runtime diagnostic, the `womm doctor` command as a view."""

from __future__ import annotations

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.widgets import DataTable, Label, LoadingIndicator

from ...shared.results.doctor_results import DoctorResult
from .base import View


def doctor_rows(result: DoctorResult) -> list[tuple[str, Text, str]]:
    """Turn a diagnostic into ``(check, status, detail)`` rows."""

    def status(ok: bool, warn: bool = False) -> Text:
        if ok:
            return Text("✔ ok", style="bold green")
        if warn:
            return Text("▲ check", style="bold yellow")
        return Text("✘ failed", style="bold red")

    context = result.context_menu_status
    return [
        ("WOMM version", status(True), result.version),
        ("Executable", status(bool(result.executable)), result.executable),
        (
            "Data directory",
            status(result.data_dir_writable),
            f"{result.data_dir} ({'writable' if result.data_dir_writable else 'read-only'})",
        ),
        (
            "womm on PATH",
            status(result.path_command is not None, warn=True),
            result.path_command or "not found: run `womm path add`",
        ),
        (
            "Context menu",
            status(not context.startswith("unavailable"), warn=True),
            context,
        ),
    ]


class DoctorView(View):
    """Show the runtime diagnostic in a table, re-run on demand."""

    TITLE = "Doctor"
    DESCRIPTION = "Report the installed runtime without changing anything."

    def compose(self) -> ComposeResult:
        yield Label(self.TITLE, classes="view-title")
        yield Label(self.DESCRIPTION, classes="view-description")
        yield LoadingIndicator()
        table: DataTable[str | Text] = DataTable(cursor_type="row", zebra_stripes=True)
        table.add_columns("Check", "Status", "Detail")
        yield table

    def on_mount(self) -> None:
        self.action_refresh()

    def action_refresh(self) -> None:
        """Run the diagnostic again, off the UI thread."""
        self.query_one(LoadingIndicator).display = True
        self._diagnose()

    @work(thread=True, exclusive=True)
    def _diagnose(self) -> None:
        result = self.backend.diagnose()
        self.app.call_from_thread(self._show, result)

    def _show(self, result: DoctorResult) -> None:
        table = self.query_one(DataTable)
        table.clear()
        for row in doctor_rows(result):
            table.add_row(*row)
        self.query_one(LoadingIndicator).display = False
