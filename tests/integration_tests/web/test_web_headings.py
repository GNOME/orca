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

"""Tests heading structural navigation, including the per-level number commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _next(session: BrowserSession, keysym: int) -> list[str]:
    keyboard.tap_key(keysym)
    return helpers.speech(session)


def _previous(session: BrowserSession, keysym: int) -> list[str]:
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keysym)
    return helpers.speech(session)


@pytest.mark.native_app
def test_heading_navigation_announces_level(web_headings: BrowserSession) -> None:
    """Tests that h moves through every heading in order, announcing each level, with wrap."""

    session = web_headings
    helpers.move_to_top(session)

    assert _next(session, keyboard.KEYSYM_H) == ["h", "Section One", "heading 2"]
    assert _next(session, keyboard.KEYSYM_H) == ["h", "Sub A", "heading 3"]
    assert _next(session, keyboard.KEYSYM_H) == ["h", "Section Two", "heading 2"]
    assert _next(session, keyboard.KEYSYM_H) == ["h", "Sub B", "heading 3"]
    assert _next(session, keyboard.KEYSYM_H) == ["h", "Appendix", "heading 1"]
    assert _next(session, keyboard.KEYSYM_H) == [
        "h",
        "Wrapping to top.",
        "Doc Title",
        "heading 1",
    ]


@pytest.mark.native_app
def test_navigation_by_heading_level(web_headings: BrowserSession) -> None:
    """Tests that the number keys navigate only among headings of that level, with wrap."""

    session = web_headings

    helpers.move_to_top(session)
    assert _next(session, keyboard.KEYSYM_1) == ["1", "Appendix", "heading 1"]
    assert _next(session, keyboard.KEYSYM_1) == [
        "1",
        "Wrapping to top.",
        "Doc Title",
        "heading 1",
    ]

    helpers.move_to_top(session)
    assert _next(session, keyboard.KEYSYM_2) == ["2", "Section One", "heading 2"]
    assert _next(session, keyboard.KEYSYM_2) == ["2", "Section Two", "heading 2"]

    helpers.move_to_top(session)
    assert _next(session, keyboard.KEYSYM_3) == ["3", "Sub A", "heading 3"]
    assert _next(session, keyboard.KEYSYM_3) == ["3", "Sub B", "heading 3"]


@pytest.mark.native_app
def test_no_more_headings_at_absent_level(web_headings: BrowserSession) -> None:
    """Tests the absence message when navigating to a heading level the page lacks."""

    session = web_headings
    helpers.move_to_top(session)

    assert _next(session, keyboard.KEYSYM_4) == ["4", "No more headings at level 4."]


@pytest.mark.native_app
def test_heading_level_backward_wraps(web_headings: BrowserSession) -> None:
    """Tests that Shift plus a level number navigates backward, wrapping to the bottom."""

    session = web_headings
    helpers.move_to_top(session)

    assert _previous(session, keyboard.KEYSYM_1) == [
        "!",
        "Wrapping to bottom.",
        "Appendix",
        "heading 1",
    ]


@pytest.mark.native_app
def test_no_wrapping_when_disabled(web_headings: BrowserSession) -> None:
    """Tests that a boundary message replaces the wrap when navigation wrapping is off."""

    session = web_headings
    session.orca.set("StructuralNavigator", "NavigationWraps", False)
    try:
        helpers.move_to_top(session)
        for expected in (
            ["h", "Section One", "heading 2"],
            ["h", "Sub A", "heading 3"],
            ["h", "Section Two", "heading 2"],
            ["h", "Sub B", "heading 3"],
            ["h", "Appendix", "heading 1"],
        ):
            assert _next(session, keyboard.KEYSYM_H) == expected
        assert _next(session, keyboard.KEYSYM_H) == ["h", "No more headings."]

        helpers.move_to_top(session)
        assert _previous(session, keyboard.KEYSYM_H) == ["H", "No more headings."]

        helpers.move_to_top(session)
        assert _next(session, keyboard.KEYSYM_1) == ["1", "Appendix", "heading 1"]
        assert _next(session, keyboard.KEYSYM_1) == ["1", "No more headings at level 1."]
    finally:
        session.orca.set("StructuralNavigator", "NavigationWraps", True)


@pytest.mark.native_app
def test_heading_navigation_after_unrelated_page_change(
    web_headings: BrowserSession,
) -> None:
    """Tests heading navigation right after content elsewhere on the page changes."""

    session = web_headings
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Add", "button"]

    # The list is not an ancestor of focus, so Orca refreshes its cache silently.
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session) == []

    assert _next(session, keyboard.KEYSYM_H) == ["h", "Section One", "heading 2"]
    assert _next(session, keyboard.KEYSYM_H) == ["h", "Sub A", "heading 3"]


@pytest.mark.native_app
def test_list_headings_at_level(web_headings: BrowserSession) -> None:
    """Tests that Alt+Shift plus a level number lists only the headings of that level."""

    session = web_headings
    helpers.move_to_top(session)

    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_2)
    helpers.focus_window("Headings at Level 2: ")
    try:
        assert helpers.speech(session) == [
            "Headings at Level 2: 2 items found dialog",
            "table with 2 rows 1 column",
            "Section One",
        ]
        assert _next(session, keyboard.KEYSYM_DOWN) == ["Section Two"]
        assert _next(session, keyboard.KEYSYM_DOWN) == []
    finally:
        _next(session, keyboard.KEYSYM_ESCAPE)


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("EnableStickyFocusMode", "Focus mode is sticky."),
        ("EnableStickyBrowseMode", "Browse mode is sticky."),
    ],
    ids=["focus", "browse"],
)
def test_close_find_bar_in_sticky_mode(
    web_headings: BrowserSession, command: str, message: str
) -> None:
    """Tests closing the browser's find bar in a sticky mode."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.call("DocumentPresenter", command, True)
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1].full == message

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_F)
    helpers.capture(session, wait_async=True, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    heading = ["Doc Title", "heading 1"]
    assert spoken == [*heading, message]
    assert brailled[-1].full == message
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == heading
    assert brailled[-1].full == "Doc Title h1"


@pytest.mark.native_app
def test_find_in_page(web_headings: BrowserSession) -> None:
    """Tests finding text in the page."""

    session = web_headings
    helpers.reset_web_state(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_F)
    try:
        helpers.capture(session, quiescence=0.1, wait_async=True)
        keyboard.type_text("In")
        helpers.capture(session, quiescence=0.5, wait_async=True)
        keyboard.type_text("t")
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken == ["t"]
        assert brailled[-1].full.endswith(" Int $l")
        keyboard.type_text("r")
        count = helpers.expected_for_browser(session, "Result 1 of 1", firefox="1 of 1 match")
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken == ["r", "Intro.", count]
        assert brailled[-1].full == count
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Intro.", "Browse mode"]
    assert brailled[-1].full == "Browse mode"
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Add", "button"]
    assert brailled[-1].full == "Add button"


@pytest.mark.native_app
def test_find_without_speaking_results(web_headings: BrowserSession) -> None:
    """Typing a search term echoes the key without reading the matching line."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "SpeakFindResults", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_F)
    try:
        helpers.capture(session, quiescence=0.1, wait_async=True)
        keyboard.type_text("Bod")
        helpers.capture(session, quiescence=0.5, wait_async=True)
        keyboard.type_text("y")
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken == ["y"]
        assert brailled[-1].full.endswith(" Body $l")
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session, wait_async=True)


@pytest.mark.native_app
def test_find_only_speaks_changed_lines(web_headings: BrowserSession) -> None:
    """Finding the second T in Doc Title leaves the heading in braille without repeating it."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "FindResultsMinimumLength", 1)
    session.orca.set("DocumentPresenter", "OnlySpeakChangedLines", True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_F)
    try:
        helpers.capture(session, quiescence=0.1, wait_async=True)
        keyboard.type_text("t")
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken[:2] == ["t", "Doc Title"]
        assert "Doc Title h1" in [line.full for line in brailled]

        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken == []
        assert brailled[-1].full == "Doc Title h1"

        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session, quiescence=0.6)
        assert spoken[0] == "Intro."
        assert "Intro." in [line.full for line in brailled]
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session, wait_async=True)


def _reload_without_say_all(session: BrowserSession) -> None:
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "PageSummaryOnLoad", False)
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5, overall=5.0)
    assert spoken == ["Orca Web Headings ready", "document web", "Doc Title", "heading 1"]
    assert brailled[-1] == helpers.BrailleLine(1, "Doc Title h1", "Doc Title h1", "\x00" * 12)


@pytest.mark.native_app
def test_reload_page_without_say_all(web_headings: BrowserSession) -> None:
    """Tests line navigation after reloading the page with Say All off."""

    session = web_headings
    _reload_without_say_all(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Intro."]
    assert brailled[-1] == helpers.BrailleLine(1, "Intro.", "Intro.", "\x00" * 6)


@pytest.mark.native_app
def test_character_navigation_after_reloading(web_headings: BrowserSession) -> None:
    """Tests character navigation in the first heading after reloading the page."""

    session = web_headings
    _reload_without_say_all(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["o"]
    assert brailled[-1] == helpers.BrailleLine(2, "Doc Title h1", "Doc Title h1", "\x00" * 12)


@pytest.mark.native_app
def test_character_navigation_after_reloading_with_speech_muted(
    web_headings: BrowserSession,
) -> None:
    """Tests character navigation in the first heading after reloading with speech muted."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "PageSummaryOnLoad", False)
    session.orca.set("SpeechManager", "SpeechIsMuted", True)
    try:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
        spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5, overall=5.0)
        assert spoken == []
        assert brailled[-1] == helpers.BrailleLine(1, "Doc Title h1", "Doc Title h1", "\x00" * 12)
    finally:
        session.orca.set("SpeechManager", "SpeechIsMuted", False)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["o"]
    assert brailled[-1] == helpers.BrailleLine(2, "Doc Title h1", "Doc Title h1", "\x00" * 12)


@version_helpers.requires_browser_version("chromium", 153)
@pytest.mark.native_app
def test_selection_after_reloading(web_headings: BrowserSession) -> None:
    """Tests selecting and unselecting the first character after reloading the page."""

    session = web_headings
    _reload_without_say_all(session)
    session.orca.set("CaretNavigator", "SelectionEnabled", True)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["D", "selected"]
    assert brailled[-1] == helpers.BrailleLine(
        2, "Doc Title h1", "Doc Title h1", "\xc0" + "\x00" * 11
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["D", "unselected"]
    assert brailled[-1] == helpers.BrailleLine(1, "Doc Title h1", "Doc Title h1", "\x00" * 12)


@pytest.mark.native_app
def test_reload_page_in_sticky_browse_mode(web_headings: BrowserSession) -> None:
    """Tests reloading the page in sticky browse mode."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "PageSummaryOnLoad", False)
    session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Browse mode is sticky."]
    assert brailled[-1].full == "Browse mode is sticky."

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5, overall=5.0)
    assert spoken == [
        "Orca Web Headings ready",
        "document web",
        *("Doc Title", "heading 1", "Intro.", "Add", "button"),
        *("Section One", "heading 2", "Sub A", "heading 3", "Body A."),
        *("Section Two", "heading 2", "Sub B", "heading 3", "Body B."),
        *("Appendix", "heading 1", "End."),
    ]
    assert brailled[-1].full == "End."

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Appendix", "heading 1"]
    assert brailled[-1].full == "Appendix h1"


@pytest.mark.native_app
def test_next_heading_stops_say_all(web_headings: BrowserSession) -> None:
    """Tests moving to the next heading during Say All."""

    session = web_headings
    helpers.reset_web_state(session)
    session.orca.set("SayAllPresenter", "StructuralNavigationEnabled", False)
    spoken, brailled = helpers.navigate_during_say_all(session, "Intro.", keyboard.KEYSYM_H)
    assert spoken == ["h", "Section One", "heading 2"]
    assert brailled[-1].full == "Section One h2"
