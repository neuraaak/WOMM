"""Capture command output while delivering lines on the calling thread."""

from __future__ import annotations

import subprocess  # nosec B404 - this service executes project tools
import time
from queue import Empty, Queue
from threading import Thread
from typing import Any, TextIO

from ...shared.progress import LogStream, OutputCallback

_READER_JOIN_TIMEOUT = 1.0


def run_streamed(
    command: list[str], arguments: dict[str, Any], output: OutputCallback
) -> subprocess.CompletedProcess[str]:
    """Stream both pipes without changing the captured command result.

    Pipe readers work on Windows too. Only the calling thread invokes the
    callback, so UI events cannot overtake the step's finish event.
    """
    options = dict(arguments)
    timeout = options.pop("timeout")
    options.pop("capture_output")
    options.pop("check", None)
    events: Queue[tuple[LogStream, str | None]] = Queue()
    captured: dict[LogStream, list[str]] = {"stdout": [], "stderr": []}

    def read(pipe: TextIO, stream: LogStream) -> None:
        try:
            for line in pipe:
                events.put((stream, line))
        finally:
            events.put((stream, None))

    def deliver(stream: LogStream, line: str) -> None:
        captured[stream].append(line)
        output(line.rstrip("\r\n"), stream)

    deadline = time.monotonic() + timeout
    with subprocess.Popen(  # nosec B603 - same validated argv and shell=False as the runner
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options
    ) as process:
        assert process.stdout is not None and process.stderr is not None
        readers = [
            Thread(target=read, args=(process.stdout, "stdout"), daemon=True),
            Thread(target=read, args=(process.stderr, "stderr"), daemon=True),
        ]
        for reader in readers:
            reader.start()
        try:
            closed = 0
            while closed < len(readers):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    stream, line = events.get(timeout=remaining)
                except Empty:
                    raise subprocess.TimeoutExpired(command, timeout) from None
                if line is None:
                    closed += 1
                else:
                    deliver(stream, line)
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired as error:
            process.kill()
            process.wait()
            for reader in readers:
                reader.join(timeout=_READER_JOIN_TIMEOUT)
            while True:
                try:
                    stream, line = events.get_nowait()
                except Empty:
                    break
                if line is not None:
                    deliver(stream, line)
            error.output = "".join(captured["stdout"]).encode("utf-8", errors="replace")
            error.stderr = "".join(captured["stderr"]).encode("utf-8", errors="replace")
            raise
        except BaseException:
            process.kill()
            process.wait()
            raise
        finally:
            for reader in readers:
                reader.join(timeout=_READER_JOIN_TIMEOUT)
        return subprocess.CompletedProcess(
            command,
            process.returncode,
            "".join(captured["stdout"]),
            "".join(captured["stderr"]),
        )
