# Backlog — WOMM

> Open GitHub issues checked against `main` (`28b0fd6`, release 5.11.0).
> Each item links to its GitHub issue, which holds the detailed scope.
> Finished items are removed.

---

## Temporary session checklist — PR #64

> Temporary tracking for this session while
> [PR #64](https://github.com/neuraaak/WOMM/pull/64) is in progress.
> Based on the original TUI / inline roadmap. Remove this section when the
> PR is finalized; move any deferred work to GitHub issues first.

- [x] **Create inline:** CLI creation and chained setup use the shared step
  progress renderer, with command logs, compact results and `--plain`.
  Copier questionnaires retain plain progress while prompting.
- [x] **Inline journal:** `l` toggles recent command output during live CLI
  progress; full output stays in scrollback. Plain output, pipes, CI and Copier
  questionnaires do not read keys. Native Windows Terminal validation remains.
- [ ] **Interactive prompts:** migrate the remaining CLI questionnaires to
  native Textual forms, then remove InquirerPy (related to #26 below).
- [ ] **Templates:** implement list, show, add, remove, rollback, update with
  a diff preview, and init in the new TUI / inline flow.
- [ ] **Context menu:** expose the remaining CLI registration scopes in the
  TUI form; directory/background actions and backup workflows are connected.
- [ ] **System:** add the TUI view for detect and refresh-env, and harmonize
  their inline output.
- [ ] **Small terminals:** adapt layouts below 100 × 30.
- [ ] **Windows Terminal:** manually validate mouse input, colors, glyphs,
  and real PATH / context-menu operations on Windows.
- [ ] **Browser mode:** decide whether to support `textual serve` or another
  approach, then implement it if retained.
- [ ] **Release 6.0.0:** bump the version, write release notes, finish user
  documentation and captures, and finalize PR #64.
- [ ] **Existing verbose-mode bug:** reproduce and fix the `-v` warning
  "Ezpl configuration is locked".

---

## Documentation

- [ ] Migrate the documentation site from Material for MkDocs to Zensical
  before **2027-05-05**. Check compatibility with search, section-index,
  mike, pymdown-extensions and the git-cliff changelog; adapt the site
  configuration, docs dependencies, workflow and Poe tasks. Until then,
  keep `mkdocs>=1.6.1,<2`
  ([#24](https://github.com/neuraaak/WOMM/issues/24)).

## Dependencies

- [ ] Track InquirerPy, unmaintained since 2022. Watch for breakage on new
  Python and prompt_toolkit releases, and evaluate a maintained replacement
  for the interactive prompts
  ([#26](https://github.com/neuraaak/WOMM/issues/26)).
