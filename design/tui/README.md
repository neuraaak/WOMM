# WOMM interface in Textual + Rich — design

> **Status:** in progress for WOMM 6.0.0, not released. `womm` alone opens
> the interface (`src/womm/tui/`) in a terminal; the commands are unchanged.
> Setup runs the real interfaces after confirmation; create is still simulated.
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
| 2 | Create: template, destination, form generated from `copier.yml` | form built, creation simulated |
| 3 | Create: confirmation with the answers | built |
| 4 | Setup: options and a live plan | built, real run after confirmation |
| 5 | Setup running: spinner, durations, retained errors and warnings | real progress; command output not wired yet |
| 6 | Setup finished: summary line, log kept | real results |
| 7 | Doctor: `womm doctor` as a table, `r` re-runs | built, real data |
| 8 | Dependencies: runtimes and package managers, versions on demand | built, real data |
| 9 | PATH, Context menu, Templates | placeholders describing the planned view |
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

### 9. PATH, Context menu, Templates

![PATH, Context menu, Templates](screens/09-planned-path.svg)

### 10. Command palette

![Command palette](screens/10-command-palette.svg)

## 5. Interaction patterns

- **Layout.** Header with the version, sidebar of the command groups
  (Project, System), one view per entry, footer with the live key bindings.
  `ctrl+b` hides the sidebar on narrow terminals.
- **Keyboard first.** `tab` moves between sidebar and view, `ctrl+p` opens
  the palette, `ctrl+r` runs the view's operation, `r` re-runs a check, `q`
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

Create is still simulated (`src/womm/tui/demo.py`). Setup uses the real
`ProjectSetupInterface` through the backend. Its read-only `plan_setup`
preview shares the execution plan builder; confirmation freezes the path
and options, and controls stay disabled until the worker finishes.
The progress protocol serves both the CLI and the TUI:

1. The interfaces accept an optional `progress` callback and emit three
   events: `StepPlanned(key, label)`, `StepLog(key, line)`,
   `StepFinished(key, outcome, detail)`.
2. The TUI forwards them to `OperationPanel` with `call_from_thread`
   (already the shape of `OperationPanel.run`).
3. The CLI renders the same events with a Rich `Live` of the same
   `StepList` table, and plain lines when there is no TTY. This replaces
   both `spinner_with_status` and ezplog's layered progress.

ezplog keeps the file logging; the console rendering moves to the shared
Rich renderables.

**State.** `womm.shared.progress.ProgressSink` has `plan`, `start` and
`finish(key, outcome, detail)` with outcomes `ok`, `warning`, `failed`,
`skipped`. `ProjectSetupInterface.setup_project(progress=...)` reports every
step. The rows are `womm.ui.common.steps.StepBoard`, a plain Rich
renderable that both the TUI `StepList` widget and the CLI draw.
`womm setup python|javascript` draws it inline with Rich Live
(`womm.ui.common.inline_progress`), the final rows stay in the scrollback,
then one summary line. `--plain`, a pipe, a dumb terminal or `CI` give
numbered plain lines, no colour. Textual's own inline mode is not used: it
does not run on Windows (`App.run(inline=True)` falls back to full screen
there). `StepLog` (command output under a step) is not emitted yet.

## 7. Decisions (2026-12-20)

1. **Entry point.** `womm` alone opens the interface in the terminal. A
   browser mode (`textual serve` or another way) is to be decided.
2. **Dependency.** Textual and textual-autocomplete are core dependencies;
   the CLI migration ships as **6.0.0**.
3. **InquirerPy** is replaced by native Textual forms, with completion from
   textual-autocomplete.
4. **Order of the views** as planned: PATH and context menu after the tests
   of their services.
5. **Compact layout** for a native 120×36 console: one status line, a narrow
   sidebar with keys 1-8, dense cards, the footer for key hints. Direct
   commands render inline in the shell (Rich Live, since Textual inline
   does not run on Windows), `--plain` for pipes and CI.

## 8. Suggested plan

1. **Done:** interface shell, compact layout, overview, doctor, deps,
   create form with path completion, setup plan and log (simulated runs).
2. Progress protocol: **done for setup** (CLI inline + `--plain`); create
   flow still to move. `womm doctor` and `womm deps check|status|list`
   print one marked line per finding and a footer
   (`womm.ui.system.compact_display`, shared with the TUI doctor view),
   plain words with `--plain`, in a pipe or in CI.
3. **Done for setup:** real execution, confirmation, progress, failure and
   warning results. Create still needs real execution; its automatic setup
   is disabled until then. Command output and the activity panel remain.
4. Templates view with the `setup --update` diff preview.
5. PATH and context-menu views (Windows), after #43 and #44.
6. Inline rendering of the other direct commands; drop InquirerPy.
7. Bump to 6.0.0 and document the interface in the user docs.

## 9. Current limits

- Setup **changes the selected project after confirmation**. Create remains
  simulated and cannot trigger a real setup. Captures use a fixed sample
  backend and never change a project.
- Setup keeps the existing service policy: some step failures become
  warnings and later steps may still run. The TUI marks failed steps and
  shows returned warnings; it does not change this policy.
- The journal shows returned errors and warnings; command output is not
  streamed yet. Closing the TUI does not cancel an in-flight setup.
- The JavaScript template form is generated but not reviewed screen by
  screen.
- The Copier validators are mirrored for `project_name` only.
- Terminal sizes below 100 × 30 are not laid out yet.

## Running it

```bash
uv sync
uv run womm                              # the interface, real data
uv run python design/tui/capture.py      # refresh the captures
```
