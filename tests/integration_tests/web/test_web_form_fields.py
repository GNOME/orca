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

"""Tests presentation and structural navigation of form fields on a web page."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _where_am_i(session: BrowserSession) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    return helpers.capture(session)


# Keep first: after the later form-field tests, Say All starts mid-document instead of
# at the top (root cause not yet pinned down).
@pytest.mark.native_app
@helpers.xfail_firefox_native_select()
def test_say_all_over_form_fields(web_form_fields: BrowserSession) -> None:
    """Tests the utterances Say All speaks for a page of form controls, from the top."""

    session = web_form_fields
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    session.reader.wait_for_speech("switch", timeout=30.0, consume=False)
    assert helpers.speech(session) == [
        "Form fields",
        "Name",
        "entry",
        "Jane Doe",
        "Bio",
        "multi-line entry",
        "First line of bio. ",
        "Second sentence here.",
        "Search",
        "editable combo box",
        "foo bar baz",
        "opens listbox",
        "Fruit",
        "combo box",
        "Apple",
        # Firefox exposes HAS_POPUP without a type; Chromium also exposes haspopup=menu.
        helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
        "Preferred contact",
        "combo box",
        "Email",
        "opens listbox",
        "Subscribe",
        "check box",
        "not checked",
        "All topics",
        "check box",
        "partially checked",
        "News",
        "check box",
        "checked",
        "Events",
        "check box",
        "not checked",
        "Red color",
        "not selected",
        "radio button",
        "Green color",
        "not selected",
        "radio button",
        "Blue color",
        "not selected",
        "radio button",
        "leaving panel.",
        "Seat",
        "panel",
        "Aisle",
        "not selected",
        "radio button",
        "Middle",
        "not selected",
        "radio button",
        "Window",
        "not selected",
        "radio button",
        "Quantity",
        "spin button",
        "3",
        "Submit",
        "button",
        "Mute",
        "toggle button",
        "not pressed",
        "Wi-Fi",
        "off",
        "switch",
    ]


@pytest.mark.native_app
@helpers.xfail_firefox_native_select()
def test_structural_navigation_by_form_field(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by form field across every field type."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Name", "entry", "Jane Doe"],
        [helpers.BrailleLine(6, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Bio", "multi-line entry", "First line of bio. "],
        [
            helpers.BrailleLine(
                5, "Bio First line of bio.  $l", "Bio First line of bio.  $l", "\x00" * 26
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        [
            "f",
            "Fruit",
            "combo box",
            "Apple",
            helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
        ],
        [helpers.BrailleLine(7, "Fruit Apple combo box", "Fruit Apple combo box", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Preferred contact", "combo box", "Email", "opens listbox"],
        [
            helpers.BrailleLine(
                19,
                "Preferred contact Email combo box",
                "Preferred contact Email combo bo",
                "\x00" * 33,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Subscribe", "check box not checked"],
        [helpers.BrailleLine(1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "All topics", "check box partially checked"],
        [
            helpers.BrailleLine(
                1, "<-> All topics check box", "<-> All topics check box", "\x00" * 24
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "News", "check box checked"],
        [helpers.BrailleLine(1, "<x> News check box", "<x> News check box", "\x00" * 18)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Events", "check box not checked"],
        [helpers.BrailleLine(1, "< > Events check box", "< > Events check box", "\x00" * 20)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Pick a color", "panel", "Red color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Green color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Green color radio button",
                "& y Green color radio button",
                "\x00" * 41,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Blue color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Blue color radio button",
                "& y Blue color radio button",
                "\x00" * 40,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "leaving panel.", "Seat", "panel", "Aisle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Aisle radio button", "& y Aisle radio button", "\x00" * 27
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Middle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Middle radio button", "& y Middle radio button", "\x00" * 28
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Window", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Window radio button", "& y Window radio button", "\x00" * 28
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "leaving panel.", "Quantity", "spin button", "3"],
        [helpers.BrailleLine(10, "Quantity 3 $l", "Quantity 3 $l", "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Submit", "button"],
        [helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Mute", "toggle button not pressed"],
        [helpers.BrailleLine(1, "& y Mute toggle button", "& y Mute toggle button", "\x00" * 22)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Wi-Fi", "off switch"],
        [helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["f", "Wrapping to top.", "Name", "entry", "Jane Doe"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(6, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 16),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["F", "Wrapping to bottom.", "Wi-Fi", "off switch"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F)
    assert helpers.capture(session) == (
        ["F", "Mute", "toggle button not pressed"],
        [helpers.BrailleLine(1, "& y Mute toggle button", "& y Mute toggle button", "\x00" * 22)],
    )


@pytest.mark.native_app
def test_structural_navigation_by_entry(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by entry, which includes the spin button."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["e", "Name", "entry", "Jane Doe"],
        [helpers.BrailleLine(6, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["e", "Bio", "multi-line entry", "First line of bio. "],
        [
            helpers.BrailleLine(
                5, "Bio First line of bio.  $l", "Bio First line of bio.  $l", "\x00" * 26
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["e", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["e", "Quantity", "spin button", "3"],
        [helpers.BrailleLine(10, "Quantity 3 $l", "Quantity 3 $l", "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["e", "Wrapping to top.", "Name", "entry", "Jane Doe"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(6, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 16),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["E", "Wrapping to bottom.", "Quantity", "spin button", "3"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(10, "Quantity 3 $l", "Quantity 3 $l", "\x00" * 13),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_E)
    assert helpers.capture(session) == (
        ["E", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )


@pytest.mark.native_app
def test_structural_navigation_by_checkbox(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by checkbox, including the wrap announcement."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["x", "Subscribe", "check box not checked"],
        [helpers.BrailleLine(1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23)],
    )

    keyboard.tap_key(keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["x", "All topics", "check box partially checked"],
        [
            helpers.BrailleLine(
                1, "<-> All topics check box", "<-> All topics check box", "\x00" * 24
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["x", "News", "check box checked"],
        [helpers.BrailleLine(1, "<x> News check box", "<x> News check box", "\x00" * 18)],
    )

    keyboard.tap_key(keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["x", "Events", "check box not checked"],
        [helpers.BrailleLine(1, "< > Events check box", "< > Events check box", "\x00" * 20)],
    )

    keyboard.tap_key(keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["x", "Wrapping to top.", "Subscribe", "check box not checked"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(
                1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23
            ),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_X)
    assert helpers.capture(session) == (
        ["X", "Wrapping to bottom.", "Events", "check box not checked"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "< > Events check box", "< > Events check box", "\x00" * 20),
        ],
    )


@pytest.mark.native_app
def test_structural_navigation_by_radio_button(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by radio button, including the wrap announcement."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "Pick a color", "panel", "Red color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "Green color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Green color radio button",
                "& y Green color radio button",
                "\x00" * 41,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "Blue color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Blue color radio button",
                "& y Blue color radio button",
                "\x00" * 40,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "leaving panel.", "Seat", "panel", "Aisle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Aisle radio button", "& y Aisle radio button", "\x00" * 27
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "Middle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Middle radio button", "& y Middle radio button", "\x00" * 28
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["r", "Window", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Window radio button", "& y Window radio button", "\x00" * 28
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        [
            "r",
            "Wrapping to top.",
            "leaving panel.",
            "Pick a color",
            "panel",
            "Red color",
            "not selected radio button",
        ],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            ),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        [
            "R",
            "Wrapping to bottom.",
            "leaving panel.",
            "Seat",
            "panel",
            "Window",
            "not selected radio button",
        ],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(
                1, "Seat & y Window radio button", "& y Window radio button", "\x00" * 28
            ),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["R", "Middle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Middle radio button", "& y Middle radio button", "\x00" * 28
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["R", "Aisle", "not selected radio button"],
        [
            helpers.BrailleLine(
                1, "Seat & y Aisle radio button", "& y Aisle radio button", "\x00" * 27
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_R)
    assert helpers.capture(session) == (
        ["R", "leaving panel.", "Pick a color", "panel", "Blue color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Blue color radio button",
                "& y Blue color radio button",
                "\x00" * 40,
            )
        ],
    )


@pytest.mark.native_app
def test_structural_navigation_by_button(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by button, including toggle button and switch."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["b", "Submit", "button"],
        [helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["b", "Mute", "toggle button not pressed"],
        [helpers.BrailleLine(1, "& y Mute toggle button", "& y Mute toggle button", "\x00" * 22)],
    )

    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["b", "Wi-Fi", "off switch"],
        [helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["b", "Wrapping to top.", "Submit", "button"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["B", "Wrapping to bottom.", "Wi-Fi", "off switch"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "& y Wi-Fi switch", "& y Wi-Fi switch", "\x00" * 16),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_B)
    assert helpers.capture(session) == (
        ["B", "Mute", "toggle button not pressed"],
        [helpers.BrailleLine(1, "& y Mute toggle button", "& y Mute toggle button", "\x00" * 22)],
    )


@pytest.mark.native_app
@helpers.xfail_firefox_native_select()
def test_structural_navigation_by_combo_box(web_form_fields: BrowserSession) -> None:
    """Tests structural navigation by combo box across the editable and select variants."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        ["c", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        [
            "c",
            "Fruit",
            "combo box",
            "Apple",
            helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
        ],
        [helpers.BrailleLine(7, "Fruit Apple combo box", "Fruit Apple combo box", "\x00" * 21)],
    )

    keyboard.tap_key(keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        ["c", "Preferred contact", "combo box", "Email", "opens listbox"],
        [
            helpers.BrailleLine(
                19,
                "Preferred contact Email combo box",
                "Preferred contact Email combo bo",
                "\x00" * 33,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        ["c", "Wrapping to top.", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        ["C", "Wrapping to bottom.", "Preferred contact", "combo box", "Email", "opens listbox"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(
                19,
                "Preferred contact Email combo box",
                "Preferred contact Email combo bo",
                "\x00" * 33,
            ),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        [
            "C",
            "Fruit",
            "combo box",
            "Apple",
            helpers.expected_for_browser(session, "opens menu", firefox="opens popup"),
        ],
        [helpers.BrailleLine(7, "Fruit Apple combo box", "Fruit Apple combo box", "\x00" * 21)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_C)
    assert helpers.capture(session) == (
        ["C", "Search", "editable combo box", "foo bar baz", "opens listbox"],
        [helpers.BrailleLine(8, "Search foo bar baz $l", "Search foo bar baz $l", "\x00" * 21)],
    )


@pytest.mark.native_app
def test_fieldset_legend_role_only_on_entry(web_form_fields: BrowserSession) -> None:
    """The group's role is announced when entering via the legend, but not when revisited."""

    session = web_form_fields
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_R)
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Pick a color"],
        [helpers.BrailleLine(1, "Pick a color", "Pick a color", "\x00" * 12)],
    )


@pytest.mark.native_app
# Firefox 156 includes the entry label in Where Am I.
@pytest.mark.skipif(
    version_helpers.firefox_is_older_than_build(157, 0), reason="Needs Firefox 157 or later"
)
@helpers.xfail_firefox_native_select()
def test_where_am_i_on_form_controls(web_form_fields: BrowserSession) -> None:
    """Tests Where Am I on entry, combo box, checkbox, radio button, and button."""

    session = web_form_fields
    helpers.reset_web_state(session)

    helpers.tab_and_swallow_presentation(session)
    assert _where_am_i(session) == (
        ["entry", "Jane Doe", "selected"],
        [
            helpers.BrailleLine(
                14, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 5 + "\xc0" * 8 + "\x00" * 3
            ),
            helpers.BrailleLine(
                14, "Name Jane Doe $l", "Name Jane Doe $l", "\x00" * 5 + "\xc0" * 8 + "\x00" * 3
            ),
        ],
    )

    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    assert _where_am_i(session) == (
        ["Fruit", "combo box", "Apple"],
        [helpers.BrailleLine(7, "Fruit Apple combo box", "Fruit Apple combo box", "\x00" * 21)],
    )

    for _ in range(2):
        helpers.tab_and_swallow_presentation(session)
    assert _where_am_i(session) == (
        ["Subscribe", "check box not checked"],
        [
            helpers.BrailleLine(
                1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23
            ),
            helpers.BrailleLine(
                1, "< > Subscribe check box", "< > Subscribe check box", "\x00" * 23
            ),
        ],
    )

    for _ in range(4):
        helpers.tab_and_swallow_presentation(session)
    assert _where_am_i(session) == (
        ["Pick a color", "Red color", "not selected radio button"],
        [
            helpers.BrailleLine(
                1,
                "Pick a color & y Red color radio button",
                "& y Red color radio button",
                "\x00" * 39,
            )
        ],
    )

    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    spoken, brailled = _where_am_i(session)
    assert spoken == ["Submit", "button"]
    expected_line = helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13)
    assert brailled in ([expected_line], [expected_line, expected_line])


@pytest.mark.native_app
# Firefox 156's caret/Tab failure depends on the preceding Where Am I test running.
@pytest.mark.skipif(
    version_helpers.firefox_is_older_than_build(157, 0), reason="Needs Firefox 157 or later"
)
@helpers.xfail_firefox_caret_tab()
@pytest.mark.xfail(
    browser.selected_browser() == "firefox"
    and not version_helpers.firefox_is_older_than_build(162, 20261110053316),
    reason="Firefox does not expose position and set size for collapsed native select elements: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=1732284",
    raises=AssertionError,
    strict=True,
)
def test_position_in_set_when_arrowing_a_combo_box(web_form_fields: BrowserSession) -> None:
    """Tests position in set when arrowing a combo box."""

    session = web_form_fields
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    for _ in range(4):
        helpers.tab_and_swallow_presentation(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session, wait_async=True, quiescence=0.1) == (
        ["Banana", "2 of 3"],
        [helpers.BrailleLine(7, "Fruit Banana combo box", "Fruit Banana combo box", "\x00" * 22)],
    ), (
        "Late output after the failed capture: "
        f"{helpers.capture(session, wait_async=True, overall=3.0)!r}"
        if session.browser == "chromium"
        else ""
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session, wait_async=True, quiescence=0.1) == (
        ["Cherry", "3 of 3"],
        [helpers.BrailleLine(7, "Fruit Cherry combo box", "Fruit Cherry combo box", "\x00" * 22)],
    )

    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)


@pytest.mark.native_app
@pytest.mark.parametrize("click_count", [1, 2], ids=["basic", "detailed"])
# Firefox 156 unexpectedly passes the caret/Tab known failures in this test sequence.
@pytest.mark.skipif(
    version_helpers.firefox_is_older_than_build(157, 0), reason="Needs Firefox 157 or later"
)
@helpers.xfail_firefox_caret_tab()
def test_where_am_i_on_noneditable_combo_box(
    web_form_fields: BrowserSession, click_count: int
) -> None:
    """Tests that a noneditable combobox presents its value separately from its label."""

    session = web_form_fields
    helpers.reset_web_state(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_C)
        helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER, click_count=click_count)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Preferred contact", "combo box", "Email"]
    assert brailled[-1] == helpers.BrailleLine(
        19,
        "Preferred contact Email combo box",
        "Preferred contact Email combo bo",
        "\x00" * 33,
    )
