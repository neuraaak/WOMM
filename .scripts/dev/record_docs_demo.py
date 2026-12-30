#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# RECORD_DOCS_DEMO - Real terminal session of the docs demo
# ///////////////////////////////////////////////////////////////

"""Record the terminal session replayed by the animated docs demo.

``womm create official/python --setup`` really runs in a temporary folder, then
the tests of the project it created. What each command displayed over time and
the files of the project are written to ``includes/create-demo.json``.

The recording is committed because the setup installs dependencies, which the
docs build must not do. A native test records the session again and compares it.
It needs a pseudo-terminal, uv and git: Linux or macOS only.

Usage:
    uv run poe docs-demo
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import codecs
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

ROOT = Path(__file__).resolve().parents[2]
RECORDING = ROOT / "includes" / "create-demo.json"

COLUMNS = 96
LINES = 40
PROJECT = "hello-womm"
COMMANDS = [
    (
        "Create and set up",
        f"womm create official/python ./{PROJECT} --defaults "
        f"--data project_name={PROJECT} --setup",
    ),
    ("Run the tests", f"uv run --directory {PROJECT} pytest -q --no-cov"),
]

# The folder is shown on screen. Its replacement has the same length, so that
# the recorded layout stays exact.
WORKSPACE = Path("/tmp/womm-demo")  # noqa: S108
SHOWN_WORKSPACE = "/home/you/code"

# Sequences Rich writes to redraw its progress display, and line breaks.
_CONTROL = re.compile(r"\x1b\[([\d;?]*)([A-Za-z])|(\r?\n)|(\r)")
# What moves without carrying information: spinner glyph and elapsed times.
_MOTION = re.compile(r"[\u2800-\u28ff]|\d+\.\d+s")

# ///////////////////////////////////////////////////////////////
# TERMINAL
# ///////////////////////////////////////////////////////////////


class Screen:
    """Minimal terminal: colours, line feeds and the redraws made by Rich."""

    def __init__(self) -> None:
        """Start with an empty screen."""
        self._rows: list[list[tuple[str, str]]] = [[]]
        self._row = 0
        self._col = 0
        self._style: dict[str, str] = {}

    def feed(self, text: str) -> None:
        """Apply what a program wrote to the terminal."""
        end = 0
        for match in _CONTROL.finditer(text):
            self._write(text[end : match.start()])
            end = match.end()
            args, command, newline, carriage_return = match.groups()
            if newline:
                self._row += 1
                self._col = 0
                if self._row == len(self._rows):
                    self._rows.append([])
            elif carriage_return:
                self._col = 0
            elif command == "m":
                self._set_style([int(n) for n in args.split(";") if n] or [0])
            elif command == "A":
                self._row -= int(args or 1)
            elif command == "K":
                self._rows[self._row] = []
            elif command not in "hl":
                raise ValueError(f"Unsupported terminal sequence: {match[0]!r}")
        self._write(text[end:])

    def lines(self) -> list[list[list[str]]]:
        """Return the visible lines, as runs of ``[style, text]``."""
        lines: list[list[list[str]]] = []
        for row in self._rows:
            runs: list[list[str]] = []
            for char, style in row:
                if runs and runs[-1][0] == style:
                    runs[-1][1] += char
                else:
                    runs.append([style, char])
            if runs:
                runs[-1][1] = runs[-1][1].rstrip()
            lines.append([run for run in runs if run[1]])
        while lines and not lines[-1]:
            lines.pop()
        return lines

    def _write(self, text: str) -> None:
        row = self._rows[self._row]
        style = " ".join(self._style.values())
        for char in text:
            row.extend([(" ", "")] * (self._col - len(row)))
            row[self._col : self._col + 1] = [(char, style)]
            self._col += 1

    def _set_style(self, codes: list[int]) -> None:
        while codes:
            code = codes.pop(0)
            if code == 0:
                self._style = {}
            elif code in (1, 2):
                self._style[f"weight{code}"] = {1: "bold", 2: "dim"}[code]
            elif code in (38, 48):
                layer = "fg" if code == 38 else "bg"
                if codes.pop(0) == 5:
                    self._style[layer] = f"{layer}-{codes.pop(0)}"
                else:
                    red, green, blue = codes[:3]
                    del codes[:3]
                    self._style[layer] = f"{layer}#{red:02x}{green:02x}{blue:02x}"
            elif code in (39, 49):
                self._style.pop("fg" if code == 39 else "bg", None)
            elif 30 <= code <= 37 or 90 <= code <= 97:
                self._style["fg"] = f"fg-{code % 10}"
            elif 40 <= code <= 47:
                self._style["bg"] = f"bg-{code % 10}"


def screen_text(lines: list[list[list[str]]]) -> str:
    """Return the text of the lines of a screen."""
    return "\n".join("".join(text for _, text in line) for line in lines)


def to_frames(events: list[list[Any]]) -> list[dict[str, Any]]:
    """Keep the moments when the information on screen changed.

    Args:
        events: ``[seconds, text]`` for each write of the program.

    Returns:
        The time of each frame, and its lines from the first one that differs
        from the previous frame.
    """
    screen = Screen()
    frames: list[dict[str, Any]] = []
    shown: list[list[list[str]]] = []
    text = ""
    for index, (seconds, written) in enumerate(events):
        screen.feed(written)
        # A redraw is several writes in a row: wait until it is complete.
        if index + 1 < len(events) and events[index + 1][0] - seconds < 0.002:
            continue
        lines = screen.lines()
        last = index + 1 == len(events)
        new_text = _MOTION.sub("", screen_text(lines))
        if lines == shown or (new_text == text and not last):
            continue
        text = new_text
        same = 0
        while same < min(len(lines), len(shown)) and lines[same] == shown[same]:
            same += 1
        frames.append({"seconds": seconds, "from": same, "lines": lines[same:]})
        shown = lines
    return frames


# ///////////////////////////////////////////////////////////////
# RECORDING
# ///////////////////////////////////////////////////////////////


def _environment() -> dict[str, str]:
    """Return a neutral environment: no personal setting reaches the screen."""
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("The demo needs uv")
    folders = [Path(sys.executable).parent, Path(uv).parent]
    # Needed to download the dependencies, or to reuse what uv already has.
    kept = re.compile(
        r"(https?|all|no)_proxy|.*_CERT.*|.*_CA_BUNDLE|UV_(CACHE|PYTHON_INSTALL)_DIR",
        re.IGNORECASE,
    )
    return {name: os.environ[name] for name in os.environ if kept.fullmatch(name)} | {
        "HOME": os.environ["HOME"],
        "PATH": os.pathsep.join([*map(str, folders), "/usr/local/bin:/usr/bin:/bin"]),
        "LANG": "C.UTF-8",
        "COLUMNS": str(COLUMNS),
        "LINES": str(LINES),
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "WOMM_HOME": str(WORKSPACE / ".womm"),
        # Same interpreter for WOMM and for the project it creates.
        "UV_PYTHON": f"{sys.version_info.major}.{sys.version_info.minor}",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "init.defaultBranch",
        "GIT_CONFIG_VALUE_0": "main",
    }


def _shorten(text: str, path: str) -> str:
    """Hide where the tools and the temporary folder are on this machine."""
    text = text.replace(str(WORKSPACE), SHOWN_WORKSPACE)
    for folder in path.split(os.pathsep):
        text = text.replace(f"$ {folder}/", "$ ")
    return text


def _run(command: str) -> list[list[Any]]:
    """Run a command in a pseudo-terminal and time what it writes."""
    import fcntl
    import termios

    environment = _environment()
    controller, terminal = os.openpty()
    size = struct.pack("HHHH", LINES, COLUMNS, 0, 0)
    fcntl.ioctl(terminal, termios.TIOCSWINSZ, size)

    events: list[list[Any]] = []
    decoder = codecs.getincrementaldecoder("utf-8")()
    start = time.perf_counter()
    program, *arguments = command.split()
    with subprocess.Popen(
        [shutil.which(program, path=environment["PATH"]) or program, *arguments],
        cwd=WORKSPACE,
        env=environment,
        stdin=terminal,
        stdout=terminal,
        stderr=terminal,
    ) as process:
        os.close(terminal)
        while True:
            try:
                written = os.read(controller, 65536)
            except OSError:  # Linux reports the end of the program this way.
                break
            if not written:
                break
            seconds = round(time.perf_counter() - start, 3)
            events.append([seconds, decoder.decode(written)])
    os.close(controller)
    if process.returncode:
        output = "".join(text for _, text in events)
        raise RuntimeError(f"{command} failed:\n{output}")
    return [[at, _shorten(text, environment["PATH"])] for at, text in events]


def record() -> dict[str, Any]:
    """Run the whole session in a temporary folder.

    Returns:
        The commands with their frames, the top-level files of the project and
        its ``pyproject.toml``.

    Raises:
        RuntimeError: If a command fails.
        FileExistsError: If the temporary folder is already there.
    """
    WORKSPACE.mkdir()
    try:
        commands = [
            {"label": label, "command": command, "frames": to_frames(_run(command))}
            for label, command in COMMANDS
        ]
        project = WORKSPACE / PROJECT
        # Left by the tests, not by the creation.
        ignored = {".pytest_cache", ".coverage", "__pycache__"}
        files = [
            f"{path.name}/" if path.is_dir() else path.name
            for path in sorted(project.iterdir(), key=lambda p: (p.is_file(), p.name))
            if path.name not in ignored
        ]
        return {
            "platform": {"linux": "Linux", "darwin": "macOS"}[sys.platform],
            "commands": commands,
            "files": files,
            "pyproject": (project / "pyproject.toml").read_text(encoding="utf-8"),
        }
    finally:
        shutil.rmtree(WORKSPACE)


# ///////////////////////////////////////////////////////////////
# MAIN
# ///////////////////////////////////////////////////////////////


def main() -> None:
    """Record the session and write it to ``includes/``."""
    content = json.dumps(record(), ensure_ascii=False, separators=(",", ":"))
    RECORDING.write_text(content + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {RECORDING.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
