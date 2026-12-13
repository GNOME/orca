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

"""Tests repeated-symbol speech in a GTK text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("line_number", [1, 2], ids=["plain", "zero-width-spaces"])
def test_repeated_emoji_with_and_without_zero_width_spaces(
    gtk_text_view_repeated_symbols: NativeAppSession, line_number: int
) -> None:
    """Tests that U+FEFF does not prevent repeated emoji from being counted."""

    session = gtk_text_view_repeated_symbols
    helpers.move_to_top(session)
    for _ in range(line_number - 1):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["10 🎵 characters\n"], gtk4=["10 \U0001f3b5 characters"]
    )
    line = "🎵" * 10 + " $l"
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, line)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["10 🎵 characters\n"], gtk4=["10 \U0001f3b5 characters"]
    )
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, line)

    session.orca.press_routing_key(3)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (3, line)


@pytest.mark.native_app
@pytest.mark.parametrize("line_number", [3, 4], ids=["plain", "zero-width-spaces"])
def test_routing_with_and_without_zero_width_spaces(
    gtk_text_view_repeated_symbols: NativeAppSession, line_number: int
) -> None:
    """Tests that U+FEFF does not change where a routing key moves the caret."""

    session = gtk_text_view_repeated_symbols
    helpers.move_to_top(session)
    for _ in range(line_number - 1):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(["abcdefghij\n"], gtk4=["abcdefghij"])
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "abcdefghij $l")

    session.orca.press_routing_key(4)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (4, "abcdefghij $l")

    keyboard.tap_key(ord("x"))
    spoken, brailled = helpers.capture(session)
    assert spoken == ["x"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (5, "abcxdefghij $l")
