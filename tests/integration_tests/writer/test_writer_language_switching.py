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


def _spoken(writer: NativeAppSession, **kwargs: float) -> list[tuple[str, str, str, str]]:
    """Returns the text, language, dialect, and voice name of each thing spoken."""

    return [
        (record.text, record.language, record.dialect, record.voice_name)
        for record in helpers.speech_records(writer, wait_async=True, quiescence=0.25, **kwargs)
    ]


_SEVERAL_LANGUAGES_LINE = [
    ("Say ", "en", "us", "Test American voice"),
    ("buongiorno", "it", "it", "Test Italian voice"),
    (" or ", "en", "us", "Test American voice"),
    ("bonjour", "fr", "fr", ""),
    (" today.", "en", "us", "Test American voice"),
]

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


def _press(writer: NativeAppSession, key: int) -> list[tuple[str, str, str, str]]:
    keyboard.tap_key(key)
    return _spoken(writer)


def test_lines_in_several_languages(writer: NativeAppSession) -> None:
    """Tests lines in several languages."""

    assert _press(writer, keyboard.KEYSYM_DOWN) == [
        ("Riga italiana.", "it", "it", "Test Italian voice")
    ]
    assert _press(writer, keyboard.KEYSYM_DOWN) == _SEVERAL_LANGUAGES_LINE
    assert _press(writer, keyboard.KEYSYM_DOWN) == _LANGUAGE_PER_CHARACTER_LINE
    assert _press(writer, keyboard.KEYSYM_DOWN) == [("Colour", "en", "gb", "Test British voice")]
    assert _press(writer, keyboard.KEYSYM_UP) == _LANGUAGE_PER_CHARACTER_LINE
    assert _press(writer, keyboard.KEYSYM_UP) == _SEVERAL_LANGUAGES_LINE
    assert _press(writer, keyboard.KEYSYM_UP) == [
        ("Riga italiana.", "it", "it", "Test Italian voice")
    ]
    assert _press(writer, keyboard.KEYSYM_UP) == [
        ("English line.", "en", "us", "Test American voice")
    ]


def test_lines_in_several_languages_when_disabled(writer: NativeAppSession) -> None:
    """Tests lines in several languages when language switching is disabled."""

    writer.orca.set("SpeechManager", "AutoLanguageSwitching", False)
    assert _press(writer, keyboard.KEYSYM_DOWN) == [("Riga italiana.", "", "", "")]
    spoken = _press(writer, keyboard.KEYSYM_DOWN)
    assert [(language, dialect, voice) for _text, language, dialect, voice in spoken] == [
        ("", "", "")
    ]


def test_characters_each_in_a_different_language(writer: NativeAppSession) -> None:
    """Tests moving by character when each character is in a different language."""

    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert _spoken(writer)[-3:] == _LANGUAGE_PER_CHARACTER_LINE
    assert _press(writer, keyboard.KEYSYM_RIGHT) == [_LANGUAGE_PER_CHARACTER_LINE[1]]
    assert _press(writer, keyboard.KEYSYM_RIGHT) == [_LANGUAGE_PER_CHARACTER_LINE[2]]
    assert _press(writer, keyboard.KEYSYM_LEFT) == [_LANGUAGE_PER_CHARACTER_LINE[1]]
    assert _press(writer, keyboard.KEYSYM_LEFT) == [_LANGUAGE_PER_CHARACTER_LINE[0]]


def test_say_all_through_several_languages(writer: NativeAppSession) -> None:
    """Tests Say All through several languages."""

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert _spoken(writer, overall=10.0) == [
        ("English line.", "en", "us", "Test American voice"),
        ("Riga italiana.", "it", "it", "Test Italian voice"),
        *_SEVERAL_LANGUAGES_LINE,
        *_LANGUAGE_PER_CHARACTER_LINE,
        ("Colour", "en", "gb", "Test British voice"),
    ]
