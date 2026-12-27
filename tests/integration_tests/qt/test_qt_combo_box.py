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

"""Tests combo box speech and braille presentation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _focus_entry(session: NativeAppSession) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session)


@pytest.mark.native_app
def test_unfocused_selection_change(qt_combo_box: NativeAppSession) -> None:
    """Keeps Color's selection change silent while the City entry has focus."""
    session = qt_combo_box
    _focus_entry(session)
    keyboard.tap_key(keyboard.KEYSYM_F5)
    assert helpers.capture(session) == ([], [])
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Color Green combo box", "down"]
    assert brailled[-1] == helpers.BrailleLine(
        7, "Color Green combo box down", "Color Green combo box down", "\x00" * 26
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's AT-SPI adaptor lacks Selection on the combo box's list of choices",
    strict=True,
    raises=AssertionError,
)
def test_selection_change_while_editing(qt_combo_box: NativeAppSession) -> None:
    """Presents the selected item's text when it replaces the focused City entry."""
    session = qt_combo_box
    _focus_entry(session)
    for value in ("Paris", "Rome"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F5)
        spoken, brailled = helpers.capture(session)
        assert spoken == [value]
        text = f"{value} $l"
        assert brailled[-1] == helpers.BrailleLine(len(value) + 1, text, text, "\x00" * len(text))


@pytest.mark.native_app
def test_home_and_end(qt_combo_box: NativeAppSession) -> None:
    """Tests Home and End in a collapsed combo box."""

    session = qt_combo_box
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    for key, value in ((keyboard.KEYSYM_END, "Blue"), (keyboard.KEYSYM_HOME, "Red")):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [value]
        full = f"OrcaComboBox application OrcaComboBox frame Color {value} combo box down"
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, 7)
