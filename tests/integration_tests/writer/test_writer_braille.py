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

# pylint: disable=too-many-arguments
"""Tests braille cursor routing and panning in Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["field-notes.fodt"], indirect=True),
]

_FIRST = "Spring morning."
_CONTRACTED = ",spr+ morn+4"
_EXPANDED_FIRST = "_spring morn+4 $l"
_EXPANDED_SECOND = ",spr+ morning. $l"


def _start(
    writer: NativeAppSession,
    *,
    contracted: bool = False,
    expand: bool = False,
    word_wrap: bool = False,
    show_eol: bool = True,
    width: int = 32,
    browse: bool = False,
) -> None:
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("BraillePresenter", "WordWrapIsEnabled", word_wrap)
    writer.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", show_eol)
    writer.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", contracted)
    if contracted:
        writer.orca.set("BraillePresenter", "ContractionTable", "en-us-g2")
        writer.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", expand)
    writer.orca.set("BraillePresenter", "MonitorCellCount", width)
    writer.orca.set("BraillePresenter", "MonitorIsEnabled", width != 32)
    helpers.move_to_bottom(writer)
    helpers.move_to_top(writer)
    if browse:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.speech(writer) == ["Browse mode"]


@pytest.mark.parametrize("selected", [False, True])
@pytest.mark.parametrize("contracted", [False, True])
def test_route_within_word(writer: NativeAppSession, contracted: bool, selected: bool) -> None:
    """Routing within Spring moves the cursor to the character and clears any selection."""

    _start(writer, contracted=contracted)
    line = (_CONTRACTED if contracted else _FIRST) + " $l"
    if selected:
        keyboard.press_chord(
            [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
        )
        spoken, brailled = helpers.capture(writer)
        selected_cells = 6 if contracted else 7
        assert spoken == ["Spring ", "selected"]
        assert brailled[-1].mask == "\xc0" * selected_cells + "\x00" * (len(line) - selected_cells)

    writer.orca.press_routing_key(4)
    _, brailled = helpers.capture(writer)
    assert brailled[-1] == helpers.BrailleLine(4, line, line, "\x00" * len(line))
    assert helpers.say_selection(writer) == ["No selected text."]
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.speech(writer) == ["p" if contracted else "r"]


@pytest.mark.parametrize(
    ("browse", "route"),
    [
        pytest.param(False, False, id="focus-keyboard"),
        pytest.param(True, False, id="browse-keyboard"),
        pytest.param(False, True, id="focus-routing"),
        pytest.param(True, True, id="browse-routing"),
    ],
)
def test_expanded_word_follows_caret(writer: NativeAppSession, browse: bool, route: bool) -> None:
    """Moving from Spring to morning and back expands only the word under the cursor."""

    _start(writer, contracted=True, expand=True, browse=browse)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(writer)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _, brailled = helpers.capture(writer)
    assert (brailled[-1].full, brailled[-1].cursor_cell) == (_EXPANDED_FIRST, 1)
    if route:
        writer.orca.press_routing_key(9)
    else:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        if browse:
            helpers.capture(writer)
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    _, brailled = helpers.capture(writer)
    assert (brailled[-1].full, brailled[-1].cursor_cell) == (_EXPANDED_SECOND, 7)
    if route:
        writer.orca.press_routing_key(1)
    else:
        keyboard.tap_key(keyboard.KEYSYM_HOME)
    _, brailled = helpers.capture(writer)
    assert (brailled[-1].full, brailled[-1].cursor_cell) == (_EXPANDED_FIRST, 1)


@pytest.mark.parametrize("pan", [False, True], ids=["rightmost-cell", "after-pan"])
@pytest.mark.parametrize("show_eol", [False, True], ids=["blank", "eol-symbol"])
def test_route_to_end_of_line(writer: NativeAppSession, pan: bool, show_eol: bool) -> None:
    """Routing just past the period leaves the caret at the end of the paragraph."""

    _start(writer, contracted=True, show_eol=show_eol, width=12 if pan else 13)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(writer)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    _, brailled = helpers.capture(writer)
    suffix = " $l" if show_eol else " "
    assert brailled[-1].full == _CONTRACTED + suffix
    if pan:
        with helpers.bound_pan_keys(writer) as (_, right):
            writer.orca.press_bound_key(right)
            spoken, brailled = helpers.capture(writer)
        assert spoken == []
        assert brailled[-1].visible == "morn+4" + suffix
        writer.orca.press_routing_key(7)
    else:
        assert brailled[-1].visible == _CONTRACTED + " "
        writer.orca.press_routing_key(13)
    helpers.capture(writer)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(writer)
    assert spoken == ["."]
    full = _CONTRACTED + suffix
    visible = "morn+4" + suffix if pan else _CONTRACTED + " "
    assert brailled[-1] == helpers.BrailleLine(6 if pan else 12, full, visible, "\x00" * len(full))


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_pan_between_paragraphs(writer: NativeAppSession, browse: bool) -> None:
    """Pans across a paragraph break and a wrapped line, then back to the first period."""

    _start(writer, browse=browse)
    wrapped = "The garden path follows the stone wall "
    continuation = "before turning toward the gate."
    with helpers.bound_pan_keys(writer) as (left, right):
        for key, text, visible, cell in (
            (right, wrapped, wrapped[:32], 1),
            (right, wrapped, "stone wall  $l", 0),
            (right, continuation, continuation + " ", 1),
            (left, wrapped, "stone wall  $l", 11),
            (left, wrapped, wrapped[:32], 0),
            (left, _FIRST, _FIRST + " $l", 16),
        ):
            writer.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
            assert spoken == []
            assert (brailled[-1].full, brailled[-1].visible, brailled[-1].cursor_cell) == (
                text + " $l",
                visible,
                cell,
            )
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(writer)
    assert spoken == ["."]
    assert brailled[-1].cursor_cell == 15


@pytest.mark.parametrize("word_wrap", [False, True], ids=["no-wrap", "wrap"])
def test_pan_with_selection(writer: NativeAppSession, word_wrap: bool) -> None:
    """Panning a selected line keeps its underline and exposes the preceding words."""

    _start(writer, contracted=True, word_wrap=word_wrap, width=14)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(writer)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(writer)
    assert spoken == ["The garden path follows the stone wall", "selected"]
    full = ',! g>d5 pa? foll{s ! /"o wall  $l'
    mask = "\xc0" * 29 + "\x00" * (len(full) - 29)
    cell, visible = (5, "wall  $l") if word_wrap else (14, '{s ! /"o wall ')
    assert brailled[-1] == helpers.BrailleLine(cell, full, visible, mask)
    with helpers.bound_pan_keys(writer) as (left, right):
        for key, cell, visible in (
            (left, 0, 'foll{s ! /"o ' if word_wrap else 'foll{s ! /"o w'),
            (right, 5, "wall  $l"),
        ):
            writer.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(writer)
            assert spoken == []
            assert brailled[-1] == helpers.BrailleLine(cell, full, visible, mask)


def test_pan_after_resizing_monitor(writer: NativeAppSession) -> None:
    """Panning uses the new width after shrinking and widening the braille monitor."""

    _start(writer, word_wrap=True, width=20)
    full = _FIRST + " $l"
    with helpers.bound_pan_keys(writer) as (left, right):
        for width, key, cell, visible in ((12, right, 0, "morning. $l"), (20, left, 1, full)):
            writer.orca.set("BraillePresenter", "MonitorCellCount", width)
            writer.orca.press_bound_key(key)
            assert helpers.capture(writer) == (
                [],
                [helpers.BrailleLine(cell, full, visible, "\x00" * len(full))],
            )
