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

"""Tests Orca commands with multiple keyboard layouts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize(
    "layouts, switch, letter",
    [
        pytest.param("us+ru:2", False, "v", id="english-first"),
        pytest.param("us+ru:2", True, "\u043c", id="switch-to-russian"),
        pytest.param(
            "ru+us:2",
            False,
            "\u043c",
            id="russian-first",
        ),
        pytest.param("ru+us:2", True, "v", id="switch-to-english"),
    ],
    indirect=["layouts"],
    scope="module",
)
def test_toggle_verbosity(
    gtk_two_entries: NativeAppSession,
    layouts: None,  # pylint: disable=unused-argument
    switch: bool,
    letter: str,
) -> None:
    """The V key types the current layout's letter and Orca+V announces the new verbosity."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    if switch:
        keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_SHIFT_L)
    try:
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_V)
        spoken, brailled = helpers.capture(session)
        assert spoken == [letter]
        text = f"{letter}Apple pie recipe $l"
        full = f"OrcaTwoEntries application frame {text}"
        assert brailled[-1] == helpers.BrailleLine(2, full, text, "\x00" * len(full))

        session.orca.press_orca_key(keyboard.KEYSYM_V)
        message = "Verbosity level: brief"
        assert helpers.capture(session) == (
            [message],
            [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
        )
    finally:
        if switch:
            keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_SHIFT_L)
