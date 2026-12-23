# Orca
#
# Copyright 2026 Igalia, S.L.
# Author: Joanmarie Diggs <jdiggs@igalia.com>
#
# This library is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 2.1 of the License, or (at your option) any later version.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with this library; if not, write to the
# Free Software Foundation, Inc., Franklin Street, Fifth Floor,
# Boston MA  02110-1301 USA.

"""Tests routing keys received while BrlAPI is waiting for a reply."""

from __future__ import annotations

import socketserver
import struct
import sys
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import gtk3_text_view
from tests.integration_tests.harness import keyboard, sandbox
from tests.integration_tests.orca_fixtures import _name_equals, _run_app_with_orca

try:
    import brlapi
except ModuleNotFoundError:
    brlapi = None

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import NativeAppSession


def _packet(kind: str, payload: bytes = b"") -> bytes:
    return struct.pack("!II", len(payload), ord(kind)) + payload


@pytest.fixture(name="display_text_view")
def _display_text_view(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[tuple[NativeAppSession, threading.Event]]:
    """Opens the text view with a simulated 40-cell BrlAPI display."""

    if brlapi is None:
        pytest.exit("The BrlAPI Python bindings are not installed.", returncode=77)

    route = threading.Event()

    class Display(socketserver.StreamRequestHandler):
        """Responds to Orca as a braille display with routing keys."""

        def handle(self) -> None:
            self.wfile.write(_packet("v", struct.pack("!I", 8)))
            while header := self.rfile.read(8):
                size, kind = struct.unpack("!II", header)
                if size > 4096:
                    return
                payload = self.rfile.read(size)
                if kind == ord("v"):
                    reply = _packet("a", struct.pack("!I", ord("N")))
                elif kind == ord("s"):
                    reply = _packet("s", struct.pack("!II", 40, 1))
                elif kind == ord("w"):
                    continue  # Display writes have no reply.
                elif (
                    kind == int.from_bytes(b"PV")
                    and int.from_bytes(payload[4:8]) == brlapi.PARAM_CLIENT_PRIORITY
                    and route.is_set()
                ):
                    # Send the key before acknowledging the change of client priority.
                    route.clear()
                    key = brlapi.KEY_TYPE_CMD | brlapi.KEY_CMD_ROUTE | 3
                    reply = _packet("k", struct.pack("!Q", key)) + _packet("A")
                else:
                    reply = _packet("A")
                self.wfile.write(reply)

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Display) as server:
        tmp_path = tmp_path_factory.mktemp("brlapi")
        env = sandbox.build_sandbox_env(tmp_path)
        env["BRLAPI_HOST"] = f"127.0.0.1:{server.server_address[1] - 4101}"
        env["BRLAPI_AUTH"] = "none"
        content = tmp_path / "text.txt"
        content.write_text("Line one.\nLine two.", encoding="utf-8")
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with contextmanager(_run_app_with_orca)(
                tmp_path,
                argv=[sys.executable, "-m", gtk3_text_view.__name__, str(content)],
                ready_predicate=_name_equals(gtk3_text_view.APP_TITLE),
                env=env,
            ) as session:
                yield session, route
        finally:
            server.shutdown()
            thread.join()


@pytest.mark.native_app
def test_routing_while_leaving_flat_review(
    display_text_view: tuple[NativeAppSession, threading.Event],
) -> None:
    """Routing to e while leaving flat review moves the cursor there and Left speaks n."""

    session, route = display_text_view
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(session)
    helpers.toggle_flat_review(session)
    route.set()
    keyboard.tap_key(keyboard.KEYSYM_KP_SUBTRACT)
    spoken, brailled = helpers.capture(session, wait_async=True)
    text = "Line one. $l"
    assert spoken == []
    assert brailled[-1] == helpers.BrailleLine(4, text, text, "\x00" * len(text))
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["n"],
        [helpers.BrailleLine(3, text, text, "\x00" * len(text))],
    )
