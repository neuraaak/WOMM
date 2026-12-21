"""Read-only template previews followed by confirmed, stale-checked execution."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from ..interfaces.project.template_store_interface import TemplateStoreInterface
from ..services.project.destination_guard import check_destination
from ..services.project.template_extraction_service import TemplateExtractionService
from ..shared.models.template_source import TemplateEntry, TemplateOrigin
from ..shared.results.base import BaseResult
from ..shared.results.template_results import TemplateUpdatePreview
from ..ui.project.templates.template_diff import update_diff


@dataclass(frozen=True)
class TemplateRequest:
    action: str
    target: str = ""
    source: str = ""
    destination: str = ""
    version: str = ""
    project: str = ""
    name: str = "my-template"
    description: str = "A Copier template"
    excludes: tuple[str, ...] = ()
    publish: bool = True


@dataclass(frozen=True)
class TemplatePlan:
    request: TemplateRequest
    summary: str
    fingerprint: str
    diff: str = ""
    update: TemplateUpdatePreview | None = None


def _tree(path: Path) -> str:
    digest = hashlib.sha256()
    if not path.exists():
        return "absent"
    excluded = {".git", ".venv", "node_modules", "__pycache__"}
    entries: list[Path] = []

    def failed(error: OSError) -> None:
        raise error

    # Prune before descending: filtering rglob results still walks every
    # dependency/cache file, which can be very expensive on Windows.
    for directory, directories, files in path.walk(on_error=failed):
        directories[:] = [name for name in directories if name not in excluded]
        entries.extend(
            directory / name for name in (*directories, *files) if name not in excluded
        )
    for item in sorted(entries):
        relative = item.relative_to(path)
        digest.update(str(relative).encode())
        digest.update(str(item.lstat().st_mode).encode())
        if item.is_symlink():
            digest.update(str(item.readlink()).encode())
        elif item.is_file():
            with item.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
    return digest.hexdigest()


def _checked(result):
    if not result.success:
        raise ValueError(result.error or "Template operation failed")
    return result


class TemplateActions:
    """Adapt the existing catalog, extraction and update interfaces."""

    def list(self) -> tuple[TemplateEntry, ...]:
        return tuple(_checked(TemplateStoreInterface().list_templates()).entries or [])

    def show(self, target: str) -> TemplateEntry:
        result = _checked(TemplateStoreInterface().show_template(target))
        if result.entry is None:
            raise ValueError("Template not found")
        return result.entry

    def preview(self, request: TemplateRequest) -> TemplatePlan:
        request = replace(
            request,
            source=str(Path(request.source).expanduser().resolve())
            if request.source
            else "",
            destination=str(Path(request.destination).expanduser().resolve())
            if request.destination
            else "",
            project=str(Path(request.project).expanduser().resolve())
            if request.project
            else "",
        )
        interface = TemplateStoreInterface()
        entries = self.list()
        parts = [repr(entries), repr(request)]
        diff = ""
        update = None
        if request.action == "init":
            if request.excludes and not request.source:
                raise ValueError("Extraction exclusions require a source project")
            if not request.destination:
                raise ValueError("Choose a destination")
            destination = Path(request.destination).expanduser().resolve()
            check_destination(destination, force=False)
            parts.append(_tree(destination))
            summary = f"Create template skeleton at {destination}\nName: {request.name}\nDescription: {request.description}\nNo overwrite. Does not register the skeleton automatically."
            if request.source:
                source = Path(request.source).expanduser().resolve()
                extraction = TemplateExtractionService().plan(
                    source, destination, request.excludes
                )
                parts.extend([repr(extraction), _tree(source)])
                summary += f"\nExtract tracked files from {source}\nExcludes: {', '.join(request.excludes) or 'none'}"
        elif request.action == "add":
            if not request.source:
                raise ValueError("Choose a source directory")
            source = Path(request.source).expanduser().resolve()
            result = _checked(interface.preview_template(request.target, source))
            parts.append(_tree(source))
            summary = f"Register {result.entry.qualified_id} from {source}\nWOMM copies the source into its versioned store."
        else:
            if not request.target:
                raise ValueError("Choose a template identifier or update target")
            if request.action == "update":
                update = _checked(
                    interface.plan_update(
                        request.target,
                        Path(request.source).expanduser().resolve()
                        if request.source
                        else None,
                        Path(request.project).expanduser().resolve()
                        if request.project
                        else None,
                    )
                )
                diff = update_diff(update)
                parts.extend([repr(update.changes), str(update.other_ids), diff])
                roots = [update.template, update.entry.source if update.entry else None]
                if update.plan and update.plan[0] is not None:
                    roots.append(update.plan[0].project)
                for root in roots:
                    if root is not None:
                        parts.append(_tree(root))
                summary = f"Update {request.target}\nTemplate directory: {update.template}\nRefresh catalog copy: {request.publish}\nAutomatic changes are applied. Select optional changes to take the project's version; unselected ones keep the template."
                if update.other_ids:
                    summary += f"\nOther linked entries need a separate refresh: {', '.join(update.other_ids)}"
            else:
                entry = self.show(request.target)
                if entry.origin is not TemplateOrigin.USER:
                    raise ValueError("Official templates are read-only")
                parts.append(_tree(entry.storage or entry.source))
                if request.action == "remove":
                    summary = (
                        f"Unregister {entry.qualified_id}\n"
                        + (
                            f"Delete WOMM's copy and ALL its kept versions at {entry.storage}.\n"
                            if entry.storage
                            else "No stored copy will be deleted.\n"
                        )
                        + f"The original directory {entry.copied_from or entry.source} is kept."
                    )
                elif request.action == "rollback":
                    versions = [item.number for item in entry.store_history]
                    version = (
                        int(request.version.removeprefix("v"))
                        if request.version
                        else max(
                            (n for n in versions if n < entry.store_version), default=0
                        )
                    )
                    if not version or version not in versions:
                        raise ValueError("Choose an existing stored version (vN)")
                    request = replace(
                        request, target=entry.qualified_id, version=f"v{version}"
                    )
                    summary = f"Render {entry.qualified_id} from v{version} instead of v{entry.store_version}\nAll versions are kept."
                else:
                    raise ValueError(f"Unknown template action: {request.action}")
        parts[1] = repr(request)
        fingerprint = hashlib.sha256(repr(parts).encode()).hexdigest()
        return TemplatePlan(request, summary, fingerprint, diff, update)

    def apply(self, plan: TemplatePlan, selected: tuple[str, ...] = ()) -> BaseResult:
        fresh = self.preview(plan.request)
        if fresh.fingerprint != plan.fingerprint:
            return BaseResult(
                False, error="Template, source or catalog changed; review a new preview"
            )
        request = plan.request
        interface = TemplateStoreInterface()
        if request.action == "add":
            return interface.add_template(
                request.target, Path(request.source).expanduser().resolve()
            )
        if request.action == "remove":
            return interface.remove_template(request.target)
        if request.action == "rollback":
            return interface.rollback_template(request.target, request.version or None)
        if request.action == "init":
            return interface.init_template(
                Path(request.destination).expanduser().resolve(),
                answers={
                    "template_name": request.name,
                    "template_description": request.description,
                },
                defaults=True,
                source=Path(request.source).expanduser().resolve()
                if request.source
                else None,
                excludes=request.excludes,
            )
        if fresh.update is None:
            return BaseResult(False, error="Missing update preview")
        allowed = {str(change.source) for change in fresh.update.questions()}
        if not set(selected).issubset(allowed):
            return BaseResult(False, error="Unknown update decision")
        decisions = {PurePosixPath(path): path in selected for path in allowed}
        return interface.apply_update(fresh.update, decisions, publish=request.publish)
