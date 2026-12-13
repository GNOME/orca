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

"""Tests navigation and presentation in a Writer table with merged cells."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["plots.fodt"], indirect=True),
]


def _toggle_read_only(writer: NativeAppSession) -> None:
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], ord("m"))
    helpers.capture(writer, wait_async=True)


def _enter_table(writer: NativeAppSession, *, read_only: bool = False) -> tuple[list[str], str]:
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    if read_only:
        _toggle_read_only(writer)
    helpers.move_to_top(writer)
    if not read_only:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        helpers.capture(writer)
    keyboard.tap_key(ord("t"))
    spoken, lines = helpers.capture(writer, wait_async=True)
    return spoken, lines[-1].full


@pytest.mark.parametrize("full_row", [True, False], ids=["row", "cell"])
def test_first_row(writer: NativeAppSession, full_row: bool) -> None:
    """Reads the first cell or the full row containing a merged cell."""

    writer.orca.set("SpeechPresenter", "SpeakRowInDocumentTable", full_row)
    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", False)
    spoken, line = _enter_table(writer)
    cells = ["Plot", "Spring", "Total"] if full_row else ["Plot"]
    assert spoken == ["t", "Plots-1", "table with 4 rows 4 columns", *cells]
    assert line == " ".join(f"{cell} $l" for cell in cells)


@pytest.mark.parametrize("full_row", [False, True], ids=["cell", "row"])
@pytest.mark.parametrize("coordinates", [False, True], ids=["no-location", "location"])
@pytest.mark.parametrize("spans", [False, True], ids=["no-span", "span"])
def test_move_across_merged_cells(
    writer: NativeAppSession, full_row: bool, coordinates: bool, spans: bool
) -> None:
    """Crosses merged cells in both directions and presents the requested coordinates or span."""

    writer.orca.set("SpeechPresenter", "SpeakRowInDocumentTable", full_row)
    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", coordinates)
    writer.orca.set("SpeechPresenter", "AnnounceCellSpan", spans)
    _enter_table(writer)
    for key, text, line, row, column, span in (
        (keyboard.KEYSYM_RIGHT, "Spring", "Spring $l", 1, 2, "Cell spans 2 columns"),
        (keyboard.KEYSYM_RIGHT, "Total", "Total $l", 1, 4, ""),
        (keyboard.KEYSYM_LEFT, "Spring", "Spring $l", 1, 2, "Cell spans 2 columns"),
        (keyboard.KEYSYM_LEFT, "Plot", "Plot $l", 1, 1, ""),
        (keyboard.KEYSYM_DOWN, "Dates", "Dates $l", 2, 1, "Cell spans 2 rows"),
        (keyboard.KEYSYM_DOWN, "Peas and beans", "Peas $land beans $l", 4, 1, ""),
        (keyboard.KEYSYM_UP, "Dates", "Dates $l", 2, 1, "Cell spans 2 rows"),
    ):
        messages = [f"Row {row}, column {column}."] if coordinates else []
        if spans and span:
            messages.append(span)
        helpers.check_table_navigation(writer, key, [text, *messages], [line])


@pytest.mark.parametrize("read_only", [False, True], ids=["editable", "read-only"])
@pytest.mark.parametrize("announce_headers", [False, True], ids=["cell-only", "speak-headers"])
def test_two_paragraph_header(
    writer: NativeAppSession, read_only: bool, announce_headers: bool
) -> None:
    """Reads both paragraphs of a row header and keeps them on the braille display."""

    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", False)
    _enter_table(writer, read_only=read_only)
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_C, "Dynamic row header set for column A"
    )
    modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L]
    for key in (keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_DOWN, keyboard.KEYSYM_DOWN):
        keyboard.press_chord(modifiers, key)
        helpers.capture(writer, wait_async=True)
    line = "Peas and beans row header March" + ("" if read_only else " $l")
    writer.orca.set("SpeechPresenter", "AnnounceCellHeaders", announce_headers)
    speech = ["Peas and beans row header March"] if announce_headers else ["March"]
    try:
        helpers.check_table_navigation(writer, keyboard.KEYSYM_DOWN, speech, [line])
    finally:
        writer.orca.call("TableNavigator", "ClearDynamicRowHeadersColumn", False)


def test_two_paragraph_column_header(writer: NativeAppSession) -> None:
    """Reads both paragraphs of a column header when moving right in a read-only table."""

    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", False)
    _enter_table(writer, read_only=True)
    modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L]
    keyboard.press_chord(modifiers, keyboard.KEYSYM_DOWN)
    helpers.capture(writer, wait_async=True)
    helpers.check_dynamic_header_command(
        writer, keyboard.KEYSYM_R, "Dynamic column header set for row 2"
    )
    keyboard.press_chord(modifiers, keyboard.KEYSYM_DOWN)
    helpers.capture(writer, wait_async=True)
    header_and_cell = "Early season column header March"
    try:
        helpers.check_table_navigation(
            writer, keyboard.KEYSYM_RIGHT, [header_and_cell], [header_and_cell]
        )
    finally:
        writer.orca.call("TableNavigator", "ClearDynamicColumnHeadersRow", False)


@pytest.mark.parametrize("full_row", [False, True], ids=["cell", "row"])
@pytest.mark.parametrize("coordinates", [False, True], ids=["no-location", "location"])
@pytest.mark.parametrize("spans", [False, True], ids=["no-span", "span"])
def test_tab_and_arrow_through_merged_cells(
    writer: NativeAppSession, full_row: bool, coordinates: bool, spans: bool
) -> None:
    """Reads merged cells with Tab and arrows in focus mode and by paragraph in browse mode."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("SpeechPresenter", "SpeakRowInDocumentTable", full_row)
    writer.orca.set("SpeechPresenter", "AnnounceCellCoordinates", coordinates)
    writer.orca.set("SpeechPresenter", "AnnounceCellSpan", spans)
    helpers.move_to_top(writer)
    shift = [keyboard.KEYSYM_SHIFT_L]
    for key, modifiers, location, cell in (
        (keyboard.KEYSYM_DOWN, [], ["row 1", "column 1"], "Plot"),
        (keyboard.KEYSYM_TAB, [], ["column 2"], "Spring"),
        (keyboard.KEYSYM_TAB, [], ["column 4"], "Total"),
        (keyboard.KEYSYM_TAB, [], ["row 2", "column 1"], "Dates"),
        (keyboard.KEYSYM_TAB, shift, ["row 1", "column 4"], "Total"),
        (keyboard.KEYSYM_TAB, shift, ["column 2"], "Spring"),
        (keyboard.KEYSYM_TAB, shift, ["column 1"], "Plot"),
        (keyboard.KEYSYM_DOWN, [], ["row 2"], "Dates"),
        (keyboard.KEYSYM_DOWN, [], ["row 4"], "Peas"),
        (keyboard.KEYSYM_UP, [], ["row 2"], "Dates"),
    ):
        keyboard.press_chord(modifiers, key)
        spoken, lines = helpers.capture(writer, wait_async=True)
        prefix = (
            ["Plots-1", "table with 4 rows 4 columns"]
            if cell == "Plot" and key == keyboard.KEYSYM_DOWN
            else []
        )
        assert spoken == [*prefix, *(location if coordinates else []), cell]
        assert lines[-1].full == f"{cell} $l"

    writer.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(writer)[0] == ["Browse mode"]
    helpers.move_to_top(writer)
    cells = ("Plot", "Spring", "Total", "Dates", "Early", "season")
    for key, paragraphs in (
        (keyboard.KEYSYM_DOWN, cells),
        (keyboard.KEYSYM_UP, (*reversed(cells[:-1]), "Planting schedule.")),
    ):
        for paragraph in paragraphs:
            keyboard.tap_key(key)
            spoken, lines = helpers.capture(writer, wait_async=True)
            assert spoken == [paragraph]
            assert lines[-1].full == f"{paragraph} $l"
