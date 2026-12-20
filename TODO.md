# Backlog — WOMM

> Open GitHub issues checked against `main` (`28b0fd6`, release 5.11.0).
> Each item links to its GitHub issue, which holds the detailed scope.
> Finished items are removed.

---

## Documentation

- [ ] Migrate the documentation site from Material for MkDocs to Zensical
  before **2027-05-05**. Check compatibility with search, section-index,
  mike, pymdown-extensions and the git-cliff changelog; adapt the site
  configuration, docs dependencies, workflow and Poe tasks. Until then,
  keep `mkdocs>=1.6.1,<2`
  ([#24](https://github.com/neuraaak/WOMM/issues/24)).

## Dependencies

- [ ] Track InquirerPy, unmaintained since 2022. Watch for breakage on new
  Python and prompt_toolkit releases, and evaluate a maintained replacement
  for the interactive prompts
  ([#26](https://github.com/neuraaak/WOMM/issues/26)).
