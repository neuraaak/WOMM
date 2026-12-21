"""Native partitions are explicit, exhaustive and required by the release gate."""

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
    ci = yaml.safe_load((root / ".github/workflows/01-ci.yml").read_text())
    native = ci["jobs"]["windows-native"]
    shards = native["strategy"]["matrix"]["include"]
    assert {row["shard"] for row in shards} == set(NATIVE_SHARDS)
    assert len(shards) == len(NATIVE_SHARDS)
    assert native["runs-on"] == "windows-latest"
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
    release = yaml.safe_load((root / ".github/workflows/02-tag-sync.yml").read_text())
    assert release["jobs"]["ci"]["with"]["full-native"] is True
    assert release["jobs"]["tag-sync"]["needs"] == "ci"
