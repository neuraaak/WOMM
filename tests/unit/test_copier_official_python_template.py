"""Generation matrix for the official Python template."""

import ast
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from womm.services.project.copier_project_creation_service import (
    CopierProjectCreationService,
    ProjectCreationRequest,
)
from womm.services.project.env_utils import sync_uv_environment, uses_uv
from womm.services.project.template_store_service import TemplateStoreService

# Quotes and backslashes are legal in a free-text answer and must survive
# rendering into TOML.
HOSTILE_DESCRIPTION = 'He said "hi" {curly} <tag> and a \\ backslash'

BASE_ANSWERS = {
    "project_name": "acme-tool",
    "package_name": "acme_tool",
    "description": "A demo project",
    "author_name": "Tester",
}


def render(destination: Path, **overrides: object) -> Path:
    """Render the official Python template with merged answers."""
    source = TemplateStoreService().resolve("official/python").source
    return render_from_source(destination, source, **overrides)


def render_from_source(destination: Path, source: Path, **overrides: object) -> Path:
    """Render a Python template source with merged answers."""
    CopierProjectCreationService().create(
        ProjectCreationRequest(
            template_source=source,
            destination=destination,
            answers={**BASE_ANSWERS, **overrides},
            defaults=True,
        )
    )
    return destination


def test_standard_copier_exclusions_are_preserved(tmp_path: Path):
    source = TemplateStoreService().resolve("official/python").source
    copied_source = tmp_path / "template-source"
    shutil.copytree(source, copied_source)
    template = copied_source / "template"
    (template / ".DS_Store").write_text("metadata", encoding="utf-8")
    (template / "scratch.pyc").write_bytes(b"bytecode")
    (template / "~backup").write_text("backup", encoding="utf-8")
    cache = template / "__pycache__"
    cache.mkdir()
    (cache / "cached.pyc").write_bytes(b"bytecode")

    out = render_from_source(tmp_path / "rendered", copied_source)

    assert not (out / ".DS_Store").exists()
    assert not (out / "scratch.pyc").exists()
    assert not (out / "~backup").exists()
    assert not (out / "__pycache__").exists()


def test_defaults_produce_a_coherent_project(tmp_path: Path):
    out = render(tmp_path / "p")

    assert (out / "pyproject.toml").is_file()
    assert (out / "README.md").is_file()
    assert (out / "src" / "acme_tool" / "__init__.py").is_file()
    assert (out / "tests").is_dir()
    assert (out / ".pre-commit-config.yaml").is_file()
    assert (out / ".vscode" / "settings.json").is_file()
    assert (out / ".python-version").read_text(encoding="utf-8").strip() == "3.13"


def test_flat_layout_places_the_package_at_the_root(tmp_path: Path):
    out = render(tmp_path / "p", use_src_layout=False)

    assert (out / "acme_tool" / "__init__.py").is_file()
    assert not (out / "src").exists()

    data = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["tool"]["hatch"]["version"]["path"] == "acme_tool/__init__.py"
    assert data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == [
        "acme_tool"
    ]


def test_tests_can_be_disabled(tmp_path: Path):
    out = render(tmp_path / "p", with_tests=False)

    assert not (out / "tests").exists()


def test_ci_can_be_disabled(tmp_path: Path):
    out = render(tmp_path / "p", with_ci=False)

    assert not (out / ".github").exists()


def test_vscode_files_can_be_disabled(tmp_path: Path):
    out = render(tmp_path / "p", with_vscode=False)

    assert not (out / ".vscode").exists()
    assert ".vscode/" in (out / ".gitignore").read_text(encoding="utf-8")


def test_vscode_settings_use_ruff_and_ty(tmp_path: Path):
    import json

    out = render(tmp_path / "p")

    extensions = json.loads(
        (out / ".vscode" / "extensions.json").read_text(encoding="utf-8")
    )
    assert "charliermarsh.ruff" in extensions["recommendations"]
    assert "astral-sh.ty" in extensions["recommendations"]
    assert not any(
        rec.startswith("ms-python.mypy") for rec in extensions["recommendations"]
    )

    settings = json.loads(
        (out / ".vscode" / "settings.json").read_text(encoding="utf-8")
    )
    assert settings["python.analysis.typeCheckingMode"] == "off"
    assert "**/.mypy_cache" not in settings["files.exclude"]
    assert settings["files.exclude"]["**/.ruff_cache"] is True
    assert settings["python.testing.pytestEnabled"] is True


def test_vscode_pytest_discovery_disabled_when_tests_disabled(tmp_path: Path):
    import json

    out = render(tmp_path / "p", with_tests=False)

    settings = json.loads(
        (out / ".vscode" / "settings.json").read_text(encoding="utf-8")
    )
    assert settings["python.testing.pytestEnabled"] is False


def test_vscode_recommends_django_extension_for_django_framework(tmp_path: Path):
    import json

    out = render(tmp_path / "p", framework="django")

    extensions = json.loads(
        (out / ".vscode" / "extensions.json").read_text(encoding="utf-8")
    )
    assert "batisteo.vscode-django" in extensions["recommendations"]


def test_pre_commit_uses_the_project_quality_toolchain(tmp_path: Path):
    out = render(tmp_path / "p")

    config = (out / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "ruff check --fix" in config
    assert "ruff format" in config
    assert "ty check" in config
    assert "black" not in config
    assert "flake8" not in config
    assert "isort" not in config


@pytest.mark.parametrize("license_id", ["MIT", "Apache-2.0", "proprietary"])
def test_each_license_renders(tmp_path: Path, license_id: str):
    out = render(tmp_path / license_id, license=license_id)

    import tomllib

    from packaging.licenses import canonicalize_license_expression

    data = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["license"] == (
        "LicenseRef-Proprietary" if license_id == "proprietary" else license_id
    )
    assert canonicalize_license_expression(data["project"]["license"])


@pytest.mark.parametrize("python_version", ["3.13", "3.14"])
def test_supported_python_versions_match_ci(tmp_path: Path, python_version: str):
    out = render(tmp_path / python_version, python_version=python_version)
    workflow = (out / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert (out / ".python-version").read_text(
        encoding="utf-8"
    ).strip() == python_version
    assert '"3.14"' in workflow
    assert ('"3.13"' in workflow) == (python_version == "3.13")
    assert '"3.12"' not in workflow


@pytest.mark.parametrize("description", ["A demo project", HOSTILE_DESCRIPTION])
def test_rendered_pyproject_is_parseable(tmp_path: Path, description: str):
    out = render(tmp_path / "p", description=description)
    data = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))

    assert data["project"]["name"] == "acme-tool"
    assert data["project"]["description"] == description
    assert data["project"]["dynamic"] == ["version"]
    assert data["tool"]["hatch"]["version"]["path"] == "src/acme_tool/__init__.py"

    package_init = out / "src" / "acme_tool" / "__init__.py"
    module = ast.parse(package_init.read_text(encoding="utf-8"))
    assert ast.get_docstring(module) == description


def test_framework_none_renders_no_django_file(tmp_path: Path):
    out = render(tmp_path / "p")

    assert not (out / "manage.py").exists()
    assert not (out / "src" / "acme_tool" / "settings.py").exists()

    data = (out / "pyproject.toml").read_text(encoding="utf-8")
    assert "django" not in data.lower()


@pytest.mark.parametrize("use_src_layout", [True, False])
def test_django_framework_renders_a_working_project(
    tmp_path: Path, use_src_layout: bool
):
    out = render(
        tmp_path / f"django-{use_src_layout}",
        framework="django",
        use_src_layout=use_src_layout,
    )

    package_dir = out / "src" / "acme_tool" if use_src_layout else out / "acme_tool"

    assert (out / "manage.py").is_file()
    assert (package_dir / "settings.py").is_file()
    assert (package_dir / "urls.py").is_file()
    assert (package_dir / "wsgi.py").is_file()
    assert (package_dir / "asgi.py").is_file()
    assert (package_dir / "core" / "__init__.py").is_file()
    assert (package_dir / "core" / "apps.py").is_file()
    assert (package_dir / "core" / "views.py").is_file()

    settings = (package_dir / "settings.py").read_text(encoding="utf-8")
    assert 'ROOT_URLCONF = "acme_tool.urls"' in settings
    assert 'os.environ["DJANGO_SECRET_KEY"]' in settings
    assert 'os.environ.get("DJANGO_DEBUG") == "1"' in settings
    assert "django-insecure-change-me" not in settings

    import tomllib

    data = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))
    assert any(dep.startswith("django") for dep in data["project"]["dependencies"])
    dev_deps = data["dependency-groups"]["dev"]
    assert any(dep.startswith("pytest-django") for dep in dev_deps)
    assert any(dep.startswith("django-stubs") for dep in dev_deps)


def test_django_ci_workflow_runs_manage_py_check(tmp_path: Path):
    out = render(tmp_path / "p", framework="django")

    workflow = (out / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "python manage.py check" in workflow


def test_django_pytest_ini_declares_settings_module(tmp_path: Path):
    out = render(tmp_path / "p", framework="django")

    data = (out / "pyproject.toml").read_text(encoding="utf-8")
    assert 'DJANGO_SETTINGS_MODULE = "acme_tool.settings"' in data


def test_uv_workflow_uses_uv_commands(tmp_path: Path):
    out = render(tmp_path / "p", framework="django")

    # `womm setup` recognizes a uv project before it has a uv.lock by this table.
    assert uses_uv(out)

    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "uv sync --group dev" in readme
    assert "uv run pytest" in readme
    assert "uv run ruff check ." in readme
    assert "uv run ty check ." in readme
    assert "pip install" not in readme

    workflow = (out / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "astral-sh/setup-uv" in workflow
    assert "uv sync --locked --group dev" in workflow
    assert "uv run --no-sync ruff check ." in workflow
    assert "uv run --no-sync ruff format --check ." in workflow
    assert "uv run --no-sync ty check ." in workflow
    assert "uv run --no-sync pytest" in workflow
    assert "uv run --no-sync python manage.py check" in workflow
    assert "uv build" in workflow
    assert "DJANGO_SECRET_KEY" in workflow
    assert "permissions:\n  contents: read" in workflow
    assert "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" in workflow
    assert "pip install" not in workflow

    precommit = (out / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "entry: uv run ruff check --fix" in precommit
    assert "entry: uv run ruff format" in precommit
    assert "entry: uv run ty check" in precommit


def test_pip_workflow_used_when_uv_disabled(tmp_path: Path):
    out = render(tmp_path / "p", framework="django", use_uv=False)

    assert not uses_uv(out)

    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "pip install -e . --group dev" in readme
    assert "uv" not in readme.lower()

    workflow = (out / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "astral-sh/setup-uv" not in workflow
    assert "pip install -e . --group dev" in workflow
    assert "pip>=25.1" in workflow
    assert "python -m build" in workflow
    assert "ruff format --check ." in workflow
    assert "ruff check ." in workflow
    assert "python manage.py check" in workflow
    assert "uv run" not in workflow

    precommit = (out / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "entry: ruff check --fix" in precommit
    assert "entry: uv run" not in precommit


@pytest.mark.native_shard("python")
@pytest.mark.e2e
@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_uv_setup_leaves_the_lockfile_the_generated_ci_requires(tmp_path: Path):
    # The generated CI starts with `uv sync --locked`: without a uv.lock it
    # fails before running anything.
    out = render(tmp_path / "p")

    sync_uv_environment(out, install_deps=True)

    assert (out / "uv.lock").is_file()
    result = subprocess.run(
        [shutil.which("uv"), "sync", "--locked", "--group", "dev"],
        cwd=out,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("name", ["Super Project64", "-bad", "bad-", "a b"])
def test_project_name_must_be_a_valid_distribution_name(tmp_path: Path, name: str):
    from womm.exceptions.project import ProjectServiceError

    with pytest.raises(ProjectServiceError, match="project_name"):
        render(tmp_path / "out", project_name=name)


def test_project_name_accepts_pep_508_names(tmp_path: Path):
    out = render(tmp_path / "out", project_name="Acme.Tool_2")

    pyproject = tomllib.loads((out / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["name"] == "Acme.Tool_2"
