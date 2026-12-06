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

"""Tests how caret navigation and Say All present a page with empty and hidden content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _down(session: BrowserSession) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    return helpers.capture(session)


@pytest.mark.native_app
def test_caret_navigation_skips_empty_and_hidden_content(
    web_hidden_content: BrowserSession,
) -> None:
    """Tests that caret navigation presents real paragraphs and skips empty/hidden ones."""

    helpers.reset_web_state(web_hidden_content)

    # The empty paragraph (rejected by _can_contain_reading_position), the aria-hidden
    # paragraph and span (pruned by Chromium), and the unfocused focusable span
    # (also pruned until focused) all sit between paragraphs one and three.
    assert _down(web_hidden_content) == (
        ["Paragraph one."],
        [helpers.BrailleLine(1, "Paragraph one.", "Paragraph one.", "\x00" * 14)],
    )
    assert _down(web_hidden_content) == (
        ["Paragraph three."],
        [helpers.BrailleLine(1, "Paragraph three.", "Paragraph three.", "\x00" * 16)],
    )
    assert _down(web_hidden_content) == (
        ["Paragraph four."],
        [helpers.BrailleLine(1, "Paragraph four.", "Paragraph four.", "\x00" * 15)],
    )
    # The off-screen label is skipped; the next line is the input it names.
    assert _down(web_hidden_content) == (
        ["Off-screen label", "entry"],
        [helpers.BrailleLine(18, "Off-screen label  $l", "Off-screen label  $l", None)],
    )


@pytest.mark.native_app
def test_hidden_content_never_reaches_speech(web_hidden_content: BrowserSession) -> None:
    """Tests that the hidden paragraph and span are never spoken during caret navigation."""

    helpers.reset_web_state(web_hidden_content)

    spoken: list[str] = []
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        utterances, _braille = helpers.capture(web_hidden_content)
        spoken.extend(utterances)

    # "Off-screen label" appears only as the input's name, not as hidden content.
    assert "Hidden paragraph." not in spoken
    assert "Hidden span." not in spoken
    assert spoken == [
        "Paragraph one.",
        "Paragraph three.",
        "Paragraph four.",
        "Off-screen label",
        "entry",
    ]


@pytest.mark.native_app
def test_offscreen_label_is_skipped_during_caret_navigation(
    web_hidden_content: BrowserSession,
) -> None:
    """Tests that an off-screen label naming a control is skipped during caret navigation."""

    helpers.reset_web_state(web_hidden_content)

    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    speech, braille = helpers.capture(web_hidden_content)
    assert speech == ["Paragraph four."]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    speech, braille = helpers.capture(web_hidden_content)
    assert speech == ["Off-screen label", "entry"]
    assert braille == [
        helpers.BrailleLine(18, "Off-screen label  $l", "Off-screen label  $l", None)
    ]


@pytest.mark.native_app
def test_say_all_skips_empty_and_hidden_content(web_hidden_content: BrowserSession) -> None:
    """Tests that Say All reads the real paragraphs and skips the empty and hidden content."""

    helpers.reset_web_state(web_hidden_content)
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert helpers.speech(web_hidden_content) == [
        "Hidden content",
        "Paragraph one.",
        "Paragraph three.",
        "Paragraph four.",
    ]


@pytest.mark.native_app
def test_character_navigation_left_to_right(web_hidden_content: BrowserSession) -> None:
    """Tests Right-arrow character navigation across paragraphs, skipping aria-hidden content."""

    session = web_hidden_content
    helpers.reset_web_state(session)
    stream = "idden contentParagraph one.Paragraph three.Paragraph four."
    for char in stream:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.speech(session) == [char]
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["blank"]


@pytest.mark.native_app
def test_character_navigation_right_to_left(web_hidden_content: BrowserSession) -> None:
    """Tests Left-arrow character navigation back across paragraphs from the end."""

    session = web_hidden_content
    helpers.reset_web_state(session)
    for _ in range(70):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.speech(session)
    stream = ".ruof hpargaraP.eerht hpargaraP.eno hpargaraPtnetnoc neddiH"
    for char in stream:
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_word_navigation_left_to_right(web_hidden_content: BrowserSession) -> None:
    """Tests Ctrl+Right word navigation across paragraphs, skipping aria-hidden content."""

    session = web_hidden_content
    helpers.reset_web_state(session)

    expected = [
        ["Hidden "],
        ["content"],
        ["Paragraph "],
        ["one"],
        ["."],
        ["Paragraph "],
        ["three"],
        ["."],
        ["Paragraph "],
        ["four"],
        ["."],
    ]
    # Firefox includes punctuation in the AT-SPI word ranges.
    expected = helpers.expected_for_browser(
        session,
        expected,
        firefox=[
            ["Hidden "],
            ["content"],
            ["Paragraph "],
            ["one."],
            ["Paragraph "],
            ["three."],
            ["Paragraph "],
            ["four."],
        ],
    )
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        result.append(helpers.speech(session))
    assert result == expected


@pytest.mark.native_app
def test_word_navigation_right_to_left(web_hidden_content: BrowserSession) -> None:
    """Tests Ctrl+Left word navigation back across paragraphs from the end."""

    session = web_hidden_content
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    expected = [
        ["."],
        ["four"],
        ["Paragraph "],
        ["."],
        ["three"],
        ["Paragraph "],
        ["."],
        ["one"],
        ["Paragraph "],
        ["content"],
        ["Hidden "],
    ]
    # Firefox includes punctuation in the AT-SPI word ranges.
    expected = helpers.expected_for_browser(
        session,
        expected,
        firefox=[
            ["four."],
            ["Paragraph "],
            ["three."],
            ["Paragraph "],
            ["one."],
            ["Paragraph "],
            ["content"],
            ["Hidden "],
        ],
    )
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
        result.append(helpers.speech(session))
    assert result == expected


# Keep this test last because resetting after focusing the span can leave the
# reading position away from the top of the document.
@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Firefox does not expose focused aria-hidden elements: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=1944935",
    raises=AssertionError,
    strict=True,
)
def test_focusable_aria_hidden_span_is_exposed_on_focus(
    web_hidden_content: BrowserSession,
) -> None:
    """Tests that focusing the aria-hidden span makes Chromium expose it, so Orca presents it."""

    helpers.reset_web_state(web_hidden_content)

    # A focusable element cannot be hidden: on Tab, Chromium drops the aria-hidden
    # and adds the span to the tree (children-changed:add), so it is announced even
    # though browse-mode caret navigation above never reaches it.
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(web_hidden_content) == (
        ["Focusable hidden span."],
        [helpers.BrailleLine(0, "Focusable hidden span.", "Focusable hidden span.", "\x00" * 22)],
    )
