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

`04-docs.yml` builds the site with MkDocs and uses Mike to store published
versions on `gh-pages`:

| `tag_action` | Result                                                                    |
| ------------ | ------------------------------------------------------------------------- |
| `create`     | Deploy the package version, move `latest`, and point the site root to it. |
| `skip`       | Update `dev` from the current `main` branch.                              |
| `preview`    | Build a versioned preview without pushing.                                |

The release cascade in `02-tag-sync.yml` runs documentation **after** package
publishing. A pull request only builds the site and receives no write access.
Manual runs of `04-docs.yml` default to `preview`. Deploying `create` or `skip`
manually requires selecting `main` and the corresponding action.

The current `v4.0.0` tag predates Mike. After merging this workflow, run
`04 · Docs` manually on `main` with `tag_action=create` and `version=4.0.0` to
publish the first `latest` version. Later releases update it automatically.

GitHub Pages must use **Deploy from a branch**, with `gh-pages` as the branch
and `/ (root)` as the folder.

## Local checks

```bash
uv sync --group dev --group test --group docs
uv run --no-sync poe docs-build
```

## Test execution policy (#45)

Pull requests retain the complete Ubuntu Python 3.13 suite and the fast
Linux/Windows Python 3.13/3.14 matrix. The existing Windows `slow` check
runs three native smoke cases: a generated Python Ruff/Ty project, a generated
JavaScript/TypeScript Biome project, and a real pip tooling update.

The complete Windows slow suite runs daily at 03:17 UTC, on manual runs by
default, and through `02-tag-sync.yml` with `full-windows: true`. Tagging and
publishing wait for this full validation on the same commit. A manual run can
set `full-windows: false` to reproduce PR validation. Nightly runs validate
only; they do not tag, publish, or deploy.

Native jobs explicitly install the additional package managers used by the
full suite and fail if required executables are missing. Every test cell
uploads a JUnit report and prints all test durations. Coverage remains gated
at 60%; the Windows native cell still runs without coverage. Existing test
check names are unchanged; `slow` describes the Windows cell's test category,
not whether the exhaustive or smoke selection ran.

Compare several PR runs against the original Windows slow baseline of
20m23s (run 47714560976). The initial target is under five minutes for PR CI;
it is a target to measure, not a guaranteed duration. Explicit E2E markers,
fast-suite refactoring, per-test timeouts, and download-cache tuning follow
in separate changes under #45.
