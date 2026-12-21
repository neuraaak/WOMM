"""Machine previews are read-only and writes require an unchanged plan."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from womm.interfaces import ContextMenuInterface, SystemPathInterface
from womm.shared.models.machine import MachineRequest
from womm.shared.results import (
    ContextBackupResult,
    ContextEntriesResult,
    ContextSetupResult,
    PathBackupContentResult,
    PathBackupResult,
    PathOperationResult,
    ScriptInfoResult,
    ScriptRegistrationResult,
)
from womm.shared.results.base import BaseResult
from womm.tui.context_backend import ContextActions
from womm.tui.path_backend import PathActions


@pytest.fixture
def path_manager(tmp_path):
    manager = MagicMock(spec=SystemPathInterface)
    manager.platform = "Windows"
    manager.list_path_entries.return_value = PathOperationResult(
        True, path_entries=[str(tmp_path)]
    )
    manager.validate_add.return_value = PathOperationResult(
        True, entry_path=str(tmp_path / "bin")
    )
    manager.create_backup.return_value = PathBackupResult(True)
    manager.read_backup.return_value = PathBackupContentResult(
        True,
        platform="Windows",
        separator=";",
        path_string="C:/saved",
        entries=["C:/saved"],
    )
    manager.add_to_path.return_value = manager.remove_from_path.return_value = (
        manager.restore_backup.return_value
    ) = PathOperationResult(True)
    return manager


@pytest.mark.parametrize("action", ["add", "remove", "backup-create", "backup-restore"])
def test_path_preview_writes_nothing_and_dispatches_after_apply(
    path_manager, tmp_path, action
):
    actions = PathActions(lambda: path_manager)
    request = MachineRequest(
        action, str(tmp_path) if action != "backup-restore" else "saved.json"
    )
    plan = actions.preview(request)
    path_manager.add_to_path.assert_not_called()
    path_manager.remove_from_path.assert_not_called()
    path_manager.restore_backup.assert_not_called()
    path_manager.create_backup.assert_not_called()
    assert actions.apply(plan).success
    if action == "backup-restore":
        path_manager.create_backup.assert_called_once()
        path_manager.restore_backup.assert_called_once_with("saved.json")
    elif action == "backup-create":
        path_manager.create_backup.assert_called_once()
    else:
        method = (
            path_manager.add_to_path
            if action == "add"
            else path_manager.remove_from_path
        )
        method.assert_called_once_with(Path(request.target))


def test_path_changed_after_confirmation_is_not_written(path_manager):
    actions = PathActions(lambda: path_manager)
    plan = actions.preview(MachineRequest("remove", "C:/old"))
    path_manager.list_path_entries.return_value = PathOperationResult(
        True, path_entries=["C:/changed"]
    )
    result = actions.apply(plan)
    assert not result.success and "changed" in result.error
    path_manager.remove_from_path.assert_not_called()
    path_manager.create_backup.assert_not_called()


def test_path_restore_stops_if_safety_backup_fails(path_manager):
    actions = PathActions(lambda: path_manager)
    plan = actions.preview(MachineRequest("backup-restore", "saved.json"))
    path_manager.create_backup.return_value = PathBackupResult(False, error="disk full")
    assert not actions.apply(plan).success
    path_manager.restore_backup.assert_not_called()


def test_path_restore_refuses_inconsistent_backup_content(path_manager):
    actions = PathActions(lambda: path_manager)
    path_manager.read_backup.return_value.path_string = "C:/different"
    with pytest.raises(ValueError, match="inconsistent"):
        actions.preview(MachineRequest("backup-restore", "saved.json"))
    path_manager.restore_backup.assert_not_called()


@pytest.fixture
def context_manager(tmp_path):
    manager = MagicMock(spec=ContextMenuInterface)
    manager.is_windows.return_value = True
    manager.list_entries.return_value = ContextEntriesResult(
        True,
        entries={
            "directory": [
                {"key_name": "old", "display_name": "Old", "command": '"old.exe" "%V"'}
            ],
            "background": [],
        },
    )
    manager.get_backup_directory.return_value = tmp_path
    manager.backup_entries.return_value = ContextBackupResult(True)
    manager.get_script_info.return_value = ScriptInfoResult(True, command='"tool.exe"')
    manager.register_script.side_effect = lambda _target, label, _icon, dry, _params: (
        ScriptRegistrationResult(
            True,
            label=label,
            registry_key="tool",
            command='"tool.exe" "%V"',
            dry_run=dry,
        )
    )
    manager.unregister_script.return_value = BaseResult(True)
    manager.quick_setup_tools.return_value = ContextSetupResult(True)
    manager.restore_entries.return_value = BaseResult(True)
    return manager


@pytest.mark.parametrize(
    "action", ["register", "unregister", "backup-create", "quick-setup"]
)
def test_context_preview_never_registers_or_backs_up(
    context_manager, tmp_path, monkeypatch, action
):
    executable = tmp_path / "womm.exe"
    executable.touch()
    monkeypatch.setattr(
        "womm.tui.context_backend.get_womm_executable", lambda: executable
    )
    actions = ContextActions(lambda: context_manager)
    plan = actions.preview(
        MachineRequest(
            action,
            "old"
            if action == "unregister"
            else "tool.exe"
            if action == "register"
            else "",
            label="Tool",
        )
    )
    assert all(
        call.args[3] is True for call in context_manager.register_script.call_args_list
    )
    context_manager.unregister_script.assert_not_called()
    context_manager.backup_entries.assert_not_called()
    assert actions.apply(plan).success
    context_manager.backup_entries.assert_called_once()
    if action == "register":
        assert context_manager.register_script.call_args.args[3] is False
    if action == "unregister":
        context_manager.unregister_script.assert_called_once_with("old")


def test_context_failed_backup_prevents_registry_write(context_manager):
    actions = ContextActions(lambda: context_manager)
    plan = actions.preview(MachineRequest("unregister", "old"))
    context_manager.backup_entries.return_value = ContextBackupResult(
        False, error="disk full"
    )
    assert not actions.apply(plan).success
    context_manager.unregister_script.assert_not_called()


def test_context_stale_preview_prevents_backup_and_write(context_manager):
    actions = ContextActions(lambda: context_manager)
    plan = actions.preview(MachineRequest("unregister", "old"))
    context_manager.list_entries.return_value.entries["directory"][0][
        "display_name"
    ] = "Changed"
    assert not actions.apply(plan).success
    context_manager.backup_entries.assert_not_called()
    context_manager.unregister_script.assert_not_called()


def test_context_non_windows_never_reads_or_writes_registry(context_manager):
    context_manager.is_windows.return_value = False
    actions = ContextActions(lambda: context_manager)
    assert not actions.supported()
    with pytest.raises(ValueError, match="Windows"):
        actions.read()
    context_manager.list_entries.assert_not_called()
    context_manager.backup_entries.assert_not_called()


def test_context_restore_confines_names_and_rejects_changed_backups(
    context_manager, tmp_path
):
    from womm.shared.results.context_results import BackupDataResult

    context_manager.read_backup.return_value = BackupDataResult(
        True,
        data={
            "entries": {
                "background": [
                    {
                        "key_name": "saved",
                        "display_name": "Saved",
                        "command": "saved.exe",
                    }
                ]
            }
        },
    )
    actions = ContextActions(lambda: context_manager)
    plan = actions.preview(MachineRequest("backup-restore", "saved.json"))
    context_manager.resolve_backup_path.return_value = tmp_path / "saved.json"
    assert actions.apply(plan).success
    context_manager.restore_entries.assert_called_once_with(
        str(tmp_path / "saved.json")
    )
    context_manager.restore_entries.reset_mock()
    context_manager.read_backup.return_value.data["entries"]["background"][0][
        "command"
    ] = "changed.exe"
    assert not actions.apply(plan).success
    context_manager.restore_entries.assert_not_called()


def test_context_cherry_pick_accepts_native_backup_entries(context_manager, tmp_path):
    script = tmp_path / "script.py"
    script.touch()
    entry = {
        "key_name": "saved",
        "display_name": "Saved",
        "command": f'"{script}" "%V"',
        "_context_type": "background",
    }
    context_manager.collect_entries_from_backups.return_value = [entry]
    context_manager.filter_available_entries.side_effect = lambda entries, keys: [
        e for e in entries if e["key_name"] not in keys
    ]
    context_manager.apply_cherry_picked_entries.return_value = {"saved": True}
    actions = ContextActions(lambda: context_manager)
    plan = actions.preview(MachineRequest("cherry-pick", selected=("saved",)))
    assert actions.apply(plan).success
    context_manager.apply_cherry_picked_entries.assert_called_once()
