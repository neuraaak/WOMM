"""Machine data for design captures; no calls to the user's machine."""

from __future__ import annotations

from ..shared.models.machine import MachinePlan, MachineRequest, MachineRow
from ..shared.results.base import BaseResult
from ..shared.results.context_results import BackupFileListResult, ContextEntriesResult
from ..shared.results.system_results import PathBackupListResult, PathOperationResult
from ..ui.common.machine_display import result_rows


class SampleMachine:
    def __init__(self, context: bool = False) -> None:
        self.context = context

    def supported(self) -> bool:
        return True

    def read(self, action: str = "list", target: str = "") -> BaseResult:
        del target
        if action == "backup-list":
            return (
                BackupFileListResult(True)
                if self.context
                else PathBackupListResult(True)
            )
        if self.context:
            return ContextEntriesResult(
                True,
                entries={
                    "directory": [
                        {
                            "key_name": "womm",
                            "display_name": "WOMM CLI",
                            "command": '"womm.exe" "%V"',
                        }
                    ],
                    "background": [
                        {
                            "key_name": "womm",
                            "display_name": "WOMM CLI",
                            "command": '"womm.exe" "%V"',
                        }
                    ],
                },
            )
        return PathOperationResult(
            True,
            path_entries=[
                r"C:\Python313",
                r"C:\Users\dev\.local\bin",
                r"E:\old-tool\bin",
            ],
        )

    def preview(self, request: MachineRequest) -> MachinePlan:
        before = result_rows(self.read())
        after = before
        if request.action in ("add", "register"):
            row = MachineRow(
                "background" if self.context else "PATH",
                request.target,
                request.label if self.context else "exists",
            )
            after = (*before, row)
        elif request.action in ("remove", "unregister"):
            after = tuple(row for row in before if row.key != request.target)
        return MachinePlan(
            request, before, after, "Sample operation; no machine is changed"
        )

    def apply(self, plan: MachinePlan) -> BaseResult:
        del plan
        return BaseResult(True, message="Sample operation completed")
