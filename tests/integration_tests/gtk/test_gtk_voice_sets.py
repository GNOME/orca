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

"""Tests voice sets."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import pytest
from dasbus.error import DBusError

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import NativeAppSession


_GLOBAL = [("multi-line text", "", "", None), ("Line one.", "Test American voice", "en", None)]


def _italian(rate: int) -> list[tuple[str, str, str, int | None]]:
    """Returns what Where Am I speaks with the Italian voice set at rate."""

    return [("multi-line text", "", "", None), ("Line one.", "Test Italian voice", "it", rate)]


def _where_am_i(session: NativeAppSession) -> list[tuple[str, str, str, int | None]]:
    """Returns the text, voice name, language, and rate of what Where Am I speaks."""

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture_records(session)
    full = "OrcaTextView application frame Line one. $l"
    assert brailled[-1] == helpers.BrailleLine(1, full, "Line one. $l", "\x00" * len(full))
    return [(record.text, record.voice_name, record.language, record.rate) for record in spoken]


def _press(session: NativeAppSession, key: str) -> tuple[list[str], helpers.BrailleLine]:
    """Presses key and returns the speech and the braille."""

    session.orca.press_bound_key(key)
    spoken, brailled = helpers.capture(session)
    # The braille first goes back to the text when the message from Where Am I is removed.
    return spoken, brailled[-1]


def _presented(message: str) -> tuple[list[str], helpers.BrailleLine]:
    """Returns the speech and the braille expected for message."""

    return [message], helpers.BrailleLine(0, message, message, "\x00" * len(message))


@contextlib.contextmanager
def _bound_commands(session: NativeAppSession, *commands: str) -> Iterator[tuple[str, ...]]:
    """Binds commands to free keys for the block, yielding the keys."""

    keybindings = session.orca.available_keybindings(len(commands))
    for command, (key, modifiers) in zip(commands, keybindings, strict=True):
        session.orca.bind_command(command, key, modifiers)
    session.orca.refresh_keybindings()
    try:
        yield tuple(key for key, _modifiers in keybindings)
    finally:
        for command in commands:
            session.orca.unbind_command(command)
        session.orca.refresh_keybindings()


def _start(session: NativeAppSession) -> None:
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    assert session.orca.get("SpeechManager", "AvailableVoiceSets") == ["primary", "it"]
    assert session.orca.get("SpeechManager", "ActiveVoiceSet") == "primary"
    assert _where_am_i(session) == _GLOBAL


@pytest.mark.native_app
def test_cycling_voice_sets(gtk_text_view_with_voice_sets: NativeAppSession) -> None:
    """Tests cycling voice sets."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    with _bound_commands(session, "cycleVoiceSetHandler") as (cycle,):
        assert _press(session, cycle) == _presented("italiano")
        assert session.orca.get("SpeechManager", "ActiveVoiceSet") == "it"
        assert _where_am_i(session) == _italian(30)
        assert _press(session, cycle) == _presented("Global")
        assert session.orca.get("SpeechManager", "ActiveVoiceSet") == "primary"
        assert _where_am_i(session) == _GLOBAL


@pytest.mark.native_app
def test_switching_to_a_voice_set(gtk_text_view_with_voice_sets: NativeAppSession) -> None:
    """Tests switching to a voice set."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    commands = ("switch-voice-set-it", "switch-voice-set-primary")
    with _bound_commands(session, *commands) as (italian, primary):
        assert _press(session, italian) == _presented("italiano")
        assert _where_am_i(session) == _italian(30)
        assert _press(session, italian) == _presented("italiano")
        assert _where_am_i(session) == _italian(30)
        assert _press(session, primary) == _presented("Global")
        assert _where_am_i(session) == _GLOBAL


@pytest.mark.native_app
def test_uppercase_voice_fallback(gtk_text_view_with_voice_sets: NativeAppSession) -> None:
    """Uses the set's default voice for a capital letter when no uppercase voice is set."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    session.orca.set("SpeechManager", "ActiveVoiceSet", "it")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture_records(session)
    assert [(record.text, record.voice_name) for record in spoken] == [("L", "Test Italian voice")]
    full = "OrcaTextView application frame Line one. $l"
    assert brailled == [helpers.BrailleLine(1, full, "Line one. $l", "\x00" * len(full))]


@pytest.mark.native_app
def test_changing_rate_in_a_voice_set(gtk_text_view_with_voice_sets: NativeAppSession) -> None:
    """Tests changing the rate in a voice set."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    commands = ("cycleVoiceSetHandler", "increaseSpeechRateHandler")
    with _bound_commands(session, *commands) as (cycle, faster):
        assert _press(session, cycle) == _presented("italiano")
        assert _press(session, faster) == _presented("faster. 35")
        assert session.orca.get("SpeechManager", "Rate") == 35
        assert _where_am_i(session) == _italian(35)

        assert _press(session, cycle) == _presented("Global")
        assert session.orca.get("SpeechManager", "Rate") == 50
        assert _where_am_i(session) == _GLOBAL

        assert _press(session, cycle) == _presented("italiano")
        assert session.orca.get("SpeechManager", "Rate") == 35
        assert _where_am_i(session) == _italian(35)


@pytest.mark.native_app
def test_switching_voice_sets_with_dbus(gtk_text_view_with_voice_sets: NativeAppSession) -> None:
    """Tests switching voice sets with D-Bus."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    session.orca.set("SpeechManager", "ActiveVoiceSet", "it")
    assert session.orca.get("SpeechManager", "Rate") == 30
    assert _where_am_i(session) == _italian(30)

    session.orca.set("SpeechManager", "Rate", 45)
    assert _where_am_i(session) == _italian(45)

    session.orca.set("SpeechManager", "ActiveVoiceSet", "primary")
    assert session.orca.get("SpeechManager", "Rate") == 50
    assert _where_am_i(session) == _GLOBAL

    session.orca.call("SpeechManager", "ActivateVoiceSet", "it", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["italiano"]
    assert brailled[-1].full == "italiano"
    assert _where_am_i(session) == _italian(45)


@pytest.mark.native_app
def test_switching_to_unknown_voice_set_with_dbus(
    gtk_text_view_with_voice_sets: NativeAppSession,
) -> None:
    """Tests switching to an unknown voice set with D-Bus."""

    session = gtk_text_view_with_voice_sets
    _start(session)
    with pytest.raises(DBusError):
        session.orca.set("SpeechManager", "ActiveVoiceSet", "unknown")
    assert session.orca.get("SpeechManager", "ActiveVoiceSet") == "primary"
    assert _where_am_i(session) == _GLOBAL
