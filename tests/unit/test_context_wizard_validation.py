"""The context wizard rejects unsupported files before creating menu entries."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from prompt_toolkit.document import Document
from prompt_toolkit.validation import ValidationError

from womm.ui.context import wizard


@pytest.mark.parametrize(
    "kind,extension",
    [("script", suffix) for suffix in (".py", ".BAT", ".ps1", ".exe", ".cmd", ".msi")]
    + [
        ("icon", suffix)
        for suffix in (".ico", ".EXE", ".dll", ".png", ".jpg", ".jpeg", ".bmp")
    ],
)
def test_browser_accepts_supported_file(tmp_path, monkeypatch, kind, extension):
    path = tmp_path / f"supported{extension}"
    path.touch()
    validator = _browser_validator(monkeypatch, kind)
    assert validator.validate(Document(str(path))) is None


@pytest.mark.parametrize("kind", ["script", "icon"])
@pytest.mark.parametrize("invalid", ["unsupported.txt", "missing.py", "directory.exe"])
def test_browser_rejects_unsupported_missing_and_directory_paths(
    tmp_path, monkeypatch, kind, invalid
):
    path = tmp_path / invalid
    if invalid.startswith("directory"):
        path.mkdir()
    elif invalid.startswith("unsupported"):
        path.touch()
    validator = _browser_validator(monkeypatch, kind)
    with pytest.raises(ValidationError):
        validator.validate(Document(str(path)))


def _browser_validator(monkeypatch, kind):
    filepath = Mock(return_value=SimpleNamespace(execute=lambda: None))
    monkeypatch.setattr(wizard.inquirer, "filepath", filepath)
    if kind == "script":
        wizard.ContextMenuWizard._select_script_with_inquirer()
    else:
        monkeypatch.setattr(
            wizard.inquirer,
            "select",
            lambda **_kwargs: SimpleNamespace(execute=lambda: "browse"),
        )
        wizard.ContextMenuWizard._select_icon_with_inquirer()
    return filepath.call_args.kwargs["validate"]


@pytest.mark.parametrize("kind,extension", [("script", ".py"), ("icon", ".ico")])
@pytest.mark.parametrize("accepted", [True, False])
def test_manual_fallback_validates_file(
    tmp_path, monkeypatch, kind, extension, accepted
):
    path = tmp_path / ("file" + (extension if accepted else ".txt"))
    path.touch()
    monkeypatch.setattr("builtins.input", lambda _prompt: str(path))
    monkeypatch.setattr(
        wizard.InteractiveMenu,
        "select_from_list",
        lambda *_args, **_kwargs: {"value": "manual"},
    )
    select = (
        wizard.ContextMenuWizard._select_script_fallback
        if kind == "script"
        else wizard.ContextMenuWizard._select_icon_fallback
    )
    assert select() == (str(path) if accepted else None)


def test_manual_icon_prompt_validates_file_and_allows_automatic(tmp_path, monkeypatch):
    valid = tmp_path / "icon.ico"
    invalid = tmp_path / "notes.txt"
    valid.touch()
    invalid.touch()
    monkeypatch.setattr(
        wizard.inquirer,
        "select",
        lambda **_kwargs: SimpleNamespace(execute=lambda: "manual"),
    )
    text = Mock(return_value=SimpleNamespace(execute=lambda: ""))
    monkeypatch.setattr(wizard.inquirer, "text", text)
    assert wizard.ContextMenuWizard._select_icon_with_inquirer() == "auto"
    validate = text.call_args.kwargs["validate"]
    assert validate(str(valid))
    assert validate("")
    assert not validate(str(invalid))
    assert not validate(str(tmp_path / "missing.ico"))
    assert not validate(str(tmp_path))
