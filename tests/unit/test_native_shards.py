"""Native partitions are explicit, exhaustive and required by the release gate."""

import re
import shlex
from pathlib import Path

import pytest
import yaml

from tests.native_runner import NATIVE_SHARDS, native_shard


@pytest.mark.parametrize("name", NATIVE_SHARDS)
def test_native_test_belongs_to_exactly_one_known_shard(name):
    assert native_shard([name]) == name


@pytest.mark.parametrize(
    "names", [[], ["unknown"], ["python", "updates"], ["python", "python"], [""]]
)
def test_invalid_or_ambiguous_native_partition_is_rejected(names):
    with pytest.raises(ValueError, match="exactly one"):
        native_shard(names)


def test_ci_runs_all_windows_shards_on_separate_serial_runners_before_tagging():
    root = Path(__file__).parents[2]
    ci = yaml.safe_load(
        (root / ".github/workflows/01-ci.yml").read_text(encoding="utf-8")
    )
    native = ci["jobs"]["windows-native"]
    shards = native["strategy"]["matrix"]["include"]
    assert {row["shard"] for row in shards} == set(NATIVE_SHARDS)
    assert len(shards) == len(NATIVE_SHARDS)
    assert native["runs-on"] == "windows-2025"
    assert native["strategy"]["fail-fast"] is False
    commands = [s.get("run", "") for s in native["steps"]]
    assert any("--native-shard ${{ matrix.shard }} -n 0" in cmd for cmd in commands)
    assert any("-m slow" in cmd and "-m e2e" in cmd for cmd in commands)
    artifacts = next(
        s["with"]["name"]
        for s in native["steps"]
        if "actions/upload-artifact@" in s.get("uses", "")
    )
    assert "${{ matrix.shard }}" in artifacts
    linux = [
        row
        for row in ci["jobs"]["test"]["strategy"]["matrix"]["include"]
        if row["suite"] == "slow"
    ]
    assert [(row["os"], row["workers"]) for row in linux] == [("ubuntu-24.04", 2)]
    result = ci["jobs"]["result"]
    assert result["name"] == "CI result"
    assert result["if"] == "always()"
    assert set(result["needs"]) == set(ci["jobs"]) - {"install-deps", "result"}
    release = yaml.safe_load(
        (root / ".github/workflows/02-tag-sync.yml").read_text(encoding="utf-8")
    )
    assert release["jobs"]["ci"]["with"]["full-native"] is True
    assert release["jobs"]["tag-sync"]["needs"] == "ci"


@pytest.mark.parametrize("mode", ["full", "smoke"])
@pytest.mark.parametrize("shard", NATIVE_SHARDS)
def test_rendered_windows_command_keeps_shard_arguments_on_the_same_line(mode, shard):
    root = Path(__file__).parents[2]
    ci = yaml.safe_load(
        (root / ".github/workflows/01-ci.yml").read_text(encoding="utf-8")
    )
    template = next(
        s["run"]
        for s in ci["jobs"]["windows-native"]["steps"]
        if "--native-shard" in s.get("run", "")
    )
    expression = re.search(r"\$\{\{.*?\}\}", template, re.DOTALL)
    assert expression is not None
    commands = re.findall(r"(?:&&|\|\|) '([^']+)'", expression[0])
    assert len(commands) == 2
    command = commands[0 if mode == "full" else 1]
    rendered = (
        template.replace(expression[0], command)
        .replace("${{ matrix.shard }}", shard)
        .strip()
    )
    # YAML preserves a newline after a more-indented folded expression.
    # PowerShell then parses --native-shard as a new unary-operator statement.
    assert "\n" not in rendered
    arguments = shlex.split(rendered)
    assert arguments[:5] == ["uv", "run", "--no-sync", "poe", "test"]
    assert arguments[arguments.index("--native-shard") + 1] == shard
    assert arguments[arguments.index("-m") + 1] == ("slow" if mode == "full" else "e2e")
    assert arguments[arguments.index("-n") + 1] == "0"
