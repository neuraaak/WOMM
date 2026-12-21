"""Windows menu previews and guarded calls to the existing interfaces."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from ..interfaces import ContextMenuInterface
from ..services.context.backup_entries import ContextBackupEntriesReader
from ..services.context.parameters import ContextParameters, ContextType
from ..services.context.registry_paths import scope_from_registry_path, scope_path
from ..shared.models.machine import MachinePlan, MachineRequest, MachineRow
from ..shared.results.base import BaseResult
from ..shared.results.context_results import (
    ContextCherryPickResult,
    ContextEntriesResult,
)
from ..shared.runtime import get_womm_executable
from ..ui.common.machine_display import context_rows
from .path_backend import require_success


def command_with_icon(entry: dict) -> str:
    props = entry.get("properties", {})
    command = props.get("Command", entry.get("command", ""))
    icon = props.get("Icon", entry.get("icon"))
    return command + (f" · icon: {icon}" if icon else "")


def parameters(request: MachineRequest) -> ContextParameters:
    params = ContextParameters()
    for name in request.contexts:
        params.add_context_type(ContextType(name))
    if set(request.file_types) - set(params.FILE_TYPE_EXTENSIONS):
        raise ValueError("Unknown file category")
    for file_type in (*request.file_types, *request.extensions):
        params.add_file_type(file_type)
    validation = params.validate_parameters()
    if not validation["valid"]:
        raise ValueError(str(validation["errors"]))
    return params


def merge_rows(
    before: tuple[MachineRow, ...], additions: tuple[MachineRow, ...]
) -> tuple[MachineRow, ...]:
    result = {(row.group, row.key): row for row in before}
    result.update({(row.group, row.key): row for row in additions})
    return tuple(sorted(result.values(), key=lambda row: (row.group, row.key)))


class ContextActions:
    def __init__(
        self, factory: Callable[[], ContextMenuInterface] = ContextMenuInterface
    ) -> None:
        self.factory = factory

    def supported(self) -> bool:
        return self.factory().is_windows()

    def _manager(self) -> ContextMenuInterface:
        manager = self.factory()
        if not manager.is_windows():
            raise ValueError("Context menu management is Windows-specific")
        return manager

    def read(self, action: str = "list", target: str = "") -> BaseResult:
        manager = self._manager()
        match action:
            case "list":
                return manager.list_entries(strict=True)
            case "backup-list":
                return manager.list_backups()
            case "backup-show":
                return manager.read_backup(target)
            case "candidates":
                entries = self._candidates(manager)
                grouped: dict[str, list] = {}
                for entry in entries:
                    grouped.setdefault(
                        entry.get("_context_type", "background"), []
                    ).append(dict(entry))
                for scope, items in grouped.items():
                    for entry in items:
                        entry["key_name"] = f"{scope}|{entry['key_name']}"
                return ContextEntriesResult(success=True, entries=grouped)
            case _:
                raise ValueError(f"Unknown context menu read action: {action}")

    @staticmethod
    def _candidates(manager: ContextMenuInterface) -> list[dict]:
        current = manager.list_entries(strict=True)
        require_success(current)
        keys = {f"{row.group}|{row.key}" for row in context_rows(current.entries or {})}
        return manager.filter_available_entries(
            manager.collect_entries_from_backups(), keys
        )

    @staticmethod
    def _registration(
        manager: ContextMenuInterface, request: MachineRequest
    ) -> tuple[MachineRow, ...]:
        params = parameters(request)
        dry = manager.register_script(
            request.target, request.label, request.icon, True, params
        )
        require_success(dry)
        info = manager.get_script_info(request.target)
        require_success(info)
        return tuple(
            sorted(
                (
                    MachineRow(
                        scope_from_registry_path(path),
                        dry.registry_key,
                        dry.label,
                        params.build_command(info.command, command_type)
                        + (f" · icon: {dry.icon_path}" if dry.icon_path else ""),
                    )
                    for path, command_type in params.get_registry_targets()
                ),
                key=lambda row: (row.group, row.key),
            )
        )

    def preview(self, request: MachineRequest) -> MachinePlan:
        manager = self._manager()
        current = manager.list_entries(strict=True)
        require_success(current)
        before = tuple(
            sorted(
                context_rows(current.entries or {}),
                key=lambda row: (row.group, row.key),
            )
        )
        after = before
        source = ""
        match request.action:
            case "register":
                after = merge_rows(before, self._registration(manager, request))
            case "unregister":
                if not request.target or not any(
                    row.key == request.target for row in before
                ):
                    raise ValueError("Choose an existing registry key to remove")
                after = tuple(row for row in before if row.key != request.target)
            case "quick-setup":
                target = get_womm_executable()
                if not target.is_file():
                    raise ValueError(f"WOMM executable not found: {target}")
                quick = replace(
                    request,
                    target=str(target.resolve()),
                    label="WOMM CLI",
                    contexts=("background",),
                )
                after = merge_rows(before, self._registration(manager, quick))
            case "backup-create":
                if request.target and (
                    Path(request.target).name != request.target
                    or "/" in request.target
                    or "\\" in request.target
                    or request.target in (".", "..")
                ):
                    raise ValueError("Use a bare backup file name")
                if (
                    request.target
                    and (manager.get_backup_directory() / request.target).exists()
                ):
                    raise ValueError(
                        "A backup with this name already exists; choose a new name"
                    )
            case "backup-restore":
                content = manager.read_backup(request.target)
                require_success(content)
                data = content.data or {}
                source = json.dumps(data, sort_keys=True)
                after = merge_rows(
                    before,
                    context_rows(data.get("entries", data.get("context_types", {}))),
                )
            case "cherry-pick":
                candidates = self._candidates(manager)
                selected = []
                for identity in request.selected:
                    matches = [
                        entry
                        for entry in candidates
                        if identity
                        == f"{entry.get('_context_type', 'background')}|{entry.get('key_name')}"
                        or identity == entry.get("key_name")
                    ]
                    if len(matches) != 1:
                        raise ValueError(
                            "Select an unambiguous backup entry and its scope"
                        )
                    selected.append(matches[0])
                if not selected:
                    raise ValueError(
                        "Select available entries from the backup candidates"
                    )
                source = json.dumps(selected, sort_keys=True)
                for entry in selected:
                    props = entry.get("properties", {})
                    script = ContextBackupEntriesReader.extract_script_path(
                        props.get("Command", entry.get("command", ""))
                    )
                    if not script:
                        raise ValueError(
                            f"Script not found for {entry.get('key_name')}"
                        )
                    scope = entry.get("_context_type", "background")
                    if entry.get("registry_path"):
                        root = scope_path(scope)
                        if (
                            not root
                            or entry["registry_path"] != root + "\\" + entry["key_name"]
                        ):
                            raise ValueError(
                                "Backup registry path does not match its scope and key"
                            )
                        restored_row = MachineRow(
                            scope,
                            entry["key_name"],
                            props.get("MUIVerb", entry.get("display_name"))
                            or entry["key_name"],
                            command_with_icon(entry),
                        )
                        after = merge_rows(after, (restored_row,))
                    else:
                        if scope.startswith("association:"):
                            raise ValueError(
                                "Association backup entry has no registry path"
                            )
                        restored = replace(
                            request,
                            target=script,
                            label=props.get("MUIVerb", entry.get("display_name"))
                            or entry["key_name"],
                            icon=props.get("Icon", entry.get("icon")) or "auto",
                            contexts=(scope,),
                        )
                        after = merge_rows(after, self._registration(manager, restored))
            case _:
                raise ValueError(f"Unknown context menu action: {request.action}")
        description = f"{request.action}: {request.target}".rstrip(": ")
        if request.action == "register":
            description += f" · scopes: {', '.join(request.contexts)}"
            if request.file_types or request.extensions:
                description += f" · filters: {', '.join((*request.file_types, *request.extensions))}"
        if request.action != "backup-create":
            description += " · current entries are backed up before registry writes"
        return MachinePlan(request, before, after, description, source)

    @staticmethod
    def _backup(manager: ContextMenuInterface, name: str = "") -> BaseResult:
        name = name or f"context_menu_backup_{datetime.now():%Y%m%d_%H%M%S_%f}.json"
        return manager.backup_entries(str(manager.get_backup_directory() / name))

    def apply(self, plan: MachinePlan) -> BaseResult:
        if self.preview(plan.request) != plan:
            return BaseResult(
                False, error="Registry entries or backup changed. Review a new preview."
            )
        manager = self._manager()
        request = plan.request
        if request.action == "backup-create":
            return self._backup(manager, request.target)
        backup = self._backup(manager)
        if not backup.success:
            return backup
        match request.action:
            case "register":
                return manager.register_script(
                    request.target,
                    request.label,
                    request.icon,
                    False,
                    parameters(request),
                )
            case "unregister":
                return manager.unregister_script(request.target)
            case "quick-setup":
                return manager.quick_setup_tools()
            case "backup-restore":
                resolved = manager.resolve_backup_path(request.target)
                if resolved is None:
                    return BaseResult(False, error="Backup is no longer readable")
                return manager.restore_entries(str(resolved))
            case "cherry-pick":
                selected = json.loads(plan.source)
                results = manager.apply_cherry_picked_entries(selected)
                count = sum(results.values())
                return ContextCherryPickResult(
                    success=count == len(selected),
                    success_count=count,
                    total_selected=len(selected),
                    selected_entries=list(results),
                )
            case _:
                return BaseResult(False, error="Unknown context menu action")
