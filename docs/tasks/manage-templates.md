# Manage templates

Inspect the template catalog, register a template of your own, or scaffold a new
one from scratch.

With `-I`, WOMM uses native Textual forms for names, paths, template/version
selection and approval. Escape or Ctrl+C cancels the pending action. Operations
already completed, such as a skeleton created before registration is offered,
are kept. Interactive forms require a terminal; scripts should use positional
arguments and options. Copier still handles its own skeleton-template questions
unless `--defaults` is supplied.

## Terminal interface

Run `womm`, then open **Templates** (key `4`). The catalog shows official and
user templates. Select a row to fill the identifier and inspect its source,
original directory and stored version history. **Show** also accepts a typed
identifier.

Choose **Add**, **Remove**, **Rollback**, **Update** or **Init**, fill the visible
fields, then choose **Preview** (`ctrl+r`). Escape cancels the preview. Inputs
remain frozen until the preview is cancelled or the operation finishes.
Official templates are read-only; a changed source, destination or catalog
requires a new preview before writing.

- **Add** copies a local template into WOMM's versioned store.
- **Remove** unregisters the entry and deletes WOMM's copies and kept versions;
  its original directory stays on disk.
- **Rollback** accepts a kept version (`vN`), or leaves the field empty to select
  the version before the current one. No versions are deleted.
- **Update** previews a unified text diff (or a binary-change summary). For
  extracted templates, select the optional new files, removals and conflicts
  whose project version you want to take. Unselected optional changes preserve
  the template; automatic project-only changes still apply. The checkbox
  controls whether to refresh the catalog copy afterward. **Source** changes
  the template origin; **Project** changes the extraction origin.
- **Init** creates a skeleton in a new or empty destination, optionally extracted
  from a git project supplied as Source. Exclusions are comma-separated.
  The form provides the name and description; it never overwrites an occupied
  destination or registers the skeleton automatically. Use Add afterward.

## Inline output

Every `template` subcommand accepts `--plain`; pipes and CI use plain output
automatically. Catalog entries, versions, extraction reports and update results
print compact literal rows. `template update TARGET --dry-run` prints its diff
without writing or asking update questions. Existing non-interactive update
behavior still applies automatic changes unless `--dry-run` is supplied.

## 🔧 Prerequisites

- WOMM installed — see [Get started](../get-started.md).
- To register a template: a local directory holding a `copier.yml` (or
  `copier.yaml`) file. Remote sources (a git URL) are not supported yet.
- To scaffold one: nothing more. `womm template init` writes the skeleton.
- To build one from a project: the project must be the root of a git
  repository. Only its tracked files are read.

## 📝 Steps

### List and inspect

```bash
womm template list
womm template show official/python
```

`list` shows every entry with its version and description, official ones first.
`show` prints one entry in detail. A short name works when it is unambiguous:
`womm template show python`.

### Register your own

```bash
womm template add mytpl ./templates/my-template
```

WOMM copies the directory into `~/.womm/templates/copies/` and renders from that
copy, so moving, renaming or archiving the original breaks nothing. Everything
is copied except `.git`: register a clean template directory, not one holding a
`.venv` or `node_modules`.

The identifier is a name, optionally prefixed by one namespace of your own:
`mytpl` or `neuraaak/mytpl`. WOMM files it under the `user/` origin, so these
are listed as `user/mytpl` and `user/neuraaak/mytpl`. `official` and `user` are
reserved and cannot be used as a namespace. Each part names a directory of the
copy: letters, digits, `.`, `_` and `-`, starting and ending with a letter or
digit.

Prefer to be guided? `womm template add -I` asks for the identifier and the
directory, shows the entry it read from `copier.yml`, and registers it only
once you confirm. `update -I` and `remove -I` let you pick the entry from a
list.

Edited your template since? `womm template update mytpl` copies it again from
the directory it was registered from; `show -v` names that directory.

To let `womm create --setup` prepare projects made from your template, declare
their language in `copier.yml`:

```yaml
_womm:
  setup:
    language: python  # or javascript
```

### Scaffold a new template

```bash
womm template init ./templates/my-template
```

WOMM renders a Copier template skeleton: a `copier.yml`, a `template/` directory
and the metadata the catalog needs. `--data KEY=VALUE`, `--defaults` and
`--force` behave as in [Create a project](create-a-project.md). With `-I`, WOMM
asks for the destination if you leave it out, then offers to register the
skeleton in the catalog.

### Build a template from an existing project

```bash
womm template init ./templates/webview --from ../flash-excel --exclude docs/
```

The template holds a copy of every file git tracks in the project, so its
configuration, CI and scripts come along. WOMM reads the project's name in
`pyproject.toml` (or `package.json`) and replaces it with questions:

| In the project | In the template | Asked                             |
| :------------- | :-------------- | :-------------------------------- |
| `Flash-Excel`  | `project_name`  | Yes                               |
| `flash-excel`  | `project_slug`  | No, derived from `project_name`   |
| `flash_excel`  | `package_name`  | Yes, defaults to the derived name |

What to expect:

- A name is replaced only where it stands alone: `flash-excel-ui` or
  `FlashExcelAPI` stay as they are. The same rule applies to file names, so
  `flash-excel.spec` is renamed. The report counts the lines that still
  mention the name; review them with `-v`.
- When two forms are the same text, as for a project named `foo`, the
  strictest variable available wins: `package_name` drives all of them, or
  `project_slug` when no Python package was found.
- Version, dependencies, authors, URLs, license and publishing settings stay
  as in the project, except where the name appears. Lockfiles are kept too:
  regenerate them before any `--frozen` install.
- Files where a name was replaced are rendered with LF line endings. The other
  files are copied byte for byte.
- `--exclude` takes a pattern on the path relative to the project; end it with
  `/` to leave out a whole folder. WOMM warns about a pattern that matched
  nothing.
- `.env` files (except `.env.example`), keys, certificates, credentials and
  `.tufup` files are always left out, even when tracked. This does not prove
  that no secret remains: read the template before sharing it.
- Symbolic links and git submodules are left out. WOMM refuses the extraction
  when the project has unmerged files, or when two paths differ only by the
  project's name and could render to the same file. Other clashes remain
  possible: a file named `new-app.txt` and a renamed `flash-excel.txt` collide
  if you answer `new-app`.

### Refresh an entry, move it, or drop it

```bash
womm template update mytpl                          # copy again from its origin
womm template update mytpl ./templates/my-template-v2  # copy from a new origin
womm template remove mytpl
```

If the origin has moved, `update` without a directory says so: pass the new
location. `remove` unregisters the entry and deletes WOMM's copy; your template
directory stays on disk. Only user entries can be updated or removed — the
official ones ship inside WOMM.

An entry registered before WOMM 5.5.0 still points at your directory and is
rendered from it directly: if it is a git repository, from its current commit
plus uncommitted changes. `womm template update` turns it into a copy.

WOMM keeps every copy it makes. Each `update` that changes something adds a
version (`v1`, `v2`…) and renders from the latest; `show -v` lists them and
marks the current one. An update that changes nothing adds no version.

```bash
womm template rollback mytpl           # render from the version before
womm template rollback mytpl v1        # render from v1 from now on
womm create user/mytpl@v1 ./my-app     # render v1 once, current unchanged
```

`rollback` deletes nothing: name a newer version to move forward again. The
next `update` renders from what it copies, and reuses a kept version when the
copy is identical to it.

### Update a template from its project

A template built with `--from` remembers its project, in a
`.womm-extract.json` file next to `copier.yml`. Keep that file: without it,
the template can no longer be updated from the project.

```bash
womm template update ./.womm-tpl -I        # a template directory
womm template update neuraaak/webview -I   # a registered template
```

WOMM extracts the project again and compares each file with the template:

| The file changed…        | WOMM                                   |
| :----------------------- | :------------------------------------- |
| in the project only      | updates the template                   |
| in the template only     | keeps your version                     |
| on both sides            | asks: keep yours or take the project's |
| is new in the project    | asks whether to add it                 |
| is gone from the project | asks whether to delete it              |

With `-I`, WOMM shows a summary, asks each question, then asks once more
before writing anything. Without `-I`, it only applies the changes made in the
project alone, and leaves the questions for a later `update -I`. A file you
deleted from the template is never brought back without asking.

When a file changed, WOMM raises the patch number of `_womm.version` in
`copier.yml`, leaving the rest of the file as you wrote it. Then it refreshes
the store copy of the registered template (`-I` asks first). A template
directory registered under several identifiers is only updated in place:
refresh each entry with `womm template update ID`.

The update refuses, and writes nothing, when:

- the template changed while you answered the questions;
- the project's name or package changed: create a new template in an empty
  folder and carry your questions over;
- `_subdirectory`, `_templates_suffix` or `_envops` were edited in
  `copier.yml`.

`--from PROJECT` updates from another copy of the project. A name that is
both a registered template and a folder means the template: write the folder
as `./name`.

## ✅ Result

`womm template list` reflects the change, and
`womm create user/mytpl ./my-app` renders your template like any official one.

If `add` refuses the source, it is missing a `copier.yml` — see
[Troubleshooting](../troubleshooting.md#womm-template-add-says-not-a-copier-template).

## ➡️ Next steps

- [Create a project](create-a-project.md) — render any catalog entry.
- [The template catalog](../concepts/template-catalog.md) — where the catalog
  lives and what official means.

In the TUI, update previews show activity while preparing. The summary and
optional file choices stay above a separate diff viewer. Tab into the diff
and use arrows, Page Up/Down or Home/End; long lines scroll horizontally.
The complete diff remains available, and Cancel/Confirm stay visible.
