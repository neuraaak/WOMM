#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# APP - The WOMM Textual application
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The WOMM Textual application, laid out for a 120×36 console.

One status line on top (version, where you are, the directory, alerts), a
narrow sidebar whose entries are also the keys 1 to 9, the view of the
selected entry, and the key bindings at the bottom. Every view is also in
the command palette (ctrl+p).
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import logging
import platform
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from functools import partial

# Third-party imports
from textual import on
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.command import CommandPalette
from textual.containers import Horizontal
from textual.css.query import NoMatches
from textual.events import Resize
from textual.geometry import Size
from textual.screen import ModalScreen, Screen
from textual.theme import Theme
from textual.widgets import Button, ContentSwitcher, Footer, Input, Label, OptionList
from textual.widgets.option_list import Option

# Local imports
from ..ui.common.terminal_size import MIN_HEIGHT, MIN_WIDTH, SIZE_HINT, allow_submit
from .backend import Backend
from .views import CreateView, DepsView, DoctorView, HomeView, SetupView
from .views.base import View
from .views.machine import ContextView, PathView
from .views.system import SystemView
from .views.templates import TemplatesView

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
    foreground="#e6edf3",
    background="#0f1419",
    surface="#151c23",
    panel="#1b242d",
    dark=True,
)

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
    """A sidebar entry, its key and the view it opens."""

    id: str
    label: str
    group: str
    help: str

    @property
    def command(self) -> str:
        """Slash shortcut, matching the CLI group name where applicable."""
        return "/template" if self.id == "templates" else f"/{self.id}"

    @property
    def crumb(self) -> str:
        """Where the person is, as shown in the status line."""
        return f"{self.group.title()} › {self.label}" if self.group else self.label


DESTINATIONS = (
    Destination("home", "Overview", "", "Status of this machine and directory"),
    Destination("create", "Create", "PROJECT", "Render a template into a new project"),
    Destination("setup", "Setup", "PROJECT", "Prepare an existing project"),
    Destination(
        "templates", "Templates", "PROJECT", "Template catalog, versions and updates"
    ),
    Destination("doctor", "Doctor", "SYSTEM", "Runtime diagnostic"),
    Destination("deps", "Dependencies", "SYSTEM", "Runtimes and package managers"),
    Destination("path", "PATH", "SYSTEM", "User PATH and backups"),
    Destination(
        "context", "Context menu", "SYSTEM", "Windows context menu and backups"
    ),
    Destination(
        "system", "System info", "SYSTEM", "Machine detection and environment refresh"
    ),
)


def _go_bindings() -> list[Binding]:
    """Keys 1 to 9 open the sidebar entries; the footer shows one hint."""
    bindings = []
    for index, destination in enumerate(DESTINATIONS, start=1):
        bindings.append(
            Binding(
                str(index),
                f"show('{destination.id}')",
                "go to",
                show=index == 1,
                key_display="1-9",
            )
        )
    return bindings


class WommApp(App[None]):
    """Status line, sidebar navigation, one view per command group."""

    TITLE = "WOMM"
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("q", "quit", "quit"),
        Binding("slash", "slash_commands", "commands", key_display="/"),
        *_go_bindings(),
        Binding("ctrl+r", "run_view", "run"),
        Binding("r", "refresh_view", "re-run"),
        Binding("l", "toggle_log", "log"),
        Binding("ctrl+b", "toggle_sidebar", "sidebar", show=False),
    ]

    def __init__(self, backend: Backend | None = None) -> None:
        super().__init__()
        self.backend = backend or Backend()
        self._sidebar_override: bool | None = None
        self._was_narrow: bool | None = None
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
        major = self.backend.version.split(".", 1)[0]
        with Horizontal(id="statusline"):
            yield Label(f" WOMM {major} ", id="brand")
            yield Button("Menu", id="nav-toggle", compact=True)
            yield Label(DESTINATIONS[0].crumb, id="crumb")
            yield Label(self._location(), id="cwd")
            yield Label("", id="alerts")
        yield Label(SIZE_HINT, id="size-warning")
        with Horizontal(id="body"):
            yield OptionList(*self._sidebar_options(), id="sidebar")
            with ContentSwitcher(initial="home", id="main"):
                yield from self._views()
        yield Footer(compact=True)

    def on_mount(self) -> None:
        self.register_theme(WOMM_THEME)
        self.theme = "womm"
        self._apply_layout(self.size)
        self.query_one("#sidebar", OptionList).highlighted = 0

    def on_resize(self, event: Resize) -> None:
        self._apply_layout(event.size)

    def _apply_layout(self, size: Size) -> None:
        narrow = size.width < 100
        if narrow != self._was_narrow:
            self._sidebar_override = None
            self._was_narrow = narrow
        self.set_class(narrow, "-narrow")
        self.set_class(size.height < 30, "-short")
        # The overview still fits without scrolling; narrow, its cards stack.
        self.set_class(size.height >= (30 if narrow else 22), "-logo")
        self.set_class(size.width < MIN_WIDTH or size.height < MIN_HEIGHT, "-too-small")
        sidebar = self.query("#sidebar")
        if sidebar:
            sidebar.first().display = (
                self._sidebar_override
                if self._sidebar_override is not None
                else not narrow
            )

    @on(OptionList.OptionSelected, "#sidebar")
    def _sidebar_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option.id is not None:
            self.show(event.option.id)

    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        """Add every view to the command palette."""
        yield from super().get_system_commands(screen)
        for destination in DESTINATIONS:
            yield SystemCommand(
                f"{destination.command} · {destination.crumb}",
                destination.help,
                partial(self.show, destination.id),
            )

    async def action_slash_commands(self) -> None:
        """Open navigation shortcuts; text fields keep their ordinary slash key."""
        if isinstance(self.screen, ModalScreen):
            return
        palette = CommandPalette(
            placeholder="/doctor, /create, /setup…", id="--command-palette"
        )
        await self.push_screen(palette)
        palette.query_one(Input).value = "/"

    def check_action(
        self,
        action: str,
        parameters: tuple[object, ...],  # noqa: ARG002 - Textual's signature
    ) -> bool | None:
        """Show run and re-run only on the views that have them."""
        if action == "run_view" and self.has_class("-too-small"):
            return False
        method = {
            "run_view": "action_run",
            "refresh_view": "action_refresh",
            "toggle_log": "action_toggle_log",
        }.get(action)
        if method is None:
            return True
        try:
            return hasattr(self.current_view, method)
        except NoMatches:  # views not composed yet
            return False

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    @property
    def current_view(self) -> View:
        """The view shown in the main area."""
        switcher = self.query_one("#main", ContentSwitcher)
        return self.query_one(f"#{switcher.current}", View)

    def show(self, view_id: str) -> None:
        """Open the view ``view_id`` and select it in the sidebar."""
        self._open(view_id)
        sidebar = self.query_one("#sidebar", OptionList)
        sidebar.highlighted = sidebar.get_option_index(view_id)
        if self.has_class("-narrow"):
            self._sidebar_override = False
            sidebar.display = False

    def action_show(self, view_id: str) -> None:
        """Key binding form of :meth:`show`."""
        self.show(view_id)

    def set_alerts(self, count: int) -> None:
        """Show how many checks need attention in the status line."""
        alerts = self.query_one("#alerts", Label)
        alerts.update(f"▲ {count}" if count else "✔")
        alerts.set_class(bool(count), "-warn")

    def action_run_view(self) -> None:
        """Run the operation of the current view."""
        if allow_submit(self):
            getattr(self.current_view, "action_run", lambda: None)()

    def action_refresh_view(self) -> None:
        """Run the check of the current view again."""
        getattr(self.current_view, "action_refresh", lambda: None)()

    def action_toggle_log(self) -> None:
        """Expand or restore the active view's journal."""
        getattr(self.current_view, "action_toggle_log", lambda: None)()

    @on(Button.Pressed, "#nav-toggle")
    def action_toggle_sidebar(self) -> None:
        """Show or hide the sidebar."""
        sidebar = self.query_one("#sidebar")
        self._sidebar_override = not sidebar.display
        sidebar.display = self._sidebar_override

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    @on(OptionList.OptionHighlighted, "#sidebar")
    def _destination_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option.id is not None:
            self._open(event.option.id)

    def _open(self, view_id: str) -> None:
        self.query_one("#main", ContentSwitcher).current = view_id
        crumb = next(d.crumb for d in DESTINATIONS if d.id == view_id)
        self.query_one("#crumb", Label).update(crumb)
        self.refresh_bindings()

    def _location(self) -> str:
        """The directory, with the machine it is on when shown in a browser."""
        cwd = str(self.backend.cwd)
        return f"{platform.node()}: {cwd}" if self.is_web else cwd

    @staticmethod
    def _sidebar_options() -> list[Option | None]:
        options: list[Option | None] = []
        group = None
        for index, destination in enumerate(DESTINATIONS, start=1):
            if destination.group != group:
                group = destination.group
                if group:
                    options.append(Option(f"[dim b]{group}[/]", disabled=True))
            options.append(
                Option(f"[dim]{index}[/] {destination.label}", id=destination.id)
            )
        return options

    def _views(self) -> list[View]:
        backend = self.backend
        return [
            HomeView(backend, id="home"),
            CreateView(backend, id="create"),
            SetupView(backend, id="setup"),
            TemplatesView(backend, id="templates"),
            DoctorView(backend, id="doctor"),
            DepsView(backend, id="deps"),
            PathView(backend, id="path"),
            ContextView(backend, id="context"),
            SystemView(backend, id="system"),
        ]


__all__ = ["DESTINATIONS", "WOMM_THEME", "WommApp"]
