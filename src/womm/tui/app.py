#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# APP - The WOMM Textual application
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The WOMM Textual application.

A sidebar lists every command group; the main area shows the view of the
selected one. Every view is also reachable from the command palette
(ctrl+p), so the keyboard alone gets anywhere.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import logging
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from functools import partial

# Third-party imports
from textual import on
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.screen import Screen
from textual.theme import Theme
from textual.widgets import ContentSwitcher, Footer, Header, OptionList
from textual.widgets.option_list import Option

# Local imports
from .backend import Backend
from .views import CreateView, DepsView, DoctorView, HomeView, PlannedView, SetupView
from .views.base import View

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

# The cyan of the CLI banner, as a Textual theme.
WOMM_THEME = Theme(
    name="womm",
    primary="#22b8cf",
    secondary="#4dabf7",
    accent="#ffa94d",
    success="#51cf66",
    warning="#fcc419",
    error="#ff6b6b",
    background="#0f1419",
    surface="#151c23",
    panel="#1b242d",
    dark=True,
)

_PATH_PLAN = """
`womm path` edits the user PATH: a defect here loses data.

- **Before/after diff** of the PATH entries, side by side, before writing.
- **Backups** in a table (`DataTable`), restore with a confirm dialog.
- Entries that do not exist on disk flagged in yellow.
"""

_CONTEXT_PLAN = """
`womm context` writes the Windows registry (Explorer context menu).

- **Tree** of the entries by context (directory, background).
- Register form: script picker, icon, label, live preview of the menu.
- Backup/restore as for PATH. Hidden on platforms without the registry.
"""

_TEMPLATES_PLAN = """
`womm template` manages the template store.

- Store list with source (official, user), version and update status.
- **Diff preview** of `setup --update` before applying it.
"""

# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class _RecordKeeper(logging.Handler):
    """Append every log record to a bounded queue."""

    def __init__(self, records: deque[logging.LogRecord]) -> None:
        super().__init__()
        self.records = records

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@dataclass(frozen=True)
class Destination:
    """A sidebar entry and the view it opens."""

    id: str
    label: str
    group: str
    help: str


DESTINATIONS = (
    Destination("home", "Overview", "", "Status of this machine and the shortcuts"),
    Destination("create", "Create", "Project", "Render a template into a new project"),
    Destination("setup", "Setup", "Project", "Prepare an existing project"),
    Destination("templates", "Templates", "Project", "Template store (planned)"),
    Destination("doctor", "Doctor", "System", "Runtime diagnostic"),
    Destination("deps", "Dependencies", "System", "Runtimes and package managers"),
    Destination("path", "PATH", "System", "User PATH (planned)"),
    Destination("context", "Context menu", "System", "Windows context menu (planned)"),
)


class WommApp(App[None]):
    """Sidebar navigation over one view per WOMM command group."""

    TITLE = "WOMM"
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("ctrl+b", "toggle_sidebar", "Sidebar"),
        Binding("ctrl+r", "run_view", "Run"),
        Binding("r", "refresh_view", "Re-run"),
    ]

    def __init__(self, backend: Backend | None = None) -> None:
        super().__init__()
        self.backend = backend or Backend()
        self.sub_title = f"Works On My Machine {self.backend.version}"
        # The interfaces log through `logging`, from worker threads where
        # Textual's own handler falls back to stderr and garbles the screen.
        # Keep the records instead (an activity panel can show them later).
        # Set before the views mount, since their workers start on mount.
        self.log_records: deque[logging.LogRecord] = deque(maxlen=500)
        womm_logger = logging.getLogger("womm")
        womm_logger.handlers = [_RecordKeeper(self.log_records)]
        womm_logger.propagate = False

    # ------------------------------------------------
    # TEXTUAL HOOKS
    # ------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield OptionList(*self._sidebar_options(), id="sidebar")
            with ContentSwitcher(initial="home", id="main"):
                yield from self._views()
        yield Footer()

    def on_mount(self) -> None:
        self.register_theme(WOMM_THEME)
        self.theme = "womm"
        self.query_one("#sidebar", OptionList).highlighted = 0

    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        """Add every view to the command palette."""
        yield from super().get_system_commands(screen)
        for destination in DESTINATIONS:
            title = (
                f"{destination.group}: {destination.label}"
                if destination.group
                else destination.label
            )
            yield SystemCommand(
                title, destination.help, partial(self.show, destination.id)
            )

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    def show(self, view_id: str) -> None:
        """Open the view ``view_id`` and select it in the sidebar."""
        self.query_one("#main", ContentSwitcher).current = view_id
        sidebar = self.query_one("#sidebar", OptionList)
        sidebar.highlighted = sidebar.get_option_index(view_id)

    @property
    def current_view(self) -> View:
        """The view shown in the main area."""
        switcher = self.query_one("#main", ContentSwitcher)
        return self.query_one(f"#{switcher.current}", View)

    def check_action(
        self,
        action: str,
        parameters: tuple[object, ...],  # noqa: ARG002 - Textual's signature
    ) -> bool | None:
        """Show Run and Re-run only on the views that have them."""
        method = {"run_view": "action_run", "refresh_view": "action_refresh"}.get(
            action
        )
        if method is None:
            return True
        try:
            return hasattr(self.current_view, method)
        except NoMatches:  # views not composed yet
            return False

    def action_run_view(self) -> None:
        """Run the operation of the current view."""
        getattr(self.current_view, "action_run", lambda: None)()

    def action_refresh_view(self) -> None:
        """Run the check of the current view again."""
        getattr(self.current_view, "action_refresh", lambda: None)()

    def action_toggle_sidebar(self) -> None:
        """Show or hide the sidebar."""
        sidebar = self.query_one("#sidebar")
        sidebar.display = not sidebar.display

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    @on(OptionList.OptionHighlighted, "#sidebar")
    def _destination_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option.id is not None:
            self.query_one("#main", ContentSwitcher).current = event.option.id
            self.refresh_bindings()

    @staticmethod
    def _sidebar_options() -> list[Option | None]:
        options: list[Option | None] = []
        group = None
        for destination in DESTINATIONS:
            if destination.group != group:
                group = destination.group
                options.append(None)
                options.append(Option(f"[b dim]{group.upper()}[/]", disabled=True))
            options.append(Option(f"  {destination.label}", id=destination.id))
        return options

    def _views(self) -> list[View]:
        backend = self.backend
        return [
            HomeView(backend, id="home"),
            CreateView(backend, id="create"),
            SetupView(backend, id="setup"),
            PlannedView(
                backend, id="templates", title="Templates", plan=_TEMPLATES_PLAN
            ),
            DoctorView(backend, id="doctor"),
            DepsView(backend, id="deps"),
            PlannedView(backend, id="path", title="PATH", plan=_PATH_PLAN),
            PlannedView(
                backend, id="context", title="Context menu", plan=_CONTEXT_PLAN
            ),
        ]


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["DESTINATIONS", "WOMM_THEME", "WommApp"]
