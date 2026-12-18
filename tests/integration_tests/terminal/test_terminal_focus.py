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

"""Tests reading and reviewing two terminals."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("remove_previous", [False, True], ids=["retained", "removed"])
def test_say_all_after_terminal_focus_change(
    terminal_focus: NativeAppSession,
    remove_previous: bool,
) -> None:
    """Tests that Say All uses the newly focused terminal's caret offset."""

    session = terminal_focus
    terminal_helpers.settle(session)
    session.orca.set("SayAllPresenter", "Style", "line")
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["The screen reader is controlling the caret."]
    assert brailled[-1].full == "The screen reader is controlling the caret."
    try:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Last line.\n"]
        assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Last line.")
        keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
        assert helpers.speech(session, quiescence=0.5, overall=10.0) == ["Last line.\n"]

        keyboard.tap_key(keyboard.KEYSYM_F7 if remove_previous else keyboard.KEYSYM_F6)
        terminal_helpers.settle(session)
        keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
        assert helpers.speech(session, quiescence=0.5, overall=10.0) == [
            "Second terminal.\n",
            "Final line.\n",
        ]
    finally:
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        terminal_helpers.settle(session)


@pytest.mark.native_app
def test_flat_review_previous_line_stays_at_top(terminal_focus: NativeAppSession) -> None:
    """Tests that holding previous line keeps flat review at the top of the window."""

    session = terminal_focus
    keyboard.tap_key(keyboard.KEYSYM_F6)
    terminal_helpers.settle(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Second terminal.\n"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Second terminal. $l")

    session.orca.press_orca_key(keyboard.KEYSYM_KP_HOME)
    spoken, brailled = helpers.capture(session)
    first_line = "First terminal has a longer opening line."
    assert spoken == [first_line + "\n"]
    assert brailled[-1].full == first_line + " $l"

    keyboard.press_key(keyboard.KEYSYM_KP_HOME)
    try:
        time.sleep(1.5)
    finally:
        keyboard.release_key(keyboard.KEYSYM_KP_HOME)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == [first_line + "\n"]
    assert brailled[-1].full == first_line + " $l"


@pytest.mark.native_app
def test_braille_review_between_terminals(terminal_focus: NativeAppSession) -> None:
    """Line Up and Line Down cross the blank line between two terminals."""

    session = terminal_focus
    keyboard.tap_key(keyboard.KEYSYM_F6)
    terminal_helpers.settle(session)
    session.orca.press_orca_key(keyboard.KEYSYM_KP_END)
    assert helpers.capture(session) == (
        ["blank"],
        [helpers.BrailleLine(17, "Second terminal. $l", "Second terminal. $l", "\x00" * 19)],
    )
    for key, line in (
        ("LNUP", " $l"),
        ("LNUP", "Last line. $l"),
        ("LNUP", "First terminal has a longer opening line. $l"),
        ("LNDN", "Last line. $l"),
        ("LNDN", " $l"),
        ("LNDN", "Second terminal. $l"),
        ("LNDN", "Final line. $l"),
    ):
        session.orca.press_braille_key(key)
        assert helpers.capture(session) == (
            [],
            [helpers.BrailleLine(1, line, line[:32], "\x00" * len(line))],
        )
