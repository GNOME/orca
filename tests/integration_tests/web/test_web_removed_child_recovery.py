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

"""Tests that Orca recovers the caret when the line it is reading is removed from the DOM."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_navigation_continues_after_focused_line_removed(
    web_removed_child_recovery: BrowserSession,
) -> None:
    """Tests that navigation stays correct after the line under the caret is removed."""

    session = web_removed_child_recovery
    helpers.reset_web_state(session)

    # Arrow right into the doomed paragraph, which the page then deletes. The output as it
    # goes away is not asserted; the assertions below check where navigation ends up.
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session, wait_async=True)
    helpers.capture(session, wait_async=True)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session, wait_async=True) == (
        ["Last paragraph here."],
        [helpers.BrailleLine(1, "Last paragraph here.", "Last paragraph here.", "\x00" * 20)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session, wait_async=True) == (
        ["After the doomed one."],
        [helpers.BrailleLine(1, "After the doomed one.", "After the doomed one.", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session, wait_async=True) == (
        ["Go.", "heading 1"],
        [helpers.BrailleLine(1, "Go. h1", "Go. h1", "\x00" * 6)],
    )


@pytest.mark.native_app
def test_navigation_recovers_focused_replacement(
    web_removed_child_recovery: BrowserSession,
) -> None:
    """Tests navigation retains the focused replacement in both directions."""

    session = web_removed_child_recovery
    helpers.reset_web_state(session)
    keyboard.press_key(keyboard.KEYSYM_CONTROL_L)
    keyboard.tap_key(keyboard.KEYSYM_END)
    keyboard.release_key(keyboard.KEYSYM_CONTROL_L)
    helpers.capture(session, wait_async=True)

    for key, expected in (
        (keyboard.KEYSYM_UP, ["Replacement image", "image"]),
        (keyboard.KEYSYM_UP, ["Last paragraph here."]),
        (keyboard.KEYSYM_DOWN, ["Replacement image", "image"]),
        (keyboard.KEYSYM_DOWN, ["End of page."]),
        (keyboard.KEYSYM_UP, ["Replacement image", "image"]),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == expected
        if expected == ["Replacement image", "image"]:
            assert brailled[-1] == helpers.BrailleLine(
                1, "Replacement image image", "Replacement image image", "\x00" * 23
            )


@pytest.mark.native_app
def test_arrow_up_after_earlier_focus_event(
    web_removed_child_recovery: BrowserSession,
) -> None:
    """Up reads the heading when the preceding paragraph disappears, and Left reads its o."""

    session = web_removed_child_recovery
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    for expected in (
        ["Replacement image", "image"],
        ["Last paragraph here."],
        ["After the doomed one."],
    ):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, _brailled = helpers.capture(session, wait_async=True)
        assert spoken == expected

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Go.", "heading 1"]
    assert (brailled[-1].visible, brailled[-1].cursor_cell) == ("Go. h1", 3)

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["o"]
    assert (brailled[-1].visible, brailled[-1].cursor_cell) == ("Go. h1", 2)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "steps",
    [
        pytest.param(
            [
                (
                    keyboard.KEYSYM_RIGHT,
                    ["e"],
                    helpers.BrailleLine(2, "New heading h1", "New heading h1", "\x00" * 14),
                ),
            ],
            id="by_character",
        ),
        pytest.param(
            [
                (
                    keyboard.KEYSYM_DOWN,
                    ["New paragraph."],
                    helpers.BrailleLine(1, "New paragraph.", "New paragraph.", "\x00" * 14),
                ),
                (
                    keyboard.KEYSYM_UP,
                    ["New heading", "heading 1"],
                    helpers.BrailleLine(1, "New heading h1", "New heading h1", "\x00" * 14),
                ),
            ],
            id="by_line",
        ),
    ],
)
def test_navigation_after_page_content_replaced(
    web_removed_child_recovery: BrowserSession,
    steps: list[tuple[int, list[str], helpers.BrailleLine]],
) -> None:
    """Tests navigation when the page replaces its content before we move."""

    session = web_removed_child_recovery
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "PageSummaryOnLoad", False)
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    spoken, _brailled = helpers.capture(session, wait_async=True, quiescence=0.5, overall=5.0)
    assert spoken == ["Orca Web Removed Child Recovery ready", "document web", "Go.", "heading 1"]

    keyboard.tap_key(keyboard.KEYSYM_F8)
    helpers.capture(session, wait_async=True)

    for keysym, expected_speech, expected_braille in steps:
        keyboard.tap_key(keysym)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected_speech
        assert brailled[-1] == expected_braille
