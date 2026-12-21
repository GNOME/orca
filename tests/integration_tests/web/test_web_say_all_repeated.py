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

"""Tests repeated use of Say All on the same document."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.skipif(
    browser.selected_browser() == "firefox"
    and not version_helpers.browser_is_at_least("firefox", 162),
    reason="Firefox reports a window reactivation that interrupts the first Say All.",
)
@pytest.mark.native_app
def test_repeated_say_all(web_say_all_repeated: BrowserSession) -> None:
    """Say All reads the entire page each time, including both links."""

    session = web_say_all_repeated
    speech = [
        "Before",
        "Only link",
        "link",
        "heading 1",
        "Between",
        "List with 1 item",
        "Only link",
        "link",
        "After",
    ]
    braille = [
        helpers.BrailleLine(1, "Before", "Before", "\x00" * 6),
        helpers.BrailleLine(1, "Only link h1", "Only link h1", "\xc0" * 9 + "\x00" * 3),
        helpers.BrailleLine(1, "Between", "Between", "\x00" * 7),
        helpers.BrailleLine(1, "Only link", "Only link", "\xc0" * 9),
        helpers.BrailleLine(1, "After", "After", "\x00" * 5),
    ]

    for _ in range(3):
        helpers.move_to_top(session)
        keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled in (braille, [*braille, braille[-1]])

    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_H)
    assert helpers.capture(session) == (["h", "Only link", "link heading 1"], [braille[1]])

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Only link", *speech[3:]]
    assert brailled in (braille[1:], [*braille[1:], braille[-1]])
