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

"""Tests navigation of ordered, unordered, and nested lists in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_Line = tuple[list[str], str]


# Firefox exposes a space after Produce before the nested list; Chromium omits it.
def _top_to_bottom(session: BrowserSession) -> tuple[_Line, ...]:
    produce = helpers.expected_for_browser(session, "• Produce", firefox="• Produce ")
    return (
        (["List with 3 items", "• Apple"], "• Apple"),
        (["• Bread"], "• Bread"),
        (["• Cheese"], "• Cheese"),
        (["leaving list.", "List with 3 items", "1. Wash"], "1. Wash"),
        (["2. Rinse"], "2. Rinse"),
        (["3. Dry"], "3. Dry"),
        (["leaving list.", "List with 2 items", produce], produce),
        (["List with 2 items Nesting level 1", "◦ Carrot"], "◦ Carrot"),
        (["◦ Onion"], "◦ Onion"),
        (["leaving list.", "List with 2 items", "• Dairy"], "• Dairy"),
        (
            [
                "leaving list.",
                "Description list with 1 term",
                "Tea",
                "description term",
                "(2 values)",
            ],
            "Tea (2 values)",
        ),
        (["A drink", "description value"], "A drink description value"),
        (["A meal", "description value"], "A meal description value"),
        (["leaving list.", "List with 2 items", "5. Fifth"], "5. Fifth"),
        (["6. Sixth"], "6. Sixth"),
        (["leaving list.", "List with 1 item", "a. First letter"], "a. First letter"),
        (["leaving list.", "List with 1 item", "Plain item"], "Plain item"),
        (["leaving list.", "Pets", "List with 2 items", "Dog"], "Dog"),
        (["Cat"], "Cat"),
    )


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom(web_lists: BrowserSession) -> None:
    """Tests Down-arrow caret navigation through the whole page (layout mode on)."""

    session = web_lists
    helpers.reset_web_state(session)

    for expected, full in _top_to_bottom(session):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom_layout_off(web_lists: BrowserSession) -> None:
    """Tests the same Down-arrow navigation with layout mode disabled."""

    session = web_lists
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    for expected, full in _top_to_bottom(session):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full


def _bottom_to_top(session: BrowserSession) -> tuple[_Line, ...]:
    produce = helpers.expected_for_browser(session, "• Produce", firefox="• Produce ")
    return (
        (["Dog"], "Dog"),
        (["leaving list.", "List with 1 item", "Plain item"], "Plain item"),
        (["leaving list.", "List with 1 item", "a. First letter"], "a. First letter"),
        (["leaving list.", "List with 2 items", "6. Sixth"], "6. Sixth"),
        (["5. Fifth"], "5. Fifth"),
        (
            ["leaving list.", "Description list with 1 term", "A meal", "description value"],
            "A meal description value",
        ),
        (["A drink", "description value"], "A drink description value"),
        (["Tea", "description term", "(2 values)"], "Tea (2 values)"),
        (["leaving list.", "List with 2 items", "• Dairy"], "• Dairy"),
        (["List with 2 items Nesting level 1", "◦ Onion"], "◦ Onion"),
        (["◦ Carrot"], "◦ Carrot"),
        (["leaving list.", produce], produce),
        (["leaving list.", "List with 3 items", "3. Dry"], "3. Dry"),
        (["2. Rinse"], "2. Rinse"),
        (["1. Wash"], "1. Wash"),
        (["leaving list.", "List with 3 items", "• Cheese"], "• Cheese"),
        (["• Bread"], "• Bread"),
        (["• Apple"], "• Apple"),
        (["leaving list.", "Grocery lists", "heading 1"], "Grocery lists h1"),
    )


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top(web_lists: BrowserSession) -> None:
    """Tests Up-arrow caret navigation through the whole page (layout mode on)."""

    session = web_lists
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    for expected, full in _bottom_to_top(session):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top_layout_off(web_lists: BrowserSession) -> None:
    """Tests the same Up-arrow navigation with layout mode disabled."""

    session = web_lists
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    helpers.move_to_bottom(session)
    for expected, full in _bottom_to_top(session):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_structural_navigation_by_list(web_lists: BrowserSession) -> None:
    """Tests structural navigation across unordered, ordered, and nested lists."""

    session = web_lists
    helpers.reset_web_state(session)
    produce = helpers.expected_for_browser(session, "• Produce", firefox="• Produce ")

    keyboard.tap_key(keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["l", "List with 3 items", "• Apple"],
        [helpers.BrailleLine(1, "• Apple", "• Apple", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["l", "leaving list.", "List with 3 items", "1. Wash"],
        [helpers.BrailleLine(1, "1. Wash", "1. Wash", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["l", "leaving list.", "List with 2 items", produce],
        [helpers.BrailleLine(1, produce, produce, "\x00" * len(produce))],
    )

    keyboard.tap_key(keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["l", "List with 2 items Nesting level 1", "◦ Carrot"],
        [helpers.BrailleLine(1, "◦ Carrot", "◦ Carrot", "\x00" * 8)],
    )

    for expected, full in (
        (
            ["Description list with 1 term", "Tea", "description term", "(2 values)"],
            "Tea (2 values)",
        ),
        (["List with 2 items", "5. Fifth"], "5. Fifth"),
        (["List with 1 item", "a. First letter"], "a. First letter"),
        (["List with 1 item", "Plain item"], "Plain item"),
        (["Pets", "List with 2 items", "Dog"], "Dog"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_L)
        assert helpers.capture(session) == (
            ["l", "leaving list.", *expected],
            [helpers.BrailleLine(1, full, full, "\x00" * len(full))],
        )

    keyboard.tap_key(keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["l", "Wrapping to top.", "leaving list.", "List with 3 items", "• Apple"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(1, "• Apple", "• Apple", "\x00" * 7),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        [
            "L",
            "Wrapping to bottom.",
            "leaving list.",
            "Pets",
            "List with 2 items",
            "Dog",
        ],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "Dog", "Dog", "\x00" * 3),
        ],
    )

    for expected, full in (
        (["List with 1 item", "Plain item"], "Plain item"),
        (["List with 1 item", "a. First letter"], "a. First letter"),
        (["List with 2 items", "5. Fifth"], "5. Fifth"),
        (
            ["Description list with 1 term", "Tea", "description term", "(2 values)"],
            "Tea (2 values)",
        ),
        (["List with 2 items Nesting level 1", "◦ Carrot"], "◦ Carrot"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
        assert helpers.capture(session) == (
            ["L", "leaving list.", *expected],
            [helpers.BrailleLine(1, full, full, "\x00" * len(full))],
        )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["L", "leaving list.", produce],
        [helpers.BrailleLine(1, produce, produce, "\x00" * len(produce))],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["L", "leaving list.", "List with 3 items", "1. Wash"],
        [helpers.BrailleLine(1, "1. Wash", "1. Wash", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    assert helpers.capture(session) == (
        ["L", "leaving list.", "List with 3 items", "• Apple"],
        [helpers.BrailleLine(1, "• Apple", "• Apple", "\x00" * 7)],
    )


@pytest.mark.native_app
def test_structural_navigation_by_list_item(web_lists: BrowserSession) -> None:
    """Tests structural navigation item-by-item, including into and out of a nested list."""

    session = web_lists
    helpers.reset_web_state(session)
    produce = helpers.expected_for_browser(session, "• Produce", firefox="• Produce ")

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "List with 3 items", "• Apple"],
        [helpers.BrailleLine(1, "• Apple", "• Apple", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "• Bread"],
        [helpers.BrailleLine(1, "• Bread", "• Bread", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "• Cheese"],
        [helpers.BrailleLine(1, "• Cheese", "• Cheese", "\x00" * 8)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "leaving list.", "List with 3 items", "1. Wash"],
        [helpers.BrailleLine(1, "1. Wash", "1. Wash", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "2. Rinse"],
        [helpers.BrailleLine(1, "2. Rinse", "2. Rinse", "\x00" * 8)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "3. Dry"],
        [helpers.BrailleLine(1, "3. Dry", "3. Dry", "\x00" * 6)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "leaving list.", "List with 2 items", produce],
        [helpers.BrailleLine(1, produce, produce, "\x00" * len(produce))],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "List with 2 items Nesting level 1", "◦ Carrot"],
        [helpers.BrailleLine(1, "◦ Carrot", "◦ Carrot", "\x00" * 8)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "◦ Onion"],
        [helpers.BrailleLine(1, "◦ Onion", "◦ Onion", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "leaving list.", "List with 2 items", "• Dairy"],
        [helpers.BrailleLine(1, "• Dairy", "• Dairy", "\x00" * 7)],
    )

    for expected, full in (
        (
            [
                "leaving list.",
                "Description list with 1 term",
                "Tea",
                "description term",
                "(2 values)",
            ],
            "Tea (2 values)",
        ),
        (["leaving list.", "List with 2 items", "5. Fifth"], "5. Fifth"),
        (["6. Sixth"], "6. Sixth"),
        (["leaving list.", "List with 1 item", "a. First letter"], "a. First letter"),
        (["leaving list.", "List with 1 item", "Plain item"], "Plain item"),
        (["leaving list.", "Pets", "List with 2 items", "Dog"], "Dog"),
        (["Cat"], "Cat"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_I)
        assert helpers.capture(session) == (
            ["i", *expected],
            [helpers.BrailleLine(1, full, full, "\x00" * len(full))],
        )

    keyboard.tap_key(keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["i", "Wrapping to top.", "leaving list.", "List with 3 items", "• Apple"],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(1, "• Apple", "• Apple", "\x00" * 7),
        ],
    )

    helpers.reset_web_state(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["I", "Wrapping to bottom.", "Pets", "List with 2 items", "Cat"],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "Cat", "Cat", "\x00" * 3),
        ],
    )

    for expected, full in (
        (["Dog"], "Dog"),
        (["leaving list.", "List with 1 item", "Plain item"], "Plain item"),
        (["leaving list.", "List with 1 item", "a. First letter"], "a. First letter"),
        (["leaving list.", "List with 2 items", "6. Sixth"], "6. Sixth"),
        (["5. Fifth"], "5. Fifth"),
        (
            [
                "leaving list.",
                "Description list with 1 term",
                "Tea",
                "description term",
                "(2 values)",
            ],
            "Tea (2 values)",
        ),
        (["leaving list.", "List with 2 items", "• Dairy"], "• Dairy"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
        assert helpers.capture(session) == (
            ["I", *expected],
            [helpers.BrailleLine(1, full, full, "\x00" * len(full))],
        )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["I", "List with 2 items Nesting level 1", "◦ Onion"],
        [helpers.BrailleLine(1, "◦ Onion", "◦ Onion", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["I", "◦ Carrot"],
        [helpers.BrailleLine(1, "◦ Carrot", "◦ Carrot", "\x00" * 8)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["I", "leaving list.", produce],
        [helpers.BrailleLine(1, produce, produce, "\x00" * len(produce))],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
    assert helpers.capture(session) == (
        ["I", "leaving list.", "List with 3 items", "3. Dry"],
        [helpers.BrailleLine(1, "3. Dry", "3. Dry", "\x00" * 6)],
    )


@pytest.mark.native_app
def test_where_am_i_in_nested_list(web_lists: BrowserSession) -> None:
    """Tests Where Am I in a nested list."""

    session = web_lists
    helpers.reset_web_state(session)
    for _ in range(8):
        keyboard.tap_key(keyboard.KEYSYM_I)
        helpers.capture(session)

    carrot = helpers.BrailleLine(1, "◦ Carrot", "◦ Carrot", "\x00" * 8)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["◦ Carrot", "list item"]
    assert brailled == [carrot]

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER, click_count=2)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["◦ Carrot", "1 of 2"]
    assert brailled[-1] == carrot


@pytest.mark.native_app
def test_say_all_lists(web_lists: BrowserSession) -> None:
    """Tests the utterances Say All speaks for a page of lists, from the top."""

    session = web_lists
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert helpers.speech(session) == [
        "Grocery lists",
        "List with 3 items",
        "• Apple",
        "• Bread",
        "• Cheese",
        "leaving list.",
        "List with 3 items",
        "1. Wash",
        "2. Rinse",
        "3. Dry",
        "leaving list.",
        "List with 2 items",
        helpers.expected_for_browser(session, "• Produce", firefox="• Produce "),
        "List with 2 items",
        "Nesting level 1",
        "◦ Carrot",
        "◦ Onion",
        "leaving list.",
        "List with 2 items",
        "• Dairy",
        "leaving list.",
        "Description list with 1 term",
        "Tea",
        "description term",
        "(2 values)",
        "A drink",
        "description value",
        "A meal",
        "description value",
        "leaving list.",
        "List with 2 items",
        "5. Fifth",
        "6. Sixth",
        "leaving list.",
        "List with 1 item",
        "a. First letter",
        "leaving list.",
        "List with 1 item",
        "Plain item",
        "leaving list.",
        "Pets",
        "List with 2 items",
        "Dog",
        "Cat",
    ]


@pytest.mark.native_app
def test_brief_speech(web_lists: BrowserSession) -> None:
    """Tests line navigation through lists when speech is brief."""

    session = web_lists
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "VerbosityLevel", "brief")
    for expected, full in (
        (["list", "• Apple"], "• Apple"),
        (["• Bread"], "• Bread"),
        (["• Cheese"], "• Cheese"),
        (["leaving list.", "list", "1. Wash"], "1. Wash"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full

    helpers.move_to_bottom(session)
    for expected, full in (
        (["Dog"], "Dog"),
        (["leaving list.", "list", "Plain item"], "Plain item"),
        (["leaving list.", "list", "a. First letter"], "a. First letter"),
        (["leaving list.", "list", "6. Sixth"], "6. Sixth"),
        (["5. Fifth"], "5. Fifth"),
        (
            ["leaving list.", "description list", "A meal", "description value"],
            "A meal description value",
        ),
    ):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full


@pytest.mark.native_app
def test_only_displayed_text(web_lists: BrowserSession) -> None:
    """Tests line navigation through lists when only displayed text is spoken."""

    session = web_lists
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    produce = helpers.expected_for_browser(session, "• Produce", firefox="• Produce ")
    for expected, full in (
        (["• Apple"], "• Apple"),
        (["• Bread"], "• Bread"),
        (["• Cheese"], "• Cheese"),
        (["1. Wash"], "1. Wash"),
        (["2. Rinse"], "2. Rinse"),
        (["3. Dry"], "3. Dry"),
        ([produce], produce),
        (["◦ Carrot"], "◦ Carrot"),
        (["◦ Onion"], "◦ Onion"),
        (["• Dairy"], "• Dairy"),
        (["Tea"], "Tea (2 values)"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full
