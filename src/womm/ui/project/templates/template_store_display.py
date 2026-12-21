"""Compact, literal template results and unified update previews for the shell."""

from __future__ import annotations

from contextvars import ContextVar

import typer

from ....shared.models.template_source import TemplateEntry
from ....shared.results.project_results import ProjectCreationResult
from ....shared.results.template_results import (
    TemplateExtractionReport,
    TemplateListResult,
    TemplateStoreResult,
    TemplateUpdatePreview,
    TemplateUpdateResult,
)
from ...common.command_log import command_log_text
from ...common.inline_progress import wants_plain
from ...common.logging import ezconsole
from .template_diff import update_diff

_PLAIN: ContextVar[bool] = ContextVar("template_plain", default=False)


def set_plain(plain: bool, context: typer.Context) -> None:
    token = _PLAIN.set(plain)
    context.call_on_close(lambda: _PLAIN.reset(token))


def _line(message: str, status: str = "") -> None:
    ezconsole.print(
        command_log_text(status, message, plain=wants_plain(_PLAIN.get(), ezconsole))
    )


def _entry(entry: TemplateEntry, verbose: bool) -> None:
    _line(
        f"{entry.qualified_id} · {entry.version or 'unknown'} · {entry.description or 'No description'}"
    )
    if verbose:
        _line(f"Source: {entry.source}")
        _line(f"Copied from: {entry.copied_from or '—'}")
        if entry.store_version:
            _line(
                f"Stored version: v{entry.store_version} ({entry.store_versions} kept)"
            )
            for version in entry.store_history:
                _line(
                    f"{'*' if version.number == entry.store_version else ' '} v{version.number} · {version.template_version} · {version.created}"
                )


def render_template_list(result: TemplateListResult, *, verbose: bool = False) -> None:
    if not result.success:
        _line(result.error or "Failed to list templates", "failed")
        return
    for entry in result.entries or []:
        _entry(entry, verbose)
    _line(result.message or "No template registered", "ok")


def render_template_result(
    result: TemplateStoreResult, *, verbose: bool = False
) -> None:
    _line(
        result.message if result.success else result.error,
        "ok" if result.success else "failed",
    )
    if result.success and result.entry is not None:
        _entry(result.entry, verbose)


def render_template_creation_result(
    result: ProjectCreationResult, *, verbose: bool = False
) -> None:
    _line(
        result.message if result.success else result.error,
        "ok" if result.success else "failed",
    )
    if result.project_path is not None:
        _line(f"Project path: {result.project_path}")
    for warning in result.warnings or []:
        _line(warning, "warning")
    if verbose and result.project_type:
        _line(f"Template: {result.project_type}")


def render_extraction_report(
    report: TemplateExtractionReport, *, verbose: bool = False
) -> None:
    _line("Extracted from the project")
    _line(f"Copied as is: {len(report.copied)} file(s)")
    _line(f"With names replaced: {len(report.transformed)} file(s)")
    _line(f"Excluded: {len(report.excluded)} file(s)")
    for variable, name in report.variables.items():
        _line(
            f"{name} -> {variable} ({report.replacements.get(variable, 0)} occurrence(s))"
        )
    if verbose:
        for path in report.transformed:
            _line(f"Names replaced: {path}")
        for path, reason in report.excluded:
            _line(f"Excluded: {path} ({reason})")
        for location in report.residuals:
            _line(f"Residual: {location}")
    if report.residuals:
        _line(
            f"{len(report.residuals)} line(s) still mention the project name", "warning"
        )
    for warning in report.warnings:
        _line(warning, "warning")
    _line(
        "Name replacement is heuristic: review the template before sharing it",
        "warning",
    )


def render_update_preview(
    preview: TemplateUpdatePreview, *, verbose: bool = False
) -> None:
    _line(f"Template update: {preview.template or '-'}")
    if preview.entry:
        _line(f"Store entry: {preview.entry.qualified_id}")
    _line(
        f"Already up to date: {preview.unchanged} file(s) · Your edits kept: {preview.kept} file(s)"
    )
    for change in preview.changes:
        _line(
            f"{change.kind}: {change.source}"
            + (f" · {change.reason}" if change.reason else "")
        )
    _line(update_diff(preview))
    if preview.other_ids:
        _line(
            "Several store entries come from this template: "
            + ", ".join(preview.other_ids),
            "warning",
        )
    if verbose and preview.report:
        render_extraction_report(preview.report, verbose=True)


def render_update_result(
    result: TemplateUpdateResult, *, verbose: bool = False
) -> None:
    if not result.success:
        _line(result.error or "Template update failed", "failed")
        return
    _line(result.message or "Template updated", "ok")
    if result.outcome:
        outcome = result.outcome
        if outcome.version:
            _line(
                f"Template updated: version {outcome.version[0]} -> {outcome.version[1]}"
            )
        _line(f"Written: {len(outcome.written)}, removed: {len(outcome.removed)}")
        if verbose:
            for path in outcome.written:
                _line(f"Written: {path}")
            for path in outcome.removed:
                _line(f"Removed: {path}")
        for path in outcome.pending:
            _line(f"Pending: {path}; run womm template update -I to decide", "warning")
    if result.store_error:
        _line(f"Template updated, store not updated: {result.store_error}", "warning")
    elif result.entry:
        _line(
            f"Store refreshed: {result.entry.qualified_id} (v{result.entry.store_version})",
            "ok",
        )


__all__ = [
    "render_extraction_report",
    "render_template_list",
    "render_template_result",
    "render_update_preview",
    "render_update_result",
]
