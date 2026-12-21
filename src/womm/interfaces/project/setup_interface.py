#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# PROJECT SETUP INTERFACE - Project Setup Interface
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Project setup interface for WOMM CLI.

Handles project setup operations following the MEF pattern.
Provides unified interface for setting up existing projects with development tools.

This interface orchestrates project creation services and converts service
exceptions into a typed ``ProjectSetupResult`` — it never raises.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import logging
import re
import tempfile
from collections.abc import Mapping
from pathlib import Path

# Local imports
from ...exceptions.common import ValidationServiceError
from ...exceptions.project import ProjectServiceError
from ...services import (
    JavaScriptEnvironmentService,
    ProjectDetectionService,
    PythonEnvironmentService,
)
from ...services.dependencies import probe
from ...services.project.copier_project_creation_service import (
    CopierProjectCreationService,
    ProjectCreationRequest,
)
from ...services.project.env_utils import get_virtual_environment_path, uses_uv
from ...services.project.setup_profile_resolver import (
    SetupProfile,
    resolve_setup_profile,
)
from ...shared.progress import NULL_PROGRESS, ProgressSink, step_output
from ...shared.results import ProjectSetupResult
from ...utils.project import (
    copy_asset_file,
    validate_project_path,
)

# ///////////////////////////////////////////////////////////////
# LOGGER SETUP
# ///////////////////////////////////////////////////////////////

logger = logging.getLogger(__name__)

# ///////////////////////////////////////////////////////////////
# MAIN CLASS
# ///////////////////////////////////////////////////////////////


class ProjectSetupInterface:
    """
    Interface for project setup operations.

    This class provides a high-level interface for setting up existing projects,
    orchestrating project setup services without rendering terminal output.
    """

    def __init__(self):
        """Initialize the project setup interface."""
        self._detection_service = ProjectDetectionService()
        self._python_service = PythonEnvironmentService()
        self._javascript_service = JavaScriptEnvironmentService()
        self.logger = logging.getLogger(__name__)

    # ///////////////////////////////////////////////////////////////
    # PUBLIC METHODS
    # ///////////////////////////////////////////////////////////////

    def plan_setup(
        self,
        project_path: Path,
        project_type: str,
        *,
        virtual_env: bool = False,
        install_deps: bool = False,
        setup_git_hooks: bool = False,
        setup_vscode: bool = False,
    ) -> list[tuple[str, str]]:
        """Preview the setup steps without changing the project."""
        validate_project_path(project_path, must_exist=True, require_empty=False)
        project_path = project_path.resolve()
        profile = resolve_setup_profile(project_type)
        if profile is None:
            raise ValueError(f"Unsupported project type for setup: {project_type}")
        return self._setup_plan(
            project_path,
            profile,
            use_uv=profile.language == "python" and uses_uv(project_path),
            virtual_env=virtual_env,
            install_deps=install_deps,
            setup_git_hooks=setup_git_hooks,
            setup_vscode=setup_vscode,
        )

    def setup_project(
        self,
        project_path: Path,
        project_type: str | None = None,
        virtual_env: bool = False,
        install_deps: bool = False,
        setup_git_hooks: bool = False,
        setup_vscode: bool = False,
        template_answers: Mapping[str, object] | None = None,
        progress: ProgressSink | None = None,
        **kwargs,  # noqa: ARG002
    ) -> ProjectSetupResult:
        """Set up an existing project with development tools and configuration.

        Args:
            project_path: Path to the existing project
            project_type: Type of project (python, javascript, react, vue). Auto-detected if None.
            virtual_env: Whether to create virtual environment (Python only)
            install_deps: Whether to install dependencies, dev ones included
            setup_git_hooks: Whether to initialize Git (and pre-commit hooks for Python)
            setup_vscode: Whether to write the VS Code configuration
            template_answers: Answers from a preceding Copier render, used only
                to preserve its variant in generated editor configuration.
            progress: Optional sink told of every step as it starts and ends.
            **kwargs: Additional project-specific options

        Returns:
            ProjectSetupResult: Result containing setup information
        """
        progress = progress or NULL_PROGRESS
        try:
            # Validate project path
            validate_project_path(project_path, must_exist=True, require_empty=False)
            project_path = project_path.resolve()

            # Auto-detect project type if not provided
            if project_type is None:
                detection_result = self._detection_service.detect_project_type(
                    project_path
                )
                detected_type = detection_result.project_type
                if detected_type and detected_type != "unknown":
                    project_type = detected_type
                else:
                    return ProjectSetupResult(
                        success=False,
                        project_path=project_path,
                        error=(
                            "Could not detect project type. Project type "
                            "detection failed. Please specify project type "
                            "manually."
                        ),
                    )

            if not project_type:
                return ProjectSetupResult(
                    success=False,
                    project_path=project_path,
                    error="Project type is required",
                )

            # Resolve the setup profile (language + VS Code variant)
            profile = resolve_setup_profile(project_type)
            if profile is None:
                return ProjectSetupResult(
                    success=False,
                    project_path=project_path,
                    project_type=project_type,
                    error=(
                        f"Unsupported project type for setup: {project_type}. "
                        "Run 'womm setup detect --help' to see known types."
                    ),
                )

            use_uv = profile.language == "python" and uses_uv(project_path)
            progress.plan(
                self._setup_plan(
                    project_path,
                    profile,
                    use_uv=use_uv,
                    virtual_env=virtual_env,
                    install_deps=install_deps,
                    setup_git_hooks=setup_git_hooks,
                    setup_vscode=setup_vscode,
                )
            )

            # Check dependencies
            progress.start("check")
            with step_output(progress, "check"):
                deps_error = self._check_dependencies(profile)
            progress.finish(
                "check",
                "failed" if deps_error else "ok",
                deps_error or project_type,
            )
            if deps_error:
                return ProjectSetupResult(
                    success=False,
                    project_path=project_path,
                    project_type=project_type,
                    error=deps_error,
                )

            files_modified = []
            tools_configured = []
            warnings = []

            # Copy VSCode configuration
            if setup_vscode:
                progress.start("vscode")
                try:
                    with step_output(progress, "vscode"):
                        self._copy_vscode_config(
                            project_path,
                            profile,
                            template_answers=template_answers,
                        )
                    tools_configured.append("vscode")
                    progress.finish("vscode", "ok", ".vscode/")
                except Exception as e:
                    logger.warning(f"Failed to copy VSCode config: {e}")
                    warnings.append(f"VSCode configuration skipped: {e}")
                    progress.finish("vscode", "failed", str(e))

            # Set up project based on language family
            if profile.language == "python":
                result = self._setup_python_project(
                    project_path,
                    virtual_env=virtual_env,
                    install_deps=install_deps,
                    setup_git_hooks=setup_git_hooks,
                    use_uv=use_uv,
                    progress=progress,
                )
            else:
                result = self._setup_javascript_project(
                    project_path,
                    profile.language,
                    install_deps=install_deps,
                    setup_git_hooks=setup_git_hooks,
                    progress=progress,
                )
            files_modified.extend(result.get("files_modified", []))
            tools_configured.extend(result.get("tools_configured", []))
            warnings.extend(result.get("warnings", []))

            return ProjectSetupResult(
                success=True,
                project_path=project_path,
                project_name=project_path.name,
                project_type=project_type,
                files_modified=files_modified,
                tools_configured=tools_configured,
                warnings=warnings if warnings else None,
            )

        except (
            ProjectServiceError,
            ValidationServiceError,
            ValueError,
            OSError,
        ) as e:
            reason = getattr(e, "reason", str(e))
            return ProjectSetupResult(
                success=False,
                project_path=project_path if project_path else None,
                project_type=project_type or "",
                error=f"Failed to setup project: {reason}",
            )
        except Exception as e:
            logger.error(f"Unexpected error during project setup: {e}", exc_info=True)
            return ProjectSetupResult(
                success=False,
                project_path=project_path if project_path else None,
                project_type=project_type or "",
                error=f"Unexpected error during project setup: {e}",
            )

    # ///////////////////////////////////////////////////////////////
    # PRIVATE METHODS
    # ///////////////////////////////////////////////////////////////

    def _setup_python_project(
        self,
        project_path: Path,
        virtual_env: bool = False,
        install_deps: bool = False,
        setup_git_hooks: bool = False,
        use_uv: bool = False,
        progress: ProgressSink = NULL_PROGRESS,
    ) -> dict[str, list[str]]:
        """Set up Python project.

        Args:
            project_path: Path to the project
            virtual_env: Whether to create virtual environment
            install_deps: Whether to install dependencies, dev ones included
            setup_git_hooks: Whether to initialize Git and install pre-commit hooks
            use_uv: Whether uv manages the project's environment instead of pip
            progress: Sink told of every step as it starts and ends

        Returns:
            dict: Metadata about setup with 'files_modified', 'tools_configured', 'warnings'
        """
        files_modified = []
        tools_configured = []
        warnings = []

        # uv creates the environment and installs it in one run, so it
        # replaces both pip steps below.
        if use_uv and (virtual_env or install_deps):
            progress.start("env", "uv sync" if install_deps else "uv venv")
            try:
                with step_output(progress, "env"):
                    uv_result = self._python_service.setup_uv_environment(
                        project_path, install_deps
                    )
                if uv_result.success:
                    tools_configured.append("venv")
                    if install_deps:
                        tools_configured.append("dependencies")
                    progress.finish("env")
                else:
                    warnings.append("uv environment setup failed")
                    progress.finish("env", "failed", "uv environment setup failed")
            except Exception as e:
                logger.warning(f"Failed to set up the uv environment: {e}")
                warnings.append(f"uv environment setup skipped: {e}")
                progress.finish("env", "failed", str(e))
            virtual_env = install_deps = False

        # Setup virtual environment
        if virtual_env:
            progress.start("venv")
            try:
                with step_output(progress, "venv"):
                    venv_result = self._python_service.setup_virtual_environment(
                        project_path
                    )
                if venv_result.success:
                    tools_configured.append("venv")
                    progress.finish("venv")
                else:
                    warnings.append("Virtual environment setup failed")
                    progress.finish("venv", "failed", "setup failed")
            except Exception as e:
                logger.warning(f"Failed to setup venv: {e}")
                warnings.append(f"Virtual environment setup skipped: {e}")
                progress.finish("venv", "failed", str(e))

        if install_deps:
            progress.start("deps")
            try:
                with step_output(progress, "deps"):
                    deps_result = self._python_service.install_dev_dependencies(
                        project_path
                    )
                if deps_result.success:
                    tools_configured.append("dependencies")
                    progress.finish("deps")
                else:
                    warnings.append("Dependency installation failed")
                    progress.finish("deps", "failed", "installation failed")
            except Exception as e:
                logger.warning(f"Failed to install dependencies: {e}")
                warnings.append(f"Dependency installation skipped: {e}")
                progress.finish("deps", "failed", str(e))

        # Initialize Git, then install the pre-commit hooks the project declares
        if setup_git_hooks:
            progress.start("git")
            try:
                with step_output(progress, "git"):
                    git_result = self._python_service.setup_git_repository(project_path)
                if git_result.success:
                    tools_configured.append("git")
                    progress.finish("git")
                else:
                    warnings.append("Git repository setup failed")
                    progress.finish("git", "failed", "setup failed")
            except Exception as e:
                logger.warning(f"Failed to setup git repository: {e}")
                warnings.append(f"Git repository setup skipped: {e}")
                progress.finish("git", "failed", str(e))

            if (project_path / ".pre-commit-config.yaml").is_file():
                progress.start("hooks")
                try:
                    with step_output(progress, "hooks"):
                        hooks_result = self._python_service.install_git_hooks(
                            project_path
                        )
                    if hooks_result.success:
                        tools_configured.append("git_hooks")
                        progress.finish("hooks")
                    else:
                        warnings.append(f"{hooks_result.message}: {hooks_result.error}")
                        progress.finish("hooks", "failed", str(hooks_result.message))
                except Exception as e:
                    logger.warning(f"Failed to install git hooks: {e}")
                    warnings.append(f"Git hooks setup skipped: {e}")
                    progress.finish("hooks", "failed", str(e))

        return {
            "files_modified": files_modified,
            "tools_configured": tools_configured,
            "warnings": warnings,
        }

    def _setup_javascript_project(
        self,
        project_path: Path,
        project_type: str,
        install_deps: bool = False,
        setup_git_hooks: bool = False,
        progress: ProgressSink = NULL_PROGRESS,
    ) -> dict[str, list[str]]:
        """Set up JavaScript project.

        Args:
            project_path: Path to the project
            project_type: Type of JavaScript project (node, react, vue)
            install_deps: Whether to install dependencies, devDependencies included
            setup_git_hooks: Whether to initialize the Git repository
            progress: Sink told of every step as it starts and ends

        Returns:
            dict: Metadata about setup with 'files_modified', 'tools_configured', 'warnings'
        """
        files_modified = []
        tools_configured = []
        warnings = []

        # Install dependencies
        if install_deps:
            progress.start("deps")
            try:
                with step_output(progress, "deps"):
                    deps_result = self._javascript_service.install_dependencies(
                        project_path, project_type
                    )
                if deps_result.success:
                    tools_configured.append("dependencies")
                    progress.finish("deps")
                else:
                    warnings.append("Dependency installation failed")
                    progress.finish("deps", "failed", "installation failed")
            except Exception as e:
                logger.warning(f"Failed to install dependencies: {e}")
                warnings.append(f"Dependency installation skipped: {e}")
                progress.finish("deps", "failed", str(e))

        # Same contract as Python: the flag initializes the Git repository.
        if setup_git_hooks:
            progress.start("git")
            try:
                with step_output(progress, "git"):
                    git_result = self._javascript_service.setup_git_repository(
                        project_path
                    )
                if git_result.success:
                    tools_configured.append("git")
                    progress.finish("git")
                else:
                    warnings.append("Git repository setup failed")
                    progress.finish("git", "failed", "setup failed")
            except Exception as e:
                logger.warning(f"Failed to setup git repository: {e}")
                warnings.append(f"Git repository setup skipped: {e}")
                progress.finish("git", "failed", str(e))

        return {
            "files_modified": files_modified,
            "tools_configured": tools_configured,
            "warnings": warnings,
        }

    @staticmethod
    def _setup_plan(
        project_path: Path,
        profile: SetupProfile,
        *,
        use_uv: bool,
        virtual_env: bool,
        install_deps: bool,
        setup_git_hooks: bool,
        setup_vscode: bool,
    ) -> list[tuple[str, str]]:
        """List the ``(key, label)`` steps a setup will run, in order."""
        runtime = "Python" if profile.language == "python" else "Node.js"
        steps = [("check", f"Check {runtime}")]
        if setup_vscode:
            steps.append(("vscode", "VS Code settings"))
        if use_uv and (virtual_env or install_deps):
            steps.append(("env", "uv environment"))
        else:
            if virtual_env and profile.language == "python":
                steps.append(("venv", "Virtual environment"))
            if install_deps:
                steps.append(("deps", "Dependencies"))
        if setup_git_hooks:
            steps.append(("git", "Git repository"))
            if (
                profile.language == "python"
                and (project_path / ".pre-commit-config.yaml").is_file()
            ):
                steps.append(("hooks", "Pre-commit hooks"))
        return steps

    def _copy_vscode_config(
        self,
        project_path: Path,
        profile: SetupProfile,
        template_answers: Mapping[str, object] | None = None,
    ) -> None:
        """Render VS Code configuration from the project's Copier template.

        Args:
            project_path: Path to the project
            profile: Resolved setup profile with its Copier template and answers.
            template_answers: Optional answers from the project's initial render.
        """
        # Official templates validate project_name as a package name; a folder
        # named "My App" falls back to a valid form, unused by their .vscode/.
        safe_name = (
            re.sub(r"[^a-z0-9._-]+", "-", project_path.name.lower()).strip("-._")
            or "project"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            rendered_project = Path(temp_dir) / "project"
            for name in dict.fromkeys((project_path.name, safe_name)):
                try:
                    CopierProjectCreationService().create(
                        ProjectCreationRequest(
                            template_source=profile.template_source,
                            destination=rendered_project,
                            answers={
                                **profile.answers,
                                **(template_answers or {}),
                                "project_name": name,
                            },
                            defaults=True,
                        )
                    )
                    break
                except ProjectServiceError:
                    if name == safe_name:
                        raise

            source_dir = rendered_project / ".vscode"
            if not source_dir.is_dir():
                return

            settings_file = source_dir / "settings.json"
            if profile.language == "python" and settings_file.is_file():
                venv_name = get_virtual_environment_path(project_path).name
                if venv_name != ".venv":
                    settings = settings_file.read_text(encoding="utf-8")
                    settings_file.write_text(
                        settings.replace(
                            '"${workspaceFolder}/.venv"',
                            f'"${{workspaceFolder}}/{venv_name}"',
                        ),
                        encoding="utf-8",
                    )

            vscode_dir = project_path / ".vscode"
            for source_file in source_dir.rglob("*"):
                if source_file.is_file():
                    relative_path = source_file.relative_to(source_dir)
                    copy_asset_file(
                        source_file,
                        vscode_dir / relative_path,
                        overwrite=False,
                    )

    def _check_dependencies(self, profile: SetupProfile) -> str:
        """Check if required dependencies are available.

        Args:
            profile: Resolved setup profile with its project language.

        Returns:
            Empty string if dependencies are satisfied, otherwise an error message.
        """
        try:
            if profile.language == "python":
                result = probe("python")
                if not result.success:
                    return "Python runtime not found. Python runtime is required for Python projects"
            else:
                result = probe("node")
                if not result.success:
                    return "Node.js runtime not found. Node.js runtime is required for JavaScript projects"

            return ""

        except Exception as e:
            return f"Error checking dependencies: {e}"
