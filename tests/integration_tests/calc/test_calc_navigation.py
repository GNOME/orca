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

# pylint: disable=too-many-locals
"""Tests navigation between cells and sheets in LibreOffice Calc."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("calc_for_file", ["harvest.fods"], indirect=True),
]


def _move_to_first_cell(calc: NativeAppSession) -> list[str]:
    # Nothing is presented when the first cell is already active, but moving down always is.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(calc, wait_async=True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    return helpers.capture(calc, wait_async=True)[0]


@pytest.fixture(name="calc")
def _first_sheet(calc_for_file: NativeAppSession) -> NativeAppSession:
    """Shows the first sheet with default settings and no dynamic headers."""

    calc = calc_for_file
    # Setting the active profile clears all runtime overrides back to their defaults.
    calc.orca.set("ProfileManager", "ActiveProfile", "default")
    if not calc.orca.get("DocumentPresenter", "InFocusMode"):
        calc.orca.call("DocumentPresenter", "TogglePresentationMode", False)
    for _ in range(3):
        if any("Crop" in item for item in _move_to_first_cell(calc)):
            break
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
        helpers.capture(calc, wait_async=True)
    calc.orca.call("TableNavigator", "ClearDynamicColumnHeadersRow", False)
    calc.orca.call("TableNavigator", "ClearDynamicRowHeadersColumn", False)
    return calc


def _move(calc: NativeAppSession, key: int, *modifiers: int) -> tuple[list[str], str]:
    keyboard.press_chord(list(modifiers), key)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    return spoken, brailled[-1].full


def _start(calc: NativeAppSession) -> None:
    calc.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(calc)


def test_cells_and_sheets(calc: NativeAppSession) -> None:
    """Reads cell values and addresses, including the active cell when changing sheets."""

    _start(calc)
    ctrl = keyboard.KEYSYM_CONTROL_L
    for key, modifiers, value, address in (
        (keyboard.KEYSYM_RIGHT, (), "April", "B1"),
        (keyboard.KEYSYM_DOWN, (), "12", "B2"),
        (keyboard.KEYSYM_LEFT, (), "Beans", "A2"),
        (keyboard.KEYSYM_UP, (), "Crop", "A1"),
        (keyboard.KEYSYM_END, (ctrl,), "30", "C3"),
        (keyboard.KEYSYM_HOME, (ctrl,), "Crop", "A1"),
    ):
        assert _move(calc, key, *modifiers) == (
            [value, address],
            f"{value} {address}",
        )
    assert _move(calc, keyboard.KEYSYM_PAGE_DOWN, ctrl) == (
        ["Sheet Autumn", "Fruit", "A1"],
        "Fruit A1",
    )
    assert _move(calc, keyboard.KEYSYM_RIGHT) == (["September", "B1"], "September B1")
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["42", "B2"], "42 B2")
    assert _move(calc, keyboard.KEYSYM_PAGE_UP, ctrl) == (
        ["Sheet Spring", "Crop", "A1"],
        "Crop A1",
    )
    assert _move(calc, keyboard.KEYSYM_PAGE_DOWN, ctrl) == (
        ["Sheet Autumn", "42", "B2"],
        "42 B2",
    )


@pytest.mark.parametrize("full_range", [False, True], ids=["changes", "range"])
def test_selected_cells(calc: NativeAppSession, full_range: bool) -> None:
    """Shift+Arrow announces the changed cells or the entire selected range."""

    _start(calc)
    calc.orca.set("SpeechPresenter", "AlwaysAnnounceSelectedRangeInSpreadsheet", full_range)
    for key, change, selection in (
        (keyboard.KEYSYM_RIGHT, "April B1 selected", "Crop A1 through April B1 selected"),
        (keyboard.KEYSYM_DOWN, "Beans A2 through 12 B2 selected", "Crop A1 through 12 B2 selected"),
        (
            keyboard.KEYSYM_LEFT,
            "April B1 through 12 B2 unselected",
            "Crop A1 through Beans A2 selected",
        ),
        (keyboard.KEYSYM_UP, "Beans A2 unselected", "Crop A1 selected"),
        (keyboard.KEYSYM_DOWN, "Beans A2 selected", "Crop A1 through Beans A2 selected"),
        (
            keyboard.KEYSYM_RIGHT,
            "April B1 through 12 B2 selected",
            "Crop A1 through 12 B2 selected",
        ),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
        assert helpers.capture(calc, wait_async=True) == ([selection if full_range else change], [])

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(calc, wait_async=True) == (
        ["April", "B1"],
        [helpers.BrailleLine(1, "April B1", "April B1", "\x00" * 8)],
    )


def test_select_rows(calc: NativeAppSession) -> None:
    """Shift+Space selects a row and Shift+Down adds each subsequent row."""

    _start(calc)
    for row, key in enumerate(
        (keyboard.KEYSYM_SPACE, keyboard.KEYSYM_DOWN, keyboard.KEYSYM_DOWN), 1
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
        assert helpers.capture(calc, wait_async=True) == ([f"Row {row} selected"], [])

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(calc, wait_async=True) == (
        ["Rows 1 through 3 unselected"],
        [helpers.BrailleLine(1, "April B1", "April B1", "\x00" * 8)],
    )


def test_select_columns(calc: NativeAppSession) -> None:
    """Ctrl+Space selects a column and Ctrl+Shift+Right announces the added columns."""

    _start(calc)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    assert helpers.capture(calc, wait_async=True) == (["Column A selected"], [])

    keyboard.press_chord(
        [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
    )
    assert helpers.capture(calc, wait_async=True) == (["Columns B through C selected"], [])

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(calc, wait_async=True) == (
        ["Columns A through C unselected"],
        [helpers.BrailleLine(1, "Beans A2", "Beans A2", "\x00" * 8)],
    )


def test_select_columns_after_switching_sheets(calc: NativeAppSession) -> None:
    """Ctrl+Space announces the selected column on the new sheet."""

    _start(calc)
    ctrl = keyboard.KEYSYM_CONTROL_L
    keyboard.press_chord([ctrl], keyboard.KEYSYM_PAGE_DOWN)
    helpers.capture(calc, wait_async=True)
    helpers.move_to_top(calc)
    keyboard.press_chord([ctrl], keyboard.KEYSYM_SPACE)
    assert helpers.capture(calc, wait_async=True) == (["Column A selected"], [])
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(calc, wait_async=True) == (["Column B selected"], [])

    keyboard.press_chord([ctrl], keyboard.KEYSYM_PAGE_UP)
    assert helpers.capture(calc, wait_async=True) == (
        ["Sheet Spring", "Crop", "A1"],
        [
            helpers.BrailleLine(1, "Sheet Spring table", "Sheet Spring table", "\x00" * 18),
            helpers.BrailleLine(1, "Crop A1", "Crop A1", "\x00" * 7),
        ],
    )
    keyboard.press_chord([ctrl], keyboard.KEYSYM_SPACE)
    assert helpers.capture(calc, wait_async=True) == (["Column A selected"], [])


def _set_headers(calc: NativeAppSession) -> None:
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")
    helpers.check_dynamic_header_command(
        calc, keyboard.KEYSYM_C, "Dynamic row header set for column A"
    )
    _move(calc, keyboard.KEYSYM_UP)
    helpers.check_dynamic_header_command(
        calc, keyboard.KEYSYM_R, "Dynamic column header set for row 1"
    )


@pytest.mark.parametrize("clear_column_first", [True, False], ids=["clear-column", "clear-row"])
def test_clear_dynamic_headers(calc: NativeAppSession, clear_column_first: bool) -> None:
    """Reads the remaining header after clearing one, then just the value and address."""

    _start(calc)
    _set_headers(calc)
    column = (keyboard.KEYSYM_R, "Dynamic column header cleared.")
    row = (keyboard.KEYSYM_C, "Dynamic row header cleared.")
    first, second = (column, row) if clear_column_first else (row, column)
    helpers.check_dynamic_header_command(calc, *first, clear=True)
    right, down = keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_DOWN
    approach, enter = (right, down) if clear_column_first else (down, right)
    header = "Beans row header" if clear_column_first else "April column header"
    _move(calc, approach)
    spoken, line = _move(calc, enter)
    assert (spoken, line.strip()) == ([header, "12", "B2"], f"{header} 12 B2")
    helpers.check_dynamic_header_command(calc, *second, clear=True)
    _move(calc, keyboard.KEYSYM_LEFT)
    assert _move(calc, right) == (["12", "B2"], "12 B2")


@pytest.mark.parametrize("announce_headers", [True, False], ids=["speak-headers", "cell-only"])
def test_dynamic_header_text(calc: NativeAppSession, announce_headers: bool) -> None:
    """Displays both headers and speaks the changed header when enabled."""

    _start(calc)
    _set_headers(calc)
    calc.orca.set("SpeechPresenter", "AnnounceCellHeaders", announce_headers)
    for approach, enter, header in (
        (keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_DOWN, "Beans row header"),
        (keyboard.KEYSYM_LEFT, keyboard.KEYSYM_RIGHT, "April column header"),
    ):
        _move(calc, approach)
        spoken, line = _move(calc, enter)
        assert spoken == ([header, "12", "B2"] if announce_headers else ["12", "B2"])
        assert line.strip() == "Beans row header April column header 12 B2"


def test_headers_on_another_sheet(calc: NativeAppSession) -> None:
    """Reads the values and addresses on the sheet with no dynamic headers."""

    _start(calc)
    _set_headers(calc)
    _move(calc, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_CONTROL_L)
    assert _move(calc, keyboard.KEYSYM_RIGHT) == (["September", "B1"], "September B1")
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["42", "B2"], "42 B2")


@pytest.mark.xfail(
    reason="Dynamic headers are lost when returning to a Calc sheet.",
    raises=AssertionError,
    strict=True,
)
@pytest.mark.parametrize("output", ["speech", "braille"])
def test_dynamic_headers_after_switching_sheets(calc: NativeAppSession, output: str) -> None:
    """Reads the configured headers after returning to their sheet."""

    _start(calc)
    _set_headers(calc)
    _move(calc, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_CONTROL_L)
    _move(calc, keyboard.KEYSYM_PAGE_UP, keyboard.KEYSYM_CONTROL_L)
    _move(calc, keyboard.KEYSYM_DOWN)
    column, column_line = _move(calc, keyboard.KEYSYM_RIGHT)
    row, row_line = _move(calc, keyboard.KEYSYM_DOWN)
    if output == "braille":
        assert (column_line.strip(), row_line.strip()) == (
            "Beans row header April column header 12 B2",
            "Peas row header April column header 24 B3",
        )
    else:
        assert (column, row) == (
            ["April column header", "12", "B2"],
            ["Peas row header", "24", "B3"],
        )


@pytest.mark.parametrize("full_row", [False, True], ids=["cell", "row"])
@pytest.mark.parametrize("coordinates", [False, True], ids=["no-location", "location"])
@pytest.mark.parametrize("spans", [False, True], ids=["no-span", "span"])
def test_tab_and_arrow_between_cells(
    calc: NativeAppSession, full_row: bool, coordinates: bool, spans: bool
) -> None:
    """Tabs between cells, arrows between rows, and reads across a row in browse mode."""

    _start(calc)
    calc.orca.set("SpeechPresenter", "SpeakRowInSpreadsheet", full_row)
    calc.orca.set("SpeechPresenter", "AnnounceCellCoordinates", coordinates)
    calc.orca.set("SpeechPresenter", "AnnounceCellSpan", spans)
    for addresses in (False, True):
        calc.orca.set("SpeechPresenter", "AnnounceSpreadsheetCellCoordinates", addresses)
        for key, modifiers, cell, address in (
            (keyboard.KEYSYM_TAB, (), "April", "B1"),
            (keyboard.KEYSYM_TAB, (keyboard.KEYSYM_SHIFT_L,), "Crop", "A1"),
        ):
            assert _move(calc, key, *modifiers) == (
                [cell, address] if addresses else [cell],
                f"{cell} {address}",
            )
        for key, row, values in (
            (keyboard.KEYSYM_DOWN, 2, ["Beans", "12", "18"]),
            (keyboard.KEYSYM_UP, 1, ["Crop", "April", "May"]),
        ):
            first, second, third = values
            if full_row:
                speech = (
                    [first, f"A{row}", second, f"B{row}", third, f"C{row} blank", f"D{row}"]
                    if addresses
                    else [*values, "blank"]
                )
                line = f"{first} A{row} {second} B{row} {third} C{row}  D{row}"
            else:
                speech = [first, f"A{row}"] if addresses else [first]
                line = f"{first} A{row}"
            assert _move(calc, key) == (speech, line)

    calc.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(calc)[0] == ["Browse mode"]
    for addresses in (False, True):
        calc.orca.set("SpeechPresenter", "AnnounceSpreadsheetCellCoordinates", addresses)
        for key, value in (
            (keyboard.KEYSYM_DOWN, "April"),
            (keyboard.KEYSYM_DOWN, "May"),
            (keyboard.KEYSYM_UP, "April"),
            (keyboard.KEYSYM_UP, "Crop"),
        ):
            assert _move(calc, key) == ([value], f"{value} $l")


def test_reopen_context_menu(calc: NativeAppSession) -> None:
    """Announces the context menu each time it opens and the cell after Escape."""

    _start(calc)
    spoken, brailled = helpers.check_context_menu_reopening(calc, ["menu"], "menu")
    assert spoken == [
        "harvest.fods \u2014 LibreOffice Calc",
        "Focus mode",
        "Sheet Spring",
        "Crop",
        "A1",
    ]
    text = "Crop A1"
    assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))


def test_edit_cell(calc: NativeAppSession) -> None:
    """Reads characters while editing a cell and the cell again when editing is canceled."""

    _start(calc)
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")
    keyboard.tap_key(keyboard.KEYSYM_F2)
    helpers.capture(calc, wait_async=True)
    for key, letter, cursor in (
        (keyboard.KEYSYM_LEFT, "s", 5),
        (keyboard.KEYSYM_LEFT, "n", 4),
        (keyboard.KEYSYM_HOME, "B", 1),
        (keyboard.KEYSYM_RIGHT, "e", 2),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(calc, wait_async=True)
        assert spoken == [letter]
        assert (brailled[-1].full, brailled[-1].cursor_cell) == ("Beans $l", cursor)

    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    assert spoken == ["B"]
    assert brailled[-1].full == "eans $l"
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    assert spoken == ["Beans", "A2"]
    assert brailled[-1].full == "Beans A2"
    assert _move(calc, keyboard.KEYSYM_UP) == (["Crop", "A1"], "Crop A1")
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")


def test_return_from_dialog(calc: NativeAppSession) -> None:
    """Reads the cell after closing a dialog."""

    _start(calc)
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_1)
    helpers.focus_window("Format Cells")
    helpers.capture(calc, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    title = "harvest.fods — LibreOffice Calc"
    assert spoken == [title, "Focus mode", "Sheet Spring", "Beans", "A2"]
    assert brailled[-1].full == "Beans A2"


def test_table_in_dialog(calc: NativeAppSession) -> None:
    """Tests moving in a table in a dialog."""

    _start(calc)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_1)
    helpers.focus_window("Format Cells")
    helpers.capture(calc, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(calc, wait_async=True)
    down = _move(calc, keyboard.KEYSYM_DOWN)
    where_am_i = _move(calc, keyboard.KEYSYM_KP_ENTER)
    up = _move(calc, keyboard.KEYSYM_UP)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.capture(calc, wait_async=True)
    assert down == (["Percent"], "Percent")
    assert where_am_i == (["Percent", "column 1 of 1 row 4 of 11"], "Percent")
    assert up == (["Number"], "Number")


def test_autofilter_search_field(calc: NativeAppSession) -> None:
    """Tests the search field in the AutoFilter window."""

    _start(calc)
    helpers.focus_window("harvest.fods")
    autofilter_modifiers = [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L]
    keyboard.press_chord(autofilter_modifiers, keyboard.KEYSYM_L)
    try:
        helpers.capture(calc, wait_async=True)
        assert _move(calc, keyboard.KEYSYM_DOWN, keyboard.KEYSYM_ALT_L) == (
            ["text", "Search items..."],
            "Search items...  $l",
        )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(calc, wait_async=True)
        keyboard.press_chord(autofilter_modifiers, keyboard.KEYSYM_L)
        helpers.capture(calc, wait_async=True)


def test_pan_in_cell(calc: NativeAppSession) -> None:
    """Pans left and right in a cell without moving to another one."""

    _start(calc)
    calc.orca.set("BraillePresenter", "MonitorCellCount", 5)
    calc.orca.set("BraillePresenter", "MonitorIsEnabled", True)
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")
    with helpers.bound_pan_keys(calc) as (left, right):
        for key, visible in ((right, [" A2"]), (right, []), (left, ["Beans"]), (left, [])):
            calc.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(calc, wait_async=True)
            assert spoken == []
            assert [line.visible for line in brailled] == visible
    assert _move(calc, keyboard.KEYSYM_RIGHT) == (["12", "B2"], "12 B2")


def test_autofilter_values(calc: NativeAppSession) -> None:
    """Tests the check boxes for the values in the AutoFilter window."""

    _start(calc)
    helpers.focus_window("harvest.fods")
    autofilter_modifiers = [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L]
    keyboard.press_chord(autofilter_modifiers, keyboard.KEYSYM_L)
    try:
        helpers.capture(calc, wait_async=True)
        keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_DOWN)
        helpers.capture(calc, wait_async=True)
        for _ in range(4):
            helpers.tab_and_swallow_presentation(calc)
        for key, spoken, line in (
            (
                keyboard.KEYSYM_TAB,
                ["table with 2 rows 1 column", "check box checked", "Beans"],
                "<x> check box Beans",
            ),
            (keyboard.KEYSYM_DOWN, ["check box checked", "Peas"], "<x> check box Peas"),
            (keyboard.KEYSYM_SPACE, ["not checked"], "< > check box Peas"),
            (keyboard.KEYSYM_SPACE, ["checked"], "<x> check box Peas"),
            (keyboard.KEYSYM_UP, ["check box checked", "Beans"], "<x> check box Beans"),
        ):
            assert _move(calc, key) == (spoken, line)
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(calc, wait_async=True)
        keyboard.press_chord(autofilter_modifiers, keyboard.KEYSYM_L)
        helpers.capture(calc, wait_async=True)


@pytest.mark.parametrize(
    "key, value, cell, back",
    [
        (keyboard.KEYSYM_RETURN, "Peas", "A3", keyboard.KEYSYM_UP),
        (keyboard.KEYSYM_TAB, "12", "B2", keyboard.KEYSYM_LEFT),
        (keyboard.KEYSYM_UP, "Crop", "A1", keyboard.KEYSYM_DOWN),
    ],
    ids=["return", "tab", "up"],
)
def test_move_after_typing_in_cell(
    calc: NativeAppSession, key: int, value: str, cell: str, back: int
) -> None:
    """Tests moving to another cell after typing in one."""

    _start(calc)
    assert _move(calc, keyboard.KEYSYM_DOWN) == (["Beans", "A2"], "Beans A2")
    keyboard.type_text("Corn")
    try:
        helpers.capture(calc, wait_async=True)
        assert _move(calc, key) == ([value, cell], f"{value} {cell}")
        assert _move(calc, back) == (["Corn", "A2"], "Corn A2")
    finally:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
        helpers.capture(calc, wait_async=True)


def test_hold_arrow_key(calc: NativeAppSession) -> None:
    """Tests holding down an arrow key."""

    _start(calc)
    spoken, _brailled = _move(calc, keyboard.KEYSYM_PAGE_DOWN)
    assert int(spoken[-1].removeprefix("A")) > 5
    keyboard.press_key(keyboard.KEYSYM_UP)
    try:
        assert calc.reader.wait_for_speech("Crop", timeout=10, consume=False).text == "Crop"
        assert calc.reader.wait_for_braille("Crop", timeout=10).full == "Crop A1"
    finally:
        keyboard.release_key(keyboard.KEYSYM_UP)
    helpers.capture(calc, wait_async=True)
    assert _move(calc, keyboard.KEYSYM_KP_ENTER) == (
        ["Crop", "A1", "column 1 of 16384 row 1 of 1048576"],
        "Crop A1",
    )


def test_toggle_speaking_row(calc: NativeAppSession) -> None:
    """Tests switching between speaking the row and speaking the cell."""

    _start(calc)
    row = ["Beans", "A2", "12", "B2", "18", "C2 blank", "D2"]
    for message, speech, braille in (
        ("Speak row", row, "Beans A2 12 B2 18 C2  D2"),
        ("Speak cell", ["Peas", "A3"], "Peas A3"),
    ):
        calc.orca.press_orca_key(keyboard.KEYSYM_F11)
        spoken, brailled = helpers.capture(calc)
        assert spoken == [message]
        assert brailled[-1].full == message
        assert _move(calc, keyboard.KEYSYM_DOWN) == (speech, braille)


def test_present_formula(calc: NativeAppSession) -> None:
    """Tests presenting the formula of a cell."""

    _start(calc)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(calc, wait_async=True)
    ((key, modifiers),) = calc.orca.available_keybindings(1)
    with calc.orca.bound_command("present_cell_formula", key, modifiers):
        calc.orca.press_bound_key(key)
        spoken, brailled = helpers.capture(calc)
        assert spoken == ["empty"]
        assert brailled[-1].full == "empty"

        keyboard.type_text("=b2-b3")
        try:
            assert _move(calc, keyboard.KEYSYM_RETURN) == (["blank", "A5"], " A5")
            assert _move(calc, keyboard.KEYSYM_UP) == (["-12", "has formula A4"], "-12 A4")
            calc.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(calc)
            assert spoken == ["B2-B3"]
            assert brailled[-1].full == "B2-B3"
        finally:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
            helpers.capture(calc, wait_async=True)
