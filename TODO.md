# Backlog — WOMM

> State checked on **2026-12-07** on `main` (`a19c8a7`, release 5.8.0).
> Each item links to its GitHub issue, which holds the detailed scope.
> Finished items are removed.

---

## Priority 1 — make the test suite fast

- [ ] Rework and speed up the tests: the Windows `slow` CI job takes
  20–23 min and a full local run does not finish in 25 min, which is not
  sustainable on every merge or before a commit. Profile, fake the real
  installs, share expensive fixtures, keep a fast default run under 2 min
  and the end-to-end suite in CI only, add a per-test timeout
  ([#45](https://github.com/neuraaak/WOMM/issues/45)).

---

## Priority 2 — test the services that write to the machine

Coverage measured on 2026-11-25; the three files are unchanged since.

- [ ] `services/system/path_service.py` — **20 %**. Writes the user PATH:
  a defect here loses data. Top priority
  ([#43](https://github.com/neuraaak/WOMM/issues/43)).
- [ ] `services/context/registry_service.py` — **9 %**, and
  `services/context/validation_service.py` — **10 %**. Write to the Windows
  registry (context menu)
  ([#44](https://github.com/neuraaak/WOMM/issues/44)).

**Exit criterion:** each write (PATH, registry) has a test of what is
written, and a test of the failure path proving nothing is lost.

---

## Priority 3 — fixes that change a behaviour

- [ ] `ui/context/wizard.py` (lines 105 and 394, `FIXME`):
  `PathValidator.validate()` returns `None`, so the extension check on
  scripts and icons is never applied. Fixing it refuses files accepted
  today: **user decision first**, then a test
  ([#32](https://github.com/neuraaak/WOMM/issues/32)).
- [ ] Try `womm setup python -I` once and test it: the VS Code question
  added in 5.1.0 has no automated test
  ([#33](https://github.com/neuraaak/WOMM/issues/33)).

---

## Priority 4 — finish the ezplog 2.x migration

- [ ] Remove `WommPrinter.console` once ezplog exposes an equivalent public
  accessor. **Blocked upstream:** re-checked on ezplog 2.5.0 on 2026-12-07,
  there is still no public console accessor
  ([#34](https://github.com/neuraaak/WOMM/issues/34)).

**Exit criterion:** WOMM duplicates no public capability of ezplog 2.x and
reaches its private attributes only through this single, documented
temporary adapter.

---

## Priority 5 — texts and documentation

- [ ] Update the description in `pyproject.toml`: "Automatic installation"
  no longer describes WOMM's scope
  ([#35](https://github.com/neuraaak/WOMM/issues/35)).
- [ ] Migrate the documentation site from Material for MkDocs to Zensical
  before 2027-05-05
  ([#24](https://github.com/neuraaak/WOMM/issues/24)).

---

## Priority 6 — CI and dependencies

- [ ] Test Python 3.14 in the CI matrix
  ([#25](https://github.com/neuraaak/WOMM/issues/25)).
- [ ] Track InquirerPy, unmaintained since 2022
  ([#26](https://github.com/neuraaak/WOMM/issues/26)).
- [ ] Fix the JavaScript toolchain when a parent directory holds a
  `package.json` or `pnpm-workspace.yaml`
  ([#27](https://github.com/neuraaak/WOMM/issues/27)).

---

## Template tooling and updates — to frame later

- [ ] Validate the full profile matrix through `create --setup`: the 22
  profiles were only installed directly
  ([#36](https://github.com/neuraaak/WOMM/issues/36)).
- [ ] Extend the minor transitions of the migration registry release after
  release, with historical fixtures and native validation; frame the
  adoption of projects without provenance and monorepos/workspaces
  ([#37](https://github.com/neuraaak/WOMM/issues/37)).
- [ ] Study `copier update` for official templates: historical versions of
  the embedded templates, persisted answers, distribution
  ([#38](https://github.com/neuraaak/WOMM/issues/38)).
- [ ] Study an automatic restore of the environment after a failed install
  (files are restored, the environment may stay partly updated); add a text
  diff of the files to the preview
  ([#39](https://github.com/neuraaak/WOMM/issues/39)).
- [ ] Decide on a policy for supporting several minor versions of the same
  tool; patches within a minor are allowed, no universal compatibility is
  promised ([#40](https://github.com/neuraaak/WOMM/issues/40)).
- [ ] Frame a possible full lock of pip projects: tool constraints do not
  lock their transitive dependencies
  ([#41](https://github.com/neuraaak/WOMM/issues/41)).
- [ ] Study automated updates of the centralised versions: proposed change,
  run of the generated profiles, validation before release; never a silent
  update of user projects
  ([#42](https://github.com/neuraaak/WOMM/issues/42)).

---

## Accepted decisions — do not reopen without a reason

- `--setup` on a pip project that requires a newer Python than WOMM's: pip
  refuses the install with a clear message, shown as a warning. Not handled
  (2026-11-24); with uv, the case does not exist.
- `setup python --setup-git-hooks` runs the `pre-commit` of the project's
  `.venv`: same trust model as the venv's `pip`. Judged non-blocking.
- Distribution: `uv tool install` or pip only (decided 2026-10-29); no
  standalone installer.

---

## Recommended order

1. Speed up the test suite (#45) — every later step adds tests.
2. `path_service` tests (#43) — the only data-loss risk.
3. `context` registry tests (#44), then the decision on the wizard
   `FIXME` (#32).
4. Remove `WommPrinter.console` as soon as ezplog exposes a public
   accessor (#34).
