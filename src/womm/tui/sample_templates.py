"""Deterministic catalog for captures and UI-only tests, with no filesystem writes."""

from pathlib import Path, PurePosixPath

from ..shared.models.template_source import StoredVersion, TemplateEntry, TemplateOrigin
from ..shared.results.base import BaseResult
from ..shared.results.template_results import (
    ChangeKind,
    FileChange,
    TemplateUpdatePreview,
)
from .template_backend import TemplateActions, TemplatePlan, TemplateRequest


class SampleTemplates(TemplateActions):
    def list(self) -> tuple[TemplateEntry, ...]:
        return (
            TemplateEntry(
                "python",
                TemplateOrigin.OFFICIAL,
                Path("C:/womm/templates/python"),
                "1.0.0",
                "Python project with selected tooling",
            ),
            TemplateEntry(
                "javascript",
                TemplateOrigin.OFFICIAL,
                Path("C:/womm/templates/javascript"),
                "1.0.0",
                "JavaScript, React or Vue project",
            ),
            TemplateEntry(
                "acme",
                TemplateOrigin.USER,
                Path("E:/templates/acme/v2"),
                "0.1.1",
                "Acme team template",
                copied_from=Path("E:/dev/acme-template"),
                store_version=2,
                store_versions=2,
                store_history=(
                    StoredVersion(1, "2026-12-19", "0.1.0"),
                    StoredVersion(2, "2026-12-20", "0.1.1"),
                ),
            ),
        )

    def show(self, target: str) -> TemplateEntry:
        return next(entry for entry in self.list() if entry.qualified_id == target)

    def preview(self, request: TemplateRequest) -> TemplatePlan:
        preview = (
            TemplateUpdatePreview(
                True,
                changes=[
                    FileChange(
                        PurePosixPath("config.txt"),
                        ChangeKind.CONFLICT,
                        PurePosixPath("config.txt"),
                        PurePosixPath("config.txt"),
                        b"new value\n",
                    )
                ],
            )
            if request.action == "update"
            else None
        )
        return TemplatePlan(
            request,
            f"{request.action.title()} {request.target or request.destination}\nReview and confirm the requested operation.",
            "sample",
            "--- before/config.txt\n+++ after/config.txt\n@@ -1 +1 @@\n-old value\n+new value"
            if preview
            else "",
            preview,
        )

    def apply(self, plan: TemplatePlan, selected: tuple[str, ...] = ()) -> BaseResult:
        return BaseResult(
            True,
            message=f"{plan.request.action} completed (sample, {len(selected)} decisions)",
        )
