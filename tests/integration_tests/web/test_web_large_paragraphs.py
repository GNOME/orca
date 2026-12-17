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

"""Tests paragraph navigation and the paragraphs dialog in a large document."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _next(session: BrowserSession, keysym: int) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keysym)
    return helpers.capture(session, overall=10)


def _previous(session: BrowserSession, keysym: int) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keysym)
    return helpers.capture(session, overall=10)


def _row_braille(text: str) -> helpers.BrailleLine:
    full = f" Paragraph column header {text}"
    return helpers.BrailleLine(1, full, text[:32], "\x00" * len(full))


@pytest.mark.native_app
def test_short_and_blank_paragraphs(web_large_paragraphs: BrowserSession) -> None:
    """P and Shift+P present short and blank paragraphs. The dialog omits blank rows."""

    session = web_large_paragraphs
    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    helpers.move_to_top(session)

    assert _next(session, keyboard.KEYSYM_P) == (
        ["main content", "First valid paragraph."],
        [helpers.BrailleLine(1, "First valid paragraph.", "First valid paragraph.", "\x00" * 22)],
    )

    x = (["x"], [helpers.BrailleLine(1, "x", "x", "\x00")])
    xy = (["xy"], [helpers.BrailleLine(1, "xy", "xy", "\x00" * 2)])
    assert _next(session, keyboard.KEYSYM_P) == x
    assert _next(session, keyboard.KEYSYM_P) == xy
    assert _previous(session, keyboard.KEYSYM_P) == x

    assert _next(session, keyboard.KEYSYM_U) == (
        ["Link in short paragraph", "link"],
        [helpers.BrailleLine(1, "Link in short paragraph", "Link in short paragraph", "\xc0" * 23)],
    )

    assert _next(session, keyboard.KEYSYM_P) == (
        ["After short paragraphs."],
        [helpers.BrailleLine(1, "After short paragraphs.", "After short paragraphs.", "\x00" * 23)],
    )

    assert _previous(session, keyboard.KEYSYM_B) == (
        ["leaving main content.", "Add one paragraph", "button"],
        [
            helpers.BrailleLine(
                1, "Add one paragraph button", "Add one paragraph button", "\x00" * 24
            )
        ],
    )

    assert _next(session, keyboard.KEYSYM_RETURN) == ([], [])

    helpers.move_to_top(session)

    assert _next(session, keyboard.KEYSYM_P) == (
        ["main content", "First valid paragraph."],
        [helpers.BrailleLine(1, "First valid paragraph.", "First valid paragraph.", "\x00" * 22)],
    )

    blank = (["blank"], [helpers.BrailleLine(1, "", "", None)])
    assert _next(session, keyboard.KEYSYM_P) == blank
    assert _next(session, keyboard.KEYSYM_P) == x
    assert _previous(session, keyboard.KEYSYM_P) == blank
    assert _next(session, keyboard.KEYSYM_P) == x
    assert _next(session, keyboard.KEYSYM_P) == xy

    assert _next(session, keyboard.KEYSYM_U) == (
        ["Link in short paragraph", "link"],
        [helpers.BrailleLine(1, "Link in short paragraph", "Link in short paragraph", "\xc0" * 23)],
    )

    assert _previous(session, keyboard.KEYSYM_P) == xy

    assert _next(session, keyboard.KEYSYM_U) == (
        ["Link in short paragraph", "link"],
        [helpers.BrailleLine(1, "Link in short paragraph", "Link in short paragraph", "\xc0" * 23)],
    )

    assert _next(session, keyboard.KEYSYM_P) == (
        ["After short paragraphs."],
        [helpers.BrailleLine(1, "After short paragraphs.", "After short paragraphs.", "\x00" * 23)],
    )

    assert _next(session, keyboard.KEYSYM_U) == (
        ["Link in long paragraph", "link"],
        [helpers.BrailleLine(1, "Link in long paragraph", "Link in long paragraph", "\xc0" * 22)],
    )

    assert _next(session, keyboard.KEYSYM_P) == (
        ["Following accepted paragraph."],
        [
            helpers.BrailleLine(
                1, "Following accepted paragraph.", "Following accepted paragraph.", "\x00" * 29
            )
        ],
    )

    for _ in range(5):
        _next(session, keyboard.KEYSYM_P)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_P)
    assert helpers.capture(session, quiescence=0.1, wait_async=True) == (
        ["Loading.  Please wait."],
        [helpers.BrailleLine(0, "Loading.  Please wait.", "Loading.  Please wait.", "\x00" * 22)],
    )
    helpers.focus_window("Paragraphs: ")

    assert helpers.capture(session, wait_async=True) == (
        [
            "Paragraphs: 2499 items found dialog",
            "table with 2499 rows 1 column",
            "Visible heading text.",
            "11 of 2499",
        ],
        [
            helpers.BrailleLine(
                1,
                "orca application Paragraphs: 2499 items found dialog",
                "Paragraphs: 2499 items found dia",
                "\x00" * 52,
            ),
            _row_braille("Visible heading text."),
        ],
    )

    rows = [
        "First valid paragraph.",
        "x",
        "xy",
        "Link in short paragraph",
        "After short paragraphs.",
        "With Link in long paragraph and surrounding text.",
        "Following accepted paragraph.",
        "Long paragraph preview. " * 8 + "Long par...",
        "Text after leading spaces.",
        "Visible paragraph text.",
    ]
    for position, text in enumerate(rows, 1):
        key = keyboard.KEYSYM_HOME if position == 1 else keyboard.KEYSYM_DOWN
        assert _next(session, key) == (
            [text, f"{position} of 2499"],
            [_row_braille(text)],
        )

    assert _next(session, keyboard.KEYSYM_DOWN) == (
        ["Visible heading text.", "11 of 2499", "selected"],
        [
            _row_braille("Visible heading text."),
            helpers.BrailleLine(0, "selected", "selected", "\x00" * 8),
        ],
    )

    assert _next(session, keyboard.KEYSYM_UP) == (
        ["Visible paragraph text.", "10 of 2499", "selected"],
        [
            _row_braille("Visible heading text."),
            _row_braille("Visible paragraph text."),
            helpers.BrailleLine(0, "selected", "selected", "\x00" * 8),
        ],
    )

    assert _next(session, keyboard.KEYSYM_UP) == (
        ["Text after leading spaces.", "9 of 2499", "selected"],
        [
            _row_braille("Visible paragraph text."),
            _row_braille("Text after leading spaces."),
            helpers.BrailleLine(0, "selected", "selected", "\x00" * 8),
        ],
    )

    _next(session, keyboard.KEYSYM_ESCAPE)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
