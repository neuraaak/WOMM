"""The native adapter preserves command semantics and reaps timed-out trees."""

import subprocess
import sys
from time import perf_counter

import pytest

from tests.native_runner import run_native


def test_native_command_preserves_text_input_and_working_directory(tmp_path):
    result = run_native(
        [
            sys.executable,
            "-X",
            "utf8",
            "-c",
            "import os, sys; print(os.getcwd()); print(sys.stdin.read())",
        ],
        cwd=tmp_path,
        input="héllo",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert result.returncode == 0
    assert result.stdout.splitlines() == [str(tmp_path), "héllo"]


@pytest.mark.parametrize("check", [False, True])
def test_native_command_preserves_nonzero_exit_status(check):
    command = [sys.executable, "-c", "import sys; print('failed'); sys.exit(7)"]
    if check:
        with pytest.raises(subprocess.CalledProcessError) as error:
            run_native(command, capture_output=True, check=True)
        assert error.value.returncode == 7
        assert error.value.stdout.splitlines() == [b"failed"]
    else:
        assert run_native(command, capture_output=True).returncode == 7


def test_native_timeout_kills_descendant_holding_the_output_pipe():
    # Killing only the parent leaves communicate() waiting for this child's
    # inherited output pipe. The child self-exits as a fallback on test failure.
    script = (
        "import subprocess, sys, time; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(15)']); "
        "print('child-started', flush=True); time.sleep(15)"
    )
    with pytest.raises(subprocess.TimeoutExpired) as error:
        run_native([sys.executable, "-c", script], capture_output=True, timeout=2)
    assert error.value.timeout == 2
    assert b"child-started" in error.value.stdout


def test_native_command_does_not_start_after_item_budget_is_exhausted(tmp_path):
    output = tmp_path / "unexpected.txt"
    with pytest.raises(subprocess.TimeoutExpired):
        run_native(
            [sys.executable, "-c", f"open({str(output)!r}, 'w').close()"],
            deadline=perf_counter() - 1,
        )
    assert not output.exists()


def test_native_command_uses_remaining_item_budget():
    with pytest.raises(subprocess.TimeoutExpired) as error:
        run_native(
            [sys.executable, "-c", "import time; time.sleep(15)"],
            timeout=20,
            deadline=perf_counter() + 0.2,
        )
    assert 0 < error.value.timeout <= 0.2
