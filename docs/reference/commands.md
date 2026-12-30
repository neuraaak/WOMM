# Commands

Every command, as `womm --help` reports it. `-h, --help` works on each one, and
`-v, --verbose` on most.

## Projects

| Command                     | What it does                                       |
| :-------------------------- | :------------------------------------------------- |
| `womm create TEMPLATE DEST` | Render a catalog template into `DEST`              |
| `womm setup detect`         | Detect the project type, list its steps            |
| `womm setup python`         | Configure an existing Python project               |
| `womm setup javascript`     | Configure an existing JavaScript project           |
| `womm setup --update`       | Update official project tooling after confirmation |

### `womm create` options

| Option             | Effect                                          |
| :----------------- | :---------------------------------------------- |
| `--data KEY=VALUE` | Pre-fill one template answer. Repeatable.       |
| `--defaults`       | Use the template defaults instead of prompting. |
| `--force`          | Render into a destination that is not empty.    |
| `--pretend`        | Simulate the rendering, write nothing.          |
| `--setup`          | Prepare the environment after rendering.        |
| `-v, --verbose`    | Show the detailed output.                       |

### `womm setup` options

| Option                 | `detect` | `python` | `javascript` |     |     |
| :--------------------- | :------- | :------- | :----------- | --- | --- |
| `-p, --path DIRECTORY` | yes      | yes      | yes          |     |     |
| `-I, --interactive`    | yes      | yes      | yes          |     |     |
| `-v, --verbose`        | yes      | yes      | yes          |     |     |
| `--install-deps`       | no       | yes      | yes          |     |     |
| `--setup-git-hooks`    | no       | yes      | yes          |     |     |
| `--setup-vscode`       | no       | yes      | yes          |     |     |
| `--virtual-env`        | no       | yes      | no           |     |     |
| `-t, --type TYPE`      | no       | no       | yes          |     |     |

The update mode takes `--path DIRECTORY`, `--dry-run` and
`--allow-destructive-actions`. These options belong directly after `setup` and
cannot be combined with its subcommands. `--dry-run` resolves dependencies in a
temporary copy without applying the update. `--allow-destructive-actions`
permits reviewed structural migrations, never ambiguous conflicts or unknown
version transitions. See [Update an official project's tooling](../tasks/configure-an-existing-project.md#update-an-official-projects-tooling).

## Templates

| Command                                 | What it does                                        |
| :-------------------------------------- | :-------------------------------------------------- |
| `womm template list`                    | List every catalog entry, official first            |
| `womm template show IDENTIFIER`         | Show one entry in detail                            |
| `womm template add NAME SOURCE`         | Copy a local template and register it under `user/` |
| `womm template init DESTINATION`        | Scaffold a new Copier template skeleton             |
| `womm template update TARGET [SOURCE]`  | Update a template from its project, then its copy   |
| `womm template rollback NAME [VERSION]` | Render a user entry from a kept version             |
| `womm template remove NAME`             | Unregister a user entry and delete its copy         |

`womm template init` also takes `--data KEY=VALUE`, `--defaults` and `--force`.
`--from PROJECT` builds the template from a git project's tracked files, and
`--exclude PATTERN` (repeatable) leaves files out of it.

`womm template update` takes a registered template or a template directory.
On a template built with `--from`, it brings in the project's changes first;
`--from PROJECT` points at another copy of the project. WOMM's copy is then
refreshed, from `SOURCE` if given, and every version of it is kept.

`add`, `init`, `update` and `remove` take `-I` / `--interactive`: WOMM asks for
the arguments you leave out, shows what it is about to write and asks you to
confirm. `init -I` then offers to register the new skeleton.

## Dependencies

| Command            | What it does                                              |
| :----------------- | :-------------------------------------------------------- |
| `womm deps check`  | Probe both strata; exit `0` when the requirements are met |
| `womm deps status` | Full status table, with versions                          |
| `womm deps list`   | Static inventory of what WOMM knows about                 |

## PATH

| Command                           | What it does                                        |
| :-------------------------------- | :-------------------------------------------------- |
| `womm path list`                  | List the entries of your current PATH               |
| `womm path add DIRECTORY`         | Add a directory that exists and holds an executable |
| `womm path remove DIRECTORY`      | Remove an entry, existing or not                    |
| `womm path backup create`         | Snapshot the current PATH                           |
| `womm path backup list`           | List the snapshots                                  |
| `womm path backup show NAME`      | Print the content of one snapshot                   |
| `womm path backup restore [NAME]` | Restore a snapshot; interactive without `NAME`      |

## Windows context menu

| Command                                | What it does                                |
| :------------------------------------- | :------------------------------------------ |
| `womm context quick-setup`             | Register the usual WOMM entries             |
| `womm context register`                | Register your own entry (see options below) |
| `womm context list`                    | List the registered entries                 |
| `womm context unregister --remove KEY` | Remove one entry by its registry key name   |
| `womm context backup create`           | Snapshot the current entries                |
| `womm context backup list`             | List the snapshots                          |
| `womm context backup show NAME`        | Print the content of one snapshot           |
| `womm context backup restore NAME`     | Restore a snapshot                          |
| `womm context backup cherry-pick`      | Restore only the entries you select         |

### `womm context register` options

| Option              | Effect                                                    |
| :------------------ | :-------------------------------------------------------- |
| `--target PATH`     | Script or executable the entry launches                   |
| `-l, --label TEXT`  | Label shown in the menu                                   |
| `--icon TEXT`       | Icon path, or `auto` to take it from the target (default) |
| `--background`      | Register for the background of a folder                   |
| `--root`            | Register for drives                                       |
| `--file`            | Register for a single selected file                       |
| `-F, --files`       | Register for a multiple file selection                    |
| `--file-types TEXT` | Register for a family of types, such as `image` or `text` |
| `--extension TEXT`  | Register for given extensions, such as `.py` or `.js`     |
| `-I, --interactive` | Guided setup                                              |

## System and diagnostic

| Command                   | What it does                                     |
| :------------------------ | :----------------------------------------------- |
| `womm doctor`             | Report the installed runtime; changes nothing    |
| `womm system detect`      | Detect system information and available tools    |
| `womm system refresh-env` | Refresh the environment variables (Windows only) |
| `womm serve`              | Open the interface in a browser, locally         |
| `womm docs`               | Open docs for the installed WOMM version         |
| `womm --version`, `-v`    | Print the version                                |

`womm docs` targets the numbered documentation for the installed version,
not `latest`. If no browser is available, it prints the URL. A version being
tested from a development branch may not have published documentation yet.

### `womm serve` options

| Option              | Effect                                               |
| :------------------ | :--------------------------------------------------- |
| `-p, --port NUMBER` | Local port to listen on, `8000` by default           |
| `--no-open`         | Print the address without opening the default browser |

It needs the `serve` optional dependencies and only accepts connections from
the same machine — see
[Use the interface in a browser](../tasks/use-the-interface-in-a-browser.md).
