"""Exercise the real collection policy in an isolated pytest project."""

from pathlib import Path

import pytest

pytest_plugins = ["pytester"]


@pytest.mark.parametrize(
    ("selection", "passed", "deselected"),
    [
        ([], 4, 2),
        (["-m", "slow"], 2, 4),
        (["-m", "e2e"], 1, 5),
        (["-m", ""], 6, 0),
    ],
    ids=["default-fast", "ci-slow", "native-e2e", "all-tests"],
)
def test_suite_selection(
    pytester: pytest.Pytester,
    selection: list[str],
    passed: int,
    deselected: int,
) -> None:
    root = Path(__file__).resolve().parents[2]
    pytester.makepyprojecttoml((root / "pyproject.toml").read_text("utf-8"))
    pytester.makeconftest((root / "tests/conftest.py").read_text("utf-8"))
    unit = pytester.path / "tests/unit"
    unit.mkdir(parents=True)
    (unit / "test_policy.py").write_text(
        """import pytest

@pytest.mark.parametrize('operation', ['install', 'build', 'download', 'deploy'])
def test_simulated_command(operation, request):
    assert request.node.get_closest_marker('unit') is not None
    assert request.node.get_closest_marker('slow') is None

@pytest.mark.e2e
def test_native_tool(request):
    assert request.node.get_closest_marker('slow') is not None
    assert request.node.get_closest_marker('unit') is None

@pytest.mark.slow
def test_other_explicitly_slow_case():
    assert True
""",
        encoding="utf-8",
    )

    result = pytester.runpytest_subprocess("--no-cov", "-q", *selection)

    result.assert_outcomes(passed=passed, deselected=deselected)
