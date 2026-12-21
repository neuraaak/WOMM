"""Read-only PATH previews and confirmed calls to the existing interface."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from ..interfaces import SystemPathInterface
from ..shared.models.machine import MachinePlan, MachineRequest
from ..shared.results.base import BaseResult
from ..ui.common.machine_display import path_rows


def require_success(result: BaseResult) -> None:
    if not result.success:
        raise ValueError(result.error or result.message or "Operation failed")


class PathActions:
    def __init__(
        self, factory: Callable[[], SystemPathInterface] = SystemPathInterface
    ) -> None:
        self.factory = factory

    def supported(self) -> bool:
        return True

    def read(self, action: str = "list", target: str = "") -> BaseResult:
        manager = self.factory()
        match action:
            case "list":
                return manager.list_path_entries()
            case "backup-list":
                return manager.list_backups()
            case "backup-show":
                return manager.read_backup(target)
            case _:
                raise ValueError(f"Unknown PATH read action: {action}")

    def preview(self, request: MachineRequest) -> MachinePlan:
        manager = self.factory()
        current = manager.list_path_entries()
        require_success(current)
        before = list(current.path_entries or [])
        after = list(before)
        source = ""
        match request.action:
            case "add":
                if not request.target.strip():
                    raise ValueError("Choose a directory to add")
                validation = manager.validate_add(Path(request.target))
                require_success(validation)
                if validation.entry_path not in after:
                    if manager.platform == "Windows":
                        after.append(validation.entry_path)
                    else:
                        after.insert(0, validation.entry_path)
            case "remove":
                if not request.target.strip():
                    raise ValueError("Choose a PATH entry to remove")
                target = str(Path(request.target).expanduser().resolve())
                after = [entry for entry in before if entry != target]
            case "backup-restore":
                if request.target == ".path.json":
                    raise ValueError(
                        "Choose a dated backup from the list, not the latest-backup alias"
                    )
                content = manager.read_backup(request.target)
                require_success(content)
                after = (
                    content.path_string.split(content.separator)
                    if content.path_string and content.separator in (";", ":")
                    else []
                )
                if content.separator not in (";", ":") or after != list(
                    content.entries or []
                ):
                    raise ValueError("Backup PATH contents are inconsistent")
                source = json.dumps(
                    [
                        content.platform,
                        content.separator,
                        content.entries,
                        content.path_string,
                    ],
                    sort_keys=True,
                )
                if content.platform and content.platform != manager.platform:
                    raise ValueError(
                        "This backup belongs to a different operating system"
                    )
            case "backup-create":
                pass
            case _:
                raise ValueError(f"Unknown PATH action: {request.action}")
        description = f"{request.action}: {request.target}".rstrip(": ")
        if request.action in ("add", "remove", "backup-restore"):
            description += " · the current PATH is backed up before writing"
        if manager.platform != "Windows":
            description += " · Unix add/remove edit shell configuration; restore affects this WOMM process only"
        return MachinePlan(
            request, path_rows(before), path_rows(after), description, source
        )

    def apply(self, plan: MachinePlan) -> BaseResult:
        if self.preview(plan.request) != plan:
            return BaseResult(
                False, error="PATH or backup changed. Review a new preview."
            )
        manager = self.factory()
        request = plan.request
        match request.action:
            case "add":
                return manager.add_to_path(Path(request.target))
            case "remove":
                return manager.remove_from_path(Path(request.target))
            case "backup-create":
                return manager.create_backup()
            case "backup-restore":
                backup = manager.create_backup()
                if not backup.success:
                    return backup
                return manager.restore_backup(request.target)
            case _:
                return BaseResult(False, error="Unknown PATH action")
