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

"""Tests presentation of window titles and of dialogs which do not have focus."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_present_window_title(gtk_two_windows: NativeAppSession) -> None:
    """Tests presenting the title of a window and of a dialog."""

    session = gtk_two_windows
    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        ["First"],
        [helpers.BrailleLine(0, "First", "First", "\x00" * 5)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F4)
    spoken, brailled = helpers.capture(session)
    assert spoken[:2] == ["Find dialog", "Find text"]
    assert brailled[-1].full == "OrcaTwoWindows application Find dialog Find Orange $l"
    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        ["Find"],
        [helpers.BrailleLine(0, "Find", "Find", "\x00" * 4)],
    )


@pytest.mark.native_app
def test_unfocused_dialog(gtk_two_windows: NativeAppSession) -> None:
    """Tests returning to a window while a dialog is still open."""

    session = gtk_two_windows
    keyboard.tap_key(keyboard.KEYSYM_F4)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F3)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["First 1 unfocused dialog", "multi-line text", "First line."]
    assert brailled[-1].full == "OrcaTwoWindows application First frame (1 dialog) First line. $l"

    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["First", "1 unfocused dialog"]
    assert [line.full for line in brailled] == ["First", "1 unfocused dialog"]


@pytest.mark.native_app
def test_window_title_change(gtk_two_windows: NativeAppSession) -> None:
    """Tests changing the title of the window with focus and of another window."""

    session = gtk_two_windows
    keyboard.tap_key(keyboard.KEYSYM_F2)
    helpers.capture(session)
    # The new title contains the text of the entry with focus.
    keyboard.tap_key(keyboard.KEYSYM_F5)
    assert helpers.capture(session, wait_async=True) == ([], [])
    # The new title is similar to the old one.
    keyboard.tap_key(keyboard.KEYSYM_F6)
    assert helpers.capture(session, wait_async=True) == ([], [])
    keyboard.tap_key(keyboard.KEYSYM_F6)
    assert helpers.capture(session, wait_async=True) == (
        ["Sent"],
        [helpers.BrailleLine(0, "Sent", "Sent", "\x00" * 4)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F3)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F2)
    spoken, brailled = helpers.capture(session)
    assert spoken[:2] == ["Sent", "Sent text"]
    assert brailled[-1].full == "OrcaTwoWindows application Sent frame Sent Second window entry $l"

    keyboard.tap_key(keyboard.KEYSYM_F3)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F5)
    assert helpers.capture(session, wait_async=True) == ([], [])
