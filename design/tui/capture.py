#!/usr/bin/env python3
"""Render the screens of the interface to SVG for the design page.

Run from the repository root:

    uv run python design/tui/capture.py

The captures use the sample backend, so they look the same on every
machine; only spinner frames and timings can differ between two runs.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Checkbox, Input, ProgressBar, Select, SelectionList

from womm.tui.app import WommApp
from womm.tui.sample import sample_backend
from womm.tui.widgets.operation import OperationPanel
from womm.tui.widgets.steps import StepList, StepState

SCREENS = Path(__file__).resolve().parent / "screens"
SIZE = (120, 36)


async def capture() -> None:
    """Drive the application and save one SVG per screen."""
    SCREENS.mkdir(exist_ok=True)
    for old in SCREENS.glob("*.svg"):
        old.unlink()
    app = WommApp(sample_backend())

    def save(name: str) -> None:
        app.save_screenshot(f"{name}.svg", str(SCREENS))
        print(f"design/tui/screens/{name}.svg")

    async with app.run_test(size=SIZE) as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("01-home")

        await pilot.press("2")
        await pilot.pause(0.3)
        app.query_one("#q-project_name", Input).value = "acme-api"
        app.query_one("#q-author_name", Input).value = "Florian"
        destination = app.query_one("#destination", Input)
        destination.value = "E:\\dev\\acme-api"
        await pilot.pause(0.2)
        save("02-create")
        app.action_run_view()
        await pilot.pause(0.3)
        save("03-create-confirm")
        await pilot.press("escape")

        await pilot.press("3")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("04-setup")

        # Mid-run state, set by hand so the capture is stable.
        panel = app.query_one("#setup OperationPanel", OperationPanel)
        steps = panel.query_one(StepList)
        timings = {"check": 0.4, "venv": 1.1}
        log = panel.query_one("RichLog")
        log.clear()  # type: ignore[attr-defined]
        for key, detail in (
            ("check", "python project"),
            ("venv", ".venv (CPython 3.13)"),
        ):
            steps.start(key)
            steps.finish(key, StepState.DONE, detail)
            next(s for s in steps.steps if s.key == key).elapsed = timings[key]
        steps.start("deps", "uv sync --all-groups")
        for key, line in (
            ("check", "$ python --version"),
            ("check", "Python 3.13.11"),
            ("venv", "$ uv venv .venv"),
            ("venv", "Creating virtual environment at: .venv"),
            ("deps", "$ uv sync --group dev"),
            ("deps", "Resolved 42 packages in 312ms"),
        ):
            panel.log_step(key, line, "command" if line.startswith("$") else "stdout")
        panel.query_one(ProgressBar).update(progress=2)
        await pilot.pause(0.3)
        save("05-setup-running")

        app.action_run_view()
        await pilot.pause()
        await pilot.press("y")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        for step, seconds in zip(
            steps.steps, (0.4, 1.1, 2.6, 0.9, 0.5, 0.9), strict=False
        ):
            step.elapsed = seconds if step.state is not StepState.SKIPPED else None
        steps.refresh()
        await pilot.pause(0.2)
        save("06-setup-done")

        await pilot.press("5")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("07-doctor")

        await pilot.press("6")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("08-deps")

        await pilot.press("7")
        await pilot.pause(0.3)
        await app.workers.wait_for_complete()
        save("09-path")

        await pilot.press("8")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("11-context")

        app.show("path")
        view = app.current_view
        view.query_one("#machine-action", Select).value = "add"
        view.query_one("#machine-target", Input).value = r"C:\tools\bin"
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        app.action_run_view()
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("12-path-confirm")
        await pilot.press("escape")

        app.show("templates")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        view = app.current_view
        view.query_one("#template-action", Select).value = "show"
        view.query_one("#template-target", Input).value = "user/acme"
        app.action_run_view()
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("13-templates")
        view.query_one("#template-action", Select).value = "update"
        await pilot.pause(0.2)
        app.action_run_view()
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("14-template-update")
        await pilot.press("escape")

        app.show("context")
        view = app.current_view
        view.query_one("#machine-action", Select).value = "register"
        await pilot.pause(0.2)
        view.query_one("#machine-target", Input).value = r"C:\tools\process.py"
        view.query_one("#machine-label", Input).value = "Process files"
        view.query_one("#context-directory", Checkbox).value = False
        view.query_one("#context-background", Checkbox).value = False
        view.query_one("#context-file", Checkbox).value = True
        view.query_one("#context-root", Checkbox).value = True
        await pilot.pause(0.2)
        view.query_one("#machine-types", SelectionList).select("image")
        view.query_one("#machine-extensions", Input).value = ".custom"
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("15-context-scopes")

        app.show("system")
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("16-system")
        app.action_run_view()
        await pilot.pause(0.3)
        save("17-system-confirm")
        await pilot.press("escape")

        await pilot.press("ctrl+p")
        await pilot.pause(0.3)
        await pilot.press(*"set")
        await pilot.pause(0.5)
        save("10-command-palette")
        await pilot.press("escape")
        await pilot.resize_terminal(80, 24)
        app.show("create")
        app.current_view.scroll_home(animate=False)
        await pilot.pause(0.3)
        save("18-small-create")
        app.show("setup")
        app.query_one("#setup OperationPanel", OperationPanel).reveal()
        await pilot.pause(0.3)
        save("19-small-setup")
        app.show("system")
        app.action_run_view()
        await pilot.pause(0.3)
        save("20-small-confirm")
        await pilot.resize_terminal(40, 12)
        await pilot.pause(0.3)
        save("21-too-small")
        await pilot.press("escape")
        await pilot.resize_terminal(60, 18)
        app.show("templates")
        app.action_run_view()
        await app.workers.wait_for_complete()
        await pilot.pause(0.3)
        save("22-small-template")
        await pilot.press("escape")
        await pilot.resize_terminal(110, 30)
        app.show("path")
        await pilot.pause(0.3)
        app.current_view.query_one(Select).focus()
        await pilot.press("enter")
        await pilot.pause(0.3)
        save("23-select-popup")
        await pilot.press("escape")



if __name__ == "__main__":
    asyncio.run(capture())
