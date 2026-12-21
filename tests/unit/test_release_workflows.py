"""Exercise release shell guards without dispatching, publishing or deploying."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[2]
BASH = shutil.which("bash")
GIT = shutil.which("git")
pytestmark = pytest.mark.skipif(
    sys.platform != "linux" or not BASH or not GIT or not shutil.which("jq"),
    reason="Release shell jobs run on Ubuntu and require Bash, Git and jq",
)


def step(workflow, job, name):
    jobs = yaml.safe_load((ROOT / ".github/workflows" / workflow).read_text())["jobs"]
    return next(s["run"] for s in jobs[job]["steps"] if s.get("name") == name)


def run(script, cwd, **environment):
    return subprocess.run(
        [BASH, "-e", "-c", script],
        cwd=cwd,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def repository(tmp_path):
    for args in [
        ["init", "-b", "main"],
        ["config", "user.name", "Release test"],
        ["config", "user.email", "release@example.invalid"],
        ["commit", "--allow-empty", "-m", "Initial"],
        ["remote", "add", "origin", str(tmp_path)],
    ]:
        subprocess.run([GIT, *args], cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


@pytest.mark.parametrize("action,ref", [("create", "v6.0.0"), ("preview", "feature")])
def test_publish_dispatch_targets_release_tag_or_preview_branch(tmp_path, action, ref):
    script = step("02-tag-sync.yml", "publish", "Create publish workflow run")
    result = run(
        'gh() { printf "%s\\n" "$@" > "$LOG"; }\n' + script,
        tmp_path,
        TAG_ACTION=action,
        TAG_NAME="v6.0.0",
        SOURCE_REF="feature",
        VERSION="6.0.0",
        EXPECTED_SHA="123abc",
        GH_REPO="example/WOMM",
        LOG=str(tmp_path / "dispatch"),
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
    )
    assert result.returncode == 0, result.stderr
    arguments = (tmp_path / "dispatch").read_text().splitlines()
    assert arguments[arguments.index("--ref") + 1] == ref
    assert "version=6.0.0" in arguments
    assert "expected_sha=123abc" in arguments


@pytest.mark.parametrize("matches", [False, True])
def test_dispatch_rejects_a_moved_commit(repository, matches):
    sha = subprocess.check_output(
        [GIT, "rev-parse", "HEAD"], cwd=repository, text=True
    ).strip()
    result = run(
        step("03-publish.yml", "validate", "Verify the dispatched commit"),
        repository,
        EXPECTED_SHA=sha if matches else "0" * 40,
    )
    assert (result.returncode == 0) is matches


@pytest.mark.parametrize(
    "scenario", ["matching", "branch", "missing-tag", "moved-head"]
)
def test_create_requires_the_version_tag_and_its_exact_commit(repository, scenario):
    if scenario != "missing-tag":
        subprocess.run([GIT, "tag", "v6.0.0"], cwd=repository, check=True)
    if scenario == "moved-head":
        subprocess.run(
            [GIT, "commit", "--allow-empty", "-m", "Later"],
            cwd=repository,
            check=True,
            capture_output=True,
        )
    result = run(
        step(
            "03-publish.yml",
            "validate",
            "Verify the build commit matches the version tag",
        ),
        repository,
        TAG="v6.0.0",
        BUILD_REF="refs/heads/main" if scenario == "branch" else "refs/tags/v6.0.0",
    )
    assert (result.returncode == 0) is (scenario == "matching"), (
        result.stdout + result.stderr
    )


@pytest.mark.parametrize(
    "deploy_succeeds,has_dev", [(False, True), (True, True), (True, False)]
)
def test_docs_retire_dev_only_after_successful_unreleased_deploy(
    tmp_path, deploy_succeeds, has_dev
):
    script = step("04-docs.yml", "docs", "Deploy unreleased docs (skip)")
    stub = """
uv() {
  printf '%s\\n' "$*" >> "$LOG"
  case "$*" in
    *'mike deploy'*) test "$DEPLOY_OK" = yes ;;
    *'mike list'*) printf '%s\\n' "$VERSIONS" ;;
  esac
}
"""
    result = run(
        stub + script,
        tmp_path,
        LOG=str(tmp_path / "calls"),
        DEPLOY_OK="yes" if deploy_succeeds else "no",
        VERSIONS='[{"version":"dev"}]' if has_dev else "[]",
    )
    calls = (tmp_path / "calls").read_text()
    assert (result.returncode == 0) is deploy_succeeds
    assert ("mike delete --push dev" in calls) is (deploy_succeeds and has_dev)
    if not deploy_succeeds:
        assert "mike list" not in calls
