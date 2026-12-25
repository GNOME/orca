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

"""Tests single-key structural navigation to each role beyond the heading/link/list set.

Complements test_web_navigation (which covers heading/link/list/form-field on a
basic page). Here the page holds one of every other navigable role: paragraph,
blockquote, button, checkbox, combo box, entry, radio button, separator, table,
links, clickable, image, and a large object.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

_LARGE_OBJECT_TEXT = (
    "This is a sufficiently long paragraph of body text so that it qualifies as a "
    "large object for structural navigation, which targets substantial chunks of "
    "readable prose rather than short fragments or individual controls."
)


def _next(session: BrowserSession, keysym: int) -> list[str]:
    keyboard.tap_key(keysym)
    return helpers.speech(session)


def _previous(session: BrowserSession, keysym: int) -> list[str]:
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keysym)
    return helpers.speech(session)


def _container_start(session: BrowserSession) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_COMMA)
    return helpers.capture(session)


def _container_end(session: BrowserSession) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keyboard.KEYSYM_COMMA)
    return helpers.capture(session)


@pytest.mark.native_app
@helpers.xfail_firefox_native_select()
def test_forward_navigation_by_role(web_structural_navigation: BrowserSession) -> None:
    """Tests forward single-key navigation landing on each role in document order."""

    session = web_structural_navigation
    helpers.move_to_top(session)

    assert _next(session, keyboard.KEYSYM_P) == ["p", "Intro paragraph."]
    assert _next(session, keyboard.KEYSYM_Q) == ["q", "block quote", "Quoted text."]
    assert _next(session, keyboard.KEYSYM_B) == ["b", "leaving blockquote.", "Save", "button"]
    assert _next(session, keyboard.KEYSYM_X) == ["x", "Agree", "check box not checked"]
    # Firefox exposes a popup state without Chromium's explicit haspopup=menu type.
    assert _next(session, keyboard.KEYSYM_C) == [
        "c",
        "Fruit",
        "combo box",
        "Apple",
        helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
    ]
    assert _next(session, keyboard.KEYSYM_E) == ["e", "City", "entry"]
    assert _next(session, keyboard.KEYSYM_R) == ["r", "Option A", "not selected radio button"]
    assert _next(session, keyboard.KEYSYM_S) == ["s", "separator"]
    assert _next(session, keyboard.KEYSYM_T) == [
        "t",
        "table with 2 rows 2 columns",
        "Name",
        "column header",
    ]
    assert _next(session, keyboard.KEYSYM_U) == ["u", "leaving table.", "First link", "link"]
    assert _next(session, keyboard.KEYSYM_A) == ["a", "Clickable region", "clickable"]
    assert _next(session, keyboard.KEYSYM_G) == ["g", "Red square", "image"]
    assert _next(session, keyboard.KEYSYM_O) == ["o", _LARGE_OBJECT_TEXT]


@pytest.mark.native_app
def test_absence_message(web_structural_navigation: BrowserSession) -> None:
    """Tests the absence message for a role the page lacks."""

    session = web_structural_navigation
    helpers.move_to_top(session)
    assert _next(session, keyboard.KEYSYM_L) == ["l", "No more lists."]


@pytest.mark.native_app
def test_wrapping(web_structural_navigation: BrowserSession) -> None:
    """Tests wrap announcements navigating past the last instance of a role, both directions."""

    session = web_structural_navigation

    helpers.move_to_top(session)
    assert _next(session, keyboard.KEYSYM_B) == ["b", "Save", "button"]
    assert _next(session, keyboard.KEYSYM_B) == ["b", "Save all changes", "button"]
    assert _next(session, keyboard.KEYSYM_B) == ["b", "Next slide", "slide control"]
    assert _next(session, keyboard.KEYSYM_B) == ["b", "Wrapping to top.", "Save", "button"]

    helpers.move_to_top(session)
    assert _previous(session, keyboard.KEYSYM_X) == [
        "X",
        "Wrapping to bottom.",
        "Agree",
        "check box not checked",
    ]
    assert _next(session, keyboard.KEYSYM_X) == ["x", "No more check boxes."]
    assert _previous(session, keyboard.KEYSYM_X) == ["X", "No more check boxes."]

    helpers.move_to_top(session)
    assert _previous(session, keyboard.KEYSYM_P) == ["P", "Wrapping to bottom.", _LARGE_OBJECT_TEXT]

    helpers.move_to_top(session)
    assert _previous(session, keyboard.KEYSYM_U) == [
        "U",
        "Wrapping to bottom.",
        "Second link",
        "link",
    ]


@pytest.mark.native_app
def test_cycle_navigation_mode(web_structural_navigation: BrowserSession) -> None:
    """Tests Orca+z cycling from document mode through GUI and off and back to document."""

    session = web_structural_navigation
    helpers.move_to_top(session)

    try:
        session.orca.press_orca_key(keyboard.KEYSYM_Z)
        assert helpers.speech(session) == ["GUI mode"]
        session.orca.press_orca_key(keyboard.KEYSYM_Z)
        assert helpers.speech(session) == ["Structural navigation disabled"]
    finally:
        session.orca.press_orca_key(keyboard.KEYSYM_Z)
        assert helpers.speech(session) == ["Document mode"]


@pytest.mark.native_app
def test_no_wrapping_when_disabled(web_structural_navigation: BrowserSession) -> None:
    """Tests boundary messages replace wrapping when navigation wrapping is off."""

    session = web_structural_navigation
    session.orca.set("StructuralNavigator", "NavigationWraps", False)
    try:
        helpers.move_to_top(session)
        assert _next(session, keyboard.KEYSYM_B) == ["b", "Save", "button"]
        assert _next(session, keyboard.KEYSYM_B) == ["b", "Save all changes", "button"]
        assert _next(session, keyboard.KEYSYM_B) == ["b", "Next slide", "slide control"]
        assert _next(session, keyboard.KEYSYM_B) == ["b", "No more buttons."]

        helpers.move_to_top(session)
        assert _previous(session, keyboard.KEYSYM_P) == ["P", "No more paragraphs."]
    finally:
        session.orca.set("StructuralNavigator", "NavigationWraps", True)


@pytest.mark.native_app
def test_table_container_start_and_end(web_structural_navigation: BrowserSession) -> None:
    """Tests container start/end from inside the table."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_T)
    assert helpers.capture(session) == (
        ["t", "table with 2 rows 2 columns", "Name", "column header"],
        [helpers.BrailleLine(1, "Name", "Name", "\x00" * 4)],
    )

    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Ada", "Row 2, column 1."],
        [helpers.BrailleLine(1, "Ada", "Ada", "\x00" * 3)],
    )

    assert _container_start(session) == (
        ["<", "Name", "column header", "Age", "column header", "column 2"],
        [helpers.BrailleLine(1, "Name Age", "Name Age", "\x00" * 8)],
    )

    assert _container_end(session) == (
        [",", "leaving table.", "First link", "link"],
        [helpers.BrailleLine(1, "First link", "First link", "\xc0" * 10)],
    )


@pytest.mark.native_app
def test_blockquote_container_start_and_end(web_structural_navigation: BrowserSession) -> None:
    """Tests container start/end from inside the blockquote."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_Q)
    assert helpers.capture(session) == (
        ["q", "block quote", "Quoted text."],
        [
            helpers.BrailleLine(
                1, "Quoted text. block quote", "Quoted text. block quote", "\x00" * 24
            )
        ],
    )

    assert _container_start(session) == (
        ["<", "Quoted text."],
        [
            helpers.BrailleLine(
                1, "Quoted text. block quote", "Quoted text. block quote", "\x00" * 24
            )
        ],
    )

    assert _container_end(session) == (
        [",", "leaving blockquote.", "Save", "button"],
        [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)],
    )


@pytest.mark.native_app
def test_container_start_not_in_a_container(web_structural_navigation: BrowserSession) -> None:
    """Tests the absence message when the caret is on the heading, not in a large container."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    helpers.move_to_top(session)

    assert _container_start(session) == (
        ["<", "Not in a container."],
        [helpers.BrailleLine(0, "Not in a container.", "Not in a container.", "\x00" * 19)],
    )


@pytest.mark.native_app
def test_navigation_turned_off(web_structural_navigation: BrowserSession) -> None:
    """Tests disabling and re-enabling structural navigation."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    session.orca.set("StructuralNavigator", "IsEnabled", False)
    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (["b"], [])

    session.orca.set("StructuralNavigator", "IsEnabled", True)
    keyboard.tap_key(keyboard.KEYSYM_B)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["b", "Save", "button"]
    assert brailled == [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)]


@pytest.mark.native_app
def test_page_content_not_in_gui_mode(web_structural_navigation: BrowserSession) -> None:
    """Finds the next heading in document mode and skips page content in GUI mode."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    assert _next(session, keyboard.KEYSYM_P) == ["p", "Intro paragraph."]
    heading = "Structural navigation h1"
    keyboard.tap_key(keyboard.KEYSYM_H)
    assert helpers.capture(session) == (
        ["h", "Wrapping to top.", "Structural navigation", "heading 1"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(1, heading, heading, "\x00" * len(heading)),
        ],
    )

    assert _next(session, keyboard.KEYSYM_P) == ["p", "Intro paragraph."]
    session.orca.press_orca_key(keyboard.KEYSYM_Z)
    try:
        spoken, brailled = helpers.capture(session)
        assert spoken == ["GUI mode"]
        assert brailled[-1].full == "GUI mode"
        for key, name in (
            (keyboard.KEYSYM_Q, "blockquotes"),
            (keyboard.KEYSYM_X, "check boxes"),
            (keyboard.KEYSYM_H, "headings"),
            (keyboard.KEYSYM_P, "paragraphs"),
            (keyboard.KEYSYM_R, "radio buttons"),
            (keyboard.KEYSYM_U, "unvisited links"),
            (keyboard.KEYSYM_K, "links"),
            (keyboard.KEYSYM_T, "tables"),
            (keyboard.KEYSYM_O, "large objects"),
        ):
            keyboard.tap_key(key)
            spoken, brailled = helpers.capture(session)
            message = f"No more {name}."
            assert spoken == [chr(key), message]
            assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))
    finally:
        for message in ("Structural navigation disabled", "Document mode"):
            session.orca.press_orca_key(keyboard.KEYSYM_Z)
            spoken, brailled = helpers.capture(session)
            assert spoken == [message]
            assert brailled[-1].full == message


@pytest.mark.native_app
def test_navigation_without_presentation(web_structural_navigation: BrowserSession) -> None:
    """Tests moving without presenting the new location."""

    session = web_structural_navigation
    helpers.reset_web_state(session)
    for command, speech, braille in (
        ("NextButton", ["Save", "button"], "Save button"),
        ("NextLink", ["https link First link", "different site"], "First link"),
    ):
        session.orca.call("StructuralNavigator", command, False)
        assert helpers.capture(session) == ([], [])
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled[-1].full == braille
