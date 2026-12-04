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

"""Tests navigation by document structure in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer", ["navigation.fodt"], indirect=True),
]


def _start(writer: NativeAppSession, *, browse: bool = True) -> None:
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    if browse:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Browse mode"]


def _move(writer: NativeAppSession, key: int, *modifiers: int) -> tuple[list[str], str]:
    keyboard.press_chord(list(modifiers), key)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.25)
    return spoken, brailled[-1].full


def _move_to_heading_before_table(writer: NativeAppSession) -> None:
    for _ in range(3):
        _move(writer, keyboard.KEYSYM_DOWN)
    assert _move(writer, keyboard.KEYSYM_DOWN) == (
        ["Planting dates", "heading 2"],
        "Planting dates $l h2",
    )


def test_headings_and_paragraphs(writer: NativeAppSession) -> None:
    """Reads headings with their levels and paragraphs in both directions."""

    _start(writer)
    for key, modifiers, words, line in (
        ("h", (), ["h", "Garden plan", "heading 1"], "Garden plan $l h1"),
        ("p", (), ["p", "Plant the seeds."], "Plant the seeds. $l"),
        ("p", (), ["p", "Water the beds."], "Water the beds. $l"),
        ("p", (keyboard.KEYSYM_SHIFT_L,), ["P", "Plant the seeds."], "Plant the seeds. $l"),
        ("h", (), ["h", "Planting dates", "heading 2"], "Planting dates $l h2"),
        ("h", (keyboard.KEYSYM_SHIFT_L,), ["H", "Garden plan", "heading 1"], "Garden plan $l h1"),
    ):
        assert _move(writer, ord(key), *modifiers) == (words, line)


def test_next_heading_on_page_three(writer: NativeAppSession) -> None:
    """Reads the next heading on page three from the last heading on page one."""

    _start(writer)
    assert _move(writer, ord("h")) == (["h", "Garden plan", "heading 1"], "Garden plan $l h1")
    assert _move(writer, ord("h")) == (["h", "Planting dates", "heading 2"], "Planting dates $l h2")
    result = _move(writer, ord("h"))
    if result[1] == "Garden plan $l h1":
        version = version_helpers.command_version(("soffice", "--version"))
        if version and version[:2] == (26, 8):
            pytest.xfail("Writer omits offscreen headings (tdf#35652)")
    assert result == (["h", "Harvest", "heading 1"], "Harvest $l h1")
    assert _move(writer, ord("h"), keyboard.KEYSYM_SHIFT_L) == (
        ["H", "Planting dates", "heading 2"],
        "Planting dates $l h2",
    )


def test_jump_to_table(writer: NativeAppSession) -> None:
    """Announces the table and first row, then reads the next cell's paragraph with P."""

    _start(writer)
    spoken, line = _move(writer, ord("t"))
    assert spoken[-5:] == ["Planting-1", "table with 2 rows 2 columns", "Beans", "A1 April", "B1"]
    assert line == "Beans $l April $l"
    spoken, line = _move(writer, ord("p"))
    assert spoken[-2:] == ["column 2", "April"]
    assert line == "April $l"
    spoken, line = _move(writer, ord("t"), keyboard.KEYSYM_SHIFT_L)
    assert spoken[-4:] == ["Wrapping to bottom.", "Beans", "A1 April", "B1"]
    assert line == "Beans $l April $l"


def test_move_to_next_cell_after_table_jump(writer: NativeAppSession) -> None:
    """Moves to the second cell after jumping to the table in browse mode."""

    _start(writer)
    assert _move(writer, ord("t"))[1] == "Beans $l April $l"
    result = _move(writer, keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L)
    assert result == (["April", "Row 1, column 2."], "Row 1, column 2.")


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_move_between_cells(writer: NativeAppSession, browse: bool) -> None:
    """Reads cell contents and coordinates when moving between cells."""

    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    spoken, line = _move(writer, keyboard.KEYSYM_DOWN)
    assert spoken[-1] == "Beans"
    assert line == "Beans $l"
    if browse:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Browse mode"]
    for key, cell, location in (
        (keyboard.KEYSYM_RIGHT, "April", "Row 1, column 2."),
        (keyboard.KEYSYM_DOWN, "March", "Row 2, column 2."),
        (keyboard.KEYSYM_LEFT, "Peas", "Row 2, column 1."),
        (keyboard.KEYSYM_UP, "Beans", "Row 1, column 1."),
    ):
        assert _move(writer, key, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L) == (
            [cell, location],
            location,
        )


def test_arrow_through_table_in_focus_mode(writer: NativeAppSession) -> None:
    """Reads down and back up a column and announces entering and leaving the table."""

    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    table = ["Planting-1", "table with 2 rows 2 columns"]
    for key, speech, line in (
        (keyboard.KEYSYM_DOWN, [*table, "row 1", "column 1", "Beans"], "Beans $l"),
        (keyboard.KEYSYM_DOWN, ["row 2", "Peas"], "Peas $l"),
        (keyboard.KEYSYM_DOWN, ["leaving table.", "End of schedule."], "End of schedule. $l"),
        (keyboard.KEYSYM_UP, [*table, "row 2", "column 1", "Peas"], "Peas $l"),
        (keyboard.KEYSYM_UP, ["row 1", "Beans"], "Beans $l"),
        (
            keyboard.KEYSYM_UP,
            ["leaving table.", "Planting dates", "heading 2"],
            "Planting dates $l h2",
        ),
    ):
        assert _move(writer, key) == (speech, line)


def test_arrow_through_table_in_browse_mode(writer: NativeAppSession) -> None:
    """Reads each cell and the text on either side of the table with Down and Up."""

    _start(writer)
    _move_to_heading_before_table(writer)
    cells = ("Beans", "April", "Peas", "March")
    for key, paragraphs in (
        (keyboard.KEYSYM_DOWN, (*cells, "End of schedule.")),
        (keyboard.KEYSYM_UP, tuple(reversed(cells))),
    ):
        for paragraph in paragraphs:
            spoken, line = _move(writer, key)
            assert paragraph in spoken
            assert line == f"{paragraph} $l"
    spoken, line = _move(writer, keyboard.KEYSYM_UP)
    assert spoken[-2:] == ["Planting dates", "heading 2"]
    assert line == "Planting dates $l h2"


def test_tab_between_cells(writer: NativeAppSession) -> None:
    """Reads cell text and coordinate changes as Tab and Shift+Tab cross rows."""

    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    assert _move(writer, keyboard.KEYSYM_DOWN)[1] == "Beans $l"
    shift = (keyboard.KEYSYM_SHIFT_L,)
    for modifiers, coordinates, cell in (
        ((), ["column 2"], "April"),
        ((), ["row 2", "column 1"], "Peas"),
        ((), ["column 2"], "March"),
        (shift, ["column 1"], "Peas"),
        (shift, ["row 1", "column 2"], "April"),
        (shift, ["column 1"], "Beans"),
    ):
        assert _move(writer, keyboard.KEYSYM_TAB, *modifiers) == (
            [*coordinates, cell],
            f"{cell} $l",
        )


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_read_across_plain_page_break(writer: NativeAppSession, browse: bool) -> None:
    """Reads between body paragraphs on successive pages without a header or footer."""

    _start(writer, browse=False)
    assert _move(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_ALT_L) == (
        ["Notes on page two."],
        "Notes on page two. $l",
    )
    if browse:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Browse mode"]
    for key, line in (
        (keyboard.KEYSYM_UP, "End of schedule."),
        (keyboard.KEYSYM_DOWN, "Notes on page two."),
    ):
        assert _move(writer, key) == ([line], line + " $l")
