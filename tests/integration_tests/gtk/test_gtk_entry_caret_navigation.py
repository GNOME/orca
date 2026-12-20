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

"""Tests caret navigation and selection in single-line entries."""

from __future__ import annotations

import os
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, input_event_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_ORCA_CONTROLS = "The screen reader is controlling the caret."
_APP_CONTROLS = "The application is controlling the caret."
_FIRST = "OrcaTwoEntries application frame Apple pie recipe $l"
_FIRST_VISIBLE = "Apple pie recipe $l"
_SECOND = "OrcaTwoEntries application frame Banana bread recipe $l"
_SECOND_VISIBLE = "Banana bread recipe $l"


@pytest.mark.native_app
def test_object_navigation(gtk_two_entries: NativeAppSession) -> None:
    """Orca reads each entry, the Apply button, the frame and navigation boundaries."""

    details = helpers.expected_for_gtk([], gtk4=["opens popup"])
    helpers.check_object_navigation(gtk_two_entries, "frame", 1, details)


@pytest.mark.native_app
def test_caret_navigation_in_an_entry(gtk_two_entries: NativeAppSession) -> None:
    """Tests caret navigation in an entry."""

    session = gtk_two_entries
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["A"]
    assert brailled[-1] == helpers.BrailleLine(1, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["p"]
    assert brailled[-1] == helpers.BrailleLine(2, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple"]
    assert brailled[-1] == helpers.BrailleLine(6, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.tap_key(keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["blank"]
    assert brailled[-1] == helpers.BrailleLine(17, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Banana bread recipe", "text"]
    assert brailled[-1] == helpers.BrailleLine(1, _SECOND, _SECOND_VISIBLE, "\x00" * 55)

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple pie recipe", "text"]
    assert brailled[-1] == helpers.BrailleLine(1, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple pie recipe"]
    assert brailled[-1] == helpers.BrailleLine(17, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple pie recipe"]
    assert brailled[-1] == helpers.BrailleLine(1, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
@pytest.mark.skipif(gtk.is_gtk4(), reason="Uses GTK3's focus notifications")
def test_caret_navigation_after_missing_focus_event(gtk_two_entries: NativeAppSession) -> None:
    """Right Arrow presents the character in the new entry after a missing focus event."""

    keyboard.tap_key(keyboard.KEYSYM_F6)
    assert helpers.capture(gtk_two_entries, wait_async=True) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(gtk_two_entries, wait_async=True) == (
        ["a"],
        [helpers.BrailleLine(2, _SECOND, _SECOND_VISIBLE, "\x00" * len(_SECOND))],
    )


@pytest.mark.native_app
def test_selection_in_an_entry(gtk_two_entries: NativeAppSession) -> None:
    """Tests selection in an entry."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1:]) == (
        ["A", "selected"],
        [helpers.BrailleLine(2, _FIRST, _FIRST_VISIBLE, "\x00" * 33 + "\xc0" + "\x00" * 18)],
    )

    keyboard.press_chord(
        [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
    )
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1:]) == (
        ["pple", "selected"],
        [helpers.BrailleLine(6, _FIRST, _FIRST_VISIBLE, "\x00" * 33 + "\xc0" * 5 + "\x00" * 14)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1:]) == (
        [" pie recipe", "selected"],
        [helpers.BrailleLine(17, _FIRST, _FIRST_VISIBLE, "\x00" * 33 + "\xc0" * 16 + "\x00" * 3)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple pie recipe", "unselected"]
    assert brailled[-1] == helpers.BrailleLine(1, _FIRST, _FIRST_VISIBLE, "\x00" * 52)

    session.orca.press_orca_key(keyboard.KEYSYM_UP, extra_modifiers=[keyboard.KEYSYM_SHIFT_L])
    assert helpers.capture(session) == (["No selected text."], [])


@pytest.mark.native_app
@pytest.mark.parametrize(
    "arrow", [keyboard.KEYSYM_LEFT, keyboard.KEYSYM_RIGHT], ids=["left", "right"]
)
def test_word_navigation_after_control_release(
    gtk_two_entries: NativeAppSession, arrow: int
) -> None:
    """Orca reads the last word when Control is released before the arrow."""

    input_event_helpers.check_word_navigation(gtk_two_entries, arrow)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "arrow",
    [
        pytest.param(
            keyboard.KEYSYM_LEFT,
            id="left",
            marks=pytest.mark.xfail(
                gtk.is_gtk4(),
                reason="GTK4 reports the end of a backward selection as the caret offset",
                raises=pytest.fail.Exception,
                strict=True,
            ),
        ),
        pytest.param(keyboard.KEYSYM_RIGHT, id="right"),
    ],
)
@pytest.mark.parametrize("release_order", input_event_helpers.SELECTION_RELEASES, ids="-".join)
def test_word_selection_release_order(
    gtk_two_entries: NativeAppSession, arrow: int, release_order: tuple[str, ...]
) -> None:
    """Orca announces and marks the word selected with Ctrl+Shift+Arrow."""

    input_event_helpers.check_word_selection(gtk_two_entries, arrow, release_order)


@pytest.mark.native_app
@pytest.mark.parametrize("first, second, released", input_event_helpers.INSERT_KEYS)
def test_overlapping_inserts(
    gtk_two_entries: NativeAppSession, first: int, second: int, released: int
) -> None:
    """Orca recognizes the Insert still held after the other Insert is released."""

    input_event_helpers.check_overlapping_inserts(gtk_two_entries, first, second, released)


@pytest.mark.native_app
@pytest.mark.parametrize("overlap", [False, True], ids=["keypad", "both-inserts"])
def test_keypad_modifier_release(gtk_two_entries: NativeAppSession, overlap: bool) -> None:
    """Keypad Insert modifies F12 until released with Num Lock on, then F types a letter."""

    input_event_helpers.check_keypad_modifier_release(gtk_two_entries, overlap)


@pytest.mark.native_app
def test_num_lock_turned_on_while_orca_modifier_is_held(gtk_two_entries: NativeAppSession) -> None:
    """After turning on Num Lock, V toggles verbosity until Keypad Insert is released."""

    session = gtk_two_entries
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.press_key(keyboard.KEYSYM_KP_INSERT)
    try:
        try:
            helpers.speech(session)
            keyboard.tap_key(keyboard.KEYSYM_NUM_LOCK)
            helpers.speech(session)
            keyboard.tap_key(keyboard.KEYSYM_V)
            assert helpers.speech(session) == ["Verbosity level: brief"]
        finally:
            keyboard.release_key(keyboard.KEYSYM_KP_INSERT)
        helpers.speech(session)
        keyboard.tap_key(keyboard.KEYSYM_V)
        assert helpers.speech(session) == ["v"]
    finally:
        keyboard.tap_key(keyboard.KEYSYM_NUM_LOCK)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "reload_keymap",
    [
        pytest.param(False, id="original"),
        pytest.param(True, id="reloaded"),
    ],
)
def test_caps_lock_as_orca_modifier(gtk_two_entries: NativeAppSession, reload_keymap: bool) -> None:
    """With the laptop layout, tapping Caps Lock then F presents a lowercase f."""

    session = gtk_two_entries
    display = os.environ["DISPLAY"]
    keymap = (
        subprocess.check_output(["xkbcomp", display, "-"], timeout=5) if reload_keymap else None
    )
    session.orca.call("CommandManager", "ToggleKeyboardLayout", False)
    if keymap is not None:
        subprocess.run(["xkbcomp", "-w0", "-", display], input=keymap, check=True, timeout=5)

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()

    keyboard.tap_key(keyboard.KEYSYM_CAPS_LOCK)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_F)
    spoken, brailled = helpers.capture(session)
    line = "fApple pie recipe $l"
    assert (spoken, brailled[-1:]) == (
        ["f"],
        [helpers.BrailleLine(2, line, line, "\x00" * len(line))],
    )
