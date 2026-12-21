"""Refresh reports only actual process changes and never sources Unix profiles."""

import os
from unittest.mock import Mock

from womm.services.system import environment_service


def test_unix_refresh_is_a_noop_without_shell_execution(monkeypatch):
    service = environment_service.SystemEnvironmentService()
    monkeypatch.setattr(service, "platform", "linux")
    monkeypatch.setenv("PATH", "/old/path")
    run = Mock(side_effect=AssertionError("Must not execute shell profiles"))
    monkeypatch.setattr(environment_service._command_runner, "run_silent", run)
    result = service.refresh_environment()
    assert result.success
    assert result.refresh_method == "none"
    assert not result.path_refreshed
    assert os.environ["PATH"] == "/old/path"
    run.assert_not_called()


def test_windows_refresh_changes_only_the_process_path(monkeypatch):
    service = environment_service.SystemEnvironmentService()
    monkeypatch.setattr(service, "platform", "windows")
    monkeypatch.setenv("PATH", "old")
    monkeypatch.setattr(
        environment_service,
        "read_windows_registry_path",
        lambda: ("system-path", "user-path"),
    )
    result = service.refresh_environment()
    assert result.success and result.path_refreshed
    assert os.environ["PATH"] == "system-path;user-path"
    assert result.environment_info["path"] == "system-path;user-path"


def test_empty_registry_paths_leave_process_path_unchanged(monkeypatch):
    service = environment_service.SystemEnvironmentService()
    monkeypatch.setattr(service, "platform", "windows")
    monkeypatch.setenv("PATH", "old")
    monkeypatch.setattr(
        environment_service, "read_windows_registry_path", lambda: (None, None)
    )
    result = service.refresh_environment()
    assert not result.success and not result.path_refreshed
    assert os.environ["PATH"] == "old"
