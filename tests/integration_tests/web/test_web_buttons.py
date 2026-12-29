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

"""Tests presentation of buttons in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

_Line = tuple[list[str], str, int]


def _check_keys(session: BrowserSession, key: int, lines: list[_Line]) -> None:
    for expected, full, cursor in lines:
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=key == keyboard.KEYSYM_TAB)
        assert spoken == expected
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)


@pytest.mark.native_app
@pytest.mark.parametrize("sticky", [False, True], ids=["browse", "sticky-browse"])
def test_line_navigation(web_buttons: BrowserSession, sticky: bool) -> None:
    """Tests line navigation through buttons."""

    session = web_buttons
    helpers.reset_web_state(session)
    if sticky:
        session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Browse mode is sticky."]
        assert brailled[-1].full == "Browse mode is sticky."

    details = "One two three four five six seven"
    hours = "Show all of the opening hours"
    lines: list[_Line] = [
        (["Cut", "button", "Copy", "button"], "Cut button Copy button", 1),
        (["Pull", "lever"], "Pull lever", 1),
        (["Settings", "button"], "Settings button", 1),
        (["More", "button", "Opens a menu"], "More button Opens a menu", 1),
        (
            ["Dates", "button", "opens grid", "Folders", "button", "opens tree"],
            "Dates button Folders button",
            1,
        ),
        ([details, "details for Help"], details, 1),
        (["Help", "button", "has details in paragraph"], "Help button", 1),
        (["Open every day", "details for Show all of the opening ..."], "Open every day", 1),
        ([hours, "button", "has details in paragraph"], f"{hours} button", 1),
        (["After buttons"], "After buttons", 1),
        (["Search", "button"], "Search button", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_DOWN, lines)
    _check_keys(session, keyboard.KEYSYM_UP, lines[-2::-1])


@pytest.mark.native_app
def test_only_displayed_text(web_buttons: BrowserSession) -> None:
    """Tests line navigation through buttons when only displayed text is spoken."""

    session = web_buttons
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    lines: list[_Line] = [
        (["Cut", "Copy"], "Cut button Copy button", 1),
        (["Pull"], "Pull lever", 1),
        (["Settings"], "Settings button", 1),
        (["More"], "More button Opens a menu", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_DOWN, lines)


@pytest.mark.native_app
def test_name_change(web_buttons: BrowserSession) -> None:
    """Tests a button whose name changes when it is pressed."""

    session = web_buttons
    helpers.reset_web_state(session)
    for _ in range(9):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
    for name in ("Hide all of the opening hours", "Show all of the opening hours"):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [name]
        assert brailled[-1].full == f"{name} button"


@pytest.mark.native_app
def test_next_and_previous_button(web_buttons: BrowserSession) -> None:
    """Tests moving to the next and previous button."""

    session = web_buttons
    helpers.reset_web_state(session)
    hours = "Show all of the opening hours"
    buttons: list[_Line] = [
        (["Cut", "button"], "Cut button", 1),
        (["Copy", "button"], "Copy button", 1),
        (["Pull", "lever"], "Pull lever", 1),
        (["Settings", "button"], "Settings button", 1),
        (["More", "button", "Opens a menu"], "More button Opens a menu", 1),
        (["Dates", "button", "opens grid"], "Dates button", 1),
        (["Folders", "button", "opens tree"], "Folders button", 1),
        (["Help", "button", "has details in paragraph"], "Help button", 1),
        ([hours, "button", "has details in paragraph"], f"{hours} button", 1),
        (["Search", "button"], "Search button", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_B, [(["b", *x], full, cell) for x, full, cell in buttons])
    for expected, full, cursor in buttons[-2::-1]:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_B)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["B", *expected]
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)


@pytest.mark.native_app
def test_tab(web_buttons: BrowserSession) -> None:
    """Tests Tab and Shift+Tab through buttons, two of which are in a toolbar."""

    session = web_buttons
    helpers.reset_web_state(session)
    more = ["More", "button", "Opens a menu"]
    hours = "Show all of the opening hours"
    lines: list[_Line] = [
        (["Cut", "button", "Focus mode"], "Focus mode", 0),
        (["Copy", "button"], "Copy button", 1),
        (["Pull", "lever", "Browse mode"], "Browse mode", 0),
        (["Settings", "button"], "Settings button", 1),
        (more, "More button Opens a menu", 1),
        (["Dates", "button", "opens grid", "Focus mode"], "Focus mode", 0),
        (["Folders", "button", "opens tree"], "Folders button", 1),
        (["Help", "button", "has details in paragraph", "Browse mode"], "Browse mode", 0),
        ([hours, "button", "has details in paragraph"], f"{hours} button", 1),
        (["Search", "button"], "Search button", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_TAB, lines)
    for expected, full in (
        ([hours, "button", "has details in paragraph"], f"{hours} button"),
        (["Help", "button", "has details in paragraph"], "Help button"),
        (["Folders", "button", "opens tree", "Focus mode"], "Focus mode"),
        (["Dates", "button", "opens grid"], "Dates button"),
        ([*more, "Browse mode"], "Browse mode"),
        (["Settings", "button"], "Settings button"),
        (["Pull", "lever"], "Pull lever"),
        (["Copy", "button", "Focus mode"], "Focus mode"),
        (["Cut", "button"], "Cut button"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_end_of_document(web_buttons: BrowserSession) -> None:
    """Tests moving to the end of a document which ends with a button containing an image."""

    session = web_buttons
    helpers.reset_web_state(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["Search", "button"],
        [helpers.BrailleLine(1, "Search button", "Search button", "\x00" * 13)],
    )

    for key, expected, full in (
        (keyboard.KEYSYM_LEFT, ["s"], "After buttons"),
        (keyboard.KEYSYM_RIGHT, ["Search", "button"], "Search button"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full
