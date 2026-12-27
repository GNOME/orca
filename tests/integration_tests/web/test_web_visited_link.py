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

"""Tests links which have and have not been visited."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_LINK = "\xc0" * 5


def _line(text: str, link_start: int) -> helpers.BrailleLine:
    """Returns the braille for a line of text with a five-letter link at link_start."""

    mask = "\x00" * link_start + _LINK + "\x00" * (len(text) - link_start - 5)
    return helpers.BrailleLine(1, text, text, mask)


@pytest.mark.native_app
def test_line_down_through_visited_and_unvisited_links(web_visited_link: BrowserSession) -> None:
    """Tests line down through visited and unvisited links."""

    session = web_visited_link
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Read the ", "guide", "visited link", " first."],
        [_line("Read the guide first.", 9)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Then see the ", "index", "link", " for more."],
        [_line("Then see the index for more.", 13)],
    )


@pytest.mark.native_app
def test_tab_through_visited_and_unvisited_links(web_visited_link: BrowserSession) -> None:
    """Tests Tab through visited and unvisited links."""

    session = web_visited_link
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["guide", "visited link"],
        [helpers.BrailleLine(1, "guide", "guide", _LINK)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["index", "link"],
        [helpers.BrailleLine(1, "index", "index", _LINK)],
    )


@pytest.mark.native_app
def test_back(web_visited_link: BrowserSession) -> None:
    """Tests going back to the previous page."""

    session = web_visited_link
    helpers.reset_web_state(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_K)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, _brailled = helpers.capture(session, wait_async=True, quiescence=1.0)
    assert "Orca Web Visited Link ready" in spoken
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_LEFT)
    helpers.capture(session, wait_async=True, quiescence=1.0)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    line = "This is the final line."
    spoken, brailled = helpers.capture(session)
    assert spoken == [line]
    assert brailled[-1] == helpers.BrailleLine(1, line, line, "\x00" * len(line))
