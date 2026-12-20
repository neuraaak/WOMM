# WOMM interface in Textual + Rich — design

> **Status:** prototype, not released. The code lives in `src/womm/tui/`,
> behind the optional `tui` extra and a separate `womm-tui` entry point. The
> Typer CLI is unchanged.
>
> **Captures:** `design/tui/screens/`, rendered from the running prototype
> by `design/tui/capture.py` with a fixed sample backend.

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
            │   cli    │         │   tui    │   two entry points, siblings
            │ (Typer)  │         │(Textual) │   (import-linter: "cli | tui")
            └────┬─────┘         └────┬─────┘
                 │ commands           │ Backend (replaceable seam)
                 ▼                    ▼
            ┌──────────────────────────────┐
            │  interfaces → Result objects │   unchanged
            └──────────────┬───────────────┘
                           ▼
                       services ...
```

- `womm` stays the scriptable CLI: CI, pipes, no TTY. Nothing changes there.
- `womm-tui` is a second entry point over the **same interfaces**. It never
  imports `cli` or `commands`.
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
| 4 | Setup: options on the left, the plan on the right, updated live | built, run simulated |
| 5 | Setup running: spinner, durations, command log | simulated |
| 6 | Setup finished: summary line, log kept | simulated |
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
  anything happens; changing an option updates the plan (a skipped step
  reads `– not requested`).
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

The prototype simulates setup and create (`src/womm/tui/demo.py`). Wiring
the real operations needs one change in the interfaces, and it serves the
CLI as much as the TUI:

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

## 7. Decisions for you

1. **Entry point.** Keep `womm-tui`, or make `womm` alone open the interface
   when it runs in a terminal (and keep today's banner otherwise)?
2. **Dependency.** Textual as an optional extra (prototype choice: no cost
   for CLI-only users) or a core dependency once the interface ships?
   Measured here: importing the app takes about 0.3 s against 0.15 s for
   `womm -h`.
3. **InquirerPy.** Replace the `-I` prompts of the CLI by the Textual forms
   (closes the dependency on an unmaintained library), or keep both?
4. **Order of the next views.** PATH and context menu write to the machine
   and carry the data-loss risk (#43, #44): build them after their service
   tests, with a before/after diff and the modal confirmation.

## 8. Suggested plan

1. **Now:** prototype (this branch). Collect feedback on the captures.
2. Progress protocol in `SetupInterface` and the create flow; the CLI moves
   to the shared `StepList` renderable.
3. Real setup and create in the TUI; activity panel showing the kept log
   records.
4. Templates view with the `setup --update` diff preview.
5. PATH and context-menu views (Windows), after #43 and #44.
6. Decide the entry point and the dependency, then document the interface
   in the user docs.

## 9. Limits of the prototype

- Setup and create are **simulated**: no project is touched.
- The JavaScript template form is generated but not reviewed screen by
  screen.
- The Copier validators are mirrored for `project_name` only.
- Terminal sizes below 100 × 30 are not laid out yet.

## Running it

```bash
uv sync --extra tui
uv run womm-tui                              # the interface, real data
uv run --extra tui python design/tui/capture.py   # refresh the captures
```
