#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEMPLATE - Template Catalog Commands
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
Template catalog commands for WOMM CLI.

This module manages the Copier template catalog: listing, showing, adding,
removing and updating entries. Rendering is delegated to Copier itself
(see ``womm create``) — this vertical is catalog CRUD only.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

# Third-party imports
import typer

# Local imports
from .create import parse_data_options

# Heavy imports stay in the callbacks: `womm -h` must not load them.
if TYPE_CHECKING:
    from ...interfaces.project.template_store_interface import (
        TemplateStoreInterface,
    )

# ///////////////////////////////////////////////////////////////
# COMMAND GROUP
# ///////////////////////////////////////////////////////////////


template_group = typer.Typer(
    name="template",
    invoke_without_command=True,
    context_settings={"help_option_names": ["-h", "--help"]},
    add_completion=False,
    pretty_exceptions_enable=False,
)


@template_group.callback()
def _template_group(ctx: typer.Context) -> None:
    """Manage the Copier template catalog."""
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())


# ///////////////////////////////////////////////////////////////
# COMMANDS
# ///////////////////////////////////////////////////////////////


@template_group.command("list")
def template_list(
    ctx: typer.Context,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """List every known template."""
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.project import render_template_list

    result = TemplateStoreInterface().list_templates()
    render_template_list(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


@template_group.command("show", no_args_is_help=True)
def template_show(
    ctx: typer.Context,
    identifier: Annotated[str, typer.Argument(metavar="IDENTIFIER")],
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Show a single catalog entry."""
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.project import render_template_result

    result = TemplateStoreInterface().show_template(identifier)
    render_template_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


INTERACTIVE_HELP = "Ask for missing arguments and confirm before writing."


@template_group.command("add", no_args_is_help=True)
def template_add(
    ctx: typer.Context,
    identifier: Annotated[str | None, typer.Argument(metavar="IDENTIFIER")] = None,
    source: Annotated[Path | None, typer.Argument(metavar="SOURCE")] = None,
    interactive: Annotated[
        bool, typer.Option("-I", "--interactive", help=INTERACTIVE_HELP)
    ] = False,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Register a local template under the user namespace."""
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.common.machine_display import print_notice
    from ...ui.project import ask_text, confirm_action, render_template_result

    store = TemplateStoreInterface()
    if interactive:
        identifier = identifier or ask_text("Template identifier")
        source = source or Path(ask_text("Template directory"))
        preview = store.preview_template(identifier, source)
        render_template_result(preview, verbose=True)
        if not preview.success or preview.entry is None:
            raise SystemExit(1)
        if not confirm_action(f"Register {preview.entry.qualified_id}?"):
            print_notice("Cancelled, nothing was registered")
            return
    identifier = _require(identifier, "IDENTIFIER")
    source = _require(source, "SOURCE")

    result = store.add_template(identifier, source)
    render_template_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


@template_group.command("remove", no_args_is_help=True)
def template_remove(
    ctx: typer.Context,
    identifier: Annotated[str | None, typer.Argument(metavar="IDENTIFIER")] = None,
    interactive: Annotated[
        bool, typer.Option("-I", "--interactive", help=INTERACTIVE_HELP)
    ] = False,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Unregister a user template."""
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.common.machine_display import print_notice
    from ...ui.project import confirm_action, render_template_result

    store = TemplateStoreInterface()
    if interactive:
        identifier = identifier or _pick_user_template(store, "Template to remove")
        if not confirm_action(
            f"Unregister {identifier}? Its directory stays on disk.", default=False
        ):
            print_notice("Cancelled, nothing was removed")
            return
    identifier = _require(identifier, "IDENTIFIER")

    result = store.remove_template(identifier)
    render_template_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


@template_group.command("rollback", no_args_is_help=True)
def template_rollback(
    ctx: typer.Context,
    identifier: Annotated[str | None, typer.Argument(metavar="IDENTIFIER")] = None,
    version: Annotated[str | None, typer.Argument(metavar="VERSION")] = None,
    interactive: Annotated[
        bool, typer.Option("-I", "--interactive", help=INTERACTIVE_HELP)
    ] = False,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Render a user template from an older version of WOMM's copy.

    VERSION is vN or N; without it, the version before the current one. No
    version is deleted: name a newer one to move forward again. Use ID@vN
    with womm create to render a version once, without changing the current.
    """
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.common.machine_display import print_notice
    from ...ui.project import (
        choose_stored_version,
        confirm_action,
        render_template_result,
    )

    store = TemplateStoreInterface()
    if interactive:
        identifier = identifier or _pick_user_template(store, "Template to roll back")
        current = store.show_template(identifier)
        if not current.success or current.entry is None:
            render_template_result(current)
            raise SystemExit(1)
        if version is None:
            if len(current.entry.store_history) < 2:
                print_notice("This template has a single version")
                raise SystemExit(1)
            version = choose_stored_version(current.entry, "Version to render from")
        if not confirm_action(
            f"Render {current.entry.qualified_id} from {version} from now on?"
        ):
            print_notice("Cancelled, nothing was changed")
            return
    identifier = _require(identifier, "IDENTIFIER")

    result = store.rollback_template(identifier, version)
    render_template_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


@template_group.command("update", no_args_is_help=True)
def template_update(
    ctx: typer.Context,
    target: Annotated[str | None, typer.Argument(metavar="TARGET")] = None,
    source: Annotated[Path | None, typer.Argument(metavar="SOURCE")] = None,
    project: Annotated[
        Path | None,
        typer.Option(
            "--from",
            exists=True,
            file_okay=False,
            help="Project to update the template from, instead of the one it was extracted from.",
        ),
    ] = None,
    interactive: Annotated[
        bool, typer.Option("-I", "--interactive", help=INTERACTIVE_HELP)
    ] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show the update diff without writing.")
    ] = False,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Update a template from its project, then WOMM's copy of it.

    TARGET is a registered template or a template directory (write it ./dir
    when a template has the same name). A template made with init --from is
    compared with its project: changes made only in the project are applied,
    your own edits are kept, and new files, removed files and conflicts are
    asked with -I, left pending without it. WOMM's copy is then refreshed,
    from SOURCE if given.
    """
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.common.machine_display import print_notice
    from ...ui.project import (
        ask_text,
        ask_update_question,
        confirm_action,
        render_update_preview,
        render_update_result,
    )

    store = TemplateStoreInterface()
    if interactive and target is None:
        target = _pick_user_template(store, "Template to update")
    target = _require(target, "TARGET")

    preview = store.plan_update(target, source, project)
    if not preview.success:
        _report_update_error(preview.error)
        raise SystemExit(1)
    store_only = preview.report is None
    if (
        interactive
        and not dry_run
        and store_only
        and preview.entry is not None
        and source is None
    ):
        origin = preview.template or preview.entry.copied_from or preview.entry.source
        source = Path(ask_text("Copy it from", default=str(origin)))
        preview = store.plan_update(target, source, project)
        if not preview.success:
            _report_update_error(preview.error)
            raise SystemExit(1)
    render_update_preview(preview, verbose=verbose)
    if dry_run:
        return

    decisions = {}
    publish = True
    if interactive:
        for change in preview.questions():
            decisions[change.source] = ask_update_question(change)
        if store_only:
            assert preview.entry is not None
            question = (
                f"Copy {preview.entry.qualified_id} from {source or preview.template}?"
            )
        else:
            if preview.entry is not None:
                publish = confirm_action(
                    f"Then refresh {preview.entry.qualified_id} in WOMM's store?"
                )
            question = "Apply this update?"
        if not confirm_action(question):
            print_notice("Cancelled, nothing was updated")
            return

    result = store.apply_update(preview, decisions, publish=publish)
    render_update_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)


def _report_update_error(error: str) -> None:
    """Report a refused update before anything was planned."""
    from ...ui.common.machine_display import print_notice

    print_notice(error or "Template update failed")


@template_group.command("init", no_args_is_help=True)
def template_init(
    ctx: typer.Context,
    destination: Annotated[Path | None, typer.Argument(metavar="DESTINATION")] = None,
    data: Annotated[
        list[str] | None,
        typer.Option(
            "--data",
            metavar="KEY=VALUE",
            help="Pre-fill a meta-template answer. Repeatable.",
        ),
    ] = None,
    defaults: Annotated[
        bool,
        typer.Option(
            "--defaults", help="Use meta-template defaults instead of prompting."
        ),
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Scaffold into a non-empty destination.")
    ] = False,
    source: Annotated[
        Path | None,
        typer.Option(
            "--from",
            exists=True,
            file_okay=False,
            help="Build the template from this git project's tracked files.",
        ),
    ] = None,
    excludes: Annotated[
        list[str] | None,
        typer.Option(
            "--exclude",
            metavar="PATTERN",
            help="With --from, leave out matching files (a trailing / targets a folder). Repeatable.",
        ),
    ] = None,
    interactive: Annotated[
        bool,
        typer.Option(
            "-I",
            "--interactive",
            help="Ask for the destination, then offer to register the skeleton.",
        ),
    ] = False,
    plain: Annotated[
        bool, typer.Option("--plain", help="Plain output without colors.")
    ] = False,
    verbose: Annotated[
        bool, typer.Option("-v", "--verbose", help="Show detailed output.")
    ] = False,
) -> None:
    """Scaffold a new Copier template skeleton, or extract one with --from."""
    from ...ui.project.templates.template_store_display import set_plain

    set_plain(plain, ctx)
    from ...interfaces.project.template_store_interface import TemplateStoreInterface
    from ...ui.project import (
        ask_text,
        confirm_action,
        render_extraction_report,
        render_template_result,
    )
    from ...ui.project.templates.template_store_display import (
        render_template_creation_result,
    )

    if excludes and source is None:
        raise typer.BadParameter("--exclude needs --from.")
    answers = parse_data_options(data)
    if interactive and destination is None:
        destination = Path(ask_text("Template destination"))
    destination = _require(destination, "DESTINATION")

    store = TemplateStoreInterface()
    result = store.init_template(
        destination,
        answers=answers,
        force=force,
        defaults=defaults,
        source=source,
        excludes=excludes or (),
    )
    render_template_creation_result(result, verbose=verbose)
    if not result.success:
        raise SystemExit(1)
    if result.extraction is not None:
        render_extraction_report(result.extraction, verbose=verbose)

    if interactive and confirm_action("Register this template in the catalog?"):
        identifier = ask_text("Template identifier", default=destination.name)
        added = store.add_template(identifier, destination)
        render_template_result(added, verbose=verbose)
        if not added.success:
            raise SystemExit(1)


# ///////////////////////////////////////////////////////////////
# HELPER FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _require[T](value: T | None, name: str) -> T:
    """Fail like a missing Click argument when ``-I`` did not supply it."""
    if value is None:
        raise typer.BadParameter(f"Missing argument '{name}'. Pass it, or use -I.")
    return value


def _pick_user_template(store: TemplateStoreInterface, message: str) -> str:
    """Let the user pick a registered user template; exit when there is none."""
    from ...shared.models.template_source import TemplateOrigin
    from ...ui.common.machine_display import print_notice
    from ...ui.project import choose_template, render_template_list

    listing = store.list_templates()
    if not listing.success:
        render_template_list(listing)
        raise SystemExit(1)
    entries = [e for e in listing.entries or [] if e.origin is TemplateOrigin.USER]
    if not entries:
        print_notice("No user template registered")
        raise SystemExit(1)
    return choose_template(entries, message).qualified_id


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["template_group"]
