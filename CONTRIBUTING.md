# Contributing to Works On My Machine (WOMM)

All contributors must open a **pull request** targeting `main`, including for
documentation changes. Only the repository owner may commit or push directly
to `main`.

## Start a change

1. Check existing issues and pull requests for related work. For a large
   change, discuss the proposed behavior before implementing it.
2. Fork the repository if you need write access. In your clone, create a
   branch from the latest `main` and keep it focused on one change.
3. Install [uv](https://docs.astral.sh/uv/) and run these commands from the
   repository root.

```sh
uv sync --locked --group dev
uv run poe check
```

## Verify your change

Add a regression test for a bug fix. Update examples and documentation when
behavior changes. Run `uv run poe check` again before submitting code and
`uv run poe docs-build` when you change the documentation site.

Run project generation in a temporary directory. Mock changes to the user
profile and system settings. Include the CLI invocation and expected exit code.

## Fast and native tests

`uv run pytest` and `uv run poe check` exclude `slow` tests by default.
Mark a test `@pytest.mark.e2e` when it installs dependencies, invokes a native
package manager, or runs a generated project's toolchain. The collection hook
also marks it `slow` for the CI selectors. Test names never determine this
classification: mocked install/build tests belong in the fast suite.

Use `uv run poe test-e2e` for native checks and `uv run poe test-all` for the
complete suite. `tests/unit/test_create_setup_matrix.py` runs every official
profile through the real `womm create --setup`, then the generated toolchain
from the environment that setup produced; pull requests run one Python and
one JavaScript profile, the full native runs all of them on Linux and Windows. Explicit node IDs still obey the default marker expression;
add `-m e2e` to run a native node directly. Keep each project's writable files,
virtual environment and `node_modules` isolated; do not share mutable install
fixtures. The fast CI coverage gate remains 60%.

Native tests are limited to 600 seconds each; other tests default to 60
seconds (`pytest-timeout`, thread watchdog on every OS). Tests may declare a
specific `@pytest.mark.timeout(...)` when justified. Native subprocesses use
the shorter of their requested timeout, 300 seconds, and the item's remaining
budget. The harness reserves time to terminate process trees before the hard
watchdog, using a POSIX process group or Windows `taskkill /T /F`.

Successful native workspaces are removed immediately after each case; failed
workspaces are retained by pytest for inspection. This bounds disk usage
without sharing mutable virtual environments or node_modules between tests.

Native commands, Copier rendering and workspace cleanup record elapsed
seconds in the JUnit properties and captured output. The native CI jobs summarize those timings in
the run summary. Run locally with `--junitxml=native-results.xml` and summarize
with `python .scripts/dev/summarize_native_tests.py native-results.xml`.

Reuse downloaded packages, not writable environments: npm's cache is keyed on
the JavaScript template's manifest/version declarations and CI setup. uv's
native cache is separate from the dependency primer and has distinct smoke
and full-suite keys. Every test keeps its own generated files, virtual
environment and `node_modules`. All generated profiles still install and run
their toolchains; `npm ci` reinstallation is checked once in a dedicated
lockfile test, and locked uv sync remains covered by the existing lockfile
contract test.

## Open a pull request

Use English and [Conventional Commits](https://www.conventionalcommits.org/)
for commit messages. Push your branch and open a pull request against `main`.
Include the following so reviewers can reproduce your results.

- The problem, the proposed change and any related issue.
- Steps to verify the behavior, including the expected result.
- Checks you ran, their results and any checks you skipped with the reason.

Follow [SECURITY.md](SECURITY.md) for private vulnerability reports. Remove
credentials and personal data from logs and examples before sharing them.
