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

"""Shared test data and keyboard setup for file-manager tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import FileManagerSession

LONG_NAME = "long filename for testing braille panning and file navigation.txt"


def start_at_first_file(session: FileManagerSession) -> None:
    """Presses End then Home to start on the first item."""

    for key in (keyboard.KEYSYM_END, keyboard.KEYSYM_HOME):
        keyboard.tap_key(key)
        helpers.capture(session)


def flash(message: str) -> helpers.BrailleLine:
    """Returns the braille displayed for a message."""

    return helpers.BrailleLine(0, message, message[:32], "\x00" * len(message))


def check_icon_clipboard(
    session: FileManagerSession,
    file_speech: list[str],
    file_braille: helpers.BrailleLine,
    *,
    selection_message: str = "",
) -> None:
    """Checks copying one icon, cutting the next, and pasting it into an empty folder."""

    start_at_first_file(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)

    for key, message in (
        (keyboard.KEYSYM_C, "Copied selection to clipboard."),
        (keyboard.KEYSYM_X, "Cut selection to clipboard."),
    ):
        if key == keyboard.KEYSYM_X:
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
            helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
        session.reader.wait_for_speech(message, consume=False)
        spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.3)
        if selection_message:
            assert spoken in ([selection_message, message], [message, selection_message])
        else:
            assert spoken == [message]
        assert brailled[-len(spoken) :] == [flash(text) for text in spoken]

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, wait_async=True, quiescence=0.5)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    session.reader.wait_for_speech(file_speech[-1], consume=False)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    message = "Pasted contents from clipboard."
    assert spoken == [message, *file_speech]
    assert brailled[-2:] == [flash(message), file_braille]
