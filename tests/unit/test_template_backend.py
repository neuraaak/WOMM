"""Real versioned catalog operations with read-only, stale-checked previews."""

import pytest
from typer.testing import CliRunner

from tests.unit.test_template_update import _git, _write
from womm.commands.project.template import template_group
from womm.exceptions.project import ProjectServiceError
from womm.interfaces.project.template_store_interface import TemplateStoreInterface
from womm.tui.template_backend import TemplateActions, TemplateRequest


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("WOMM_HOME", str(tmp_path / "home"))
    source = tmp_path / "source"
    source.mkdir()
    (source / "copier.yml").write_text('_womm:\n  version: "1.0.0"\n')
    (source / "config.txt").write_text("old value\n")
    return TemplateActions(), source


def test_catalog_preview_add_update_rollback_remove(catalog):
    actions, source = catalog
    request = TemplateRequest("add", target="mine", source=str(source))
    plan = actions.preview(request)
    assert all(entry.id != "mine" for entry in actions.list())
    assert actions.apply(plan).success
    first = actions.show("user/mine")
    (source / "config.txt").write_text("new value\n")
    plan = actions.preview(TemplateRequest("update", target="user/mine"))
    assert "-old value" in plan.diff and "+new value" in plan.diff
    assert (first.source / "config.txt").read_text() == "old value\n"
    assert actions.apply(plan).success
    assert actions.show("user/mine").store_version == 2
    plan = actions.preview(
        TemplateRequest("rollback", target="user/mine", version="v1")
    )
    assert actions.show("user/mine").store_version == 2
    assert actions.apply(plan).success
    assert actions.show("user/mine").store_version == 1
    plan = actions.preview(TemplateRequest("remove", target="user/mine"))
    assert "ALL its kept versions" in plan.summary
    assert actions.apply(plan).success
    assert source.is_dir()
    assert not first.storage.exists()


@pytest.mark.parametrize("action", ["remove", "rollback", "update"])
def test_official_templates_are_read_only(catalog, action):
    actions, _ = catalog
    with pytest.raises(ValueError, match="[Oo]fficial"):
        actions.preview(TemplateRequest(action, target="official/python"))


def test_stale_source_or_catalog_prevents_write(catalog):
    actions, source = catalog
    request = TemplateRequest("add", target="mine", source=str(source))
    plan = actions.preview(request)
    (source / "config.txt").write_text("changed after preview")
    assert not actions.apply(plan).success
    assert all(entry.id != "mine" for entry in actions.list())
    plan = actions.preview(request)
    TemplateStoreInterface().add_template("other", source)
    assert not actions.apply(plan).success
    assert all(entry.id != "mine" for entry in actions.list())


def test_init_is_not_written_until_apply_and_refuses_occupied_destination(
    catalog, tmp_path
):
    actions, _ = catalog
    destination = tmp_path / "skeleton"
    plan = actions.preview(TemplateRequest("init", destination=str(destination)))
    assert not destination.exists()
    assert actions.apply(plan).success
    assert (destination / "copier.yml").is_file()
    with pytest.raises(ProjectServiceError, match="[Dd]estination|[Ee]mpty|force"):
        actions.preview(TemplateRequest("init", destination=str(destination)))


def test_extraction_update_decisions_and_dry_run(catalog, tmp_path):
    actions, _ = catalog
    project = tmp_path / "project"
    project.mkdir()
    _git(project, "init", "-q")
    _write(project / "pyproject.toml", '[project]\nname="acme"\n')
    _write(project / "config.txt", "old value\n")
    _git(project, "add", "-A")
    destination = tmp_path / "extracted"
    plan = actions.preview(
        TemplateRequest("init", destination=str(destination), source=str(project))
    )
    assert not destination.exists()
    assert actions.apply(plan).success
    _write(project / "config.txt", "new value\n")
    _write(project / "extra.txt", "optional new file\n")
    _git(project, "add", "-A")
    result = CliRunner().invoke(
        template_group, ["update", str(destination), "--dry-run", "--plain"]
    )
    assert result.exit_code == 0, result.output
    assert "-old value" in result.output and "+new value" in result.output
    assert "\x1b" not in result.output
    assert (destination / "template/config.txt").read_text() == "old value\n"
    plan = actions.preview(TemplateRequest("update", target=str(destination)))
    assert {str(change.source) for change in plan.update.questions()} == {"extra.txt"}
    assert actions.apply(plan, ("extra.txt",)).success
    assert (destination / "template/config.txt").read_text() == "new value\n"
    assert (destination / "template/extra.txt").read_text() == "optional new file\n"


def test_init_refuses_destination_occupied_after_preview(catalog, tmp_path):
    actions, _ = catalog
    destination = tmp_path / "occupied-later"
    plan = actions.preview(TemplateRequest("init", destination=str(destination)))
    destination.mkdir()
    keep = destination / "keep.txt"
    keep.write_text("original")
    with pytest.raises(ProjectServiceError):
        actions.apply(plan)
    assert keep.read_text() == "original"
    assert not (destination / "copier.yml").exists()


def test_inline_plain_output_is_literal_and_resets_between_commands(catalog):
    _, source = catalog
    (source / "copier.yml").write_text('_womm:\n  description: "[red]literal[/red]"\n')
    runner = CliRunner()
    result = runner.invoke(template_group, ["add", "mine", str(source), "--plain"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(template_group, ["show", "mine", "-v", "--plain"])
    assert result.exit_code == 0
    assert "[red]literal[/red]" in result.output
    assert "Stored version: v1" in result.output
    assert "\x1b" not in result.output
    from womm.ui.project.templates.template_store_display import _PLAIN

    assert _PLAIN.get() is False


def test_previous_version_is_resolved_in_the_confirmed_request(catalog):
    actions, source = catalog
    assert actions.apply(
        actions.preview(TemplateRequest("add", target="mine", source=str(source)))
    ).success
    (source / "config.txt").write_text("v2")
    assert actions.apply(
        actions.preview(TemplateRequest("update", target="mine"))
    ).success
    plan = actions.preview(TemplateRequest("rollback", target="mine"))
    assert plan.request.version == "v1"
    assert actions.apply(plan).success


def test_diff_handles_binary_content_and_missing_final_newlines():
    from womm.ui.project.templates.template_diff import content_diff

    diff = content_diff("file.txt", b"old", b"new")
    assert "-old\n\\ No newline" in diff
    assert "+new\n\\ No newline" in diff
    assert "binary content changed" in content_diff("binary", b"\x00", b"\x00x")
