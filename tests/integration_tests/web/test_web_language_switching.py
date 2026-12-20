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

"""Tests that automatic language switching picks the right synthesizer voice per item."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_ITEMS: tuple[tuple[str, str], ...] = (
    ("English", "en"),
    ("Español", "es"),
    ("Français", "fr"),
    ("Deutsch", "de"),
    ("Italiano", "it"),
    ("Português", "pt"),
    ("Nederlands", "nl"),
    ("Svenska", "sv"),
)


@pytest.mark.native_app
def test_arrowing_switches_voice_language_per_item(web_languages: BrowserSession) -> None:
    """Each list item is spoken with a voice whose language matches its lang attribute."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)

    for item_text, expected_language in _ITEMS:
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        record = session.reader.wait_for_speech(item_text, timeout=3.0)
        assert record.language == expected_language, (
            f"Item {item_text!r}: expected language {expected_language!r}, got {record.language!r}"
        )


@pytest.mark.native_app
def test_arrowing_does_not_switch_voice_when_disabled(web_languages: BrowserSession) -> None:
    """With auto-language-switching off, every item is spoken with the same voice language."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", False)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)

    seen: list[tuple[str, str]] = []
    for item_text, _ in _ITEMS:
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        record = session.reader.wait_for_speech(item_text, timeout=3.0)
        seen.append((item_text, record.language))

    languages = {language for _, language in seen}
    assert len(languages) == 1, f"Expected one voice language across items, saw: {seen}"


def _down_to_italiano(session: BrowserSession) -> None:
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    for _ in range(5):  # English, Español, Français, Deutsch, Italiano
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)


@pytest.mark.native_app
def test_character_navigation_switches_voice_language(web_languages: BrowserSession) -> None:
    """Right-arrowing through a foreign-language item speaks each character in that language."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    _down_to_italiano(session)

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)  # leading space before the item text
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)

    for char in "Italian":
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        record = session.reader.wait_for_speech(char, timeout=3.0)
        assert record.language == "it", f"char {char!r}: expected 'it', got {record.language!r}"


@pytest.mark.native_app
def test_word_navigation_switches_voice_language(web_languages: BrowserSession) -> None:
    """Control+Right word navigation speaks each word in its item's language."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    _down_to_italiano(session)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["• "]

    session.reader.reset()
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    record = session.reader.wait_for_speech("Italiano", timeout=3.0)
    assert record.language == "it", f"expected 'it', got {record.language!r}"

    session.reader.reset()
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)  # bullet of next item
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)

    session.reader.reset()
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    record = session.reader.wait_for_speech("Português", timeout=3.0)
    assert record.language == "pt", f"expected 'pt', got {record.language!r}"


_SEVERAL_LANGUAGES_LINE = [
    ("Say ", "en", "", "Test American voice"),
    ("buongiorno", "it", "", "Test Italian voice"),
    (" or ", "en", "", "Test American voice"),
    ("bonjour", "fr", "", ""),
    (" today.", "en", "", "Test American voice"),
]

_LANGUAGE_PER_CHARACTER_LINE = [
    ("a", "en", "", "Test American voice"),
    ("b", "it", "", "Test Italian voice"),
    ("c", "fr", "", ""),
    ("d", "de", "", ""),
]


def _spoken(
    session: BrowserSession,
    *,
    quiescence: float | None = None,
    overall: float = 2.0,
    wait_async: bool = False,
) -> list[tuple[str, str, str, str]]:
    """Returns the text, language, dialect, and voice name of each thing spoken."""

    return [
        (record.text, record.language, record.dialect, record.voice_name)
        for record in helpers.speech_records(
            session, quiescence=quiescence, overall=overall, wait_async=wait_async
        )
    ]


def _down_from_top(session: BrowserSession, count: int) -> list[tuple[str, str, str, str]]:
    """Returns what is spoken for the last of count presses of Down from the top of the page."""

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    for _ in range(count - 1):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    return _spoken(session)


@pytest.mark.native_app
def test_line_with_several_languages(web_languages: BrowserSession) -> None:
    """Tests a line with several languages."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    assert _down_from_top(session, 9) == [("leaving list.", "", "", ""), *_SEVERAL_LANGUAGES_LINE]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert _spoken(session) == _LANGUAGE_PER_CHARACTER_LINE
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert _spoken(session) == _SEVERAL_LANGUAGES_LINE


@pytest.mark.native_app
def test_line_with_several_languages_when_disabled(web_languages: BrowserSession) -> None:
    """Tests a line with several languages when language switching is disabled."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", False)
    try:
        assert _down_from_top(session, 9) == [
            ("leaving list.", "", "", ""),
            *[(text, "", "", "") for text, _language, _dialect, _voice in _SEVERAL_LANGUAGES_LINE],
        ]
    finally:
        session.orca.set("SpeechManager", "AutoLanguageSwitching", True)


@pytest.mark.native_app
def test_words_in_several_languages(web_languages: BrowserSession) -> None:
    """Tests moving by word through several languages."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    _down_from_top(session, 9)
    spoken = []
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        spoken.append(_spoken(session))
    assert spoken == [
        [("Say ", "en", "", "Test American voice")],
        [("buongiorno", "it", "", "Test Italian voice")],
        [("or ", "en", "", "Test American voice")],
        [("bonjour", "fr", "", "")],
    ]


@pytest.mark.native_app
def test_characters_each_in_a_different_language(web_languages: BrowserSession) -> None:
    """Tests moving by character when each character is in a different language."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    assert _down_from_top(session, 10) == _LANGUAGE_PER_CHARACTER_LINE
    spoken = []
    for key in (keyboard.KEYSYM_RIGHT,) * 3 + (keyboard.KEYSYM_LEFT,) * 3:
        keyboard.tap_key(key)
        spoken.append(_spoken(session))
    assert spoken == [
        [_LANGUAGE_PER_CHARACTER_LINE[1]],
        [_LANGUAGE_PER_CHARACTER_LINE[2]],
        [_LANGUAGE_PER_CHARACTER_LINE[3]],
        [_LANGUAGE_PER_CHARACTER_LINE[2]],
        [_LANGUAGE_PER_CHARACTER_LINE[1]],
        [_LANGUAGE_PER_CHARACTER_LINE[0]],
    ]


@pytest.mark.native_app
def test_line_with_a_dialect(web_languages: BrowserSession) -> None:
    """Tests a line with a dialect."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    assert _down_from_top(session, 11) == [("Colour", "en", "GB", "Test British voice")]


@pytest.mark.native_app
def test_say_all_through_several_languages(web_languages: BrowserSession) -> None:
    """Tests Say All through several languages."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert _spoken(session, quiescence=0.5, overall=10.0, wait_async=True) == [
        ("Language list", "en", "", "Test American voice"),
        ("List with 8 items", "", "", ""),
        ("• English", "en", "", "Test American voice"),
        ("• Español", "es", "", ""),
        ("• Français", "fr", "", ""),
        ("• Deutsch", "de", "", ""),
        ("• Italiano", "it", "", "Test Italian voice"),
        ("• Português", "pt", "", ""),
        ("• Nederlands", "nl", "", ""),
        ("• Svenska", "sv", "", ""),
        ("leaving list.", "", "", ""),
        *_SEVERAL_LANGUAGES_LINE,
        *_LANGUAGE_PER_CHARACTER_LINE,
        ("Colour", "en", "GB", "Test British voice"),
    ]


@pytest.mark.native_app
def test_setting_voice_in_the_language_of_the_text(web_languages: BrowserSession) -> None:
    """Tests setting a voice in the language of the text."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    try:
        session.orca.set("SpeechManager", "CurrentVoice", "Test second Italian voice")
        assert _down_from_top(session, 5) == [
            ("• Italiano", "it", "IT", "Test second Italian voice")
        ]
        session.orca.set("SpeechManager", "CurrentVoice", "Test Italian voice")
        assert _down_from_top(session, 5) == [("• Italiano", "it", "IT", "Test Italian voice")]
    finally:
        session.orca.set("ProfileManager", "ActiveProfile", "default")


@pytest.mark.native_app
def test_setting_voice_in_another_dialect_of_the_text(web_languages: BrowserSession) -> None:
    """Tests setting a voice in another dialect of the language of the text."""

    session = web_languages
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    try:
        session.orca.set("SpeechManager", "CurrentVoice", "Test British voice")
        assert _down_from_top(session, 1) == [
            ("List with 8 items", "en", "GB", "Test British voice"),
            ("• English", "en", "GB", "Test British voice"),
        ]
        assert _down_from_top(session, 5) == [("• Italiano", "it", "", "Test Italian voice")]
    finally:
        session.orca.set("ProfileManager", "ActiveProfile", "default")
