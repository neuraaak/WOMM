"""Compact, literal rows for PATH and Windows context menu results."""

from __future__ import annotations

from contextvars import ContextVar
from pathlib import Path

import typer

from ...shared.models.machine import MachineRow
from ...shared.results.base import BaseResult
from ...shared.results.context_results import (
    BackupDataResult,
    BackupFileListResult,
    ContextBackupResult,
    ContextCherryPickResult,
    ContextEntriesResult,
    ContextRestoreResult,
    ContextSetupResult,
    ScriptRegistrationResult,
    ScriptUnregistrationResult,
)
from ...shared.results.system_results import (
    PathBackupContentResult,
    PathBackupListResult,
    PathBackupResult,
    PathOperationResult,
)
from .command_log import command_log_text
from .inline_progress import wants_plain
from .logging import ezconsole

_PLAIN: ContextVar[bool] = ContextVar("machine_plain", default=False)


def set_plain(plain: bool, context: typer.Context) -> None:
    token = _PLAIN.set(plain)
    context.call_on_close(lambda: _PLAIN.reset(token))


def path_rows(entries: list[str]) -> tuple[MachineRow, ...]:
    rows = []
    for entry in entries:
        try:
            status = "exists" if Path(entry).exists() else "missing"
        except OSError:
            status = "unknown"
        rows.append(MachineRow("PATH", entry, status))
    return tuple(rows)


def context_rows(entries: dict) -> tuple[MachineRow, ...]:
    rows = []
    for group, items in entries.items():
        for entry in items:
            properties = entry.get("properties", {})
            icon = properties.get("Icon", entry.get("icon"))
            rows.append(
                MachineRow(
                    str(group),
                    str(entry.get("key_name", "")),
                    str(properties.get("MUIVerb", entry.get("display_name", "")) or ""),
                    str(properties.get("Command", entry.get("command", "")) or "")
                    + (f" · icon: {icon}" if icon else ""),
                )
            )
    return tuple(rows)


def result_rows(result: BaseResult) -> tuple[MachineRow, ...]:
    if not result.success:
        return ()
    if isinstance(result, PathOperationResult):
        return path_rows(result.path_entries or [])
    if isinstance(result, PathBackupContentResult):
        return path_rows(result.entries or [])
    if isinstance(result, PathBackupListResult):
        return tuple(
            MachineRow(
                "backup",
                b.name,
                b.modified,
                f"{b.path_entries} entries · {b.size} bytes",
            )
            for b in result.backups or []
        )
    if isinstance(result, BackupFileListResult):
        return tuple(
            MachineRow(
                "backup",
                b.filename,
                str(b.modified_time or ""),
                f"{b.entry_count} entries · {b.size_bytes} bytes",
            )
            for b in result.backups or []
        )
    if isinstance(result, ContextEntriesResult):
        return context_rows(result.entries or {})
    if isinstance(result, BackupDataResult):
        data = result.data or {}
        return context_rows(data.get("entries", data.get("context_types", {})))
    return ()


def print_notice(message: str) -> None:
    ezconsole.print(command_log_text("", message, plain=True))


def render_result(result: BaseResult, context: str = "operation") -> None:
    """Print marked rows and one summary, without panels or banners."""
    plain = wants_plain(_PLAIN.get(), ezconsole)
    rows = result_rows(result)
    for row in rows:
        state = "warning" if row.value in ("missing", "unknown") else "ok"
        mark = state if plain else ("▲" if state == "warning" else "✔")
        parts = [row.group, row.key, row.value, row.detail]
        ezconsole.print(
            command_log_text(
                "",
                f"{mark}  " + " · ".join(part for part in parts if part),
                plain=plain,
            )
        )
    details = []
    if isinstance(
        result, (PathBackupResult, ContextBackupResult, ContextRestoreResult)
    ):
        details.append(Path(result.backup_file).name)
    if isinstance(result, ScriptRegistrationResult):
        details.extend([result.label, result.command, result.context_info])
    if isinstance(result, ScriptUnregistrationResult):
        details.append(result.key_name)
    if isinstance(result, ContextSetupResult):
        details.append(f"{result.success_count}/{result.total_tools} tools registered")
    if isinstance(result, ContextCherryPickResult):
        details.append(
            f"{result.success_count}/{result.total_selected} entries restored"
        )
    status = (
        ("ok" if result.success else "failed")
        if plain
        else ("✔" if result.success else "✘")
    )
    message = (
        result.error
        if not result.success and result.error
        else result.message or context
    )
    ezconsole.print(
        command_log_text(
            "",
            f"{status} {message}"
            + (" · " + " · ".join(filter(None, details)) if any(details) else ""),
        )
    )


render_path_entries_result = render_result
render_path_operation_result = render_result
render_path_backup_result = render_result
render_path_backup_list_result = render_result
render_path_backup_content_result = render_result
render_script_registration_result = render_result
render_script_unregistration_result = render_result
render_context_backup_result = render_result
render_context_backup_list_result = render_result
render_context_backup_content_result = render_result
render_context_restore_result = render_result
render_context_entries_result = render_result
render_context_setup_result = render_result
render_context_cherry_pick_result = render_result
