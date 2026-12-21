"""Native Textual forms for CLI questionnaires; no system writes happen here."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.events import Resize
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Input,
    Label,
    Select,
    SelectionList,
)
from textual_autocomplete import PathAutoComplete

from .terminal_size import MIN_HEIGHT, MIN_WIDTH, SIZE_HINT, allow_submit


@dataclass(frozen=True)
class FormField:
    """One native field; values are kept separate from display labels."""

    key: str
    label: str
    kind: Literal["text", "path", "bool", "select", "multiple"] = "text"
    default: Any = ""
    choices: tuple[tuple[str, Any], ...] = ()
    required: bool = False


class Questionnaire(App[dict[str, Any] | None]):
    """Collect a snapshot, validate it, and return it only on explicit approval."""

    BINDINGS = [("escape", "cancel", "Cancel"), ("ctrl+c", "cancel", "Cancel")]
    CSS = """
    Screen { align: center middle; }
    #form-frame { width: 90%; max-width: 100; height: auto; max-height: 90%;
            border: round $accent; padding: 1 2; }
    #form { height: auto; max-height: 65vh; }
    #form-title { text-style: bold; margin-bottom: 1; height: auto; }
    #form Label { height: auto; }
    #form Input, #form Select { margin-bottom: 1; }
    #form SelectionList { height: auto; max-height: 12; margin-bottom: 1; }
    #actions { height: auto; margin-top: 1; }
    #actions Button { margin-right: 1; }
    #error { color: $error; height: auto; }
    .-compact #form-frame { height: 90%; padding: 0 1; }
    .-compact #form { height: 1fr; min-height: 1; max-height: 100%; }
    #form-size-warning { display: none; height: auto; max-width: 90%; }
    .-too-small #form-frame, .-too-small Footer, .-too-small PathAutoComplete { display: none; }
    .-too-small #form-size-warning { display: block; }
    """

    def __init__(
        self,
        title: str,
        fields: Sequence[FormField],
        *,
        validate: Callable[[dict[str, Any]], str | None] | None = None,
        approve: str = "Continue",
    ) -> None:
        super().__init__()
        self.form_title = title
        self.fields = tuple(fields)
        self.validate_answers = validate
        self.approve = approve

    def compose(self) -> ComposeResult:
        paths = []
        yield Label(SIZE_HINT, id="form-size-warning")
        with Vertical(id="form-frame"):
            with VerticalScroll(id="form"):
                yield Label(Text(self.form_title), id="form-title")
                for field in self.fields:
                    if field.kind == "bool":
                        yield Checkbox(
                            Text(field.label), value=bool(field.default), id=field.key
                        )
                        continue
                    yield Label(Text(field.label))
                    if field.kind == "select":
                        yield Select(
                            [(Text(label), value) for label, value in field.choices],
                            value=field.default,
                            allow_blank=False,
                            id=field.key,
                        )
                    elif field.kind == "multiple":
                        yield SelectionList(
                            *(
                                (Text(label), value, value in (field.default or ()))
                                for label, value in field.choices
                            ),
                            id=field.key,
                        )
                    else:
                        widget = Input(value=str(field.default or ""), id=field.key)
                        yield widget
                        if field.kind == "path":
                            paths.append(widget)
                yield Label("", id="error")
            with Horizontal(id="actions"):
                yield Button(self.approve, variant="primary", id="approve")
                yield Button("Cancel", id="cancel")
        for widget in paths:
            yield PathAutoComplete(
                widget, folder_prefix=Content("▸ "), file_prefix=Content("  ")
            )
        yield Footer()

    def on_resize(self, event: Resize) -> None:
        self.set_class(event.size.width < 100 or event.size.height < 30, "-compact")
        self.set_class(
            event.size.width < MIN_WIDTH or event.size.height < MIN_HEIGHT, "-too-small"
        )

    def answers(self) -> dict[str, Any]:
        result = {}
        for field in self.fields:
            widget = self.query_one(f"#{field.key}")
            if isinstance(widget, SelectionList):
                result[field.key] = list(widget.selected)
            elif isinstance(widget, (Input, Select, Checkbox)):
                result[field.key] = widget.value
        return result

    @on(Button.Pressed, "#approve")
    def submit(self) -> None:
        if not allow_submit(self):
            return
        answers = self.answers()
        missing = [
            field.label
            for field in self.fields
            if field.required and not str(answers[field.key]).strip()
        ]
        error = "Required: " + ", ".join(missing) if missing else None
        if error is None and self.validate_answers is not None:
            error = self.validate_answers(answers)
        if error:
            error_label = self.query_one("#error", Label)
            error_label.update(Text(error))
            error_label.scroll_visible()
            return
        self.exit(answers)

    @on(Button.Pressed, "#cancel")
    def action_cancel(self) -> None:
        self.exit(None)


def run_form(
    title: str,
    fields: Sequence[FormField],
    *,
    validate: Callable[[dict[str, Any]], str | None] | None = None,
    approve: str = "Continue",
) -> dict[str, Any] | None:
    """Open a native form only with a real terminal; never consume piped data."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        from typer import BadParameter

        raise BadParameter(
            "Interactive forms require a terminal. Use explicit command options instead."
        )
    return Questionnaire(title, fields, validate=validate, approve=approve).run()
