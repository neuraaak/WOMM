"""Native modal confirmation for actions in the terminal interface."""

from __future__ import annotations

from rich.console import RenderableType
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from ...ui.common.terminal_size import MIN_HEIGHT, MIN_WIDTH, SIZE_HINT, allow_submit


class ConfirmScreen(ModalScreen[bool]):
    """Ask a yes/no question over the current screen."""

    BINDINGS = [
        Binding("escape", "answer(False)", "Cancel"),
        Binding("y", "answer(True)", "Yes", show=False),
        Binding("n", "answer(False)", "No", show=False),
    ]
    DEFAULT_CSS = """
    ConfirmScreen { align: center middle; }
    ConfirmScreen > Vertical {
        width: 90%;
        max-width: 120;
        max-height: 90%;
        height: auto;
        border: thick $primary;
        background: $panel;
        padding: 1 2;
    }
    ConfirmScreen VerticalScroll { height: auto; max-height: 65vh; }
    ConfirmScreen .question { height: auto; text-style: bold; margin-bottom: 1; }
    ConfirmScreen Horizontal { height: auto; align-horizontal: right; margin-top: 1; }
    ConfirmScreen Button { margin-left: 2; }
    ConfirmScreen.-compact > Vertical { height: 90%; padding: 0 1; }
    ConfirmScreen.-compact VerticalScroll { height: 1fr; min-height: 1; max-height: 100%; }
    ConfirmScreen > .modal-size-warning { display: none; height: auto; max-width: 90%; }
    ConfirmScreen.-too-small { background: $background; }
    ConfirmScreen.-too-small > Vertical { display: none; }
    ConfirmScreen.-too-small > .modal-size-warning { display: block; }
    """

    def __init__(self, question: str, summary: RenderableType = "") -> None:
        super().__init__()
        self._question = question
        self._summary = summary

    def compose(self) -> ComposeResult:
        yield Label(SIZE_HINT, classes="modal-size-warning")
        with Vertical():
            yield Label(self._question, classes="question")
            with VerticalScroll():
                yield Static(self._summary)
            with Horizontal():
                yield Button("Cancel", id="no")
                yield Button("Confirm", variant="primary", id="yes")

    def on_resize(self, event: Resize) -> None:
        self.set_class(event.size.width < 100 or event.size.height < 30, "-compact")
        self.set_class(
            event.size.width < MIN_WIDTH or event.size.height < MIN_HEIGHT, "-too-small"
        )

    def action_answer(self, value: bool) -> None:
        """Close the dialog with ``value``."""
        if value and not allow_submit(self.app):
            return
        self.dismiss(value)

    @on(Button.Pressed)
    def _pressed(self, event: Button.Pressed) -> None:
        self.action_answer(event.button.id == "yes")
