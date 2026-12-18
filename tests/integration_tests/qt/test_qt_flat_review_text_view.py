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

"""Tests flat review in a Qt text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_review_wrapped_line(qt_text_view: NativeAppSession) -> None:
    """Reviews both parts of a wrapped line on the way to the next paragraph and back."""

    session = qt_text_view
    helpers.move_to_top(session)
    second = "Line two has additional words to make it long enough that"
    if qt.is_qt5():
        continuation = "the text view wraps it."
    else:
        second += " the"
        continuation = "text view wraps it."

    for key, text in (
        (keyboard.KEYSYM_KP_UP, "Line one."),
        (keyboard.KEYSYM_KP_PAGE_UP, second),
        (keyboard.KEYSYM_KP_PAGE_UP, continuation),
        (keyboard.KEYSYM_KP_PAGE_UP, "Line three."),
        (keyboard.KEYSYM_KP_HOME, continuation),
        (keyboard.KEYSYM_KP_HOME, second),
        (keyboard.KEYSYM_KP_HOME, "Line one."),
    ):
        keyboard.tap_key(key)
        full = text + " $l"
        assert helpers.capture(session) == (
            [text],
            [helpers.BrailleLine(1, full, full[:32], "\x00" * len(full))],
        )


@pytest.mark.native_app
def test_find_regular_expression(qt_text_view: NativeAppSession) -> None:
    """Find Next and Find Previous present matching words on different lines."""

    helpers.check_flat_review_find(qt_text_view)


@pytest.mark.native_app
def test_flat_review_panning(qt_text_view: NativeAppSession) -> None:
    """Orca reviews the word at the new braille position after panning right and left."""

    line = "Line two has additional words to make it long enough that"
    if qt.is_qt5():
        helpers.check_flat_review_panning(qt_text_view, line, "the text view wraps it.", "that", 27)
    else:
        helpers.check_flat_review_panning(
            qt_text_view, line + " the", "text view wraps it.", "the", 31
        )


@pytest.mark.native_app
def test_braille_line_navigation(qt_text_view: NativeAppSession) -> None:
    """Line Up from the final blank line shows the last text line and Line Down returns."""

    helpers.check_braille_line_navigation(qt_text_view)


@pytest.mark.native_app
@pytest.mark.parametrize("braille", [False, True], ids=["keypad", "braille"])
def test_review_to_window_title_and_back(qt_text_view: NativeAppSession, braille: bool) -> None:
    """Review moves up through the first line to the window title and back to the text."""

    session = qt_text_view
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
    helpers.capture(session)
    session.orca.press_orca_key(keyboard.KEYSYM_KP_END)
    helpers.capture(session)
    try:
        for key, command, word, line, cursor in (
            (keyboard.KEYSYM_KP_LEFT, "LNUP", "one.", "Line one. $l", 9),
            (keyboard.KEYSYM_KP_LEFT, "LNUP", "OrcaTextView", "OrcaTextView $l", 12),
            (keyboard.KEYSYM_KP_RIGHT, "LNDN", "Line ", "Line one. $l", 1),
        ):
            if braille:
                session.orca.press_braille_key(command)
            else:
                session.orca.press_orca_key(key)
            assert helpers.capture(session) == (
                [] if braille else [word],
                [helpers.BrailleLine(cursor, line, line, "\x00" * len(line))],
            )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_braille_review_shorter_line_below(qt_text_view: NativeAppSession) -> None:
    """Line Down stops on the shorter line and Line Up keeps the new column."""

    session = qt_text_view
    helpers.move_to_top(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        helpers.capture(session)
    session.orca.press_orca_key(keyboard.KEYSYM_KP_END)
    helpers.capture(session)
    continuation = "the text view wraps it. $l" if qt.is_qt5() else "text view wraps it. $l"
    try:
        for key, line in (("LNDN", "Line three. $l"), ("LNUP", continuation)):
            session.orca.press_braille_key(key)
            assert helpers.capture(session) == (
                [],
                [helpers.BrailleLine(11, line, line, "\x00" * len(line))],
            )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_copy_and_append(qt_text_view: NativeAppSession) -> None:
    """Copies and appends reviewed text from the first two lines of a text view."""

    session = qt_text_view
    helpers.move_to_top(session)
    second = "Line two has additional words to make it long enough that"
    if not qt.is_qt5():
        second += " the"
    helpers.toggle_flat_review(session)
    try:
        helpers.check_flat_review_clipboard(session, "Line one.", second, "two ")
    finally:
        helpers.toggle_flat_review(session)
