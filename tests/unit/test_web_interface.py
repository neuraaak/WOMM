#!/usr/bin/env python3
# ///////////////////////////////////////////////////////////////
# TEST WEB INTERFACE - womm serve
# Project: Works On My Machine
# ///////////////////////////////////////////////////////////////

"""The browser server, with the real interface process behind it."""

from __future__ import annotations

# Standard library imports
import asyncio
import socket
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

# Third-party imports
from aiohttp import (
    ClientSession,
    ClientWebSocketResponse,
    CookieJar,
    WSMsgType,
    WSServerHandshakeError,
)
from typer.testing import CliRunner

# Local imports
from womm.cli import womm
from womm.services.system.update_service import install_extra_command
from womm.tui import web
from womm.tui.web import InterfaceServer

Scenario = Callable[[InterfaceServer, ClientSession], Awaitable[None]]


def run_server(scenario: Scenario) -> InterfaceServer:
    """Run ``scenario`` against a server on a free port, then stop it."""
    with socket.socket() as probe:
        probe.bind((web.HOST, 0))
        port = probe.getsockname()[1]
    server = InterfaceServer(port)

    async def main() -> None:
        ready = asyncio.Event()
        running = asyncio.create_task(server.run(ready.set))
        await ready.wait()
        try:
            # Cookies on an IP address, which browsers accept, are off by default.
            async with ClientSession(cookie_jar=CookieJar(unsafe=True)) as session:
                await scenario(server, session)
        finally:
            running.cancel()
            await asyncio.wait([running])

    asyncio.run(main())
    return server


async def connect(server: InterfaceServer, session: ClientSession):
    """Open the page, which grants the cookie, then its websocket."""
    async with session.get(server.url) as page:
        assert page.status == 200
    return await session.ws_connect(
        f"{server.public_url}/ws?width=120&height=36",
        headers={"Origin": server.public_url},
    )


async def read_until(tab: ClientWebSocketResponse, expected: str) -> str:
    """Collect the terminal output until ``expected`` appears in it."""
    output = ""
    async with asyncio.timeout(40):
        while expected not in output:
            message = await tab.receive()
            assert message.type in (WSMsgType.BINARY, WSMsgType.TEXT), output[-500:]
            if message.type == WSMsgType.BINARY:
                output += message.data.decode("utf-8", "replace")
    return output


async def wait_closed(tab: ClientWebSocketResponse) -> None:
    async with asyncio.timeout(40):
        while not tab.closed:
            await tab.receive()


@pytest.fixture(autouse=True)
def _own_data_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WOMM_HOME", str(tmp_path / "womm-home"))


@pytest.mark.parametrize(
    "path", ["/", "/?token=wrong", "/ws", "/static/js/textual.js", "/favicon.ico"]
)
def test_every_route_requires_the_token(path: str) -> None:
    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        async with session.get(server.public_url + path) as response:
            assert response.status == 403

    assert run_server(scenario)._application is None


def test_another_origin_cannot_open_the_websocket() -> None:
    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        async with session.get(server.url) as page:
            assert "HttpOnly" in page.headers["Set-Cookie"]
            assert "SameSite=Strict" in page.headers["Set-Cookie"]
        # The cookie is valid: only the origin tells the two pages apart.
        for origin in ("https://example.com", "http://127.0.0.1:1"):
            with pytest.raises(WSServerHandshakeError) as refused:
                await session.ws_connect(
                    f"{server.public_url}/ws", headers={"Origin": origin}
                )
            assert refused.value.status == 403

    assert run_server(scenario)._application is None


def test_the_tab_has_a_title_and_an_icon() -> None:
    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        async with session.get(server.url) as page:
            content = await page.text()
        assert "<title>WOMM Web</title>" in content
        assert '<link rel="icon" href="/favicon.ico">' in content
        async with session.get(f"{server.public_url}/favicon.ico") as icon:
            assert icon.status == 200
            assert icon.content_type == "image/x-icon"
            expected = Path(__file__).parents[2] / "assets/branding/favicon.ico"
            assert await icon.read() == expected.read_bytes()

    run_server(scenario)


def test_only_this_machine_can_connect() -> None:
    assert InterfaceServer(8000).host == "127.0.0.1"


def test_a_reload_keeps_the_running_interface() -> None:
    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        first = await connect(server, session)
        await read_until(first, "Overview")
        await first.send_json(["stdin", "2"])
        await read_until(first, "Destination")
        process = server._application
        await first.close()

        second = await connect(server, session)
        # A full redraw of the view opened before the reload.
        output = await read_until(second, "Destination")
        assert output.startswith("\x1b[?1049h")
        assert server._application is process

        # A second tab takes over instead of starting another interface.
        third = await connect(server, session)
        await wait_closed(second)
        await read_until(third, "Destination")
        assert server._application is process

    run_server(scenario)


def test_quitting_ends_the_tab_and_a_reload_starts_again() -> None:
    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        tab = await connect(server, session)
        await read_until(tab, "Overview")
        process = server._application
        await tab.send_json(["stdin", "q"])
        await wait_closed(tab)

        again = await connect(server, session)
        await read_until(again, "Overview")
        assert server._application is not process

    run_server(scenario)


def test_a_crash_closes_the_tab(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        web, "_application_command", lambda: f'"{sys.executable}" -c "raise SystemExit"'
    )

    async def scenario(server: InterfaceServer, session: ClientSession) -> None:
        await wait_closed(await connect(server, session))

    run_server(scenario)


def test_serve_reports_a_port_in_use() -> None:
    with socket.socket() as busy:
        busy.bind((web.HOST, 0))
        busy.listen()
        port = busy.getsockname()[1]
        result = CliRunner().invoke(womm, ["serve", "--no-open", "--port", str(port)])

    assert result.exit_code == 1
    assert f"cannot listen on 127.0.0.1:{port}" in result.stderr
    assert "--port" in result.stderr


def test_serve_without_its_extra_tells_how_to_install_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delitem(sys.modules, "womm.tui.web")
    monkeypatch.setitem(sys.modules, "aiohttp", None)

    result = CliRunner().invoke(womm, ["serve"])

    assert result.exit_code == 1
    assert '"womm-cli[serve]"' in result.stderr


@pytest.mark.parametrize(
    ("prefix", "command"),
    [
        (
            "/home/me/.local/share/uv/tools/womm-cli",
            'uv tool install "womm-cli[serve]"',
        ),
        ("/home/me/pipx/venvs/womm-cli", 'pipx install --force "womm-cli[serve]"'),
        (r"C:\project\.venv", 'python -m pip install "womm-cli[serve]"'),
    ],
)
def test_extra_command_matches_the_installation(
    monkeypatch: pytest.MonkeyPatch, prefix: str, command: str
) -> None:
    monkeypatch.setattr(sys, "prefix", prefix)

    assert install_extra_command("serve") == command
