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

"""Tests for Orca's learn mode."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_learn_mode_announces_orca_t_binding(gtk_text_view: NativeAppSession) -> None:
    """Orca+H enters learn mode, Orca+T announces its binding, Escape exits."""

    session = gtk_text_view
    session.reader.reset()

    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Entering learn mode")
    session.reader.wait_for_braille("Learn mode")

    session.orca.press_orca_key(keyboard.KEYSYM_T)
    session.reader.wait_for_speech("Present current time")
    session.reader.wait_for_braille("Present current time")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Exiting learn mode")
    session.reader.wait_for_braille("Exiting learn mode")


@pytest.mark.native_app
def test_learn_mode_letter_and_double_press(gtk_text_view: NativeAppSession) -> None:
    """Learn mode names a letter and describes the command for pressing Orca+KP Enter twice."""

    session = gtk_text_view
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_braille("Learn mode")
    session.reader.reset()
    try:
        keyboard.tap_key(keyboard.KEYSYM_A)
        assert helpers.speech(session) == ["a"]

        session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER, click_count=2)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["enter", "Present the status bar"]
        assert brailled[-1].full == "Present the status bar"
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        session.reader.wait_for_speech("Exiting learn mode")


@pytest.mark.native_app
def test_learn_mode_phonetic_spelling(gtk_text_view: NativeAppSession) -> None:
    """Pressing B twice in learn mode makes Orca say "b" followed by "bravo"."""

    session = gtk_text_view
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_braille("Learn mode")
    session.reader.reset()
    try:
        keyboard.tap_key(keyboard.KEYSYM_B, click_count=2)
        spoken, brailled = helpers.capture(session)
        assert brailled == []
        assert spoken == ["b", "bravo"]
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        session.reader.wait_for_speech("Exiting learn mode")


@pytest.mark.native_app
def test_exit_learn_mode_after_closing_preferences(gtk_text_view: NativeAppSession) -> None:
    """Orca announces entering and exiting learn mode as Preferences closes."""

    session = gtk_text_view
    preferences_helpers.open_preferences(session)
    preferences_helpers.choose_option(session, "Cancel")

    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Entering learn mode")
    session.reader.wait_for_braille("Learn mode")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Exiting learn mode")
    session.reader.wait_for_braille("Exiting learn mode")


@pytest.mark.native_app
def test_list_shortcuts(gtk_text_view: NativeAppSession) -> None:
    """F2 exits learn mode and lists commands and their key bindings."""

    session = gtk_text_view
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_braille("Learn mode")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F2)
    title_pattern = r"[1-9]\d* Screen reader commands found\."
    helpers.focus_window(re.compile(title_pattern))
    try:
        spoken, brailled = helpers.capture(session, wait_async=True)
        title = spoken[2]
        assert re.fullmatch(f"{title_pattern} dialog", title)
        assert spoken == [
            "F2",
            "Exiting learn mode.",
            title,
            "Screen Reader Management expanded 3 items",
            "tree level 1",
        ]
        assert [line.full for line in brailled] == [
            "Exiting learn mode.",
            f"orca application {title}",
            " Command column header Screen Reader Management expanded TREE LEVEL 1 ",
        ]

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == [
            "Display the application preferences window",
            "tree level 2 Orca+Control+space",
        ]
        assert brailled[-1].full == (
            " Command column header Display the application preferences window"
            " TREE LEVEL 2 Orca+Control+space"
        )

        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Key Binding column header Orca+Control+space"]
        assert brailled[-1].full == " Key Binding column header Orca+Control+space"
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


@pytest.mark.native_app
def test_braille_keys_in_learn_mode(gtk_text_view: NativeAppSession) -> None:
    """Learn mode describes the braille keys and lets the user pan through the description."""

    session = gtk_text_view
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_braille("Learn mode")
    session.reader.reset()
    above = "Move flat review to the word above the current word"
    below = "Move flat review to the word below the current word"
    try:
        for key, speech, text, visible in (
            ("LNUP", [above], above, above[:32]),
            ("FWINRT", [], above, "above the current word"),
            ("FWINLT", [], above, above[:32]),
            ("LNDN", [below], below, below[:32]),
        ):
            session.orca.press_braille_key(key)
            assert helpers.capture(session) == (
                speech,
                [helpers.BrailleLine(0, text, visible, "\x00" * len(text))],
            )
        for key, cell, text in (
            ("HOME", 0, "Return to object with keyboard focus"),
            ("ROUTE", 3, "Process a cursor routing key"),
            ("CUTBEGIN", 5, "Mark the beginning of a text selection"),
            ("CUTLINE", 8, "Mark the end of a text selection"),
        ):
            session.orca.press_braille_key(key, cell)
            assert helpers.capture(session) == (
                [text],
                [helpers.BrailleLine(0, text, text[:32], "\x00" * len(text))],
            )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        session.reader.wait_for_speech("Exiting learn mode")
