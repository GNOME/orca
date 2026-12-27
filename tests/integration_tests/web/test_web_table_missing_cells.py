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

"""Tests table navigation around a missing cell."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _table_nav(key: int) -> None:
    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], key)


# https://crbug.com/40903310
_CHROMIUM_COLUMN_INDEX = pytest.mark.xfail(
    browser.selected_browser() == "chromium"
    and not version_helpers.browser_is_at_least("chromium", 162, 0, 8220, 0),
    reason="Chromium reports the wrong column index for cells beside a cell that spans rows",
    raises=AssertionError,
    strict=True,
)


@_CHROMIUM_COLUMN_INDEX
@pytest.mark.native_app
def test_navigation_around_a_missing_cell(web_missing_cells: BrowserSession) -> None:
    """Tests cell navigation across a missing cell from each side."""

    session = web_missing_cells
    helpers.move_to_top(session)

    # The body has a hole: the first body row holds only the rowspan'd "Gemini Pro" in
    # column 1, so the cells under "Type"/"Price" in that row do not exist.
    keyboard.tap_key(keyboard.KEYSYM_T)
    assert helpers.capture(session) == (
        ["t", "table with 4 rows 3 columns", "Model", "column header"],
        [helpers.BrailleLine(1, "Model", "Model", "\x00" * 5)],
    )

    _table_nav(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Type", "column header", "Row 1, column 2."],
        [helpers.BrailleLine(1, "Type", "Type", "\x00" * 4)],
    )

    # Down from the "Type" header skips the missing cell to the body cell below it.
    _table_nav(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Input", "Row 3, column 2."],
        [helpers.BrailleLine(1, "Input", "Input", "\x00" * 5)],
    )

    # Up from "Input" skips the missing cell back to the header above it.
    _table_nav(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Type", "column header", "Row 1, column 2."],
        [helpers.BrailleLine(1, "Type", "Type", "\x00" * 4)],
    )

    _table_nav(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["Model", "column header", "Row 1, column 1."],
        [helpers.BrailleLine(1, "Model", "Model", "\x00" * 5)],
    )

    _table_nav(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Gemini Pro", "Row 2, column 1.", "Cell spans 3 rows"],
        [helpers.BrailleLine(1, "Gemini Pro", "Gemini Pro", "\x00" * 10)],
    )

    # Right from "Gemini Pro" skips the missing cells in its own row to the first real cell
    # to its right, which lives in a lower row of the cell's span.
    _table_nav(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Type column header Input", "Row 3, column 2."],
        [helpers.BrailleLine(1, "Input", "Input", "\x00" * 5)],
    )


@pytest.mark.native_app
def test_aria_table_positions(web_missing_cells: BrowserSession) -> None:
    """Reads the row and column numbers supplied by the table as the user moves between cells."""

    session = web_missing_cells
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_T)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_T)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "t",
        "leaving table.",
        "Orders",
        "table with 50 rows 9 columns",
        "Item",
        "column header",
    ]
    assert brailled == [helpers.BrailleLine(1, "Item", "Item", "\x00" * 4)]

    for key, expected, text in (
        (keyboard.KEYSYM_RIGHT, ["Price", "column header", "Row 1, column 4."], "Price"),
        (keyboard.KEYSYM_LEFT, ["Item", "column header", "Row 1, column 3."], "Item"),
        (
            keyboard.KEYSYM_DOWN,
            ["Sold out", "Row 21, column 3.", "Cell spans 2 columns"],
            "Sold out",
        ),
        (keyboard.KEYSYM_DOWN, ["Tea", "Row 22, column 3."], "Tea"),
        (keyboard.KEYSYM_RIGHT, ["Price column header $3", "Row 22, column 4."], "$3"),
    ):
        _table_nav(key)
        assert helpers.capture(session) == (
            expected,
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )

    session.orca.call("TableNavigator", "MoveLeft", False)
    assert helpers.capture(session) == ([], [])
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Item Tea", "column 3 of 9 row 22 of 50"]
    assert brailled == [helpers.BrailleLine(1, "Tea", "Tea", "\x00" * 3)]


@pytest.mark.native_app
def test_skip_blank_cells(web_missing_cells: BrowserSession) -> None:
    """Tests skipping blank cells in all directions."""

    session = web_missing_cells
    helpers.reset_web_state(session)
    session.orca.set("TableNavigator", "SkipBlankCells", True)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_T)
        helpers.capture(session)

    for key, expected, full in (
        (keyboard.KEYSYM_DOWN, ["Monday", "Row 2, column 1."], "Monday"),
        (keyboard.KEYSYM_RIGHT, ["Movie", "Row 2, column 4."], "Movie"),
        (keyboard.KEYSYM_LEFT, ["Monday", "Row 2, column 1."], "Monday"),
        (keyboard.KEYSYM_DOWN, ["Friday", "Row 4, column 1."], "Friday"),
        (keyboard.KEYSYM_UP, ["Monday", "Row 2, column 1."], "Monday"),
        (keyboard.KEYSYM_DOWN, ["Friday", "Row 4, column 1."], "Friday"),
        (keyboard.KEYSYM_RIGHT, ["Lunch", "Row 4, column 3."], "Lunch"),
        (keyboard.KEYSYM_UP, ["Add", "button", "Row 3, column 3."], "Add button"),
        (keyboard.KEYSYM_UP, ["Noon", "Row 1, column 3."], "Noon"),
    ):
        _table_nav(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full
