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
"""Tests speech for Chromium's native character selection in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers, web_native_selection_helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _selection_expectations() -> tuple[list[list[str]], list[list[str]]]:
    """Returns expected speech for a full character walk down and back up the page."""

    selected: list[list[str]] = []

    def add_text(text: str) -> None:
        selected.extend([[char, "selected"] for char in text])

    add_text("Structural navigation")
    selected.append([])
    add_text("Intro paragraph.")
    selected.append([])
    add_text("Quoted text.")
    if web_native_selection_helpers.USES_DOCUMENT_SELECTION:
        selected.append([])
        add_text("Save")
        selected.append([])
    else:
        selected.extend([[], []])
        selected.extend([["selected"]] * 4)
    second_state_only_index = len(selected)
    selected.append([])
    selected.extend([[]] * 6)
    add_text("Fruit")
    selected.append([])
    combo_index = len(selected)
    selected.append(["Apple Pear", "selected"])
    selected.append([])
    add_text("City")
    selected.extend([[], []])
    selected.extend([[]] * 14)
    add_text("Name")
    selected.append([])
    add_text("Age")
    selected.append([])
    add_text("Ada")
    selected.append([])
    add_text("36")
    selected.extend([[], []])
    add_text("First link")
    selected.append([])
    add_text("Second link")
    selected.append([])
    add_text("Clickable region")
    selected.extend([[], ["Red square", "image", "selected"], []])
    add_text("before")
    selected.append([])
    if web_native_selection_helpers.USES_DOCUMENT_SELECTION:
        add_text("Save all changes")
        selected.append([])
    else:
        selected.append([])
        selected.extend([["selected"]] * len("Save all changes"))
    add_text("after")
    selected.append([])
    add_text("left")
    selected.extend([[], ["Red square", "image", "selected"], []])
    add_text("right")
    selected.append([])
    add_text("spaced ")
    selected.append(["Green square", "image", "selected"])
    add_text(" apart")
    selected.append([])
    if web_native_selection_helpers.USES_DOCUMENT_SELECTION:
        add_text("Next slide")
        selected.append([])
    else:
        selected.append([])
        selected.extend([["selected"]] * len("Next slide"))
    add_text(web_native_selection_helpers.LONG_PARAGRAPH)

    unselected = []
    for output in reversed(selected):
        if output:
            unselected.append([*output[:-1], "unselected"])
        else:
            unselected.append([])

    count = len(selected)
    if not web_native_selection_helpers.USES_DOCUMENT_SELECTION:
        unselected[count - 1 - combo_index] = []
        unselected[count - combo_index] = ["Apple Pear", "unselected"]
    unselected[count - 1 - second_state_only_index] = []

    return selected, unselected


# Gecko lacks the Document selection API: https://bugzilla.mozilla.org/show_bug.cgi?id=1879510
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Our Text fallback loses complete selection boundaries when a child reports a change",
    raises=pytest.fail.Exception,
    strict=True,
)
# Provisional minimum while selection failures are investigated.
@version_helpers.requires_browser_version(
    "chromium", 157, when=web_native_selection_helpers.USES_DOCUMENT_SELECTION
)
@pytest.mark.native_app
def test_character_selection_and_unselection(
    web_native_text_selection: BrowserSession,
) -> None:
    """Tests native character selection from the top to bottom, then back to the top."""

    session = web_native_text_selection
    expected_selected, expected_unselected = _selection_expectations()

    with web_native_selection_helpers.native_selection(session):
        selected = [
            web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT)
            for _ in expected_selected
        ]
        unselected = [
            web_native_selection_helpers.select_character(session, keyboard.KEYSYM_LEFT)
            for _ in expected_unselected
        ]

    web_native_selection_helpers.assert_walks(
        selected, unselected, expected_selected, expected_unselected
    )


@pytest.mark.native_app
def test_selection_to_the_right_after_line_navigation(
    web_native_text_selection: BrowserSession,
) -> None:
    """Tests selection to the right after line navigation."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "Q",
            "selected",
        ]
        assert helpers.say_selection(session) == ["Selected text is:  Q"]


@pytest.mark.native_app
def test_selection_to_the_right_after_structural_navigation(
    web_native_text_selection: BrowserSession,
) -> None:
    """Tests selection to the right after structural navigation."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        keyboard.tap_key(ord("q"))
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "Q",
            "selected",
        ]
        assert helpers.say_selection(session) == ["Selected text is:  Q"]


# Gecko keeps reporting the image's Text selection range after native Shift+Left.
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko retains the selected image range after native Shift+Left",
    raises=AssertionError,
    strict=True,
)
@pytest.mark.native_app
def test_selection_after_image_navigation(web_native_text_selection: BrowserSession) -> None:
    """Tests image navigation positions the native caret before the embedded image."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        keyboard.tap_key(keyboard.KEYSYM_G)
        assert helpers.speech(session) == ["g", "Red square", "image"]

        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "Red square",
            "selected",
        ]
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_LEFT) == [
            "Red square",
            "unselected",
        ]


@version_helpers.requires_browser_version("chromium", 156)
@pytest.mark.skipif(
    not web_native_selection_helpers.USES_DOCUMENT_SELECTION,
    reason="Button text selection requires document-selection ranges",
)
@pytest.mark.native_app
@pytest.mark.parametrize("button_number", [1, 2], ids=["single-word", "multi-word"])
def test_selection_within_button(
    web_native_text_selection: BrowserSession,
    button_number: int,
) -> None:
    """Tests native selection within buttons is announced in both directions."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        for _ in range(button_number):
            keyboard.tap_key(keyboard.KEYSYM_B)
            session.reader.wait_for_speech("button", consume=False)
            helpers.speech(session, wait_async=True)

        for character in "Save":
            assert web_native_selection_helpers.select_character(
                session, keyboard.KEYSYM_RIGHT
            ) == [character, "selected"]
        assert helpers.say_selection(session) == ["Selected text is:  Save"]

        for character in reversed("Save"):
            assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_LEFT) == [
                character,
                "unselected",
            ]
        assert helpers.say_selection(session) == ["No selected text."]


@pytest.mark.native_app
def test_caret_navigation_after_native_selection(
    web_native_text_selection: BrowserSession,
) -> None:
    """Tests caret navigation starts from the appropriate native-selection boundary."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "S",
            "selected",
        ]
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "t",
            "selected",
        ]
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "r",
            "selected",
        ]

        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        assert helpers.speech(session) == ["Text unselected.", "S"]
        assert helpers.say_selection(session) == ["No selected text."]

        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "S",
            "selected",
        ]
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "t",
            "selected",
        ]
        assert web_native_selection_helpers.select_character(session, keyboard.KEYSYM_RIGHT) == [
            "r",
            "selected",
        ]

        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.speech(session) == ["Text unselected.", "u"]
        assert helpers.say_selection(session) == ["No selected text."]
