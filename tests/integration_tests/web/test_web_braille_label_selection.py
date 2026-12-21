# Orca
#
# Copyright 2026 Igalia, S.L.
# Based on test_web_braille_selection.py.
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

"""Tests selection markers following a contracted input label."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
@pytest.mark.parametrize("contracted", [True, False])
@pytest.mark.parametrize("show_eol", [True, False])
def test_selection_mask_after_label(
    web_labelled_braille: BrowserSession, contracted: bool, show_eol: bool
) -> None:
    """Marks the selected text after the label in contracted and uncontracted braille."""

    session = web_labelled_braille
    helpers.reset_web_state(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", contracted)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", show_eol)
    session.orca.set("BraillePresenter", "ContractionTable", "en-ueb-g2")
    session.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", False)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    for _ in range(6):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["e", "selected"]
    eol = " $l" if show_eol else " "
    if contracted:
        full = ',"n3 & ! p}son is gd' + eol
        mask = "\x00" * 5 + "\xc0" * 3 + "\x00" * (len(full) - 8)
        assert brailled[-1] == helpers.BrailleLine(9, full, full, mask)
    else:
        full = "Name: and the person is good" + eol
        mask = "\x00" * 6 + "\xc0" * 7 + "\x00" * (len(full) - 13)
        assert brailled[-1] == helpers.BrailleLine(14, full, full, mask)
