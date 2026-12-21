"""Native Textual selection menus used by direct CLI commands."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any


class InteractiveMenu:
    """Single/multiple selection and confirmation with explicit cancellation."""

    def __init__(
        self,
        title: str = "Menu",
        border_style: str = "cyan",
        pointer: str = "→",
        instruction: str | None = None,
        style: Any = None,
    ) -> None:
        self.title = title
        self.border_style = border_style
        self.pointer = pointer
        self.instruction = instruction
        self.style = style

    def select_from_list(
        self,
        items: list[dict[str, Any]],
        display_func: Callable[[dict[str, Any]], str] | None = None,
        _default_index: int = 0,
        _width: int = 80,
    ) -> dict[str, Any] | None:
        from .forms import FormField, run_form

        if not items:
            return None
        choices = tuple(
            (display_func(item) if display_func else str(item), index)
            for index, item in enumerate(items)
        )
        try:
            result = run_form(
                self.title,
                [
                    FormField(
                        "choice",
                        self.instruction or "Select an item",
                        "select",
                        min(max(_default_index, 0), len(items) - 1),
                        choices,
                    )
                ],
            )
            return items[result["choice"]] if result is not None else None
        except KeyboardInterrupt:
            return None

    def select_multiple_from_list(
        self,
        items: list[dict[str, Any]],
        display_func: Callable[[dict[str, Any]], str] | None = None,
        _checked_items: list[str] | None = None,
        disabled_items: list[str] | None = None,
    ) -> list[dict[str, Any]] | None:
        from .forms import FormField, run_form

        available = [
            item
            for item in items
            if item.get("key", str(item)) not in (disabled_items or [])
        ]
        if not available:
            return []
        choices = tuple(
            (display_func(item) if display_func else str(item), index)
            for index, item in enumerate(available)
        )
        checked = [
            index
            for index, item in enumerate(available)
            if item.get("key") in (_checked_items or [])
        ]
        try:
            result = run_form(
                self.title,
                [
                    FormField(
                        "choices",
                        self.instruction or "Select items",
                        "multiple",
                        checked,
                        choices,
                    )
                ],
            )
            return (
                [available[index] for index in result["choices"]]
                if result is not None
                else None
            )
        except KeyboardInterrupt:
            return None

    def confirm_action(
        self, message: str = "Confirm action", default_yes: bool = True
    ) -> bool:
        from .forms import FormField, run_form

        try:
            result = run_form(
                self.title,
                [FormField("confirmed", message, "bool", default_yes)],
                approve="Confirm",
            )
            return bool(result and result["confirmed"])
        except KeyboardInterrupt:
            return False


def format_backup_item(backup_info: dict[str, Any]) -> str:
    """Format a backup item for display in the menu.

    Args:
        backup_info: Backup information dictionary

    Returns:
        Formatted string for display
    """
    file_info = f"{backup_info['file'].name} ({backup_info['path_entries']} entries)"
    date_info = datetime.fromtimestamp(backup_info["file"].stat().st_mtime).strftime(
        "%Y-%m-%d %H:%M"
    )
    return f"{file_info} - {date_info}"


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["InteractiveMenu", "format_backup_item"]
