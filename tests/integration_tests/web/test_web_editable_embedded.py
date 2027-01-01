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

"""Tests navigating and editing a contenteditable region that contains embedded objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_LINK_LINE_MASK = "\x00" * 8 + "\xc0" * 8 + "\x00" * 10


@pytest.mark.native_app
def test_line_navigation_down_and_up(web_editable_embedded: BrowserSession) -> None:
    """Tests reading a contenteditable's lines (one with an embedded link) down then back up."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session, wait_async=True) == (
        ["First line of notes.", "Focus mode"],
        [
            helpers.BrailleLine(
                0, "First line of notes. $l", "First line of notes. $l", "\x00" * 23
            ),
            helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["See ", "the link", "link", " below."],
        [
            helpers.BrailleLine(
                0, "First line of notes. $l", "First line of notes. $l", "\x00" * 23
            ),
            helpers.BrailleLine(
                1, "See  $l the link below. $l", "See  $l the link below. $l", _LINK_LINE_MASK
            ),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Last line of notes."],
        [helpers.BrailleLine(1, "Last line of notes. $l", "Last line of notes. $l", "\x00" * 22)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["See ", "the link", "link", " below."],
        [
            helpers.BrailleLine(
                1, "See  $l the link below. $l", "See  $l the link below. $l", _LINK_LINE_MASK
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["First line of notes."],
        [helpers.BrailleLine(1, "First line of notes. $l", "First line of notes. $l", "\x00" * 23)],
    )


@pytest.mark.native_app
def test_line_navigation_to_headings(web_editable_embedded: BrowserSession) -> None:
    """Tests line navigation to headings with and without braille labels."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    red_oak = (
        ["Red", "link", " oak", "heading 2"],
        [
            helpers.BrailleLine(
                1, "Tree Red oak $l h2", "Red oak $l h2", "\x00" * 5 + "\xc0" * 3 + "\x00" * 10
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == red_oak

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Blue", "heading 2"],
        [helpers.BrailleLine(7, "Color Blue $l h2", "Color Blue $l h2", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == red_oak

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Rose", "link", " bush", "heading 2"],
        [helpers.BrailleLine(1, "Rose bush $l h2", "Rose bush $l h2", "\xc0" * 4 + "\x00" * 11)],
    )


@pytest.mark.native_app
def test_line_navigation_to_inline_elements(web_editable_embedded: BrowserSession) -> None:
    """Tests line navigation in focus mode to lines which start with an inline element."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    for _i in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session)

    link = (["Pick", "link", " one."], "Pick one. $l", "\xc0" * 4 + "\x00" * 8)
    code = (["ls", " works."], "ls $l works. $l", "\x00" * 15)
    links = (
        ["One", "link", "Two", "link", " after."],
        "One  $l Two after. $l",
        "\xc0" * 3 + "\x00" * 5 + "\xc0" * 3 + "\x00" * 10,
    )
    for key, (speech, line, mask) in (
        (keyboard.KEYSYM_DOWN, link),
        (keyboard.KEYSYM_DOWN, code),
        (keyboard.KEYSYM_DOWN, links),
        (keyboard.KEYSYM_UP, code),
        (keyboard.KEYSYM_UP, link),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == (speech, [helpers.BrailleLine(1, line, line, mask)])


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_word_navigation_onto_embedded_link(web_editable_embedded: BrowserSession) -> None:
    """Tests word navigation onto an embedded link in a contenteditable."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session, wait_async=True)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["See "],
        [
            helpers.BrailleLine(
                4, "See  $l the link below. $l", "See  $l the link below. $l", _LINK_LINE_MASK
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["the "],
        [
            helpers.BrailleLine(
                4, "See  $l the link below. $l", "the link below. $l", _LINK_LINE_MASK
            )
        ],
    )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="The caret is reported just past the link rather than at the end of its text",
    raises=AssertionError,
    strict=True,
)
def test_word_navigation_through_embedded_link(web_editable_embedded: BrowserSession) -> None:
    """Tests word navigation through an embedded link in a contenteditable."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session, wait_async=True)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["See "]
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["the "]
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["link"]


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_character_navigation_into_embedded_link(web_editable_embedded: BrowserSession) -> None:
    """Tests character navigation into an embedded link in a contenteditable."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session, wait_async=True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["t"],
        [
            helpers.BrailleLine(
                5, "See  $l the link below. $l", "See  $l the link below. $l", _LINK_LINE_MASK
            )
        ],
    )

    for key, char, cell in (
        (keyboard.KEYSYM_RIGHT, "h", 2),
        (keyboard.KEYSYM_RIGHT, "e", 3),
        (keyboard.KEYSYM_LEFT, "h", 2),
        (keyboard.KEYSYM_RIGHT, "e", 3),
        (keyboard.KEYSYM_RIGHT, " ", 4),
        (keyboard.KEYSYM_RIGHT, "l", 5),
        (keyboard.KEYSYM_RIGHT, "i", 6),
        (keyboard.KEYSYM_RIGHT, "n", 7),
        (keyboard.KEYSYM_RIGHT, "k", 8),
        (keyboard.KEYSYM_RIGHT, "blank", 9),
        (keyboard.KEYSYM_LEFT, "k", 8),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == (
            [char],
            [
                helpers.BrailleLine(
                    cell, "See  $l the link below. $l", "the link below. $l", _LINK_LINE_MASK
                )
            ],
        )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_character_deletion_and_insertion(web_editable_embedded: BrowserSession) -> None:
    """Tests presentation of character deletion and insertion in a contenteditable."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)

    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    assert helpers.capture(session) == (
        ["i"],
        [
            helpers.BrailleLine(
                0, "First line of notes. $l", "First line of notes. $l", "\x00" * 23
            ),
            helpers.BrailleLine(1, "irst line of notes. $l", "irst line of notes. $l", "\x00" * 22),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], ord("f"))
    assert helpers.capture(session) == (
        ["F"],
        [helpers.BrailleLine(2, "First line of notes. $l", "First line of notes. $l", "\x00" * 23)],
    )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_navigation_after_edit_reads_fresh_content(web_editable_embedded: BrowserSession) -> None:
    """Tests that arrowing to an edited line reads its current text rather than a stale cache."""

    session = web_editable_embedded
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["irst line of notes."],
        [helpers.BrailleLine(1, "irst line of notes. $l", "irst line of notes. $l", "\x00" * 22)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], ord("f"))
    helpers.capture(session)


@pytest.mark.native_app
def test_character_navigation_left_to_right(web_editable_embedded: BrowserSession) -> None:
    """Tests Right-arrow character navigation across the editable region, including its link."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    for _ in range(2):  # into the editable region's first line
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)

    stream = "irst line of notes.See the link below.Last line of notes."
    for char in stream:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_character_navigation_right_to_left(web_editable_embedded: BrowserSession) -> None:
    """Tests Left-arrow character navigation back across the editable region, including its link."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    stream = (
        "First line of notes.See the link below.Last line of notes."
        "Pick one.ls works.One Two after.BlueRed oakRose bush"
    )
    for char in reversed(stream):
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_word_navigation_left_to_right(web_editable_embedded: BrowserSession) -> None:
    """Tests Ctrl+Right word navigation across the editable region, including its link."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)

    expected = [
        ["First "],
        ["line "],
        ["of "],
        ["notes"],
        ["."],
        ["See "],
        ["the "],
        ["link"],
        ["below"],
        ["."],
        ["Last "],
        ["line "],
        ["of "],
        ["notes"],
        ["."],
    ]
    # Firefox includes punctuation in the AT-SPI word ranges.
    expected = helpers.expected_for_browser(
        session,
        expected,
        firefox=[
            ["First "],
            ["line "],
            ["of "],
            ["notes."],
            ["See "],
            ["the "],
            ["link"],
            ["below."],
            ["Last "],
            ["line "],
            ["of "],
            ["notes."],
        ],
    )
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        result.append(helpers.speech(session))
    assert result == expected


@pytest.mark.native_app
def test_word_navigation_right_to_left(web_editable_embedded: BrowserSession) -> None:
    """Tests Ctrl+Left word navigation back across the editable region, including its link."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    expected = [
        ["bush"],
        ["Rose"],
        ["oak"],
        ["Red"],
        ["Blue"],
        ["."],
        ["after"],
        ["Two"],
        ["One"],
        ["."],
        ["works"],
        ["ls"],
        ["."],
        ["one"],
        ["Pick"],
        ["."],
        ["notes"],
        ["of "],
        ["line "],
        ["Last "],
        ["."],
        ["below"],
        ["link"],
        ["the "],
        ["See "],
        ["."],
        ["notes"],
        ["of "],
        ["line "],
        ["First "],
    ]
    # Firefox includes punctuation in the AT-SPI word ranges.
    expected = helpers.expected_for_browser(
        session,
        expected,
        firefox=[
            ["bush"],
            ["Rose"],
            ["oak"],
            ["Red"],
            ["Blue"],
            ["after."],
            ["Two"],
            ["One"],
            ["works."],
            ["ls"],
            ["one."],
            ["Pick"],
            ["notes."],
            ["of "],
            ["line "],
            ["Last "],
            ["below."],
            ["link"],
            ["the "],
            ["See "],
            ["notes."],
            ["of "],
            ["line "],
            ["First "],
        ],
    )
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
        result.append(helpers.speech(session))
    assert result == expected


@pytest.mark.native_app
def test_routing_after_link(web_editable_embedded: BrowserSession) -> None:
    """Tests inserting a letter after routing to text following a link."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session, wait_async=True)

    session.orca.press_routing_key(21)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == []
    assert brailled[-1] == helpers.BrailleLine(
        5, "See  $l the link below. $l", " below. $l", _LINK_LINE_MASK
    )

    keyboard.tap_key(keyboard.KEYSYM_X)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["x"]
    assert brailled[-1] == helpers.BrailleLine(
        6, "See  $l the link belxow. $l", " belxow. $l", _LINK_LINE_MASK + "\x00"
    )

    for key, char, cell in (
        (keyboard.KEYSYM_LEFT, "x", 5),
        (keyboard.KEYSYM_RIGHT, "o", 6),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == (
            [char],
            [
                helpers.BrailleLine(
                    cell, "See  $l the link belxow. $l", " belxow. $l", _LINK_LINE_MASK + "\x00"
                )
            ],
        )

    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.capture(session) == (
        ["x"],
        [helpers.BrailleLine(5, "See  $l the link below. $l", " below. $l", _LINK_LINE_MASK)],
    )


@pytest.mark.native_app
def test_space_between_links(web_editable_embedded: BrowserSession) -> None:
    """Tests moving past the space between two links."""

    session = web_editable_embedded
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    for _ in range(5):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session, wait_async=True)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    mask = "\xc0" * 3 + "\x00" * 5 + "\xc0" * 3 + "\x00" * 10
    assert helpers.capture(session) == (
        ["T"],
        [helpers.BrailleLine(2, "One  $l Two after. $l", "  $l Two after. $l", mask)],
    )
