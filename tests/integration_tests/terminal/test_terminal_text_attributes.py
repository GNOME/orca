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

"""Integration tests for terminal text attributes."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers
from tests.integration_tests.apps import terminal
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_ASCII = "Green tea today"
_ACCENTED = "Caf\u00e9 cr\u00e8me today"


def _read_line(
    session: NativeAppSession, line_number: int
) -> tuple[list[str], list[helpers.BrailleLine]]:
    """Reads the requested line with Orca controlling the caret."""

    terminal_helpers.settle(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    terminal_helpers.settle(session)
    helpers.move_to_top(session)
    for _ in range(line_number - 2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    return helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "line_number, text, speech",
    [
        pytest.param(2, _ASCII, "Green  underline tea underline off  today\n", id="ascii"),
        pytest.param(
            3,
            _ACCENTED,
            "Caf\u00e9  underline cr\u00e8me underline off  today\n",
            id="accented",
            marks=pytest.mark.xfail(
                terminal.selected_toolkit() == "gtk4",
                reason="VTE reports byte offsets instead of character offsets "
                "(https://gitlab.gnome.org/GNOME/vte/-/work_items/2987)",
                raises=AssertionError,
                strict=True,
            ),
        ),
    ],
)
def test_speak_underline(
    terminal_text_attributes: NativeAppSession, line_number: int, text: str, speech: str
) -> None:
    """Down announces the start and end of the underlined word."""

    session = terminal_text_attributes
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "always")
    # Konsole exposes no underline attribute.
    if terminal.selected_toolkit() == "konsole":
        speech = text + "\n"
    assert _read_line(session, line_number) == (
        [speech],
        [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "line_number, text, mask",
    [
        pytest.param(2, _ASCII, "\x00" * 6 + "\x80" * 3 + "\x00" * 6, id="ascii"),
        pytest.param(3, _ACCENTED, "\x00" * 5 + "\x80" * 5 + "\x00" * 6, id="accented"),
    ],
)
@pytest.mark.xfail(
    terminal.selected_toolkit() in ("gtk3", "gtk4"),
    reason="VTE returns an inclusive end offset for text attribute runs "
    "(https://gitlab.gnome.org/GNOME/vte/-/work_items/2987)",
    raises=AssertionError,
    strict=True,
)
def test_braille_underline(
    terminal_text_attributes: NativeAppSession, line_number: int, text: str, mask: str
) -> None:
    """Down shows dot 8 only under the underlined word."""

    session = terminal_text_attributes
    session.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "off")
    session.orca.set("BraillePresenter", "TextAttributesIndicator", "dot8")
    session.orca.set("TextAttributeManager", "AttributesToBraille", ["underline"])
    if terminal.selected_toolkit() == "konsole":
        mask = "\x00" * len(text)
    assert _read_line(session, line_number) == (
        [text + "\n"],
        [helpers.BrailleLine(1, text, text, mask)],
    )
