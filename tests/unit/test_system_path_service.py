#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST SYSTEM PATH SERVICE - What the user PATH writes leave behind
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""
Write tests for ``SystemPathService`` and the PATH backup/restore flow.

Every write of the user PATH is checked for what it leaves behind, against a
fake ``HKCU\\Environment`` (Windows) or a fake home directory (Unix), never
the real machine. Each write also has a failure test: when it fails, the
previous PATH is intact and the backup taken beforehand restores it.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import json
import os
from pathlib import Path

# Third-party imports
import pytest

# Local imports
from womm.exceptions.system import SystemServiceError
from womm.interfaces.system.path_interface import SystemPathInterface
from womm.services.system import path_service as path_service_module
from womm.services.system.path_service import SystemPathService
from womm.shared.paths import WOMM_HOME_ENV
from womm.shared.results.base import CommandResult

# ///////////////////////////////////////////////////////////////
# FAKE REGISTRY
# ///////////////////////////////////////////////////////////////

_ORIGINAL_WINDOWS_PATH = r"C:\Windows;%USERPROFILE%\bin;D:\tools"


class _FakeRegistry:
    """Command runner answering ``reg query``/``reg add`` on HKCU\\Environment.

    It holds the PATH value in memory and records each write. ``fail_writes``
    makes ``reg add`` fail the way ``reg.exe`` does, without touching the
    value, so a test can prove the previous PATH survived.
    """

    def __init__(self, value: str | None = _ORIGINAL_WINDOWS_PATH) -> None:
        self.value = value
        self.writes: list[str] = []
        self.fail_writes = False
        self.fail_queries = False

    def run_silent(self, cmd: list[str], **_kwargs) -> CommandResult:
        assert cmd[:3] in (
            ["reg", "query", "HKCU\\Environment"],
            ["reg", "add", "HKCU\\Environment"],
        ), f"Unexpected command: {cmd}"
        if cmd[1] == "query":
            if self.fail_queries:
                return CommandResult(returncode=1, stderr="ERROR: access denied")
            if self.value is None:
                return CommandResult(returncode=1, stderr="ERROR: value not found")
            stdout = (
                "\r\nHKEY_CURRENT_USER\\Environment\r\n"
                f"    PATH    REG_EXPAND_SZ    {self.value}\r\n"
            )
            return CommandResult(returncode=0, stdout=stdout)

        assert cmd[3:8] == ["/v", "PATH", "/t", "REG_EXPAND_SZ", "/d"]
        assert cmd[9] == "/f"
        if self.fail_writes:
            return CommandResult(returncode=1, stderr="ERROR: access denied")
        self.value = cmd[8]
        self.writes.append(cmd[8])
        return CommandResult(returncode=0)


# ///////////////////////////////////////////////////////////////
# FIXTURES
# ///////////////////////////////////////////////////////////////


@pytest.fixture(autouse=True)
def _isolated_womm_home(tmp_path, monkeypatch):
    """Keep PATH backups inside the test's own data directory."""
    monkeypatch.setenv(WOMM_HOME_ENV, str(tmp_path / "womm-home"))


@pytest.fixture
def registry(monkeypatch) -> _FakeRegistry:
    """Route the service's registry commands to an in-memory registry."""
    fake = _FakeRegistry()
    monkeypatch.setattr(path_service_module, "_command_runner", fake)
    monkeypatch.setattr(path_service_module.platform, "system", lambda: "Windows")
    # One extension: the separator of PATHEXT differs from the host's.
    monkeypatch.setenv("PATHEXT", ".EXE")
    return fake


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    """Point ``Path.home()`` at an empty throwaway home directory."""
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: fake_home))
    return fake_home


def _windows_interface(registry: _FakeRegistry) -> SystemPathInterface:
    """Interface whose own restore writes also reach the fake registry."""
    interface = SystemPathInterface()
    interface.platform = "Windows"
    interface._command_runner = registry
    return interface


def _tool_dir(tmp_path: Path, name: str = "womm-bin") -> Path:
    """A directory accepted by ``add_to_path``: it holds an executable."""
    directory = tmp_path / name
    directory.mkdir()
    executable = directory / "womm.exe"
    executable.write_text("")
    executable.chmod(0o755)
    return directory


# ///////////////////////////////////////////////////////////////
# TESTS - WINDOWS ADD
# ///////////////////////////////////////////////////////////////


class TestWindowsAdd:
    """``setup_windows_path`` writes HKCU\\Environment\\PATH."""

    def test_appends_the_entry_and_keeps_every_existing_one(self, registry):
        result = SystemPathService().setup_windows_path(r"E:\womm", "unused")

        assert result.success is True
        assert result.path_modified is True
        assert registry.writes == [_ORIGINAL_WINDOWS_PATH + r";E:\womm"]

    def test_keeps_unexpanded_variables_verbatim(self, registry):
        SystemPathService().setup_windows_path(r"E:\womm", "unused")

        # REG_EXPAND_SZ is rewritten as such: %USERPROFILE% must not be
        # expanded into this user's profile directory.
        assert r"%USERPROFILE%\bin" in registry.value.split(";")

    def test_an_entry_already_present_is_not_written_again(self, registry):
        result = SystemPathService().setup_windows_path(r"D:\tools", "unused")

        assert result.success is True
        assert result.path_modified is False
        assert registry.writes == []
        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_creates_the_value_when_the_user_has_no_path(self, registry):
        registry.value = ""

        SystemPathService().setup_windows_path(r"E:\womm", "unused")

        assert registry.writes == [r"E:\womm"]

    def test_a_failed_write_raises_and_leaves_the_path_intact(self, registry):
        registry.fail_writes = True

        with pytest.raises(SystemServiceError, match="Failed to update PATH"):
            SystemPathService().setup_windows_path(r"E:\womm", "unused")

        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_a_failed_query_never_writes(self, registry):
        registry.fail_queries = True

        with pytest.raises(SystemServiceError):
            SystemPathService().setup_windows_path(r"E:\womm", "unused")

        assert registry.writes == []
        assert registry.value == _ORIGINAL_WINDOWS_PATH


# ///////////////////////////////////////////////////////////////
# TESTS - WINDOWS REMOVE
# ///////////////////////////////////////////////////////////////


class TestWindowsRemove:
    """``remove_from_windows_path`` writes HKCU\\Environment\\PATH."""

    def test_removes_only_the_entry_and_keeps_the_order(self, registry):
        result = SystemPathService().remove_from_windows_path(r"D:\tools")

        assert result.success is True
        assert result.path_modified is True
        assert registry.writes == [r"C:\Windows;%USERPROFILE%\bin"]

    def test_an_absent_entry_is_not_written(self, registry):
        result = SystemPathService().remove_from_windows_path(r"E:\absent")

        assert result.success is True
        assert result.path_modified is False
        assert registry.writes == []

    def test_a_failed_write_raises_and_leaves_the_path_intact(self, registry):
        registry.fail_writes = True

        with pytest.raises(SystemServiceError, match="Failed to update PATH"):
            SystemPathService().remove_from_windows_path(r"D:\tools")

        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_a_failed_query_never_writes(self, registry):
        registry.fail_queries = True

        with pytest.raises(SystemServiceError):
            SystemPathService().remove_from_windows_path(r"D:\tools")

        assert registry.writes == []


# ///////////////////////////////////////////////////////////////
# TESTS - UNIX ADD
# ///////////////////////////////////////////////////////////////

_USER_RC = 'alias ll="ls -l"\nexport PATH="/opt/bin:/usr/local/go/bin:$PATH"\n'


class TestUnixAdd:
    """``setup_unix_path`` appends to the user's shell configuration."""

    def test_appends_the_export_after_the_existing_content(self, home):
        (home / ".bashrc").write_text(_USER_RC, encoding="utf-8")

        result = SystemPathService().setup_unix_path("/srv/womm", "/usr/bin")

        assert result.success is True
        assert result.path_modified is True
        assert (home / ".bashrc").read_text(encoding="utf-8") == (
            _USER_RC + "\n# Added by Works On My Machine (womm path add)\n"
            'export PATH="/srv/womm:$PATH"\n'
        )

    def test_writes_the_first_existing_rc_file_only(self, home):
        (home / ".zshrc").write_text("# zsh\n", encoding="utf-8")

        SystemPathService().setup_unix_path("/srv/womm", "/usr/bin")

        assert not (home / ".bashrc").exists()
        assert 'export PATH="/srv/womm:$PATH"' in (home / ".zshrc").read_text(
            encoding="utf-8"
        )

    def test_creates_bashrc_when_no_rc_file_exists(self, home):
        SystemPathService().setup_unix_path("/srv/womm", "/usr/bin")

        assert 'export PATH="/srv/womm:$PATH"' in (home / ".bashrc").read_text(
            encoding="utf-8"
        )

    def test_an_entry_already_present_is_not_written_again(self, home):
        service = SystemPathService()
        service.setup_unix_path("/srv/womm", "/usr/bin")
        before = (home / ".bashrc").read_text(encoding="utf-8")

        result = service.setup_unix_path("/srv/womm", "/usr/bin")

        assert result.path_modified is False
        assert (home / ".bashrc").read_text(encoding="utf-8") == before

    def test_a_failed_write_raises_and_leaves_the_file_intact(self, home, monkeypatch):
        rc_file = home / ".bashrc"
        rc_file.write_text(_USER_RC, encoding="utf-8")
        real_open = open

        def refuse_append(file, mode="r", *args, **kwargs):
            if Path(file) == rc_file and "a" in mode:
                raise PermissionError("read-only")
            return real_open(file, mode, *args, **kwargs)

        monkeypatch.setattr("builtins.open", refuse_append)

        with pytest.raises(SystemServiceError, match="Cannot write"):
            SystemPathService().setup_unix_path("/srv/womm", "/usr/bin")

        assert rc_file.read_text(encoding="utf-8") == _USER_RC


# ///////////////////////////////////////////////////////////////
# TESTS - UNIX REMOVE
# ///////////////////////////////////////////////////////////////


class TestUnixRemove:
    """``remove_from_unix_path`` rewrites the user's shell configuration."""

    def test_undoes_exactly_what_add_wrote(self, home):
        rc_file = home / ".bashrc"
        rc_file.write_text(_USER_RC, encoding="utf-8")
        service = SystemPathService()
        service.setup_unix_path("/srv/womm", "/usr/bin")

        result = service.remove_from_unix_path("/srv/womm")

        assert result.success is True
        assert result.path_modified is True
        # Only the blank separator line that add wrote remains.
        assert rc_file.read_text(encoding="utf-8") == _USER_RC + "\n"

    def test_keeps_user_exports_that_mention_the_entry(self, home):
        """A user's own export line also lists other directories."""
        rc_file = home / ".bashrc"
        rc_file.write_text(_USER_RC, encoding="utf-8")

        result = SystemPathService().remove_from_unix_path("/opt/bin")

        assert result.path_modified is False
        assert rc_file.read_text(encoding="utf-8") == _USER_RC

    def test_keeps_the_export_of_a_longer_directory(self, home):
        """``/srv/womm`` is a prefix of ``/srv/womm-old``, not the same entry."""
        service = SystemPathService()
        service.setup_unix_path("/srv/womm-old", "/usr/bin")
        before = (home / ".bashrc").read_text(encoding="utf-8")

        result = service.remove_from_unix_path("/srv/womm")

        assert result.path_modified is False
        assert (home / ".bashrc").read_text(encoding="utf-8") == before

    def test_removes_the_entry_from_every_rc_file(self, home):
        line = '\n# Added by Works On My Machine (womm path add)\nexport PATH="/srv/womm:$PATH"\n'
        for name in (".bashrc", ".zshrc", ".profile"):
            (home / name).write_text(f"# {name}\n{line}", encoding="utf-8")

        SystemPathService().remove_from_unix_path("/srv/womm")

        for name in (".bashrc", ".zshrc", ".profile"):
            assert (home / name).read_text(encoding="utf-8") == f"# {name}\n\n"

    @pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX mode bits")
    def test_keeps_the_file_mode(self, home):
        service = SystemPathService()
        service.setup_unix_path("/srv/womm", "/usr/bin")
        (home / ".bashrc").chmod(0o600)

        service.remove_from_unix_path("/srv/womm")

        assert (home / ".bashrc").stat().st_mode & 0o777 == 0o600

    def test_writes_through_a_symlinked_rc_file(self, home, tmp_path):
        """A dotfiles link stays a link; its target receives the change."""
        dotfile = tmp_path / "dotfiles" / "bashrc"
        dotfile.parent.mkdir()
        dotfile.write_text(_USER_RC, encoding="utf-8")
        (home / ".bashrc").symlink_to(dotfile)
        service = SystemPathService()
        service.setup_unix_path("/srv/womm", "/usr/bin")

        service.remove_from_unix_path("/srv/womm")

        assert (home / ".bashrc").is_symlink()
        assert dotfile.read_text(encoding="utf-8") == _USER_RC + "\n"

    def test_a_write_failing_midway_leaves_the_file_intact(self, home, monkeypatch):
        """The rc file is replaced only once the new content is complete."""
        rc_file = home / ".bashrc"
        rc_file.write_text(_USER_RC, encoding="utf-8")
        service = SystemPathService()
        service.setup_unix_path("/srv/womm", "/usr/bin")
        before = rc_file.read_text(encoding="utf-8")

        real_open = open

        class _FailingMidway:
            """Writes the first line of the new content, then runs out of disk."""

            def __init__(self, handle):
                self._handle = handle

            def __enter__(self):
                return self

            def __exit__(self, *exc_info):
                self._handle.close()

            def writelines(self, lines):
                self._handle.write(lines[0])
                self._handle.flush()
                raise OSError("disk full")

        def open_failing_midway(file, mode="r", *args, **kwargs):
            handle = real_open(file, mode, *args, **kwargs)
            return _FailingMidway(handle) if "w" in mode else handle

        monkeypatch.setattr("builtins.open", open_failing_midway)

        with pytest.raises(SystemServiceError, match="Cannot write"):
            service.remove_from_unix_path("/srv/womm")

        monkeypatch.undo()
        assert rc_file.read_text(encoding="utf-8") == before
        assert sorted(p.name for p in home.iterdir()) == [".bashrc"]

    def test_an_unreadable_rc_file_raises_without_writing(self, home, monkeypatch):
        rc_file = home / ".bashrc"
        rc_file.write_text(_USER_RC, encoding="utf-8")
        real_open = open

        def refuse_read(file, mode="r", *args, **kwargs):
            if Path(file) == rc_file:
                raise PermissionError("denied")
            return real_open(file, mode, *args, **kwargs)

        monkeypatch.setattr("builtins.open", refuse_read)

        with pytest.raises(SystemServiceError, match="Cannot read"):
            SystemPathService().remove_from_unix_path("/opt/bin")

        monkeypatch.undo()
        assert rc_file.read_text(encoding="utf-8") == _USER_RC


# ///////////////////////////////////////////////////////////////
# TESTS - BACKUP AND RESTORE
# ///////////////////////////////////////////////////////////////


class TestBackupAndRestore:
    """Each write is preceded by a usable backup in ``backups/path/``."""

    def test_the_backup_holds_the_previous_windows_path(self, registry, tmp_path):
        interface = _windows_interface(registry)

        interface.add_to_path(_tool_dir(tmp_path))

        backup = json.loads(interface.latest_backup.read_text(encoding="utf-8"))
        assert backup["path_string"] == _ORIGINAL_WINDOWS_PATH
        assert backup["separator"] == ";"
        assert interface.latest_backup.parent == tmp_path / "womm-home/backups/path"

    def test_restore_writes_the_backed_up_value(self, registry, tmp_path):
        interface = _windows_interface(registry)
        interface.add_to_path(_tool_dir(tmp_path))
        assert registry.value != _ORIGINAL_WINDOWS_PATH
        name = interface.list_backups().backups[0].name

        result = interface.restore_backup(name)

        assert result.success is True
        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_a_failed_add_keeps_the_path_and_a_usable_backup(self, registry, tmp_path):
        interface = _windows_interface(registry)
        registry.fail_writes = True

        result = interface.add_to_path(_tool_dir(tmp_path))

        assert result.success is False
        assert registry.value == _ORIGINAL_WINDOWS_PATH
        registry.fail_writes = False
        name = interface.list_backups().backups[0].name
        assert interface.restore_backup(name).success is True
        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_a_failed_remove_keeps_the_path_and_a_usable_backup(
        self, registry, tmp_path
    ):
        interface = _windows_interface(registry)
        registry.fail_writes = True

        result = interface.remove_from_path(Path(r"D:\tools"))

        assert result.success is False
        assert registry.value == _ORIGINAL_WINDOWS_PATH
        backup = interface.read_backup(interface.list_backups().backups[0].name)
        assert backup.success is True
        assert backup.entries == _ORIGINAL_WINDOWS_PATH.split(";")

    def test_a_failed_restore_keeps_the_path_and_the_backup(self, registry, tmp_path):
        interface = _windows_interface(registry)
        interface.add_to_path(_tool_dir(tmp_path))
        modified = registry.value
        name = interface.list_backups().backups[0].name
        registry.fail_writes = True

        result = interface.restore_backup(name)

        assert result.success is False
        assert registry.value == modified
        registry.fail_writes = False
        assert interface.restore_backup(name).success is True
        assert registry.value == _ORIGINAL_WINDOWS_PATH

    def test_no_write_happens_when_the_backup_cannot_be_taken(self, registry, tmp_path):
        interface = _windows_interface(registry)
        registry.fail_queries = True

        result = interface.add_to_path(_tool_dir(tmp_path))

        assert result.success is False
        assert registry.writes == []
        assert registry.value == _ORIGINAL_WINDOWS_PATH
