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

"""Tests navigation and selection within image maps and SVGs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _move_before_image(session: BrowserSession, section: int) -> None:
    helpers.reset_web_state(session)
    for _ in range(section):
        keyboard.tap_key(keyboard.KEYSYM_H)
        helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_P)
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.speech(session)


# Image-map links are still skipped after AT-SPI caret setting in Nightly builds
# containing the fix for Mozilla bug 2076648. Investigate this case separately.
@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Firefox skips image-map links on Tab after AT-SPI caret setting",
    raises=AssertionError,
    strict=True,
)
def test_tab_navigation_reaches_image_descendants(web_image_descendants: BrowserSession) -> None:
    """Tests Tab and Shift+Tab reach image-map links and SVG controls."""

    session = web_image_descendants
    helpers.reset_web_state(session)
    expected = [
        ("North link", helpers.BrailleLine(1, "North", "North", "\xc0" * 5)),
        ("South link", helpers.BrailleLine(1, "South", "South", "\xc0" * 5)),
        ("Open link", helpers.BrailleLine(1, "Open", "Open", "\xc0" * 4)),
        ("Close button", helpers.BrailleLine(1, "Close button", "Close button", "\x00" * 12)),
    ]
    for spoken, braille in expected:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        actual_spoken, actual_braille = helpers.capture(session)
        assert " ".join(actual_spoken) == spoken
        assert actual_braille[-1] == braille
    for spoken, braille in reversed(expected[:-1]):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        actual_spoken, actual_braille = helpers.capture(session)
        assert " ".join(actual_spoken) == spoken
        assert actual_braille[-1] == braille


# Gecko maps DIAGRAM (SVG) and IMAGE_MAP to ATK_ROLE_IMAGE:
# Image-map mapping bug: https://bugzilla.mozilla.org/show_bug.cgi?id=2080150
# HTML-AAM's missing image-map role mapping: https://github.com/w3c/html-aam/issues/614
# The graphics-document mapping specifies DOCUMENT_FRAME:
# https://www.w3.org/TR/graphics-aam-1.0/#role-map-graphics-document
# SVG mapping bug: https://bugzilla.mozilla.org/show_bug.cgi?id=2080155
@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko maps image-map and SVG containers to IMAGE, excluding their descendants "
    "from caret navigation",
    raises=AssertionError,
    strict=True,
)
@pytest.mark.parametrize("by_word", [False, True], ids=["character", "word"])
@pytest.mark.parametrize(
    "section, characters, words",
    [
        (1, ["North link", "South link"], ["North link", "South link"]),
        (2, [*"Open", "Close button"], ["Open", "Close button"]),
        (3, list("Quiet river"), ["Quiet", "river"]),
    ],
    ids=["image-map", "interactive-svg", "svg-text"],
)
def test_caret_navigation_through_image_descendants(
    web_image_descendants: BrowserSession,
    by_word: bool,
    section: int,
    characters: list[str],
    words: list[str],
) -> None:
    """Tests caret navigation enters the children and exits on either side."""

    session = web_image_descendants
    _move_before_image(session, section)
    expected = words if by_word else characters
    modifiers = [keyboard.KEYSYM_CONTROL_L] if by_word else []
    for item in expected:
        keyboard.press_chord(modifiers, keyboard.KEYSYM_RIGHT)
        spoken = " ".join(helpers.speech(session))
        assert (spoken.strip() if by_word else spoken) == item

    keyboard.press_chord(modifiers, keyboard.KEYSYM_RIGHT)
    assert " ".join(helpers.speech(session)).strip() == ("After" if by_word else "A")
    if by_word:
        keyboard.press_chord(modifiers, keyboard.KEYSYM_LEFT)
        assert " ".join(helpers.speech(session)).strip() == "After"
    for item in reversed(expected):
        keyboard.press_chord(modifiers, keyboard.KEYSYM_LEFT)
        spoken = " ".join(helpers.speech(session))
        assert (spoken.strip() if by_word else spoken) == item
    keyboard.press_chord(modifiers, keyboard.KEYSYM_LEFT)
    assert helpers.speech(session) == ["."]


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko's SVG-to-IMAGE mapping prevents reaching the text before selection: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=2080155",
    raises=AssertionError,
    strict=True,
)
def test_native_selection_within_svg_text(web_image_descendants: BrowserSession) -> None:
    """Tests SVG text can be selected, reported, and unselected by character."""

    session = web_image_descendants
    _move_before_image(session, 3)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Quiet river"]
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.speech(session)

    for count, character in enumerate("Quiet", 1):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        spoken, brailled = helpers.capture(session)
        assert spoken == [character, "selected"]
        assert brailled[-1] == helpers.BrailleLine(
            count + 1, "Quiet river", "Quiet river", "\xc0" * count + "\x00" * (11 - count)
        )
    assert helpers.say_selection(session) == ["Selected text is:  Quiet"]

    for remaining, character in zip(range(4, -1, -1), reversed("Quiet"), strict=True):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT)
        spoken, brailled = helpers.capture(session)
        assert spoken == [character, "unselected"]
        assert brailled[-1] == helpers.BrailleLine(
            remaining + 1,
            "Quiet river",
            "Quiet river",
            "\xc0" * remaining + "\x00" * (11 - remaining),
        )
    assert helpers.say_selection(session) == ["No selected text."]


@pytest.mark.native_app
def test_stacked_icons(web_image_descendants: BrowserSession) -> None:
    """Tests a small icon on top of a large one."""

    session = web_image_descendants
    helpers.reset_web_state(session)
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_H)
        helpers.capture(session)
    for line in helpers.expected_for_browser(
        session, ["image", "After icons."], firefox=["After icons."]
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == [line]
        assert brailled[-1].full == line
