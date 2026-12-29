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

# pylint: disable=too-many-statements
"""Tests Tab landings (incl. focus-mode entry/exit) and state changes per form control."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("verbosity", "role"), [("brief", "entry"), ("verbose", "multi-line entry")]
)
def test_tab_to_text_fields(web_form_fields: BrowserSession, verbosity: str, role: str) -> None:
    """Tabs through a single-line input and a textarea at both verbosity levels."""

    session = web_form_fields
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "VerbosityLevel", verbosity)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Name", "entry", "Jane Doe", "selected", "Focus mode"]
    assert [line.full for line in brailled[-2:]] == ["Name Jane Doe $l", "Focus mode"]
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Bio", role, "First line of bio. "]
    assert brailled[-1] == helpers.BrailleLine(
        5, "Bio First line of bio.  $l", "Bio First line of bio.  $l", "\x00" * 26
    )


@pytest.mark.native_app
def test_only_displayed_text(web_form_fields: BrowserSession) -> None:
    """Tests Tab through form controls when only displayed text is spoken."""

    session = web_form_fields
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    for key, expected, full in (
        (keyboard.KEYSYM_TAB, ["Name Jane Doe"], "Focus mode"),
        (keyboard.KEYSYM_TAB, ["Bio First line of bio. "], "Bio First line of bio.  $l"),
        (keyboard.KEYSYM_TAB, ["Search foo bar baz"], "Search foo bar baz $l"),
        (keyboard.KEYSYM_TAB, ["Fruit Apple"], "Fruit Apple combo box"),
        (keyboard.KEYSYM_TAB, ["Preferred contact Email"], "Preferred contact Email combo box"),
        (keyboard.KEYSYM_TAB, ["Subscribe"], "Browse mode"),
        (keyboard.KEYSYM_TAB, ["All topics"], "<-> All topics check box"),
        (keyboard.KEYSYM_TAB, ["News"], "<x> News check box"),
        (keyboard.KEYSYM_TAB, ["Events"], "< > Events check box"),
        (keyboard.KEYSYM_TAB, ["Red color"], "Pick a color & y Red color radio button"),
        (keyboard.KEYSYM_TAB, ["Aisle"], "Seat & y Aisle radio button"),
        (keyboard.KEYSYM_TAB, ["Quantity 3"], "Focus mode"),
        (keyboard.KEYSYM_TAB, ["Submit"], "Browse mode"),
        (keyboard.KEYSYM_TAB, ["Mute"], "& y Mute toggle button"),
        (keyboard.KEYSYM_TAB, ["Wi-Fi"], "& y Wi-Fi switch"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_state_changes_with_only_displayed_text(web_form_fields: BrowserSession) -> None:
    """Tests checking and unchecking a check box when only displayed text is spoken."""

    session = web_form_fields
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    for _ in range(6):
        helpers.tab_and_swallow_presentation(session)
    for full in ("<x> Subscribe check box", "< > Subscribe check box"):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == []
        assert brailled[-1].full == full


@pytest.mark.native_app
@helpers.xfail_firefox_native_select()
def test_tab_navigation_and_state_changes(web_form_fields: BrowserSession) -> None:
    """Tests Tab landings (incl. focus-mode entry/exit) and state changes per form control."""

    session = web_form_fields
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Name", "entry", "Jane Doe", "selected", "Focus mode"],
        [
            helpers.BrailleLine(
                14,
                "Name Jane Doe $l",
                "Name Jane Doe $l",
                "\x00" * 5 + "\xc0" * 8 + "\x00" * 3,
            ),
            helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10),
        ],
    )

    # Tabbing away repaints the Name line before the Bio line, and whether that repaint still
    # shows Jane Doe as selected depends on whether Chromium has cleared the entry's selection
    # yet: the mask comes from a live AXText.get_selected_ranges() call at paint time, so both
    # outcomes are correct. Assert the braille the display lands on.
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Bio", "multi-line entry", "First line of bio. "]
    assert brailled[-1] == helpers.BrailleLine(
        5,
        "Bio First line of bio.  $l",
        "Bio First line of bio.  $l",
        "\x00" * 26,
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    # Firefox exposes a popup state without Chromium's explicit menu popup type.
    assert helpers.capture(session) == (
        [
            "Fruit",
            "combo box",
            "Apple",
            helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
        ],
        [helpers.BrailleLine(7, "Fruit Apple combo box", "Fruit Apple combo box", "\x00" * 21)],
    )

    for key, value in (
        (keyboard.KEYSYM_DOWN, "Banana"),
        (keyboard.KEYSYM_DOWN, "Cherry"),
        (keyboard.KEYSYM_UP, "Banana"),
        (keyboard.KEYSYM_UP, "Apple"),
    ):
        keyboard.tap_key(key)
        text = f"Fruit {value} combo box"
        assert helpers.capture(session) == (
            [value],
            [helpers.BrailleLine(7, text, text, "\x00" * len(text))],
        )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Preferred contact", "combo box", "Email", "opens listbox"],
        [
            helpers.BrailleLine(
                19,
                "Preferred contact Email combo box",
                "Preferred contact Email combo bo",
                "\x00" * 33,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Subscribe", "check box not checked", "Browse mode"],
        [
            helpers.BrailleLine(
                1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23
            ),
            helpers.BrailleLine(0, "Browse mode", "Browse mode", "\x00" * 11),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["checked"],
        [
            helpers.BrailleLine(
                1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23
            ),
            helpers.BrailleLine(
                1, "<x> Subscribe check box", "<x> Subscribe check box", "\x00" * 23
            ),
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["not checked"],
        [helpers.BrailleLine(1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["All topics", "check box partially checked"],
        [
            helpers.BrailleLine(
                1, "<-> All topics check box", "<-> All topics check box", "\x00" * 24
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["checked"],
        [
            helpers.BrailleLine(
                1, "<x> All topics check box", "<x> All topics check box", "\x00" * 24
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["not checked"],
        [
            helpers.BrailleLine(
                1, "< > All topics check box", "< > All topics check box", "\x00" * 24
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["News", "check box not checked"],
        [helpers.BrailleLine(1, "< > News check box", "< > News check box", "\x00" * 18)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Events", "check box not checked"],
        [helpers.BrailleLine(1, "< > Events check box", "< > Events check box", "\x00" * 20)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Pick a color", "panel", "Red color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            ),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["leaving panel.", "Seat", "panel", "Aisle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Aisle radio button", "& y Aisle radio button", "\x00" * 27
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["leaving panel.", "Quantity", "spin button", "3", "Focus mode"],
        [
            helpers.BrailleLine(
                11,
                "Quantity 3 $l",
                "Quantity 3 $l",
                "\x00" * 9 + "\xc0" + "\x00" * 3,
            ),
            helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10),
        ],
    )

    # The prior value is repainted before the new one, and whether it still shows as selected
    # depends on Chromium's timing, same as the Name line above.
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["4"]
    assert brailled[-1] == helpers.BrailleLine(11, "Quantity 4 $l", "Quantity 4 $l", "\x00" * 13)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["3"]
    assert brailled[-1] == helpers.BrailleLine(11, "Quantity 3 $l", "Quantity 3 $l", "\x00" * 13)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Submit", "button", "Browse mode"],
        [
            helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13),
            helpers.BrailleLine(0, "Browse mode", "Browse mode", "\x00" * 11),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Mute", "toggle button not pressed"],
        [
            helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13),
            helpers.BrailleLine(
                1,
                "& y Mute toggle button",
                "& y Mute toggle button",
                "\x00" * 22,
            ),
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["pressed"],
        [helpers.BrailleLine(1, "&=y Mute toggle button", "&=y Mute toggle button", "\x00" * 22)],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["not pressed"],
        [helpers.BrailleLine(1, "& y Mute toggle button", "& y Mute toggle button", "\x00" * 22)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Wi-Fi", "off switch"],
        [helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16)],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["on"],
        [helpers.BrailleLine(1, "&=y Wi-Fi switch", "&=y Wi-Fi switch", "\x00" * 16)],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["off"],
        [helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16)],
    )


@pytest.mark.native_app
def test_arrowing_a_native_radio_group_in_browse_mode(
    web_form_fields: BrowserSession,
) -> None:
    """Tests arrowing through a native radio group in browse mode."""

    session = web_form_fields
    helpers.reset_web_state(session)
    for _ in range(10):
        helpers.tab_and_swallow_presentation(session)

    # The arrow keys are Orca's caret navigation here, so the browser never sees them
    # and no radio button is selected.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Green color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Green color radio button",
                "& y Green color radio button",
                "\x00" * 41,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Red color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            )
        ],
    )


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_arrowing_an_aria_radio_group_in_focus_mode(
    web_form_fields: BrowserSession,
) -> None:
    """Tests arrowing through an ARIA radio group in focus mode."""

    session = web_form_fields
    helpers.reset_web_state(session)
    for _ in range(11):
        helpers.tab_and_swallow_presentation(session)

    session.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.speech(session) == ["Focus mode"]

    # In focus mode the arrow keys reach the page, so the group selects as it moves.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session)[0] == ["Middle", "selected radio button"]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Window", "selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat &=y Window radio button", "&=y Window radio button", "\x00" * 28
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Middle", "selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat &=y Middle radio button", "&=y Middle radio button", "\x00" * 28
            )
        ],
    )
