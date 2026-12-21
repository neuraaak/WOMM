"""Machine detection and confirmed, process-scoped environment refresh."""

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Label, LoadingIndicator

from ...shared.results.system_results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)
from ...ui.system.system_report import (
    PROCESS_SCOPE,
    UNIX_REFRESH_HINT,
    detection_rows,
    refresh_rows,
)
from ..widgets.confirm import ConfirmScreen
from .base import View
from .marks import mark


class SystemView(View):
    TITLE = "System info"
    DEFAULT_CSS = """
    SystemView .system-toolbar { height: 1; margin-bottom: 1; }
    SystemView .system-toolbar Button { margin-left: 1; }
    SystemView #system-scope, SystemView #system-refresh-result { height: auto; margin-bottom: 1; }
    SystemView DataTable { height: 1fr; min-height: 8; max-height: 24; }
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._busy = False

    def compose(self) -> ComposeResult:
        with Horizontal(classes="system-toolbar"):
            yield Label(self.TITLE, classes="view-title")
            yield Button("Detect  r", id="system-detect", compact=True)
            yield Button(
                "Refresh env  ^r", id="system-refresh", compact=True, variant="primary"
            )
        yield Label(
            Text(
                PROCESS_SCOPE
                if self.backend.system_actions.supports_refresh()
                else UNIX_REFRESH_HINT
            ),
            id="system-scope",
        )
        yield LoadingIndicator()
        yield DataTable(cursor_type="row", zebra_stripes=True)
        yield Label("", id="system-refresh-result")

    def on_mount(self) -> None:
        self.query_one(DataTable).add_columns("", "Item", "Detail")
        self.action_refresh()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.query_one(LoadingIndicator).display = busy
        self.query_one("#system-detect", Button).disabled = busy
        self.query_one("#system-refresh", Button).disabled = (
            busy or not self.backend.system_actions.supports_refresh()
        )

    @on(Button.Pressed, "#system-detect")
    def action_refresh(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._detect()

    @work(thread=True, group="system-detect")
    def _detect(self) -> None:
        try:
            result = self.backend.system_actions.detect()
        except Exception as error:
            result = SystemDetectionResult(False, error=str(error))
        self.app.call_from_thread(self._detected, result)

    def _detected(self, result: SystemDetectionResult) -> None:
        table = self.query_one(DataTable)
        table.clear()
        for row in detection_rows(result):
            table.add_row(
                Text("·", style="dim") if row.state == "info" else mark(row.state),
                Text(row.name),
                Text(" · ".join(row.cells)),
            )
        self._set_busy(False)

    @on(Button.Pressed, "#system-refresh")
    def action_run(self) -> None:
        if self._busy:
            return
        if not self.backend.system_actions.supports_refresh():
            self.query_one("#system-refresh-result", Label).update(
                Text(UNIX_REFRESH_HINT)
            )
            return
        self._set_busy(True)

        def answer(confirmed: bool | None) -> None:
            if confirmed:
                self._refresh()
            else:
                self._set_busy(False)

        self.app.push_screen(
            ConfirmScreen(
                "Reload PATH from the Windows registry?", Text(PROCESS_SCOPE)
            ),
            answer,
        )

    @work(thread=True, group="system-refresh")
    def _refresh(self) -> None:
        try:
            result, accessible = self.backend.system_actions.refresh()
        except Exception as error:
            result, accessible = (
                EnvironmentRefreshResult(False, error=str(error)),
                False,
            )
        self.app.call_from_thread(self._refreshed, result, accessible)

    def _refreshed(self, result: EnvironmentRefreshResult, accessible: bool) -> None:
        text = Text()
        for row in refresh_rows(result, accessible):
            text.append(f"{row.state}: {row.name} · {' · '.join(row.cells)}\n")
        self.query_one("#system-refresh-result", Label).update(text)
        self._set_busy(False)
        if result.success and result.path_refreshed:
            self.action_refresh()
