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

"""Tests that removing the focused option from an ARIA listbox presents the new option."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_focused_option_removed(web_option_removal: BrowserSession) -> None:
    """Tests that removing the active-descendant option announces the new option."""

    session = web_option_removal
    helpers.reset_web_state(session)

    # Firefox includes the list bullet in the options' names and text; Chromium omits it.
    option_a = helpers.expected_for_browser(session, "Option A", firefox="• Option A")
    option_b = helpers.expected_for_browser(session, "Option B", firefox="• Option B")

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Items", "List with 3 items", option_a, "Focus mode"],
        [
            helpers.BrailleLine(1, option_a, option_a, "\x00" * len(option_a)),
            helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10),
        ],
    )

    # Delete moves aria-activedescendant to the next option and removes the old one.
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    assert helpers.capture(session, wait_async=True) == (
        [option_b],
        [
            helpers.BrailleLine(1, option_a, option_a, "\x00" * len(option_a)),
            helpers.BrailleLine(1, option_b, option_b, "\x00" * len(option_b)),
        ],
    )


@pytest.mark.native_app
def test_reused_option(web_option_removal: BrowserSession) -> None:
    """Delete announces the next message even when its subject is similar."""

    session = web_option_removal
    helpers.reset_web_state(session)
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)

    first = "Project update 1"
    previous = [helpers.BrailleLine(1, first, first, "\x00" * len(first))]
    for subject in ("Project update 2", "Project update 3"):
        keyboard.tap_key(keyboard.KEYSYM_DELETE)
        line = helpers.BrailleLine(1, subject, subject, "\x00" * len(subject))
        lines = helpers.expected_for_browser(session, [line], firefox=[line] * 3)
        assert helpers.capture(session, wait_async=True) == ([subject], previous + lines)
        previous = []
