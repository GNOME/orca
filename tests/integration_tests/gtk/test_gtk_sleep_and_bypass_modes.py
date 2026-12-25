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

"""Tests sleep mode and bypass mode in a text view."""

from __future__ import annotations

import os
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession

_SLEEP_MODE_MODIFIERS = [
    keyboard.KEYSYM_SHIFT_L,
    keyboard.KEYSYM_ALT_L,
    keyboard.KEYSYM_CONTROL_L,
]
_RUSSIAN_KEYMAP = b"""
xkb_keymap {
    xkb_keycodes { include "evdev+aliases(qwerty)" };
    xkb_types { include "complete" };
    xkb_compatibility { include "complete" };
    xkb_symbols { include "pc+ru+us:2+inet(evdev)" };
};
"""


def _toggle_sleep_mode(session: NativeAppSession) -> list[str]:
    keyboard.press_chord(_SLEEP_MODE_MODIFIERS, keyboard.KEYSYM_Q)
    spoken, brailled = helpers.capture(session)
    assert [line.full for line in brailled] == spoken
    return spoken


@pytest.mark.native_app
def test_toggle_sleep_mode_for_application(gtk_text_view: NativeAppSession) -> None:
    """Orca passes KP_Insert to the application in sleep mode and uses it again after."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["i"]
    assert brailled[-1].visible == "Line one. $l"
    assert _toggle_sleep_mode(session) == ["Sleep mode enabled for OrcaTextView."]
    # KP_Insert turns on overwrite mode in the text view, so A replaces the i.
    keyboard.tap_key(keyboard.KEYSYM_KP_INSERT)
    keyboard.tap_key(keyboard.KEYSYM_A)
    keyboard.tap_key(keyboard.KEYSYM_KP_INSERT)
    assert helpers.capture(session) == ([], [])
    assert _toggle_sleep_mode(session) == ["Sleep mode disabled for OrcaTextView."]

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["a"]
    assert brailled[-1].visible == "Lane one. $l"

    keyboard.press_chord([keyboard.KEYSYM_KP_INSERT], keyboard.KEYSYM_V)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Verbosity level: brief"]
    assert brailled[-1].full == "Verbosity level: brief"
    keyboard.press_chord([keyboard.KEYSYM_KP_INSERT], keyboard.KEYSYM_V)
    helpers.capture(session)


@pytest.mark.native_app
def test_leave_application_in_sleep_mode(gtk_text_view: NativeAppSession, tmp_path: Path) -> None:
    """Orca commands work in xterm after leaving an application in sleep mode."""

    session = gtk_text_view
    helpers.move_to_bottom(session)

    enabled = "Sleep mode enabled for OrcaTextView."
    assert _toggle_sleep_mode(session) == [enabled]
    with helpers.xterm_window(tmp_path):
        session.reader.drain()
        for message in ("Verbosity level: brief", "Verbosity level: verbose"):
            session.orca.press_orca_key(keyboard.KEYSYM_V)
            spoken, brailled = helpers.capture(session)
            assert spoken == [message]
            assert brailled[-1].full == message

        helpers.focus_window("OrcaTextView")
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [enabled]
        assert brailled[-1].full == enabled

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == ([], [])
    assert _toggle_sleep_mode(session) == ["Sleep mode disabled for OrcaTextView."]


@pytest.mark.native_app
def test_toggle_bypass_mode_for_application(gtk_text_view: NativeAppSession) -> None:
    """Orca reads text and passes Insert to the application in bypass mode."""

    session = gtk_text_view
    helpers.move_to_bottom(session)

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Orca command keys off."]
    assert [line.full for line in brailled] == spoken

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["."]
    assert brailled[-1] == helpers.BrailleLine(10, "Last line. $l", "Last line. $l", "\x00" * 13)

    # Insert turns on overwrite mode in the text view, so Space replaces the space.
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_INSERT)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    brailled = helpers.capture(session)[1]
    assert brailled[-1] == helpers.BrailleLine(6, "Last line. $l", "Last line. $l", "\x00" * 13)
    keyboard.tap_key(keyboard.KEYSYM_INSERT)
    helpers.capture(session)

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Orca command keys on."]
    assert [line.full for line in brailled] == spoken

    session.orca.press_orca_key(keyboard.KEYSYM_V)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Verbosity level: brief"]
    assert brailled[-1].full == "Verbosity level: brief"
    session.orca.press_orca_key(keyboard.KEYSYM_V)
    helpers.capture(session)


@pytest.mark.native_app
def test_sleep_mode_keeps_keymap_loaded_by_another_client(gtk_text_view: NativeAppSession) -> None:
    """With the desktop layout, a keymap loaded after Orca started stays after sleep mode."""

    display = os.environ.get("ORCA_TEST_XVFB_DISPLAY")
    if not display or display != os.environ.get("DISPLAY"):
        pytest.fail("This test requires the integration wrapper's Xvfb display.")

    session = gtk_text_view
    helpers.move_to_bottom(session)
    original = subprocess.check_output(["xkbcomp", display, "-"], timeout=5)
    try:
        subprocess.run(
            ["xkbcomp", "-w0", "-", display], input=_RUSSIAN_KEYMAP, check=True, timeout=5
        )
        assert _toggle_sleep_mode(session) == ["Sleep mode enabled for OrcaTextView."]
        assert _toggle_sleep_mode(session) == ["Sleep mode disabled for OrcaTextView."]
        keyboard.tap_key(keyboard.KEYSYM_V)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["\u043c"]
        assert brailled[-1] == helpers.BrailleLine(
            12, "Last line.\u043c $l", "Last line.\u043c $l", "\x00" * 14
        )
    finally:
        subprocess.run(["xkbcomp", "-w0", "-", display], input=original, check=True, timeout=5)
