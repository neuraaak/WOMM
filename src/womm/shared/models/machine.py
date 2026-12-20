"""Frozen requests and previews for changes to the user's machine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..results.base import BaseResult


@dataclass(frozen=True)
class MachineRow:
    group: str
    key: str
    value: str = ""
    detail: str = ""


@dataclass(frozen=True)
class MachineRequest:
    action: str
    target: str = ""
    label: str = ""
    icon: str = "auto"
    contexts: tuple[str, ...] = ("directory", "background")
    file_types: tuple[str, ...] = ()
    extensions: tuple[str, ...] = ()
    selected: tuple[str, ...] = ()


@dataclass(frozen=True)
class MachinePlan:
    request: MachineRequest
    before: tuple[MachineRow, ...]
    after: tuple[MachineRow, ...]
    description: str
    # Includes backup content so changes after confirmation invalidate the plan.
    source: str = ""


class MachineActions(Protocol):
    def supported(self) -> bool: ...
    def read(self, action: str = "list", target: str = "") -> BaseResult: ...
    def preview(self, request: MachineRequest) -> MachinePlan: ...
    def apply(self, plan: MachinePlan) -> BaseResult: ...
