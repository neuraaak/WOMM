"""The interactive docs widgets match the templates, the CLI and each other.

The committed fragments must be current, the commands of the generator must give
the project the form describes, the browser must render what is tested here, and
the demo must replay what the CLI displays today.
"""

from __future__ import annotations

import json
import re
import runpy
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from womm.cli import womm

ROOT = Path(__file__).parents[2]
WIDGETS = runpy.run_path(str(ROOT / ".scripts/dev/generate_docs_widgets.py"))
RECORDER = runpy.run_path(str(ROOT / ".scripts/dev/record_docs_demo.py"))

MODEL: dict[str, Any] = WIDGETS["build_model"]()
FIELDS: list[dict[str, Any]] = [f for g in MODEL["groups"] for f in g["fields"]]
SHELLS = ["bash", "powershell"]
HOSTILE = "it's $HOME `x` </script> é😀 & \\"


def _changes(field: dict[str, Any]) -> list[Any]:
    if "choices" in field:
        return [choice["value"] for choice in field["choices"]]
    if isinstance(field["value"], bool):
        return [True, False]
    return ["", HOSTILE]


# Each use case, alone then with each field changed in turn.
ANSWERS = [
    use_case["values"] | change
    for use_case in MODEL["useCases"]
    for change in [{}, *({f["name"]: c} for f in FIELDS for c in _changes(f))]
]


def test_committed_fragments_are_current():
    for path, expected in WIDGETS["render_all"]().items():
        assert path.read_text(encoding="utf-8") == expected, (
            f"{path.name} is out of date: run `uv run poe docs-widgets`"
        )


def _split(command: str) -> list[str]:
    """Split a command as bash does; shlex keeps the escaped line breaks."""
    return shlex.split(command.replace("\\\n", ""))


def _create(answers: dict[str, Any], folder: Path) -> dict[str, Any]:
    """Run a generated command and return the choices the project recorded."""
    answers = answers | {"destination": str(folder), "setup": False}
    command = WIDGETS["render_command"](MODEL, answers, "bash")
    program, *arguments = _split(command)
    assert program == "womm"
    result = CliRunner().invoke(womm, arguments)
    assert result.exit_code == 0, (command, result.output)
    written = (folder / ".womm-template.json").read_text(encoding="utf-8")
    return json.loads(written)["choices"]


@pytest.mark.parametrize("use_case", MODEL["useCases"], ids=lambda case: case["id"])
@pytest.mark.parametrize("variant", ["initial", "flipped", "last-choice"])
def test_command_creates_the_project_the_form_describes(use_case, variant, tmp_path):
    answers = dict(use_case["values"])
    if variant != "initial":
        answers |= {"description": 'It\'s "mine"', "author_name": "Zoé & co"}
    for field in FIELDS:
        if field["key"] is None or field["name"] in use_case["values"]:
            continue
        if variant == "flipped" and isinstance(field["value"], bool):
            answers[field["name"]] = not field["value"]
        elif variant == "last-choice" and "choices" in field:
            answers[field["name"]] = field["choices"][-1]["value"]

    choices = _create(answers, tmp_path / "project")

    values = WIDGETS["resolve_values"](MODEL, answers)
    asked = [f for f in FIELDS if f["key"] and WIDGETS["applies"](f, values)]
    assert asked
    for field in asked:
        if values[field["name"]] != "":  # Empty: the template default applies.
            assert choices[field["key"]] == values[field["name"]], field["name"]


def test_arguments_survive_the_shell():
    answers = {"description": HOSTILE, "destination": HOSTILE}
    command = WIDGETS["render_command"](MODEL, answers, "bash")
    arguments = _split(command)
    assert arguments[3] == HOSTILE
    assert f"description={HOSTILE}" in arguments
    command = WIDGETS["render_command"](MODEL, answers, "powershell")
    assert f"'description={HOSTILE.replace("'", "''")}'" in command


@pytest.mark.parametrize(
    "template,name,refused",
    [
        ("official/python", "My.App_1", False),
        ("official/python", "-app", True),
        ("official/javascript", "@scope/app", False),
        ("official/javascript", "MyApp", True),
    ],
)
def test_invalid_project_name_is_reported(template, name, refused):
    answers = {"template": template, "project_name": name}
    notes = WIDGETS["render_notes"](MODEL, answers)
    assert ("refuses this project name" in notes) is refused


@pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
def test_browser_renders_the_same_commands():
    answers = [*ANSWERS, {"template": "official/javascript", "project_name": "@a/b"}]
    cases = [(answer, shell) for answer in answers for shell in SHELLS]
    harness = """
        const { readFileSync } = require("node:fs");
        const { runInThisContext } = require("node:vm");
        globalThis.document$ = { subscribe() {} };
        runInThisContext(readFileSync(process.argv[1], "utf8"));
        const { model, cases } = JSON.parse(readFileSync(0, "utf8"));
        const rendered = cases.map(([answers, shell]) => [
          renderCommand(model, answers, shell),
          renderNotes(model, answers),
        ]);
        process.stdout.write(JSON.stringify(rendered));
    """
    result = subprocess.run(
        [
            shutil.which("node"),
            "-e",
            harness,
            str(ROOT / "docs/javascripts/command-generator.js"),
        ],
        input=json.dumps({"model": MODEL, "cases": cases}),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == [
        [
            WIDGETS["render_command"](MODEL, answer, shell),
            WIDGETS["render_notes"](MODEL, answer),
        ]
        for answer, shell in cases
    ]


def _session(recording: dict[str, Any]) -> list[tuple[str, list[str]]]:
    """Return the commands and their results, without tool output or timings."""
    session = []
    for command in recording["commands"]:
        lines: list[Any] = []
        for frame in command["frames"]:
            lines[frame["from"] :] = frame["lines"]
        text = re.sub(r"\d+\.\d+s", "", RECORDER["screen_text"](lines))
        # Lines such as "[uv environment] ..." repeat what each tool prints.
        results = r"✔ .*|(?:Create|Setup) project .*|\[(?:ok|path)\] .*|\d+ passed.*"
        kept = [line for line in text.splitlines() if re.fullmatch(results, line)]
        session.append((command["command"], [" ".join(line.split()) for line in kept]))
    return session


@pytest.mark.native_shard("python")
@pytest.mark.e2e
@pytest.mark.skipif(sys.platform == "win32", reason="requires a pseudo-terminal")
def test_recorded_demo_shows_the_current_output():
    committed = json.loads(RECORDER["RECORDING"].read_text(encoding="utf-8"))

    current = RECORDER["record"]()

    hint = "the demo is out of date: run `uv run poe docs-demo` then `docs-widgets`"
    assert all(results for _, results in _session(current))
    assert _session(current) == _session(committed), hint
    assert current["files"] == committed["files"], hint
    assert current["pyproject"] == committed["pyproject"], hint


def test_recorder_refuses_an_unknown_terminal_sequence():
    screen = RECORDER["Screen"]()
    with pytest.raises(ValueError, match="Unsupported terminal sequence"):
        screen.feed("\x1b[2J")
