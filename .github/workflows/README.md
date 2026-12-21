# GitHub Actions workflows

The workflows validate WOMM, publish new versions to PyPI, and maintain the
versioned documentation on GitHub Pages.

| Workflow              | Role                                                                          |
| --------------------- | ----------------------------------------------------------------------------- |
| `00-install-deps.yml` | Prime the uv dependency cache.                                                |
| `01-ci.yml`           | Run the quality and test gates.                                               |
| `02-tag-sync.yml`     | Check the version, create a new tag if needed, then call publishing and docs. |
| `03-publish.yml`      | Build the package and publish a new version to PyPI.                          |
| `04-docs.yml`         | Validate docs on pull requests; deploy versioned docs after publishing.       |

## Documentation deployment

`04-docs.yml` builds the site with Zensical (using `mkdocs.yml`) and uses the
Zensical-compatible `squidfunk/mike` fork to store published versions on
`gh-pages`. Its commit is pinned in `pyproject.toml` and `uv.lock`; search and
section indexes are built into Zensical, without MkDocs plugins. Jobs syncing
this Git dependency allow builds so clean runners can build Mike from its pinned
source; native test jobs still use wheel-only installs for their test group.

Deployment modes:

| `tag_action` | Result                                                                    |
| ------------ | ------------------------------------------------------------------------- |
| `create`     | Deploy the package version, move `latest`, and point the site root to it. |
| `skip`       | Update `dev` from the current `main` branch.                              |
| `preview`    | Build a versioned preview without pushing.                                |

The release cascade in `02-tag-sync.yml` runs documentation **after** package
publishing. A pull request only builds the site and receives no write access.
Manual runs of `04-docs.yml` default to `preview`. Deploying `create` or `skip`
manually requires selecting `main` and the corresponding action.

GitHub Pages must use **Deploy from a branch**, with `gh-pages` as the branch
and `/ (root)` as the folder.

## Local checks

```bash
uv sync --group dev --group test --group docs
uv run --no-sync poe docs-build
```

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
