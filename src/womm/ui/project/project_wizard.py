"""Native Textual form for direct CLI setup; execution follows after it closes."""

from __future__ import annotations

from pathlib import Path

from ..common.forms import FormField, run_form


class ProjectWizard:
    """Collect the requested setup steps as one confirmed snapshot."""

    @staticmethod
    def run_interactive_setup_for_existing_project(
        project_type: str, project_path: Path
    ) -> dict[str, str | bool | int | dict[str, str | bool]] | None:
        fields = []
        if project_type.removeprefix("official/") == "python":
            fields.append(
                FormField("virtual_env", "Create virtual environment", "bool", False)
            )
        fields.extend(
            [
                FormField("install_deps", "Install dependencies", "bool", True),
                FormField("setup_git_hooks", "Setup Git hooks", "bool", True),
                FormField("setup_vscode", "Write VS Code settings", "bool", True),
            ]
        )
        answers = run_form(
            f"Setup {project_type} project\n{project_path.resolve()}",
            fields,
            approve="Run setup",
        )
        if answers is None:
            return None
        return {
            "project_type": project_type,
            "project_path": str(project_path),
            "options": {key: bool(value) for key, value in answers.items()},
        }


__all__ = ["ProjectWizard"]
