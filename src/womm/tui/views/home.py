"""Welcome view: what `womm` alone prints, plus a live status."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Grid
from textual.widgets import Label, Static

from ...shared.results.dependency_results import DependencyCheckResult
from ...shared.results.doctor_results import DoctorResult
from .base import View
from .doctor import doctor_rows

LOGO = r""" __      _____  __  __ __  __
 \ \    / / _ \|  \/  |  \/  |
  \ \/\/ / (_) | |\/| | |\/| |
   \_/\_/ \___/|_|  |_|_|  |_|"""

SHORTCUTS = (
    ("ctrl+p", "Command palette: every command, by name"),
    ("tab / ⇧tab", "Move between the sidebar and the view"),
    ("ctrl+r", "Run the operation of the view"),
    ("r", "Re-run a check"),
    ("q", "Quit"),
)


class HomeView(View):
    """Logo, version, a status card per check, and the shortcuts."""

    TITLE = "Overview"
    DESCRIPTION = "Works On My Machine: development tools for Python and JavaScript."

    def compose(self) -> ComposeResult:
        yield Static(Text(LOGO), id="logo")
        yield Label(self.DESCRIPTION, classes="view-description")
        with Grid(id="cards"):
            yield Static("Checking the runtime…", id="card-doctor", classes="card")
            yield Static("Probing dependencies…", id="card-deps", classes="card")
            yield Static(self._shortcuts(), id="card-keys", classes="card")

    def on_mount(self) -> None:
        self.query_one("#card-doctor").border_title = "Runtime"
        self.query_one("#card-deps").border_title = "Dependencies"
        self.query_one("#card-keys").border_title = "Keys"
        self._load()

    @work(thread=True)
    def _load(self) -> None:
        doctor = self.backend.diagnose()
        self.app.call_from_thread(self._show_doctor, doctor)
        deps = self.backend.check_dependencies(False)
        self.app.call_from_thread(self._show_deps, deps)

    def _show_doctor(self, result: DoctorResult) -> None:
        table = Table.grid(padding=(0, 1))
        for check, status, _ in doctor_rows(result):
            table.add_row(status, check)
        self.query_one("#card-doctor", Static).update(table)

    def _show_deps(self, result: DependencyCheckResult) -> None:
        entries = [*result.runtime, *result.package_managers]
        found = sum(entry.available for entry in entries)
        text = Text()
        text.append(
            f"{found}/{len(entries)} ",
            style="bold green" if found == len(entries) else "bold yellow",
        )
        text.append("tools found\n\n")
        missing = [entry.name for entry in entries if not entry.available]
        text.append(
            "missing: " + (", ".join(missing) if missing else "none"), style="dim"
        )
        self.query_one("#card-deps", Static).update(text)

    @staticmethod
    def _shortcuts() -> Table:
        table = Table.grid(padding=(0, 2))
        table.add_column(style="bold cyan", no_wrap=True)
        table.add_column(style="dim")
        for key, action in SHORTCUTS:
            table.add_row(key, action)
        return table
