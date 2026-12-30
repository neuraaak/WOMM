# Get started with WOMM

By the end of this page you will have WOMM installed and a Python project
created from a template, with its virtual environment, its dependencies and a
git repository already in place.

## 🔧 Prerequisites

- Windows, macOS or Linux.
- [uv](https://docs.astral.sh/uv/). If you do not have it:

    ```bash
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"   # Windows
    curl -LsSf https://astral.sh/uv/install.sh | sh                                      # macOS, Linux
    ```

!!! note "Python is not a prerequisite"

    `uv tool install` downloads the Python version WOMM needs. You do not have
    to install Python yourself.

## 📝 Steps

1. Install WOMM as an isolated tool:

    ```bash
    uv tool install womm-cli
    ```

    The command is named `womm`. The package is named `womm-cli` because the
    name `womm` was already taken on PyPI.

2. If your shell answers `womm: command not found`, add the tool directory to
   your PATH, then open a new terminal:

    ```bash
    uv tool update-shell
    ```

3. Check what WOMM sees:

    ```bash
    womm doctor
    ```

    The report shows the version, the executable your shell resolves, and the
    data directory WOMM will use.

4. Create your first project:

    ```bash
    womm create official/python ./hello-womm --setup
    ```

    WOMM asks for the project name, the package name, the Python version and
    the options of the template. `--setup` prepares the environment once the
    files are written: virtual environment, dependencies, git repository.

## Terminal interface and window size

Run `womm` without arguments to open the TUI. Keys `1`–`9` open its views;
`ctrl+p` opens the command palette. Outside a text field, press `/`, type
`doctor` or `create`, then Enter to open that view. Available shortcuts are
`/home`, `/create`, `/setup`, `/template`, `/doctor`, `/deps`, `/path`,
`/context` and `/system`. They navigate without running an operation; Escape
closes the palette. Slashes in text fields remain ordinary input.

The recommended size is **120 × 36**,
with layouts supported down to **60 × 18**.

Below 100 columns the sidebar collapses automatically: use **Menu** or `ctrl+b`
to toggle it. Forms and action bars stack vertically, and Create puts its
progress below the form. `Tab` moves to fields and scrolls them into view;
scroll the view to reach the remaining fields, results or journal. `l` expands
the Create/Setup journal. Confirm and Cancel stay outside the scrolling content
of review dialogs and native CLI forms.

Below 60 columns or 18 rows, the TUI shows a resize hint and blocks new
confirmations. Existing tasks keep running and inputs, selections and logs
are retained when the window grows again. Escape still cancels an open dialog.
Explicit inline commands and `--plain` remain available in smaller shells, and
`womm serve` opens the same interface
[in a browser](tasks/use-the-interface-in-a-browser.md).

## ✅ Result

`./hello-womm` holds a complete Python project: `pyproject.toml` with ruff and
ty configured, a test suite, a GitHub Actions workflow, and a `.venv` ready to
use. Running `womm doctor` again shows the same installation, unchanged — WOMM
keeps its own data in `~/.womm` and never writes into your projects after
creation.

## ➡️ Next steps

- [Create a project](tasks/create-a-project.md) — every option of
  `womm create`, including simulating a render.
- [Configure an existing project](tasks/configure-an-existing-project.md) — for
  a project you did not create with WOMM.
- [The template catalog](concepts/template-catalog.md) — what templates are
  available and how to add your own.
- [Troubleshooting](troubleshooting.md) — if any step above did not behave as
  described.
