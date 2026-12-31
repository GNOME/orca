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

"""Tests landmark navigation: structural (all ARIA types, fwd/back/wrap), caret, flat review."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


# Layout mode groups each landmark's label and empty entry onto one visual line.
_TOP_TO_BOTTOM = (
    ["leaving banner.", "navigation", "Primary", "Home", "link"],
    ["leaving navigation.", "navigation", "Secondary", "Help", "link", "(Current page)"],
    ["leaving navigation.", "search", "Search", "entry"],
    ["leaving search.", "main content", "Main content", "heading 1"],
    ["Body paragraph."],
    ["leaving main content.", "complementary content", "Sidebar", "Aside text."],
    ["leaving complementary content.", "form", "Newsletter signup", "Email", "entry"],
    ["leaving form.", "Related links", "region", "Region text."],
    ["leaving region.", "Status updates", "region", "Status text."],
    ["leaving region.", "information", "Footer text."],
)
# Layout off presents each object separately, so the entries split from their labels.
_TOP_TO_BOTTOM_LAYOUT_OFF = (
    ["leaving banner.", "navigation", "Primary", "Home", "link"],
    ["leaving navigation.", "navigation", "Secondary", "Help", "link", "(Current page)"],
    ["leaving navigation.", "search", "Search "],
    ["Search", "entry"],
    ["leaving search.", "main content", "Main content", "heading 1"],
    ["Body paragraph."],
    ["leaving main content.", "complementary content", "Sidebar", "Aside text."],
    ["leaving complementary content.", "form", "Newsletter signup", "Email "],
    ["Email", "entry"],
    ["leaving form.", "Related links", "region", "Region text."],
    ["leaving region.", "Status updates", "region", "Status text."],
    ["leaving region.", "information", "Footer text."],
)


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom(web_landmarks: BrowserSession) -> None:
    """Tests Down-arrow caret navigation top to bottom (layout mode on)."""

    session = web_landmarks
    helpers.reset_web_state(session)

    for expected in _TOP_TO_BOTTOM:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom_layout_off(web_landmarks: BrowserSession) -> None:
    """Tests the same Down-arrow navigation with layout mode disabled."""

    session = web_landmarks
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    for expected in _TOP_TO_BOTTOM_LAYOUT_OFF:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_reload_page_from_landmark(web_landmarks: BrowserSession) -> None:
    """Tests reloading the page from inside a landmark."""

    session = web_landmarks
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "PageSummaryOnLoad", False)
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)
    keyboard.tap_key(keyboard.KEYSYM_H)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["h", "leaving banner.", "main content", "Main content", "heading 1"]
    assert brailled[-1].full == "Main content h1"

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5, overall=5.0)
    assert spoken == ["Orca Web Landmarks ready", "document web", "Site banner text."]
    assert brailled[-1].full == "Site banner text."


_BOTTOM_TO_TOP = (
    ["leaving information.", "Status updates", "region", "Status text."],
    ["leaving region.", "Related links", "region", "Region text."],
    ["leaving region.", "form", "Newsletter signup", "Email", "entry"],
    ["leaving form.", "complementary content", "Sidebar", "Aside text."],
    ["leaving complementary content.", "main content", "Body paragraph."],
    ["Main content", "heading 1"],
    ["leaving main content.", "search", "Search", "entry"],
    ["leaving search.", "navigation", "Secondary", "Help", "link", "(Current page)"],
    ["leaving navigation.", "navigation", "Primary", "Home", "link"],
    ["leaving navigation.", "banner", "Site banner text."],
)
# Layout off splits each entry's label onto its own line, so two extra stops appear.
_BOTTOM_TO_TOP_LAYOUT_OFF = (
    ["leaving information.", "Status updates", "region", "Status text."],
    ["leaving region.", "Related links", "region", "Region text."],
    ["leaving region.", "form", "Newsletter signup", "Email", "entry"],
    ["Email "],
    ["leaving form.", "complementary content", "Sidebar", "Aside text."],
    ["leaving complementary content.", "main content", "Body paragraph."],
    ["Main content", "heading 1"],
    ["leaving main content.", "search", "Search", "entry"],
    ["Search "],
    ["leaving search.", "navigation", "Secondary", "Help", "link", "(Current page)"],
    ["leaving navigation.", "navigation", "Primary", "Home", "link"],
    ["leaving navigation.", "banner", "Site banner text."],
)


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top(web_landmarks: BrowserSession) -> None:
    """Tests Up-arrow caret navigation from the bottom (layout mode on)."""

    session = web_landmarks
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    for expected in _BOTTOM_TO_TOP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top_layout_off(web_landmarks: BrowserSession) -> None:
    """Tests the same Up-arrow navigation with layout mode disabled."""

    session = web_landmarks
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    helpers.move_to_bottom(session)
    for expected in _BOTTOM_TO_TOP_LAYOUT_OFF:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_flat_review_by_line_and_character(web_landmarks: BrowserSession) -> None:
    """Tests flat review by line and character over the rendered web page."""

    session = web_landmarks
    helpers.reset_web_state(session)
    helpers.toggle_flat_review(session)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        assert helpers.capture(session) == (
            ["Site banner text."],
            [helpers.BrailleLine(1, "Site banner text. $l", "Site banner text. $l", "\x00" * 20)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_DOWN)
        assert helpers.capture(session) == (
            ["S"],
            [helpers.BrailleLine(1, "Site banner text. $l", "Site banner text. $l", "\x00" * 20)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_DOWN)
        assert helpers.capture(session) == (
            ["i"],
            [helpers.BrailleLine(2, "Site banner text. $l", "Site banner text. $l", "\x00" * 20)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["Primary Home"],
            [helpers.BrailleLine(1, "Primary Home $l", "Primary Home $l", "\x00" * 15)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["Secondary Help"],
            [helpers.BrailleLine(1, "Secondary Help $l", "Secondary Help $l", "\x00" * 17)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["Search entry"],
            [helpers.BrailleLine(1, "Search entry $l", "Search entry $l", "\x00" * 15)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
        assert helpers.capture(session) == (
            ["Secondary Help"],
            [helpers.BrailleLine(1, "Secondary Help $l", "Secondary Help $l", "\x00" * 17)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
        assert helpers.capture(session) == (
            ["Primary Home"],
            [helpers.BrailleLine(1, "Primary Home $l", "Primary Home $l", "\x00" * 15)],
        )
    finally:
        helpers.toggle_flat_review(session)


def _set_search_text(session: BrowserSession, text: str) -> None:
    """Sets the contents of the entry nested inside the Search label."""

    helpers.reset_web_state(session)
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], ord("a"))
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    for char in text:
        keyboard.tap_key(ord(char))
    helpers.capture(session)


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
@pytest.mark.parametrize("text", ["", "query"], ids=["empty", "populated"])
def test_flat_review_entry_inside_label(web_landmarks: BrowserSession, text: str) -> None:
    """Tests line, word, and character review of an entry nested inside its label."""

    session = web_landmarks
    _set_search_text(session, text)
    helpers.reset_web_state(session)
    helpers.toggle_flat_review(session)
    reviewed = text or "Search entry"
    full = f"{reviewed} $l"
    line = helpers.BrailleLine(1, full, full, "\x00" * len(full))
    try:
        for _ in range(2):
            keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
            helpers.capture(session)

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        spoken, brailled = helpers.capture(session)
        assert brailled == [line]
        assert spoken == [reviewed]

        keyboard.tap_key(keyboard.KEYSYM_KP_BEGIN)
        assert helpers.capture(session) == ([text or "Search "], [line])

        keyboard.tap_key(keyboard.KEYSYM_KP_DOWN)
        assert helpers.capture(session) == ([reviewed[0]], [line])

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
        assert helpers.capture(session) == ([reviewed], [line])
    finally:
        helpers.toggle_flat_review(session)
        _set_search_text(session, "")


@pytest.mark.native_app
@pytest.mark.parametrize("layout", [True, False])
def test_flat_review_omits_document_navigation_context(
    web_landmarks: BrowserSession, layout: bool
) -> None:
    """Flat review presents text without heading roles or ancestor transitions."""

    session = web_landmarks
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", layout)
    helpers.toggle_flat_review(session)
    try:
        for _ in range(3):
            keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
            helpers.capture(session)

        for text in ("Main content", "Body paragraph."):
            keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
            spoken, brailled = helpers.capture(session)
            assert " ".join(spoken) == text
            assert brailled[-1] == helpers.BrailleLine(
                1, text + " $l", text + " $l", "\x00" * (len(text) + 3)
            )

        for _ in range(4):
            keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
            helpers.capture(session)

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        spoken, brailled = helpers.capture(session)
        assert " ".join(spoken) == "Footer text."
        assert brailled[-1] == helpers.BrailleLine(
            1, "Footer text. $l", "Footer text. $l", "\x00" * 15
        )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_structural_navigation_by_landmark_forward(web_landmarks: BrowserSession) -> None:
    """Tests forward structural navigation across every landmark type, with wrap."""

    session = web_landmarks
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving banner.", "navigation", "Primary", "Home", "link"],
        [helpers.BrailleLine(1, "Home", "Home", "\xc0" * 4)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving navigation.", "navigation", "Secondary", "Help", "link", "(Current page)"],
        [
            helpers.BrailleLine(
                1, "Help (Current page)", "Help (Current page)", "\xc0" * 4 + "\x00" * 15
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving navigation.", "search", "Search "],
        [helpers.BrailleLine(1, "Search ", "Search ", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving search.", "main content", "Main content", "heading 1"],
        [helpers.BrailleLine(1, "Main content h1", "Main content h1", "\x00" * 15)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving main content.", "complementary content", "Sidebar", "Aside text."],
        [helpers.BrailleLine(1, "Aside text.", "Aside text.", "\x00" * 11)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving complementary content.", "form", "Newsletter signup", "Email "],
        [helpers.BrailleLine(1, "Email ", "Email ", "\x00" * 6)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving form.", "Related links", "region", "Region text."],
        [helpers.BrailleLine(1, "Region text.", "Region text.", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving region.", "Status updates", "region", "Status text."],
        [helpers.BrailleLine(1, "Status text.", "Status text.", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving region.", "information", "Footer text."],
        [helpers.BrailleLine(1, "Footer text.", "Footer text.", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "Wrapping to top.", "leaving information.", "banner", "Site banner text."],
        [
            helpers.BrailleLine(0, "Wrapping to top.", "Wrapping to top.", "\x00" * 16),
            helpers.BrailleLine(1, "Site banner text.", "Site banner text.", "\x00" * 17),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["m", "leaving banner.", "navigation", "Primary", "Home", "link"],
        [helpers.BrailleLine(1, "Home", "Home", "\xc0" * 4)],
    )


@pytest.mark.native_app
def test_structural_navigation_by_landmark_backward(web_landmarks: BrowserSession) -> None:
    """Tests backward structural navigation across every landmark type, with wrap."""

    session = web_landmarks
    helpers.move_to_top(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "Wrapping to bottom.", "leaving banner.", "information", "Footer text."],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "Footer text.", "Footer text.", "\x00" * 12),
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving information.", "Status updates", "region", "Status text."],
        [helpers.BrailleLine(1, "Status text.", "Status text.", "\x00" * 12)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving region.", "Related links", "region", "Region text."],
        [helpers.BrailleLine(1, "Region text.", "Region text.", "\x00" * 12)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving region.", "form", "Newsletter signup", "Email "],
        [helpers.BrailleLine(1, "Email ", "Email ", "\x00" * 6)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving form.", "complementary content", "Sidebar", "Aside text."],
        [helpers.BrailleLine(1, "Aside text.", "Aside text.", "\x00" * 11)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving complementary content.", "main content", "Main content", "heading 1"],
        [helpers.BrailleLine(1, "Main content h1", "Main content h1", "\x00" * 15)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving main content.", "search", "Search "],
        [helpers.BrailleLine(1, "Search ", "Search ", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving search.", "navigation", "Secondary", "Help", "link", "(Current page)"],
        [
            helpers.BrailleLine(
                1, "Help (Current page)", "Help (Current page)", "\xc0" * 4 + "\x00" * 15
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving navigation.", "navigation", "Primary", "Home", "link"],
        [helpers.BrailleLine(1, "Home", "Home", "\xc0" * 4)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "leaving navigation.", "banner", "Site banner text."],
        [helpers.BrailleLine(1, "Site banner text.", "Site banner text.", "\x00" * 17)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
    assert helpers.capture(session) == (
        ["M", "Wrapping to bottom.", "leaving banner.", "information", "Footer text."],
        [
            helpers.BrailleLine(0, "Wrapping to bottom.", "Wrapping to bottom.", "\x00" * 19),
            helpers.BrailleLine(1, "Footer text.", "Footer text.", "\x00" * 12),
        ],
    )


@pytest.mark.native_app
def test_no_wrapping_when_disabled(web_landmarks: BrowserSession) -> None:
    """Tests that a boundary message replaces the wrap when navigation wrapping is off."""

    session = web_landmarks
    session.orca.set("StructuralNavigator", "NavigationWraps", False)
    try:
        helpers.move_to_top(session)
        for _ in range(9):
            keyboard.tap_key(keyboard.KEYSYM_M)
            helpers.speech(session)
        keyboard.tap_key(keyboard.KEYSYM_M)
        assert helpers.speech(session) == ["m", "No more landmarks."]

        helpers.move_to_top(session)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_M)
        assert helpers.speech(session) == ["M", "No more landmarks."]
    finally:
        session.orca.set("StructuralNavigator", "NavigationWraps", True)


def _where_am_i(session: BrowserSession) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    return helpers.capture(session)


@pytest.mark.native_app
def test_say_all_landmarks(web_landmarks: BrowserSession) -> None:
    """Tests the utterances Say All speaks for a page of landmarks, from the top."""

    session = web_landmarks
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert helpers.speech(session) == [
        "Site banner text.",
        "leaving banner.",
        "navigation",
        "Primary",
        "Home",
        "link",
        "Help",
        "link",
        "(Current page)",
        "leaving navigation.",
        "main content",
        "Main content",
        "heading 1",
        "Body paragraph.",
        "leaving main content.",
        "complementary content",
        "Sidebar",
        "Aside text.",
        "leaving complementary content.",
        "Related links",
        "region",
        "Region text.",
        "leaving region.",
        "Status updates",
        "region",
        "Status text.",
        "leaving region.",
        "information",
        "Footer text.",
    ]


@pytest.mark.native_app
def test_where_am_i_on_link(web_landmarks: BrowserSession) -> None:
    """Tests Where Am I on a link."""

    session = web_landmarks
    helpers.reset_web_state(session)

    helpers.tab_and_swallow_presentation(session)
    spoken, brailled = _where_am_i(session)
    assert spoken == ["https link Home", "different site"]
    assert brailled[-1] == helpers.BrailleLine(1, "Home", "Home", "\xc0" * 4)


@pytest.mark.native_app
def test_present_link(web_landmarks: BrowserSession) -> None:
    """Reports when there is no link, then describes the Home link after Tab."""

    session = web_landmarks
    helpers.reset_web_state(session)
    key, modifiers = session.orca.available_keybindings()[0]
    with session.orca.bound_command("whereAmILinkHandler", key, modifiers):
        session.orca.press_bound_key(key)
        message = "Not on a link."
        assert helpers.capture(session) == (
            [message],
            [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
        )
        helpers.tab_and_swallow_presentation(session)
        session.orca.press_bound_key(key)
        assert helpers.capture(session) == (
            ["https link Home", "different site"],
            [helpers.BrailleLine(1, "Home", "Home", "\xc0" * 4)],
        )
