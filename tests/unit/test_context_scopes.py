"""Extended scopes against an in-memory Windows registry, never the real HKCU."""

import json
import sys
from dataclasses import replace

import pytest
from textual.widgets import Checkbox, Input, Select, SelectionList

from tests.unit.test_context_interfaces import _FakeIconManager, _FakeValidationService
from tests.unit.test_context_registry_writes import FakeWinreg
from tests.unit.test_tui import run_app, settle
from womm.exceptions.context import ContextServiceError
from womm.interfaces.context.menu_interface import ContextMenuInterface
from womm.interfaces.context.script_registrar import ContextScriptRegistrar
from womm.services.context.parameters import ContextParameters, ContextType
from womm.services.context.registry_paths import scope_path
from womm.services.context.registry_service import ContextRegistryService
from womm.shared.models.machine import MachineRequest
from womm.shared.results.context_results import ScriptInfoResult
from womm.tui.context_backend import ContextActions, parameters
from womm.tui.sample import sample_backend
from womm.tui.views.machine import ContextView
from womm.tui.widgets.confirm import ConfirmScreen


@pytest.fixture
def native(monkeypatch, tmp_path):
    monkeypatch.setenv("WOMM_HOME", str(tmp_path / "home"))
    fake = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", fake)
    manager = ContextMenuInterface()
    manager._registry_service = ContextRegistryService()
    manager._validation_service = _FakeValidationService()
    manager._icon_manager = _FakeIconManager(None)
    monkeypatch.setattr(manager, "is_windows", lambda: True)
    monkeypatch.setattr(
        "womm.interfaces.context.script_detector_interface.ContextScriptDetectorInterface.get_script_info",
        staticmethod(lambda _path: ScriptInfoResult(True, command='"tool.exe"')),
    )
    return fake, manager


@pytest.mark.parametrize(
    "mode,parameter",
    [
        ("directory", "%V"),
        ("background", "%V"),
        ("file", "%1"),
        ("files", "%V"),
        ("root", "%V"),
    ],
)
def test_scope_preview_matches_actual_registry_command(native, mode, parameter):
    fake, manager = native
    request = MachineRequest("register", "tool.exe", label="Tool", contexts=(mode,))
    actions = ContextActions(lambda: manager)
    before = fake.dump()
    plan = actions.preview(request)
    assert fake.dump() == before
    assert len(plan.after) == 1
    assert f'"{parameter}"' in plan.after[0].detail
    assert actions.apply(plan).success
    roots = parameters(request).get_registry_paths()
    assert len(roots) == 1
    key = manager.registry_service.generate_registry_key_name("tool.exe")
    assert (
        fake.dump(roots[0] + "\\" + key)["subkeys"]["command"]["values"][""]
        == f'"tool.exe" "{parameter}"'
    )


def test_multiple_file_mode_takes_precedence_without_duplicate_writes(native):
    fake, manager = native
    params = ContextParameters()
    params.add_context_type(ContextType.FILE)
    params.add_context_type(ContextType.FILES)
    registrar = ContextScriptRegistrar(None, None, manager.registry_service)
    assert registrar._write_entries(params, "tool", '"tool.exe"', "Tool", None) == (
        1,
        1,
    )
    assert (
        fake.dump(scope_path("file") + "\\tool")["subkeys"]["command"]["values"][""]
        == '"tool.exe" "%V"'
    )


def test_category_and_custom_extensions_cover_inventory_backup_restore_and_remove(
    native,
):
    fake, manager = native
    fake.put(
        scope_path("association:.custom") + "\\old",
        {"MUIVerb": "Old entry"},
        '"old.exe" "%1"',
    )
    actions = ContextActions(lambda: manager)
    request = MachineRequest(
        "register",
        "tool.exe",
        label="Tool",
        contexts=("file", "root"),
        file_types=("image",),
        extensions=(".custom",),
    )
    plan = actions.preview(request)
    params = parameters(request)
    assert (
        len(params.get_registry_paths())
        == len(params.FILE_TYPE_EXTENSIONS["image"]) + 2
    )
    assert any(row.group == "association:.custom" for row in plan.after)
    assert actions.apply(plan).success
    listing = manager.list_entries(strict=True)
    assert listing.success, listing.error
    assert listing.entries["root"]
    assert listing.entries["association:.jpg"]
    assert len(listing.entries["association:.custom"]) == 2
    backups = list(manager.get_backup_directory().glob("*.json"))
    data = json.loads(backups[0].read_text())
    assert data["metadata"]["total_entries"] == 1
    assert data["entries"]["association:.custom"][0]["key_name"] == "old"
    fake.put(
        scope_path("association:.custom") + "\\old",
        {"MUIVerb": "Changed"},
        '"changed.exe"',
    )
    assert manager.restore_entries(str(backups[0])).success
    assert (
        fake.dump(scope_path("association:.custom") + "\\old")["values"]["MUIVerb"]
        == "Old entry"
    )
    key = manager.registry_service.generate_registry_key_name("tool.exe")
    assert manager.unregister_script(key).success
    assert not fake.exists(scope_path("root") + "\\" + key)
    assert not fake.exists(scope_path("association:.jpg") + "\\" + key)
    assert fake.exists(scope_path("association:.custom") + "\\old")


@pytest.mark.parametrize(
    "registration",
    [
        MachineRequest("register", "tool.exe", label="Tool", contexts=()),
        MachineRequest(
            "register",
            "tool.exe",
            label="Tool",
            contexts=("root",),
            extensions=(".py",),
        ),
        MachineRequest(
            "register",
            "tool.exe",
            label="Tool",
            contexts=("file",),
            extensions=(".py\\escape",),
        ),
        MachineRequest(
            "register",
            "tool.exe",
            label="Tool",
            contexts=("file",),
            file_types=("unknown",),
        ),
    ],
)
def test_invalid_scopes_and_filters_are_read_only(native, registration):
    fake, manager = native
    before = fake.dump()
    with pytest.raises(ValueError):
        ContextActions(lambda: manager).preview(registration)
    assert fake.dump() == before


def test_tui_freezes_extended_scopes_and_filters_until_confirmation(native):
    fake, manager = native
    actions = ContextActions(lambda: manager)

    async def scenario(app, pilot):
        app.show("context")
        view = app.query_one(ContextView)
        view.query_one("#machine-action", Select).value = "register"
        await settle(app, pilot)
        view.query_one("#machine-target", Input).value = "tool.exe"
        view.query_one("#machine-label", Input).value = "Tool"
        for name in ("directory", "background"):
            view.query_one(f"#context-{name}", Checkbox).value = False
        view.query_one("#context-file", Checkbox).value = True
        await pilot.pause()
        view.query_one("#context-files", Checkbox).value = True
        await pilot.pause()
        assert not view.query_one("#context-file", Checkbox).value
        view.query_one("#machine-types", SelectionList).select("image")
        view.query_one("#machine-extensions", Input).value = ".custom"
        view.action_run()
        view.action_run()
        await settle(app, pilot)
        assert isinstance(app.screen, ConfirmScreen)
        assert not fake.dump()["subkeys"]
        await pilot.press("escape")
        assert not fake.dump()["subkeys"]
        view.action_run()
        await settle(app, pilot)
        view.query_one(
            "#machine-extensions", Input
        ).value = ".changed-after-confirmation"
        await pilot.press("y")
        await settle(app, pilot)
        assert manager.list_entries(strict=True).entries["association:.custom"]
        assert (
            "association:.changed-after-confirmation"
            not in manager.list_entries(strict=True).entries
        )
        assert not view._busy

    run_app(scenario, replace(sample_backend(), context_actions=actions))


def test_cherry_pick_preserves_association_scope_command_and_key(native, tmp_path):
    fake, manager = native
    script = tmp_path / "saved.py"
    script.touch()
    root = scope_path("association:.py")
    command = f'"{script}" "%1"'
    fake.put(root + "\\saved", {"MUIVerb": "Saved"}, command)
    path = manager.get_backup_directory() / "context_menu_backup_saved.json"
    assert manager.backup_entries(str(path)).success
    assert manager.registry_service.remove_context_menu_entry(root + "\\saved").success
    actions = ContextActions(lambda: manager)
    candidates = actions.read("candidates")
    assert (
        candidates.entries["association:.py"][0]["key_name"] == "association:.py|saved"
    )
    plan = actions.preview(
        MachineRequest("cherry-pick", selected=("association:.py|saved",))
    )
    assert plan.after[0].group == "association:.py"
    assert actions.apply(plan).success
    assert fake.dump(root + "\\saved")["subkeys"]["command"]["values"][""] == command
    assert not fake.exists(scope_path("background") + "\\saved")


def test_same_key_in_different_scopes_survives_backup_merge(native):
    fake, manager = native
    paths = [scope_path("root"), scope_path("association:.py")]
    for root in paths:
        fake.put(root + "\\same", {"MUIVerb": "Same label"}, '"tool.exe" "%1"')
    backup = manager.get_backup_directory() / "context_menu_backup_scopes.json"
    assert manager.backup_entries(str(backup)).success
    loaded = manager.collect_entries_from_backups()
    assert {(entry["_context_type"], entry["key_name"]) for entry in loaded} == {
        ("root", "same"),
        ("association:.py", "same"),
    }
    merged = manager.backup_manager.merge_backups([str(backup)], "merged")
    assert merged.success, merged.error
    assert len(merged.data["entries"]["root"]) == 1
    assert len(merged.data["entries"]["association:.py"]) == 1


def test_detector_placeholder_is_replaced_once_for_the_selected_mode():
    from womm.utils.context.core_utils import build_command_with_parameter

    assert (
        build_command_with_parameter('"C:\\Program Files\\tool.exe" "%V"', "%1")
        == '"C:\\Program Files\\tool.exe" "%1"'
    )
    assert (
        build_command_with_parameter('"python.exe" "my script.py" "%V"', "%1")
        == '"python.exe" "my script.py" "%1"'
    )


def test_cli_file_filters_imply_file_scope_without_broad_directory_registration():
    params = ContextParameters.from_flags(extensions=[".py"])
    assert params.context_types == {ContextType.FILE}
    assert params.get_registry_paths() == [scope_path("association:.py")]


@pytest.mark.parametrize("winerror", [None, 5])
def test_association_inventory_does_not_hide_enumeration_errors(
    native, monkeypatch, winerror
):
    fake, manager = native
    fake.put(scope_path("association:.custom") + "\\tool", {}, None)
    error = OSError(13, "Registry read failed")
    error.winerror = winerror

    def fail_enumeration(_key, _index):
        raise error

    monkeypatch.setattr(fake, "EnumKey", fail_enumeration)
    with pytest.raises(ContextServiceError, match="Cannot list file associations"):
        manager.registry_service.list_association_types()


def test_association_inventory_accepts_native_end_of_enumeration(native):
    fake, manager = native
    fake.put(scope_path("association:.custom") + "\\tool", {}, None)
    with (
        fake.OpenKey(
            fake.HKEY_CURRENT_USER, "Software\\Classes\\SystemFileAssociations"
        ) as key,
        pytest.raises(OSError) as exhausted,
    ):
        fake.EnumKey(key, 1)
    assert exhausted.value.winerror == 259
    assert manager.registry_service.list_association_types() == ["association:.custom"]
