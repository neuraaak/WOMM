"""Literal unified diffs shared by template previews in the TUI and CLI."""

from __future__ import annotations

from difflib import unified_diff

from ....shared.results.template_results import TemplateUpdatePreview


def content_diff(name: str, before: bytes, after: bytes) -> str:
    if before == after:
        return ""
    if b"\x00" in before or b"\x00" in after:
        return f"{name}: binary content changed ({len(before)} -> {len(after)} bytes)\n"
    try:
        old, new = before.decode(), after.decode()
    except UnicodeDecodeError:
        return (
            f"{name}: non-text content changed ({len(before)} -> {len(after)} bytes)\n"
        )
    lines = unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"before/{name}",
        tofile=f"after/{name}",
    )
    return "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
        for line in lines
    )


def update_diff(preview: TemplateUpdatePreview) -> str:
    """Show actual before/after content, including decision-dependent changes."""
    sections = []
    if preview.template is not None:
        for change in preview.changes:
            path = (
                preview.template / "template" / str(change.current)
                if change.current
                else None
            )
            before = path.read_bytes() if path is not None and path.is_file() else b""
            sections.append(
                f"{change.kind}: {change.source}\n"
                + content_diff(
                    str(change.target or change.current or change.source),
                    before,
                    change.content or b"",
                )
            )
    if (
        not preview.changes
        and preview.report is None
        and preview.entry is not None
        and preview.template is not None
    ):
        before, after = preview.entry.source, preview.template
        names = {
            path.relative_to(root)
            for root in (before, after)
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(root).parts
        }
        for name in sorted(names):
            old, new = before / name, after / name
            sections.append(
                content_diff(
                    str(name),
                    old.read_bytes() if old.is_file() else b"",
                    new.read_bytes() if new.is_file() else b"",
                )
            )
    return (
        "\n".join(section for section in sections if section) or "No content changes."
    )
