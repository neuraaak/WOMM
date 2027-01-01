#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# WEB - Local browser server of the interface
# Project: works-on-my-machine
# ///////////////////////////////////////////////////////////////

"""
The interface in a browser tab, behind ``womm serve``.

``textual-serve`` starts one application per connection and stops it when
the connection drops. Here a reload must neither interrupt a running
operation nor start it twice, so the server keeps a single application and
attaches the latest browser tab to it.

Anyone who reaches the page can change this machine. The server therefore
listens on the loopback address only, and requires a token drawn at each
start plus, for the websocket, its own origin: without them, any website
open in the same browser could drive the interface.
"""

from __future__ import annotations

# ///////////////////////////////////////////////////////////////
# IMPORTS
# ///////////////////////////////////////////////////////////////
# Standard library imports
import asyncio
import secrets
import shlex
import signal
import sys
import webbrowser
from collections.abc import Awaitable, Callable
from contextlib import suppress
from pathlib import Path

# Third-party imports
from aiohttp import web
from textual_serve.app_service import AppService
from textual_serve.server import Server, to_int

# ///////////////////////////////////////////////////////////////
# CONSTANTS
# ///////////////////////////////////////////////////////////////

HOST = "127.0.0.1"

# Seconds given to a silent tab, then to the application, to close.
_CLOSE_TIMEOUT = 2.0
_STOP_TIMEOUT = 10.0

# What Textual sends once at startup, which a new tab has not received:
# alternate screen, mouse reports, hidden cursor and bracketed paste.
_TERMINAL_MODES = (
    b"\x1b[?1049h\x1b[?1000h\x1b[?1003h\x1b[?1015h\x1b[?1006h\x1b[?25l\x1b[?2004h"
)

# Wheels bundle the icon next to this module. Source checkouts use the original.
_FAVICON = Path(__file__).with_name("favicon.ico")
if not _FAVICON.is_file():
    _FAVICON = Path(__file__).resolve().parents[3] / "assets/branding/favicon.ico"

# The page of textual-serve has neither a title nor an icon.
_PAGE_HEAD = """<title>WOMM Web</title>
<link rel="icon" href="/favicon.ico">
</head>"""

# Added to the page of textual-serve, which waits for a click before it takes
# key presses, and sends Ctrl+V as a key: left to the browser, it pastes.
_PAGE_SCRIPT = """<script>
document.addEventListener("keydown", (event) => {
  if (event.ctrlKey && !event.altKey && event.key.toLowerCase() === "v")
    event.stopPropagation();
}, true);
new MutationObserver((_, observer) => {
  if (!document.body.classList.contains("-loaded")) return;
  observer.disconnect();
  document.querySelector(".xterm-helper-textarea").focus();
}).observe(document.body, { attributeFilter: ["class"] });
</script>
</body>"""

# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


def _application_command() -> str:
    """Return the shell command that runs the interface for the server."""
    # -P: the current directory is a project whose modules must not shadow
    # the standard library.
    # Always quoted on Windows, where "&" is valid in a directory name.
    python = f'"{sys.executable}"' if sys.platform == "win32" else None
    return f"{python or shlex.quote(sys.executable)} -P -m womm.tui"


# ///////////////////////////////////////////////////////////////
# CLASSES
# ///////////////////////////////////////////////////////////////


class _Application(AppService):
    """The interface process, whose end is always reported to the tab."""

    ending = False

    async def on_meta(self, data: bytes) -> None:
        """Let the process end once the interface has quit."""
        await super().on_meta(data)
        if b'"exit"' in data:
            self.ending = True
            # On Windows its input thread stays blocked until this end of file.
            self.stdin.close()

    async def run(self) -> None:
        """Relay the output, then close the tab, after a crash included."""
        try:
            await super().run()
        finally:
            self.ending = True
            await self.remote_close()

    async def wait_ended(self) -> None:
        """Wait until the process, and any operation it finishes, is over."""
        if self._task is not None:
            await asyncio.wait([self._task])


class InterfaceServer(Server):
    """Serve one WOMM interface to the browser of this machine."""

    def __init__(self, port: int) -> None:
        super().__init__(_application_command(), host=HOST, port=port, title="WOMM")
        self._token = secrets.token_urlsafe(32)
        # Cookies ignore the port: two servers must not share a name.
        self._cookie = f"womm-{port}"
        self._tab: web.WebSocketResponse | None = None
        self._application: _Application | None = None
        self._attaching = asyncio.Lock()

    # ------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------

    @property
    def url(self) -> str:
        """The address to open, access token included."""
        return f"{self.public_url}/?token={self._token}"

    async def run(self, on_ready: Callable[[], None]) -> None:
        """Serve until cancelled.

        Args:
            on_ready: Called once the server accepts connections.

        Raises:
            OSError: If the port cannot be opened.
        """
        runner = web.AppRunner(await self._make_app(), access_log=None)
        await runner.setup()
        try:
            await web.TCPSite(runner, self.host, self.port).start()
            on_ready()
            await asyncio.Event().wait()
        finally:
            await runner.cleanup()

    # ------------------------------------------------
    # TEXTUAL-SERVE HOOKS
    # ------------------------------------------------

    async def _make_app(self) -> web.Application:
        app = await super()._make_app()
        app.middlewares.append(self._require_access)
        app.router.add_get("/favicon.ico", self._handle_favicon)
        return app

    async def on_startup(self, app: web.Application) -> None:
        """Skip the banner of textual-serve."""

    async def on_shutdown(self, app: web.Application) -> None:  # noqa: ARG002
        """Close the tab, then the interface."""
        await self._close_tab()
        if self._application is not None:
            with suppress(TimeoutError):
                await asyncio.wait_for(self._application.stop(), _STOP_TIMEOUT)

    async def handle_websocket(self, request: web.Request) -> web.WebSocketResponse:
        """Attach a tab to the interface, taking over from the previous one."""
        tab = web.WebSocketResponse(heartbeat=15, timeout=_CLOSE_TIMEOUT)
        await tab.prepare(request)
        width = to_int(request.query.get("width", ""), 80)
        height = to_int(request.query.get("height", ""), 24)
        async with self._attaching:
            application = await self._attach(tab, width, height)
        try:
            await self._process_messages(tab, application)
        finally:
            if self._tab is tab:
                self._tab = None
        return tab

    # ------------------------------------------------
    # PRIVATE METHODS
    # ------------------------------------------------

    async def _handle_favicon(
        self,
        request: web.Request,  # noqa: ARG002 - aiohttp's signature
    ) -> web.FileResponse:
        return web.FileResponse(_FAVICON, headers={"Content-Type": "image/x-icon"})

    @web.middleware
    async def _require_access(
        self,
        request: web.Request,
        handler: Callable[[web.Request], Awaitable[web.StreamResponse]],
    ) -> web.StreamResponse:
        in_url = self._is_token(request.query.get("token"))
        if not (in_url or self._is_token(request.cookies.get(self._cookie))):
            raise web.HTTPForbidden(text="Open the address printed by `womm serve`.")
        # Browsers let any page open a websocket to this machine, and send the
        # cookie with it when that page comes from another local port.
        if (
            request.path == "/ws"
            and request.headers.get("Origin", self.public_url) != self.public_url
        ):
            raise web.HTTPForbidden(text="Unexpected origin.")
        response = await handler(request)
        if request.path == "/" and isinstance(response, web.Response):
            response.text = (
                (response.text or "")
                .replace("</head>", _PAGE_HEAD)
                .replace("</body>", _PAGE_SCRIPT)
            )
        if in_url and not response.prepared:
            response.set_cookie(
                self._cookie, self._token, httponly=True, samesite="Strict"
            )
        return response

    def _is_token(self, value: str | None) -> bool:
        return value is not None and secrets.compare_digest(
            value.encode(), self._token.encode()
        )

    async def _attach(
        self, tab: web.WebSocketResponse, width: int, height: int
    ) -> _Application:
        await self._close_tab()
        if self._application is not None and self._application.ending:
            # An operation confirmed before quitting may still be finishing.
            await self._application.wait_ended()
            self._application = None
        self._tab = tab
        if self._application is None:
            application = _Application(
                self.command,
                write_bytes=self._send_bytes,
                write_str=self._send_str,
                close=self._close_tab,
                download_manager=self.download_manager,
            )
            await application.start(width, height)
            self._application = application
        else:
            application = self._application
            await self._send_bytes(_TERMINAL_MODES)
            await application.set_terminal_size(width, height)
            await application.send_meta({"type": "redraw"})
        return application

    async def _send_bytes(self, data: bytes) -> None:
        # Without a tab the output is dropped: the next one gets a full redraw.
        if self._tab is not None:
            try:
                await self._tab.send_bytes(data)
            except ConnectionError:
                self._tab = None

    async def _send_str(self, data: str) -> None:
        if self._tab is not None:
            try:
                await self._tab.send_str(data)
            except ConnectionError:
                self._tab = None

    async def _close_tab(self) -> None:
        tab, self._tab = self._tab, None
        if tab is not None:
            await tab.close()


# ///////////////////////////////////////////////////////////////
# FUNCTIONS
# ///////////////////////////////////////////////////////////////


async def _serve(port: int, open_browser: bool, report: Callable[[str], None]) -> None:
    server = InterfaceServer(port)

    def ready() -> None:
        report(f"WOMM interface: {server.url}")
        report("It acts on this machine. Press Ctrl+C to stop.")
        if open_browser:
            # A text-mode browser would block the server.
            loop.run_in_executor(None, _open, server.url)

    loop = asyncio.get_running_loop()
    if sys.platform != "win32":
        task = asyncio.current_task()
        assert task is not None
        loop.add_signal_handler(signal.SIGTERM, task.cancel)
    await server.run(ready)


def _open(url: str) -> None:
    # A failure needs no message: the address is already printed.
    with suppress(OSError, webbrowser.Error):
        webbrowser.open(url, new=2)


def serve(port: int, open_browser: bool, report: Callable[[str], None]) -> None:
    """Serve the interface on ``port`` until Ctrl+C or a termination signal.

    Args:
        port: Loopback port to listen on.
        open_browser: Whether to open the default browser once ready.
        report: Prints one line for the person.

    Raises:
        OSError: If the port cannot be opened.
    """
    with suppress(KeyboardInterrupt, asyncio.CancelledError):
        asyncio.run(_serve(port, open_browser, report))


# ///////////////////////////////////////////////////////////////
# PUBLIC API
# ///////////////////////////////////////////////////////////////

__all__ = ["HOST", "InterfaceServer", "serve"]
