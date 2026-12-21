"""Native Textual prompt adapters for CLI selections and confirmations."""

from __future__ import annotations


def confirm(prompt_text: str, **kwargs) -> bool:
    from .forms import FormField, run_form

    result = run_form(
        prompt_text,
        [FormField("confirmed", "Confirm", "bool", kwargs.get("default", False))],
        approve="Confirm",
    )
    if result is None:
        raise KeyboardInterrupt("Confirmation cancelled")
    return bool(result["confirmed"])


def prompt_path(message: str = "Enter path", **kwargs) -> str:
    from .forms import FormField, run_form

    result = run_form(
        message,
        [FormField("value", message, default=kwargs.get("default", ""), required=True)],
    )
    if result is None:
        raise KeyboardInterrupt("Input cancelled")
    return str(result["value"]).strip()


def prompt_choice(message: str, choices: list[str], **kwargs) -> str:
    if not choices:
        raise ValueError("Choices list cannot be empty")
    from .forms import FormField, run_form

    result = run_form(
        message,
        [
            FormField(
                "choice",
                "Select an item",
                "select",
                kwargs.get("default", choices[0]),
                tuple((choice, choice) for choice in choices),
            )
        ],
    )
    if result is None:
        raise KeyboardInterrupt("Selection cancelled")
    return str(result["choice"])


__all__ = ["confirm", "prompt_choice", "prompt_path"]
