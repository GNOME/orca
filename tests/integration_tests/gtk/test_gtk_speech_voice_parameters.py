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

"""Tests changing the rate, pitch, inflection, and volume of speech."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import pytest
from dasbus.error import DBusError

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from orca.output_reader import SpeechRecord
    from tests.integration_tests.orca_fixtures import NativeAppSession

_COMMANDS = (
    "decreaseSpeechRateHandler",
    "increaseSpeechRateHandler",
    "decreaseSpeechPitchHandler",
    "increaseSpeechPitchHandler",
    "decreaseSpeechInflectionHandler",
    "increaseSpeechInflectionHandler",
    "decreaseSpeechVolumeHandler",
    "increaseSpeechVolumeHandler",
)


@contextlib.contextmanager
def _bound_commands(session: NativeAppSession) -> Iterator[tuple[str, ...]]:
    """Binds the voice parameter commands to free keys for the block, yielding the keys."""

    keybindings = session.orca.available_keybindings(len(_COMMANDS))
    for command, (key, modifiers) in zip(_COMMANDS, keybindings, strict=True):
        session.orca.bind_command(command, key, modifiers)
    session.orca.refresh_keybindings()
    try:
        yield tuple(key for key, _modifiers in keybindings)
    finally:
        for command in _COMMANDS:
            session.orca.unbind_command(command)
        session.orca.refresh_keybindings()
        # Setting the active profile clears the changes these commands made.
        session.orca.set("ProfileManager", "ActiveProfile", "default")


def _press(
    session: NativeAppSession, key: str, name: str
) -> tuple[list[str], helpers.BrailleLine, int | float]:
    """Presses key and returns the speech, the braille, and the new value of the named setting."""

    session.orca.press_bound_key(key)
    spoken, brailled = helpers.capture(session)
    # The braille first goes back to the text when the message from Where Am I is removed.
    return spoken, brailled[-1], session.orca.get("SpeechManager", name)


def _presented(message: str, value: float) -> tuple[list[str], helpers.BrailleLine, int | float]:
    """Returns the speech, the braille, and the new value expected for message."""

    return [message], helpers.BrailleLine(0, message, message, "\x00" * len(message)), value


def _where_am_i(session: NativeAppSession) -> list[SpeechRecord]:
    """Returns what Orca speaks, and the voice used for it, for Where Am I."""

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture_records(session)
    assert [record.text for record in spoken] == ["multi-line text", "Line one."]
    full = "OrcaTextView application frame Line one. $l"
    assert brailled[-1] == helpers.BrailleLine(1, full, "Line one. $l", "\x00" * len(full))
    return spoken


@pytest.mark.native_app
def test_changing_rate(gtk_text_view: NativeAppSession) -> None:
    """Tests changing the rate."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    with _bound_commands(session) as (slower, faster, *_others):
        assert _press(session, slower, "Rate") == _presented("slower. 45", 45)
        assert {record.rate for record in _where_am_i(session)} == {45}
        assert _press(session, slower, "Rate") == _presented("slower. 40", 40)
        assert {record.rate for record in _where_am_i(session)} == {40}
        assert _press(session, faster, "Rate") == _presented("faster. 45", 45)
        assert _press(session, faster, "Rate") == _presented("faster. 50", 50)
        assert _press(session, faster, "Rate") == _presented("faster. 55", 55)
        assert {record.rate for record in _where_am_i(session)} == {55}


@pytest.mark.native_app
def test_changing_pitch(gtk_text_view: NativeAppSession) -> None:
    """Tests changing the pitch."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    with _bound_commands(session) as (_slower, _faster, lower, higher, *_others):
        assert _press(session, lower, "Pitch") == _presented("lower. 4.5", 4.5)
        assert {record.pitch for record in _where_am_i(session)} == {4.5}
        assert _press(session, lower, "Pitch") == _presented("lower. 4", 4.0)
        assert {record.pitch for record in _where_am_i(session)} == {4.0}
        assert _press(session, higher, "Pitch") == _presented("higher. 4.5", 4.5)
        assert _press(session, higher, "Pitch") == _presented("higher. 5", 5.0)
        assert _press(session, higher, "Pitch") == _presented("higher. 5.5", 5.5)
        assert {record.pitch for record in _where_am_i(session)} == {5.5}


@pytest.mark.native_app
def test_changing_inflection(gtk_text_view: NativeAppSession) -> None:
    """Tests changing the inflection."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    with _bound_commands(session) as (_slower, _faster, _lower, _higher, less, more, *_others):
        assert _press(session, less, "PitchRange") == _presented("less inflection. 4.5", 4.5)
        assert {record.pitch_range for record in _where_am_i(session)} == {4.5}
        assert _press(session, less, "PitchRange") == _presented("less inflection. 4", 4.0)
        assert {record.pitch_range for record in _where_am_i(session)} == {4.0}
        assert _press(session, more, "PitchRange") == _presented("more inflection. 4.5", 4.5)
        assert _press(session, more, "PitchRange") == _presented("more inflection. 5", 5.0)
        assert _press(session, more, "PitchRange") == _presented("more inflection. 5.5", 5.5)
        assert {record.pitch_range for record in _where_am_i(session)} == {5.5}


@pytest.mark.native_app
def test_changing_volume(gtk_text_view: NativeAppSession) -> None:
    """Tests changing the volume."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    with _bound_commands(session) as (*_others, softer, louder):
        assert _press(session, softer, "Volume") == _presented("softer. 9.5", 9.5)
        assert {record.volume for record in _where_am_i(session)} == {9.5}
        assert _press(session, softer, "Volume") == _presented("softer. 9", 9.0)
        assert {record.volume for record in _where_am_i(session)} == {9.0}
        assert _press(session, louder, "Volume") == _presented("louder. 9.5", 9.5)
        assert {record.volume for record in _where_am_i(session)} == {9.5}


@pytest.mark.native_app
def test_setting_voice_parameters_with_dbus(gtk_text_view: NativeAppSession) -> None:
    """Tests setting the rate, pitch, inflection, and volume with D-Bus."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    try:
        session.orca.set("SpeechManager", "Rate", 70)
        spoken = _where_am_i(session)
        assert {(r.rate, r.pitch, r.pitch_range, r.volume) for r in spoken} == {
            (70, None, None, None)
        }

        session.orca.set("SpeechManager", "Pitch", 7.5)
        session.orca.set("SpeechManager", "PitchRange", 2.5)
        session.orca.set("SpeechManager", "Volume", 6.0)
        spoken = _where_am_i(session)
        assert {(r.rate, r.pitch, r.pitch_range, r.volume) for r in spoken} == {(70, 7.5, 2.5, 6.0)}
        assert [
            session.orca.get("SpeechManager", name)
            for name in ("Rate", "Pitch", "PitchRange", "Volume")
        ] == [70, 7.5, 2.5, 6.0]
    finally:
        # Setting the active profile clears the changes made above.
        session.orca.set("ProfileManager", "ActiveProfile", "default")

    spoken = _where_am_i(session)
    assert {(r.rate, r.pitch, r.pitch_range, r.volume) for r in spoken} == {
        (None, None, None, None)
    }


def _voices(session: NativeAppSession) -> list[tuple[str, str, str, str]]:
    """Returns the voice type, voice name, language, and dialect of what Where Am I speaks."""

    return [
        (record.voice_type, record.voice_name, record.language, record.dialect)
        for record in _where_am_i(session)
    ]


@pytest.mark.native_app
def test_setting_voice_with_dbus(gtk_text_view: NativeAppSession) -> None:
    """Tests setting the voice with D-Bus."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    try:
        session.orca.set("SpeechManager", "CurrentVoice", "Test British voice")
        assert session.orca.get("SpeechManager", "CurrentVoice") == "Test British voice"
        assert _voices(session) == [
            ("system", "Test British voice", "en", "GB"),
            ("default", "Test British voice", "en", "GB"),
        ]
    finally:
        session.orca.set("ProfileManager", "ActiveProfile", "default")


@pytest.mark.native_app
def test_setting_unknown_voice_with_dbus(gtk_text_view: NativeAppSession) -> None:
    """Tests setting an unknown voice with D-Bus."""

    session = gtk_text_view
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    before = _voices(session)
    with pytest.raises(DBusError):
        session.orca.set("SpeechManager", "CurrentVoice", "No such voice")
    assert session.orca.get("SpeechManager", "CurrentVoice") == "Test voice"
    assert _voices(session) == before
