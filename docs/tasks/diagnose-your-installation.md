# Diagnose your installation

Check what WOMM resolves on your machine — version, executable, data directory —
and refresh your environment after a change.

## 🔧 Prerequisites

- WOMM installed — see [Get started](../get-started.md).

## Terminal interface

Run `womm`, then open **System info** (key `9`). Detection lists machine,
Python, shell, package-manager and development-environment information, plus
recommendations. `r` reruns detection without changing the environment.

On Windows, **Refresh env** (`ctrl+r`) asks for confirmation before reloading
PATH from the machine and user registry values into WOMM's process. Escape
cancels without refreshing. Later operations launched from this running TUI
inherit that PATH; the parent terminal and registry values are unchanged.
The report distinguishes a successful refresh from an unverified `womm`
command. On Unix, the refresh button is disabled with shell-specific guidance.

## 📝 Steps

1. Ask WOMM about itself:

    ```bash
    womm doctor
    ```

    The report lists the version, the `womm` command your shell resolves, the
    data directory and whether it is writable, and the number of registered
    context menu entries. Add `-v` to also see the resolved executable path.
    The command changes nothing.

2. Ask WOMM about your machine:

    ```bash
    womm system detect
    ```

3. On Windows, check registry-based PATH refresh and WOMM accessibility in
   the command process:

    ```bash
    womm system refresh-env
    ```

Both System commands accept `--plain`; pipes and CI use plain rows
automatically. The detection and refresh reports share their rows with the TUI.

`refresh-env` changes only its own process and child commands. A standalone CLI
invocation exits afterward; it cannot update the terminal that launched it.
Open a new terminal to pick up persistent PATH changes for future CLI commands.
On Unix, the command reports a no-op and does not source shell profiles. Reload
configuration in your shell itself when needed.

## ✅ Result

You know which installation of WOMM is answering, where its data lives, and
which tools it can see. Detection changes nothing; a confirmed Windows refresh
updates only the running WOMM process PATH.

If `womm doctor` reports a data directory that is not writable, or no `womm` on
your PATH, see [Troubleshooting](../troubleshooting.md).

## ➡️ Next steps

- [Check what WOMM needs](check-dependencies.md) — the runtimes behind the
  commands.
- [Your WOMM data](../concepts/your-womm-data.md) — what lives in the data
  directory.
