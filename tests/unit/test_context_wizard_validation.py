"""Context registration forms validate files and cancellation before writes."""

import pytest

from womm.services.context import ContextType
from womm.ui.context import wizard


def _answers(script):
    return {
        "script": str(script),
        "label": "Run script",
        "icon": "auto",
        "icon-path": "",
        "scope": "default",
        "category": "image",
        "extensions": "",
    }


@pytest.mark.parametrize("extension", [".py", ".BAT", ".ps1", ".exe", ".cmd", ".msi"])
def test_form_accepts_supported_script(tmp_path, extension):
    path = tmp_path / f"supported{extension}"
    path.touch()
    assert wizard._validate_registration(_answers(path)) is None


@pytest.mark.parametrize(
    "extension", [".ico", ".EXE", ".dll", ".png", ".jpg", ".jpeg", ".bmp"]
)
def test_form_accepts_supported_icon(tmp_path, extension):
    script = tmp_path / "script.py"
    script.touch()
    icon = tmp_path / f"icon{extension}"
    icon.touch()
    answers = {**_answers(script), "icon": "custom", "icon-path": str(icon)}
    assert wizard._validate_registration(answers) is None


@pytest.mark.parametrize("kind", ["script", "icon"])
@pytest.mark.parametrize("invalid", ["unsupported.txt", "missing.py", "directory.exe"])
def test_form_rejects_unsupported_missing_and_directory_paths(tmp_path, kind, invalid):
    script = tmp_path / "script.py"
    script.touch()
    path = tmp_path / invalid
    if invalid.startswith("directory"):
        path.mkdir()
    elif invalid.startswith("unsupported"):
        path.touch()
    answers = _answers(script)
    if kind == "script":
        answers["script"] = str(path)
    else:
        answers.update(icon="custom", **{"icon-path": str(path)})
    assert wizard._validate_registration(answers)


@pytest.mark.parametrize(
    "scope,expected",
    [
        ("default", {ContextType.DIRECTORY, ContextType.BACKGROUND}),
        ("file", {ContextType.FILE}),
        ("files", {ContextType.FILES}),
        ("directory", {ContextType.DIRECTORY}),
        ("background", {ContextType.BACKGROUND}),
        ("root", {ContextType.ROOT}),
        ("category", {ContextType.FILE}),
        ("custom", {ContextType.FILE}),
    ],
)
def test_confirmed_context_form_preserves_scopes(
    tmp_path, monkeypatch, scope, expected
):
    script = tmp_path / "script.py"
    script.touch()
    answers = {
        **_answers(script),
        "scope": scope,
        "extensions": ".py .js",
        "icon": "none",
    }
    monkeypatch.setattr(wizard, "run_form", lambda *_args, **_kwargs: answers)
    target, label, icon, params = wizard.ContextMenuWizard.run_setup()
    assert target == str(script.resolve())
    assert label == "Run script"
    assert icon == "none"
    assert params.context_types == expected
    if scope == "custom":
        assert params.custom_extensions == {".py", ".js"}
    if scope == "category":
        assert params.file_types == {"image"}


def test_cancelled_context_form_returns_no_request(monkeypatch):
    monkeypatch.setattr(wizard, "run_form", lambda *_args, **_kwargs: None)
    assert wizard.ContextMenuWizard.run_setup() == (None, None, None, None)
