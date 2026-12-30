"""Large template reviews stay responsive and skip dependency subtrees."""

import asyncio
import os
from dataclasses import replace
from pathlib import Path
from threading import Event

from textual.widgets import Button, Label, Log, Select

from tests.unit.test_tui import run_app
from womm.tui.sample import sample_backend
from womm.tui.sample_templates import SampleTemplates
from womm.tui.template_backend import TemplatePlan, TemplateRequest, _tree
from womm.tui.views.templates import TemplateConfirmation, TemplatesView


def test_fingerprint_prunes_dependency_trees_without_missing_source_changes(
    tmp_path, monkeypatch
):
    root = tmp_path / "template"
    root.mkdir()
    tracked = root / "config.txt"
    tracked.write_text("before")
    ignored = {root / name for name in (".git", ".venv", "node_modules", "__pycache__")}
    for directory in ignored:
        directory.mkdir()
        (directory / "dependency.txt").write_text("ignored")
    original = os.scandir

    def scandir(path):
        assert Path(path) not in ignored, (
            "Fingerprint entered an excluded dependency tree"
        )
        return original(path)

    monkeypatch.setattr(os, "scandir", scandir)
    before = _tree(root)
    (root / ".venv" / "dependency.txt").write_text("changed dependency")
    assert _tree(root) == before
    tracked.write_text("after")
    assert _tree(root) != before
    after = _tree(root)
    (root / "new.txt").write_text("new source")
    assert _tree(root) != after


def test_large_diff_scrolls_without_rendering_every_row():
    async def scenario(app, pilot):
        app.animation_level = "none"
        diff = "\n".join(f"+ row {i:05d}: " + "long value " * 20 for i in range(20000))
        rendered = []
        original = Log.render_line

        def render_line(widget, y):
            if widget.id == "template-diff":
                rendered.append(widget.scroll_offset.y + y)
            return original(widget, y)

        from unittest.mock import patch

        with patch.object(Log, "render_line", render_line):
            await app.push_screen(
                TemplateConfirmation(
                    TemplatePlan(
                        TemplateRequest("update"), "Large preview", "test", diff
                    )
                )
            )
            await pilot.pause()
            log = app.screen.query_one("#template-diff", Log)
            assert log.line_count == 20000
            log.focus()
            await pilot.press("end")
            await pilot.pause(0.3)
            assert log.scroll_y > 19000
            assert any(row > 19000 for row in rendered)
            assert len(rendered) < 1000
            assert (
                app.screen.query_one("#template-confirm", Button).region.bottom
                < app.size.height
            )
            await pilot.press("escape")
            assert not isinstance(app.screen, TemplateConfirmation)

    run_app(scenario)


def test_preview_worker_shows_activity_while_ui_remains_responsive():
    started, release = Event(), Event()

    class Actions(SampleTemplates):
        def preview(self, request):
            started.set()
            assert release.wait(10)
            return super().preview(request)

    async def scenario(app, pilot):
        try:
            app.show("templates")
            view = app.query_one(TemplatesView)
            view.query_one("#template-action", Select).value = "update"
            await pilot.pause()
            view.action_run()
            await pilot.pause()
            # The worker thread can start after the UI is idle again.
            assert await asyncio.to_thread(started.wait, 10)
            assert "Preparing preview" in str(
                view.query_one("#template-status", Label).render()
            )
            assert view.query_one("#template-working").display
            app.set_focus(None)
            await pilot.press("5")
            assert app.current_view.id == "doctor"
            assert not isinstance(app.screen, TemplateConfirmation)
        finally:
            release.set()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert not view.query_one("#template-working").display
        await pilot.press("escape")
        assert not view._busy
        assert not view.query_one("#template-working").display

    run_app(scenario, replace(sample_backend(), template_actions=Actions()))
