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

# pylint: disable=too-many-arguments,too-many-locals,too-many-positional-arguments
"""Tests navigation and presentation of merged cells in Calc."""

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


_xfail_covered_cell = pytest.mark.xfail(
    reason=(
        "Calc returns a separate accessible for a covered cell "
        "(https://bugs.documentfoundation.org/show_bug.cgi?id=174857)"
    ),
    raises=AssertionError,
    strict=True,
)


@pytest.fixture(scope="module", name="calc")
def _plots_sheet(calc_for_file: NativeAppSession) -> NativeAppSession:
    """Shows the sheet with the merged cells."""

    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
        helpers.capture(calc_for_file, wait_async=True)
    return calc_for_file


def _start(calc: NativeAppSession) -> None:
    # Setting the active profile clears all runtime overrides back to their defaults.
    calc.orca.set("ProfileManager", "ActiveProfile", "default")
    if not calc.orca.get("DocumentPresenter", "InFocusMode"):
        calc.orca.call("DocumentPresenter", "TogglePresentationMode", False)
    calc.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(calc)


@pytest.mark.parametrize("full_row", [False, True], ids=["cell", "row"])
@pytest.mark.parametrize("coordinates", [False, True], ids=["no-location", "location"])
@pytest.mark.parametrize("spans", [False, True], ids=["no-span", "span"])
def test_tab_and_arrow_across_merged_cells(
    calc: NativeAppSession, full_row: bool, coordinates: bool, spans: bool
) -> None:
    """Tabs across the merged columns and arrows down and up across the merged rows."""

    _start(calc)
    calc.orca.set("SpeechPresenter", "SpeakRowInSpreadsheet", full_row)
    calc.orca.set("SpeechPresenter", "AnnounceCellCoordinates", coordinates)
    calc.orca.set("SpeechPresenter", "AnnounceCellSpan", spans)
    shift = [keyboard.KEYSYM_SHIFT_L]
    for addresses in (False, True):
        calc.orca.set("SpeechPresenter", "AnnounceSpreadsheetCellCoordinates", addresses)
        helpers.move_to_top(calc)
        for key, modifiers, text, address in (
            (keyboard.KEYSYM_TAB, [], "Spring", "B1"),
            (keyboard.KEYSYM_TAB, [], "Total", "D1"),
            (keyboard.KEYSYM_TAB, shift, "Spring", "B1"),
            (keyboard.KEYSYM_TAB, shift, "Plot", "A1"),
            (keyboard.KEYSYM_RIGHT, [], "Spring", "B1"),
            (keyboard.KEYSYM_LEFT, [], "Plot", "A1"),
        ):
            keyboard.press_chord(modifiers, key)
            spoken, lines = helpers.capture(calc, wait_async=True)
            assert spoken == ([text, address] if addresses else [text])
            assert lines[-1].full == f"{text} {address}"

        for key, row, values in (
            (keyboard.KEYSYM_DOWN, 2, ["Dates", "Early", "Late", "First", ""]),
            (keyboard.KEYSYM_DOWN, 4, ["Peas", "March", "April", "May", ""]),
            (keyboard.KEYSYM_UP, 2, ["Dates", "Early", "Late", "First", ""]),
        ):
            keyboard.tap_key(key)
            spoken, lines = helpers.capture(calc, wait_async=True)
            cells = values if full_row else values[:1]
            speech = []
            braille = []
            for column, value in zip("ABCDE", cells, strict=False):
                address = f"{column}{row}"
                speech.append(value or "blank")
                if addresses:
                    speech.append(address)
                braille.append(f"{value} {address}")
            assert " ".join(spoken) == " ".join(speech)
            assert lines[-1].full == " ".join(braille)

    calc.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(calc)[0] == ["Browse mode"]
    for addresses in (False, True):
        calc.orca.set("SpeechPresenter", "AnnounceSpreadsheetCellCoordinates", addresses)
        for key, cell in ((keyboard.KEYSYM_DOWN, "Early"), (keyboard.KEYSYM_UP, "Dates")):
            keyboard.tap_key(key)
            spoken, lines = helpers.capture(calc, wait_async=True)
            assert (spoken, lines[-1].full) == ([cell], f"{cell} $l")


@pytest.mark.parametrize("full_row", [False, True], ids=["cell", "row"])
@pytest.mark.parametrize("coordinates", [False, True], ids=["no-location", "location"])
@pytest.mark.parametrize("spans", [False, True], ids=["no-span", "span"])
def test_move_across_merged_cells(
    calc: NativeAppSession, full_row: bool, coordinates: bool, spans: bool
) -> None:
    """Moves across each span by cell and presents the requested coordinates or span."""

    _start(calc)
    calc.orca.set("SpeechPresenter", "SpeakRowInSpreadsheet", full_row)
    calc.orca.set("SpeechPresenter", "AnnounceCellCoordinates", coordinates)
    calc.orca.set("SpeechPresenter", "AnnounceCellSpan", spans)
    for addresses in (False, True):
        calc.orca.set("SpeechPresenter", "AnnounceSpreadsheetCellCoordinates", addresses)
        for key, cells in (
            (
                keyboard.KEYSYM_RIGHT,
                (("Spring", "B1", 1, 2, "Cell spans 2 columns"), ("Total", "D1", 1, 4, "")),
            ),
            (
                keyboard.KEYSYM_DOWN,
                (("Dates", "A2", 2, 1, "Cell spans 2 rows"), ("Peas", "A4", 4, 1, "")),
            ),
        ):
            helpers.move_to_top(calc)
            for text, address, row, column, span in cells:
                messages = [f"Row {row}, column {column}."] if coordinates else []
                if spans and span:
                    messages.append(span)
                helpers.check_table_navigation(
                    calc,
                    key,
                    [text, *([address] if addresses else []), *messages],
                    [f"{text} {address}"],
                )


@pytest.mark.parametrize(
    ("forward", "back", "text", "address", "location", "span"),
    [
        (
            keyboard.KEYSYM_RIGHT,
            keyboard.KEYSYM_LEFT,
            "Spring",
            "B1",
            "Row 1, column 2.",
            "Cell spans 2 columns",
        ),
        (
            keyboard.KEYSYM_DOWN,
            keyboard.KEYSYM_UP,
            "Dates",
            "A2",
            "Row 2, column 1.",
            "Cell spans 2 rows",
        ),
    ],
    ids=["left", "up"],
)
@_xfail_covered_cell
def test_return_to_merged_cell(
    calc: NativeAppSession,
    forward: int,
    back: int,
    text: str,
    address: str,
    location: str,
    span: str,
) -> None:
    """Returns to the merged cell from the right or below and reads its contents and span."""

    _start(calc)
    for _ in range(2):
        keyboard.tap_key(forward)
        helpers.capture(calc, wait_async=True)
    helpers.check_table_navigation(
        calc, back, [text, address, location, span], [f"{text} {address}"]
    )


@_xfail_covered_cell
def test_full_row_with_a_merged_cell(calc: NativeAppSession) -> None:
    """Arrows back up and reads the row containing Spring and Total."""

    _start(calc)
    calc.orca.set("SpeechPresenter", "SpeakRowInSpreadsheet", True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(calc, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    calc.reader.wait_for_speech("Plot", consume=False)
    spoken, lines = helpers.capture(calc)
    assert (" ".join(spoken), lines[-1].full) == (
        "Plot A1 Spring B1 Total D1 blank E1",
        "Plot A1 Spring B1 Total D1  E1",
    )


@_xfail_covered_cell
def test_browse_across_a_merged_cell(calc: NativeAppSession) -> None:
    """Reads Spring, Total, and Spring again with browse-mode arrows."""

    _start(calc)
    calc.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(calc)[0] == ["Browse mode"]
    for key, cell in (
        (keyboard.KEYSYM_DOWN, "Spring"),
        (keyboard.KEYSYM_DOWN, "Total"),
        (keyboard.KEYSYM_UP, "Spring"),
    ):
        keyboard.tap_key(key)
        spoken, lines = helpers.capture(calc, wait_async=True)
        assert (spoken, lines[-1].full) == ([cell], f"{cell} $l")
