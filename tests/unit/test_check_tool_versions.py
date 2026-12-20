"""The tool version checker proposes patches and only reports minors."""

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest
import yaml

from womm.shared.paths import packaged_assets

_SCRIPT = Path(__file__).parents[2] / ".scripts" / "dev" / "check_tool_versions.py"
_spec = importlib.util.spec_from_file_location("check_tool_versions", _SCRIPT)
assert _spec is not None and _spec.loader is not None
checker = importlib.util.module_from_spec(_spec)
# dataclasses resolve their module through sys.modules.
sys.modules[_spec.name] = checker
_spec.loader.exec_module(checker)


def test_proposes_the_newest_patch_and_reports_later_minors():
    proposal = checker.propose(
        "python",
        "ruff",
        "ruff",
        "0.17.2",
        ["0.17.1", "0.17.3", "0.17.9", "0.18.0rc1", "0.18.1", "0.19.0", "bad"],
    )

    assert proposal.patch == "0.17.9"
    assert proposal.minor == "0.19.0"


def test_an_up_to_date_version_proposes_nothing():
    proposal = checker.propose(
        "javascript", "biome", "@biomejs/biome", "2.6.8", ["2.6.8"]
    )

    assert (proposal.patch, proposal.minor) == (None, None)


@pytest.fixture
def assets(tmp_path):
    copy = tmp_path / "assets"
    shutil.copytree(Path(str(packaged_assets())), copy)
    return copy


def _seeds(assets: Path, language: str) -> dict:
    path = assets / "copier" / "official" / language / "copier.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["tool_versions"]["default"]


def test_write_applies_patches_only_and_keeps_the_file(assets):
    before = _seeds(assets, "python")
    published = {"ruff": ["0.17.5", "0.18.0"], "mypy": ["9.0.0"]}

    proposals = checker.collect(
        lambda _index, package: published.get(package, []), assets
    )
    written = checker.write_patches(proposals, assets)

    after = _seeds(assets, "python")
    assert written == 1
    assert after["ruff"] == "0.17.5"
    assert after["mypy"] == before["mypy"]
    assert {k: v for k, v in after.items() if k != "ruff"} == {
        k: v for k, v in before.items() if k != "ruff"
    }
    copier = assets / "copier" / "official" / "python" / "copier.yml"
    assert "# Minimum tested versions" in copier.read_text(encoding="utf-8")


def test_every_centralised_version_has_a_registry_package(assets):
    proposals = checker.collect(lambda _index, _package: [], assets)

    keys = {(p.language, p.key) for p in proposals}
    for language in ("python", "javascript"):
        assert {(language, key) for key in _seeds(assets, language)} <= keys
