"""Native Textual context registration form, validated before any registry write."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...services.context import ContextParameters, ContextType
from ...shared.configs.context.context_limits_config import ContextLimitsConfig
from ..common.forms import FormField, run_form

_SCRIPT_EXTENSIONS = frozenset(ContextLimitsConfig.VALID_SCRIPT_EXTENSIONS)
_ICON_EXTENSIONS = frozenset(ContextLimitsConfig.VALID_ICON_EXTENSIONS)


def _is_supported_file(value: str, extensions: frozenset[str]) -> bool:
    try:
        path = Path(value).expanduser()
        return path.is_file() and path.suffix.lower() in extensions
    except (OSError, ValueError, RuntimeError):
        return False


def _validate_registration(answers: dict[str, Any]) -> str | None:
    if not _is_supported_file(str(answers["script"]).strip(), _SCRIPT_EXTENSIONS):
        return "Select an existing script file with a supported extension"
    label = str(answers["label"]).strip()
    if not label or any(
        char in label for char in ContextLimitsConfig.INVALID_LABEL_CHARS
    ):
        return "Enter a non-empty label without reserved characters"
    if answers["icon"] == "custom" and not _is_supported_file(
        str(answers["icon-path"]).strip(), _ICON_EXTENSIONS
    ):
        return "Select an existing icon file with a supported extension"
    if answers["scope"] == "custom":
        extensions = str(answers["extensions"]).split()
        if not extensions or any(
            not item.startswith(".") or not item[1:].isalnum() for item in extensions
        ):
            return "Enter space-separated extensions, e.g. .py .js .txt"
    return None


class ContextMenuWizard:
    """Return a confirmed registration request; cancellation never yields defaults."""

    @staticmethod
    def run_setup() -> tuple[
        str | None, str | None, str | None, ContextParameters | None
    ]:
        fields = [
            FormField("script", "Script or executable path", "path", required=True),
            FormField("label", "Display label", required=True),
            FormField(
                "icon",
                "Icon",
                "select",
                "auto",
                (
                    ("Auto-detect", "auto"),
                    ("Script icon", "script"),
                    ("Custom icon file", "custom"),
                    ("No icon", "none"),
                ),
            ),
            FormField("icon-path", "Custom icon file (when selected)", "path"),
            FormField(
                "scope",
                "Where should the entry appear?",
                "select",
                "default",
                (
                    ("Directory + background", "default"),
                    ("Files", "file"),
                    ("Multiple files", "files"),
                    ("Directories", "directory"),
                    ("Background", "background"),
                    ("Drives", "root"),
                    ("File category", "category"),
                    ("Custom extensions", "custom"),
                ),
            ),
            FormField(
                "category",
                "File category (when selected)",
                "select",
                "image",
                tuple(
                    (name.title(), name)
                    for name in (
                        "image",
                        "text",
                        "archive",
                        "document",
                        "media",
                        "code",
                    )
                ),
            ),
            FormField("extensions", "Custom extensions (when selected), e.g. .py .js"),
        ]
        answers = run_form(
            "Register a context menu entry",
            fields,
            validate=_validate_registration,
            approve="Use these options",
        )
        if answers is None:
            return None, None, None, None
        params = ContextParameters()
        scope = answers["scope"]
        if scope == "default":
            params.add_context_type(ContextType.DIRECTORY)
            params.add_context_type(ContextType.BACKGROUND)
        elif scope in ("category", "custom"):
            params.add_context_type(ContextType.FILE)
            for file_type in (
                [answers["category"]]
                if scope == "category"
                else str(answers["extensions"]).split()
            ):
                params.add_file_type(file_type)
        else:
            params.add_context_type(ContextType(scope))
        icon = answers["icon"]
        if icon == "custom":
            icon = str(Path(answers["icon-path"].strip()).expanduser().resolve())
        return (
            str(Path(answers["script"].strip()).expanduser().resolve()),
            answers["label"].strip(),
            icon,
            params,
        )


__all__ = ["ContextMenuWizard"]
