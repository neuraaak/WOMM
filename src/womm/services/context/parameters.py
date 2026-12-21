#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CONTEXT PARAMETERS - Context Menu Parameters
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Context Parameters - Parameters selected for a context menu registration.

This module provides functionality to handle intelligent context parameters
like --root, --file, --files, --background and automatically generate
appropriate command parameters and registry paths.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import logging
from enum import Enum

# Local imports
from ...exceptions.context import ContextServiceError
from ...shared.configs.context import ContextConfig
from ...utils.context import (
    build_command_with_parameter,
    get_available_file_types,
    get_context_type_help,
    get_file_type_help,
)

# ///////////////////////////////////////////////////////////////
# LOGGER SETUP
# ///////////////////////////////////////////////////////////////

logger = logging.getLogger(__name__)

# ///////////////////////////////////////////////////////////////
# ENUMS
# ///////////////////////////////////////////////////////////////


class ContextType(Enum):
    """Types of context menu entries."""

    DIRECTORY = "directory"
    BACKGROUND = "background"
    FILE = "file"
    FILES = "files"
    ROOT = "root"


# ///////////////////////////////////////////////////////////////
# CONTEXT PARAMETERS CLASS
# ///////////////////////////////////////////////////////////////


class ContextParameters:
    """Context parameters selected for one context menu registration.

    Each instance owns its own selection. The class is deliberately not a
    singleton: two successive registrations in the same process must not
    accumulate each other's flags.
    """

    def __init__(self) -> None:
        """Initialize an empty set of context parameters."""
        self.logger = logging.getLogger(__name__)
        self.context_types: set[ContextType] = set()
        self.file_types: set[str] = set()
        self.custom_extensions: set[str] = set()

    @property
    def REGISTRY_PATHS(self) -> dict[ContextType, str]:
        """Get registry paths for different context types."""
        return {
            ContextType.DIRECTORY: ContextConfig.REGISTRY_PATHS_BY_TYPE["directory"],
            ContextType.BACKGROUND: ContextConfig.REGISTRY_PATHS_BY_TYPE["background"],
            ContextType.FILE: ContextConfig.REGISTRY_PATHS_BY_TYPE["file"],
            ContextType.FILES: ContextConfig.REGISTRY_PATHS_BY_TYPE["files"],
            ContextType.ROOT: ContextConfig.REGISTRY_PATHS_BY_TYPE["root"],
        }

    @property
    def COMMAND_PARAMETERS(self) -> dict[ContextType, str]:
        """Get command parameters for different context types."""
        return {
            ContextType.DIRECTORY: ContextConfig.COMMAND_PARAMETERS["directory"],
            ContextType.BACKGROUND: ContextConfig.COMMAND_PARAMETERS["background"],
            ContextType.FILE: ContextConfig.COMMAND_PARAMETERS["file"],
            ContextType.FILES: ContextConfig.COMMAND_PARAMETERS["files"],
            ContextType.ROOT: ContextConfig.COMMAND_PARAMETERS["root"],
        }

    @property
    def FILE_TYPE_EXTENSIONS(self) -> dict[str, set[str]]:
        """Get file type extensions for different contexts."""
        return ContextConfig.FILE_TYPE_EXTENSIONS

    def add_context_type(self, context_type: ContextType) -> None:
        """
        Add a context type to the parameters.

        Args:
            context_type: The context type to add

        Raises:
            ContextServiceError: If context_type is invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if not isinstance(context_type, ContextType):
                raise ContextServiceError(
                    "context_type",
                    f"Context type must be a ContextType enum, got {type(context_type).__name__}",
                )

            self.context_types.add(context_type)

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "context_type",
                f"Unexpected error adding context type: {e}",
                details=f"Context type: {context_type}",
            ) from e

    def add_file_type(self, file_type: str) -> None:
        """
        Add a file type to the parameters.

        Args:
            file_type: The file type to add (e.g., 'image', 'text', 'archive')

        Raises:
            ContextServiceError: If file_type is invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if not file_type:
                raise ContextServiceError(
                    "file_type", "File type cannot be None or empty"
                )

            if not isinstance(file_type, str):
                raise ContextServiceError(
                    "file_type",
                    f"File type must be a string, got {type(file_type).__name__}",
                )

            file_type = file_type.strip()
            if not file_type:
                raise ContextServiceError(
                    "file_type", "File type cannot be empty after stripping"
                )

            if file_type in self.FILE_TYPE_EXTENSIONS:
                self.file_types.add(file_type)
            # Treat as custom extension
            elif file_type.startswith("."):
                self.custom_extensions.add(file_type.lower())
            else:
                self.custom_extensions.add(f".{file_type.lower()}")

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "file_type",
                f"Unexpected error adding file type: {e}",
                details=f"File type: {file_type}",
            ) from e

    def get_registry_targets(self) -> list[tuple[str, ContextType]]:
        """Physical registry roots and their command modes, with no duplicates."""
        targets = {}
        for context_type in sorted(self.context_types, key=lambda item: item.value):
            if (
                context_type is ContextType.FILE
                and ContextType.FILES in self.context_types
            ):
                continue
            if (
                context_type in (ContextType.FILE, ContextType.FILES)
                and self.get_file_extensions()
            ):
                for extension in sorted(self.get_file_extensions()):
                    targets[
                        f"Software\\Classes\\SystemFileAssociations\\{extension}\\shell"
                    ] = context_type
            else:
                targets[self.REGISTRY_PATHS[context_type]] = context_type
        return list(targets.items())

    def get_registry_paths(self) -> list[str]:
        """The registry roots used for this registration."""
        return [path for path, _ in self.get_registry_targets()]

    def get_command_parameter(self, context_type: ContextType) -> str:
        """
        Get the appropriate command parameter for a context type.

        Args:
            context_type: The context type

        Returns:
            Command parameter string

        Raises:
            ContextServiceError: If context_type is invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if not isinstance(context_type, ContextType):
                raise ContextServiceError(
                    "command_parameter",
                    f"Context type must be a ContextType enum, got {type(context_type).__name__}",
                )

            return self.COMMAND_PARAMETERS.get(context_type, "%V")

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "command_parameter",
                f"Unexpected error getting command parameter: {e}",
                details=f"Context type: {context_type}",
            ) from e

    def get_file_extensions(self) -> set[str]:
        """
        Get all file extensions for configured file types.

        Returns:
            Set of file extensions

        Raises:
            ContextServiceError: For unexpected errors
        """
        try:
            extensions = set()

            # Add extensions from file types
            for file_type in self.file_types:
                if file_type in self.FILE_TYPE_EXTENSIONS:
                    extensions.update(self.FILE_TYPE_EXTENSIONS[file_type])

            # Add custom extensions
            extensions.update(self.custom_extensions)

            return extensions

        except Exception as e:
            raise ContextServiceError(
                "file_extensions",
                f"Unexpected error getting file extensions: {e}",
                details=f"File types: {list(self.file_types)}, Custom extensions: {list(self.custom_extensions)}",
            ) from e

    def build_command(self, base_command: str, context_type: ContextType) -> str:
        """
        Build the final command with appropriate parameters.

        Args:
            base_command: Base command without parameters
            context_type: Context type for parameter selection

        Returns:
            Complete command with parameters

        Raises:
            ContextServiceError: If parameters are invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if not base_command:
                raise ContextServiceError(
                    "command_building", "Base command cannot be None or empty"
                )

            if not isinstance(base_command, str):
                raise ContextServiceError(
                    "command_building",
                    f"Base command must be a string, got {type(base_command).__name__}",
                )

            if not isinstance(context_type, ContextType):
                raise ContextServiceError(
                    "command_building",
                    f"Context type must be a ContextType enum, got {type(context_type).__name__}",
                )

            parameter = self.get_command_parameter(context_type)
            return build_command_with_parameter(base_command, parameter)

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "command_building",
                f"Unexpected error building command: {e}",
                details=f"Base command: {base_command}, Context type: {context_type}",
            ) from e

    def validate_parameters(self) -> dict[str, str | bool | list]:
        """
        Validate the current parameter configuration.

        Returns:
            Validation result dictionary

        Raises:
            ContextServiceError: For unexpected errors
        """
        try:
            errors = []
            warnings = []

            # Check if context types are specified
            if not self.context_types:
                errors.append("No context types specified")

            # Check for conflicting context types
            if (
                ContextType.FILE in self.context_types
                and ContextType.FILES in self.context_types
            ):
                warnings.append(
                    "Both --file and --files specified, --files will take precedence"
                )

            # Check file types
            if self.file_types:
                invalid_types = self.file_types - set(self.FILE_TYPE_EXTENSIONS.keys())
                if invalid_types:
                    warnings.append(f"Unknown file types: {', '.join(invalid_types)}")

            if (
                self.file_types or self.custom_extensions
            ) and not self.context_types.intersection(
                {ContextType.FILE, ContextType.FILES}
            ):
                errors.append("File filters require the file or files context")

            # Check custom extensions
            errors.extend(
                f"Custom extension must start with '.': {ext}"
                for ext in self.custom_extensions
                if not ext.startswith(".")
                or not ext[1:]
                or any(
                    char
                    not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._+-"
                    for char in ext[1:]
                )
            )

            return {
                "valid": len(errors) == 0,
                "errors": errors,
                "warnings": warnings,
                "context_types": [ct.value for ct in self.context_types],
                "file_types": list(self.file_types),
                "custom_extensions": list(self.custom_extensions),
            }

        except Exception as e:
            raise ContextServiceError(
                "validate_parameters",
                f"Unexpected error validating parameters: {e}",
                details="Failed to validate context parameters",
            ) from e

    def get_description(self) -> str:
        """
        Get a human-readable description of the current configuration.

        Returns:
            Description string

        Raises:
            ContextServiceError: For unexpected errors
        """
        try:
            parts = []

            # Context types
            if self.context_types:
                context_names = [ct.value for ct in self.context_types]
                parts.append(f"Context: {', '.join(context_names)}")

            # File types
            if self.file_types:
                parts.append(f"File types: {', '.join(self.file_types)}")

            # Custom extensions
            if self.custom_extensions:
                parts.append(f"Extensions: {', '.join(sorted(self.custom_extensions))}")

            return (
                " | ".join(parts)
                if parts
                else "Default context (directory + background)"
            )

        except Exception as e:
            raise ContextServiceError(
                "get_description",
                f"Unexpected error getting description: {e}",
                details="Failed to generate context description",
            ) from e

    @classmethod
    def from_flags(
        cls,
        root: bool = False,
        file: bool = False,
        files: bool = False,
        background: bool = False,
        file_types: list[str] | None = None,
        extensions: list[str] | None = None,
    ) -> ContextParameters:
        """
        Create ContextParameters from command line flags.

        Args:
            root: --root flag
            file: --file flag
            files: --files flag
            background: --background flag
            file_types: List of file types
            extensions: List of custom extensions

        Returns:
            Configured ContextParameters instance

        Raises:
            ContextServiceError: If parameters are invalid or an unexpected
                error occurs
        """
        try:
            # Input validation
            if file_types is not None and not isinstance(file_types, list):
                raise ContextServiceError(
                    "from_flags",
                    f"File types must be a list, got {type(file_types).__name__}",
                )

            if extensions is not None and not isinstance(extensions, list):
                raise ContextServiceError(
                    "from_flags",
                    f"Extensions must be a list, got {type(extensions).__name__}",
                )

            params = cls()

            # Add context types based on flags
            if root:
                params.add_context_type(ContextType.ROOT)
            if file:
                params.add_context_type(ContextType.FILE)
            if files:
                params.add_context_type(ContextType.FILES)
            if background:
                params.add_context_type(ContextType.BACKGROUND)

            # If no specific context types specified, use defaults
            if not any([root, file, files, background]):
                if file_types or extensions:
                    params.add_context_type(ContextType.FILE)
                else:
                    params.add_context_type(ContextType.DIRECTORY)
                    params.add_context_type(ContextType.BACKGROUND)

            # Add file types
            if file_types:
                for file_type in file_types:
                    params.add_file_type(file_type)

            # Add custom extensions
            if extensions:
                for ext in extensions:
                    params.add_file_type(ext)

            return params

        except ContextServiceError:
            raise
        except Exception as e:
            raise ContextServiceError(
                "from_flags",
                f"Unexpected error creating ContextParameters from flags: {e}",
                details=f"Root: {root}, File: {file}, Files: {files}, Background: {background}",
            ) from e

    @classmethod
    def get_available_file_types(cls) -> dict[str, set[str]]:
        """
        Get all available file types and their extensions.

        Returns:
            Dictionary of file types and their extensions
        """
        return get_available_file_types()

    @classmethod
    def get_context_type_help(cls) -> str:
        """
        Get help text for context types.

        Returns:
            Help text string
        """
        return get_context_type_help()

    @classmethod
    def get_file_type_help(cls) -> str:
        """
        Get help text for file types.

        Returns:
            Help text string
        """
        return get_file_type_help()
