# ///////////////////////////////////////////////////////////////
# CONFTEST - Pytest configuration
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""
Pytest configuration for Works On My Machine tests.

This module provides the session-wide data directory isolation and the pytest
hooks shared by the test suite.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import os
import shutil
import tempfile
from time import perf_counter

# Third-party imports
import pytest

from tests.native_runner import (
    NATIVE_SHARDS,
    NATIVE_TIMEOUT,
    native_profile,
    native_shard,
    native_step,
    run_native,
)

# ///////////////////////////////////////////////////////////////
# DATA DIRECTORY ISOLATION
# ///////////////////////////////////////////////////////////////

# Redirect the WOMM data directory onto a throwaway location for the whole
# session. This runs at *import* time, not in a fixture, on purpose: modules
# such as ``ui.common.logging`` resolve the log directory at import, which
# happens while pytest collects test modules — before any fixture could run.
# Without this, running the suite would write into the developer's real
# ``~/.womm``. ``setdefault`` leaves an explicit override in place.
_WOMM_HOME_ENV = "WOMM_HOME"
_TEST_WOMM_HOME = tempfile.mkdtemp(prefix="womm-test-home-")
os.environ.setdefault(_WOMM_HOME_ENV, _TEST_WOMM_HOME)
_CALL_REPORT = pytest.StashKey[pytest.TestReport]()

# ///////////////////////////////////////////////////////////////
# PYTEST HOOKS
# ///////////////////////////////////////////////////////////////


def pytest_configure(config: pytest.Config) -> None:
    """
    Configure pytest with custom markers.

    Args:
        config: Pytest configuration object
    """
    config.addinivalue_line("markers", "unit: mark test as a unit test")
    config.addinivalue_line("markers", "integration: mark test as an integration test")
    config.addinivalue_line("markers", "robustness: mark test as a robustness test")
    config.addinivalue_line("markers", "security: mark test as a security test")
    config.addinivalue_line("markers", "windows: mark test as Windows specific")
    config.addinivalue_line("markers", "linux: mark test as Linux specific")
    config.addinivalue_line("markers", "macos: mark test as macOS specific")


def pytest_sessionfinish(
    session: pytest.Session,  # noqa: ARG001
    exitstatus: int,  # noqa: ARG001
) -> None:
    """Remove the throwaway data directory created for the session.

    Args:
        session: Pytest session object (required by the hook signature)
        exitstatus: Session exit status (required by the hook signature)
    """
    shutil.rmtree(_TEST_WOMM_HOME, ignore_errors=True)


@pytest.fixture(autouse=True)
def bound_native_commands(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
):
    """Time real commands and stop their process trees before the item watchdog."""
    if request.node.get_closest_marker("e2e") is None:
        yield
        return

    import subprocess

    from womm.services.project.copier_project_creation_service import (
        CopierProjectCreationService,
    )

    marker = request.node.get_closest_marker("timeout")
    configured = request.config.getoption("timeout")
    if configured is None:
        configured = request.config.getini("timeout")
    limit = float(
        marker.args[0] if marker.args else marker.kwargs.get("timeout", configured)
    )
    # Reserve time for tree termination before pytest-timeout's hard watchdog.
    deadline = perf_counter() + limit - min(30, limit / 10) if limit else None
    original_create = CopierProjectCreationService.create
    workspace = request.getfixturevalue("tmp_path")

    def run(*args, **kwargs):
        return run_native(*args, deadline=deadline, **kwargs)

    def create(*args, **kwargs):
        with native_step("render"):
            return original_create(*args, **kwargs)

    def record(label: str, elapsed: float) -> None:
        request.node.user_properties.append((f"native.{label}", f"{elapsed:.3f}"))

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(CopierProjectCreationService, "create", create)
    with native_profile(record):
        yield
        outcome = request.node.stash.get(_CALL_REPORT, None)
        if outcome is not None and outcome.passed:
            # Keep failures for inspection; successful profiles can otherwise
            # retain gigabytes of venvs/node_modules until session cleanup.
            with native_step("cleanup"):
                shutil.rmtree(workspace)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    report = yield
    if call.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--native-shard",
        choices=NATIVE_SHARDS,
        help="Run only the selected native partition (combine with -m slow or explicit smoke nodes)",
    )


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    """
    Classify native E2E tests explicitly and retain category markers.

    Args:
        config: Pytest configuration object (required by pytest hook signature)
        items: List of collected test items
    """
    selected_shard = config.getoption("--native-shard")
    deselected = []
    for item in items:
        # Keep `slow` as the CI selection alias for native E2E tests.
        # Never infer installation or runtime cost from the test's name.
        is_e2e = item.get_closest_marker("e2e") is not None
        if is_e2e or item.get_closest_marker("slow") is not None:
            try:
                group = native_shard(
                    name
                    for marker in item.iter_markers("native_shard")
                    for name in (marker.args or ("",))
                )
            except ValueError as error:
                raise pytest.UsageError(f"{item.nodeid}: {error}") from error
            if selected_shard and selected_shard != group:
                deselected.append(item)
            item.add_marker(pytest.mark.slow)
            if item.get_closest_marker("timeout") is None:
                item.add_marker(pytest.mark.timeout(NATIVE_TIMEOUT))

        elif selected_shard:
            deselected.append(item)

        # Mixed files retain their paths, but native tests are not unit tests.
        if "unit" in item.path.parts and not is_e2e:
            item.add_marker(pytest.mark.unit)

        # Add integration marker to tests in integration directory
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)

        # Add robustness marker to tests in robustness directory
        if "robustness" in str(item.fspath):
            item.add_marker(pytest.mark.robustness)

        # Add security marker to security-related tests
        if "security" in item.name.lower():
            item.add_marker(pytest.mark.security)

    if deselected:
        rejected = set(deselected)
        items[:] = [item for item in items if item not in rejected]
        config.hook.pytest_deselected(items=deselected)
