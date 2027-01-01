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

"""Tests editing (insertion, deletion, selection) in web text fields."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


pytestmark = helpers.skip_firefox_caret_tab()


def _set_echo(
    session: BrowserSession, *, key: bool, word: bool, sentence: bool, character: bool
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


def _quiet(session: BrowserSession) -> None:
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


def _focus_field(session: BrowserSession, tab_count: int) -> None:
    """Resets state, tabs into a field, clears it, and quiets the output."""

    helpers.reset_web_state(session)
    for _ in range(tab_count):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    _quiet(session)
    # Gecko omits text-selection-changed when deleting selected text, leaving our
    # cached selection stale. A later event can cause a spurious "Text unselected."
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    _quiet(session)


@pytest.mark.native_app
def test_key_echo_insertion_in_textarea(web_editing: BrowserSession) -> None:
    """Tests that key echo speaks each character inserted into a textarea."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=True, word=False, sentence=False, character=False)

    _type("a")
    assert helpers.speech(session) == ["a"]
    _type("b")
    assert helpers.speech(session) == ["b"]
    _type("c")
    assert helpers.speech(session) == ["c"]


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko omits AT-SPI text-selection-changed when deleting selected text",
    raises=AssertionError,
    strict=True,
)
def test_word_echo_insertion_in_textarea(web_editing: BrowserSession) -> None:
    """Tests that word echo speaks each word as a space completes it in a textarea."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=False, word=True, sentence=False, character=False)

    _type("cat ")
    assert helpers.speech(session) == ["cat "]
    _type("dog ")
    assert helpers.speech(session) == ["dog "]


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko omits AT-SPI text-selection-changed when deleting selected text",
    raises=AssertionError,
    strict=True,
)
def test_backspace_and_delete_in_textarea(web_editing: BrowserSession) -> None:
    """Tests that Backspace and Delete in a textarea announce the affected character."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=True, word=False, sentence=False, character=False)

    _type("abc")
    _quiet(session)

    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == ["c"]
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == ["b"]

    # Re-type and move Left so Delete has a character ahead of the caret to remove.
    _type("z")
    _quiet(session)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.speech(session) == ["z"]
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    assert helpers.speech(session) == [""]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "keys,letter",
    [
        ([], "e"),
        ([keyboard.KEYSYM_HOME, keyboard.KEYSYM_END], "e"),
        ([keyboard.KEYSYM_LEFT, keyboard.KEYSYM_BACKSPACE], "c"),
    ],
    ids=["typing", "end", "backspace"],
)
def test_read_from_focus_mode_caret(
    web_editing: BrowserSession, keys: list[int], letter: str
) -> None:
    """Left in browse mode reads the character before the focus-mode caret."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _type("abcde")
    _quiet(session)
    for key in keys:
        keyboard.tap_key(key)
        _quiet(session)

    session.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.speech(session) == ["Browse mode"]
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == [letter]
    line = brailled[-1]
    assert line.cursor_cell > 0 and line.visible[line.cursor_cell - 1] == letter


@pytest.mark.native_app
def test_selection_change_in_textarea(web_editing: BrowserSession) -> None:
    """Tests that selecting and unselecting characters in a textarea is announced."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=False, word=False, sentence=False, character=False)

    _type("cat dog ")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    _quiet(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["c", "selected"]
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["a", "selected"]
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == ["t", "selected"]
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT)
    assert helpers.speech(session) == ["t", "unselected"]


@pytest.mark.native_app
def test_line_navigation_in_textarea(web_editing: BrowserSession) -> None:
    """Tests that Up/Down arrow line navigation in a textarea speaks each line."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=False, word=False, sentence=False, character=False)

    _type("first line\nsecond line\nthird line")
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    _quiet(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["second line\n"]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["third line"]
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.speech(session) == ["second line\n"]


@pytest.mark.native_app
def test_key_echo_insertion_in_contenteditable(web_editing: BrowserSession) -> None:
    """Tests that key echo speaks characters inserted into a contenteditable div."""

    session = web_editing
    _focus_field(session, tab_count=2)
    _set_echo(session, key=True, word=False, sentence=False, character=False)

    _type("x")
    assert helpers.speech(session) == ["x"]
    _type("y")
    assert helpers.speech(session) == ["y"]
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == ["y"]


@pytest.mark.native_app
def test_backspace_after_misspelled_word(web_editing: BrowserSession) -> None:
    """Tests BackSpace at the end of a line with a misspelled word."""

    session = web_editing
    helpers.reset_web_state(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session)

    try:
        keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["."]
        assert brailled[-1] == helpers.expected_for_browser(
            session,
            helpers.BrailleLine(7, "I said  $l cheez $l there $l", " there $l", "\x00" * 28),
            firefox=helpers.BrailleLine(
                15, "I said  $l cheez $l spelling there $l", "spelling there $l", "\x00" * 37
            ),
        )
    finally:
        keyboard.tap_key(ord("."))
        helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "contracted,chromium,firefox",
    [
        (False, "I said  $l cheez $l there. $l", "I said  $l cheez $l spelling there. $l"),
        (True, ",i sd  $l *eez $l there. $l", ",i sd  $l *eez $l spell+ there. $l"),
    ],
    ids=["uncontracted", "contracted"],
)
def test_left_after_misspelled_word(
    web_editing: BrowserSession, contracted: bool, chromium: str, firefox: str
) -> None:
    """Tests Left at the end of a line with a misspelled word."""

    session = web_editing
    helpers.reset_web_state(session)
    if contracted:
        session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", True)
        session.orca.set("BraillePresenter", "ContractionTable", "en-us-g2")
        session.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", True)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["."]
    line = brailled[-1]
    assert line.full == helpers.expected_for_browser(session, chromium, firefox=firefox)
    assert line.cursor_cell > 0 and line.visible[line.cursor_cell - 1] == "."


def _park_before_blank_middle_line(session: BrowserSession) -> None:
    """Types two non-empty lines around a blank one and parks the caret before the blank line."""

    _type("first")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _type("second")
    _quiet(session)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    _quiet(session)

    for _ in range(5):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _quiet(session)


@pytest.mark.native_app
def test_say_character_blank_line_speaks_blank_when_enabled(web_editing: BrowserSession) -> None:
    """Tests that moving onto a blank line speaks 'blank' when SpeakBlankLines is enabled."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=False, word=False, sentence=False, character=False)

    original = session.orca.get("SpeechPresenter", "SpeakBlankLines")
    try:
        session.orca.set("SpeechPresenter", "SpeakBlankLines", True)
        _park_before_blank_middle_line(session)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)  # onto the blank middle line
        assert helpers.speech(session) == ["blank"]
    finally:
        session.orca.set("SpeechPresenter", "SpeakBlankLines", original)


@pytest.mark.native_app
def test_say_character_blank_line_speaks_newline_when_disabled(
    web_editing: BrowserSession,
) -> None:
    """Tests that moving onto a blank line speaks the newline when SpeakBlankLines is disabled."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=False, word=False, sentence=False, character=False)

    original = session.orca.get("SpeechPresenter", "SpeakBlankLines")
    try:
        session.orca.set("SpeechPresenter", "SpeakBlankLines", False)
        _park_before_blank_middle_line(session)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)  # onto the blank middle line
        assert helpers.speech(session) == ["\n"]
    finally:
        session.orca.set("SpeechPresenter", "SpeakBlankLines", original)


@pytest.mark.native_app
def test_ctrl_backspace_in_textarea(web_editing: BrowserSession) -> None:
    """Tests Ctrl+BackSpace over a word, and at the start of a line, in a textarea."""

    session = web_editing
    _focus_field(session, tab_count=1)
    _set_echo(session, key=True, word=False, sentence=False, character=False)

    _type("foo bar")
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == ["bar"]

    # At a line start, Firefox deletes the preceding word and newline;
    # Chromium deletes only the newline.
    _type("foo")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _type("word")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
    _quiet(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_BACKSPACE)
    assert helpers.speech(session) == helpers.expected_for_browser(
        session, ["\n"], firefox=["foo\n"]
    )
