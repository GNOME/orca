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

"""Tests speech for Chromium's native line selection in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers, web_native_selection_helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


# Gecko's native Shift+Up selection stalls at City even without a screen reader.
# Our Text fallback also falsely announces unselection of text that remains selected.
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Our Text fallback loses selection boundaries; Gecko's reverse selection stalls at City",
    raises=pytest.fail.Exception,
    strict=True,
)
@version_helpers.requires_browser_version(
    "chromium", 156, when=web_native_selection_helpers.USES_DOCUMENT_SELECTION
)
@pytest.mark.native_app
def test_line_selection_and_unselection(web_native_text_selection: BrowserSession) -> None:
    """Tests native line selection through varied content, then back to the top."""

    session = web_native_text_selection
    expected_selected = [
        ["Structural navigation", "selected"],
        ["Intro paragraph.", "selected"],
        ["Quoted text.", "selected"],
        ["Save", "selected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["selected"],
        [],
        ["Fruit Apple Pear", "selected"],
        ["City", "selected"],
        [],
        [],
        ["Name", "selected"],
        ["Age", "selected"],
        ["Ada", "selected"],
        ["36", "selected"],
        ["First link", "selected"],
        ["Second link", "selected"],
        ["Clickable region", "selected"],
        ["Red square", "image", "selected"],
        ["before", "selected"],
        ["Save all changes", "selected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["selected"],
        ["after", "selected"],
        ["left", "selected"],
        ["Red square", "image", "selected"],
        ["right", "selected"],
        ["spaced  apart", "selected"],
        ["Next slide", "selected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["selected"],
        [
            (
                "This is a sufficiently long paragraph of body text so that it qualifies as a "
                "large object for structural navigation, which"
            ),
            "selected",
        ],
        [
            (
                "targets substantial chunks of readable prose rather than short fragments or "
                "individual controls."
            ),
            "selected",
        ],
        [],
    ]
    expected_unselected = [
        [
            (
                "This is a sufficiently long paragraph of body text so that it qualifies as a "
                "large object for structural navigation, which targets substantial chunks of "
                "readable prose rather than short fragments or individual controls."
            ),
            "unselected",
        ],
        ["Next slide", "unselected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["unselected"],
        ["spaced  apart", "unselected"],
        ["right", "unselected"],
        ["Red square", "image", "unselected"],
        ["left", "unselected"],
        ["after", "unselected"],
        ["Save all changes", "unselected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["unselected"],
        ["before", "unselected"],
        ["Red square", "image", "unselected"],
        ["Clickable region", "unselected"],
        ["Second link", "unselected"],
        ["First link", "unselected"],
        ["36", "unselected"],
        ["Ada", "unselected"],
        ["Age", "unselected"],
        ["Name", "unselected"],
        [],
        [],
        ["City", "unselected"],
        ["Fruit Apple Pear", "unselected"],
        [],
        ["Save", "unselected"]
        if web_native_selection_helpers.USES_DOCUMENT_SELECTION
        else ["unselected"],
        ["Quoted text.", "unselected"],
        ["Intro paragraph.", "unselected"],
        ["Structural navigation", "unselected"],
        [],
        [],
    ]

    with web_native_selection_helpers.native_selection(session):
        selected = [
            web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN)
            for _ in expected_selected
        ]
        unselected = [
            web_native_selection_helpers.select_line(session, keyboard.KEYSYM_UP)
            for _ in expected_unselected
        ]

    web_native_selection_helpers.assert_walks(
        selected, unselected, expected_selected, expected_unselected
    )


@pytest.mark.native_app
def test_selected_text_has_no_added_trailing_space(
    web_native_text_selection: BrowserSession,
) -> None:
    """Tests that joining selected blocks does not append an unselected separator."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN)
        web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN)
        assert helpers.say_selection(session) == [
            "Selected text is:  Structural navigation Intro paragraph."
        ]


@pytest.mark.native_app
def test_retract_selection_to_heading(web_native_text_selection: BrowserSession) -> None:
    """After Shift+Up, Orca announces the unselected paragraph and reports only the heading."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN) == [
            "Structural navigation",
            "selected",
        ]
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN) == [
            "Intro paragraph.",
            "selected",
        ]
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_UP) == [
            "Intro paragraph.",
            "unselected",
        ]
        assert helpers.say_selection(session) == ["Selected text is:  Structural navigation"]


# Gecko clears the selection with Shift+Down but emits only a caret-moved event.
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko omits the selection-changed event when Shift+Down clears the selection",
    raises=AssertionError,
    strict=True,
)
@pytest.mark.native_app
def test_selection_by_line_up_then_down(web_native_text_selection: BrowserSession) -> None:
    """Tests selection by line up and then down."""

    session = web_native_text_selection

    with web_native_selection_helpers.native_selection(session):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_UP) == [
            "paragraph.",
            "selected",
        ]
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_UP) == [
            "ructural navigation Intro",
            "selected",
        ]
        assert helpers.say_selection(session) == [
            "Selected text is:  ructural navigation Intro paragraph."
        ]

        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN) == [
            "ructural navigation Intro",
            "unselected",
        ]
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN) == [
            "paragraph.",
            "unselected",
        ]
        assert helpers.say_selection(session) == ["No selected text."]

        # Keep this check between text blocks; button selection has version-gated coverage.
        keyboard.tap_key(keyboard.KEYSYM_UP)
        helpers.speech(session)
        assert web_native_selection_helpers.select_line(session, keyboard.KEYSYM_DOWN) == [
            "Intro paragraph.",
            "selected",
        ]
        assert helpers.say_selection(session) == ["Selected text is:  Intro paragraph."]
