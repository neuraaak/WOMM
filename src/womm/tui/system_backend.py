"""System calls kept separate from terminal rendering."""

import platform
from collections.abc import Callable

from ..interfaces.system.detector_interface import SystemDetectorInterface
from ..interfaces.system.environment_interface import SystemEnvironmentInterface
from ..shared.results.system_results import (
    EnvironmentRefreshResult,
    SystemDetectionResult,
)


class SystemActions:
    def __init__(
        self,
        *,
        detector: Callable[[], SystemDetectorInterface] = SystemDetectorInterface,
        environment: Callable[
            [], SystemEnvironmentInterface
        ] = SystemEnvironmentInterface,
    ) -> None:
        self.detector = detector
        self.environment = environment

    def supports_refresh(self) -> bool:
        return platform.system().lower() == "windows"

    def detect(self) -> SystemDetectionResult:
        return self.detector().detect_system()

    def refresh(self) -> tuple[EnvironmentRefreshResult, bool]:
        interface = self.environment()
        result = interface.refresh_environment()
        accessible = (
            interface.verify_environment_refresh()
            if result.success and result.path_refreshed
            else False
        )
        return result, accessible
