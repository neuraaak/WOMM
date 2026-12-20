#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# CHECK_TOOL_VERSIONS - Propose updates of the centralised tool versions
# ///////////////////////////////////////////////////////////////

"""Compare the official templates' tool versions with PyPI and npm.

For every entry of ``tool_versions`` in the official ``copier.yml`` files,
report the newest patch of the current minor and any newer minor.

- ``--write`` applies the patch updates only, in place, keeping the rest of
  each ``copier.yml`` as written. A patch stays within the minor that the
  migration registry and the generated profiles already support.
- A newer minor is only reported: it needs a reviewed transition in
  ``src/womm/assets/migrations/tooling.json`` (see CONTRIBUTING.md).

The script never touches a user project. Validate a proposal with
``uv run poe check`` and the native profiles before releasing it.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# Third-party imports
import yaml
from packaging.version import InvalidVersion, Version

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "src" / "womm" / "assets"
REGISTRY_INDEX = {"python": "pypi", "javascript": "npm"}

Fetch = Callable[[str, str], list[str]]

# ///////////////////////////////////////////////////////////////
# DATA
# ///////////////////////////////////////////////////////////////


@dataclass(frozen=True)
class Proposal:
    """What a registry offers for one centralised version."""

    language: str
    key: str
    package: str
    current: str
    patch: str | None
    minor: str | None


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def fetch_versions(index: str, package: str) -> list[str]:
    """Return the published, non-yanked versions of a package."""
    quoted = urllib.parse.quote(package, safe="@")
    url = (
        f"https://pypi.org/pypi/{quoted}/json"
        if index == "pypi"
        else f"https://registry.npmjs.org/{quoted}"
    )
    # Both URLs are fixed https endpoints; only the package name varies.
    request = urllib.request.Request(  # noqa: S310
        url, headers={"Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310  # nosec B310
        data = json.load(response)
    if index == "pypi":
        return [
            version
            for version, files in data["releases"].items()
            if files and not all(file.get("yanked") for file in files)
        ]
    return [
        version
        for version, meta in data["versions"].items()
        if not meta.get("deprecated")
    ]


def packages_by_key(registry: dict) -> dict[str, str]:
    """Map each ``version_key`` to the first package that declares it."""
    packages: dict[str, str] = {}
    for package, spec in registry["tools"].items():
        packages.setdefault(spec["version_key"], package)
    return packages


def propose(
    language: str, key: str, package: str, current: str, published: list[str]
) -> Proposal:
    """Pick the newest patch of the current minor and the newest later minor."""
    now = Version(current)
    stable = []
    for raw in published:
        try:
            version = Version(raw)
        except InvalidVersion:
            continue
        if not version.is_prerelease and not version.is_devrelease:
            stable.append(version)
    same_minor = [v for v in stable if v.release[:2] == now.release[:2] and v > now]
    later = [v for v in stable if v.release[:2] > now.release[:2]]
    return Proposal(
        language=language,
        key=key,
        package=package,
        current=current,
        patch=str(max(same_minor)) if same_minor else None,
        minor=str(max(later)) if later else None,
    )


def collect(fetch: Fetch = fetch_versions, assets: Path = ASSETS) -> list[Proposal]:
    """Build a proposal for every centralised tool version."""
    registry = json.loads(
        (assets / "migrations" / "tooling.json").read_text(encoding="utf-8")
    )
    packages = packages_by_key(registry)
    proposals = []
    for language, index in REGISTRY_INDEX.items():
        copier = assets / "copier" / "official" / language / "copier.yml"
        seeds = yaml.safe_load(copier.read_text(encoding="utf-8"))["tool_versions"][
            "default"
        ]
        for key, current in seeds.items():
            package = packages.get(key)
            if package is None:
                raise SystemExit(f"{language}: {key} is not in the migration registry")
            proposals.append(
                propose(language, key, package, str(current), fetch(index, package))
            )
    return proposals


def write_patches(proposals: list[Proposal], assets: Path = ASSETS) -> int:
    """Rewrite the patch proposals in each ``copier.yml``; return the count."""
    written = 0
    for language in REGISTRY_INDEX:
        path = assets / "copier" / "official" / language / "copier.yml"
        text = path.read_text(encoding="utf-8")
        for proposal in proposals:
            if proposal.language != language or proposal.patch is None:
                continue
            pattern = re.compile(
                rf'^(\s+{re.escape(proposal.key)}:\s*)"{re.escape(proposal.current)}"',
                re.MULTILINE,
            )
            text, count = pattern.subn(rf'\g<1>"{proposal.patch}"', text, count=1)
            if count != 1:
                raise SystemExit(f"{language}: cannot rewrite {proposal.key}")
            written += 1
        path.write_text(text, encoding="utf-8")
    return written


def main(argv: list[str] | None = None) -> int:
    """Print the proposals; with ``--write``, apply the patch updates."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--write", action="store_true", help="apply patch updates to copier.yml"
    )
    args = parser.parse_args(argv)

    proposals = collect()
    for proposal in proposals:
        notes = []
        if proposal.patch:
            notes.append(f"patch {proposal.patch}")
        if proposal.minor:
            notes.append(f"newer {proposal.minor} (needs a reviewed transition)")
        status = ", ".join(notes) or "up to date"
        print(
            f"{proposal.language:<10} {proposal.package:<28} "
            f"{proposal.current:<10} {status}"
        )
    if args.write:
        print(f"Wrote {write_patches(proposals)} patch update(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
