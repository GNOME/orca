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

"""Tests caret navigation in a text view when Orca controls the caret."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_ORCA_CONTROLS = "The screen reader is controlling the caret."
_APP_CONTROLS = "The application is controlling the caret."
_LINE_TWO = "Line two has additional words to make it long enough that  $l"
_LINE_TWO_VISIBLE = "Line two has additional words to"
_WRAPPED = "the text view wraps it. $l"
_LAST_LINE = "Last line. $l"
_FIRST_LINE = "OrcaTextView application frame Line one. $l"


@pytest.mark.native_app
def test_toggling_caret_control(gtk_text_view: NativeAppSession) -> None:
    """Tests toggling caret control between Orca and the application."""

    session = gtk_text_view
    helpers.move_to_top(session)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session) == (
        [_ORCA_CONTROLS],
        [helpers.BrailleLine(0, _ORCA_CONTROLS, "The screen reader is controlling", "\x00" * 43)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Line two has additional words to make it long enough that "]
    assert brailled[-1] == helpers.BrailleLine(1, _LINE_TWO, _LINE_TWO_VISIBLE, "\x00" * 61)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session) == (
        [_APP_CONTROLS],
        [helpers.BrailleLine(0, _APP_CONTROLS, "The application is controlling t", "\x00" * 41)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["the text view wraps it.\n"], gtk4=["the text view wraps it."]
    )
    assert brailled[-1] == helpers.BrailleLine(1, _WRAPPED, _WRAPPED, "\x00" * 26)


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_caret_navigation_by_character_word_and_line(gtk_text_view: NativeAppSession) -> None:
    """Tests caret navigation by character, by word, and by line."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Line two has additional words to make it long enough that "]
    assert brailled[-1] == helpers.BrailleLine(1, _LINE_TWO, _LINE_TWO_VISIBLE, "\x00" * 61)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["the text view wraps it.\n"], gtk4=["the text view wraps it."]),
        [helpers.BrailleLine(1, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["Line three.\n"], gtk4=["Line three."]),
        [helpers.BrailleLine(1, "Line three. $l", "Line three. $l", "\x00" * 14)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["the text view wraps it.\n"], gtk4=["the text view wraps it."]),
        [helpers.BrailleLine(1, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["h"],
        [helpers.BrailleLine(2, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["the"],
        [helpers.BrailleLine(4, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["blank"],
        [helpers.BrailleLine(24, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["t"],
        [helpers.BrailleLine(1, _WRAPPED, _WRAPPED, "\x00" * 26)],
    )

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        [" "],
        [helpers.BrailleLine(28, _LINE_TWO, "to make it long enough that  $l", "\x00" * 61)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["that"],
        [helpers.BrailleLine(24, _LINE_TWO, "to make it long enough that  $l", "\x00" * 61)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["Line one.\n"], gtk4=["Line one."]),
        [helpers.BrailleLine(1, _FIRST_LINE, "Line one. $l", "\x00" * 43)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_caret_navigation_at_the_start_and_end(gtk_text_view: NativeAppSession) -> None:
    """Tests caret navigation at the start and end of the text."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Last line."]
    assert brailled[-1] == helpers.BrailleLine(11, _LAST_LINE, _LAST_LINE, "\x00" * 13)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["blank"],
        [helpers.BrailleLine(11, _LAST_LINE, _LAST_LINE, "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["L"],
        [helpers.BrailleLine(1, _LAST_LINE, _LAST_LINE, "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["boundary in the view.\n"], gtk4=["boundary in the view."]),
        [
            helpers.BrailleLine(
                1, "boundary in the view. $l", "boundary in the view. $l", "\x00" * 24
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["Line one.\n"], gtk4=["Line one."]),
        [helpers.BrailleLine(1, _FIRST_LINE, "Line one. $l", "\x00" * 43)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == ([], [])

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_selection_with_shift_plus_arrows(gtk_text_view: NativeAppSession) -> None:
    """Tests selection with shift plus the arrow keys."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Line one.\n", "selected"]
    assert brailled[-1] == helpers.BrailleLine(1, _LINE_TWO, _LINE_TWO_VISIBLE, "\x00" * 61)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1:]) == (
        ["L", "selected"],
        [helpers.BrailleLine(2, _LINE_TWO, _LINE_TWO_VISIBLE, "\xc0" + "\x00" * 60)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1:]) == (
        ["ine two has additional words to make it long enough that", "selected"],
        [
            helpers.BrailleLine(
                32, _LINE_TWO, "rds to make it long enough that ", "\xc0" * 57 + "\x00" * 4
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["Text unselected.", "the text view wraps it.\n"],
        gtk4=["Text unselected.", "the text view wraps it."],
    )
    assert brailled[-1] == helpers.BrailleLine(1, _WRAPPED, _WRAPPED, "\x00" * 26)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_say_all_and_where_am_i(gtk_text_view: NativeAppSession) -> None:
    """Tests say all and where am I."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Line two has additional words to make it long enough that "]
    assert brailled[-1] == helpers.BrailleLine(1, _LINE_TWO, _LINE_TWO_VISIBLE, "\x00" * 61)

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        ["multi-line text", "Line two has additional words to make it long enough that "],
        [helpers.BrailleLine(1, _LINE_TWO, _LINE_TWO_VISIBLE, "\x00" * 61)],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken, brailled = helpers.capture(session, quiescence=0.4, overall=10.0)
    assert spoken == helpers.expected_for_gtk(
        [
            "Line two has additional words to make it long enough that the text view wraps it.\n",
            "Line three.\n",
            "Line four also has extra words to push it past the wrap boundary in the view.\n",
            "Last line.",
        ],
        gtk4=[
            "Line two has additional words to make it long enough that the text view wraps it.",
            "Line three.",
            "Line four also has extra words to push it past the wrap boundary in the view.",
            "Last line.",
        ],
    )
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Last line. $l")

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        helpers.expected_for_gtk(["boundary in the view.\n"], gtk4=["boundary in the view."]),
        [
            helpers.BrailleLine(
                1, "boundary in the view. $l", "boundary in the view. $l", "\x00" * 24
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Last line."],
        [helpers.BrailleLine(1, _LAST_LINE, _LAST_LINE, "\x00" * 13)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
def test_toggling_layout_mode(gtk_text_view: NativeAppSession) -> None:
    """Tests toggling layout mode."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]
    assert session.orca.get("CaretNavigator", "LayoutMode") is True

    ((key, mods),) = session.orca.available_keybindings(1)
    with session.orca.bound_command("toggle_layout_mode", key, mods):
        session.orca.press_bound_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Object mode."]
        assert brailled[-1] == helpers.BrailleLine(0, "Object mode.", "Object mode.", "\x00" * 12)
        assert session.orca.get("CaretNavigator", "LayoutMode") is False

        session.orca.press_bound_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Layout mode."]
        assert brailled[-1] == helpers.BrailleLine(0, "Layout mode.", "Layout mode.", "\x00" * 12)
        assert session.orca.get("CaretNavigator", "LayoutMode") is True

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason=(
        "GTK4 TextView omits caret-moved events when typing or deleting text: "
        "https://gitlab.gnome.org/GNOME/gtk/-/work_items/7461"
    ),
    strict=True,
    raises=AssertionError,
)
def test_typing_and_deleting(gtk_text_view: NativeAppSession) -> None:
    """Tests typing and deleting text."""

    # This test adds a line to the buffer, so it must remain the last one in the file.
    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Last line."]
    assert brailled[-1] == helpers.BrailleLine(11, _LAST_LINE, _LAST_LINE, "\x00" * 13)

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1] == helpers.BrailleLine(1, " $l", " $l", "\x00" * 3)

    keyboard.tap_key(ord("a"))
    spoken, brailled = helpers.capture(session)
    assert spoken == ["a"]
    assert brailled[-1] == helpers.BrailleLine(2, "a $l", "a $l", "\x00" * 4)

    keyboard.tap_key(ord("b"))
    spoken, brailled = helpers.capture(session)
    assert spoken == ["b"]
    assert brailled[-1] == helpers.BrailleLine(3, "ab $l", "ab $l", "\x00" * 5)

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["b"],
        [helpers.BrailleLine(2, "ab $l", "ab $l", "\x00" * 5)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["a"],
        [helpers.BrailleLine(1, "ab $l", "ab $l", "\x00" * 5)],
    )

    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["blank"],
        [helpers.BrailleLine(3, "ab $l", "ab $l", "\x00" * 5)],
    )

    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    assert helpers.capture(session) == (["b"], [helpers.BrailleLine(2, "a $l", "a $l", "\x00" * 4)])

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (["a"], [helpers.BrailleLine(1, "a $l", "a $l", "\x00" * 4)])

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Last line.\n"],
        [helpers.BrailleLine(1, _LAST_LINE, _LAST_LINE, "\x00" * 13)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]
