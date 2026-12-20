"""Modal confirmation, the Textual counterpart of an InquirerPy confirm."""

from __future__ import annotations

from rich.console import RenderableType
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static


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
    ConfirmScreen .question { text-style: bold; margin-bottom: 1; }
    ConfirmScreen Horizontal { height: auto; align-horizontal: right; margin-top: 1; }
    ConfirmScreen Button { margin-left: 2; }
    """

    def __init__(self, question: str, summary: RenderableType = "") -> None:
        super().__init__()
        self._question = question
        self._summary = summary

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(self._question, classes="question")
            with VerticalScroll():
                yield Static(self._summary)
            with Horizontal():
                yield Button("Cancel", id="no")
                yield Button("Confirm", variant="primary", id="yes")

    def action_answer(self, value: bool) -> None:
        """Close the dialog with ``value``."""
        self.dismiss(value)

    @on(Button.Pressed)
    def _pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")
