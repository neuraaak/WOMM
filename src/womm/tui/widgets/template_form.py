#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEMPLATE FORM - A form generated from a Copier template
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
A form generated from the questions of a ``copier.yml``.

The CLI asks the questions one at a time and offers no way back. Here they
are all on one screen: a ``bool`` is a checkbox, a question with ``choices``
a select, anything else a text input. Hidden and computed questions are
left to Copier, and a ``when: "{{ other }}"`` question follows its checkbox.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import re
from typing import Any

# Third-party imports
from textual import on
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.validation import Regex
from textual.widget import Widget
from textual.widgets import Checkbox, Input, Label, Select

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

_WHEN_FLAG = re.compile(r"^\{\{\s*(\w+)\s*\}\}$")

# The Jinja validators of the official templates, as Textual validators.
_VALIDATORS = {
    "project_name": Regex(
        r"^([A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9])$",
        failure_description="letters, digits, '-', '_' or '.' (e.g. my-project)",
    ),
}

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def visible_questions(questions: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Keep the questions a person answers: no settings, no hidden ones."""
    kept: dict[str, dict[str, Any]] = {}
    for key, spec in questions.items():
        if key.startswith("_") or not isinstance(spec, dict):
            continue
        if spec.get("when") is False or spec.get("type") == "yaml":
            continue
        kept[key] = spec
    return kept


def _choices(spec: dict[str, Any]) -> list[tuple[str, str]]:
    choices = spec["choices"]
    if isinstance(choices, dict):
        return [(str(label), str(value)) for label, value in choices.items()]
    return [(str(value), str(value)) for value in choices]


def _is_computed(value: Any) -> bool:
    return isinstance(value, str) and "{{" in value


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class TemplateForm(Vertical):
    """All the questions of one template, answered on one screen."""

    DEFAULT_CSS = """
    TemplateForm { height: auto; }
    TemplateForm > .field { height: auto; margin-bottom: 1; }
    TemplateForm > .field > Label { color: $text-muted; }
    """

    def __init__(self, questions: dict[str, Any], *, id: str | None = None) -> None:  # noqa: A002
        super().__init__(id=id)
        self.questions = visible_questions(questions)

    def compose(self) -> ComposeResult:
        for key, spec in self.questions.items():
            yield self._field(key, spec)

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    def answers(self) -> dict[str, Any]:
        """The answers given, computed questions left out."""
        answers: dict[str, Any] = {}
        for key in self.questions:
            field = self.query_one(f"#field-{key}")
            if not field.display:
                continue
            widget = self.query_one(f"#q-{key}")
            if isinstance(widget, Checkbox):
                answers[key] = widget.value
            elif isinstance(widget, Select):
                answers[key] = None if widget.is_blank() else widget.value
            elif isinstance(widget, Input) and widget.value:
                answers[key] = widget.value
        return answers

    def invalid(self) -> list[str]:
        """The questions whose answer is refused."""
        refused = []
        for key in self.questions:
            widget = self.query_one(f"#q-{key}")
            if isinstance(widget, Input) and key in _VALIDATORS:
                result = widget.validate(widget.value)
                if result is not None and not result.is_valid:
                    refused.append(key)
        return refused

    # ------------------------------------------------
    # TEXTUAL HOOKS
    # ------------------------------------------------

    def on_mount(self) -> None:
        self._apply_conditions()

    @on(Checkbox.Changed)
    def _checkbox_changed(self) -> None:
        self._apply_conditions()

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    def _field(self, key: str, spec: dict[str, Any]) -> Widget:
        label = Label(str(spec.get("help", key)))
        default = spec.get("default")
        if spec.get("type") == "bool":
            value = default if isinstance(default, bool) else True
            return Vertical(
                Checkbox(str(spec.get("help", key)), value=value, id=f"q-{key}"),
                id=f"field-{key}",
                classes="field",
            )
        if "choices" in spec:
            options = _choices(spec)
            values = [value for _, value in options]
            initial = str(default) if str(default) in values else Select.NULL
            widget: Widget = Select(
                options, value=initial, allow_blank=False, id=f"q-{key}", compact=True
            )
        else:
            computed = _is_computed(default)
            widget = Input(
                value="" if computed or default is None else str(default),
                placeholder="computed from the other answers" if computed else key,
                validators=[_VALIDATORS[key]] if key in _VALIDATORS else None,
                id=f"q-{key}",
                compact=True,
            )
        return Vertical(label, widget, id=f"field-{key}", classes="field")

    def _apply_conditions(self) -> None:
        for key, spec in self.questions.items():
            match = _WHEN_FLAG.match(str(spec.get("when", "")))
            if not match or match.group(1) not in self.questions:
                continue
            flag = self.query_one(f"#q-{match.group(1)}")
            if isinstance(flag, Checkbox):
                self.query_one(f"#field-{key}").display = flag.value


__all__ = ["TemplateForm", "visible_questions"]
