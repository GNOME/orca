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

"""Tests navigation and presentation choices on the Text Attributes page."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_LIST = (
    "orca application Screen Reader Preferences, Text Attributes, Default frame "
    "viewport viewport Text Attributes list box"
)
_REORDER = "Reorder toggle button not pressed"


def _check_row(
    session: NativeAppSession, name: str, mode: str, *, entering: bool = False, where: bool = False
) -> None:
    speech = [f"{name} list item" if where else name, f"{mode} combo box", _REORDER]
    if entering:
        speech.insert(0, "Text Attributes List with 38 items")
    spoken, brailled = helpers.capture(session)
    assert spoken == speech
    row = f"{name} {mode} combo box & y Reorder toggle button"
    full = f"{_LIST} {row}"
    assert brailled[-1] == helpers.BrailleLine(1, full, row[:32], "\x00" * len(full))


def _open_attributes(session: NativeAppSession) -> None:
    preferences_helpers.go_to_page(session, "Text Attributes")
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)


def _check_combo(session: NativeAppSession, name: str, mode: str, *, changed: bool = False) -> None:
    spoken, brailled = helpers.capture(session)
    text = f"{mode} combo box"
    assert spoken == [mode if changed else text]
    full = f"{_LIST} {name} {text}"
    assert brailled[-1] == helpers.BrailleLine(len(mode) + 2, full, text, "\x00" * len(full))


def _go_to_reorder(session: NativeAppSession, name: str) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_REORDER]
    text = "& y Reorder toggle button"
    full = f"{_LIST} {name} {text}"
    assert brailled[-1] == helpers.BrailleLine(1, full, text, "\x00" * len(full))


@pytest.mark.native_app
def test_attribute_controls(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab present the combo box. Where Am I identifies the attribute."""

    session = preferences
    _open_attributes(session)
    for name in ("background color", "family name"):
        _check_row(session, name, "Speak", entering=name == "background color")
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        _check_combo(session, name, "Speak")
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        _check_row(session, name, "Speak", where=True)
        _go_to_reorder(session, name)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        _check_combo(session, name, "Speak")
        if name == "background color":
            helpers.tab_and_swallow_presentation(session)
            keyboard.tap_key(keyboard.KEYSYM_TAB)


@pytest.mark.native_app
def test_attribute_presentation(preferences: NativeAppSession) -> None:
    """Arrows, Home, and End present each choice. Reopening presents the saved mode."""

    session = preferences
    _open_attributes(session)
    _check_row(session, "background color", "Speak", entering=True)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check_combo(session, "background color", "Speak")
    for key, mode in (
        (keyboard.KEYSYM_DOWN, "Mark in braille"),
        (keyboard.KEYSYM_DOWN, "Speak and mark"),
        (keyboard.KEYSYM_UP, "Mark in braille"),
        (keyboard.KEYSYM_HOME, "None"),
        (keyboard.KEYSYM_END, "Speak and mark"),
    ):
        keyboard.tap_key(key)
        _check_combo(session, "background color", mode, changed=True)
    preferences_helpers.save_and_reopen(session)
    _open_attributes(session)
    _check_row(session, "background color", "Speak and mark", entering=True)


def _go_to_family_name(session: NativeAppSession) -> None:
    _open_attributes(session)
    _check_row(session, "background color", "Speak", entering=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_row(session, "family name", "Speak")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check_combo(session, "family name", "Speak")


def _move_family_name(session: NativeAppSession, key: int, item: str) -> None:
    _go_to_reorder(session, "family name")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.drain(quiescence_timeout=0.2)
    keyboard.tap_key(key)
    session.reader.wait_for_speech(item)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


@pytest.mark.native_app
def test_move_attribute_up(preferences: NativeAppSession) -> None:
    """Moving family name up one and saving preserves its new position and presentation."""

    session = preferences
    _go_to_family_name(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _check_combo(session, "family name", "Speak and mark", changed=True)
    _move_family_name(session, keyboard.KEYSYM_DOWN, "Move up one")
    _check_row(session, "family name", "Speak and mark")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_row(session, "background color", "Speak")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _check_row(session, "family name", "Speak and mark")
    preferences_helpers.save_and_reopen(session)
    _open_attributes(session)
    _check_row(session, "family name", "Speak and mark", entering=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_row(session, "background color", "Speak")


@pytest.mark.native_app
def test_move_attribute_down(preferences: NativeAppSession) -> None:
    """Move down one keeps focus on family name and places it after foreground color."""

    session = preferences
    _go_to_family_name(session)
    _go_to_reorder(session, "family name")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.drain(quiescence_timeout=0.2)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Move up one")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Move down one"]
    full = f"{_LIST} family name &=y Reorder toggle button Move down one"
    assert brailled[-1] == helpers.BrailleLine(1, full, "Move down one", "\x00" * len(full))
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _check_row(session, "family name", "Speak")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _check_row(session, "foreground color", "Speak")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_row(session, "family name", "Speak")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Move to bottom leaves the presentation mode and Reorder button out of the row.",
    raises=AssertionError,
    strict=True,
)
def test_move_attribute_to_bottom(preferences: NativeAppSession) -> None:
    """Where Am I presents the full row after moving family name to the bottom."""

    session = preferences
    _go_to_family_name(session)
    _move_family_name(session, keyboard.KEYSYM_END, "Move to bottom")
    session.reader.wait_for_speech("family name")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_row(session, "family name", "Speak", where=True)
