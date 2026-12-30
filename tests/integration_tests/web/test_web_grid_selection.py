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
"""Tests grid selection and presentation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
@pytest.mark.parametrize("selected", [False, True], ids=["unselected-row", "selected-row"])
@pytest.mark.parametrize("read_row", [False, True], ids=["read-cell", "read-row"])
def test_tab_into_grid_row(
    web_grid_selection: BrowserSession, selected: bool, read_row: bool
) -> None:
    """Reads a selected row on Tab entry only when row reading is enabled."""

    session = web_grid_selection
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakRowInDocumentTable", read_row)
    for _ in range(2 if selected else 1):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    table = "Selected row" if selected else "Unselected row"
    cell = "Task column header Read report"
    content = ["Read report Complete"] if selected and read_row else [cell, "row 2 column 1"]
    assert spoken == ["leaving table.", table, "table with 2 rows 2 columns", *content]
    assert brailled[-1] == helpers.BrailleLine(
        1, f" {cell}", "Read report", "\x00" * (len(cell) + 1)
    )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_tab_into_named_row(web_grid_selection: BrowserSession) -> None:
    """Tab presents the selected row's name when row reading is enabled."""

    session = web_grid_selection
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakRowInDocumentTable", True)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    text = " Task column header Read report"
    assert helpers.capture(session) == (
        ["leaving table.", "Named row", "table with 2 rows 2 columns", "Report ready"],
        [helpers.BrailleLine(1, text, "Read report", "\x00" * len(text))],
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "table_navigation",
    [False, pytest.param(True, marks=helpers.xfail_firefox_caret_tab())],
    ids=["application", "orca-table"],
)
def test_select_and_unselect_grid_cells(
    web_grid_selection: BrowserSession, table_navigation: bool
) -> None:
    """Tests selecting cells independently and unselecting them after moving focus."""

    session = web_grid_selection
    helpers.reset_web_state(session)
    modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L] if table_navigation else []
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "Activities",
        "table with 3 rows 2 columns",
        "Morning column header Reading",
        "not selected",
        "Focus mode",
    ]
    assert brailled[-1] == helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10)

    # Writing starts selected; moving focus around the grid must preserve selection.
    for key, text, header, row, column, selected in (
        (keyboard.KEYSYM_RIGHT, "Writing", "Afternoon", 2, 2, True),
        (keyboard.KEYSYM_DOWN, "Art", "Afternoon", 3, 2, False),
        (keyboard.KEYSYM_LEFT, "Music", "Morning", 3, 1, False),
        (keyboard.KEYSYM_UP, "Reading", "Morning", 2, 1, False),
    ):
        keyboard.press_chord(modifiers, key)
        spoken, brailled = helpers.capture(session)
        horizontal = key in (keyboard.KEYSYM_LEFT, keyboard.KEYSYM_RIGHT)
        expected = [f"{header} column header {text}" if horizontal else text]
        if not selected:
            expected.append("not selected")
        if table_navigation:
            coordinates = f"Row {row}, column {column}."
        else:
            coordinates = f"column {column}" if horizontal else f"row {row}"
        expected.append(coordinates)
        full = f" {header} column header {text}"
        assert " ".join(spoken) == " ".join(expected)
        assert brailled[-1] == helpers.BrailleLine(1, full, text, "\x00" * len(full))

    for arrow, text, header, column, announcement in (
        (None, "Reading", "Morning", 1, "selected"),
        (keyboard.KEYSYM_RIGHT, "Writing", "Afternoon", 2, "unselected"),
        (keyboard.KEYSYM_LEFT, "Reading", "Morning", 1, "unselected"),
        (keyboard.KEYSYM_RIGHT, "Writing", "Afternoon", 2, "selected"),
    ):
        if arrow is not None:
            keyboard.press_chord(modifiers, arrow)
            spoken, brailled = helpers.capture(session)
            coordinates = f"Row 2, column {column}." if table_navigation else f"column {column}"
            full = f" {header} column header {text}"
            state = "not selected " if announcement == "selected" else ""
            assert " ".join(spoken) == f"{header} column header {text} {state}{coordinates}"
            assert brailled[-1] == helpers.BrailleLine(1, full, text, "\x00" * len(full))
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session)
        assert spoken == [announcement]
        assert brailled[-1] == helpers.BrailleLine(
            0, announcement, announcement, "\x00" * len(announcement)
        )

    keyboard.press_chord(modifiers, keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    coordinates = "Row 2, column 1." if table_navigation else "column 1"
    assert " ".join(spoken) == f"Morning column header Reading not selected {coordinates}"
    assert brailled[-1] == helpers.BrailleLine(
        1, " Morning column header Reading", "Reading", "\x00" * 30
    )
