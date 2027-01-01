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

"""Tests navigation in tables with declared row and column counts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_first_and_last_cell(web_table_declared_size: BrowserSession) -> None:
    """Tests jumping to the first and last cell of a table."""

    session = web_table_declared_size
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L]

    keyboard.tap_key(keyboard.KEYSYM_T)
    helpers.capture(session)

    keyboard.press_chord(modifiers, keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["Office column header Boston", "Row 100, column 10."],
        [helpers.BrailleLine(1, "Boston", "Boston", "\x00" * 6)],
    )

    keyboard.press_chord(modifiers, keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["Name", "column header", "Row 1, column 1."],
        [helpers.BrailleLine(1, "Name", "Name", "\x00" * 4)],
    )


@pytest.mark.native_app
def test_end_of_row_and_column(web_table_declared_size: BrowserSession) -> None:
    """Tests jumping to the last available cell in a row and a column."""

    session = web_table_declared_size
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    modifiers = [keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L]

    keyboard.tap_key(keyboard.KEYSYM_T)
    helpers.capture(session)

    session.orca.press_orca_key(keyboard.KEYSYM_RIGHT, extra_modifiers=modifiers)
    assert helpers.capture(session) == (
        ["Office", "column header", "Row 1, column 10."],
        [helpers.BrailleLine(1, "Office", "Office", "\x00" * 6)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_DOWN, extra_modifiers=modifiers)
    assert helpers.capture(session) == (
        ["Boston", "Row 100, column 10."],
        [helpers.BrailleLine(1, "Boston", "Boston", "\x00" * 6)],
    )


@pytest.mark.native_app
def test_row_position(web_table_declared_size: BrowserSession) -> None:
    """Tab to a row and hear its position in the full table."""

    session = web_table_declared_size
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["table with 100 rows 10 columns", "Ada", "50 of 100"],
        [helpers.BrailleLine(1, "Ada table row", "Ada table row", "\x00" * 13)],
    )


@pytest.mark.native_app
def test_unknown_row_count(web_table_declared_size: BrowserSession) -> None:
    """Presents the table size and sorted column when the page does not know the row count."""

    session = web_table_declared_size
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_T)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_T)
    size = helpers.expected_for_browser(
        session, "table with 2 rows 2 columns", firefox="table with 2 columns, row count unknown"
    )
    assert helpers.capture(session) == (
        ["t", "leaving table.", size, "column header sorted", "Priority", "button"],
        [helpers.BrailleLine(1, "Priority button", "Priority button", "\x00" * 15)],
    )


@pytest.mark.native_app
def test_message_list(web_table_declared_size: BrowserSession) -> None:
    """Tab to a list of messages and hear the number of rows."""

    session = web_table_declared_size
    helpers.reset_web_state(session)
    for _ in range(2):
        helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        [
            "leaving table.",
            "table with 16 rows",
            "Inbox",
            "List with 2 items",
            "Project update",
            "Focus mode",
        ],
        [
            helpers.BrailleLine(1, "Project update", "Project update", "\x00" * 14),
            helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10),
        ],
    )
