# The template catalog

The catalog is the list of templates WOMM can render. It has two origins, and
both appear in `womm template list`.

**Official templates** ship inside WOMM itself. There are two —
`official/python` and `official/javascript` — and they are read-only: they are
updated when you upgrade WOMM, never by you.

**User templates** are directories on your machine that you register under the
`user/` namespace. WOMM keeps its own copy of each one and renders from it, so
your directory can move or be archived; `womm template update` refreshes the
copy from it. Your files are never modified.

Every template is a [Copier](https://copier.readthedocs.io/) template: a
`copier.yml` declaring the questions, and a `template/` directory whose files
are rendered with your answers. `womm create` asks those questions and writes
the result; it adds the catalog and the environment setup around Copier, nothing
more.

A template source must be a local directory. A git URL is not supported yet.

## Updating a project created from an official template

A project created from an official template is updated with
[`womm setup --update`](../tasks/configure-an-existing-project.md#update-an-official-projects-tooling),
which moves its development tools and their configuration, and nothing else.
WOMM does not use `copier update` for these projects, and keeps it that way
for now:

- `copier update` regenerates the project at the template version used at
  creation, then replays the differences onto the new version. It needs that
  old version from a git-tracked template, at a version tag. Official
  templates ship as plain files inside the WOMM package, so only the version
  of the installed WOMM is present on your machine.
- It needs a Copier answers file recording the template source and commit.
  Official projects record their choices in `.womm-template.json` instead,
  without a source Copier could fetch.
- It re-renders every file of the template, application code and README
  included. `setup --update` is limited on purpose to tool versions and the
  configuration keys of its reviewed migration registry, validated with the
  target tools before anything is written.

This could change if the official templates move to their own git repository
with a version tag per template release: Copier could then fetch any past
version. User templates are not concerned: `womm template update` refreshes
the template itself, not the projects created from it.

## ➡️ Next steps

- [Manage templates](../tasks/manage-templates.md) — register, scaffold, update
  or drop an entry.
- [Create a project](../tasks/create-a-project.md) — render an entry.
