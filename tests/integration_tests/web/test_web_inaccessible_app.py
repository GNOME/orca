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

"""Tests switching between a browser and other applications."""

from __future__ import annotations

import contextlib
import signal
import subprocess
import sys
import time
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers, version_helpers
from tests.integration_tests.apps import gtk3_terminal
from tests.integration_tests.harness import keyboard, sandbox

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_brief_return_to_browser(web_basic: BrowserSession, tmp_path: Path) -> None:
    """Orca reports no location in xterm and reads the heading on return to the browser."""

    session = web_basic
    helpers.move_to_top(session)
    title = "Orca Web Basic ready"
    with helpers.xterm_window(tmp_path):
        session.reader.drain()
        helpers.focus_window(title)
        helpers.focus_window(helpers.XTERM_TITLE)
        session.reader.drain()

        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Could not find current location."]
        assert [line.full for line in brailled] == spoken

        modifiers = [keyboard.KEYSYM_SHIFT_L, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_CONTROL_L]
        keyboard.press_chord(modifiers, keyboard.KEYSYM_Q)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Sleep mode enabled for an unknown application."]
        assert [line.full for line in brailled] == spoken

        helpers.focus_window(title)
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Welcome", "heading 1"]
        assert brailled[-1].full == "Welcome h1"


@pytest.mark.native_app
def test_return_after_heading_navigation(web_basic: BrowserSession, tmp_path: Path) -> None:
    """Where Am I reports the second level 2 heading after returning from another window."""

    session = web_basic
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_2)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_2)
    heading = [helpers.BrailleLine(1, "Steps h2", "Steps h2", "\x00" * 8)]
    assert helpers.capture(session) == (["2", "Steps", "heading 2"], heading)

    with helpers.xterm_window(tmp_path):
        session.reader.drain()
        helpers.focus_window("Orca Web Basic ready")
        session.reader.drain()

        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        assert helpers.capture(session) == (["Steps", "heading 2"], heading * 2)

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.capture(session) == (
            ["List with 2 items", "1. First step"],
            [helpers.BrailleLine(1, "1. First step", "1. First step", "\x00" * 13)],
        )

        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.capture(session) == (["leaving list.", "Steps", "heading 2"], heading)


@contextlib.contextmanager
def _paused(process: subprocess.Popen[bytes]) -> Iterator[None]:
    """Delays event processing until the other application has caught up."""

    process.send_signal(signal.SIGSTOP)
    try:
        yield
    finally:
        process.send_signal(signal.SIGCONT)


@pytest.mark.native_app
@pytest.mark.parametrize("pause_orca", [True, False], ids=["queued", "late"])
def test_return_to_terminal(web_basic: BrowserSession, tmp_path: Path, pause_orca: bool) -> None:
    """Orca echoes p in the terminal after a brief switch to the browser and back."""

    if not version_helpers.has_typelib("Vte", "2.91"):
        pytest.skip("VTE 2.91 is not installed")

    session = web_basic
    helpers.move_to_top(session)
    argv = [sys.executable, "-m", gtk3_terminal.__name__, str(tmp_path), "/usr/bin/cat"]
    with subprocess.Popen(argv, env=sandbox.build_sandbox_env(tmp_path)) as terminal:
        try:
            helpers.focus_window(gtk3_terminal.APP_TITLE)
            terminal_helpers.settle(session)

            # Let the terminal report focus before the browser reports its brief activation.
            orca = session.orca._process  # pylint: disable=protected-access
            assert orca is not None
            with _paused(orca) if pause_orca else contextlib.nullcontext():
                with _paused(session.process):
                    helpers.focus_window("Orca Web Basic ready")
                    helpers.focus_window(gtk3_terminal.APP_TITLE)
                    time.sleep(0.15)
                time.sleep(0.15)
            terminal_helpers.settle(session)

            keyboard.tap_key(keyboard.KEYSYM_P)
            assert helpers.capture(session, wait_async=True) == (
                ["p"],
                [helpers.BrailleLine(2, "p", "p", "\x00")] * 2,
            )
        finally:
            terminal.terminate()
            helpers.focus_window("Orca Web Basic ready")
            session.reader.drain()
