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

"""Tests typing echo in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("text", "word", "sentence", "expected"),
    [
        ("Cats nap.", False, False, []),
        ("Cats nap.", True, True, ["Cats nap."]),
        ("Cats nap", False, True, []),
        ("Cats nap", True, True, ["nap"]),
        ("Cats nap", True, False, ["nap"]),
        ("Cats nap. ", True, True, []),
        ("Cats nap. Dogs play.", False, True, ["Dogs play."]),
    ],
)
def test_echo_on_return(
    writer: NativeAppSession, text: str, word: bool, sentence: bool, expected: list[str]
) -> None:
    """Pressing Return echoes the completed sentence or the last word."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    writer.orca.set("TypingEchoPresenter", "CharacterEchoEnabled", False)
    writer.orca.set("TypingEchoPresenter", "WordEchoEnabled", word)
    writer.orca.set("TypingEchoPresenter", "SentenceEchoEnabled", sentence)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    keyboard.type_text(text)
    helpers.capture(writer, wait_async=True, quiescence=0.2)

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(writer, wait_async=True, quiescence=0.2) == (
        expected,
        [helpers.BrailleLine(1, " $l", " $l", None)],
    )


@pytest.mark.native_app
def test_split_paragraph(writer: NativeAppSession) -> None:
    """Return echoes the completed sentence and displays the rest of the paragraph."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("TypingEchoPresenter", "KeyEchoEnabled", False)
    writer.orca.set("TypingEchoPresenter", "SentenceEchoEnabled", True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    keyboard.type_text("Cats nap.X")
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    helpers.capture(writer, wait_async=True, quiescence=0.2)

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
    assert spoken == ["Cats nap."]
    assert brailled[-1] == helpers.BrailleLine(1, "X $l", "X $l", "\x00" * 4)
