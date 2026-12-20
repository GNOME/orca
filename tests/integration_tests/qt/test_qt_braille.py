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
"""Tests braille cursor routing and selection in a Qt text editor."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.native_app


def _configure(
    session: NativeAppSession,
    *,
    contracted: bool = False,
    expand: bool = False,
    wrap: bool = False,
    eol: bool = True,
) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", contracted)
    if contracted:
        session.orca.set("BraillePresenter", "ContractionTable", "en-us-g2")
        session.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", expand)
    session.orca.set("BraillePresenter", "WordWrapIsEnabled", wrap)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", eol)
    helpers.move_to_top(session)


def _move_to_wide_line(session: NativeAppSession) -> None:
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session)


def test_toggle_braille_translation(qt_braille_text_view: NativeAppSession) -> None:
    """Toggling translation shows the current line without and then with contractions."""

    session = qt_braille_text_view
    _configure(session, contracted=True)
    _move_to_wide_line(session)
    text = "Line two has additional words to make it long enough that"
    contracted = ",l9e two has a4i;nal ~ws 6make x l;g 5 t"
    if not qt.is_qt5():
        text += " the"
        contracted += " !"
    helpers.check_braille_translation(session, text + " $l", contracted + " $l")


@pytest.mark.parametrize("selected", [False, True], ids=["no-selection", "selection"])
@pytest.mark.parametrize(
    ("contracted", "expand", "word", "previous"),
    [
        pytest.param(False, False, "Line", "i", id="uncontracted"),
        pytest.param(True, False, "l9e", "n", id="contracted"),
        pytest.param(True, True, "line", "i", id="expanded-word"),
    ],
)
def test_route_within_word(
    qt_braille_text_view: NativeAppSession,
    contracted: bool,
    expand: bool,
    word: str,
    previous: str,
    selected: bool,
) -> None:
    """Routing to the third displayed character moves the caret and clears any selection."""

    session = qt_braille_text_view
    _configure(session, contracted=contracted, expand=expand)
    _move_to_wide_line(session)
    if selected:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    else:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == (["L", "selected"] if selected else ["i"])
    line = brailled[-1]
    assert line.visible.split()[0] == word
    marked = (2 if contracted else 1) if selected else 0
    assert line.mask == "\xc0" * marked + "\x00" * (len(line.full) - marked)

    session.orca.press_routing_key(3)
    _, brailled = helpers.capture(session)
    line = brailled[-1]
    assert line.cursor_cell > 0
    assert line.visible[line.cursor_cell - 1] == word[2]
    assert line.mask == "\x00" * len(line.full)
    assert helpers.say_selection(session) == ["No selected text."]
    routed_cell = line.cursor_cell
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == [previous]
    assert brailled[-1].cursor_cell == routed_cell - 1


def test_routing_expands_the_word_at_the_new_caret(qt_braille_text_view: NativeAppSession) -> None:
    """Routing from Line to additional and back expands the word under the braille cursor."""

    session = qt_braille_text_view
    _configure(session, contracted=True, expand=True)
    _move_to_wide_line(session)
    for cell, cursor, visible in (
        (15, 14, ",l9e two has additional ~ws 6mak"),
        (1, 1, "_line two has a4i;nal ~ws 6make "),
    ):
        session.orca.press_routing_key(cell)
        spoken, brailled = helpers.capture(session)
        assert spoken == []
        assert brailled[-1].visible == visible
        assert brailled[-1].cursor_cell == cursor


@pytest.mark.parametrize("wrap", [False, True], ids=["no-wrap", "wrap"])
@pytest.mark.parametrize("eol", [False, True], ids=["blank", "eol-symbol"])
@pytest.mark.parametrize("move", ["on-arrival", "after-right", "after-pan"])
def test_route_after_b(
    qt_braille_text_view: NativeAppSession, wrap: bool, eol: bool, move: str
) -> None:
    """Routing to the cell after b places the caret at the end of the line."""

    session = qt_braille_text_view
    _configure(session, contracted=True, wrap=wrap, eol=eol)
    if move == "after-pan":
        helpers.pan_to_end_of_line(session, show_eol=eol)
        cell = 1
    else:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        if move == "after-right":
            helpers.capture(session)
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _, brailled = helpers.capture(session)
        assert brailled[-1].visible == "ac" * 15 + "b "
        cell = 32
    session.orca.press_routing_key(cell)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["b"]
    line = brailled[-1]
    if move == "after-pan":
        assert line.full == "a" * 31 + "b" + (" $l" if eol else " ")
    else:
        assert line.cursor_cell > 0
        assert line.visible[line.cursor_cell - 1] == "b"


@pytest.mark.parametrize("wrap", [False, True], ids=["no-wrap", "wrap"])
@pytest.mark.parametrize("eol", [False, True], ids=["blank", "eol-symbol"])
def test_route_within_first_line(
    qt_braille_text_view: NativeAppSession, wrap: bool, eol: bool
) -> None:
    """Routing to e in Line one. moves the braille cursor there and Left speaks n."""

    session = qt_braille_text_view
    _configure(session, wrap=wrap, eol=eol)
    helpers.move_to_bottom(session)
    helpers.move_to_top(session)
    session.orca.press_routing_key(4)
    _, brailled = helpers.capture(session)
    assert brailled[-1].visible == ("Line one. $l" if eol else "Line one. ")
    assert brailled[-1].cursor_cell == 4
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["n"]
    assert brailled[-1].cursor_cell == 3


@pytest.mark.parametrize("contracted", [False, True], ids=["uncontracted", "contracted"])
def test_selection_mask(qt_braille_text_view: NativeAppSession, contracted: bool) -> None:
    """Selecting words underlines their displayed cells and Left clears the underline."""

    session = qt_braille_text_view
    _configure(session, contracted=contracted)
    _move_to_wide_line(session)
    for word, marked in (
        ("Line ", 5),
        ("two ", 9),
        ("has ", 13),
        ("additional ", 21 if contracted else 24),
    ):
        keyboard.press_chord(
            [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
        )
        spoken, brailled = helpers.capture(session)
        assert spoken == [word, "selected"]
        line = brailled[-1]
        assert line.mask == "\xc0" * marked + "\x00" * (len(line.full) - marked)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Text unselected.", "L"]
    assert brailled[-1].mask == "\x00" * len(brailled[-1].full)
    assert helpers.say_selection(session) == ["No selected text."]


@pytest.mark.parametrize("wrap", [False, True], ids=["no-wrap", "wrap"])
def test_pan_with_selection(qt_braille_text_view: NativeAppSession, wrap: bool) -> None:
    """Panning a selected line keeps its underline and respects braille word wrap."""

    session = qt_braille_text_view
    _configure(session, contracted=True, wrap=wrap)
    _move_to_wide_line(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    text = "Line two has additional words to make it long enough that"
    contracted = ",l9e two has a4i;nal ~ws 6make x l;g 5 t"
    if not qt.is_qt5():
        text += " the"
        contracted += " !"
    assert spoken == [text, "selected"]
    line = brailled[-1]
    full = contracted + " $l"
    mask = "\xc0" * (len(full) - 3) + "\x00" * 3
    assert line.full == full
    assert line.mask == mask
    assert line.cursor_cell == (len(contracted) - 30 if wrap else 32)
    assert line.visible == (full[31:] if wrap else full[len(contracted) - 31 : len(contracted) + 1])
    with helpers.bound_pan_keys(session) as (left, right):
        session.orca.press_bound_key(left if wrap else right)
        spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1].mask == mask
    assert brailled[-1].visible == (",l9e two has a4i;nal ~ws 6make " if wrap else " $l")


def test_route_to_selection_endpoint(qt_braille_text_view: NativeAppSession) -> None:
    """Routing to the existing caret clears the selection underline."""

    session = qt_braille_text_view
    _configure(session)
    _move_to_wide_line(session)
    helpers.check_routing_to_selection_endpoint(session)


def test_left_after_routing_to_end(qt_braille_text_view: NativeAppSession) -> None:
    """Left after routing to the blank after b shows the cursor on b."""

    session = qt_braille_text_view
    _configure(session, contracted=True, wrap=True, eol=False)
    helpers.check_cursor_after_routing_to_end(session)
