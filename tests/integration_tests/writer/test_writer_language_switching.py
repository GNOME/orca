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

"""Tests automatic language switching in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["languages.fodt"], indirect=True),
]


_Spoken = list[tuple[str, str, str, str]]


def _presented(writer: NativeAppSession, **kwargs: float) -> tuple[_Spoken, int, str]:
    """Returns the text, language, dialect, and voice of each thing spoken, and the braille."""

    spoken, brailled = helpers.capture_records(writer, wait_async=True, quiescence=0.25, **kwargs)
    return (
        [(record.text, record.language, record.dialect, record.voice_name) for record in spoken],
        brailled[-1].cursor_cell,
        brailled[-1].full,
    )


_SEVERAL_LANGUAGES_LINE = [
    ("Say ", "en", "us", "Test American voice"),
    ("buongiorno", "it", "it", "Test Italian voice"),
    (" or ", "en", "us", "Test American voice"),
    ("bonjour", "fr", "fr", ""),
    (" today.", "en", "us", "Test American voice"),
]

_SEVERAL_LANGUAGES_BRAILLE = "Say buongiorno or bonjour today. $l"

# The first line of a document is shown with the objects which contain it.
_ANCESTORS = (
    "soffice application languages.fodt — LibreOffice Writer frame "
    "languages.fodt — LibreOffice Writer root pane"
)

_LANGUAGE_PER_CHARACTER_LINE = [
    ("a", "en", "us", "Test American voice"),
    ("e", "it", "it", "Test Italian voice"),
    ("y", "fr", "fr", ""),
]


@pytest.fixture(params=("focus", "browse"), autouse=True)
def _writer_mode(writer: NativeAppSession, request: pytest.FixtureRequest) -> None:
    """Moves to the top of the document in the requested reading mode."""

    # Which words Writer marks as misspelled depends on the dictionaries that are installed.
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    helpers.move_to_top(writer)
    if request.param == "browse":
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Browse mode"]


def _press(writer: NativeAppSession, key: int) -> tuple[_Spoken, int, str]:
    keyboard.tap_key(key)
    return _presented(writer)


def test_lines_in_several_languages(writer: NativeAppSession) -> None:
    """Tests lines in several languages."""

    italian = ([("Riga italiana.", "it", "it", "Test Italian voice")], 1, "Riga italiana. $l")
    several = (_SEVERAL_LANGUAGES_LINE, 1, _SEVERAL_LANGUAGES_BRAILLE)
    per_character = (_LANGUAGE_PER_CHARACTER_LINE, 1, "aey $l")
    assert _press(writer, keyboard.KEYSYM_DOWN) == italian
    assert _press(writer, keyboard.KEYSYM_DOWN) == several
    assert _press(writer, keyboard.KEYSYM_DOWN) == per_character
    assert _press(writer, keyboard.KEYSYM_DOWN) == (
        [("Colour", "en", "gb", "Test British voice")],
        1,
        "Colour $l",
    )
    assert _press(writer, keyboard.KEYSYM_UP) == per_character
    assert _press(writer, keyboard.KEYSYM_UP) == several
    assert _press(writer, keyboard.KEYSYM_UP) == italian
    assert _press(writer, keyboard.KEYSYM_UP) == (
        [("English line.", "en", "us", "Test American voice")],
        1,
        f"{_ANCESTORS} English line. $l",
    )


def test_lines_in_several_languages_when_disabled(writer: NativeAppSession) -> None:
    """Tests lines in several languages when language switching is disabled."""

    writer.orca.set("SpeechManager", "AutoLanguageSwitching", False)
    assert _press(writer, keyboard.KEYSYM_DOWN) == (
        [("Riga italiana.", "", "", "")],
        1,
        "Riga italiana. $l",
    )
    spoken, cursor, line = _press(writer, keyboard.KEYSYM_DOWN)
    assert [(language, dialect, voice) for _text, language, dialect, voice in spoken] == [
        ("", "", "")
    ]
    assert (cursor, line) == (1, _SEVERAL_LANGUAGES_BRAILLE)


def test_characters_each_in_a_different_language(writer: NativeAppSession) -> None:
    """Tests moving by character when each character is in a different language."""

    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, cursor, line = _presented(writer)
    assert (spoken[-3:], cursor, line) == (_LANGUAGE_PER_CHARACTER_LINE, 1, "aey $l")
    for key, character, cell in (
        (keyboard.KEYSYM_RIGHT, 1, 2),
        (keyboard.KEYSYM_RIGHT, 2, 3),
        (keyboard.KEYSYM_LEFT, 1, 2),
        (keyboard.KEYSYM_LEFT, 0, 1),
    ):
        assert _press(writer, key) == ([_LANGUAGE_PER_CHARACTER_LINE[character]], cell, "aey $l")


@pytest.mark.parametrize("style", ["line", "sentence"])
def test_say_all_through_several_languages(writer: NativeAppSession, style: str) -> None:
    """Tests Say All by line and by sentence through several languages."""

    previous_style = writer.orca.get("SayAllPresenter", "Style")
    writer.orca.set("SayAllPresenter", "Style", style)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
        presented = _presented(writer, overall=10.0)
    finally:
        writer.orca.set("SayAllPresenter", "Style", previous_style)
    assert presented == (
        [
            ("English line.", "en", "us", "Test American voice"),
            ("Riga italiana.", "it", "it", "Test Italian voice"),
            *_SEVERAL_LANGUAGES_LINE,
            *_LANGUAGE_PER_CHARACTER_LINE,
            ("Colour", "en", "gb", "Test British voice"),
        ],
        1,
        "Colour $l",
    )
