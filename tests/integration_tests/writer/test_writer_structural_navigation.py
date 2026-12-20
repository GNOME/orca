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
    pytest.mark.parametrize("writer_for_file", ["navigation.fodt"], indirect=True),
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
    assert brailled, "Nothing was shown in braille."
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
    """Announces the table and first row with Find open, then reads the next paragraph with P."""

    spoken, line = _move(writer, keyboard.KEYSYM_F, keyboard.KEYSYM_CONTROL_L)
    assert spoken == [
        "Find Values Please press enter to go into child control for more operations panel",
        "editable combo box",
    ]
    title = "navigation.fodt \u2014 LibreOffice Writer"
    assert line == (
        f"soffice application {title} frame {title} root pane Find tool bar "
        "Please press enter to go into child control for more operations "
        "Find Values panel combo box"
    )
    _move(writer, keyboard.KEYSYM_F6, keyboard.KEYSYM_CONTROL_L)
    _start(writer)
    spoken, line = _move(writer, ord("t"))
    assert spoken == ["t", "Planting-1", "table with 2 rows 2 columns", "Beans", "A1 April", "B1"]
    assert line == "Beans $l April $l"
    spoken, line = _move(writer, ord("p"))
    assert spoken == ["p", "column 2", "April"]
    assert line == "April $l"
    spoken, line = _move(writer, ord("t"), keyboard.KEYSYM_SHIFT_L)
    assert spoken == ["T", "Wrapping to bottom.", "Beans", "A1"]
    assert line == "Beans $l"


def test_move_to_next_cell_after_table_jump(writer: NativeAppSession) -> None:
    """Moves to the second cell after jumping to the table in browse mode."""

    _start(writer)
    assert _move(writer, ord("t"))[1] == "Beans $l April $l"
    result = _move(writer, keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L)
    assert result == (["April", "Row 1, column 2."], "April $l")


@pytest.mark.parametrize("clear_column_first", [True, False], ids=["clear-column", "clear-row"])
def test_clear_dynamic_headers(writer: NativeAppSession, clear_column_first: bool) -> None:
    """Reads the remaining header after clearing one, then just the cell after clearing both."""

    _start(writer)
    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", False)
    _move(writer, ord("t"))
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_R, "Dynamic column header set for row 1"
    )
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_C, "Dynamic row header set for column A"
    )
    column = (keyboard.KEYSYM_R, "Dynamic column header cleared.")
    row = (keyboard.KEYSYM_C, "Dynamic row header cleared.")
    first, second = (column, row) if clear_column_first else (row, column)
    helpers.check_dynamic_header_command(writer, *first, clear=True)
    modifiers = (keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L)
    right, down = keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_DOWN
    approach, enter = (right, down) if clear_column_first else (down, right)
    header = "Peas row header" if clear_column_first else "April column header"
    _move(writer, approach, *modifiers)
    spoken, line = _move(writer, enter, *modifiers)
    assert (spoken, line.strip()) == ([f"{header} March"], f"{header} March $l")
    helpers.check_dynamic_header_command(writer, *second, clear=True)
    _move(writer, keyboard.KEYSYM_LEFT, *modifiers)
    assert _move(writer, right, *modifiers) == (["March"], "March $l")


@pytest.mark.parametrize("read_only", [False, True], ids=["editable", "read-only"], indirect=True)
def test_dynamic_header_text(writer: NativeAppSession, read_only: bool) -> None:
    """Reads the row and column header text when moving to March from above and from the left."""

    _start(writer, browse=not read_only)
    _move(writer, ord("t"))
    try:
        helpers.check_dynamic_header_command(
            writer, keyboard.KEYSYM_R, "Dynamic column header set for row 1"
        )
        helpers.check_dynamic_header_command(
            writer, keyboard.KEYSYM_C, "Dynamic row header set for column A"
        )
        modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L]
        for approach, enter, header in (
            (keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_DOWN, "Peas row header"),
            (keyboard.KEYSYM_LEFT, keyboard.KEYSYM_RIGHT, "April column header"),
        ):
            _move(writer, approach, *modifiers)
            keyboard.press_chord(modifiers, enter)
            spoken, brailled = helpers.capture(writer, wait_async=True)
            assert spoken == [f"{header} March", "Row 2, column 2."]
            end = "" if read_only else " $l"
            assert brailled[-1].full == f" Peas row header April column header March{end}"
    finally:
        writer.orca.call("TableNavigator", "ClearDynamicColumnHeadersRow", False)
        writer.orca.call("TableNavigator", "ClearDynamicRowHeadersColumn", False)


@pytest.mark.parametrize("read_only", [True], ids=["read-only"], indirect=True)
def test_read_only_cell(writer: NativeAppSession) -> None:
    """Reads the cell text and coordinates when moving down in a read-only table."""

    _start(writer, browse=False)
    _move(writer, ord("t"))
    modifiers = (keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L)
    _move(writer, keyboard.KEYSYM_RIGHT, *modifiers)
    keyboard.press_chord(list(modifiers), keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.25)
    assert brailled[-1].full == "March"
    assert spoken == ["March", "Row 2, column 2."]


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_move_between_cells(writer: NativeAppSession, browse: bool) -> None:
    """Reads cell contents and coordinates when moving between cells."""

    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    spoken, line = _move(writer, keyboard.KEYSYM_DOWN)
    assert spoken == ["Planting-1", "table with 2 rows 2 columns", "row 1", "column 1", "Beans"]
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
        helpers.check_table_navigation(writer, key, [cell, location], [f"{cell} $l"])


def test_first_and_last_cell(writer: NativeAppSession) -> None:
    """Reads cell contents and coordinates when moving to the last and first cell."""

    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    spoken, line = _move(writer, keyboard.KEYSYM_DOWN)
    assert spoken == ["Planting-1", "table with 2 rows 2 columns", "row 1", "column 1", "Beans"]
    assert line == "Beans $l"
    for key, cell, location in (
        (keyboard.KEYSYM_END, "March", "Row 2, column 2."),
        (keyboard.KEYSYM_HOME, "Beans", "Row 1, column 1."),
    ):
        helpers.check_table_navigation(writer, key, [cell, location], [f"{cell} $l"])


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
            assert spoken == [paragraph]
            assert line == f"{paragraph} $l"
    spoken, line = _move(writer, keyboard.KEYSYM_UP)
    assert spoken == ["Planting dates", "heading 2"]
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


def _set_dynamic_headers(writer: NativeAppSession) -> None:
    _start(writer, browse=False)
    _move_to_heading_before_table(writer)
    assert _move(writer, keyboard.KEYSYM_DOWN)[1] == "Beans $l"
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_R, "Dynamic column header set for row 1"
    )
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_C, "Dynamic row header set for column A"
    )


def test_tab_between_cells_with_dynamic_headers(writer: NativeAppSession) -> None:
    """Tests Tab and Shift+Tab between cells with dynamic headers."""

    _set_dynamic_headers(writer)
    shift = (keyboard.KEYSYM_SHIFT_L,)
    for modifiers, speech, cell in (
        ((), ["column 2"], "April"),
        ((), ["Beans column header", "row 2", "column 1"], "Peas"),
        ((), ["April column header", "column 2"], "March"),
        (shift, ["Beans column header", "column 1"], "Peas"),
        (shift, ["Beans row header", "row 1", "column 2"], "April"),
        (shift, ["column 1"], "Beans"),
    ):
        assert _move(writer, keyboard.KEYSYM_TAB, *modifiers) == ([*speech, cell], f"{cell} $l")


def test_arrow_between_cells_with_dynamic_headers(writer: NativeAppSession) -> None:
    """Tests Down and Up between cells with dynamic headers."""

    _set_dynamic_headers(writer)
    for key, speech, cell in (
        (keyboard.KEYSYM_DOWN, ["row 2"], "Peas"),
        (keyboard.KEYSYM_UP, ["row 1"], "Beans"),
        (keyboard.KEYSYM_TAB, ["column 2"], "April"),
        (keyboard.KEYSYM_DOWN, ["Peas row header", "row 2"], "March"),
        (keyboard.KEYSYM_UP, ["Beans row header", "row 1"], "April"),
    ):
        assert _move(writer, key) == ([*speech, cell], f"{cell} $l")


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
