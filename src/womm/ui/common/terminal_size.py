"""Shared minimum size for reviewing native forms and confirmations."""

from textual.app import App

MIN_WIDTH = 60
MIN_HEIGHT = 18
SIZE_HINT = (
    "Resize to at least 60 × 18. Escape cancels a dialog; running tasks continue."
)


def allow_submit(app: App) -> bool:
    if app.size.width < MIN_WIDTH or app.size.height < MIN_HEIGHT:
        app.notify("Resize to at least 60 × 18 before confirming", severity="warning")
        return False
    return True
