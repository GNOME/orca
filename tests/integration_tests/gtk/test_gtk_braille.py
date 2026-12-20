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

# pylint: disable=too-many-arguments,too-many-positional-arguments
"""Tests braille selection and cursor routing in a GTK text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_LINE_COMPUTER = "Line two has additional words to make it long enough that  $l"
_LINE_CONTRACTED = ",l9e two has a4i;nal ~ws 6make x l;g 5 t  $l"


def _mask(full: str, selected_cells: int) -> str:
    """Returns a full-line mask with the selector indicator on the first selected_cells cells."""

    return "\xc0" * selected_cells + "\x00" * (len(full) - selected_cells)


def _configure_braille(
    session: NativeAppSession,
    *,
    table: str | None,
    word_wrap: bool = False,
    expand_at_cursor: bool = False,
) -> None:
    """Sets braille translation and word wrap for the text view."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "WordWrapIsEnabled", word_wrap)
    if table is None:
        session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", False)
    else:
        session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", True)
        session.orca.set("BraillePresenter", "ContractionTable", table)
        session.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", expand_at_cursor)


def _move_to_wide_line(session: NativeAppSession) -> None:
    """Moves to the start of the line used for word routing and selection."""

    helpers.move_to_top(session, quiescence=0.4)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


def _select_word(session: NativeAppSession) -> tuple[list[str], helpers.BrailleLine]:
    """Extends the selection by one word and returns the capture."""

    keyboard.press_chord(
        [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
    )
    spoken, brailled = helpers.capture(session)
    return spoken, brailled[-1]


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_toggle_braille_translation(gtk_braille_text_view: NativeAppSession) -> None:
    """Toggling translation shows the current line without and then with contractions."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2")
    _move_to_wide_line(session)
    helpers.check_braille_translation(session, _LINE_COMPUTER, _LINE_CONTRACTED)


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_selection_mask_uncontracted(gtk_braille_text_view: NativeAppSession) -> None:
    """Tests that the selection underline spans the verbatim cells of each selected word."""

    session = gtk_braille_text_view
    _configure_braille(session, table=None)
    _move_to_wide_line(session)
    line = _LINE_COMPUTER
    assert _select_word(session) == (
        ["Line", "selected"],
        helpers.BrailleLine(5, line, "Line two has additional words to", _mask(line, 4)),
    )
    assert _select_word(session) == (
        [" two", "selected"],
        helpers.BrailleLine(9, line, "Line two has additional words to", _mask(line, 8)),
    )
    assert _select_word(session) == (
        [" has", "selected"],
        helpers.BrailleLine(13, line, "Line two has additional words to", _mask(line, 12)),
    )
    assert _select_word(session) == (
        [" additional", "selected"],
        helpers.BrailleLine(24, line, "Line two has additional words to", _mask(line, 23)),
    )

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Text unselected.", "L"]
    assert brailled[-1] == helpers.BrailleLine(
        1, line, "Line two has additional words to", "\x00" * len(line)
    )
    assert helpers.say_selection(session) == ["No selected text."]


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_selection_mask_contracted(gtk_braille_text_view: NativeAppSession) -> None:
    """Tests that the selection underline tracks the contracted cells."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2")
    _move_to_wide_line(session)
    line = _LINE_CONTRACTED
    assert _select_word(session) == (
        ["Line", "selected"],
        helpers.BrailleLine(5, line, ",l9e two has a4i;nal ~ws 6make x", _mask(line, 4)),
    )
    assert _select_word(session) == (
        [" two", "selected"],
        helpers.BrailleLine(9, line, ",l9e two has a4i;nal ~ws 6make x", _mask(line, 8)),
    )
    assert _select_word(session) == (
        [" has", "selected"],
        helpers.BrailleLine(13, line, ",l9e two has a4i;nal ~ws 6make x", _mask(line, 12)),
    )
    assert _select_word(session) == (
        [" additional", "selected"],
        helpers.BrailleLine(21, line, ",l9e two has a4i;nal ~ws 6make x", _mask(line, 20)),
    )


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_pan_contracted_selection_word_wrap_off(gtk_braille_text_view: NativeAppSession) -> None:
    """Tests panning a selected wide line: word-wrap off cuts the window at a fixed 32 cells."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", word_wrap=False)
    _move_to_wide_line(session)
    line = _LINE_CONTRACTED
    mask = _mask(line, 40)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1]) == (
        ["Line two has additional words to make it long enough that", "selected"],
        helpers.BrailleLine(32, line, "has a4i;nal ~ws 6make x l;g 5 t ", mask),
    )
    with helpers.bound_pan_keys(session) as (_left_key, right_key):
        session.orca.press_bound_key(right_key)
        assert helpers.capture(session) == (
            [],
            [helpers.BrailleLine(1, line, "  $l", mask)],
        )


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 24, when=gtk.is_gtk4())
def test_pan_contracted_selection_word_wrap_on(gtk_braille_text_view: NativeAppSession) -> None:
    """Tests panning a selected wide line: word-wrap on breaks the window at word boundaries."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", word_wrap=True)
    _move_to_wide_line(session)
    line = _LINE_CONTRACTED
    # Same selection mask as word-wrap off; only the visible window differs (word-aligned, not cut).
    mask = _mask(line, 40)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert (spoken, brailled[-1]) == (
        ["Line two has additional words to make it long enough that", "selected"],
        helpers.BrailleLine(10, line, "x l;g 5 t  $l", mask),
    )
    with helpers.bound_pan_keys(session) as (left_key, _right_key):
        session.orca.press_bound_key(left_key)
        assert helpers.capture(session) == (
            [],
            [helpers.BrailleLine(0, line, ",l9e two has a4i;nal ~ws 6make ", mask)],
        )


@pytest.mark.native_app
@pytest.mark.parametrize("selected", [False, True], ids=["no-selection", "selection"])
@pytest.mark.parametrize(
    ("table", "expand_at_cursor", "visible_word", "previous_character"),
    [
        pytest.param(None, False, "Line", "i", id="uncontracted"),
        pytest.param("en-us-g2", False, "l9e", "n", id="contracted"),
        pytest.param("en-us-g2", True, "line", "i", id="expanded-word"),
    ],
)
def test_route_within_word(
    gtk_braille_text_view: NativeAppSession,
    table: str | None,
    expand_at_cursor: bool,
    visible_word: str,
    previous_character: str,
    selected: bool,
) -> None:
    """Routing to the third cell of Line moves the caret to the displayed character."""

    session = gtk_braille_text_view
    _configure_braille(session, table=table, expand_at_cursor=expand_at_cursor)
    _move_to_wide_line(session)
    if selected:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    else:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == (["L", "selected"] if selected else ["i"])
    before = brailled[-1]
    assert before.visible.split()[0] == visible_word
    marked_cells = (1 if table is None else 2) if selected else 0
    assert before.mask == _mask(before.full, marked_cells)

    session.orca.press_routing_key(3)
    _, brailled = helpers.capture(session)
    after = brailled[-1]
    assert after.cursor_cell > 0
    assert after.visible[after.cursor_cell - 1] == visible_word[2]
    assert after.mask == _mask(after.full, 0)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == [previous_character]
    assert brailled[-1].cursor_cell == after.cursor_cell - 1


@pytest.mark.native_app
def test_routing_expands_the_word_at_the_new_caret(gtk_braille_text_view: NativeAppSession) -> None:
    """Routing from Line to additional and back expands the word under the braille cursor."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", expand_at_cursor=True)
    _move_to_wide_line(session)
    session.orca.press_routing_key(15)
    _, brailled = helpers.capture(session)
    line = ",l9e two has additional ~ws 6make x l;g 5 t  $l"
    assert brailled[-1] == helpers.BrailleLine(14, line, line[:32], _mask(line, 0))

    session.orca.press_routing_key(1)
    _, brailled = helpers.capture(session)
    line = "_line two has a4i;nal ~ws 6make x l;g 5 t  $l"
    assert brailled[-1] == helpers.BrailleLine(1, line, line[:32], _mask(line, 0))


@pytest.mark.native_app
def test_caret_navigation_expands_the_word_at_the_new_caret(
    gtk_braille_text_view: NativeAppSession,
) -> None:
    """Moving the caret from Line to additional expands the word under the braille cursor."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", expand_at_cursor=True)
    _move_to_wide_line(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    _, brailled = helpers.capture(session)
    line = _LINE_CONTRACTED
    assert brailled[-1] == helpers.BrailleLine(5, line, line[:32], _mask(line, 0))

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    _, brailled = helpers.capture(session)
    line = ",l9e two has additional ~ws 6make x l;g 5 t  $l"
    assert brailled[-1] == helpers.BrailleLine(14, line, line[:32], _mask(line, 0))


@pytest.mark.native_app
@pytest.mark.parametrize("word_wrap", [False, True], ids=["no-wrap", "wrap"])
@pytest.mark.parametrize("show_eol", [True, False], ids=["eol-symbol", "blank"])
def test_route_to_end_of_line(
    gtk_braille_text_view: NativeAppSession, show_eol: bool, word_wrap: bool
) -> None:
    """After routing past the last character, Left presents the final b."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", word_wrap=word_wrap)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", show_eol)
    try:
        helpers.pan_to_end_of_line(session, show_eol=show_eol)
        session.orca.press_routing_key(1)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["b"]
        assert brailled[-1].full == "a" * 31 + "b" + (" $l" if show_eol else " ")
    finally:
        session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", True)


@pytest.mark.native_app
@pytest.mark.parametrize("show_eol", [False, True], ids=["blank", "eol-symbol"])
@pytest.mark.parametrize("move_right", [False, True], ids=["on-arrival", "after-right"])
@pytest.mark.parametrize("word_wrap", [False, True], ids=["no-wrap", "wrap"])
def test_route_to_rightmost_cell_after_b(
    gtk_braille_text_view: NativeAppSession, move_right: bool, show_eol: bool, word_wrap: bool
) -> None:
    """Pressing the routing key above the cell after b places the caret at the end of the line."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", word_wrap=word_wrap)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", show_eol)
    try:
        helpers.move_to_top(session)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        if move_right:
            helpers.capture(session)
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _, brailled = helpers.capture(session)
        assert brailled[-1].visible == "ac" * 15 + "b "

        session.orca.press_routing_key(32)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["b"]
        line = brailled[-1]
        assert line.cursor_cell > 0
        assert line.visible[line.cursor_cell - 1] == "b"
    finally:
        session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", True)


@pytest.mark.native_app
@pytest.mark.parametrize("show_eol", [False, True], ids=["blank", "eol-symbol"])
@pytest.mark.parametrize("word_wrap", [False, True], ids=["no-wrap", "wrap"])
def test_route_within_first_line(
    gtk_braille_text_view: NativeAppSession, show_eol: bool, word_wrap: bool
) -> None:
    """Routing to the e in Line one. moves the braille cursor there and Left speaks n."""

    session = gtk_braille_text_view
    _configure_braille(session, table=None, word_wrap=word_wrap)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", show_eol)
    try:
        helpers.move_to_bottom(session)
        helpers.move_to_top(session)
        session.orca.press_routing_key(4)
        _, brailled = helpers.capture(session)
        assert brailled[-1].visible == ("Line one. $l" if show_eol else "Line one. ")
        assert brailled[-1].cursor_cell == 4
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["n"]
        assert brailled[-1].cursor_cell == 3
    finally:
        session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", True)


@pytest.mark.native_app
def test_route_to_selection_endpoint(gtk_braille_text_view: NativeAppSession) -> None:
    """Routing to the existing caret clears the selection underline."""

    session = gtk_braille_text_view
    _configure_braille(session, table=None)
    _move_to_wide_line(session)
    helpers.check_routing_to_selection_endpoint(session)


@pytest.mark.native_app
def test_left_after_routing_to_end(gtk_braille_text_view: NativeAppSession) -> None:
    """Left after routing to the blank after b shows the cursor on b."""

    session = gtk_braille_text_view
    _configure_braille(session, table="en-us-g2", word_wrap=True)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", False)
    try:
        helpers.check_cursor_after_routing_to_end(session)
    finally:
        session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", True)
