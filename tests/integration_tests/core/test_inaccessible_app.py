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

"""Tests Orca commands in a window with no accessible application."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.fixture
def xterm(gtk_entry_completion: NativeAppSession, tmp_path: Path) -> Iterator[NativeAppSession]:
    """Moves from an accessible window to xterm."""

    session = gtk_entry_completion
    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", True)
    with helpers.xterm_window(tmp_path):
        session.reader.drain()
        yield session


def _toggle_sleep_mode(session: NativeAppSession, state: str) -> None:
    modifiers = [keyboard.KEYSYM_SHIFT_L, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_CONTROL_L]
    keyboard.press_chord(modifiers, keyboard.KEYSYM_Q)
    expected = f"Sleep mode {state} for an unknown application."
    spoken, brailled = helpers.capture(session)
    assert spoken == [expected]
    assert [line.full for line in brailled] == [expected]


@pytest.mark.native_app
def test_bypass_mode(xterm: NativeAppSession) -> None:
    """Orca ignores Orca+V in bypass mode and announces verbosity after leaving it."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    xterm.reader.wait_for_speech("Orca command keys off.")
    xterm.reader.wait_for_braille("Orca command keys off.")
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    assert helpers.capture(xterm) == ([], [])

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    xterm.reader.wait_for_speech("Orca command keys on.")
    xterm.reader.wait_for_braille("Orca command keys on.")
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    xterm.reader.wait_for_speech("Verbosity level: brief")
    xterm.reader.wait_for_braille("Verbosity level: brief")


@pytest.mark.native_app
def test_leave_bypass_mode_on_window_switch(xterm: NativeAppSession) -> None:
    """Orca resumes presenting commands when switching from xterm to an accessible window."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    xterm.reader.wait_for_speech("Orca command keys off.")
    xterm.reader.wait_for_braille("Orca command keys off.")

    helpers.focus_window("Entry completion")
    xterm.reader.wait_for_speech("Start")
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    xterm.reader.wait_for_speech("Verbosity level: brief")
    xterm.reader.wait_for_braille("Verbosity level: brief")


@pytest.mark.native_app
def test_learn_mode(xterm: NativeAppSession) -> None:
    """Orca describes Orca+T in learn mode and announces exiting on Escape."""

    xterm.orca.press_orca_key(keyboard.KEYSYM_H)
    xterm.reader.wait_for_speech("Entering learn mode")
    xterm.reader.wait_for_braille("Learn mode")
    xterm.orca.press_orca_key(keyboard.KEYSYM_T)
    xterm.reader.wait_for_speech("Present current time")
    xterm.reader.wait_for_braille("Present current time")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    xterm.reader.wait_for_speech("Exiting learn mode")
    xterm.reader.wait_for_braille("Exiting learn mode")


@pytest.mark.native_app
def test_global_preferences(xterm: NativeAppSession) -> None:
    """Orca+Space opens and presents global preferences from xterm."""

    xterm.orca.press_orca_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader")
    xterm.reader.wait_for_speech("Screen Reader Preferences, Profiles")
    xterm.reader.wait_for_braille("Screen Reader Preferences, Profiles")


@pytest.mark.native_app
def test_application_preferences(xterm: NativeAppSession) -> None:
    """Orca reports unavailable preferences in xterm and names the app after switching back."""

    xterm.orca.press_orca_key(keyboard.KEYSYM_SPACE, [keyboard.KEYSYM_CONTROL_L])
    expected = "Cannot open preferences for an unknown application."
    spoken, brailled = helpers.capture(xterm)
    assert spoken == [expected]
    assert [line.full for line in brailled] == [expected]

    helpers.focus_window("Entry completion")
    xterm.reader.drain()
    xterm.orca.press_orca_key(keyboard.KEYSYM_SPACE, [keyboard.KEYSYM_CONTROL_L])
    helpers.focus_window("Screen Reader")
    title = "Screen Reader Preferences for OrcaEntryCompletion"
    xterm.reader.wait_for_speech(title)
    xterm.reader.wait_for_braille(title)


@pytest.mark.native_app
def test_toggle_sleep_mode(xterm: NativeAppSession) -> None:
    """Orca announces both sleep mode changes and echoes keys only after waking up."""

    _toggle_sleep_mode(xterm, "enabled")
    keyboard.tap_key(keyboard.KEYSYM_A)
    assert helpers.capture(xterm) == ([], [])
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    assert helpers.capture(xterm) == ([], [])

    _toggle_sleep_mode(xterm, "disabled")
    keyboard.tap_key(keyboard.KEYSYM_A)
    assert helpers.speech(xterm) == ["a"]


@pytest.mark.native_app
def test_leave_sleep_mode_on_window_switch(xterm: NativeAppSession) -> None:
    """Orca resumes commands in an accessible window and echoes keys on return to xterm."""

    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    xterm.reader.wait_for_speech("Verbosity level: brief")
    xterm.reader.wait_for_braille("Verbosity level: brief")
    _toggle_sleep_mode(xterm, "enabled")

    helpers.focus_window("Entry completion")
    xterm.reader.drain()
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    xterm.reader.wait_for_speech("Verbosity level: verbose")
    xterm.reader.wait_for_braille("Verbosity level: verbose")

    helpers.focus_window(helpers.XTERM_TITLE)
    assert helpers.capture(xterm) == ([], [])
    keyboard.tap_key(keyboard.KEYSYM_A)
    assert helpers.speech(xterm) == ["a"]
    _toggle_sleep_mode(xterm, "enabled")
    keyboard.tap_key(keyboard.KEYSYM_A)
    assert helpers.capture(xterm) == ([], [])
