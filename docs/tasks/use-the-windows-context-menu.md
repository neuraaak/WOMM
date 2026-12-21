# Use the Windows context menu

Add your own entries to the Windows right-click menu, list what is registered,
and restore a previous state from a backup.

!!! warning "Windows only"

    `womm context` reads and writes the Windows registry. On macOS and Linux the
    command group exists but has nothing to act on.

## 🔧 Prerequisites

- WOMM installed on Windows — see [Get started](../get-started.md).
- The script or executable you want to launch from the menu.

## Terminal interface

Run `womm`, then open **Context menu** (key `8`). The inventory is a tree
of directory, background, file, drive and file-association entries. The
registration form accepts a script, label and icon, with checkboxes for
directory, background, single file, multiple files and drives. Single-file
and multiple-file modes are mutually exclusive. Uncheck the default directory
and background scopes when you only want a file or drive entry.

With a file mode selected, optionally choose categories (image, text, archive,
document, media, code) and comma-separated custom extensions. These filters
restrict the file entries to their combined extensions; other selected scopes
remain active. The preview shows each physical scope and its command before
confirmation. In CLI commands, file filters without a scope flag imply the
single-file scope.

The action selector also offers unregister, quick setup, backup creation,
listing, inspection, restore and cherry-pick. For cherry-pick, select the
available backup entries before previewing. Entries are identified by their
scope and key; cherry-pick preserves the original scope and stored command. Before a registry write, WOMM
shows the requested result, asks for confirmation, and creates a safety
backup. A failed backup prevents the registry write. Escape cancels.
Changes to the inventory or selected backup invalidate an open preview.

On other operating systems the view shows a Windows-only notice and disables
its actions. Direct commands use compact shell output; every subcommand
accepts `--plain`, and pipes or CI use plain text automatically.

## 📝 Steps

### Register the usual WOMM entries

```bash
womm context quick-setup
```

### Register your own entry

```bash
womm context register --target "C:\tools\build.ps1" --label "Build project" --background
```

Choose where the entry appears with the scope options:

| Option         | Where the entry appears                             |
| :------------- | :-------------------------------------------------- |
| `--background` | Right-click on the empty space inside a folder      |
| `--root`       | Right-click on a drive                              |
| `--file`       | Right-click on a single selected file               |
| `-F, --files`  | Right-click on a multiple file selection            |
| `--file-types` | Only for a family of types, such as `image`, `text` |
| `--extension`  | Only for given extensions, such as `.py`, `.js`     |

`--icon` takes a path or `auto` (the default) to pick the icon from the target.
`-I, --interactive` opens a native Textual form with the target, label, icon
and scope choices. Script and icon paths offer completion. Confirm the form
to use its options; Escape or Ctrl+C cancels the pending registration.
Interactive mode requires a terminal; scripts should use explicit flags.
The wizard accepts
existing script files ending in `.py`, `.ps1`, `.bat`, `.cmd`, `.exe` or `.msi`,
and icon files ending in `.ico`, `.exe`, `.dll`, `.png`, `.jpg`, `.jpeg` or `.bmp`.
Extensions are case-insensitive; directories and unsupported files are refused.
Leave a custom icon path empty to use automatic detection.

### See what is registered

```bash
womm context list
```

### Remove an entry

```bash
womm context unregister --remove "Build project"
```

`--remove` is required and takes the key name as stored in the registry, which
`womm context list` prints.

### Back up and restore

```bash
womm context backup create
womm context backup list
womm context backup show context_menu_backup_20261029_120000.json
womm context backup restore context_menu_backup_20261029_120000.json
```

To bring back only part of a backup, pick the entries you want:

```bash
womm context backup cherry-pick
```

## ✅ Result

The entry appears in the right-click menu for the scope you chose, and
`womm context list` counts it. A backup taken before a change can restore the
previous state, in full or entry by entry.

If the entry does not show up, see
[Troubleshooting](../troubleshooting.md#a-context-menu-entry-does-not-appear).

## ➡️ Next steps

- [Your WOMM data](../concepts/your-womm-data.md) — where registry backups are
  kept.
