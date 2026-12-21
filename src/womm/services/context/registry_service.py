#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT REGISTRY SERVICE - Context Menu Registry Service
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Context Registry Service - Singleton service for context menu registry operations.

This module provides low-level registry operations for managing
Windows context menu entries.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import contextlib
import logging
from dataclasses import dataclass
from threading import Lock
from typing import Any, ClassVar

# Local imports
from ...exceptions.context import ContextServiceError
from ...shared.configs.context import ContextConfig
from ...shared.results import ContextRegistryResult
from ...utils.context import generate_registry_key_name, get_registry_entry_info
from .registry_paths import association_path, scope_path

# ///////////////////////////////////////////////////////////////
# LOGGER SETUP
# ///////////////////////////////////////////////////////////////

logger = logging.getLogger(__name__)

# ///////////////////////////////////////////////////////////////
# ROLLBACK SNAPSHOT
# ///////////////////////////////////////////////////////////////


@dataclass(frozen=True)
class _EntryValues:
    """Values of an existing entry, captured before it is overwritten."""

    values: dict[str, str | None]
    has_command_key: bool
    command: str | None


# ///////////////////////////////////////////////////////////////
# CONTEXT REGISTRY SERVICE CLASS
# ///////////////////////////////////////////////////////////////


class ContextRegistryService:
    """Singleton service for context menu registry operations."""

    _instance: ClassVar[ContextRegistryService | None] = None
    _initialized: ClassVar[bool] = False
    _lock: ClassVar[Lock] = Lock()

    def __new__(cls) -> ContextRegistryService:
        """Create or return the singleton instance.

        Returns:
            ContextRegistryService: The singleton instance
        """
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        """Initialize context registry service (only once)."""
        if ContextRegistryService._initialized:
            return

        self.logger = logging.getLogger(__name__)
        ContextRegistryService._initialized = True

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS
    # ///////////////////////////////////////////////////////////////

    def generate_registry_key_name(self, file_path: str) -> str:
        """
        Generate registry key name from file path.

        Args:
            file_path: Path to the file

        Returns:
            Generated registry key name

        Raises:
            ValueError: If file_path is invalid
        """
        return generate_registry_key_name(file_path)

    def add_context_menu_entry(
        self,
        registry_path: str,
        command: str,
        mui_verb: str,
        icon_path: str | None = None,
    ) -> ContextRegistryResult:
        """
        Add context menu entry to registry.

        Args:
            registry_path: Registry path for the entry
            command: Command to execute
            mui_verb: Display name for the menu item
            icon_path: Optional icon path

        Returns:
            ContextRegistryResult: Result of the operation

        Raises:
            ContextServiceError: If parameters are invalid, the registry
                operation fails, or an unexpected error occurs
        """
        try:
            # Input validation
            if not registry_path:
                raise ContextServiceError(
                    "registry_entry", "Registry path cannot be None or empty"
                )

            if not command:
                raise ContextServiceError(
                    "registry_entry", "Command cannot be None or empty"
                )

            if not mui_verb:
                raise ContextServiceError(
                    "registry_entry", "Display name cannot be None or empty"
                )

            if not isinstance(registry_path, str):
                raise ContextServiceError(
                    "registry_entry",
                    f"Registry path must be a string, got {type(registry_path).__name__}",
                )

            if not isinstance(command, str):
                raise ContextServiceError(
                    "registry_entry",
                    f"Command must be a string, got {type(command).__name__}",
                )

            if not isinstance(mui_verb, str):
                raise ContextServiceError(
                    "registry_entry",
                    f"Display name must be a string, got {type(mui_verb).__name__}",
                )

            if icon_path is not None and not isinstance(icon_path, str):
                raise ContextServiceError(
                    "registry_entry",
                    f"Icon path must be a string, got {type(icon_path).__name__}",
                )

            import winreg

            # Captured before writing: a failed write puts these values back.
            previous = self._read_entry_values(winreg, registry_path)

            # Create the registry key
            try:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                    # Set the display name
                    winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, mui_verb)

                    # Set the command
                    with winreg.CreateKey(key, "command") as cmd_key:
                        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, command)

                    # Set icon if provided
                    if icon_path:
                        winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, icon_path)

                return ContextRegistryResult(
                    success=True,
                    message=f"Context menu entry added successfully: {mui_verb}",
                    registry_path=registry_path,
                    command=command,
                    display_name=mui_verb,
                    icon_path=icon_path,
                )

            except (OSError, PermissionError) as e:
                self._restore_entry_values(winreg, registry_path, previous)
                raise ContextServiceError(
                    "registry_entry", f"Failed to create registry entry: {e}"
                ) from e

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "registry_entry",
                f"Unexpected error adding registry entry: {e}",
                details=f"Registry path: {registry_path}, Command: {command}",
            ) from e

    def remove_context_menu_entry(self, registry_path: str) -> ContextRegistryResult:
        """
        Remove context menu entry from registry.

        Args:
            registry_path: Registry path to remove

        Returns:
            ContextRegistryResult: Result of the operation

        Raises:
            ContextServiceError: If registry_path is invalid, the registry
                operation fails, or an unexpected error occurs
        """
        try:
            # Input validation
            if not registry_path:
                raise ContextServiceError(
                    "registry_removal", "Registry path cannot be None or empty"
                )

            if not isinstance(registry_path, str):
                raise ContextServiceError(
                    "registry_removal",
                    f"Registry path must be a string, got {type(registry_path).__name__}",
                )

            import winreg

            # Captured before deleting: when the parent key cannot be deleted,
            # the subkeys already removed are written back.
            removed_subkeys = self._read_subkey_values(winreg, registry_path)

            try:
                # First, try to delete all subkeys (like "command")
                # Windows requires deleting subkeys before deleting the parent key
                try:
                    with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER, registry_path, 0, winreg.KEY_READ
                    ) as parent_key:
                        # Get all subkeys
                        subkeys = []
                        i = 0
                        while True:
                            try:
                                subkey_name = winreg.EnumKey(parent_key, i)
                                subkeys.append(subkey_name)
                                i += 1
                            except OSError:
                                break

                        # Delete all subkeys first
                        for subkey_name in subkeys:
                            subkey_path = f"{registry_path}\\{subkey_name}"
                            try:
                                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey_path)
                                self.logger.debug(f"Deleted subkey: {subkey_path}")
                            except Exception as subkey_error:
                                self.logger.warning(
                                    f"Failed to delete subkey {subkey_path}: {subkey_error}"
                                )
                                # Continue with other subkeys even if one fails
                except FileNotFoundError:
                    # Parent key doesn't exist, which is fine
                    pass
                except OSError as e:
                    # If we can't open the key, it might not exist or we don't have access
                    if hasattr(e, "winerror") and e.winerror == 2:
                        # Key doesn't exist
                        return ContextRegistryResult(
                            success=False,
                            message=f"Context menu entry not found: {registry_path}",
                            registry_path=registry_path,
                            error=f"Entry not found: {e}",
                        )

                # Now delete the main key
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, registry_path)
                except OSError:
                    self._restore_subkeys(winreg, registry_path, removed_subkeys)
                    raise
                return ContextRegistryResult(
                    success=True,
                    message=f"Context menu entry removed successfully: {registry_path}",
                    registry_path=registry_path,
                )
            except PermissionError as e:
                raise ContextServiceError(
                    "registry_removal", f"Failed to remove registry entry: {e}"
                ) from e
            except FileNotFoundError as e:
                # Entry doesn't exist - return result with success=False
                return ContextRegistryResult(
                    success=False,
                    message=f"Context menu entry not found: {registry_path}",
                    registry_path=registry_path,
                    error=f"Entry not found: {e}",
                )
            except OSError as e:
                # Check if it's a permission error (WinError 5)
                if hasattr(e, "winerror") and e.winerror == 5:
                    raise ContextServiceError(
                        "registry_removal", f"Failed to remove registry entry: {e}"
                    ) from e
                # Check if it's a "file not found" error (WinError 2)
                elif hasattr(e, "winerror") and e.winerror == 2:
                    return ContextRegistryResult(
                        success=False,
                        message=f"Context menu entry not found: {registry_path}",
                        registry_path=registry_path,
                        error=f"Entry not found: {e}",
                    )
                else:
                    raise ContextServiceError(
                        "registry_removal", f"Failed to remove registry entry: {e}"
                    ) from e

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "registry_removal",
                f"Unexpected error removing registry entry: {e}",
                details=f"Registry path: {registry_path}",
            ) from e

    def list_association_types(self) -> list[str]:
        """Discover existing association roots for complete inventory and backups."""
        import winreg

        root = "Software\\Classes\\SystemFileAssociations"
        scopes = []
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as key:
                index = 0
                while True:
                    try:
                        name = winreg.EnumKey(key, index)
                    except OSError as error:
                        if getattr(error, "winerror", None) != 259:
                            raise
                        break
                    scope = "association:" + name
                    if association_path(scope):
                        scopes.append(scope)
                    index += 1
        except FileNotFoundError:
            return []
        except OSError as error:
            raise ContextServiceError(
                "registry_listing", f"Cannot list file associations: {error}"
            ) from error
        return sorted(scopes)

    def list_context_menu_entries(
        self, context_type: str = "directory"
    ) -> ContextRegistryResult:
        """
        List context menu entries for given type.

        Args:
            context_type: Type of context to list

        Returns:
            ContextRegistryResult: Result with list of entries

        Raises:
            ContextServiceError: If context_type is invalid, the registry
                operation fails, or an unexpected error occurs
        """
        try:
            # Input validation
            if not context_type:
                raise ContextServiceError(
                    "registry_listing", "Context type cannot be None or empty"
                )

            if not isinstance(context_type, str):
                raise ContextServiceError(
                    "registry_listing",
                    f"Context type must be a string, got {type(context_type).__name__}",
                )

            entries = []
            registry_path = self.get_context_path(context_type)

            if not registry_path:
                return ContextRegistryResult(
                    success=True,
                    message=f"No entries found for context type: {context_type}",
                    registry_path="",
                    entries=[],
                )

            import winreg

            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                    i = 0
                    while True:
                        try:
                            subkey_name = winreg.EnumKey(key, i)
                        except OSError:
                            # No more subkeys to enumerate.
                            break
                        entry_info = get_registry_entry_info(registry_path, subkey_name)
                        if entry_info:
                            entries.append(entry_info)
                        i += 1

            except (OSError, PermissionError) as e:
                raise ContextServiceError(
                    "registry_listing", f"Failed to list registry entries: {e}"
                ) from e

            return ContextRegistryResult(
                success=True,
                message=f"Found {len(entries)} entries for context type: {context_type}",
                registry_path=registry_path,
                entries=entries,
            )

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "registry_listing",
                f"Unexpected error listing registry entries: {e}",
                details=f"Context type: {context_type}",
            ) from e

    def backup_registry_entries(
        self, context_types: list[str] | None = None
    ) -> ContextRegistryResult:
        """
        Backup context menu entries to dictionary.

        Args:
            context_types: List of context types to backup

        Returns:
            ContextRegistryResult: Result with backup data

        Raises:
            ContextServiceError: If context_types is invalid or an
                unexpected error occurs
        """
        try:
            # Input validation
            if context_types is not None and not isinstance(context_types, list):
                raise ContextServiceError(
                    "registry_backup",
                    f"Context types must be a list, got {type(context_types).__name__}",
                )

            if context_types is None:
                context_types = ["directory", "background"]

            context_types_data: dict[str, list[dict[str, str | None]]] = {}
            backup_data = {
                "timestamp": None,
                "context_types": context_types_data,
            }

            for context_type in context_types:
                try:
                    entries_result = self.list_context_menu_entries(context_type)
                    if entries_result.success and entries_result.entries:
                        if isinstance(entries_result.entries, list):
                            context_types_data[context_type] = entries_result.entries
                        else:
                            context_types_data[context_type] = []
                    else:
                        context_types_data[context_type] = []
                except Exception as e:
                    # Log warning but continue with other context types
                    logging.getLogger(__name__).warning(
                        f"Failed to backup context type {context_type}: {e}"
                    )
                    context_types_data[context_type] = []

            return ContextRegistryResult(
                success=True,
                message=f"Backup completed for {len(context_types)} context types",
                backup_data=backup_data,
            )

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "registry_backup",
                f"Unexpected error backing up registry entries: {e}",
                details=f"Context types: {context_types}",
            ) from e

    def restore_registry_entries(
        self, backup_data: dict[str, str | None | dict[str, list]]
    ) -> ContextRegistryResult:
        """
        Restore context menu entries from backup data.

        Args:
            backup_data: Backup data dictionary

        Returns:
            ContextRegistryResult: Result of the operation

        Raises:
            ContextServiceError: If backup_data is invalid, the registry
                operation fails, or an unexpected error occurs
        """
        try:
            # Input validation
            if not backup_data:
                raise ContextServiceError(
                    "registry_restore", "Backup data cannot be None or empty"
                )

            if not isinstance(backup_data, dict):
                raise ContextServiceError(
                    "registry_restore",
                    f"Backup data must be a dictionary, got {type(backup_data).__name__}",
                )

            restored_count = 0
            try:
                context_types_data = backup_data.get(
                    "entries", backup_data.get("context_types")
                )
                if not isinstance(context_types_data, dict):
                    raise ContextServiceError(
                        "registry_restore", "Backup has no entry mapping"
                    )
                planned = []
                for context_type, entries in context_types_data.items():
                    if not isinstance(entries, list):
                        raise ContextServiceError(
                            "registry_restore", "Backup entries must be lists"
                        )
                    for entry in entries:
                        if not isinstance(entry, dict):
                            raise ContextServiceError(
                                "registry_restore", "Malformed backup entry"
                            )
                        registry_path = entry.get("registry_path")
                        properties = entry.get("properties", {})
                        command = properties.get("Command", entry.get("command"))
                        display_name = properties.get(
                            "MUIVerb", entry.get("display_name")
                        )
                        icon = properties.get("Icon", entry.get("icon"))
                        expected_root = self.get_context_path(context_type)
                        if (
                            not isinstance(registry_path, str)
                            or not expected_root
                            or not registry_path.startswith(expected_root + "\\")
                            or not command
                            or not display_name
                        ):
                            raise ContextServiceError(
                                "registry_restore", "Incomplete or invalid backup entry"
                            )
                        planned.append((registry_path, command, display_name, icon))
                for registry_path, command, display_name, icon in planned:
                    result = self.add_context_menu_entry(
                        registry_path, command, display_name, icon
                    )
                    if not result.success:
                        raise ContextServiceError(
                            "registry_restore",
                            result.error or "Entry restoration failed",
                        )
                    restored_count += 1

                return ContextRegistryResult(
                    success=True,
                    message=f"Restored {restored_count} registry entries",
                    backup_data=backup_data,
                )

            except (OSError, PermissionError) as e:
                raise ContextServiceError(
                    "registry_restore", f"Failed to restore registry entries: {e}"
                ) from e

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "registry_restore",
                f"Unexpected error restoring registry entries: {e}",
                details="Failed to restore from backup data",
            ) from e

    # ///////////////////////////////////////////////////////////////
    # PRIVATE METHODS - ROLLBACK
    # ///////////////////////////////////////////////////////////////

    @staticmethod
    def _read_entry_values(winreg: Any, registry_path: str) -> _EntryValues | None:
        """Read the values ``add_context_menu_entry`` writes, or None if absent.

        Each value maps to its previous content; ``None`` marks a value or a
        ``command`` subkey that did not exist and must be removed again.
        """
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                values: dict[str, str | None] = {}
                for name in ("MUIVerb", "Icon"):
                    try:
                        values[name] = winreg.QueryValueEx(key, name)[0]
                    except OSError:
                        values[name] = None
                try:
                    with winreg.OpenKey(key, "command") as cmd_key:
                        try:
                            command = winreg.QueryValueEx(cmd_key, "")[0]
                        except OSError:
                            command = None
                    return _EntryValues(values, has_command_key=True, command=command)
                except OSError:
                    return _EntryValues(values, has_command_key=False, command=None)
        except OSError:
            return None

    def _restore_entry_values(
        self, winreg: Any, registry_path: str, previous: _EntryValues | None
    ) -> None:
        """Undo a partial ``add_context_menu_entry`` write (best effort).

        A new entry is deleted again; an existing one gets its previous
        values back, so a failed overwrite never leaves a half-updated entry.
        """
        try:
            if previous is None:
                for path in (f"{registry_path}\\command", registry_path):
                    with contextlib.suppress(FileNotFoundError):
                        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
                return

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, registry_path) as key:
                for name, value in previous.values.items():
                    self._put_value(winreg, key, name, value)
                if previous.has_command_key:
                    with winreg.CreateKey(key, "command") as cmd_key:
                        self._put_value(winreg, cmd_key, "", previous.command)
            if not previous.has_command_key:
                with contextlib.suppress(FileNotFoundError):
                    winreg.DeleteKey(
                        winreg.HKEY_CURRENT_USER, f"{registry_path}\\command"
                    )
        except OSError as e:
            self.logger.warning(
                f"Failed to roll back registry entry {registry_path}: {e}"
            )

    @staticmethod
    def _put_value(winreg: Any, key: Any, name: str, value: str | None) -> None:
        """Set a string value, or delete it when it did not exist before."""
        if value is not None:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
            return
        with contextlib.suppress(FileNotFoundError):
            winreg.DeleteValue(key, name)

    @staticmethod
    def _read_subkey_values(
        winreg: Any, registry_path: str
    ) -> dict[str, list[tuple[str, Any, int]]]:
        """Read every direct subkey of an entry with its values."""
        subkeys: dict[str, list[tuple[str, Any, int]]] = {}
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, registry_path, 0, winreg.KEY_READ
            ) as parent_key:
                i = 0
                while True:
                    try:
                        subkeys[winreg.EnumKey(parent_key, i)] = []
                    except OSError:
                        break
                    i += 1
            for name, values in subkeys.items():
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, f"{registry_path}\\{name}"
                ) as subkey:
                    j = 0
                    while True:
                        try:
                            values.append(winreg.EnumValue(subkey, j))
                        except OSError:
                            break
                        j += 1
        except OSError:
            pass
        return subkeys

    def _restore_subkeys(
        self,
        winreg: Any,
        registry_path: str,
        subkeys: dict[str, list[tuple[str, Any, int]]],
    ) -> None:
        """Write back the subkeys deleted before a failed parent deletion."""
        for name, values in subkeys.items():
            try:
                with winreg.CreateKey(
                    winreg.HKEY_CURRENT_USER, f"{registry_path}\\{name}"
                ) as subkey:
                    for value_name, data, value_type in values:
                        winreg.SetValueEx(subkey, value_name, 0, value_type, data)
            except OSError as e:
                self.logger.warning(
                    f"Failed to restore registry subkey {registry_path}\\{name}: {e}"
                )

    def get_context_path(self, context_type: str) -> str | None:
        """
        Get registry path for context type.

        Args:
            context_type: Type of context

        Returns:
            Registry path or None if not found

        Raises:
            ContextServiceError: If context_type is invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if not context_type:
                raise ContextServiceError(
                    "context_path", "Context type cannot be None or empty"
                )

            if not isinstance(context_type, str):
                raise ContextServiceError(
                    "context_path",
                    f"Context type must be a string, got {type(context_type).__name__}",
                )

            return scope_path(context_type)

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "context_path",
                f"Unexpected error getting context path: {e}",
                details=f"Context type: {context_type}",
            ) from e

    def get_supported_context_types(self) -> list[str]:
        """
        Get list of supported context types.

        Returns:
            List of supported context types

        Raises:
            ContextServiceError: For unexpected errors
        """
        try:
            return list(ContextConfig.CONTEXT_PATHS.keys())
        except Exception as e:
            raise ContextServiceError(
                "supported_context_types",
                f"Unexpected error getting supported context types: {e}",
                details="Failed to get context paths keys",
            ) from e
