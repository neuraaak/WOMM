"""Every release's tool versions must stay updatable to the current ones.

``tests/fixtures/tooling_releases.json`` records the ``tool_versions`` the
official templates shipped at each release since they were centralised
(5.3.0). A project created by any of those releases can only be updated if
``setup --update`` reaches today's versions from them: a patch within the
same minor, or a reviewed transition of the migration registry. Moving a
tool across a minor boundary without adding that transition fails here,
before release, rather than in a user's project.
"""

import json
from pathlib import Path

import pytest
import yaml
from packaging.version import Version

from womm._version import __version__
from womm.services.project.tooling_migrations import check_transition
from womm.shared.paths import packaged_assets

_HISTORY = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tooling_releases.json").read_text(
        encoding="utf-8"
    )
)["releases"]
_REGISTRY = json.loads(
    packaged_assets().joinpath("migrations", "tooling.json").read_text("utf-8")
)


def _current_seeds(language: str) -> dict[str, str]:
    copier = packaged_assets().joinpath("copier", "official", language, "copier.yml")
    return yaml.safe_load(copier.read_text("utf-8"))["tool_versions"]["default"]


def test_the_current_release_records_its_tool_versions():
    """Each release adds its entry, so the next one is checked against it."""
    assert __version__ in _HISTORY, (
        f"Add the tool_versions of {__version__} to tests/fixtures/"
        "tooling_releases.json"
    )
    assert _HISTORY[__version__] == {
        language: _current_seeds(language) for language in ("python", "javascript")
    }


@pytest.mark.parametrize("release", sorted(_HISTORY, key=Version))
@pytest.mark.parametrize("language", ["python", "javascript"])
def test_each_release_reaches_the_current_tool_versions(release, language):
    historical = _HISTORY[release][language]
    current = _current_seeds(language)
    for tool, spec in _REGISTRY["tools"].items():
        key = spec["version_key"]
        if key not in historical or key not in current:
            continue
        source, target = historical[key], current[key]
        assert Version(target) >= Version(source), (
            f"{tool} moved back from {source} (in {release}) to {target}"
        )
        # Raises when a minor boundary has no reviewed transition. Consent is
        # granted: a destructive but reviewed transition is still a path.
        check_transition(_REGISTRY, tool, source, target, True)


def test_every_registered_transition_names_a_known_tool():
    for rule in _REGISTRY["transitions"]:
        assert rule["tool"] in _REGISTRY["tools"], rule["id"]
        assert rule.get("reference", "").startswith("https://"), rule["id"]
