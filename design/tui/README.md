# WOMM interface in Textual + Rich — design

> **Status:** in progress for WOMM 6.0.0, not released. `womm` alone opens
> the interface (`src/womm/tui/`) in a terminal; the commands are unchanged.
> Setup and create run the real interfaces after confirmation. Create can
> hand the rendered project and its answers to setup.
>
> **Mockup:** https://claude.ai/artifact/42rWUJVMTZxohMqY72pGvN (the target
> layout, 120×36). **Captures:** `design/tui/screens/`, rendered from the
> running app by `design/tui/capture.py` with a fixed sample backend.

---

## 1. Why change

What the CLI is built on today (checked on `main`, release 5.11.0):

| Part | Today | Limit |
| --- | --- | --- |
| Output | Rich, printed through ezplog's `EzPrinter` (about 190 `info`/`error`/`success`/`warning` calls) | Output scrolls away; no way back to an earlier step's detail. |
| Progress | `ezwizard.spinner_with_status` (11 uses), one spinner at a time | Transient: once it ends, what ran is gone. ezplog's `DynamicLayeredProgress` would add layers, but it stays a transient live display. |
| Prompts | InquirerPy, one question after another | No going back to a previous answer; unmaintained since 2022 ([#26](https://github.com/neuraaak/WOMM/issues/26)). |
| Navigation | `womm <group> <command> --flags` | Every action starts from the help text. |

Textual is built on Rich: every Rich renderable WOMM already builds (tables,
panels, text) displays as is inside a Textual widget. The move is therefore
not a rewrite of the rendering, but an application shell around it.

## 2. What Textual + Rich brings

| Need | Textual answer | In the prototype |
| --- | --- | --- |
| See the whole plan of an operation, not just the current step | A widget that re-renders a Rich table | `StepList`: every step from the start, spinner on the running one, duration and outcome per step |
| Keep what ran | `RichLog`, scrollable | `OperationPanel`: progress bar + steps + command log, kept after the end |
| Answer all questions at once, go back freely | Form widgets (`Input`, `Select`, `Checkbox`) with validation | `TemplateForm`, generated from the template's `copier.yml` |
| Confirm before writing | `ModalScreen` | `ConfirmScreen` with the summary of the answers |
| Reach any command by name | Command palette (`ctrl+p`) | Every view registered as a palette command |
| Run checks without freezing | Thread workers | Doctor, dependencies and the overview load off the UI thread |
| Consistent look | Themes and TCSS | `womm` theme (the cyan of the CLI banner), one stylesheet |
| Test the UI | `App.run_test()` + `Pilot` | `tests/unit/tui/`, headless |

## 3. Architecture

```text
            ┌──────────┐         ┌──────────┐
            │   cli    │ ──────▶ │   tui    │   `womm` alone opens the tui
            │ (Typer)  │         │(Textual) │   (import-linter: cli > tui)
            └────┬─────┘         └────┬─────┘
                 │ commands           │ Backend (replaceable seam)
                 ▼                    ▼
            ┌──────────────────────────────┐
            │  interfaces → Result objects │   unchanged
            └──────────────┬───────────────┘
                           ▼
                       services ...
```

- `womm <command>` stays the scriptable CLI: CI, pipes, no TTY.
- `womm` alone opens the interface when stdin and stdout are a terminal and
  neither `CI` nor `WOMM_NO_TUI` is set; otherwise it prints the welcome
  screen as before. The interface works over the **same interfaces** and
  never imports `commands`.
- The views reach WOMM only through `Backend` (`src/womm/tui/backend.py`):
  the default calls the real interfaces, `sample_backend()` answers the same
  on every machine for tests and captures.
- Interfaces log through `logging`; the app keeps those records in memory
  instead of letting them reach the terminal (they would garble the screen).

## 4. Screens

| # | Screen | State |
| --- | --- | --- |
| 1 | Overview: logo, runtime and dependency cards, shortcuts | built, real data |
| 2 | Create: template, destination, form generated from `copier.yml` | real Copier render, guarded destination, optional setup |
| 3 | Create: confirmation with the answers | built |
| 4 | Setup: options and a live plan | built, real run after confirmation |
| 5 | Setup running: spinner, durations, command journal | real progress and output; filter by step, `l` expands |
| 6 | Setup finished: summary line, log kept | real results |
| 7 | Doctor: `womm doctor` as a table, `r` re-runs | built, real data |
| 8 | Dependencies: runtimes and package managers, versions on demand | built, real data |
| 9 | PATH: inventory, add/remove and backups | real data; confirmed before/after previews |
| 11 | Context menu: tree, register/unregister, quick setup and backups | real Windows interfaces; confirmed previews |
| 13–14 | Templates: catalog, history and confirmed operations | real list/show/add/remove/rollback/update diff/init |
| 16–17 | System info: detection and confirmed environment refresh | real detection, Windows process PATH refresh |
| 10 | Command palette | built |

### 1. Overview: logo, runtime and dependency cards, shortcuts

![Overview: logo, runtime and dependency cards, shortcuts](screens/01-home.svg)

### 2. Create: template, destination, form generated from `copier.yml`

![Create: template, destination, form generated from `copier.yml`](screens/02-create.svg)

### 3. Create: confirmation with the answers

![Create: confirmation with the answers](screens/03-create-confirm.svg)

### 4. Setup: options on the left, the plan on the right, updated live

![Setup: options on the left, the plan on the right, updated live](screens/04-setup.svg)

### 5. Setup running: spinner, durations, command log

![Setup running: spinner, durations, command log](screens/05-setup-running.svg)

### 6. Setup finished: summary line, log kept

![Setup finished: summary line, log kept](screens/06-setup-done.svg)

### 7. Doctor: `womm doctor` as a table, `r` re-runs

![Doctor: `womm doctor` as a table, `r` re-runs](screens/07-doctor.svg)

### 8. Dependencies: runtimes and package managers, versions on demand

![Dependencies: runtimes and package managers, versions on demand](screens/08-deps.svg)

### 9. PATH

![PATH](screens/09-path.svg)

### 11. Context menu

![Context menu](screens/11-context.svg)

### 12. PATH confirmation

![PATH confirmation](screens/12-path-confirm.svg)

### 10. Command palette

![Command palette](screens/10-command-palette.svg)

## 5. Interaction patterns

- **Layout.** Header with the version, sidebar of the command groups
  (Project, System), one view per entry, footer with the live key bindings.
  Below 100 columns the sidebar is collapsed; Menu or `ctrl+b` toggles it.
  Forms stack and remain scrollable, with fixed actions in review dialogs.
- **Keyboard first.** `tab` moves between sidebar and view, `ctrl+p` opens
  the palette. Outside text fields, `/` opens slash navigation shortcuts
  (`/doctor`, `/create`, `/setup`, `/template`, `/home`, `/deps`, `/path`,
  `/context`, `/system`); Enter opens the view and Escape cancels. `ctrl+r` runs the view's operation, `r` re-runs a check, `q`
  quits. The footer shows `Run` and `Re-run` only on views that have them.
- **Plan before run.** A view that writes shows its whole plan before
  anything happens; changing an option updates the plan. Real setup lists
  only the requested steps, as the CLI does; steps not reached after an
  error are marked skipped.
- **Status glyphs**, one meaning each, everywhere: `✔` done/ok, `▲` to
  review, `✘` failed/missing, `○` pending, `–` skipped, spinner = running.
- **Forms from the template.** `bool` → checkbox, `choices` → select,
  other → input; hidden (`when: false`) and `yaml` questions left to Copier;
  computed defaults (`{{ … }}`) shown as "computed from the other answers";
  `when: "{{ flag }}"` follows its checkbox. A new template question needs
  no UI change.
- **Destructive actions** (create, setup, PATH and registry writes) go
  through a modal confirmation that lists what will happen.

## 6. Replacing the layered progress: one progress protocol

Create uses `ProjectCreateInterface` and Copier through the backend, with
real destination validation, template resolution and render steps. Copier
keeps its destination guard, disabled tasks and non-interactive defaults.
The frozen confirmation carries the selected answers into an optional real
setup; a render failure releases the reserved setup view without starting it.
Setup uses `ProjectSetupInterface` through the backend. Its read-only `plan_setup`
preview shares the execution plan builder; confirmation freezes the path
and options, and controls stay disabled until the worker finishes.
The progress protocol serves both the CLI and the TUI:

`womm.shared.progress.ProgressSink` receives `plan`, `start`, `log` and
`finish`. A log line includes its step key and its source (`command`,
`stdout` or `stderr`). `step_output` scopes command capture to a single
interface step using a context variable: nested scopes restore the previous
sink, and another worker cannot write into this operation's journal.

`CommandRunnerService` streams the two pipes through reader threads, with
the callback delivered on the calling thread. It preserves the captured
stdout, stderr and exit code, and keeps timeout and retry handling. The
streaming path is used only while a step has a progress sink; existing
calls without a sink keep their normal execution path. Commands with
explicit input or pipe overrides use the existing capture path and deliver
output after completion. Output arrives as complete lines, subject to the
child tool's own buffering.

The TUI forwards each line to `OperationPanel` on its event loop. The
journal remains after completion, the selector filters by step, and `l`
expands or restores the log panel. Tool output is displayed literally;
markup and terminal control sequences are not interpreted.

The CLI renders the same progress with Rich Live and keeps tagged command
and output lines in the shell's scrollback. `--plain`, a pipe, a dumb
terminal or `CI` gives plain lines without colour. Textual's inline mode is
not used because it falls back to full screen on Windows. The final step
table and its summary remain in the scrollback.

## 7. Decisions (2026-12-20)

1. **Entry point.** `womm` alone opens the interface in the terminal. The
   browser interface came later, in 6.1.0: see
   [Browser interface](#browser-interface).
2. **Dependency.** Textual and textual-autocomplete are core dependencies;
   the CLI migration ships as **6.0.0**.
3. **InquirerPy** is replaced by native Textual forms, with completion from
   textual-autocomplete.
4. **Order of the views** as planned: PATH and context menu after the tests
   of their services.
5. **Compact layout** for a native 120×36 console: one status line, a narrow
   sidebar with keys 1-9, dense cards, the footer for key hints. Direct
   commands render inline in the shell (Rich Live, since Textual inline
   does not run on Windows), `--plain` for pipes and CI.

## 8. Suggested plan

1. **Done:** interface shell, compact layout, overview, doctor, deps,
   create form with path completion, setup plan and log. Both operations
   now run their real interfaces; captures use a fixed sample backend.
2. Progress protocol: **done for setup and create** (TUI, CLI inline +
   `--plain`), including chained setup. The direct create command retains its
   Copier questionnaire with plain progress while prompting. `womm doctor` and `womm deps check|status|list`
   print one marked line per finding and a footer
   (`womm.ui.system.compact_display`, shared with the TUI doctor view),
   plain words with `--plain`, in a pipe or in CI.
3. **Done for setup and create:** real execution, confirmation, progress,
   failure and warning results. Creation hands the confirmed answers to setup
   only after a successful render. Setup is reserved during creation, and
   another setup cannot run concurrently in that view. **Done:** command output tagged by step, a kept
   journal with filtering and expansion, and CLI inline/plain logs. During live
   CLI progress, `l` toggles a bounded recent-output panel; full output stays in
   scrollback. Pipes, CI, plain output and Copier questionnaires do not read keys. The
   activity panel for general application records remains.
4. **Done:** Templates catalog and version history, add/remove/rollback,
   update with a unified diff and per-file decisions, and skeleton/extraction
   init. Writes are confirmed and stale previews refused; the CLI has compact
   output, `--plain` and `template update --dry-run`.
5. **Done:** PATH inventory, add/remove and backups; Windows menu tree,
   registration for directory/background/files/drives and filtered file
   associations, unregister, quick setup and backup
   workflows, including cherry-pick. Writes require a confirmed preview and
   a safety backup; stale previews are refused. Direct commands print compact
   rows with `--plain`. Native Windows validation remains.
6. **Done:** replace WOMM questionnaires, selection menus and setup/context
   wizards with native Textual forms; remove InquirerPy and pfzy. Copier keeps
   its own direct-CLI template questionnaire (and its Questionary dependency).
   Interactive forms require a terminal; scripts use explicit options.
7. Bump to 6.0.0 and document the interface in the user docs.

### Extended context-menu scopes

![Context scopes and file filters](screens/15-context-scopes.svg)

### Templates

![Template catalog and history](screens/13-templates.svg)

![Template update confirmation and diff](screens/14-template-update.svg)

### System info

Key `9` adds System info while keeping keys `1`–`8` unchanged. The TUI and
`system detect|refresh-env --plain` share literal report rows. Windows refresh
is confirmed and applies only to WOMM and future child commands. Unix refresh
is a no-op; shell profiles are never sourced by this action.

![System detection](screens/16-system.svg)

![Environment refresh confirmation](screens/17-system-confirm.svg)

### Small terminals

The layout is tested at 96 × 26, 80 × 24, 60 × 18 and 120 × 24, including
resizing during a running operation, retained values and journal output,
review-dialog buttons and native CLI forms. Setup/Create plans scroll when
needed so their command journal remains within the viewport.

![Create at 80 × 24](screens/18-small-create.svg)

![Setup progress at 80 × 24](screens/19-small-setup.svg)

![Review at 80 × 24](screens/20-small-confirm.svg)

![Minimum-size hint](screens/21-too-small.svg)

![Template review at 60 × 18](screens/22-small-template.svg)

## 9. Current limits

- Setup and create **change the selected destination after confirmation**.
  Captures use a fixed sample backend and never change a project.
- Create offers the two official templates and refuses occupied destinations;
  overwrite remains an explicit CLI option.
- Setup keeps the existing service policy: some step failures become
  warnings and later steps may still run. The TUI marks failed steps and
  shows returned warnings; it does not change this policy.
- Command output is streamed line by line; child tools may buffer it.
  Closing the TUI does not cancel an in-flight setup.
- PATH restore on Unix updates only the current process, matching the
  existing interface; it does not restore shell rc files.
- Context registration covers every existing CLI scope, with category and
  extension filters. Inventory, safety backups and restoration include file
  associations; native Windows Terminal validation remains.
- JavaScript computed tooling choices and scoped package names are covered
  by real rendering tests. Full native Windows validation remains.
- The Copier validators are mirrored for `project_name` only.
- Layouts adapt below 100 × 30, down to 60 × 18. Smaller windows show a
  resize hint and cannot submit confirmations; ongoing work and form state
  are preserved. Native Windows Terminal validation remains.

## Large template previews

The confirmation keeps summary/optional decisions above a separate diff
viewer. The full diff is retained, with visible-row rendering and horizontal
scrolling for long lines. Tab focuses the viewer; arrows, Page Up/Down and
Home/End navigate it. Confirm and Cancel remain outside both scrolling areas.
Preview preparation runs in a worker and shows an activity indicator.
Fingerprinting skips `.git`, `.venv`, `node_modules` and `__pycache__` before
entering those directories, while retaining content/mode checks on source files.

## Selection popups

Compact Select controls keep their one-line closed layout. Open menus use an
opaque panel background, an accent border and horizontal spacing to separate
them from tables and trees underneath. The minimum popup width is 24 columns;
Textual constrains it inside the screen and scrolls longer lists.

![Framed PATH action menu](screens/23-select-popup.svg)

## Browser interface

Outcome of [#65](https://github.com/neuraaak/WOMM/issues/65): **kept, as an
optional and local-only `womm serve`**.

**Users.** People whose terminal is small or lacks mouse and colour support, or
who prefer a tab. It adds no feature over the terminal, which stays the default.

**Prototype.** `textual-serve` was run as is, in Chromium. Navigation, forms,
confirmations, resizing and the journal render as in the terminal. What did not
hold, and what WOMM does instead:

| Finding with `textual-serve` alone | `womm serve` |
| --- | --- |
| No access control: any website open in the browser can open the local websocket and drive WOMM | Loopback only, a token per start, and an origin check on the websocket |
| One application per connection, stopped when the tab closes: a reload interrupts a running setup | A single application, kept without a tab, redrawn in the next one |
| Two tabs can run the same operation twice | The latest tab takes over |
| Commands run by WOMM inherit the packet pipes as standard input and output | The pipes are moved to private descriptors |
| The page needs a click before it takes keys, and `Ctrl+V` does not paste | A short script added to the page |

No alternative was needed: a separate web interface would duplicate every view.

**Limits.** No remote access: it would need accounts, permissions and TLS, for a
tool that runs commands as its user. `Ctrl+W`, `Ctrl+T` and `Ctrl+N` stay with
the browser. Copying uses the clipboard API, which browsers allow on
`127.0.0.1`.

**Cost.** `textual-serve` and `aiohttp` (ten packages), in the `serve` extra
only. `womm/tui/web.py` subclasses two classes of `textual-serve`, including
the private `_make_app` and `_process_messages`, hence the `<1.2` bound: review
that file at each upgrade.

## Running it

```bash
uv sync
uv run womm                              # the interface, real data
uv run python design/tui/capture.py      # refresh the captures
```
