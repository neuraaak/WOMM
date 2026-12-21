#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST CONTEXT REGISTRY WRITES - What the context services leave in HKCU
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""
Write tests for the context menu services, against a fake ``winreg``.

``ContextRegistryService`` and ``ContextValidationService`` write to
``HKEY_CURRENT_USER``. Each test installs an in-memory ``winreg`` module, so
it runs on every platform and never touches the real registry. Every write
has a test of what it leaves behind and a test that a failed write keeps the
existing entries intact.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import sys
from collections.abc import Callable
from types import ModuleType, SimpleNamespace

# Third-party imports
import pytest

# Local imports
from womm.exceptions.context import ContextServiceError
from womm.services.context.registry_service import ContextRegistryService
from womm.services.context.validation_service import ContextValidationService

# ///////////////////////////////////////////////////////////////
# FAKE WINREG
# ///////////////////////////////////////////////////////////////

_DIRECTORY_SHELL = "Software\\Classes\\Directory\\shell"
_BACKGROUND_SHELL = "Software\\Classes\\Directory\\background\\shell"


def _not_found(path: str) -> FileNotFoundError:
    error = FileNotFoundError(2, "The system cannot find the file specified", path)
    error.winerror = 2  # type: ignore[attr-defined]
    return error


def _no_more_data() -> OSError:
    error = OSError(259, "No more data is available")
    error.winerror = 259  # type: ignore[attr-defined]
    return error


class _Node:
    """One registry key: string values and named subkeys."""

    def __init__(self) -> None:
        self.values: dict[str, tuple[object, int]] = {}
        self.subkeys: dict[str, _Node] = {}


class _Handle:
    """An open key, usable as a context manager like ``winreg.HKEYType``."""

    def __init__(self, path: str, node: _Node) -> None:
        self.path = path
        self.node = node

    def __enter__(self) -> _Handle:
        return self

    def __exit__(self, *exc_info: object) -> None:
        return None


class FakeWinreg(ModuleType):
    """In-memory stand-in for the parts of ``winreg`` WOMM uses.

    Paths are case-insensitive, as in the real registry. ``DeleteKey``
    refuses a key that still has subkeys, as Windows does. ``fail`` holds a
    predicate per operation name; when it matches, the operation raises
    ``PermissionError`` before changing anything.
    """

    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1
    KEY_READ = 0x20019

    def __init__(self) -> None:
        super().__init__("winreg")
        self.root = _Node()
        self.fail: dict[str, Callable[[str, str], bool]] = {}

    # ---------------------------------------------------------------
    # Helpers for tests
    # ---------------------------------------------------------------

    def put(self, path: str, values: dict[str, str], command: str | None) -> None:
        """Create an entry the way Windows Explorer expects it."""
        with self.CreateKey(self.HKEY_CURRENT_USER, path) as key:
            for name, value in values.items():
                self.SetValueEx(key, name, 0, self.REG_SZ, value)
            if command is not None:
                with self.CreateKey(key, "command") as cmd_key:
                    self.SetValueEx(cmd_key, "", 0, self.REG_SZ, command)

    def dump(self, path: str = "") -> dict:
        """Snapshot a subtree as nested dicts, to compare before/after."""
        node = self._find(path) if path else self.root

        def walk(n: _Node) -> dict:
            return {
                "values": {k: v[0] for k, v in sorted(n.values.items())},
                "subkeys": {k: walk(s) for k, s in sorted(n.subkeys.items())},
            }

        return walk(node) if node is not None else {}

    def exists(self, path: str) -> bool:
        return self._find(path) is not None

    # ---------------------------------------------------------------
    # Internals
    # ---------------------------------------------------------------

    def _check(self, operation: str, path: str, name: str = "") -> None:
        predicate = self.fail.get(operation)
        if predicate is not None and predicate(path, name):
            error = PermissionError(13, "Access is denied", path)
            error.winerror = 5  # type: ignore[attr-defined]
            raise error

    @staticmethod
    def _parts(path: str) -> list[str]:
        return [part.lower() for part in path.split("\\") if part]

    def _join(self, parent: object, sub: str) -> str:
        base = "" if parent == self.HKEY_CURRENT_USER else parent.path  # type: ignore[attr-defined]
        return "\\".join(p for p in (base, sub) if p)

    def _find(self, path: str) -> _Node | None:
        node = self.root
        for part in self._parts(path):
            if part not in node.subkeys:
                return None
            node = node.subkeys[part]
        return node

    # ---------------------------------------------------------------
    # winreg API
    # ---------------------------------------------------------------

    def CreateKey(self, parent: object, sub: str) -> _Handle:  # noqa: N802
        path = self._join(parent, sub)
        self._check("CreateKey", path)
        node = self.root
        for part in self._parts(path):
            node = node.subkeys.setdefault(part, _Node())
        return _Handle(path, node)

    def OpenKey(  # noqa: N802
        self, parent: object, sub: str, reserved: int = 0, access: int = 0
    ) -> _Handle:
        path = self._join(parent, sub)
        node = self._find(path)
        if node is None:
            raise _not_found(path)
        return _Handle(path, node)

    def CloseKey(self, key: _Handle) -> None:  # noqa: N802
        return None

    def SetValueEx(  # noqa: N802
        self, key: _Handle, name: str, reserved: int, value_type: int, value: object
    ) -> None:
        self._check("SetValueEx", key.path, name)
        key.node.values[name] = (value, value_type)

    def QueryValueEx(self, key: _Handle, name: str) -> tuple[object, int]:  # noqa: N802
        if name not in key.node.values:
            raise _not_found(f"{key.path}\\{name}")
        return key.node.values[name]

    def DeleteValue(self, key: _Handle, name: str) -> None:  # noqa: N802
        self._check("DeleteValue", key.path, name)
        if name not in key.node.values:
            raise _not_found(f"{key.path}\\{name}")
        del key.node.values[name]

    def EnumKey(self, key: _Handle, index: int) -> str:  # noqa: N802
        names = list(key.node.subkeys)
        if index >= len(names):
            raise _no_more_data()
        return names[index]

    def EnumValue(self, key: _Handle, index: int) -> tuple[str, object, int]:  # noqa: N802
        items = list(key.node.values.items())
        if index >= len(items):
            raise _no_more_data()
        name, (value, value_type) = items[index]
        return name, value, value_type

    def DeleteKey(self, parent: object, sub: str) -> None:  # noqa: N802
        path = self._join(parent, sub)
        parts = self._parts(path)
        parent_node = self._find("\\".join(parts[:-1]))
        if parent_node is None or parts[-1] not in parent_node.subkeys:
            raise _not_found(path)
        self._check("DeleteKey", path)
        if parent_node.subkeys[parts[-1]].subkeys:
            error = PermissionError(13, "Access is denied", path)
            error.winerror = 5  # type: ignore[attr-defined]
            raise error
        del parent_node.subkeys[parts[-1]]


# ///////////////////////////////////////////////////////////////
# FIXTURES
# ///////////////////////////////////////////////////////////////


@pytest.fixture
def winreg(monkeypatch) -> FakeWinreg:
    """Install the fake as ``winreg`` for the services' local imports."""
    fake = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", fake)
    return fake


@pytest.fixture
def registry() -> ContextRegistryService:
    return ContextRegistryService()


def _entry_path(name: str = "WOMM_tool") -> str:
    return f"{_DIRECTORY_SHELL}\\{name}"


def _with_user_entries(winreg: FakeWinreg) -> None:
    """Entries the user already has, which no WOMM failure may alter."""
    winreg.put(
        f"{_DIRECTORY_SHELL}\\git_shell",
        {"MUIVerb": "Open Git Bash here", "Icon": "C:\\git.exe"},
        '"C:\\git.exe" "--cd=%v."',
    )
    winreg.put(
        f"{_BACKGROUND_SHELL}\\vscode",
        {"MUIVerb": "Open with Code"},
        '"C:\\code.exe" "%V"',
    )


# ///////////////////////////////////////////////////////////////
# TESTS - ADD
# ///////////////////////////////////////////////////////////////


class TestAddEntry:
    """``add_context_menu_entry`` writes one key and its ``command``."""

    def test_writes_label_icon_and_command(self, winreg, registry):
        result = registry.add_context_menu_entry(
            _entry_path(), 'python "C:\\tool.py" "%V"', "Run tool", "C:\\tool.ico"
        )

        assert result.success is True
        assert winreg.dump(_entry_path()) == {
            "values": {"Icon": "C:\\tool.ico", "MUIVerb": "Run tool"},
            "subkeys": {
                "command": {
                    "values": {"": 'python "C:\\tool.py" "%V"'},
                    "subkeys": {},
                }
            },
        }

    def test_writes_no_icon_value_without_an_icon(self, winreg, registry):
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")

        assert "Icon" not in winreg.dump(_entry_path())["values"]

    def test_leaves_the_other_entries_untouched(self, winreg, registry):
        _with_user_entries(winreg)
        before_git = winreg.dump(f"{_DIRECTORY_SHELL}\\git_shell")
        before_code = winreg.dump(f"{_BACKGROUND_SHELL}\\vscode")

        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")

        assert winreg.dump(f"{_DIRECTORY_SHELL}\\git_shell") == before_git
        assert winreg.dump(f"{_BACKGROUND_SHELL}\\vscode") == before_code

    @pytest.mark.parametrize(
        ("operation", "target"),
        [
            ("CreateKey", "command"),
            ("SetValueEx", ""),
            ("SetValueEx", "Icon"),
        ],
    )
    def test_a_failed_new_entry_leaves_nothing_behind(
        self, winreg, registry, operation, target
    ):
        _with_user_entries(winreg)
        before = winreg.dump()
        winreg.fail[operation] = lambda path, name: (
            path.endswith(target) if operation == "CreateKey" else name == target
        )

        with pytest.raises(ContextServiceError, match="Failed to create"):
            registry.add_context_menu_entry(
                _entry_path(), "cmd", "Run tool", "C:\\tool.ico"
            )

        assert winreg.dump() == before

    def test_a_failed_overwrite_keeps_the_previous_entry(self, winreg, registry):
        winreg.put(
            _entry_path(), {"MUIVerb": "Old label", "Position": "Top"}, "old command"
        )
        before = winreg.dump()
        # The label and icon are written, then the command write fails.
        winreg.fail["SetValueEx"] = lambda path, name: (
            name == "" and path.endswith("command")
        )

        with pytest.raises(ContextServiceError):
            registry.add_context_menu_entry(
                _entry_path(), "new command", "New label", "C:\\new.ico"
            )

        assert winreg.dump() == before

    def test_rejects_invalid_parameters_without_writing(self, winreg, registry):
        with pytest.raises(ContextServiceError):
            registry.add_context_menu_entry(_entry_path(), "", "Run tool")

        assert winreg.dump() == {"values": {}, "subkeys": {}}


# ///////////////////////////////////////////////////////////////
# TESTS - REMOVE
# ///////////////////////////////////////////////////////////////


class TestRemoveEntry:
    """``remove_context_menu_entry`` deletes one key and its subkeys."""

    def test_deletes_the_entry_and_its_command(self, winreg, registry):
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")

        result = registry.remove_context_menu_entry(_entry_path())

        assert result.success is True
        assert not winreg.exists(_entry_path())

    def test_leaves_the_sibling_entries_untouched(self, winreg, registry):
        _with_user_entries(winreg)
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")
        expected = winreg.dump(f"{_DIRECTORY_SHELL}\\git_shell")

        registry.remove_context_menu_entry(_entry_path())

        assert winreg.dump(f"{_DIRECTORY_SHELL}\\git_shell") == expected
        assert winreg.exists(f"{_BACKGROUND_SHELL}\\vscode")

    def test_an_absent_entry_is_reported_without_deleting(self, winreg, registry):
        _with_user_entries(winreg)
        before = winreg.dump()

        result = registry.remove_context_menu_entry(_entry_path("absent"))

        assert result.success is False
        assert "not found" in result.message
        assert winreg.dump() == before

    def test_a_failed_parent_deletion_restores_the_command(self, winreg, registry):
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool", "C:\\i.ico")
        before = winreg.dump()
        winreg.fail["DeleteKey"] = lambda path, _name: path == _entry_path()

        with pytest.raises(ContextServiceError, match="Failed to remove"):
            registry.remove_context_menu_entry(_entry_path())

        # The command subkey was deleted first; it must be back, otherwise
        # the menu entry stays visible but runs nothing.
        assert winreg.dump() == before

    def test_a_failed_subkey_deletion_keeps_the_entry(self, winreg, registry):
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")
        before = winreg.dump()
        winreg.fail["DeleteKey"] = lambda path, _name: path.endswith("command")

        with pytest.raises(ContextServiceError):
            registry.remove_context_menu_entry(_entry_path())

        assert winreg.dump() == before


# ///////////////////////////////////////////////////////////////
# TESTS - LIST, BACKUP AND RESTORE
# ///////////////////////////////////////////////////////////////


class TestBackupAndRestore:
    """Backups read the registry; restoring writes it back."""

    def test_lists_the_entries_of_a_context_type(self, winreg, registry):
        _with_user_entries(winreg)

        result = registry.list_context_menu_entries("directory")

        assert result.success is True
        assert result.entries == [
            {
                "key_name": "git_shell",
                "registry_path": f"{_DIRECTORY_SHELL}\\git_shell",
                "display_name": "Open Git Bash here",
                "icon": "C:\\git.exe",
                "command": '"C:\\git.exe" "--cd=%v."',
            }
        ]

    def test_a_missing_shell_key_cannot_be_listed(self, winreg, registry):
        with pytest.raises(ContextServiceError, match="Failed to list"):
            registry.list_context_menu_entries("directory")

    def test_backup_captures_every_context_type(self, winreg, registry):
        _with_user_entries(winreg)

        backup = registry.backup_registry_entries().backup_data

        assert [e["key_name"] for e in backup["context_types"]["directory"]] == [
            "git_shell"
        ]
        assert [e["key_name"] for e in backup["context_types"]["background"]] == [
            "vscode"
        ]

    def test_backup_writes_nothing(self, winreg, registry):
        _with_user_entries(winreg)
        before = winreg.dump()

        registry.backup_registry_entries()

        assert winreg.dump() == before

    def test_restore_recreates_the_backed_up_entries(self, winreg, registry):
        _with_user_entries(winreg)
        before = winreg.dump()
        backup = registry.backup_registry_entries().backup_data
        registry.remove_context_menu_entry(f"{_DIRECTORY_SHELL}\\git_shell")
        registry.remove_context_menu_entry(f"{_BACKGROUND_SHELL}\\vscode")

        result = registry.restore_registry_entries(backup)

        assert result.success is True
        assert "Restored 2" in result.message
        assert winreg.dump() == before

    def test_a_failed_restore_keeps_the_existing_entries(self, winreg, registry):
        _with_user_entries(winreg)
        backup = registry.backup_registry_entries().backup_data
        registry.add_context_menu_entry(_entry_path(), "cmd", "Run tool")
        before = winreg.dump()
        winreg.fail["SetValueEx"] = lambda path, _name: "vscode" in path

        with pytest.raises(ContextServiceError):
            registry.restore_registry_entries(backup)

        assert winreg.dump() == before

    def test_restore_reads_the_backup_file_format(self, winreg, registry, tmp_path):
        from womm.interfaces.context.registry_interface import ContextRegistryInterface

        _with_user_entries(winreg)
        before = winreg.dump()
        entries = registry.backup_registry_entries().backup_data["context_types"]
        backups = ContextRegistryInterface()
        backups.backup_dir = tmp_path
        written = backups.create_backup_file(entries)
        loaded = backups.load_backup_file(written.filepath)
        assert loaded.success
        registry.remove_context_menu_entry(f"{_DIRECTORY_SHELL}\\git_shell")
        registry.remove_context_menu_entry(f"{_BACKGROUND_SHELL}\\vscode")
        assert registry.restore_registry_entries(loaded.data).success
        assert winreg.dump() == before

    def test_invalid_backup_is_rejected_before_any_write(self, winreg, registry):
        _with_user_entries(winreg)
        before = winreg.dump()
        backup = registry.backup_registry_entries().backup_data
        backup["context_types"]["background"].append({"registry_path": "outside"})
        with pytest.raises(ContextServiceError):
            registry.restore_registry_entries(backup)
        assert winreg.dump() == before

    def test_restore_rejects_empty_backup_data(self, winreg, registry):
        with pytest.raises(ContextServiceError, match="cannot be None or empty"):
            registry.restore_registry_entries({})


# ///////////////////////////////////////////////////////////////
# TESTS - VALIDATION SERVICE
# ///////////////////////////////////////////////////////////////


def _system(platform: str = "Windows", version: str = "10.0.22631"):
    """A detector returning a fixed platform, like ``get_system_info``."""
    info = SimpleNamespace(success=True, platform=platform, platform_version=version)
    return SimpleNamespace(get_system_info=lambda: info)


@pytest.fixture
def validation(monkeypatch) -> ContextValidationService:
    service = ContextValidationService()
    monkeypatch.setattr(service, "system_detector", _system())
    return service


class TestCheckPermissions:
    """``check_permissions`` writes, then deletes, a probe key."""

    _PROBE = f"{_DIRECTORY_SHELL}\\WOMM_TEST_PERMISSIONS"

    def test_leaves_no_probe_key_behind(self, winreg, validation):
        _with_user_entries(winreg)
        before = winreg.dump()

        result = validation.check_permissions()

        assert result.has_permissions is True
        assert winreg.dump() == before

    def test_a_denied_write_reports_missing_permissions(self, winreg, validation):
        _with_user_entries(winreg)
        before = winreg.dump()
        winreg.fail["CreateKey"] = lambda path, _name: path == self._PROBE

        result = validation.check_permissions()

        assert result.success is False
        assert result.has_permissions is False
        assert "Insufficient permissions" in result.error
        assert winreg.dump() == before

    def test_is_refused_outside_windows(self, winreg, validation, monkeypatch):
        monkeypatch.setattr(validation, "system_detector", _system("Linux"))

        result = validation.check_permissions()

        assert result.has_permissions is False
        assert winreg.dump() == {"values": {}, "subkeys": {}}


class TestWindowsCompatibility:
    """``validate_windows_compatibility`` only reads the registry."""

    def test_a_readable_registry_is_compatible(self, winreg, validation):
        winreg.put("Software\\Classes", {}, None)

        result = validation.validate_windows_compatibility()

        assert result.compatible is True
        assert result.windows_version == "10.0.22631"

    def test_an_unreadable_registry_is_not_compatible(self, winreg, validation):
        result = validation.validate_windows_compatibility()

        assert result.compatible is False
        assert "Cannot access Windows Registry" in result.error

    @pytest.mark.parametrize(
        ("version", "error"),
        [
            ("5.1.2600", "Windows 7 or later"),
            ("", "Cannot determine"),
            ("unknown", "Cannot determine"),
        ],
    )
    def test_rejects_old_or_unknown_versions(
        self, winreg, validation, monkeypatch, version, error
    ):
        monkeypatch.setattr(validation, "system_detector", _system(version=version))

        result = validation.validate_windows_compatibility()

        assert result.compatible is False
        assert error in result.error

    def test_is_refused_outside_windows(self, winreg, validation, monkeypatch):
        monkeypatch.setattr(validation, "system_detector", _system("Darwin"))

        assert validation.validate_windows_compatibility().compatible is False


class TestScriptAndInputValidation:
    """What the validation service accepts before anything is written."""

    def test_accepts_an_existing_script(self, validation, tmp_path):
        script = tmp_path / "tool.py"
        script.write_text("print('ok')\n", encoding="utf-8")

        result = validation.validate_script_path(str(script))

        assert result.success is True
        assert result.extension == ".py"
        assert result.script_path == str(script.resolve())

    @pytest.mark.parametrize(
        ("name", "content", "error"),
        [
            ("missing.py", None, "not found"),
            ("tool.txt", "text", "Unsupported file extension"),
            ("empty.py", "", "empty"),
        ],
    )
    def test_refuses_unusable_scripts(self, validation, tmp_path, name, content, error):
        script = tmp_path / name
        if content is not None:
            script.write_text(content, encoding="utf-8")

        with pytest.raises(ContextServiceError, match=error):
            validation.validate_script_path(str(script))

    def test_refuses_a_directory(self, validation, tmp_path):
        directory = tmp_path / "tool.py"
        directory.mkdir()

        with pytest.raises(ContextServiceError, match="not a file"):
            validation.validate_script_path(str(directory))

    def test_label_and_key_results(self, validation):
        assert validation.validate_label("Run tool").success is True
        assert validation.validate_label("").success is False
        assert validation.validate_registry_key("WOMM_tool").success is True
        assert validation.validate_registry_key("bad\\key").success is False

    def test_icon_auto_is_special(self, validation):
        result = validation.validate_icon_path("auto")

        assert result.success is True
        assert result.icon_type == "special"

    def test_command_parameters_combine_every_check(self, winreg, validation, tmp_path):
        _with_user_entries(winreg)
        before = winreg.dump()
        script = tmp_path / "tool.py"
        script.write_text("print('ok')\n", encoding="utf-8")

        result = validation.validate_command_parameters(str(script), "Run tool")

        assert result.success is True
        assert result.has_permissions is True
        assert result.compatible is True
        assert winreg.dump() == before

    def test_command_parameters_report_a_bad_script(self, winreg, validation, tmp_path):
        result = validation.validate_command_parameters(
            str(tmp_path / "missing.py"), "Run tool"
        )

        assert result.success is False
        assert "not found" in result.error


def test_fake_registry_is_case_insensitive(winreg):
    """Windows resolves registry paths case-insensitively; so does the fake."""
    winreg.put("Software\\Classes", {"A": "1"}, None)

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "SOFTWARE\\classes") as key:
        assert winreg.QueryValueEx(key, "A")[0] == "1"


def test_no_real_winreg_is_reachable(winreg):
    """Every test of this module talks to the fake, on Windows too."""
    import winreg as imported

    assert imported is winreg
