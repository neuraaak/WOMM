"""Runtime diagnostic, the `womm doctor` command as a view."""

from __future__ import annotations

from dataclasses import dataclass

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Label, LoadingIndicator

from ...shared.results.doctor_results import DoctorResult
from .base import View
from .marks import mark


@dataclass(frozen=True)
class Check:
    """One line of the diagnostic."""

    name: str
    state: str
    short: str
    detail: str


def doctor_checks(result: DoctorResult) -> list[Check]:
    """Turn a diagnostic into checks, ``ok`` or ``warning`` or ``failed``."""
    context = result.context_menu_status
    context_ok = not context.startswith("unavailable")
    writable = "writable" if result.data_dir_writable else "read-only"
    return [
        Check("WOMM", "ok", result.version, result.version),
        Check(
            "Executable",
            "ok" if result.executable else "failed",
            result.executable or "not found",
            result.executable or "not found",
        ),
        Check(
            "Data directory",
            "ok" if result.data_dir_writable else "failed",
            writable,
            f"{result.data_dir} · {writable}",
        ),
        Check(
            "On PATH",
            "ok" if result.path_command else "warning",
            "found" if result.path_command else "not found",
            result.path_command or "not found · womm path add fixes it",
        ),
        Check(
            "Context menu",
            "ok" if context_ok else "warning",
            context.split(" (")[0],
            context,
        ),
    ]


class DoctorView(View):
    """Show the runtime diagnostic in a table, re-run on demand."""

    TITLE = "Doctor"
    DESCRIPTION = "nothing is changed · r re-runs"

    def compose(self) -> ComposeResult:
        with Horizontal(classes="title-row"):
            yield Label(self.TITLE, classes="view-title")
            yield Label(self.DESCRIPTION, classes="view-description")
        yield LoadingIndicator()
        table: DataTable[str | Text] = DataTable(cursor_type="row", zebra_stripes=True)
        table.add_column("", width=1)
        table.add_columns("Check", "Detail")
        yield table
        with Horizontal(classes="row", id="path-warning"):
            yield Label("▲ womm is not on PATH", classes="alert")
            yield Button("Open PATH", id="open-path", compact=True)

    def on_mount(self) -> None:
        self.query_one("#path-warning").display = False
        self.action_refresh()

    def action_refresh(self) -> None:
        """Run the diagnostic again, off the UI thread."""
        self.query_one(LoadingIndicator).display = True
        self._diagnose()

    @on(Button.Pressed, "#open-path")
    def _open_path(self) -> None:
        show = getattr(self.app, "show", None)
        if show is not None:
            show("path")

    @work(thread=True, exclusive=True)
    def _diagnose(self) -> None:
        result = self.backend.diagnose()
        self.app.call_from_thread(self._show, result)

    def _show(self, result: DoctorResult) -> None:
        table = self.query_one(DataTable)
        table.clear()
        for check in doctor_checks(result):
            table.add_row(mark(check.state), check.name, check.detail)
        self.query_one("#path-warning").display = result.path_command is None
        self.query_one(LoadingIndicator).display = False
