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

"""Tests recording keys for commands in another keyboard layout."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_QUIT = "Quit the screen reader application"
_LAPTOP = "[default/keybindings]\nkeyboard-layout='laptop'\n"
_DESKTOP = "[default/keybindings]\nkeyboard-layout='desktop'\n"

# X keycodes of the US 9, Y and Q keys. With several layouts loaded, looking up a keysym
# can give the key of another layout, so these keys are pressed by keycode.
_KEY_9, _KEY_Y, _KEY_Q = 18, 29, 24


def _record_for_quit(
    session: NativeAppSession,
    modifiers: list[int],
    keycode: int,
    captured: str,
    *,
    caps_lock_during_capture: bool = False,
) -> None:
    """Records the modifiers and the key with keycode for Quit and confirms with Enter."""

    preferences_helpers.start_keybinding_capture(session)
    session.reader.drain()
    if caps_lock_during_capture:
        keyboard.tap_key(keyboard.KEYSYM_CAPS_LOCK)
        session.reader.wait_for_speech("caps lock on")
        session.reader.drain()
    keyboard.press_chord_on_keycode(modifiers, keycode)
    session.reader.wait_for_speech(f"Key captured: {captured}. Press enter to confirm.")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


def _check_refused(session: NativeAppSession, command: str) -> None:
    conflict = f"The key entered is already bound to {command}"
    spoken, brailled = helpers.capture(session)
    assert spoken == [conflict]
    assert [line.full for line in brailled] == [conflict, " $l"]


def _switch_layout() -> None:
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_SHIFT_L)


@pytest.mark.native_app
@pytest.mark.parametrize("layouts", ["fr"], indirect=True, scope="module")
@pytest.mark.parametrize("preferences", [_LAPTOP], indirect=True, ids=["laptop"])
@pytest.mark.parametrize("shift", [False, True], ids=["refused", "with-shift"])
def test_key_of_orca_9_in_french(
    layouts: None,  # pylint: disable=unused-argument
    preferences: NativeAppSession,
    shift: bool,
) -> None:
    """In the French layout, the key of Orca+9 types ccedilla.

    Caps Lock and that key runs Route the pointer to the current item, so it is refused.
    Caps Lock, Shift and that key has no binding, so it is accepted.
    """

    session = preferences
    if not shift:
        _record_for_quit(session, [keyboard.KEYSYM_CAPS_LOCK], _KEY_9, "Orca+ccedilla")
        _check_refused(session, "Route the pointer to the current item")
        return

    binding = "Orca+Shift+ccedilla"
    _record_for_quit(session, [keyboard.KEYSYM_CAPS_LOCK, keyboard.KEYSYM_SHIFT_L], _KEY_9, binding)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_QUIT, binding]
    assert f"The new key is: {binding}" in [line.full for line in brailled]


@pytest.mark.native_app
@pytest.mark.parametrize("layouts", ["us+de:2"], indirect=True, scope="module")
@pytest.mark.parametrize("preferences", [_LAPTOP], indirect=True, ids=["laptop"])
def test_key_in_the_second_layout(
    layouts: None,  # pylint: disable=unused-argument
    preferences: NativeAppSession,
) -> None:
    """With English (US) and German loaded and German active, the US Y key types z.

    Caps Lock and that key runs Cycles to the next structural navigation mode (Orca+z),
    so it is refused.
    """

    session = preferences
    _switch_layout()
    try:
        _record_for_quit(session, [keyboard.KEYSYM_CAPS_LOCK], _KEY_Y, "Orca+y")
        _check_refused(session, "Cycles to the next structural navigation mode")
    finally:
        _switch_layout()


@pytest.mark.native_app
@pytest.mark.parametrize("layouts", ["us+fr:2"], indirect=True, scope="module")
@pytest.mark.parametrize("preferences", [_DESKTOP], indirect=True, ids=["desktop"])
@pytest.mark.parametrize("during_capture", [False, True], ids=["before", "during-capture"])
def test_key_with_caps_lock_on(
    layouts: None,  # pylint: disable=unused-argument
    preferences: NativeAppSession,
    during_capture: bool,
) -> None:
    """With English (US) and French loaded, French active and Caps Lock on, the US Q key types a.

    Insert, Shift and that key runs Show actions list (Orca+Shift+a), so it is refused, also when
    Caps Lock is turned on after the capture started.
    """

    session = preferences
    _switch_layout()
    if not during_capture:
        keyboard.tap_key(keyboard.KEYSYM_CAPS_LOCK)
    try:
        _record_for_quit(
            session,
            [keyboard.KEYSYM_INSERT, keyboard.KEYSYM_SHIFT_L],
            _KEY_Q,
            "Orca+Shift+q",
            caps_lock_during_capture=during_capture,
        )
        _check_refused(session, "Show actions list")
    finally:
        keyboard.tap_key(keyboard.KEYSYM_CAPS_LOCK)
        _switch_layout()
