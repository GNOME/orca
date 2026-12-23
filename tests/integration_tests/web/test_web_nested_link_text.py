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

"""Tests presentation of links whose text is inside a nested inline element."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from orca.output_reader import SpeechRecord
from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

_PLAIN = "\x00"
_LINK = "\xc0"
_PARAGRAPH_VOICES = [
    ("Use ", "default"),
    ("ARIA", "uppercase"),
    (" to ", "default"),
    ("label", "hyperlink"),
    ("link", "system"),
    (" an ", "default"),
    ("HTML", "uppercase"),
    (" form.", "default"),
]


def _line(full: str, mask: str) -> helpers.BrailleLine:
    return helpers.BrailleLine(1, full, full[:32], mask)


def _check_paragraph_voices(session: BrowserSession) -> None:
    """Checks the voices and braille for the paragraph containing abbreviations."""

    spoken, brailled = helpers.capture_records(session)
    assert [(record.text, record.voice_type) for record in spoken] == _PARAGRAPH_VOICES
    assert brailled == [
        _line("Use ARIA to label an HTML form.", _PLAIN * 12 + _LINK * 5 + _PLAIN * 14)
    ]


@pytest.mark.native_app
def test_line_navigation_over_nested_link_text(web_nested_link_text: BrowserSession) -> None:
    """Tests line navigation over nested link text."""

    session = web_nested_link_text
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "glossary entry for RLS", "link", " now."],
        [
            _line(
                "Jump to the glossary entry for RLS now.",
                _PLAIN * 12 + _LINK * 22 + _PLAIN * 5,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "localStorage", "link", " glossary entry now."],
        [
            _line(
                "Jump to the localStorage glossary entry now.",
                _PLAIN * 12 + _LINK * 12 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "bold term", "link", " glossary entry now."],
        [
            _line(
                "Jump to the bold term glossary entry now.",
                _PLAIN * 12 + _LINK * 9 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "grant/", "revoke", "link", " glossary entry now."],
        [
            _line(
                "Jump to the grant/revoke glossary entry now.",
                _PLAIN * 12 + _LINK * 12 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "sessionStorage", "link"],
        [_line("Jump to the sessionStorage", _PLAIN * 12 + _LINK * 14)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "one", " and ", "two", "link", " glossary entry now."],
        [
            _line(
                "Jump to the one and two glossary entry now.",
                _PLAIN * 12 + _LINK * 11 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "wrapped", "link", " glossary entry now."],
        [
            _line(
                "Jump to the wrapped glossary entry now.",
                _PLAIN * 12 + _LINK * 7 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "chart", "image link", " glossary entry now."],
        [
            _line(
                "Jump to the chart image glossary entry now.",
                _PLAIN * 12 + _LINK * 11 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "read", "write", "link", " glossary entry now."],
        [
            _line(
                "Jump to the read write glossary entry now.",
                _PLAIN * 12 + _LINK * 4 + _PLAIN + _LINK * 5 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "get", "set", "link", " glossary entry now."],
        [
            _line(
                "Jump to the get set glossary entry now.",
                _PLAIN * 12 + _LINK * 3 + _PLAIN + _LINK * 3 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "redgreenblue", "link", " glossary entry now."],
        [
            _line(
                "Jump to the redgreenblue glossary entry now.",
                _PLAIN * 12 + _LINK * 12 + _PLAIN * 20,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["open", "close", "heading 1"],
        [_line("open close h1", _PLAIN * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Jump to the ", "north", "link"],
        [_line("Jump to the north ", _PLAIN * 12 + _LINK * 5 + _PLAIN)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["south", "link"],
        [_line("south ", _LINK * 5 + _PLAIN)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["east", "link", " glossary entry now."],
        [_line("east glossary entry now.", _LINK * 4 + _PLAIN * 20)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_paragraph_voices(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _check_paragraph_voices(session)


@pytest.mark.native_app
def test_word_navigation_over_nested_link_text(web_nested_link_text: BrowserSession) -> None:
    """Tests word navigation over nested link text."""

    session = web_nested_link_text
    helpers.move_to_bottom(session)
    helpers.speech(session)

    expected = [
        # Firefox includes the period in the word boundary; retain both for browser review.
        *helpers.expected_for_browser(session, [["."], ["After"]], firefox=[["After."]]),
        ["after"],
        ["here"],
        ["link "],
        ["a "],
        ["Before "],
        ["fox"],
        ["brown "],
        ["quick "],
        ["The "],
    ]
    for utterances in expected:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
        assert helpers.speech(session) == utterances

    for utterances in [["The "], ["quick "], ["brown "], ["fox"], ["Before "], ["a "]]:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        assert helpers.speech(session) == utterances


@pytest.mark.native_app
def test_tab_navigation_over_nested_link_text(web_nested_link_text: BrowserSession) -> None:
    """Tests tab navigation over nested link text."""

    session = web_nested_link_text
    helpers.reset_web_state(session)

    for text in (
        "glossary entry for RLS",
        "localStorage",
        "bold term",
        "grant/revoke",
        "sessionStorage",
        "one and two",
        "wrapped",
        "chart",
        "readwrite",
        "getset",
        "redgreenblue",
        "north south east",
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        assert helpers.capture(session) == (
            [text, "link"],
            [helpers.BrailleLine(1, text, text, _LINK * len(text))],
        )


@pytest.mark.native_app
def test_say_all_over_nested_link_text(web_nested_link_text: BrowserSession) -> None:
    """Tests Say All over nested link text."""

    session = web_nested_link_text
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken = helpers.speech_records(session)
    texts = [record.text for record in spoken]
    assert texts == [
        "Nested link text",
        "Jump to the ",
        "glossary entry for RLS",
        "link",
        " now.",
        "Jump to the ",
        "localStorage",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "bold term",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "grant/",
        "revoke",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "sessionStorage",
        "link",
        "Jump to the ",
        "one",
        " and ",
        "two",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "wrapped",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "chart",
        "image",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "read",
        "write",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "get",
        "set",
        "link",
        " glossary entry now.",
        "Jump to the ",
        "redgreenblue",
        "link",
        " glossary entry now.",
        "open",
        "close",
        "heading 1",
        "Jump to the ",
        "north",
        "south",
        "east",
        "link",
        " glossary entry now.",
        *(text for text, _voice in _PARAGRAPH_VOICES),
        "The quick brown fox",
        "link",
        "heading 2",
        "Before ",
        "a link here",
        "link",
        " after",
        "heading 3",
        "After.",
    ]
    start = texts.index("Use ")
    paragraph = spoken[start : start + len(_PARAGRAPH_VOICES)]
    assert [(record.text, record.voice_type) for record in paragraph] == _PARAGRAPH_VOICES


@pytest.mark.native_app
def test_nested_link_text_uses_the_hyperlink_voice(web_nested_link_text: BrowserSession) -> None:
    """Tests that nested link text uses the hyperlink voice."""

    session = web_nested_link_text
    helpers.move_to_top(session)

    for text in ("glossary entry for RLS", "localStorage", "bold term"):
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        record = session.reader.wait_for_speech(text, timeout=3.0)
        assert record.voice_type == "hyperlink", (
            f"{text!r}: expected the hyperlink voice, got {record.voice_type!r}"
        )

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    record = session.reader.wait_for_speech(" glossary entry now.", timeout=3.0)
    assert record.voice_type == "default", (
        f"Text outside the link: expected the default voice, got {record.voice_type!r}"
    )


@pytest.mark.native_app
def test_say_all_uses_the_hyperlink_voice(web_nested_link_text: BrowserSession) -> None:
    """Tests that Say All uses the hyperlink voice for nested link text."""

    session = web_nested_link_text
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    helpers.move_to_top(session)

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    records = session.reader.drain(quiescence_timeout=0.3, overall_timeout=15.0)
    voices = {r.text: r.voice_type for r in records if isinstance(r, SpeechRecord)}

    for text in ("glossary entry for RLS", "localStorage", "bold term", "revoke"):
        assert voices.get(text) == "hyperlink", (
            f"{text!r}: expected the hyperlink voice, got {voices.get(text)!r}"
        )

    assert voices.get("Jump to the ") == "default"


@pytest.mark.native_app
def test_paragraph_voices(web_nested_link_text: BrowserSession) -> None:
    """P and Shift+P restore the default voice after uppercase text and a link."""

    session = web_nested_link_text
    helpers.reset_web_state(session)
    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    keyboard.tap_key(keyboard.KEYSYM_2)
    helpers.capture(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_P)
    _check_paragraph_voices(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_P)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_P)
    _check_paragraph_voices(session)
