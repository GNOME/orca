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

# pylint: disable=too-many-arguments,too-many-positional-arguments
"""Tests flat review by line, word, and character in a GTK3 text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_flat_review_by_line_word_and_character(gtk_text_view: NativeAppSession) -> None:
    """Tests reviewing lines, words, and characters with the flat review keypad commands."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    # KP_Subtract toggles flat review on; discard its key echo and entry announcement.
    keyboard.tap_key(keyboard.KEYSYM_KP_SUBTRACT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    first = (
        helpers.expected_for_gtk(["Line one.\n"], gtk4=["Line one."]),
        [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )
    second = (
        ["Line two has additional words to make it long enough that "],
        [
            helpers.BrailleLine(
                1,
                "Line two has additional words to make it long enough that  $l",
                "Line two has additional words to",
                "\x00" * 61,
            )
        ],
    )

    continuation = (
        helpers.expected_for_gtk(["the text view wraps it.\n"], gtk4=["the text view wraps it."]),
        [
            helpers.BrailleLine(
                1, "the text view wraps it. $l", "the text view wraps it. $l", "\x00" * 26
            )
        ],
    )
    third = (
        helpers.expected_for_gtk(["Line three.\n"], gtk4=["Line three."]),
        [helpers.BrailleLine(1, "Line three. $l", "Line three. $l", "\x00" * 14)],
    )
    for key, expected in (
        (keyboard.KEYSYM_KP_UP, first),
        (keyboard.KEYSYM_KP_PAGE_UP, second),
        (keyboard.KEYSYM_KP_PAGE_UP, continuation),
        (keyboard.KEYSYM_KP_PAGE_UP, third),
        (keyboard.KEYSYM_KP_HOME, continuation),
        (keyboard.KEYSYM_KP_HOME, second),
        (keyboard.KEYSYM_KP_HOME, first),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == expected

    keyboard.tap_key(keyboard.KEYSYM_KP_BEGIN)
    assert helpers.capture(session) == (
        ["Line "],
        [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_RIGHT)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["one.\n"], gtk4=["one."]),
        [helpers.BrailleLine(6, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_LEFT)
    assert helpers.capture(session) == (
        ["Line "],
        [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_DOWN)
    assert helpers.capture(session) == (
        ["L"],
        [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_DOWN)
    assert helpers.capture(session) == (
        ["i"],
        [helpers.BrailleLine(2, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_END)
    assert helpers.capture(session) == (
        ["L"],
        [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
    )


@pytest.mark.native_app
def test_focus_tracking_off_keeps_review_location(gtk_text_view: NativeAppSession) -> None:
    """Tests that FocusTracking=off keeps the review location when the caret moves."""

    session = gtk_text_view
    # The previous test leaves flat review on; exit then re-enter from a known position.
    helpers.toggle_flat_review(session)
    helpers.move_to_top(session)
    helpers.toggle_flat_review(session)

    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        assert helpers.capture(session) == (
            helpers.expected_for_gtk(["Line one.\n"], gtk4=["Line one."]),
            [helpers.BrailleLine(1, "Line one. $l", "Line one. $l", "\x00" * 12)],
        )
    finally:
        session.orca.set("FlatReviewPresenter", "FocusTracking", 1)
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_focus_tracking_auto_follows_caret(gtk_text_view: NativeAppSession) -> None:
    """Tests that FocusTracking=auto moves the review location when the caret moves."""

    session = gtk_text_view
    helpers.move_to_top(session)
    helpers.toggle_flat_review(session)

    session.orca.set("FlatReviewPresenter", "FocusTracking", 1)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()

        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        assert helpers.capture(session) == (
            ["Line two has additional words to make it long enough that "],
            [
                helpers.BrailleLine(
                    1,
                    "Line two has additional words to make it long enough that  $l",
                    "Line two has additional words to",
                    "\x00" * 61,
                )
            ],
        )
    finally:
        session.orca.set("FlatReviewPresenter", "FocusTracking", 1)
        helpers.toggle_flat_review(session)


def _move_focus_to_review_after(session: NativeAppSession, nav: int) -> list[str]:
    """Reviews from the top of the text view, navigates by nav, routes focus, returns speech."""

    ((key, mods),) = session.orca.available_keybindings(1)
    session.orca.bind_command("move_focus_to_review", key, mods)
    session.orca.refresh_keybindings()
    try:
        helpers.move_to_top(session)
        helpers.toggle_flat_review(session)
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()
        keyboard.tap_key(nav)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()
        session.orca.press_bound_key(key)
        spoken, _braille = helpers.capture(session)
        return spoken
    finally:
        helpers.toggle_flat_review(session)
        session.orca.unbind_command("move_focus_to_review")
        session.orca.refresh_keybindings()


@pytest.mark.native_app
def test_move_focus_to_review_announces_line(gtk_text_view: NativeAppSession) -> None:
    """Tests that move-focus-to-review announces the line when the review crossed lines."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    assert _move_focus_to_review_after(session, keyboard.KEYSYM_KP_PAGE_UP) == [
        "Line two has additional words to make it long enough that "
    ]


@pytest.mark.native_app
def test_move_focus_to_review_announces_word(gtk_text_view: NativeAppSession) -> None:
    """Tests that move-focus-to-review announces the word when the review crossed words."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    assert _move_focus_to_review_after(
        session, keyboard.KEYSYM_KP_RIGHT
    ) == helpers.expected_for_gtk(["one.\n"], gtk4=["one."])


@pytest.mark.native_app
def test_move_focus_to_review_announces_character(gtk_text_view: NativeAppSession) -> None:
    """Tests that move-focus-to-review announces the character within the same word."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    assert _move_focus_to_review_after(session, keyboard.KEYSYM_KP_PAGE_DOWN) == ["i"]


@pytest.mark.native_app
@pytest.mark.parametrize("braille", [False, True], ids=["keypad", "braille"])
@pytest.mark.parametrize(
    "steps, key, word, line, cursor",
    [
        (1, keyboard.KEYSYM_KP_LEFT, "one.\n", "Line one. $l", 10),
        (2, keyboard.KEYSYM_KP_RIGHT, "three.\n", "Line three. $l", 12),
    ],
)
def test_review_shorter_line(
    gtk_text_view: NativeAppSession,
    steps: int,
    key: int,
    word: str,
    line: str,
    cursor: int,
    braille: bool,
) -> None:
    """Reviewing above or below a wrapped line presents the adjacent shorter line."""

    session = gtk_text_view
    helpers.move_to_top(session)
    for _ in range(steps):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session, wait_async=True)
    cursor = helpers.expected_for_gtk(cursor, gtk4=1)
    if braille:
        session.orca.press_braille_key("LNUP" if key == keyboard.KEYSYM_KP_LEFT else "LNDN")
    else:
        session.orca.press_orca_key(key)
    try:
        assert helpers.capture(session) == (
            [] if braille else [helpers.expected_for_gtk(word, gtk4="Line ")],
            [helpers.BrailleLine(cursor, line, line, "\x00" * len(line))],
        )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_flat_review_final_blank_line(gtk_text_view: NativeAppSession) -> None:
    """After Return, review moves up to the last text line and back down to the blank line."""

    session = gtk_text_view
    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    assert helpers.capture(session) == (
        ["Last line."],
        [helpers.BrailleLine(11, "Last line. $l", "Last line. $l", "\x00" * 13)],
    )
    helpers.toggle_flat_review(session)

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session)
    blank = (["blank"], [helpers.BrailleLine(1, " $l", " $l", "\x00" * 3)])
    session.orca.press_orca_key(keyboard.KEYSYM_KP_LEFT)
    assert helpers.capture(session) == (
        ["Last "],
        [helpers.BrailleLine(1, "Last line. $l", "Last line. $l", "\x00" * 13)],
    )
    session.orca.press_orca_key(keyboard.KEYSYM_KP_RIGHT)
    assert helpers.capture(session) == blank
    helpers.toggle_flat_review(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    assert helpers.capture(session) == blank
    helpers.toggle_flat_review(session)

    session.orca.set("SpeechPresenter", "SpeakBlankLines", False)
    try:
        session.orca.press_orca_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert helpers.capture(session) == (
            helpers.expected_for_gtk(["Last line.\n"], gtk4=["Last line."]),
            [
                helpers.BrailleLine(
                    helpers.expected_for_gtk(11, gtk4=10),
                    "Last line. $l",
                    "Last line. $l",
                    "\x00" * 13,
                )
            ],
        )
    finally:
        session.orca.set("SpeechPresenter", "SpeakBlankLines", True)
        helpers.toggle_flat_review(session)
        keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
        helpers.capture(session)


@pytest.mark.native_app
def test_find_regular_expression(gtk_text_view: NativeAppSession) -> None:
    """Find Next and Find Previous present matching words on different lines."""

    helpers.check_flat_review_find(gtk_text_view, newline=helpers.expected_for_gtk("\n", gtk4=""))


@pytest.mark.native_app
def test_flat_review_panning(gtk_text_view: NativeAppSession) -> None:
    """Orca reviews the word at the new braille position after panning right and left."""

    helpers.check_flat_review_panning(
        gtk_text_view,
        "Line two has additional words to make it long enough that ",
        "the text view wraps it.",
        "that ",
        28,
    )


@pytest.mark.native_app
def test_braille_line_navigation(gtk_text_view: NativeAppSession) -> None:
    """Line Up from the final blank line shows the last text line and Line Down returns."""

    helpers.check_braille_line_navigation(gtk_text_view)


@pytest.mark.native_app
def test_review_indented_line(gtk_text_view: NativeAppSession) -> None:
    """Reviewing a long word keeps the leading spaces on the braille display."""

    session = gtk_text_view
    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    line = "    " + "abcdefgh" * 5
    keyboard.type_text(line)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    try:
        text = f"{line} $l"
        assert helpers.capture(session) == (
            [line],
            [helpers.BrailleLine(5, text, text[:32], "\x00" * len(text))],
        )
    finally:
        helpers.toggle_flat_review(session)
