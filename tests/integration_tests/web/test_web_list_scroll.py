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

"""Tests list navigation when scrolling replaces the target item."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_list_item_replaced_on_scroll(web_list_scroll: BrowserSession) -> None:
    """I and Shift+I present each link in order when scrolling replaces the second item."""

    session = web_list_scroll
    helpers.move_to_top(session)

    for title in ("Alpha", "Beta", "Delta"):
        keyboard.tap_key(keyboard.KEYSYM_I)
        expected = ["i"]
        if title == "Alpha":
            expected.append("List with 3 items")
        assert helpers.capture(session) == (
            [*expected, title, "link"],
            [helpers.BrailleLine(1, title, title, "\xc0" * len(title))],
        )

    for title in ("Beta", "Alpha"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
        assert helpers.capture(session) == (
            ["I", title, "link"],
            [helpers.BrailleLine(1, title, title, "\xc0" * len(title))],
        )
