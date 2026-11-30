"""Open the WOMM documentation in the default browser."""

from __future__ import annotations

import webbrowser

import typer

DOCS_URL = "https://neuraaak.github.io/WOMM/"


def docs_command() -> None:
    """Open the online documentation."""
    try:
        opened = webbrowser.open(DOCS_URL, new=2)
    except (OSError, RuntimeError, webbrowser.Error) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error

    if opened:
        typer.echo(f"Opened documentation: {DOCS_URL}")
    else:
        typer.echo(DOCS_URL)
