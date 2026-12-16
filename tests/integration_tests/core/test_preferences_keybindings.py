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

"""Tests editing keybindings in Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("confirm", [True, False], ids=["confirm", "cancel"])
def test_edit_keybinding(preferences: NativeAppSession, confirm: bool) -> None:
    """Enter adds F8 to the command and Escape leaves it unbound."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    message = "Key captured: F8. Press enter to confirm."
    session.reader.wait_for_speech(message)
    session.reader.wait_for_braille(message)

    keyboard.tap_key(keyboard.KEYSYM_RETURN if confirm else keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken == ([command, "F8"] if confirm else [command])
    assert brailled[-1].full.endswith(command + (" F8" if confirm else ""))


def _confirm_captured_binding(session: NativeAppSession, binding: str) -> None:
    """Checks the captured key and confirms it as the binding for Quit."""

    spoken, brailled = helpers.capture(session)
    message = f"Key captured: {binding}. Press enter to confirm."
    assert message in spoken
    assert any(line.full == message for line in brailled)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken == [command, binding]
    assert brailled[-1].full.endswith(f"{command} {binding}")


def _bind_quit_to_f8(session: NativeAppSession) -> None:
    """Assigns F8 to Quit and leaves the change unsaved."""

    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Quit the screen reader application")
    session.reader.wait_for_braille("Quit the screen reader application F8")


def _return_to_quit(session: NativeAppSession) -> None:
    """Reopens Screen Reader Management and moves to Quit."""

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Screen Reader Preferences, Screen Reader Management")
    session.reader.drain(quiescence_timeout=0.25)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Quit the screen reader application", consume=False)


def _check_quit_binding(session: NativeAppSession) -> None:
    """Checks that Quit is presented with F8."""

    spoken, brailled = helpers.capture(session)
    assert spoken[-2:] == ["Quit the screen reader application", "F8"]
    assert brailled[-1].full.endswith("Quit the screen reader application F8")


@pytest.mark.native_app
def test_confirm_after_binding_conflict(preferences: NativeAppSession) -> None:
    """After Orca rejects Orca+H, pressing Enter again presents Quit with its original F8."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Key captured: Orca+h")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    conflict = "The key entered is already bound to Enter learn mode"
    session.reader.wait_for_speech(conflict)
    session.reader.wait_for_braille(conflict)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _check_quit_binding(session)


@pytest.mark.native_app
def test_confirm_empty_binding(preferences: NativeAppSession) -> None:
    """Enter on an unbound command presents the command without announcing a removal."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken == [command]
    assert brailled[-1].full.endswith(command)
    assert all("The keybinding has been removed." not in line.full for line in brailled)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key", [keyboard.KEYSYM_DELETE, keyboard.KEYSYM_BACKSPACE], ids=["delete", "backspace"]
)
def test_remove_keybinding(preferences: NativeAppSession, key: int) -> None:
    """Delete or Backspace asks for confirmation and Enter presents Quit without F8."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    keyboard.tap_key(key)
    message = "Key binding deleted. Press enter to confirm."
    session.reader.wait_for_speech(message)
    session.reader.wait_for_braille(message)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken == [command]
    assert any(line.full == "The keybinding has been removed." for line in brailled)
    assert brailled[-1].full.endswith(command)


@pytest.mark.native_app
def test_capture_modified_delete(preferences: NativeAppSession) -> None:
    """Pressing Ctrl+Delete before confirming removal binds Quit to Control+Delete."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    session.reader.wait_for_speech("Key binding deleted. Press enter to confirm.")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_DELETE)
    _confirm_captured_binding(session, "Control+Delete")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Key capture continues counting past a triple click.",
    raises=AssertionError,
    strict=True,
)
def test_capture_after_triple_click(preferences: NativeAppSession) -> None:
    """The fifth press of F9 presents and assigns a double click."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    for binding in ("F9", "F9 (double click)", "F9 (triple click)", "F9"):
        keyboard.tap_key(keyboard.KEYSYM_F9)
        message = f"Key captured: {binding}. Press enter to confirm."
        session.reader.wait_for_speech(message)
        session.reader.wait_for_braille(message)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F9)
    _confirm_captured_binding(session, "F9 (double click)")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Key capture includes the Orca modifier after it has been released.",
    raises=AssertionError,
    strict=True,
)
def test_capture_after_releasing_orca_modifier(preferences: NativeAppSession) -> None:
    """After releasing Orca+F8, pressing F9 presents and assigns F9 alone."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: Orca+F8")
    session.reader.wait_for_braille("Key captured: Orca+F8")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F9)
    _confirm_captured_binding(session, "F9")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Returning to Commands discards unsaved keybindings.",
    raises=AssertionError,
    strict=True,
)
def test_unsaved_binding_after_page_change(preferences: NativeAppSession) -> None:
    """Orca presents F8 on Quit after visiting Speech and after saving and reopening."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    preferences_helpers.go_to_page(session, "Speech")
    preferences_helpers.go_to_commands(session)
    _return_to_quit(session)
    _check_quit_binding(session)

    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_first_command(session)
    _check_quit_binding(session)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Switching keyboard layouts hides pending changes to bindings.",
    raises=AssertionError,
    strict=True,
)
@pytest.mark.parametrize("check_conflict", [False, True], ids=["binding", "conflict"])
def test_unsaved_binding_after_layout_change(
    preferences: NativeAppSession, check_conflict: bool
) -> None:
    """Returning to Desktop presents F8 on Quit and reports a conflict if F8 is reused."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    session.reader.drain(quiescence_timeout=0.25)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Keyboard Layout Desktop combo box")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Laptop")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Desktop")
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Screen Reader Management")
    _return_to_quit(session)
    if not check_conflict:
        _check_quit_binding(session)
        return

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Display the preferences window")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Orca+space selected")
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    conflict = "The key entered is already bound to Quit the screen reader application"
    assert spoken == [conflict]
    assert any(line.full == conflict for line in brailled)
