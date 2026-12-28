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

"""Tests reorder announcements for a sortable ARIA table."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


# Gecko's PlatformEvent does not forward EVENT_OBJECT_ATTRIBUTE_CHANGED:
# https://searchfox.org/firefox-main/source/accessible/atk/AccessibleWrap.cpp
# aria-sort attribute mapping: https://www.w3.org/TR/core-aam-1.2/#aria-sort-ascending
@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Firefox does not emit AT-SPI row-reordered or sort-attribute notifications",
    raises=AssertionError,
    strict=True,
)
def test_row_reorder_announced(web_sortable_table: BrowserSession) -> None:
    """Tests that activating the sort button announces the row reorder and sort order."""

    session = web_sortable_table
    helpers.move_to_top(session)

    # T lands focus on the in-table "Name" header button, so the reorder events
    # the sort fires have the focused table as their source.
    keyboard.tap_key(keyboard.KEYSYM_T)
    assert helpers.capture(session) == (
        ["t", "table with 4 rows 2 columns", "column header", "Name", "button"],
        [helpers.BrailleLine(1, "Name button", "Name button", "\x00" * 11)],
    )

    # Each Return re-sorts the rows: none -> ascending -> descending -> ascending.
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["Rows reordered", "Name. sorted ascending"],
        [
            helpers.BrailleLine(0, "Rows reordered", "Rows reordered", "\x00" * 14),
            helpers.BrailleLine(0, "Name. sorted ascending", "Name. sorted ascending", "\x00" * 22),
        ],
    )

    # Sorts after the first carry a leading "Name button" focus-repaint braille line.
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["Rows reordered", "Name. sorted descending"],
        [
            helpers.BrailleLine(1, "Name button", "Name button", "\x00" * 11),
            helpers.BrailleLine(0, "Rows reordered", "Rows reordered", "\x00" * 14),
            helpers.BrailleLine(
                0, "Name. sorted descending", "Name. sorted descending", "\x00" * 23
            ),
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["Rows reordered", "Name. sorted ascending"],
        [
            helpers.BrailleLine(1, "Name button", "Name button", "\x00" * 11),
            helpers.BrailleLine(0, "Rows reordered", "Rows reordered", "\x00" * 14),
            helpers.BrailleLine(0, "Name. sorted ascending", "Name. sorted ascending", "\x00" * 22),
        ],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Firefox does not emit AT-SPI column-reordered or sort-attribute notifications",
    raises=AssertionError,
    strict=True,
)
def test_column_reorder_announced(web_sortable_table: BrowserSession) -> None:
    """Tests that toggling a row header's sort order announces the column reorder."""

    session = web_sortable_table
    helpers.move_to_top(session)

    # Chromium emits object:column-reordered when a row header's aria-sort changes,
    # so T twice reaches the second table's "Region" row-header button. The Name
    # header reports "sorted ascending" because test_row_reorder_announced ran first.
    keyboard.tap_key(keyboard.KEYSYM_T)
    assert helpers.capture(session) == (
        ["t", "table with 4 rows 2 columns", "column header sorted ascending", "Name", "button"],
        [helpers.BrailleLine(1, "Name button", "Name button", "\x00" * 11)],
    )

    keyboard.tap_key(keyboard.KEYSYM_T)
    assert helpers.capture(session) == (
        [
            "t",
            "leaving table.",
            "table with 2 rows 3 columns",
            "row header",
            "Region",
            "button",
        ],
        [helpers.BrailleLine(1, "Region button", "Region button", "\x00" * 13)],
    )

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["Columns reordered", "Region. sorted ascending"],
        [
            helpers.BrailleLine(0, "Columns reordered", "Columns reordered", "\x00" * 17),
            helpers.BrailleLine(
                0, "Region. sorted ascending", "Region. sorted ascending", "\x00" * 24
            ),
        ],
    )

    # Sorts after the first carry a leading "Region button" focus-repaint braille line.
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["Columns reordered", "Region. sorted descending"],
        [
            helpers.BrailleLine(1, "Region button", "Region button", "\x00" * 13),
            helpers.BrailleLine(0, "Columns reordered", "Columns reordered", "\x00" * 17),
            helpers.BrailleLine(
                0, "Region. sorted descending", "Region. sorted descending", "\x00" * 25
            ),
        ],
    )


@pytest.mark.native_app
def test_sort_tables_from_outside(web_sortable_table: BrowserSession) -> None:
    """Tests that sorting a table is not presented when focus is outside of it."""

    session = web_sortable_table
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    for name in ("Sort regions", "Sort names"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_B)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["B", name, "button"]
        assert brailled[-1].full == f"{name} button"
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == []
        assert {line.full for line in brailled} <= {f"{name} button"}


@pytest.mark.native_app
@pytest.mark.parametrize("only_displayed", [False, True], ids=["all", "only-displayed-text"])
def test_line_navigation_to_sorted_header(
    web_sortable_table: BrowserSession, only_displayed: bool
) -> None:
    """Tests line navigation to a sorted header."""

    session = web_sortable_table
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "AnnounceCellCoordinates", False)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", only_displayed)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_T)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == (
        ["Sales", "10", "20"] if only_displayed else ["Sales", "sorted ascending", "10", "20"]
    )
    assert brailled[-1].full == "Sales sorted ascending 10 20"
