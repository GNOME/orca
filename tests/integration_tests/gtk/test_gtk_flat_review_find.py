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

"""Tests finding text in flat review."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

# GTK 4.25 added the single-line state needed to review entry text (gtk#8507).
_requires_entry_text = version_helpers.requires_gtk_version("4.0", 4, 25, when=gtk.is_gtk4())

_FIRST = "Apple pie recipe $l"
_SECOND = "Banana bread recipe $l"


def _line(cursor: int, text: str) -> helpers.BrailleLine:
    return helpers.BrailleLine(cursor, text, text, "\x00" * len(text))


def _check_find_dialog(session: NativeAppSession) -> None:
    helpers.focus_window("Find")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Find dialog", "Search for: text", "Alt+S"]
    field = "Search for:  $l Alt+S"
    assert brailled[-1] == helpers.BrailleLine(13, field, field)


def _search(session: NativeAppSession, text: str, option: int) -> None:
    keyboard.tap_key(keyboard.KEYSYM_KP_DELETE)
    _check_find_dialog(session)
    keyboard.type_text(text)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], option)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.drain()
    helpers.focus_window("OrcaTwoEntries")


def _close_dialog_and_check_entry(session: NativeAppSession) -> None:
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_C)
    session.reader.drain()
    helpers.focus_window("OrcaTwoEntries")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["p"],
        [helpers.BrailleLine(2, "OrcaTwoEntries application frame " + _FIRST, _FIRST, "\x00" * 52)],
    )


@pytest.mark.native_app
@_requires_entry_text
def test_find_wrap_around(gtk_two_entries: NativeAppSession) -> None:
    """Find Next and Find Previous announce wrapping and present each match."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    _search(session, "recipe", keyboard.KEYSYM_W)
    assert helpers.capture(session) == (["recipe"], [_line(11, _FIRST)])

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE)
    assert helpers.capture(session) == (["recipe"], [_line(14, _SECOND)])

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE)
    assert helpers.capture(session) == (
        ["Wrapping to top.", "recipe"],
        [_line(0, "Wrapping to top."), _line(11, _FIRST)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE, [keyboard.KEYSYM_SHIFT_L])
    assert helpers.capture(session) == (
        ["Wrapping to bottom.", "recipe"],
        [_line(0, "Wrapping to bottom."), _line(19, _SECOND)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE, [keyboard.KEYSYM_SHIFT_L])
    assert helpers.capture(session) == (["recipe"], [_line(16, _FIRST)])


@pytest.mark.native_app
@_requires_entry_text
@pytest.mark.parametrize(
    "option, query, word, cursor",
    [
        pytest.param(keyboard.KEYSYM_B, "pie", "pie ", 7, id="backwards"),
        pytest.param(keyboard.KEYSYM_T, "pi.", "pie ", 7, id="regular-expression"),
        pytest.param(keyboard.KEYSYM_T, "apple", "Apple ", 1, id="from-top"),
        pytest.param(
            keyboard.KEYSYM_B,
            "pie recipe",
            "pie ",
            7,
            id="phrase",
        ),
    ],
)
def test_find_before_caret(
    gtk_two_entries: NativeAppSession, option: int, query: str, word: str, cursor: int
) -> None:
    """Searching backwards or from the top presents a word before the caret."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_END)
    session.reader.drain()
    _search(session, query, option)
    assert helpers.capture(session) == ([word], [_line(cursor, _FIRST)])


@pytest.mark.native_app
@_requires_entry_text
def test_find_phrase(gtk_two_entries: NativeAppSession) -> None:
    """Searching forward for a phrase presents its first word."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    _search(session, "pie recipe", keyboard.KEYSYM_T)
    assert helpers.capture(session) == (["pie "], [_line(7, _FIRST)])


@pytest.mark.native_app
@_requires_entry_text
@pytest.mark.parametrize(
    "option, query, message",
    [
        pytest.param(keyboard.KEYSYM_M, "apple", "string not found", id="match-case"),
        pytest.param(keyboard.KEYSYM_E, "rec", "string not found", id="whole-word"),
        pytest.param(keyboard.KEYSYM_T, "[", "Invalid regular expression", id="invalid-pattern"),
    ],
)
def test_find_no_match(
    gtk_two_entries: NativeAppSession, option: int, query: str, message: str
) -> None:
    """An unsuccessful search announces the problem and keeps the original word."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    _search(session, query, option)
    assert helpers.capture(session) == ([message], [_line(0, message)])

    keyboard.tap_key(keyboard.KEYSYM_KP_BEGIN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Apple "]
    assert brailled[-1] == _line(1, _FIRST)


@pytest.mark.native_app
def test_find_previous_without_query(gtk_two_entries: NativeAppSession) -> None:
    """Before the first search, Find Previous opens Find. Closing it returns to the entry."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE, [keyboard.KEYSYM_SHIFT_L])
    _check_find_dialog(session)

    _close_dialog_and_check_entry(session)


@pytest.mark.native_app
@_requires_entry_text
@pytest.mark.parametrize(
    "query, word, cursor, line",
    [
        pytest.param(
            "pie",
            "pie ",
            7,
            _FIRST,
            id="same-word",
        ),
        pytest.param(
            "bread",
            "bread ",
            8,
            _SECOND,
            id="other-entry",
        ),
    ],
)
def test_new_search_from_top(
    gtk_two_entries: NativeAppSession, query: str, word: str, cursor: int, line: str
) -> None:
    """Starting a new search at the top presents the first match for the new query."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    _search(session, "pi", keyboard.KEYSYM_T)
    assert helpers.capture(session) == (["pie "], [_line(7, _FIRST)])
    _search(session, query, keyboard.KEYSYM_T)
    assert helpers.capture(session) == ([word], [_line(cursor, line)])


@pytest.mark.native_app
@_requires_entry_text
def test_show_contents_after_find_next(gtk_two_entries: NativeAppSession) -> None:
    """Show Flat Review Contents opens at the character under review in the second match."""

    session = gtk_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain()
    _search(session, "recipe", keyboard.KEYSYM_W)
    session.reader.wait_for_speech("recipe")
    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE)
    session.reader.wait_for_speech("recipe")
    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_DOWN)
    session.reader.wait_for_speech("e")
    session.reader.drain()

    key, modifiers = session.orca.available_keybindings()[0]
    with session.orca.bound_command("showContentsHandler", key, modifiers):
        session.orca.press_bound_key(key)
        helpers.focus_window("Flat review contents")
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Flat review contents dialog", "multi-line text", "Banana bread recipe"]
        assert brailled[-1] == _line(15, _SECOND)

        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.capture(session) == (["c"], [_line(16, _SECOND)])
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        assert helpers.capture(session) == (["e"], [_line(15, _SECOND)])

        _close_dialog_and_check_entry(session)
