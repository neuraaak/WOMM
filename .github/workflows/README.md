# CI/CD Pipeline

Numbered workflows each own one responsibility. `03` is a directly dispatched
workflow, not a reusable workflow: it is the only OIDC upload implementation.

```text
00-install-deps  <- dependency cache primer
01-ci            <- lint / types / security / OS × Python tests
02-tag-sync      <- CI -> tag decision -> dispatch 03 (separate run)
03-publish       <- validate/build -> optional upload -> call 04
04-docs          <- versioned / unreleased / preview docs
```

## Modes

| Mode | 02 | 03 | 04 |
| --- | --- | --- | --- |
| create | CI, create immutable version tag, dispatch 03 on that tag | Verify tag/commit, quality gate, build, OIDC upload | Version + latest, only after successful upload |
| skip | Version tag exists; call 04 directly | Not dispatched | Unreleased snapshot |
| preview | Off-main dispatch; CI, no tag, dispatch 03 on source ref | Quality gate and build; no upload | Build only, no push |

`03` also supports direct manual dispatch with `create` or `preview` (default).
The optional `version` and `expected_sha` inputs let `02` assert that the run
uses the version and commit it validated. If the source branch moves before
GitHub creates a preview run, validation fails instead of building other code.
Every dispatch runs `poe check`, including automated dispatches: an input
claiming CI already passed cannot bypass the gate.

## Separate workflow runs

A tag pushed by `GITHUB_TOKEN` does not trigger a tag-push workflow.
`workflow_dispatch` is an exception to that loop protection: `02` uses its
built-in, temporary `GITHUB_TOKEN` with job-scoped `actions: write` to dispatch
`03`. No PAT or repository token secret is needed.

Dispatch is asynchronous. A green `02` on create/preview means CI passed and
GitHub accepted the dispatch, not that publication succeeded. Inspect **03 ·
Publish** on the dispatched ref for build, upload and downstream docs results.
`02` does not wait or deploy release/preview docs; `03` owns that ordering.

## Recovery and immutable tags

Version `pyproject.toml` is unchanged by CI. `vX.Y.Z` is created once and never
moved; only the floating `vX-latest` alias moves on release.
A rerun of `02` after tag creation takes the `skip` path even if upload failed.
Recover by running **03 · Publish** from **tag `vX.Y.Z`**, with `tag_action=create`.
The workflow rejects release mode from a branch, a version mismatch or a
commit different from the tag's commit. `skip-existing` supports partial-upload
recovery. Release docs run only after successful upload; rerunning recovery
also retries docs if publication had already completed.

GitHub executes the workflow definition stored at the selected ref. Old tags
retain their old pipeline; this architecture applies to tags containing this
change. Never move an old release tag to retrofit its workflow.

## Trusted Publishing and attestations

The sole publisher for new releases and recovery is:

| Owner | Repository | Workflow | Environment |
| --- | --- | --- | --- |
| neuraaak | WOMM (`womm-cli` on PyPI) | `03-publish.yml` | `pypi` |

Keep this publisher registered in PyPI. The publisher for `02-tag-sync.yml`
is unused by the new pipeline; retain it if recovery of older releases still
requires the older workflow. This change does not edit registry settings.
The GitHub `pypi` environment must allow version tags (and its reviewer rules
still apply). `id-token: write` is confined to the upload job, which explicitly
enables PEP 740 attestations. No `secrets: inherit` or PyPI token is needed.
Check wheel and sdist provenance on PyPI and verify downloaded files with
`pypi-attestations verify pypi <distribution-file>`. Preview does not exercise
registry acceptance, and `skip-existing` does not add attestations retroactively.

WOMM retains full native Linux/Windows validation before tagging and built-wheel\nCLI smoke tests on both operating systems before upload. Preview docs also wait\nfor both wheel smoke tests to pass.\n\n## Local checks

```sh
uv run --frozen --no-build poe check
uv run --frozen --no-build poe build
uv run --frozen --no-build twine check dist/*
uv run --frozen --no-build poe docs-build
```

Tag creation, dispatch, PyPI upload and docs deployment are remote operations.

## Zensical documentation

Zensical reads the existing `mkdocs.yml`. Search and section
indexes are built in. The deployment job generates the technical changelog\nwith git-cliff. The git-sourced
Zensical fork of mike is locked in the separate `deploy` group and installed
only by the docs deployment job (without `--no-build`). The cache primer
excludes that group; later mike commands use `--no-sync`. PR builds and all
create/skip/preview semantics stay the same.

The `skip` path publishes the current `main` documentation as `unreleased`.
It replaces that snapshot on every deployment; numbered releases and `latest`
are preserved. After a successful deployment it removes the legacy `dev`
version from mike, so the selector has only one unreleased entry. This cleanup
is idempotent and never runs on `preview`.

## Test execution policy (#45)

Fast tests run on every Linux/Windows × Python 3.13/3.14 pair, with the
60% coverage gate. Native slow tests run separately on both Linux and Windows,
using only the minimum supported Python (3.13).

On pull requests, each native job runs three smoke cases: a generated Python
Ruff/Ty project, a generated JavaScript/TypeScript Biome project, and a real
pip tooling update. Both native jobs run the complete slow suite daily at
03:17 UTC, on manual runs by default, and through `02-tag-sync.yml` with
`full-native: true`. Tagging and publishing wait for full native validation
on both OSes on the same commit. A manual run can set `full-native: false`
to reproduce PR validation. Nightly runs validate only; they do not tag,
publish, or deploy.

| OS | Python | Suite |
| --- | --- | --- |
| Ubuntu 24.04 | 3.13 | fast |
| Ubuntu 24.04 | 3.14 | fast |
| Windows | 3.13 | fast |
| Windows | 3.14 | fast |
| Ubuntu 24.04 | 3.13 | slow (smoke on PRs, full nightly/before release) |
| Windows | 3.13 | slow (smoke on PRs, full nightly/before release) |

Native jobs explicitly install the additional package managers used by the
full suite and fail if required executables are missing. Every test cell
uploads a JUnit report and prints all test durations. Coverage remains gated
at 60%; native slow cells run without coverage. The former Ubuntu `all` check is
replaced by separate `fast` and `slow` checks; update branch protection if it
requires the old name. The other test check names remain unchanged. `slow`
describes the test category, not whether the full or smoke selection ran.

Compare several PR runs against the original Windows slow baseline of
20m23s (run 47714560976). The initial target is under five minutes for PR CI;
it is a target to measure, not a guaranteed duration. Native installs are
explicitly marked `e2e` and also selected by `slow`;
fast install/build tests using fakes remain in the fast jobs. Local pytest
excludes `slow` by default, so native smoke commands explicitly select `e2e`.
Test jobs sync only the `test` group plus the project runtime dependencies.
Fast tests default to a 60s watchdog; native tests use 600s, with individual
commands capped at 300s and the remaining item budget. The native adapter
terminates command process trees on timeout. Render/command/cleanup timings are
recorded in JUnit and aggregated by the final Summary step.

Native npm downloads are cached against the template manifest/version inputs
and workflow setup. Native uv caches use separate smoke/full suffixes and
retain downloads; they cannot be pre-empted by the dependency-only cache
primer. These caches never store generated projects, venvs or node_modules.
The six OS/Python jobs, their names and release gating are unchanged.

Successful native workspaces are removed after each test, so the complete
profile matrix does not retain gigabytes of generated environments at once.
Failed workspaces remain available for pytest diagnostics. The per-case
cleanup time is included in JUnit and the job summary.

The full native setup pins Bun 1.2.23, a patch within the declared 1.2 line:
1.2.0 stalled during a cold install in the Cloud verification environment,
while the same package installed immediately with 1.2.23.

Linux native jobs use two workers; Windows native jobs remain sequential,
where concurrent installations were already measured as unhelpful. Test
workspaces are isolated per worker and the six matrix/check names are stable.
