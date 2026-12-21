# Backlog — WOMM

> Long-term backlog tracks open GitHub issues; the temporary checklist below
> tracks the ongoing 6.0.0 work in PR #64.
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
- [x] **Interactive prompts:** WOMM setup/context wizards, template prompts
  and backup selections use native Textual forms. InquirerPy and pfzy are
  removed (resolves #26 when PR #64 merges). Copier retains its own template
  questionnaire for direct CLI creation and template initialization.
- [x] **Templates:** real catalog/details/history, add/remove/rollback, update
  with unified diff and per-file decisions, and skeleton/extraction init. TUI
  writes are confirmed and stale-checked; CLI output is compact with `--plain`
  and `template update --dry-run`.
- [x] **Context menu:** all existing CLI scopes are available in the TUI,
  including file modes, drives, categories and custom extensions. Inventories,
  safety backups, restore and cherry-pick preserve file-association scopes.
  Native Windows Terminal validation remains below.
- [x] **System:** System info (key 9) runs detection and confirmed Windows
  process PATH refresh. TUI and CLI share literal report rows with `--plain`.
  Unix refresh is an explicit no-op; the parent terminal is never refreshed.
- [x] **Small terminals:** responsive layouts down to 60 × 18, collapsed
  navigation, scrollable forms and fixed confirmation buttons. Smaller windows
  show a resize hint; answers, running tasks and journals survive resizing.
- [ ] **Windows Terminal:** manually validate mouse input, colors, glyphs,
  and real PATH / context-menu operations on Windows.
- [x] **Documentation migration:** Zensical replaces Material for MkDocs;
  the pinned Zensical-compatible Mike fork keeps versioned docs and aliases.
  Search, section indexes, changelog rendering and local deployment verified
  (resolves #24 when PR #64 merges).
- [x] **Release workflows:** align with ezplog: separately dispatched OIDC
  publication, tag/commit checks, attestations and docs after upload; isolate
  Mike in the deploy group and replace the dev snapshot with unreleased.
- [x] **Large template-update previews:** render only visible diff rows,
  prune excluded trees before fingerprint traversal, and show preview activity.
  Keep full diff content, decisions and stale-preview checks.
- [x] **Selection popup contrast:** compact dropdowns retain an opaque panel,
  accent border and spacing; keyboard selection works down to 60 × 18.
- [x] **TUI slash navigation:** `/` opens view shortcuts in the palette;
  text fields retain literal slashes and confirmations stay in control.
- [x] **Versioned documentation command:** `womm docs` opens the installed
  version's numbered documentation, with a printed URL when no browser opens.
- [x] **Release preparation:** bump package/runtime/lock versions to 6.0.0,
  record official tool versions and prepare release notes.
- [ ] **Release 6.0.0:** complete native Windows Terminal validation, review
  final documentation/captures, date the release notes and finalize PR #64.
  Publication remains pending these checks.
- [x] **Existing verbose-mode bug:** `-v` now enables DEBUG through the
  application-owned configuration lock, without the "Ezpl configuration is
  locked" warning. The lock is restored even when a level change fails.

---

## Long-term interface work

- [ ] Evaluate an optional browser interface after 6.0.0: prototype local
  `textual serve`, assess user value, host-machine operations, keyboard and
  clipboard support, disconnects and access requirements, then record a
  support decision. Deferred from PR #64; not a 6.0.0 release prerequisite
  ([#65](https://github.com/neuraaak/WOMM/issues/65)).
