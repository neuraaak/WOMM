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

from jinja2.nativetypes import NativeEnvironment
from jinja2.sandbox import SandboxedEnvironment

# Third-party imports
from textual import on
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.validation import Length, Regex, Validator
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


class _FormEnvironment(SandboxedEnvironment, NativeEnvironment):
    """Evaluate official-template choices without executing template tasks."""


def _render(value: Any, context: dict[str, Any]) -> Any:
    return (
        _FormEnvironment().from_string(value).render(context)
        if _is_computed(value)
        else value
    )


def _choices(spec: dict[str, Any], context: dict[str, Any]) -> list[tuple[str, str]]:
    choices = _render(spec["choices"], context)
    if isinstance(choices, dict):
        return [(str(label), str(value)) for label, value in choices.items()]
    return [(str(value), str(value)) for value in choices]


def _short_label(key: str, spec: dict[str, Any]) -> str:
    """The question's help without its parenthesised example."""
    text = str(spec.get("help", key))
    return text.split(" (")[0]


def _flag_label(key: str, spec: dict[str, Any]) -> str:
    """A yes/no question in a few words: "Include a pytest setup" -> "pytest setup"."""
    text = _short_label(key, spec)
    for prefix in ("Include shared ", "Include a ", "Include ", "Use a ", "Use "):
        if text.startswith(prefix):
            text = text[len(prefix) :]
            break
    return re.split(r",| for ", text)[0]


def _is_computed(value: Any) -> bool:
    return isinstance(value, str) and "{{" in value


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class TemplateForm(Vertical):
    """All the questions of one template, answered on one screen.

    Text and choice questions form a two-column grid (label, field); the
    yes/no questions follow as one block of checkboxes.
    """

    DEFAULT_CSS = """
    TemplateForm { height: auto; }
    TemplateForm > #fields {
        layout: grid;
        grid-size: 2;
        grid-columns: 16 1fr;
        grid-gutter: 0 1;
        height: auto;
    }
    TemplateForm > #fields > Label {
        color: $text-muted;
        height: 1;
        text-wrap: nowrap;
        text-overflow: ellipsis;
    }
    TemplateForm > #flags {
        layout: grid;
        grid-size: 2;
        grid-columns: 1fr 1fr;
        grid-rows: 1;
        height: auto;
        margin-top: 1;
    }
    """

    def __init__(
        self,
        questions: dict[str, Any],
        *,
        language: str = "python",
        id: str | None = None,
    ) -> None:  # noqa: A002
        super().__init__(id=id)
        self.questions = visible_questions(questions)
        self._options: dict[str, list[tuple[str, str]]] = {}
        self.validators: dict[str, list[Validator]] = {
            key: [validator] for key, validator in _VALIDATORS.items()
        }
        if language == "javascript":
            self.validators["project_name"] = [
                Regex(
                    r"^(@[a-z0-9~-][a-z0-9._~-]*/)?[a-z0-9~-][a-z0-9._~-]*$",
                    failure_description="Use an npm package name, e.g. my-app or @scope/name",
                ),
                Length(maximum=214),
            ]

    def compose(self) -> ComposeResult:
        with Vertical(id="fields"):
            for key, spec in self.questions.items():
                if spec.get("type") != "bool":
                    yield Label(_short_label(key, spec), classes=f"field-{key}")
                    yield self._field(key, spec)
        with Vertical(id="flags"):
            for key, spec in self.questions.items():
                if spec.get("type") == "bool":
                    yield self._field(key, spec)

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    def answers(self) -> dict[str, Any]:
        """The answers given, hidden and computed questions left out."""
        answers: dict[str, Any] = {}
        for key in self.questions:
            widget = self.query_one(f"#q-{key}")
            if not widget.display:
                continue
            if isinstance(widget, Checkbox):
                answers[key] = widget.value
            elif isinstance(widget, Select):
                if not widget.is_blank():
                    answers[key] = widget.value
            elif isinstance(widget, Input) and (
                widget.value or not _is_computed(self.questions[key].get("default"))
            ):
                answers[key] = widget.value
        return answers

    def invalid(self) -> list[str]:
        """The questions whose answer is refused."""
        refused = []
        for key in self.questions:
            widget = self.query_one(f"#q-{key}")
            if not widget.display:
                continue
            if isinstance(widget, Select) and widget.is_blank():
                refused.append(key)
            if isinstance(widget, Input) and key in self.validators:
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
        self._refresh_choices()

    @on(Select.Changed)
    def _select_changed(self) -> None:
        self._refresh_choices()

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    def _field(self, key: str, spec: dict[str, Any]) -> Widget:
        context = {name: item.get("default") for name, item in self.questions.items()}
        default = (
            _render(spec.get("default"), context)
            if spec.get("type") == "bool" or "choices" in spec
            else spec.get("default")
        )
        classes = f"field-{key}"
        if spec.get("type") == "bool":
            value = default if isinstance(default, bool) else True
            return Checkbox(
                _flag_label(key, spec), value=value, id=f"q-{key}", classes=classes
            )
        if "choices" in spec:
            options = _choices(spec, context)
            self._options[key] = options
            values = [value for _, value in options]
            initial = str(default) if str(default) in values else Select.NULL
            return Select(
                options,
                value=initial,
                allow_blank=False,
                id=f"q-{key}",
                classes=classes,
                compact=True,
            )
        computed = _is_computed(default)
        return Input(
            value="" if computed or default is None else str(default),
            placeholder="computed from the other answers"
            if computed
            else str(spec.get("help", key)),
            validators=self.validators.get(key),
            id=f"q-{key}",
            classes=classes,
            compact=True,
        )

    def _refresh_choices(self) -> None:
        context = {name: item.get("default") for name, item in self.questions.items()}
        context.update(self.answers())
        for key, spec in self.questions.items():
            if not _is_computed(spec.get("choices")):
                continue
            options = _choices(spec, context)
            if options == self._options.get(key):
                continue
            self._options[key] = options
            select = self.query_one(f"#q-{key}", Select)
            previous = select.value
            select.set_options(options)
            values = [value for _, value in options]
            default = str(_render(spec.get("default"), context))
            select.value = (
                previous
                if previous in values
                else default
                if default in values
                else Select.NULL
            )

    def _apply_conditions(self) -> None:
        for key, spec in self.questions.items():
            match = _WHEN_FLAG.match(str(spec.get("when", "")))
            if not match or match.group(1) not in self.questions:
                continue
            flag = self.query_one(f"#q-{match.group(1)}")
            if isinstance(flag, Checkbox):
                for widget in self.query(f".field-{key}"):
                    widget.display = flag.value


__all__ = ["TemplateForm", "visible_questions"]
