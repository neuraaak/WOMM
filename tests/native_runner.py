"""Bound native test commands and report timings without logging their arguments."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from time import perf_counter
from typing import Any

_ORIGINAL_RUN = subprocess.run
_REPORT: ContextVar[Callable[[str, float], None] | None] = ContextVar(
    "native_report", default=None
)
NATIVE_SHARDS = ("python", "javascript-templates", "javascript-setup", "updates")


def native_shard(names: Iterable[str]) -> str:
    """Require an explicit, unique CI partition for every native test."""
    names = tuple(names)
    if len(names) != 1 or names[0] not in NATIVE_SHARDS:
        raise ValueError(
            f"Expected exactly one native_shard from {NATIVE_SHARDS}: {names}"
        )
    return names[0]


COMMAND_TIMEOUT = 300
NATIVE_TIMEOUT = 600


@contextmanager
def native_profile(report: Callable[[str, float], None]) -> Iterator[None]:
    token = _REPORT.set(report)
    try:
        yield
    finally:
        _REPORT.reset(token)


@contextmanager
def native_step(label: str) -> Iterator[None]:
    started = perf_counter()
    print(f"NATIVE start {label}", flush=True)
    try:
        yield
    finally:
        elapsed = perf_counter() - started
        print(f"NATIVE end {label}: {elapsed:.3f}s", flush=True)
        if report := _REPORT.get():
            report(label, elapsed)


def _kill_tree(process: subprocess.Popen) -> None:
    # Kill the group even if its parent has already exited: a descendant may
    # still hold a captured pipe open. Each POSIX command owns a fresh session.
    if os.name == "nt":
        try:
            _ORIGINAL_RUN(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                timeout=10,
                check=False,
            )
        finally:
            if process.poll() is None:
                process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            if process.poll() is None:
                process.kill()


def run_native(
    *popenargs: Any,
    input: Any = None,
    capture_output: bool = False,
    timeout: float | None = None,
    check: bool = False,
    deadline: float | None = None,
    **kwargs: Any,
) -> subprocess.CompletedProcess:
    """Match subprocess.run, with a command cap and the item's remaining budget.

    Only the E2E fixture installs this adapter. Production commands, their
    environments, stdin, output and exit-code handling remain under test.
    """
    command = popenargs[0] if popenargs else kwargs["args"]
    limit = min(COMMAND_TIMEOUT, timeout) if timeout is not None else COMMAND_TIMEOUT
    if deadline is not None:
        limit = min(limit, deadline - perf_counter())
    if limit <= 0:
        raise subprocess.TimeoutExpired(command, max(0, limit))
    if input is not None:
        if kwargs.get("stdin") is not None:
            raise ValueError("stdin and input arguments may not both be used")
        kwargs["stdin"] = subprocess.PIPE
    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError(
                "stdout and stderr arguments may not be used with capture_output"
            )
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if os.name == "nt":
        kwargs["creationflags"] = (
            kwargs.get("creationflags", 0) | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        kwargs["start_new_session"] = True

    # Executable basename and a known verb suffice to locate expensive stages;
    # never put paths, private indexes, credentials or full argv in the report.
    label = "command"
    if isinstance(command, (list, tuple)) and command:
        label = Path(command[0]).stem
        if len(command) > 1 and command[1] in {
            "install",
            "ci",
            "sync",
            "lock",
            "run",
            "build",
            "check",
            "--version",
        }:
            label += f".{command[1]}"
    with native_step(label), subprocess.Popen(*popenargs, **kwargs) as process:
        try:
            stdout, stderr = process.communicate(input, timeout=limit)
        except subprocess.TimeoutExpired as exc:
            _kill_tree(process)
            stdout, stderr = process.communicate(timeout=5)
            raise subprocess.TimeoutExpired(
                process.args, limit, output=stdout, stderr=stderr
            ) from exc
        except BaseException:
            _kill_tree(process)
            process.communicate(timeout=5)
            raise
        result = subprocess.CompletedProcess(
            process.args, process.returncode, stdout, stderr
        )
        if check:
            result.check_returncode()
        return result
