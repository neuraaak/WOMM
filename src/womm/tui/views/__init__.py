"""Views of the WOMM interface, one per sidebar entry."""

from __future__ import annotations

from .create import CreateView
from .deps import DepsView
from .doctor import DoctorView
from .home import HomeView
from .planned import PlannedView
from .setup import SetupView

__all__ = [
    "CreateView",
    "DepsView",
    "DoctorView",
    "HomeView",
    "PlannedView",
    "SetupView",
]
