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

"""Tests line grouping for same-row siblings: block content stays separate, inline flexes merge."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_LINES = [
    (["• Bread"], "• Bread"),
    (["leaving list.", "Cheese"], "Cheese"),
    (["code", "Code one"], "Code one $l"),
    (["Code two"], "Code two $l"),
    (["leaving code.", "After code"], "After code"),
    (
        ["banner", "Home", "image link", "Shop by category", "button"],
        "Home image Shop by category button",
    ),
    (
        [
            "leaving banner.",
            "navigation",
            "Categories",
            "List with 3 items",
            "Motors",
            "link",
            "Expand: Motors",
            "button",
            "Electronics",
            "link",
            "Expand: Electronics",
            "button",
            "Collectibles",
            "link",
            "Expand: Collectibles",
            "button",
        ],
        (
            "Motors Expand: Motors button Electronics Expand: Electronics button "
            "Collectibles Expand: Collectibles button"
        ),
    ),
    (["leaving list.", "leaving navigation.", "The end."], "The end."),
]


@pytest.mark.native_app
def test_block_context_boundaries_stay_on_separate_lines(
    web_block_context: BrowserSession,
) -> None:
    """Tests block content stays separate while flex rows of an image link and toggles group."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    for expected_speech, expected_line in _LINES:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, braille = helpers.capture(session)
        assert spoken == expected_speech
        assert [line.full for line in braille] == [expected_line]


@pytest.mark.native_app
@pytest.mark.parametrize("heading_count", [1, 2], ids=["clip", "clip-path"])
@pytest.mark.parametrize(
    "direction", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["up", "down"]
)
def test_clipped_buttons_share_line_with_links(
    web_block_context: BrowserSession, heading_count: int, direction: int
) -> None:
    """Tests clipped buttons remain on their links' line in both directions."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    for _ in range(heading_count + (direction == keyboard.KEYSYM_UP)):
        keyboard.tap_key(keyboard.KEYSYM_H)
        helpers.capture(session)
    if direction == keyboard.KEYSYM_UP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        helpers.capture(session)

    keyboard.tap_key(direction)
    spoken, braille = helpers.capture(session)
    expected = ["List with 3 items"]
    for name in ("Motors", "Electronics", "Collectibles"):
        expected.extend([name, "link", f"Expand: {name}", "button"])
    assert spoken == expected
    assert braille[-1].full == (
        "Motors Expand: Motors button Electronics Expand: Electronics button "
        "Collectibles Expand: Collectibles button"
    )

    keyboard.tap_key(direction)
    spoken, _ = helpers.capture(session)
    heading = "Clipped buttons" if heading_count == 1 else "Clip-path buttons"
    expected = (
        ["leaving list.", heading, "heading 2"]
        if direction == keyboard.KEYSYM_UP
        else ["leaving list.", f"After {heading.lower()}."]
    )
    assert spoken == expected


@pytest.mark.native_app
@pytest.mark.parametrize(
    "direction", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["up", "down"]
)
def test_floated_text_blocks(web_block_context: BrowserSession, direction: int) -> None:
    """Up and Down read a label and its value together unless the value wraps to the next line."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    for _ in range(2 if direction == keyboard.KEYSYM_DOWN else 1):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_H)
        helpers.capture(session)

    lines = [
        ["Status:", "open"],
        ["Owner:", "Robin"],
        ["Stage:", "draft"],
        ["Priority:"],
        ["high"],
        ["Region:", "West"],
    ]
    for line in reversed(lines) if direction == keyboard.KEYSYM_UP else lines:
        keyboard.tap_key(direction)
        spoken, brailled = helpers.capture(session)
        assert spoken == line
        assert brailled[-1].full == " ".join(line)


@pytest.mark.native_app
def test_word_navigation_in_floated_row(web_block_context: BrowserSession) -> None:
    """Ctrl+Right and Ctrl+Left stop separately on a floated label and its value."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_H)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)

    words = helpers.expected_for_browser(
        session, [["Status"], [":"], ["open"]], firefox=[["Status:"], ["open"]]
    )
    for key, expected_words in (
        (keyboard.KEYSYM_RIGHT, words),
        (keyboard.KEYSYM_LEFT, reversed(words)),
    ):
        for expected in expected_words:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
            assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_word_navigation_across_inline_link(web_block_context: BrowserSession) -> None:
    """Ctrl+Left and Ctrl+Right read sunflower in one step when flower is a link."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_H)
        helpers.capture(session)
    for key, expected in (
        (keyboard.KEYSYM_LEFT, ["today"]),
        (keyboard.KEYSYM_LEFT, ["sun", "flower", "link"]),
        (keyboard.KEYSYM_RIGHT, ["sun", "flower", "link"]),
        (keyboard.KEYSYM_RIGHT, ["today"]),
    ):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_heading_and_editor_stay_on_separate_lines(web_block_context: BrowserSession) -> None:
    """Up and Down read a heading and an editor separately from text alongside them."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_3)
    helpers.capture(session)

    lines = [
        (["Options", "heading 3"], "Options h3"),
        (["Edit options", "link"], "Edit options"),
        (["Comment:"], "Comment:"),
        (["Draft text"], "Draft text $l"),
    ]
    for key, expected in (
        (keyboard.KEYSYM_DOWN, lines[1:]),
        (keyboard.KEYSYM_UP, reversed(lines[:-1])),
    ):
        for speech, braille in expected:
            keyboard.tap_key(key)
            spoken, brailled = helpers.capture(session)
            assert spoken == speech
            assert brailled[-1].full == braille


@pytest.mark.native_app
@pytest.mark.parametrize(
    "direction", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["up", "down"]
)
def test_landmark_whitespace_does_not_add_role(
    web_block_context: BrowserSession, direction: int
) -> None:
    """Tests whitespace between controls does not add the landmark role to braille."""

    session = web_block_context
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    helpers.capture(session)
    if direction == keyboard.KEYSYM_DOWN:
        for _ in range(2):
            keyboard.tap_key(keyboard.KEYSYM_UP)
            helpers.capture(session)

    keyboard.tap_key(direction)
    spoken, braille = helpers.capture(session)
    assert spoken == ["banner", "First", "link", "Next", "button"]
    line = "First\u00a0Next button"
    assert braille[-1] == helpers.BrailleLine(1, line, line, "\xc0" * 5 + "\x00" * 12)
