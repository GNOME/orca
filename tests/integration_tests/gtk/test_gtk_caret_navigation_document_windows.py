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

"""Tests caret navigation after opening another document window."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _assert_line(session: NativeAppSession, title: str, line: str, first: bool = False) -> None:
    """Checks the current line's speech and braille."""

    spoken, brailled = helpers.capture(session)
    full = f"{line} rdonly"
    # Only the first line of the text is shown with the objects which contain it.
    if first:
        full = f"OrcaNoteReader application {title} frame {full}"
    assert spoken == helpers.expected_for_gtk([line + "\n"], gtk4=[line])
    assert brailled[-1] == helpers.BrailleLine(1, full, f"{line} rdonly"[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.parametrize("close_at_end", [False, True], ids=["middle", "end"])
def test_navigation_in_second_document(
    gtk_note_reader: NativeAppSession, close_at_end: bool
) -> None:
    """Reads the new document after closing the previous one."""

    session = gtk_note_reader
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("The garden gate is open.")
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_line(session, "Garden note", "Please water the roses.")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _assert_line(session, "Garden note", "The garden gate is open.", first=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_line(session, "Garden note", "Please water the roses.")
    if close_at_end:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["The hose is beside the shed."]
        assert brailled[-1].full == "The hose is beside the shed. rdonly"

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Garden note", consume=False)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("The bread is on the table.")
    helpers.capture(session)

    try:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _assert_line(session, "Kitchen note", "Please wash the apples.")
        keyboard.tap_key(keyboard.KEYSYM_UP)
        _assert_line(session, "Kitchen note", "The bread is on the table.", first=True)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _assert_line(session, "Kitchen note", "Please wash the apples.")
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        session.reader.wait_for_speech("Kitchen note", consume=False)
        helpers.capture(session)
