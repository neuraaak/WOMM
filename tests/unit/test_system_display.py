#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST SYSTEM DISPLAY - Renderer branch coverage
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""
Tests for the system-vertical UI display functions.

No interactive input here, so branches are cheap to verify by asserting on
the ``ezprinter``/``ezconsole`` calls each path makes. The
one real validation (``display_system_detection_results`` raises on a
non-dict payload) is asserted directly.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from unittest.mock import MagicMock

# Third-party imports
import pytest

# Local imports
from womm.shared.results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)
from womm.ui.system import display as display_module

# ///////////////////////////////////////////////////////////////
# FIXTURES
# ///////////////////////////////////////////////////////////////


def _patch_ui(monkeypatch):
    ezprinter = MagicMock()
    ezconsole = MagicMock()
    ezprinter.create_panel.return_value = "panel"
    monkeypatch.setattr(display_module, "ezprinter", ezprinter)
    monkeypatch.setattr(display_module, "ezconsole", ezconsole)
    return ezprinter, ezconsole, ezprinter


# ///////////////////////////////////////////////////////////////
# MANAGERS LIST / AVAILABLE / BEST
# ///////////////////////////////////////////////////////////////


def test_display_system_managers_list_skips_unsupported_platform(monkeypatch):
    _, ezconsole, _ = _patch_ui(monkeypatch)
    status = {
        "winget": {
            "supported_on_current_platform": True,
            "available": True,
            "version": "1.0",
            "platform": "windows",
        },
        "brew": {
            "supported_on_current_platform": False,
            "available": False,
            "version": None,
            "platform": "macos",
        },
    }

    display_module.display_system_managers_list(status)

    ezconsole.print.assert_called_once()


def test_display_system_managers_list_verbose_adds_priority_column(monkeypatch):
    _, ezconsole, _ = _patch_ui(monkeypatch)
    status = {
        "winget": {
            "supported_on_current_platform": True,
            "available": True,
            "version": "1.0",
            "platform": "windows",
            "priority": 1,
        }
    }

    display_module.display_system_managers_list(status, verbose=True)

    ezconsole.print.assert_called_once()


def test_display_available_managers_none_available_warns(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)

    display_module.display_available_managers({"winget": MagicMock(success=False)})

    ezprinter.warning.assert_called_once_with("No system package managers detected")


def test_display_available_managers_lists_available(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = MagicMock(success=True, version="1.0", priority=1)

    display_module.display_available_managers({"winget": result}, verbose=True)

    ezprinter.tip.assert_called_once_with("Available managers: winget")
    ezprinter.info.assert_any_call("\nDetails:")


def test_display_best_manager_none_available(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)

    display_module.display_best_manager(None)

    ezprinter.error.assert_called_once_with("No system package manager available")


def test_display_best_manager_none_available_verbose_shows_platform_tips(
    monkeypatch,
):
    ezprinter, _, _ = _patch_ui(monkeypatch)

    display_module.display_best_manager(None, verbose=True)

    assert ezprinter.info.called


def test_display_best_manager_available(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)

    display_module.display_best_manager("winget", version="1.0")

    ezprinter.tip.assert_called_once_with("Best manager: winget (version 1.0)")


def test_display_best_manager_available_verbose_shows_selection_criteria(
    monkeypatch,
):
    ezprinter, _, _ = _patch_ui(monkeypatch)

    display_module.display_best_manager(
        "winget", version="1.0", platform="windows", priority=1, verbose=True
    )

    ezprinter.info.assert_any_call("Platform: windows")
    ezprinter.info.assert_any_call("Priority: 1")


# ///////////////////////////////////////////////////////////////
# SYSTEM DETECTION RESULTS
# ///////////////////////////////////////////////////////////////


def test_display_system_detection_results_rejects_non_dict():
    with pytest.raises(TypeError, match="Invalid data format"):
        display_module.display_system_detection_results("not a dict")


def test_display_system_detection_results_builds_panel(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    data = {
        "system_info": {"platform": "Windows", "python_version": "3.13"},
        "package_managers": {"winget": {"available": True, "version": "1.0"}},
        "dev_environments": {"vscode": {"available": True, "name": "VSCode"}},
        "recommendations": {"editor": "Use VSCode"},
    }

    display_module.display_system_detection_results(data)

    ezprinter.create_panel.assert_called_once()
    ezprinter.console.print.assert_called_once_with("panel")


def test_render_system_detection_result_success(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = SystemDetectionResult(success=True, system_data={})

    display_module.render_system_detection_result(result)

    ezprinter.console.print.assert_called_once()


def test_render_system_detection_result_failure(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = SystemDetectionResult(success=False, message="detection failed")

    display_module.render_system_detection_result(result)

    ezprinter.error.assert_called_once_with("detection failed")


# ///////////////////////////////////////////////////////////////
# ENVIRONMENT REFRESH
# ///////////////////////////////////////////////////////////////


def test_render_environment_refresh_result_success_and_accessible(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = EnvironmentRefreshResult(success=True)

    display_module.render_environment_refresh_result(result, accessible=True)

    ezprinter.tip.assert_called_once()


def test_render_environment_refresh_result_success_but_inaccessible(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = EnvironmentRefreshResult(success=True)

    display_module.render_environment_refresh_result(result, accessible=False)

    ezprinter.warning.assert_called_once()
    ezprinter.tip.assert_called_once()


def test_render_environment_refresh_result_failure(monkeypatch):
    ezprinter, _, _ = _patch_ui(monkeypatch)
    result = EnvironmentRefreshResult(success=False, error="registry error")

    display_module.render_environment_refresh_result(result, accessible=False)

    ezprinter.error.assert_called_once_with("Environment refresh failed")
    ezprinter.info.assert_any_call("registry error")
