"""Overview: runtime, toolchain and the current directory at a glance."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Grid, Horizontal
from textual.widgets import Label, Static

from ...shared.results.dependency_results import DependencyCheckResult
from ...shared.results.doctor_results import DoctorResult
from ...shared.results.project_results import ProjectDetectionResult
from ..widgets.logo import logo
from .base import View
from .doctor import doctor_checks
from .marks import mark

# Files that tell what a directory holds, in display order.
_MARKERS = (
    ("pyproject.toml", "pyproject.toml"),
    ("package.json", "package.json"),
    ("uv.lock", "uv.lock"),
    (".venv", ".venv"),
    (".pre-commit-config.yaml", "pre-commit"),
    (".womm-template.json", "WOMM template"),
)


class HomeView(View):
    """Runtime and toolchain cards, then what the current directory holds."""

    TITLE = "Works On My Machine"
    DESCRIPTION = "development tools for Python and JavaScript"

    def compose(self) -> ComposeResult:
        with Horizontal(id="home-header"):
            yield Static(logo(), id="logo")
            with Horizontal(classes="title-row"):
                yield Label(self.TITLE, classes="view-title")
                yield Label(self.DESCRIPTION, classes="view-description")
        with Grid(id="cards"):
            yield Static("checking…", id="card-runtime", classes="card")
            yield Static("probing…", id="card-toolchain", classes="card")
        yield Static("detecting…", id="card-directory", classes="card -muted")
        yield Label(
            "Every view is also a command: womm --help lists them.",
            classes="view-description hint",
        )

    def on_mount(self) -> None:
        self.query_one("#card-runtime").border_title = "Runtime"
        self.query_one("#card-runtime").border_subtitle = "doctor"
        self.query_one("#card-toolchain").border_title = "Toolchain"
        self.query_one("#card-toolchain").border_subtitle = "deps"
        self.query_one("#card-directory").border_title = "This directory"
        self._load()

    @work(thread=True)
    def _load(self) -> None:
        call = self.app.call_from_thread
        call(self._show_doctor, self.backend.diagnose())
        call(self._show_directory, self.backend.detect_project(self.backend.cwd))
        call(self._show_toolchain, self.backend.check_dependencies(True))

    def _show_doctor(self, result: DoctorResult) -> None:
        table = Table.grid(padding=(0, 1), expand=True)
        table.add_column(width=1, no_wrap=True)
        table.add_column(width=15, no_wrap=True)
        table.add_column(style="dim", no_wrap=True, overflow="ellipsis", ratio=1)
        warnings = 0
        for check in doctor_checks(result):
            table.add_row(mark(check.state), check.name, check.short)
            warnings += check.state != "ok"
        self.query_one("#card-runtime", Static).update(table)
        set_alerts = getattr(self.app, "set_alerts", None)
        if set_alerts is not None:
            set_alerts(warnings)

    def _show_toolchain(self, result: DependencyCheckResult) -> None:
        entries = [*result.runtime, *result.package_managers]
        table = Table.grid(padding=(0, 1))
        for _ in range(2):
            table.add_column(width=1)
            table.add_column(width=7, no_wrap=True)
            table.add_column(width=10, style="dim", no_wrap=True)
        cells: list[Text | str] = []
        for entry in entries:
            state = "ok" if entry.available else "failed"
            version = entry.version or ("found" if entry.available else "missing")
            cells += [mark(state), entry.name, version]
        cells += [""] * (-len(cells) % 6)
        for start in range(0, len(cells), 6):
            table.add_row(*cells[start : start + 6])
        self.query_one("#card-toolchain", Static).update(table)

    def _show_directory(self, result: ProjectDetectionResult) -> None:
        found = set(result.detected_files or [])
        table = Table.grid(padding=(0, 2))
        table.add_column(style="dim", width=11)
        table.add_column()
        kind = (
            result.project_type
            if result.project_type != "unknown"
            else "no project detected"
        )
        table.add_row("path", str(self.backend.cwd))
        table.add_row("project", kind)
        markers = Text()
        for name, label in _MARKERS:
            if name in found:
                markers.append("✔ ", style="green").append(label + "   ")
        table.add_row(
            "found", markers if markers else Text("nothing WOMM knows", style="dim")
        )
        self.query_one("#card-directory", Static).update(table)
