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

"""Tests switching between a browser and an inaccessible application."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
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
