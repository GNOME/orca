# Orca
#
# Copyright 2026 Emanuel Helms
# Author: Emanuel Helms <emanuel@helmsaccess.de>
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
def test_commands_work_after_capture_is_left_through_the_window_menu(
    preferences: NativeAppSession,
) -> None:
    """F10 during a capture and Cancel from the window menu leave Orca's commands working."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    preferences_helpers.choose_option(session, "Cancel")

    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Entering learn mode")
    session.reader.wait_for_braille("Learn mode")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Exiting learn mode")
    session.reader.wait_for_braille("Exiting learn mode")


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
