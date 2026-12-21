#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# SYSTEM PATH INTERFACE - User PATH Manager Interface
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
System PATH Interface for Works On My Machine.

Orchestrates SystemPathService and translates its exceptions into a Result.
This interface carries no UI: it does not print, log, or drive interactive
menus — the command layer owns presentation and user interaction. It never
re-raises; service exceptions are converted into the relevant Result.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import json
import logging
import os
import platform
import shutil
from datetime import datetime
from pathlib import Path

# Local imports
from ...exceptions.common import ValidationServiceError
from ...exceptions.system import SystemServiceError
from ...services import CommandRunnerService, SystemPathService
from ...shared.paths import path_backups_dir
from ...shared.results import (
    PathBackupContentResult,
    PathBackupInfo,
    PathBackupListResult,
    PathBackupResult,
    PathOperationResult,
)
from ...utils.security import resolve_backup_name

# ///////////////////////////////////////////////////////////////
# LOGGER SETUP
# ///////////////////////////////////////////////////////////////

logger = logging.getLogger(__name__)

# ///////////////////////////////////////////////////////////////
# MAIN CLASS
# ///////////////////////////////////////////////////////////////


class SystemPathInterface:
    """Orchestrates SystemPathService and returns a Result.

    Pure orchestration: no UI, no re-raise. Service exceptions
    (``SystemServiceError``, ``ValidationServiceError``) are translated
    into the relevant Result. Unexpected errors are not swallowed — they
    propagate.
    """

    def __init__(self) -> None:
        """Initialize PATH backup and modification services."""
        self._path_service = SystemPathService()
        self._command_runner = CommandRunnerService()
        self.backup_dir = path_backups_dir()
        self.latest_backup = self.backup_dir / ".path.json"
        self.platform = platform.system()

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS - PATH MODIFICATION
    # ///////////////////////////////////////////////////////////////

    def _contains_executable(self, directory: Path) -> bool:
        """Tell whether a directory holds at least one runnable file.

        A PATH entry that contains nothing executable buys nothing and is
        almost always a typo or the wrong nesting level (``node`` instead of
        ``node/bin``), so it is refused rather than written.

        Args:
            directory: An existing directory.

        Returns:
            True when at least one direct child is executable. Unreadable
            directories answer False: an entry we cannot inspect is not one
            we should add.
        """
        if self.platform == "Windows":
            raw_pathext = os.environ.get("PATHEXT", ".EXE;.BAT;.CMD;.COM")
            suffixes = {ext.lower() for ext in raw_pathext.split(os.pathsep) if ext}
        else:
            suffixes = set()

        try:
            for child in directory.iterdir():
                if not child.is_file():
                    continue
                if self.platform == "Windows":
                    if child.suffix.lower() in suffixes:
                        return True
                elif os.access(child, os.X_OK):
                    return True
        except OSError as e:
            logger.warning(f"Failed to inspect candidate PATH entry: {e}")
            return False

        return False

    def _reject_add(self, entry_path: str, reason: str) -> PathOperationResult:
        """Build the failure returned when a candidate entry is refused."""
        return PathOperationResult(
            success=False,
            message="Refused to add this entry to PATH",
            error=reason,
            entry_path=entry_path,
            operation="add",
        )

    def _snapshot_before_write(self, operation: str) -> PathOperationResult | None:
        """Back up the current PATH before modifying it.

        Args:
            operation: ``"add"`` or ``"remove"``, carried by the failure.

        Returns:
            None when the snapshot succeeded, otherwise the failure to hand
            back. A PATH write we cannot undo is not one we should attempt:
            on Windows the target is ``HKCU\\Environment``, and a wrong value
            there costs the user their shell.
        """
        backup = self.create_backup()
        if backup.success:
            return None

        return PathOperationResult(
            success=False,
            message="Refused to modify PATH without a backup",
            error=backup.error
            or backup.message
            or "Failed to back up the current PATH",
            operation=operation,
        )

    def validate_add(self, entry: Path) -> PathOperationResult:
        """Validate an addition without backing up or writing the PATH."""
        expanded = entry.expanduser()
        entry_path = str(expanded.resolve())

        if not expanded.exists():
            return self._reject_add(entry_path, "Directory does not exist")
        if not expanded.is_dir():
            return self._reject_add(entry_path, "Not a directory")
        if not self._contains_executable(expanded):
            return self._reject_add(
                entry_path,
                "Directory holds no executable — check the nesting level "
                "(a 'bin' subdirectory is often the one to add)",
            )

        return PathOperationResult(success=True, entry_path=entry_path, operation="add")

    def add_to_path(self, entry: Path) -> PathOperationResult:
        """
        Add an explicit entry to PATH environment variable.

        The entry must be an existing directory holding at least one
        executable, and the current PATH is backed up first. Both guards live
        here rather than in the caller: the next caller would otherwise have
        to remember them, and the sink is a registry write.

        Args:
            entry: Directory to append to the user PATH.

        Returns:
            PathOperationResult: success/failure; failure carries the error.
            Adding an entry that is already present succeeds without writing.
        """
        validation = self.validate_add(entry)
        if not validation.success:
            return validation
        entry_path = validation.entry_path

        snapshot_failure = self._snapshot_before_write("add")
        if snapshot_failure is not None:
            return snapshot_failure

        try:
            current_path_result = self._path_service.get_current_system_path()
        except (SystemServiceError, ValidationServiceError) as e:
            return PathOperationResult(
                success=False,
                message="Failed to get current PATH",
                error=str(e),
                entry_path=entry_path,
                operation="add",
            )

        if not current_path_result.success:
            return PathOperationResult(
                success=False,
                message=current_path_result.message or "Failed to get current PATH",
                error=current_path_result.error or "",
                entry_path=entry_path,
                operation="add",
            )

        sep = ";" if self.platform == "Windows" else ":"
        original_path = sep.join(current_path_result.path_entries or [])

        try:
            if self.platform == "Windows":
                return self._path_service.setup_windows_path(entry_path, original_path)
            return self._path_service.setup_unix_path(entry_path, original_path)
        except (SystemServiceError, ValidationServiceError) as e:
            return PathOperationResult(
                success=False,
                message="Failed to add entry to PATH",
                error=str(e),
                entry_path=entry_path,
                operation="add",
            )

    def remove_from_path(self, entry: Path) -> PathOperationResult:
        """
        Remove an explicit entry from PATH environment variable.

        Unlike ``add_to_path()``, the directory is **not** required to exist:
        removing the entry of an uninstalled tool is the main reason to call
        this. The current PATH is still backed up first.

        Args:
            entry: Directory to drop from the user PATH.

        Returns:
            PathOperationResult: success/failure; failure carries the error.
            Removing an entry that is absent succeeds without writing.
        """
        entry_path = str(entry.expanduser().resolve())

        snapshot_failure = self._snapshot_before_write("remove")
        if snapshot_failure is not None:
            return snapshot_failure

        try:
            if self.platform == "Windows":
                return self._path_service.remove_from_windows_path(entry_path)
            return self._path_service.remove_from_unix_path(entry_path)
        except (SystemServiceError, ValidationServiceError) as e:
            return PathOperationResult(
                success=False,
                message="Failed to remove entry from PATH",
                error=str(e),
                entry_path=entry_path,
                operation="remove",
            )

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS - PATH INSPECTION
    # ///////////////////////////////////////////////////////////////

    def list_path_entries(self) -> PathOperationResult:
        """
        List the entries of the current user PATH.

        Returns:
            PathOperationResult: ``path_entries`` holds the current PATH on
            success; failure carries the error.
        """
        try:
            return self._path_service.get_current_system_path()
        except (SystemServiceError, ValidationServiceError) as e:
            return PathOperationResult(
                success=False,
                message="Failed to read the current PATH",
                error=str(e),
                operation="list",
            )

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS - BACKUP MANAGEMENT
    # ///////////////////////////////////////////////////////////////

    def list_backups(self) -> PathBackupListResult:
        """
        List available PATH backup files.

        Returns:
            PathBackupListResult: backups found (possibly empty); failure only
            when the backup directory cannot be scanned.
        """
        if not self.backup_dir.exists():
            return PathBackupListResult(
                success=True,
                message="No backup directory found",
                backup_location=str(self.backup_dir),
                backups=[],
            )

        try:
            backup_files = sorted(
                self.backup_dir.glob(".path_*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
        except OSError as e:
            return PathBackupListResult(
                success=False,
                message="Failed to scan backup directory",
                error=str(e),
                backup_location=str(self.backup_dir),
            )

        backups: list[PathBackupInfo] = []
        for backup_file in backup_files:
            try:
                stat = backup_file.stat()
                data = json.loads(backup_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
                logger.warning(f"Skipping unreadable backup {backup_file.name}: {e}")
                continue

            backups.append(
                PathBackupInfo(
                    name=backup_file.name,
                    path=str(backup_file),
                    size=stat.st_size,
                    modified=datetime.fromtimestamp(stat.st_mtime).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                    path_entries=len(data.get("entries", [])),
                )
            )

        return PathBackupListResult(
            success=True,
            message=f"Found {len(backups)} backup(s)",
            backup_location=str(self.backup_dir),
            backups=backups,
        )

    def _resolve_backup_name(self, name: str) -> Path | None:
        """Resolve a backup name inside this interface's backup directory.

        Args:
            name: Bare file name, as listed by ``list_backups()``.

        Returns:
            The resolved path, or None when the name is unsafe, absent, or
            not a regular file. Callers must not disclose the resolved path.
        """
        return resolve_backup_name(self.backup_dir, name)

    def read_backup(self, name: str) -> PathBackupContentResult:
        """
        Read the content of a single PATH backup file.

        Args:
            name: Bare backup file name, as listed by ``list_backups()``.
                Path separators, parent references and absolute paths are
                rejected.

        Returns:
            PathBackupContentResult: the backup's metadata and entries, or a
            failure carrying the reason.
        """
        backup_file = self._resolve_backup_name(name)
        if backup_file is None:
            return PathBackupContentResult(
                success=False,
                message=f"No readable backup named {name!r}",
                name=name,
            )

        try:
            data = json.loads(backup_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
            return PathBackupContentResult(
                success=False,
                message=f"Failed to read backup file: {name}",
                error=str(e),
                name=name,
            )

        if not isinstance(data, dict):
            return PathBackupContentResult(
                success=False,
                message=f"Malformed backup file: {name}",
                error="Backup payload is not an object",
                name=name,
            )

        entries = data.get("entries", [])
        if not isinstance(entries, list):
            entries = []

        return PathBackupContentResult(
            success=True,
            message=f"Read {len(entries)} entries from {name}",
            name=name,
            backup_file=str(backup_file),
            timestamp=str(data.get("timestamp", "")),
            platform=str(data.get("platform", "")),
            separator=str(data.get("separator", "")),
            path_string=str(data.get("path_string", "")),
            length=int(data.get("length", 0) or 0),
            entries=[str(entry) for entry in entries],
        )

    def create_backup(self) -> PathBackupResult:
        """
        Create a new PATH backup (JSON file with timestamp).

        Returns:
            PathBackupResult: success/failure; failure carries the error.
        """
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            return PathBackupResult(
                success=False,
                message="Failed to create backup directory",
                error=str(e),
                backup_location=str(self.backup_dir),
            )

        try:
            path_result = self._path_service.get_current_system_path()
        except (SystemServiceError, ValidationServiceError) as e:
            return PathBackupResult(
                success=False,
                message="Failed to get current PATH",
                error=str(e),
                backup_location=str(self.backup_dir),
            )

        if not path_result.success:
            return PathBackupResult(
                success=False,
                message=path_result.message or "Failed to get current PATH",
                error=path_result.error or "",
                backup_location=str(self.backup_dir),
            )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_json = self.backup_dir / f".path_{timestamp}.json"
        sep = ";" if self.platform == "Windows" else ":"
        entries = path_result.path_entries or []
        current_path = sep.join(entries)
        payload = {
            "type": "womm_path_backup",
            "version": 1,
            "timestamp": timestamp,
            "platform": self.platform,
            "separator": sep,
            "path_string": current_path,
            "entries": entries,
            "length": len(current_path),
        }

        try:
            with open(backup_json, "x", encoding="utf-8") as jf:
                json.dump(payload, jf, indent=2, ensure_ascii=False)
        except (OSError, TypeError, ValueError) as e:
            return PathBackupResult(
                success=False,
                message="Failed to write backup file",
                error=str(e),
                backup_location=str(self.backup_dir),
            )

        try:
            if self.latest_backup.exists():
                self.latest_backup.unlink()
            shutil.copy2(backup_json, self.latest_backup)
        except OSError as e:
            logger.warning(f"Failed to update latest backup reference: {e}")

        return PathBackupResult(
            success=True,
            message=f"PATH backup created: {backup_json.name}",
            backup_location=str(self.backup_dir),
            backup_file=str(backup_json),
            entries_count=len(entries),
        )

    def restore_backup(self, name: str) -> PathOperationResult:
        """
        Restore PATH from a specific backup file.

        Args:
            name: Bare backup file name, as listed by ``list_backups()``.
                Path separators, parent references and absolute paths are
                rejected — this method writes the user's PATH from whatever
                the file contains, so it must never read outside
                ``backup_dir``. The confinement lives here rather than in the
                caller: ``read_backup()`` on this same interface already works
                that way, and a signature taking a ready-made ``Path`` invites
                the next caller to hand it raw user input.

        Returns:
            PathOperationResult: success/failure; failure carries the error.
        """
        backup_file = self._resolve_backup_name(name)
        if backup_file is None:
            return PathOperationResult(
                success=False,
                message=f"No readable backup named {name!r}",
                error="Backup name is unsafe, absent, or not a regular file",
                entry_path=name,
                operation="restore",
            )

        try:
            data = json.loads(backup_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
            return PathOperationResult(
                success=False,
                message=f"Failed to read backup file: {backup_file.name}",
                error=str(e),
                entry_path=str(backup_file),
                operation="restore",
            )

        path_value = data.get("path_string", "")
        entries = data.get("entries", [])

        if self.platform == "Windows":
            try:
                result = self._command_runner.run_silent(
                    [
                        "reg",
                        "add",
                        "HKCU\\Environment",
                        "/v",
                        "PATH",
                        "/t",
                        "REG_EXPAND_SZ",
                        "/d",
                        path_value,
                        "/f",
                    ]
                )
            except Exception as e:
                return PathOperationResult(
                    success=False,
                    message="Failed to execute registry update",
                    error=str(e),
                    entry_path=str(backup_file),
                    operation="restore",
                )

            if result.returncode != 0:
                return PathOperationResult(
                    success=False,
                    message="Failed to restore Windows user PATH",
                    error=f"Return code: {result.returncode}",
                    entry_path=str(backup_file),
                    operation="restore",
                )
        else:
            os.environ["PATH"] = path_value

        return PathOperationResult(
            success=True,
            message=f"PATH restored successfully from {backup_file.name}",
            entry_path=str(backup_file),
            operation="restore",
            path_modified=True,
            path_entries=entries,
        )


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["SystemPathInterface"]
