"""Real short-lived children prove streaming, capture and step isolation."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from womm.exceptions.common import CommandTimeoutError
from womm.services.common.command_output import run_streamed
from womm.services.common.command_runner_service import CommandRunnerService
from womm.shared.progress import COMMAND_OUTPUT, NULL_PROGRESS, step_output


class Journal:
    def __init__(self) -> None:
        self.lines = []

    def log(self, key, line, stream="stdout") -> None:
        self.lines.append((key, line, stream))


def test_command_output_arrives_before_the_child_finishes(
    tmp_path, monkeypatch
) -> None:
    marker = tmp_path / "received"
    journal = Journal()
    received = []

    def output(line, stream):
        received.append((line, stream))
        if line == "ready":
            marker.write_text("yes", encoding="utf-8")

    script = (
        "import pathlib,sys,time; p=pathlib.Path(sys.argv[1]); "
        "print('ready',flush=True); "
        "deadline=time.monotonic()+3\n"
        "while not p.exists() and time.monotonic()<deadline: time.sleep(0.01)\n"
        "print('problem',file=sys.stderr,flush=True)\n"
        "print('complete',flush=True)\n"
        "sys.exit(0 if p.exists() else 1)"
    )
    monkeypatch.setattr(CommandRunnerService(), "max_retries", 0)
    with step_output(journal, "deps"):
        token = COMMAND_OUTPUT.set(output)
        try:
            result = CommandRunnerService().run(
                [sys.executable, "-u", "-c", script, str(marker)]
            )
        finally:
            COMMAND_OUTPUT.reset(token)
    assert result.returncode == 0
    assert result.stdout == "ready\ncomplete\n"
    assert result.stderr == "problem\n"
    assert ("ready", "stdout") in received
    assert ("problem", "stderr") in received
    assert received[0][1] == "command"
    assert COMMAND_OUTPUT.get() is None


def test_large_stdout_and_stderr_are_both_drained(tmp_path) -> None:
    command = [
        sys.executable,
        "-c",
        "import sys; print('x'*131072); print('y'*131072,file=sys.stderr)",
    ]
    lines = []
    result = run_streamed(
        command,
        {
            "cwd": tmp_path,
            "timeout": 5,
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "shell": False,
        },
        lambda line, stream: lines.append((line, stream)),
    )
    assert result.stdout == "x" * 131072 + "\n"
    assert result.stderr == "y" * 131072 + "\n"
    assert len(lines) == 2


def test_streamed_failure_keeps_both_outputs_and_exit_code(tmp_path) -> None:
    journal = Journal()
    with step_output(journal, "hooks"):
        result = CommandRunnerService().run(
            [
                sys.executable,
                "-c",
                "import sys; print('started'); print('failed',file=sys.stderr); sys.exit(7)",
            ],
            cwd=tmp_path,
        )
    assert result.returncode == 7
    assert result.stdout == "started\n"
    assert result.stderr == "failed\n"
    assert ("hooks", "failed", "stderr") in journal.lines
    assert all(key == "hooks" for key, _, _ in journal.lines)


def test_streamed_timeout_is_killed_and_restores_the_output_scope(
    tmp_path, monkeypatch
) -> None:
    service = CommandRunnerService()
    monkeypatch.setattr(service, "timeout", 0.3)
    monkeypatch.setattr(service, "max_retries", 0)
    journal = Journal()
    with pytest.raises(CommandTimeoutError), step_output(journal, "env"):
        service.run(
            [
                sys.executable,
                "-u",
                "-c",
                "import time; print('before timeout',flush=True); time.sleep(10)",
            ],
            cwd=tmp_path,
        )
    assert ("env", "before timeout", "stdout") in journal.lines
    assert COMMAND_OUTPUT.get() is None


def test_parallel_and_nested_step_scopes_do_not_mix(tmp_path) -> None:
    barrier = Barrier(2)

    def execute(key):
        journal = Journal()
        with step_output(journal, key):
            barrier.wait(timeout=5)
            CommandRunnerService().run(
                [sys.executable, "-c", f"print('{key}')"], cwd=tmp_path
            )
            with step_output(NULL_PROGRESS, "ignored"):
                assert COMMAND_OUTPUT.get() is None
        assert COMMAND_OUTPUT.get() is None
        return journal.lines

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(execute, ["env", "deps"]))
    assert all(key == "env" for key, _, _ in first)
    assert all(key == "deps" for key, _, _ in second)
    assert ("env", "env", "stdout") in first
    assert ("deps", "deps", "stdout") in second


def test_callback_error_terminates_the_child(tmp_path) -> None:
    def refuse(_line, _stream):
        raise RuntimeError("closed view")

    with pytest.raises(RuntimeError, match="closed view"):
        run_streamed(
            [
                sys.executable,
                "-u",
                "-c",
                "import time; print('ready',flush=True); time.sleep(10)",
            ],
            {
                "cwd": tmp_path,
                "timeout": 2,
                "capture_output": True,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "shell": False,
            },
            refuse,
        )
