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

"""Integration tests for the echo modes (key/word/sentence/character) while typing."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _set_echo(
    session: NativeAppSession, *, key: bool, word: bool, sentence: bool, character: bool
) -> None:
    session.orca.set("TypingEchoPresenter", "KeyEchoEnabled", key)
    session.orca.set("TypingEchoPresenter", "WordEchoEnabled", word)
    session.orca.set("TypingEchoPresenter", "SentenceEchoEnabled", sentence)
    session.orca.set("TypingEchoPresenter", "CharacterEchoEnabled", character)


def _type(text: str) -> None:
    for ch in text:
        if ch == " ":
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
        elif ch == "\n":
            keyboard.tap_key(keyboard.KEYSYM_RETURN)
        elif ch.isupper():
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], ord(ch.lower()))
        else:
            keyboard.tap_key(ord(ch))


def _quiet(session: NativeAppSession) -> None:
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


def _fresh_line(session: NativeAppSession) -> None:
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _quiet(session)


@pytest.mark.native_app
def test_cycle_key_echo(qt_text_view: NativeAppSession) -> None:
    """Tests cycling the echo mode through its six states and back to the default."""
    session = qt_text_view
    _quiet(session)
    for message in [
        "Echo set to word.",
        "Echo set to sentence.",
        "Echo set to key and word.",
        "Echo set to word and sentence.",
        "Echo set to None.",
        "Echo set to key.",
    ]:
        session.orca.call("TypingEchoPresenter", "CycleKeyEcho", True)
        assert helpers.capture(session) == (
            [message],
            [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
        )


@pytest.mark.native_app
def test_key_echo(qt_text_view: NativeAppSession) -> None:
    """Tests that key echo speaks each character as it is typed."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=False)
    _quiet(session)
    _type("a")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["a"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (
        2,
        "OrcaTextView application OrcaTextView frame aLine one. $l",
    )
    _type("b")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["b"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (
        3,
        "OrcaTextView application OrcaTextView frame abLine one. $l",
    )


@pytest.mark.native_app
def test_word_echo(qt_text_view: NativeAppSession) -> None:
    """After a silent switch to word echo, Orca speaks the word once across two spaces."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=False)
    _fresh_line(session)
    session.orca.call("TypingEchoPresenter", "CycleKeyEcho", False)
    assert helpers.capture(session) == ([], [])

    _type("cat ")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["cat"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (5, "cat  $l")

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (6, "cat   $l")


@pytest.mark.native_app
def test_word_echo_completed_by_newline(qt_text_view: NativeAppSession) -> None:
    """Tests that word echo speaks a word when it is completed by a newline."""
    session = qt_text_view
    _set_echo(session, key=False, word=True, sentence=False, character=False)
    _fresh_line(session)
    _type("dog\n")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["dog"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, " $l")


@pytest.mark.native_app
def test_sentence_echo(qt_text_view: NativeAppSession) -> None:
    """Tests that sentence echo speaks each completed sentence, not the whole line."""
    session = qt_text_view
    _set_echo(session, key=False, word=False, sentence=True, character=False)
    _fresh_line(session)
    _type("Hello world. ")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Hello world. "]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (14, "Hello world.  $l")
    _type("The end. ")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["The end. "]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (23, "Hello world. The end.  $l")


@pytest.mark.native_app
def test_sentence_echo_leading_space(qt_text_view: NativeAppSession) -> None:
    """Inserting a space before the first sentence does not echo it."""

    session = qt_text_view
    _set_echo(session, key=False, word=False, sentence=True, character=False)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _type("Cat.")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    _quiet(session)

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1] == helpers.BrailleLine(2, " Cat. $l", " Cat. $l", "\x00" * 8)


@pytest.mark.native_app
def test_sentence_echo_completed_by_newline(qt_text_view: NativeAppSession) -> None:
    """Tests that sentence echo speaks a sentence when it is completed by a newline."""
    session = qt_text_view
    _set_echo(session, key=False, word=False, sentence=True, character=False)
    _fresh_line(session)
    _type("Done.\n")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Done."]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, " $l")


@pytest.mark.native_app
def test_character_echo_with_key_echo_off(qt_text_view: NativeAppSession) -> None:
    """Tests that character echo speaks the inserted character with key echo off."""
    session = qt_text_view
    _set_echo(session, key=False, word=False, sentence=False, character=True)
    _quiet(session)
    _type("z")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["z"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (2, "z $l")


@pytest.mark.native_app
def test_character_echo_with_key_echo_on(qt_text_view: NativeAppSession) -> None:
    """Tests that key and character echo together speak the character once, not twice."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=True)
    _quiet(session)
    _type("q")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["q"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (3, "zq $l")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt's QWidgetTextControlPrivate::_q_contentsChanged() replaces deleted "
        "text with spaces in AT-SPI text-change events: "
        "https://qt-project.atlassian.net/browse/QTBUG-152373"
    ),
    strict=True,
    raises=AssertionError,
)
def test_backspace_and_delete_in_text_view(qt_text_view: NativeAppSession) -> None:
    """Tests Backspace and Delete in a text view with key echo on."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=False)
    _fresh_line(session)
    _type("abc")
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.capture(session) == (
        ["c"],
        [helpers.BrailleLine(3, "ab $l", "ab $l", "\x00" * 5)],
    )
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.capture(session) == (["b"], [helpers.BrailleLine(2, "a $l", "a $l", "\x00" * 4)])
    _type("d")
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["d"],
        [helpers.BrailleLine(2, "ad $l", "ad $l", "\x00" * 5)],
    )
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    assert helpers.capture(session) == ([""], [helpers.BrailleLine(2, "a $l", "a $l", "\x00" * 4)])


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt's QWidgetTextControlPrivate::_q_contentsChanged() replaces deleted "
        "text with spaces in AT-SPI text-change events: "
        "https://qt-project.atlassian.net/browse/QTBUG-152373"
    ),
    strict=True,
    raises=AssertionError,
)
def test_ctrl_backspace_in_text_view(qt_text_view: NativeAppSession) -> None:
    """Tests Ctrl+BackSpace over a word, and at the start of a line, in a text view."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=False)
    _fresh_line(session)
    _type("foo bar")
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["bar"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (5, "foo  $l")
    _fresh_line(session)
    _type("foo")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _type("word")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == ["foo\n"]


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt's QWidgetTextControlPrivate::_q_contentsChanged() replaces deleted "
        "text with spaces in AT-SPI text-change events: "
        "https://qt-project.atlassian.net/browse/QTBUG-152373"
    ),
    strict=True,
    raises=AssertionError,
)
def test_backspace_over_multiline_selection(qt_text_view: NativeAppSession) -> None:
    """Tests that BackSpace over a multi-line selection does not speak the deleted lines."""
    session = qt_text_view
    _set_echo(session, key=True, word=False, sentence=False, character=False)
    _fresh_line(session)
    _type("one")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _type("two")
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_UP)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    _quiet(session)
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, " $l")
