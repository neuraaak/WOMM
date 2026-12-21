# Configure an existing project

Add a development environment and tooling to a project you already have, without
re-creating it from a template.

## 🔧 Prerequisites

- WOMM installed — see [Get started](../get-started.md).
- An existing project directory.
- The runtime of the project available: Python for a Python project, Node.js for
  a JavaScript one. See [Check what WOMM needs](check-dependencies.md).

## 📝 Steps

1. Let WOMM detect the project type. It shows the steps available for it and
   writes nothing:

    ```bash
    cd my-existing-project
    womm setup detect
    ```

2. Or name the language yourself:

    ```bash
    womm setup python
    womm setup javascript
    ```

3. Choose what to prepare. Every step is opt-in: run the command with the
   options for the steps you want, and nothing else happens.

    ```bash
    womm setup python --virtual-env --install-deps
    ```

    Run without options, WOMM detects and validates the project, writes
    nothing, and lists the options of the available steps.

4. To choose the steps in one native Textual form, use interactive mode:

    ```bash
    womm setup python --interactive
    ```

The form shows the project path and lets you revisit every checkbox before
choosing **Run setup**. Escape or Ctrl+C cancels before execution. After the
form closes, the selected steps run with the normal inline progress and journal.
Interactive mode requires a terminal on stdin and stdout; scripts should pass
explicit step flags.

## ⚙️ Options

| Option                 | Effect                                                  | Available on                     |     |     |
| :--------------------- | :------------------------------------------------------ | :------------------------------- | --- | --- |
| `-p, --path DIRECTORY` | Work on this directory instead of the current one.      | `detect`, `python`, `javascript` |     |     |
| `-I, --interactive`    | Choose setup steps in a Textual form.                   | `detect`, `python`, `javascript` |     |     |
| `-v, --verbose`        | Show the detailed output.                               | `detect`, `python`, `javascript` |     |     |
| `--install-deps`       | Install the project dependencies, dev ones included.    | `python`, `javascript`           |     |     |
| `--setup-git-hooks`    | Initialize git; on Python, install pre-commit hooks.    | `python`, `javascript`           |     |     |
| `--setup-vscode`       | Write the VS Code settings and recommended extensions.  | `python`, `javascript`           |     |     |
| `--virtual-env`        | Create the virtual environment.                         | `python`                         |     |     |
| `-t, --type TYPE`      | Force the project type: `javascript`, `react` or `vue`. | `javascript`                     |     |     |

## ✅ Result

The project has the environment and the tooling you asked for. WOMM reports each
step it ran and what it skipped.

A JavaScript project is installed with the package manager it declares: the
`packageManager` field of `package.json`, then its lockfile, and npm otherwise.
WOMM adds no linter, formatter or git hook of its own.

For a standalone project nested inside another JavaScript project, keep a local
`yarn.lock` (initially empty before the first Yarn install), or a local
`pnpm-workspace.yaml` with `packages: ["."]`, so the package manager does not use
the parent project. Official templates include the marker for the selected
manager. Existing projects that intentionally belong to a workspace should keep
their workspace configuration.

A Python project with a `uv.lock` or a `[tool.uv]` table in its `pyproject.toml`
is set up with uv: `uv sync --group dev`, or `uv venv` with `--virtual-env`
alone. uv picks the Python version the project asks for and writes `uv.lock`;
it must be on your `PATH`. Any other Python project gets a virtual environment
and an editable `pip install`.

On a Python project, `--setup-git-hooks` also runs `pre-commit install` when the
project has a `.pre-commit-config.yaml`, with the `pre-commit` of its virtual
environment: combine it with `--install-deps` so that `pre-commit` is there.

If detection picks the wrong language, name it explicitly with `womm setup
python` or `womm setup javascript` — see
[Troubleshooting](../troubleshooting.md#womm-setup-detect-picks-the-wrong-language).

## Update an official project's tooling

For a project generated from an official template with a `.womm-template.json`
file, upgrade WOMM, then preview the tools and configurations it can update:

```bash
womm setup --update --path ./my-project --dry-run
womm setup --update --path ./my-project
```

WOMM reads the project's installed or locked versions, resolves the target
versions in a temporary copy, applies its migration registry and validates the
configuration with the target tools. The preview may download dependencies and
use package-manager caches; it leaves the original project and environment
unchanged. Both preview and confirmation show a unified text diff for each
changed file, including lockfiles and update history. Applying asks for
confirmation after displaying the diffs. Diffs include local configuration
values; review terminal output before sharing it.

Only development tools still declared in the project are managed. Removed tools
are not added back. Application code, generation choices and the original
`.womm-template.json` are preserved. Tool constraints follow the current WOMM
template; the native lockfile records the resolved versions. Python supports uv
and project-local pip environments; JavaScript supports npm, pnpm, modern Yarn
and Bun. Yarn Classic requires manual review.
Workspaces, conditional Python tooling requirements and URL requirements need
manual review.

### Projects WOMM does not update

`setup --update` refuses two kinds of project, and changes nothing in them:

- **No `.womm-template.json`.** A project created before WOMM recorded its
  provenance, or written by hand, is not adopted, even with confirmation.
  The template choices (type checker, formatter, layout, framework) decide
  which files and keys WOMM manages, and they cannot be read back reliably
  from the files: a wrong guess would rewrite configuration you own. To bring
  such a project to the current tooling, create a reference project with
  `womm create` and the same choices, then port the tool versions and
  configuration you want, and run your checks.
- **Workspace roots.** A `package.json` with `workspaces`, a
  `pnpm-workspace.yaml` listing other packages, or a `[tool.uv.workspace]`
  table share one lockfile and environment between several packages, while
  WOMM validates a single generated project. Update the members' tools with
  your package manager. The `pnpm-workspace.yaml` that setup writes to
  isolate a standalone project (`packages: ["."]`) is not a workspace.

### Supported tool versions

Each WOMM release maintains **one target minor version per managed tool** in
its official templates. For example, a target of Ruff `0.17.x` accepts supported
patch updates within `0.17`, not arbitrary `0.16.x` or `0.18.x` configurations.
Coupled tools can require exact matching versions, as declared by the template.

WOMM does not maintain parallel configuration variants for several minors of
the same tool. Testing and migration rules target the versions shipped with the
installed WOMM release. This keeps generated configurations and their validation
matrix aligned.

Existing projects keep their own constraints until you explicitly request an
update. An older minor can move to the current target only through a reviewed
registry transition; `--allow-destructive-actions` does not bypass a missing
transition. Keep an older version under your own validation if you cannot yet
migrate it, or review the configuration manually. This policy concerns WOMM's
automatic tooling updates; it does not prevent running your existing project.

By default, reviewed scalar key moves preserve their value. Moving a list or
table, removing a key or changing a configuration value requires explicit consent:

```bash
womm setup --update --dry-run --allow-destructive-actions
womm setup --update --allow-destructive-actions
```

The flag permits only known migrations. Conflicting destination values and
unregistered version transitions still block the entire update. Same-minor
patch updates are supported; crossing a minor boundary needs a reviewed registry
entry. The initial registry includes Ruff's legacy lint settings and Biome's
native v1-to-v2 migrator for the shipped target range. This is not a universal
configuration migrator. Run your project's lint, tests and build after updating.

Before applying, WOMM stores the previous files in
`.womm-backups/update/<id>/`. Add `.womm-backups/` and `.womm-update.lock` to
your project's `.gitignore`; backups can contain your local configuration.
`.womm-update.json` records successful updates separately from generation
provenance. If installation fails, WOMM restores the files and retains the
backup. The environment may be partially updated. WOMM does not attempt another
installation automatically: that may fail for the same reason or run project
scripts again. Fix the installation error, then run the command shown in the
error message from the project directory, using the restored files. With a
restored lockfile, WOMM recommends:

| Manager | Recovery command |
| :------ | :--------------- |
| uv | `uv sync --locked --group dev` |
| pip | `.venv/bin/python -m pip install --group dev` (Windows: `.venv/Scripts/python.exe -m pip install --group dev`) |
| npm | `npm ci` |
| pnpm | `pnpm install --frozen-lockfile` |
| Yarn | `yarn install --immutable` |
| Bun | `bun install --frozen-lockfile` |

If no lockfile existed before the update, WOMM removes the newly generated one
when restoring the project and recommends a resolving install instead:
`uv sync --group dev`, `npm install`, `pnpm install --no-frozen-lockfile`,
`yarn install --no-immutable` or `bun install`. Versions may differ from the
previous installation in this case.

These commands synchronize dependencies; they do not reverse arbitrary install
script side effects. If restoration of a file fails, restore the listed files
from the reported backup directory before reinstalling. Pip has no persistent
full dependency lock and cannot guarantee the previous dependency tree.

### Reproducibility with pip and uv

WOMM keeps pip projects lightweight: it does **not** generate a complete lock
with `pip-compile` or `pip lock`, and does not add either workflow to setup.
The supported pip path installs from the project's declarations and development
dependency group. Tool version bounds constrain direct tools; they do not pin
all transitive dependencies. Even an exact tool version can resolve a different
dependency tree on another day or machine.

This also limits recovery after a failed `setup --update`: restoring the pip
manifest and reinstalling its development group cannot guarantee the exact
previous environment. The temporary constraints used during an update are not
a persistent, complete lockfile for future installations.

For a project that needs repeatable dependency versions, choose the official
Python template's `use_uv: true` option, commit the generated `uv.lock`, and use
`uv sync --locked --group dev` in CI. A full uv lock records resolved transitive
dependencies as well as direct tools. WOMM uses uv when it finds `uv.lock` or a
`[tool.uv]` table; adding a pip lockfile does not switch the pip setup path.

Existing pip projects remain supported. You can maintain a separate locking
workflow yourself, but WOMM does not automatically regenerate or enforce that
lock during `setup` or `setup --update`. Installing an extra locking tool and
maintaining another resolver/lock format would broaden the setup and recovery
matrix; uv is the supported route for a complete lock.

## ➡️ Next steps

- [Check what WOMM needs](check-dependencies.md) — when a step fails for a
  missing runtime.
