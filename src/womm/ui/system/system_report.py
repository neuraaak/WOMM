"""Shared, literal rows for System detection and process-scoped PATH refresh."""

from __future__ import annotations

from rich.console import Console

from ...shared.results.system_results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)
from ..common.check_lines import CheckLine, summarize
from ..common.command_log import command_log_text
from ..common.inline_progress import wants_plain

PROCESS_SCOPE = "Only this WOMM process and its future child commands receive the refreshed PATH. The parent terminal and registry values are unchanged."
UNIX_REFRESH_HINT = "On Unix, open a new shell or reload its configuration in that shell; WOMM cannot refresh its parent terminal."


def detection_rows(result: SystemDetectionResult) -> tuple[CheckLine, ...]:
    if not result.success:
        return (
            CheckLine("failed", "System detection", (result.error or result.message,)),
        )
    data = result.system_data or {}
    rows = []
    for key, value in data.get("system_info", {}).items():
        rows.append(
            CheckLine(
                "info",
                str(key).replace("_", " ").capitalize(),
                (repr(value) if key.endswith("separator") else str(value),),
            )
        )
    for category in ("package_managers", "dev_environments"):
        for name, info in data.get(category, {}).items():
            available = bool(info.get("available"))
            detail = " · ".join(
                str(value)
                for value in (
                    info.get("version"),
                    info.get("path"),
                    info.get("description"),
                )
                if value
            )
            rows.append(
                CheckLine(
                    "ok" if available else "warning",
                    f"{'Package manager' if category == 'package_managers' else 'Development environment'} / {name}",
                    (detail or ("available" if available else "not found"),),
                )
            )
    for name, advice in data.get("recommendations", {}).items():
        rows.append(
            CheckLine(
                "info",
                f"Recommendation / {str(name).replace('_', ' ')}",
                (str(advice),),
            )
        )
    return tuple(rows)


def refresh_rows(
    result: EnvironmentRefreshResult, accessible: bool
) -> tuple[CheckLine, ...]:
    if not result.success:
        return (
            CheckLine(
                "failed", "Environment refresh", (result.error or result.message,)
            ),
            CheckLine("info", "Scope", (PROCESS_SCOPE,)),
        )
    rows = [
        CheckLine(
            "ok" if result.path_refreshed else "skipped",
            "Environment refresh",
            (result.message or result.refresh_method,),
        ),
        CheckLine(
            "info",
            "Scope",
            (PROCESS_SCOPE if result.platform == "windows" else UNIX_REFRESH_HINT,),
        ),
    ]
    if result.path_refreshed:
        rows.append(
            CheckLine(
                "ok" if accessible else "warning",
                "WOMM accessibility",
                (
                    "verified"
                    if accessible
                    else "not verified; open a new terminal if needed",
                ),
            )
        )
    return tuple(rows)


def print_system_rows(
    rows: tuple[CheckLine, ...], *, console: Console, plain: bool = False
) -> None:
    plain = wants_plain(plain, console)
    marks = {"ok": "✔", "warning": "▲", "failed": "✘", "skipped": "–", "info": "·"}
    for row in rows:
        label = row.state if plain else marks[row.state]
        console.print(
            command_log_text(label, " · ".join((row.name, *row.cells)), plain=plain)
        )
    console.print(command_log_text("", summarize(rows), plain=plain))
