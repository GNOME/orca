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

"""Tests caret navigation when the text being read disappears."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_caret_at_end_of_entry(web_focus_after_removal: BrowserSession) -> None:
    """Reads the last character when moving left in the newly focused entry."""

    session = web_focus_after_removal
    helpers.reset_web_state(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Title", "entry", "Hello"]
    line = "Title Hello $l"
    mask = "\x00" * len(line)
    assert brailled[-1] == helpers.BrailleLine(12, line, line, mask)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session, wait_async=True) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session, wait_async=True) == (
        ["o"],
        [helpers.BrailleLine(11, line, line, mask)],
    )
