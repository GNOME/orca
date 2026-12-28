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

"""Tests semantic inline markup and the opt-in formatting-change announcements during caret nav."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


# Firefox exposes <mark> as MARK, while Chromium maps it to static text.
def _marked_word(session: BrowserSession) -> list[str]:
    return helpers.expected_for_browser(
        session,
        ["marked"],
        firefox=["highlight start", "marked", "highlight end"],
    )


def _marked_braille(session: BrowserSession) -> helpers.BrailleLine:
    line = helpers.expected_for_browser(session, "A marked word.", firefox="A marked mark word.")
    return helpers.BrailleLine(1, line, line, "\x00" * len(line))


def _line_down(
    session: BrowserSession,
) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    return helpers.capture(session)


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom(web_text_attributes: BrowserSession) -> None:
    """Tests Down-arrow caret nav with layout mode on: inline markup groups onto its line."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")

    for expected in (
        ["A ", "deletion start", "removed", "deletion end", " word."],
        ["An ", "insertion start", "added", "insertion end", " word."],
        ["A ", *_marked_word(session), " word."],
        ["A ", "subscript", "lower", " word."],
        ["A ", "superscript", "higher", " word."],
        ["A ", "linked", "link", " word."],
        ["Normal heavy then slanted then lined then normal."],
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom_layout_off(web_text_attributes: BrowserSession) -> None:
    """Tests Down-arrow caret nav with layout mode off: inline markup isolates per line."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    session.orca.set("CaretNavigator", "LayoutMode", False)
    for expected in (
        ["A "],
        ["deletion start", "removed", "deletion end"],
        [" word."],
        ["An "],
        ["insertion start", "added", "insertion end"],
        [" word."],
        ["A "],
        _marked_word(session),
        [" word."],
        ["A "],
        ["subscript", "lower"],
        [" word."],
        ["A "],
        ["superscript", "higher"],
        [" word."],
        ["A "],
        ["linked", "link"],
        [" word."],
        ["Normal heavy then slanted then lined then normal."],
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top(web_text_attributes: BrowserSession) -> None:
    """Tests Up-arrow caret nav with layout mode on: inline markup groups onto its line."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    helpers.move_to_bottom(session)

    for expected in (
        ["A ", "linked", "link", " word."],
        ["A ", "superscript", "higher", " word."],
        ["A ", "subscript", "lower", " word."],
        ["A ", *_marked_word(session), " word."],
        ["An ", "insertion start", "added", "insertion end", " word."],
        ["A ", "deletion start", "removed", "deletion end", " word."],
        ["Text attributes", "heading 1"],
    ):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top_layout_off(web_text_attributes: BrowserSession) -> None:
    """Tests Up-arrow caret nav with layout mode off: inline markup isolates per line."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    session.orca.set("CaretNavigator", "LayoutMode", False)
    helpers.move_to_bottom(session)
    for expected in (
        [" word."],
        ["linked", "link"],
        ["A "],
        [" word."],
        ["superscript", "higher"],
        ["A "],
        [" word."],
        ["subscript", "lower"],
        ["A "],
        [" word."],
        _marked_word(session),
        ["A "],
        [" word."],
        ["insertion start", "added", "insertion end"],
        ["An "],
        [" word."],
        ["deletion start", "removed", "deletion end"],
        ["A "],
        ["Text attributes", "heading 1"],
    ):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_inline_markup_presentation(web_text_attributes: BrowserSession) -> None:
    """Tests deletion, insertion, highlight, subscript, superscript, and link markup."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")

    assert _line_down(session) == (
        ["A ", "deletion start", "removed", "deletion end", " word."],
        [
            helpers.BrailleLine(
                1,
                "A removed content deletion word.",
                "A removed content deletion word.",
                "\x00" * 32,
            )
        ],
    )

    assert _line_down(session) == (
        ["An ", "insertion start", "added", "insertion end", " word."],
        [
            helpers.BrailleLine(
                1,
                "An added content insertion word.",
                "An added content insertion word.",
                "\x00" * 32,
            )
        ],
    )

    assert _line_down(session) == (
        ["A ", *_marked_word(session), " word."],
        [_marked_braille(session)],
    )

    assert _line_down(session) == (
        ["A ", "subscript", "lower", " word."],
        [helpers.BrailleLine(1, "A lower subscript word.", "A lower subscript word.", "\x00" * 23)],
    )

    assert _line_down(session) == (
        ["A ", "superscript", "higher", " word."],
        [
            helpers.BrailleLine(
                1, "A higher superscript word.", "A higher superscript word.", "\x00" * 26
            )
        ],
    )

    assert _line_down(session) == (
        ["A ", "linked", "link", " word."],
        [
            helpers.BrailleLine(
                1, "A linked word.", "A linked word.", "\x00" * 2 + "\xc0" * 6 + "\x00" * 6
            )
        ],
    )


@pytest.mark.native_app
def test_formatting_change_announcements(web_text_attributes: BrowserSession) -> None:
    """Tests bold/italic/underline/highlight announced once the setting is enabled."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "always")

    _line_down(session)  # deletion line
    _line_down(session)  # insertion line
    assert _line_down(session) == (
        [
            "A ",
            "background color: yellow",
            *_marked_word(session),
            "background color: white",
            " word.",
        ],
        [_marked_braille(session)],
    )

    _line_down(session)  # subscript line
    _line_down(session)  # superscript line
    _line_down(session)  # link line
    assert _line_down(session) == (
        [
            "Normal ",
            "bold",
            "heavy",
            "bold off",
            " then ",
            "italic",
            "slanted",
            "italic off",
            " then ",
            "underline",
            "lined",
            "underline off",
            " then normal.",
        ],
        [
            helpers.BrailleLine(
                1,
                "Normal heavy then slanted then lined then normal.",
                "Normal heavy then slanted then l",
                "\x00" * 49,
            )
        ],
    )


@pytest.mark.native_app
def test_flat_review_markup_lines(web_text_attributes: BrowserSession) -> None:
    """Tests flat review reads each inline-markup line once (guards the doubling fix)."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    helpers.toggle_flat_review(session)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        assert helpers.capture(session) == (
            ["Text attributes"],
            [helpers.BrailleLine(1, "Text attributes $l", "Text attributes $l", "\x00" * 18)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["A  removed  word."],
            [helpers.BrailleLine(1, "A  removed  word. $l", "A  removed  word. $l", "\x00" * 20)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["An  added  word."],
            [helpers.BrailleLine(1, "An  added  word. $l", "An  added  word. $l", "\x00" * 19)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            ["A  marked  word."],
            [helpers.BrailleLine(1, "A  marked  word. $l", "A  marked  word. $l", "\x00" * 19)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
        assert helpers.capture(session) == (
            ["An  added  word."],
            [helpers.BrailleLine(1, "An  added  word. $l", "An  added  word. $l", "\x00" * 19)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_DOWN)
        assert helpers.capture(session) == (
            ["A"],
            [helpers.BrailleLine(1, "An  added  word. $l", "An  added  word. $l", "\x00" * 19)],
        )

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_DOWN)
        assert helpers.capture(session) == (
            ["n"],
            [helpers.BrailleLine(2, "An  added  word. $l", "An  added  word. $l", "\x00" * 19)],
        )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_caret_navigation_announces_formatting_changes(
    web_text_attributes: BrowserSession,
) -> None:
    """Tests that character navigation announces entering and leaving a bold run when enabled."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "always")

    # Move to the final line, which has inline bold, italic, and underline runs.
    for _ in range(7):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)

    # Arrow right across the leading plain word to the start of the bold run.
    for _ in range(6):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.speech(session)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["bold", "h"]

    # Arrow through the rest of the bold word; leaving it announces that bold ended.
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.speech(session)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["bold off", " "]


@pytest.mark.native_app
def test_character_navigation_left_to_right(web_text_attributes: BrowserSession) -> None:
    """Tests Right-arrow character navigation across the whole document, inline and block."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")

    stream = (
        "ext attributesA removed word.An added word.A marked word.A lower word."
        "A higher word.A linked word.Normal heavy then slanted then lined then normal."
    )
    for char in stream:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT, quick=True)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_character_navigation_right_to_left(web_text_attributes: BrowserSession) -> None:
    """Tests Left-arrow character navigation back across the whole document from the end."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    helpers.move_to_bottom(session)

    stream = (
        ".lamron neht denil neht detnals neht yvaeh lamroN.drow deknil A"
        ".drow rehgih A.drow rewol A.drow dekram A.drow dedda nA.drow devomer Asetubirtta txeT"
    )
    for char in stream:
        keyboard.tap_key(keyboard.KEYSYM_LEFT, quick=True)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_end_of_file_then_caret_left(web_text_attributes: BrowserSession) -> None:
    """Tests Ctrl+End at the end of a line with inline markup, then Left walking back."""

    session = web_text_attributes
    helpers.reset_web_state(session)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    assert helpers.speech(session) == ["Normal heavy then slanted then lined then normal."]

    for char in "normal."[::-1]:
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        assert helpers.speech(session) == [char]


@pytest.mark.native_app
def test_word_navigation_left_to_right(web_text_attributes: BrowserSession) -> None:
    """Tests Ctrl+Right word navigation across the whole document, words spanning inline markup."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")

    # Firefox includes sentence-final periods in its AT-SPI word ranges.
    word = helpers.expected_for_browser(session, [["word"], ["."]], firefox=[["word."]])
    normal = helpers.expected_for_browser(session, [["normal"], ["."]], firefox=[["normal."]])
    expected = [
        ["Text "],
        ["attributes"],
        ["A "],
        ["deletion start", "removed", "deletion end"],
        *word,
        ["An "],
        ["insertion start", "added", "insertion end"],
        *word,
        ["A "],
        _marked_word(session),
        *word,
        ["A "],
        ["lower"],
        *word,
        ["A "],
        ["higher"],
        *word,
        ["A "],
        ["linked"],
        *word,
        ["Normal "],
        ["heavy "],
        ["then "],
        ["slanted "],
        ["then "],
        ["lined "],
        ["then "],
        *normal,
    ]
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT, quick=True)
        result.append(helpers.speech(session))
    assert result == expected


@pytest.mark.native_app
def test_word_navigation_right_to_left(web_text_attributes: BrowserSession) -> None:
    """Tests Ctrl+Left word navigation back across the whole document from the end."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    helpers.move_to_bottom(session)

    expected = [
        ["."],
        ["normal"],
        ["then "],
        ["lined "],
        ["then "],
        ["slanted "],
        ["then "],
        ["heavy "],
        ["Normal "],
        ["."],
        ["word"],
        ["linked"],
        ["A "],
        ["."],
        ["word"],
        ["higher"],
        ["A "],
        ["."],
        ["word"],
        ["lower"],
        ["A "],
        ["."],
        ["word"],
        _marked_word(session),
        ["A "],
        ["."],
        ["word"],
        ["insertion start", "added", "insertion end"],
        ["An "],
        ["."],
        ["word"],
        ["deletion start", "removed", "deletion end"],
        ["A "],
        ["attributes"],
        ["Text "],
    ]
    # Firefox includes sentence-final periods in its AT-SPI word ranges.
    expected = helpers.expected_for_browser(
        session,
        expected,
        firefox=[
            ["normal."],
            ["then "],
            ["lined "],
            ["then "],
            ["slanted "],
            ["then "],
            ["heavy "],
            ["Normal "],
            ["word."],
            ["linked"],
            ["A "],
            ["word."],
            ["higher"],
            ["A "],
            ["word."],
            ["lower"],
            ["A "],
            ["word."],
            _marked_word(session),
            ["A "],
            ["word."],
            ["insertion start", "added", "insertion end"],
            ["An "],
            ["word."],
            ["deletion start", "removed", "deletion end"],
            ["A "],
            ["attributes"],
            ["Text "],
        ],
    )
    result = []
    for _ in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT, quick=True)
        result.append(helpers.speech(session))
    assert result == expected


@pytest.mark.native_app
def test_only_displayed_text(web_text_attributes: BrowserSession) -> None:
    """Tests line navigation when only displayed text is spoken."""

    session = web_text_attributes
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "always")
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    formatted = "Normal heavy then slanted then lined then normal."
    for expected, full in (
        (["A ", "removed", " word."], "A removed content deletion word."),
        (["An ", "added", " word."], "An added content insertion word."),
        (["A ", "marked", " word."], _marked_braille(session).full),
        (["A ", "lower", " word."], "A lower subscript word."),
        (["A ", "higher", " word."], "A higher superscript word."),
        (["A ", "linked", " word."], "A linked word."),
        ([formatted], formatted),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full
