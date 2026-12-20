#!/usr/bin/env python3
"""Render the screens of the Textual prototype to SVG for the design page.

Run from the repository root, with the ``tui`` extra installed:

    uv run --extra tui python design/tui/capture.py

The captures use the sample backend, so they look the same on every
machine; only spinner frames and timings can differ between two runs.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Input, ProgressBar

from womm.tui.app import WommApp
from womm.tui.sample import sample_backend
from womm.tui.widgets.operation import OperationPanel
from womm.tui.widgets.steps import StepList, StepState

SCREENS = Path(__file__).resolve().parent / "screens"
SIZE = (120, 36)


async def capture() -> None:
    """Drive the application and save one SVG per screen."""
    SCREENS.mkdir(exist_ok=True)
    app = WommApp(sample_backend())

    def save(name: str) -> None:
        app.save_screenshot(f"{name}.svg", str(SCREENS))
        print(f"design/tui/screens/{name}.svg")

    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause(0.5)
        save("01-home")

        app.show("create")
        await pilot.pause(0.3)
        app.query_one("#q-project_name", Input).value = "acme-api"
        app.query_one("#q-author_name", Input).value = "Florian"
        await pilot.pause(0.2)
        save("02-create")
        app.action_run_view()
        await pilot.pause(0.3)
        save("03-create-confirm")
        await pilot.press("escape")

        app.show("setup")
        await pilot.pause(0.3)
        save("04-setup")

        # Mid-run state, set by hand so the capture is stable.
        panel = app.query_one("#setup OperationPanel", OperationPanel)
        steps = panel.query_one(StepList)
        timings = {"detect": 0.6, "venv": 1.2}
        for key, detail in (
            ("detect", "python project"),
            ("venv", ".venv (CPython 3.13)"),
        ):
            steps.start(key)
            steps.finish(key, StepState.DONE, detail)
            steps.steps[[s.key for s in steps.steps].index(key)].elapsed = timings[key]
        steps.start("deps", "uv sync --all-groups")
        for line in (
            "$ inspect .",
            "python project, pyproject.toml found",
            "$ uv venv .venv",
            "Using CPython 3.13.11",
            "Creating virtual environment at: .venv",
            "$ uv sync --all-groups",
            "Resolved 42 packages in 312ms",
        ):
            panel._log(line)  # noqa: SLF001 - capture script
        panel.query_one(ProgressBar).update(progress=2)
        await pilot.pause(0.3)
        save("05-setup-running")

        app.action_run_view()
        await pilot.pause(1.0)
        for step, seconds in zip(
            steps.steps, (0.6, 1.2, 2.4, 1.0, 0.5, 0.7), strict=False
        ):
            step.elapsed = seconds if step.state is not StepState.SKIPPED else None
        steps.refresh()
        await pilot.pause(0.2)
        save("06-setup-done")

        app.show("doctor")
        await pilot.pause(0.5)
        save("07-doctor")

        app.show("deps")
        await pilot.pause(0.5)
        save("08-deps")

        app.show("path")
        await pilot.pause(0.3)
        save("09-planned-path")

        await pilot.press("ctrl+p")
        await pilot.pause(0.3)
        await pilot.press(*"setup")
        await pilot.pause(0.5)
        save("10-command-palette")


if __name__ == "__main__":
    asyncio.run(capture())
