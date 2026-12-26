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

"""Tests Orca commands and key echo in a window with no accessible application."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.fixture(name="xterm")
def _xterm(gtk_entry_completion: NativeAppSession, tmp_path: Path) -> Iterator[NativeAppSession]:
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


def _check_key_echo(session: NativeAppSession, setting: str, keys: list[tuple[int, str]]) -> None:
    """Checks each key with its category disabled and enabled, then disables all key echo."""

    for enabled in (False, True):
        session.orca.set("TypingEchoPresenter", setting, enabled)
        for key, name in keys:
            keyboard.tap_key(key)
            assert helpers.capture(session) == ([name] if enabled else [], []), name

    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    keyboard.tap_key(keys[0][0])
    assert helpers.capture(session) == ([], []), setting
    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", True)


@pytest.mark.native_app
def test_printable_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes letters, numbers, punctuation and spaces independently."""

    _check_key_echo(xterm, "AlphabeticKeysEnabled", [(keyboard.KEYSYM_A, "a")])
    _check_key_echo(xterm, "NumericKeysEnabled", [(keyboard.KEYSYM_7, "7")])
    _check_key_echo(xterm, "PunctuationKeysEnabled", [(keyboard.KEYSYM_COMMA, ",")])
    _check_key_echo(xterm, "SpaceEnabled", [(keyboard.KEYSYM_SPACE, "space")])


@pytest.mark.native_app
def test_modified_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes shifted characters but stays silent for Ctrl+A and Alt+A."""

    xterm.orca.set("TypingEchoPresenter", "ModifierKeysEnabled", False)
    for enabled in (False, True):
        xterm.orca.set("TypingEchoPresenter", "AlphabeticKeysEnabled", enabled)
        xterm.orca.set("TypingEchoPresenter", "PunctuationKeysEnabled", enabled)
        xterm.orca.set("TypingEchoPresenter", "NumericKeysEnabled", not enabled)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_A)
        assert helpers.capture(xterm) == (["A"] if enabled else [], [])
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_1)
        assert helpers.capture(xterm) == (["!"] if enabled else [], [])
        keyboard.tap_key(keyboard.KEYSYM_1)
        assert helpers.capture(xterm) == ([] if enabled else ["1"], [])

    for modifier in (keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_ALT_L):
        keyboard.press_chord([modifier], keyboard.KEYSYM_A)
        assert helpers.capture(xterm) == ([], [])


@pytest.mark.native_app
def test_space_with_character_echo(xterm: NativeAppSession) -> None:
    """Character echo presents a space even when echo of the space key is disabled."""

    xterm.orca.set("TypingEchoPresenter", "SpaceEnabled", False)
    xterm.orca.set("TypingEchoPresenter", "CharacterEchoEnabled", True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(xterm) == (["space"], [])


@pytest.mark.native_app
def test_dead_key_echo(xterm: NativeAppSession) -> None:
    """Orca says acute when pressing the dead acute key with diacritical key echo on."""

    _check_key_echo(xterm, "DiacriticalKeysEnabled", [(keyboard.KEYSYM_DEAD_ACUTE, "acute")])


@pytest.mark.native_app
def test_modifier_key_echo(xterm: NativeAppSession) -> None:
    """Orca identifies the modifier pressed, including either Orca modifier."""

    _check_key_echo(
        xterm,
        "ModifierKeysEnabled",
        [
            (keyboard.KEYSYM_SHIFT_L, "left shift"),
            (keyboard.KEYSYM_CONTROL_R, "right control"),
            (keyboard.KEYSYM_ALT_L, "left alt"),
            (keyboard.KEYSYM_SUPER_R, "right super"),
            (keyboard.KEYSYM_INSERT, "insert"),
            (keyboard.KEYSYM_KP_INSERT, "insert"),
        ],
    )


@pytest.mark.native_app
def test_function_and_navigation_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes function keys independently of arrows, Home and End."""

    _check_key_echo(
        xterm, "FunctionKeysEnabled", [(keyboard.KEYSYM_F1, "F1"), (keyboard.KEYSYM_F12, "F12")]
    )
    _check_key_echo(
        xterm,
        "NavigationKeysEnabled",
        [
            (keyboard.KEYSYM_LEFT, "left"),
            (keyboard.KEYSYM_RIGHT, "right"),
            (keyboard.KEYSYM_UP, "up"),
            (keyboard.KEYSYM_DOWN, "down"),
            (keyboard.KEYSYM_HOME, "home"),
            (keyboard.KEYSYM_END, "end"),
        ],
    )


@pytest.mark.native_app
def test_action_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes action keys and still runs Where Am I when pressing keypad Enter."""

    _check_key_echo(
        xterm,
        "ActionKeysEnabled",
        [
            (keyboard.KEYSYM_TAB, "tab"),
            (keyboard.KEYSYM_RETURN, "return"),
            (keyboard.KEYSYM_ESCAPE, "escape"),
            (keyboard.KEYSYM_BACKSPACE, "backspace"),
            (keyboard.KEYSYM_DELETE, "delete"),
            (keyboard.KEYSYM_PAGE_UP, "page up"),
            (keyboard.KEYSYM_PAGE_DOWN, "page down"),
        ],
    )

    message = "Could not find current location."
    for enabled in (False, True):
        xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", enabled)
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(xterm)
        assert spoken == (["enter", message] if enabled else [message])
        assert [line.full for line in brailled] == [message]


@pytest.mark.native_app
def test_missing_location_messages(xterm: NativeAppSession) -> None:
    """Orca reports a missing location with independent speech and braille detail."""

    xterm.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    xterm.orca.set("SpeechPresenter", "MessagesAreDetailed", False)
    keyboard.press_chord([keyboard.KEYSYM_INSERT, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_A)
    spoken, brailled = helpers.capture(xterm)
    assert spoken == ["Not found"]
    assert [line.full for line in brailled] == ["Could not find current location."]

    xterm.orca.set("SpeechPresenter", "MessagesAreDetailed", True)
    xterm.orca.set("BraillePresenter", "FlashMessagesAreDetailed", False)
    key, modifiers = xterm.orca.available_keybindings()[0]
    with xterm.orca.bound_command("presentSizeAndPositionHandler", key, modifiers):
        xterm.orca.press_bound_key(key)
        spoken, brailled = helpers.capture(xterm)
        assert spoken == ["Could not find current location."]
        assert [line.full for line in brailled] == ["Not found"]


@pytest.mark.native_app
def test_shifted_action_and_navigation_keys(xterm: NativeAppSession) -> None:
    """Orca echoes Shift+Page Up and Shift+Left according to their respective settings."""

    for action in (True, False):
        xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", action)
        xterm.orca.set("TypingEchoPresenter", "NavigationKeysEnabled", not action)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_PAGE_UP)
        assert helpers.capture(xterm) == (["page up"] if action else [], [])
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT)
        assert helpers.capture(xterm) == ([] if action else ["left"], [])


@pytest.mark.native_app
def test_ctrl_key_echo_disabled(xterm: NativeAppSession) -> None:
    """Orca stays silent for Ctrl+Backspace and Ctrl+Left when their echo is disabled."""

    for enabled in (False, True):
        xterm.orca.set("TypingEchoPresenter", "KeyEchoEnabled", enabled)
        xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", not enabled)
        xterm.orca.set("TypingEchoPresenter", "NavigationKeysEnabled", not enabled)
        for key in (keyboard.KEYSYM_BACKSPACE, keyboard.KEYSYM_LEFT):
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
            assert helpers.capture(xterm) == ([], [])


@pytest.mark.native_app
def test_alt_key_echo(xterm: NativeAppSession) -> None:
    """Orca stays silent for Alt+Tab and Ctrl+Alt+Left with both key categories enabled."""

    xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", True)
    xterm.orca.set("TypingEchoPresenter", "NavigationKeysEnabled", True)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(xterm) == ([], [])
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_LEFT)
    assert helpers.capture(xterm) == ([], [])


@pytest.mark.native_app
def test_ctrl_action_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes action keys pressed with Ctrl, including Ctrl+Shift+Tab."""

    xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", True)
    for key, name in (
        (keyboard.KEYSYM_BACKSPACE, "backspace"),
        (keyboard.KEYSYM_DELETE, "delete"),
        (keyboard.KEYSYM_TAB, "tab"),
        (keyboard.KEYSYM_PAGE_UP, "page up"),
        (keyboard.KEYSYM_PAGE_DOWN, "page down"),
        (keyboard.KEYSYM_RETURN, "return"),
        (keyboard.KEYSYM_ESCAPE, "escape"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
        assert helpers.capture(xterm) == ([name], []), name

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(xterm) == (["left tab"], [])


@pytest.mark.native_app
def test_ctrl_navigation_key_echo(xterm: NativeAppSession) -> None:
    """Orca echoes arrows, Home and End pressed with Ctrl."""

    xterm.orca.set("TypingEchoPresenter", "NavigationKeysEnabled", True)
    for key, name in (
        (keyboard.KEYSYM_LEFT, "left"),
        (keyboard.KEYSYM_RIGHT, "right"),
        (keyboard.KEYSYM_UP, "up"),
        (keyboard.KEYSYM_DOWN, "down"),
        (keyboard.KEYSYM_HOME, "home"),
        (keyboard.KEYSYM_END, "end"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
        assert helpers.capture(xterm) == ([name], []), name


@pytest.mark.native_app
def test_shift_tab_without_action_echo(xterm: NativeAppSession) -> None:
    """With action key echo off, only Shift can be heard when pressing Shift+Tab."""

    xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", False)
    for enabled in (False, True):
        xterm.orca.set("TypingEchoPresenter", "ModifierKeysEnabled", enabled)
        keyboard.press_key(keyboard.KEYSYM_SHIFT_L)
        try:
            assert helpers.capture(xterm) == (["left shift"] if enabled else [], [])
            keyboard.tap_key(keyboard.KEYSYM_TAB)
            assert helpers.capture(xterm) == ([], [])
        finally:
            keyboard.release_key(keyboard.KEYSYM_SHIFT_L)


@pytest.mark.native_app
@pytest.mark.parametrize("modifier_echo", [False, True])
def test_shift_tab_echo(xterm: NativeAppSession, modifier_echo: bool) -> None:
    """Orca says left tab when pressing Shift+Tab with or without modifier echo."""

    xterm.orca.set("TypingEchoPresenter", "ActionKeysEnabled", True)
    xterm.orca.set("TypingEchoPresenter", "ModifierKeysEnabled", modifier_echo)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(xterm) == (["left tab"], [])


@pytest.mark.native_app
def test_locking_key_echo(xterm: NativeAppSession) -> None:
    """Orca presents lock changes in speech and braille independently of key echo."""

    for enabled in (False, True):
        xterm.orca.set("TypingEchoPresenter", "KeyEchoEnabled", not enabled)
        xterm.orca.set("TypingEchoPresenter", "LockingKeysPresented", enabled)
        for key, name in (
            (keyboard.KEYSYM_CAPS_LOCK, "caps lock"),
            (keyboard.KEYSYM_NUM_LOCK, "num lock"),
        ):
            keyboard.tap_key(key)
            locked = helpers.capture(xterm)
            keyboard.tap_key(key)
            unlocked = helpers.capture(xterm)
            for state, (spoken, brailled) in (("on", locked), ("off", unlocked)):
                expected = [f"{name} {state}"] if enabled else []
                assert spoken == expected
                assert [line.full for line in brailled] == expected


@pytest.mark.native_app
def test_bypass_mode(xterm: NativeAppSession) -> None:
    """Orca echoes V instead of handling Insert+V in bypass mode and announces verbosity after."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    xterm.reader.wait_for_speech("Orca command keys off.")
    xterm.reader.wait_for_braille("Orca command keys off.")
    xterm.orca.press_orca_key(keyboard.KEYSYM_V)
    assert helpers.capture(xterm) == (["v"], [])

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
