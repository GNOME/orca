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

"""Tests spell checking in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["spelling.rtf"], indirect=True),
]

_DIALOG = (
    "Spelling: English (USA) dialog Checks the document or the current selection for spelling "
    "errors. If a grammar checking extension is installed, the dialog also checks "
    "for grammar errors."
)
_SENTENCE = "First appple line."
_ERROR = "Misspelled word: appple"
_CONTEXT = f"Context is {_SENTENCE}"


def _open_spelling(writer: NativeAppSession, enabled: bool) -> None:
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    for setting in ("SpellError", "SpellSuggestion", "PresentContext"):
        writer.orca.set("SpellCheckPresenter", setting, enabled)
    keyboard.tap_key(keyboard.KEYSYM_F7)
    helpers.focus_window("Spelling")


def _close_spelling(writer: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("spelling.rtf")
    writer.reader.drain(quiescence_timeout=0.5)


@pytest.mark.parametrize("enabled", [True, False])
def test_spelling_dialog(writer: NativeAppSession, enabled: bool) -> None:
    """F7 presents the spelling error and suggestion with optional spelling and context."""

    _open_spelling(writer, enabled)
    try:
        spoken, brailled = helpers.capture(writer, wait_async=True)
        if enabled:
            assert spoken == [_DIALOG, _ERROR, *"appple", "Suggestions apple", *"apple", _CONTEXT]
        else:
            assert spoken == [_DIALOG, _ERROR, "Suggestions apple"]
        assert brailled[-1] == helpers.BrailleLine(1, _DIALOG, _DIALOG[:32], "\x00" * len(_DIALOG))
    finally:
        _close_spelling(writer)


@pytest.mark.parametrize("enabled", [True, False])
def test_spelling_suggestions(writer: NativeAppSession, enabled: bool) -> None:
    """Tab and arrow keys present each suggestion and optionally spell it."""

    _open_spelling(writer, enabled)
    try:
        helpers.capture(writer, wait_async=True)
        for _ in range(3):
            helpers.tab_and_swallow_presentation(writer)
        for key, word in (
            (keyboard.KEYSYM_TAB, "apple"),
            (keyboard.KEYSYM_DOWN, "Apple"),
            (keyboard.KEYSYM_UP, "apple"),
        ):
            keyboard.tap_key(key)
            spoken, brailled = helpers.capture(writer, wait_async=True)
            assert spoken == ([word, *word] if enabled else [word])
            assert brailled[-1] == helpers.BrailleLine(1, word, word, "\x00" * len(word))
    finally:
        _close_spelling(writer)


@pytest.mark.parametrize("enabled", [True, False])
def test_where_am_i_in_spelling_dialog(writer: NativeAppSession, enabled: bool) -> None:
    """Detailed Where Am I always spells the misspelled word and presents its context."""

    _open_spelling(writer, enabled)
    try:
        helpers.capture(writer, wait_async=True)
        text = f"{_SENTENCE} $l"
        line = helpers.BrailleLine(7, text, text, "\x00" * len(text))
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(writer, wait_async=True)
        if enabled:
            assert spoken == [_ERROR, *"appple", _CONTEXT, _SENTENCE]
        else:
            assert spoken == [_ERROR, _SENTENCE]
        assert brailled[-1] == line

        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER, click_count=2)
        spoken, brailled = helpers.capture(writer, wait_async=True)
        assert spoken == [_ERROR, *"appple", _CONTEXT, _DIALOG, _SENTENCE]
        assert brailled[-1] == line
    finally:
        _close_spelling(writer)


def test_line_with_misspelled_word(writer: NativeAppSession) -> None:
    """Tests moving to a line with a misspelled word."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_END)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    try:
        for indicator, only_displayed, expected in (
            (True, False, ["First ", "misspelled", "appple line."]),
            (True, True, [_SENTENCE]),
            (False, False, [_SENTENCE]),
        ):
            writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", indicator)
            writer.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", only_displayed)
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            helpers.capture(writer, wait_async=True)
            keyboard.tap_key(keyboard.KEYSYM_UP)
            spoken, brailled = helpers.capture(writer, wait_async=True)
            assert spoken == expected
            assert brailled[-1].full == f"{_SENTENCE} $l"
    finally:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
        helpers.capture(writer, wait_async=True)
