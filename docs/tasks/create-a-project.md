# Create a project

Start a new project from a template in the catalog. WOMM asks the template's
questions, writes the files, and optionally prepares the environment.

## Build your command

Choose what you want to create: the command follows your answers. Only what
differs from the template defaults is written.

--8<-- "includes/command-generator.md"

## Terminal interface

Run `womm`, then open **Create** (key `2`). Choose the official Python or
JavaScript template, fill in its questions, and choose a new or empty
destination. Computed defaults are left to Copier; JavaScript tooling choices
follow the selected framework.

**Create** (`ctrl+r`) checks the destination, then shows the answers and
requested operations for confirmation. Escape cancels without writing.
The interface does not offer overwrite: if the destination becomes occupied
while confirmation is open, creation is refused.

With **then run setup** checked, successful rendering opens **Setup** and
prepares the environment, dependencies, Git and declared hooks, plus VS Code
when selected. The setup reuses the confirmed template answers and displays
its real steps and command journal. A failed render never starts setup; a
failed setup leaves the created project in place so you can retry in **Setup**.
The creation journal remains available in **Create**; `l` expands either view's
journal.

## Inline progress

The CLI displays destination validation, template resolution and Copier rendering
as steps, followed by a separate setup plan when `--setup` is requested. Command
output stays in the terminal, tagged with its step. With `--defaults`, a terminal
uses the live renderer; the Copier questionnaire uses plain progress to keep its
prompts usable. `--plain`, a pipe or CI selects plain output without colors or
cursor movement. During live progress, press `l` to show or hide recent command
output below the steps. The panel retains up to 1,000 recent lines and displays
a tail sized to the terminal; full output remains in scrollback. The shortcut
requires interactive stdin and is inactive during Copier questionnaires and in
plain output. Setup problems are reported as warnings and keep the rendered
project; creation failures exit with status 1.

## 🔧 Prerequisites

- WOMM installed — see [Get started](../get-started.md).
- A template identifier. `womm template list` shows the catalog;
  `official/python` and `official/javascript` ship with WOMM.
- For `--setup`: the runtime of the project (Python or Node.js) available on
  your machine. WOMM reports what is missing but installs nothing — see
  [Check what WOMM needs](check-dependencies.md).

## 📝 Steps

1. Pick a template and a destination:

    ```bash
    womm create official/python ./my-app
    ```

2. Answer the questions. Each template asks its own: project name, package
   name, minimum Python version, framework, license, and whether to include
   tests, coverage, CI and shared editor settings. The official templates also
   let you choose the linting, formatting and type-checking tools.

3. To also prepare the environment after rendering, add `--setup`:

    ```bash
    womm create official/python ./my-app --setup
    ```

    This creates the virtual environment, installs the dependencies and
    initializes git.

## ⚙️ Options

| Option             | Effect                                                          |
| :----------------- | :-------------------------------------------------------------- |
| `--data KEY=VALUE` | Pre-fill one answer, so it is not asked. Repeatable.            |
| `--defaults`       | Take the template defaults instead of prompting.                |
| `--force`          | Render into a destination that is not empty. Merges, see below. |
| `--pretend`        | Simulate: show what would be written, write nothing.            |
| `--plain`          | Print plain steps without colors or cursor movement.           |
| `--setup`          | Prepare the environment after rendering.                        |
| `-v, --verbose`    | Show the detailed output.                                       |

Pre-filling and taking the defaults combine well for a scripted creation:

```bash
womm create official/javascript ./web --defaults \
  --data project_name=web --data framework=react --data typescript=true
```

### Choose development tools

| Template | Answer | Choices |
| :------- | :----- | :------ |
| Python | `tooling` | `ruff` (recommended), `black-isort` |
| Python | `type_checker` | `ty` (recommended), `mypy`, `pyright` |
| JavaScript/TypeScript | `tooling` | `biome` (recommended for plain JS/TS and React), `eslint-prettier` |
| JavaScript/TypeScript | `with_knip` | `true` to check unused files, exports and dependencies; default `false` |
| Both | `with_coverage` | Include coverage when tests are enabled; default `true` for Python, `false` for JS/TS |

Vue uses ESLint + Prettier; the template refuses Biome for this profile.
The Python `black-isort` profile keeps Ruff for linting and delegates formatting
and import sorting to Black and isort. The generated configurations, CI, hooks,
editor recommendations and README all follow your choices.

```bash
womm create official/python ./my-app --defaults \
  --data project_name=my-app --data tooling=black-isort --data type_checker=mypy

womm create official/javascript ./web --defaults \
  --data project_name=web --data framework=react --data typescript=true \
  --data tooling=eslint-prettier --data with_knip=true --data with_coverage=true
```

!!! warning "`--force` merges, it does not overwrite everything"

    `--force` allows rendering into a non-empty directory. Files the template
    produces replace their counterparts; everything else is left in place. Run
    the same command with `--pretend` first if you are unsure what it touches.

## ✅ Result

The destination holds the rendered project. With `--setup`, the environment is
ready and git is initialized.

The official templates record the WOMM version, template identifier and version,
and original choices in `.womm-template.json`. This file describes how the
project was generated; it is not an inventory of the current environment or a
Copier update file. To change an answer, create again into another destination.

### Keep tools and configurations compatible

Tools whose configurations are generated allow patches within the same minor,
starting at the tested version. For example, Python's `ruff~=0.17.2` allows
`>=0.17.2,<0.18.0`, and JavaScript's `~2.6.8` allows `>=2.6.8,<2.7.0`.
Ruff's `required-version` enforces the same range. With coverage enabled,
Vitest and its coverage provider keep matching exact versions.

Biome uses the schema from its installed package. Yarn Plug'n'Play omits the
`$schema` reference because there is no `node_modules` path; Biome still
validates the configuration. Install the project's dependencies and run its
local tools rather than global copies. Commit the lockfile and use it in CI:
it records exact resolved versions, so frozen installs stay reproducible.

Patch updates require an explicit lockfile update. Before moving to another
minor, review the tool's release notes, update its dependency range and any
matching schema or version guard, adapt the configuration, update the lockfile,
then run the project's format, lint, type, test and build checks. The generated
README gives commands for the chosen tools and package manager. Pip projects
have no generated lockfile; their constraints alone do not lock dependencies.

Upgrading WOMM changes the templates used for future projects. It does not
migrate existing projects or update their configurations.

If the command stops on a non-empty destination or on a missing runtime, see
[Troubleshooting](../troubleshooting.md#the-destination-is-not-empty).

## ➡️ Next steps

- [Manage templates](manage-templates.md) — register your own template.
- [The template catalog](../concepts/template-catalog.md) — official and user
  templates, and where the catalog lives.
