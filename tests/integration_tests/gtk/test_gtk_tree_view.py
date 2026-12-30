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

"""GtkTreeView coverage."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _reset_to_first_cell(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)


@pytest.mark.native_app
def test_table_navigation(gtk_tree_view: NativeAppSession) -> None:
    """Tests row reading and per-cell reading with column headers in a GTK table."""

    session = gtk_tree_view
    _reset_to_first_cell(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Grace", "Admiral", "Boston", "Done check box checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Grace Admiral Boston <x> check box Done",
                "Grace Admiral Boston <x> check b",
                "\x00" * 59,
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Alan", "Analyst", "Manchester", "Done check box not checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Alan Analyst Manchester < > check box Done",
                "Alan Analyst Manchester < > chec",
                "\x00" * 62,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Role column header Analyst"],
        [helpers.BrailleLine(1, " Role column header Analyst", "Analyst", "\x00" * 27)],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Office column header Manchester"],
        [helpers.BrailleLine(1, " Office column header Manchester", "Manchester", "\x00" * 32)],
    )
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["Role column header Analyst"],
        [helpers.BrailleLine(1, " Role column header Analyst", "Analyst", "\x00" * 27)],
    )


@pytest.mark.native_app
def test_hold_arrow_key(gtk_tree_view: NativeAppSession) -> None:
    """Tests holding down an arrow key in a GTK table."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    keyboard.tap_key(keyboard.KEYSYM_F6)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    spoken, _brailled = helpers.capture(session)
    assert spoken == ["Katherine", "Mathematician", "Hampton", "Done check box not checked"]
    keyboard.press_key(keyboard.KEYSYM_UP)
    try:
        assert session.reader.wait_for_speech("Ada", consume=False).text == "Ada"
        record = session.reader.wait_for_braille("Ada")
        assert record.full == " Name column header Ada Engineer London < > check box Done"
    finally:
        keyboard.release_key(keyboard.KEYSYM_UP)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        ["Name Ada", "column 1 of 4 row 1 of 4"],
        [helpers.BrailleLine(1, " Name column header Ada", "Ada", "\x00" * 23)],
    )


@pytest.mark.native_app
def test_table_selection_where_am_i_and_endpoints(gtk_tree_view: NativeAppSession) -> None:
    """Tests selection state, Where Am I, and first/last-row movement in a GTK table."""

    session = gtk_tree_view
    _reset_to_first_cell(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Grace", "Admiral", "Boston", "Done check box checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Grace Admiral Boston <x> check box Done",
                "Grace Admiral Boston <x> check b",
                "\x00" * 59,
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["Ada", "Engineer", "London", "Done check box not checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Ada Engineer London < > check box Done",
                "Ada Engineer London < > check bo",
                "\x00" * 58,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        ["Name Ada", "column 1 of 4 row 1 of 3"],
        [helpers.BrailleLine(1, " Name column header Ada", "Ada", "\x00" * 23)],
    )
    session.orca.call("WhereAmIPresenter", "WhereAmIDetailed", True)
    assert helpers.capture(session) == (
        [
            "table with 3 rows 4 columns",
            "Ada",
            "Engineer",
            "London",
            "Done check box not checked",
            "1 of 3",
            "column 1 of 4 row 1 of 3",
        ],
        [
            helpers.BrailleLine(
                1,
                " Name column header Ada Engineer London < > check box Done",
                "Ada Engineer London < > check bo",
                "\x00" * 58,
            )
        ],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        [
            "Grace",
            "Admiral",
            "Boston",
            "Done check box checked",
            "not selected",
        ],
        [
            helpers.BrailleLine(
                1,
                " Name column header Grace Admiral Boston <x> check box Done",
                "Grace Admiral Boston <x> check b",
                "\x00" * 59,
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Role column header Admiral", "not selected"],
        [helpers.BrailleLine(1, " Role column header Admiral", "Admiral", "\x00" * 27)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        [
            "Alan",
            "Analyst",
            "Manchester",
            "Done check box not checked",
            "not selected",
        ],
        [
            helpers.BrailleLine(
                1,
                " Role column header Alan Analyst Manchester < > check box Done",
                "Analyst Manchester < > check box",
                "\x00" * 62,
            )
        ],
    )
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        [
            "Grace",
            "Admiral",
            "Boston",
            "Done check box checked",
            "not selected",
        ],
        [
            helpers.BrailleLine(
                1,
                " Role column header Grace Admiral Boston <x> check box Done",
                "Admiral Boston <x> check box Don",
                "\x00" * 59,
            )
        ],
    )

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    assert helpers.capture(session) == (
        ["Name column header Grace", "not selected"],
        [helpers.BrailleLine(1, " Name column header Grace", "Grace", "\x00" * 25)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["Ada", "Engineer", "London", "Done check box not checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Ada Engineer London < > check box Done",
                "Ada Engineer London < > check bo",
                "\x00" * 58,
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["Alan", "Analyst", "Manchester", "Done check box not checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Alan Analyst Manchester < > check box Done",
                "Alan Analyst Manchester < > chec",
                "\x00" * 62,
            )
        ],
    )


@pytest.mark.native_app
def test_toggle_cell(gtk_tree_view: NativeAppSession) -> None:
    """Tests presenting a toggleable cell and toggling it with Space."""

    session = gtk_tree_view
    _reset_to_first_cell(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Grace", "Admiral", "Boston", "Done check box checked"],
        [
            helpers.BrailleLine(
                1,
                " Name column header Grace Admiral Boston <x> check box Done",
                "Grace Admiral Boston <x> check b",
                "\x00" * 59,
            )
        ],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Role column header Admiral"],
        [helpers.BrailleLine(1, " Role column header Admiral", "Admiral", "\x00" * 27)],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Office column header Boston"],
        [helpers.BrailleLine(1, " Office column header Boston", "Boston", "\x00" * 28)],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["Done check box checked"],
        [helpers.BrailleLine(1, "<x> check box Done", "<x> check box Done", "\x00" * 18)],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["not checked"],
        [helpers.BrailleLine(1, "< > check box Done", "< > check box Done", "\x00" * 18)],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == (
        ["checked"],
        [helpers.BrailleLine(1, "<x> check box Done", "<x> check box Done", "\x00" * 18)],
    )

    verbosity = session.orca.get("BraillePresenter", "VerbosityLevel")
    session.orca.set("BraillePresenter", "VerbosityLevel", "brief")
    try:
        for expected in ("< > Done", "<x> Done"):
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            _, brailled = helpers.capture(session)
            assert brailled[-1].visible == expected
    finally:
        session.orca.set("BraillePresenter", "VerbosityLevel", verbosity)


@pytest.mark.native_app
@pytest.mark.parametrize("gtk_tree_view", [("--one-column",)], indirect=True)
def test_check_box_and_text_in_same_column(gtk_tree_view: NativeAppSession) -> None:
    """Tests a check box and text in the same column."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    keyboard.tap_key(keyboard.KEYSYM_F5)
    helpers.capture(session)
    for key, spoken, text in (
        (
            keyboard.KEYSYM_DOWN,
            ["check box checked", "Grace.", "Admiral", "Boston"],
            "<x> check box Grace Admiral Boston",
        ),
        (
            keyboard.KEYSYM_DOWN,
            ["check box not checked", "Alan", "Analyst", "Manchester"],
            "< > check box Alan Analyst Manchester",
        ),
        (keyboard.KEYSYM_SPACE, ["checked"], "<x> check box Alan"),
        (keyboard.KEYSYM_SPACE, ["not checked"], "< > check box Alan"),
        (
            keyboard.KEYSYM_KP_ENTER,
            ["Name check box not checked", "Alan", "column 1 of 3 row 3 of 3"],
            "< > check box Alan",
        ),
    ):
        keyboard.tap_key(key)
        line = f" Name column header {text}"
        assert helpers.capture(session) == (
            spoken,
            [helpers.BrailleLine(1, line, text[:32], "\x00" * len(line))],
        )


@pytest.mark.native_app
def test_named_toggle_cell(gtk_tree_view: NativeAppSession) -> None:
    """Presents a named checkable cell when moving across a table row."""

    session = gtk_tree_view
    keyboard.tap_key(keyboard.KEYSYM_F5)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        spoken, brailled = helpers.capture(session)
    assert spoken == ["Done column header Reviewed check box checked"]
    assert brailled[-1].full == " Done column header <x> Reviewed check box"


@pytest.mark.native_app
def test_toggle_table_cell_read_mode(gtk_tree_view: NativeAppSession) -> None:
    """Tests that toggling table cell read mode in a table announces cell vs row."""

    session = gtk_tree_view
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
    assert helpers.capture(session) == (
        ["Speak cell"],
        [helpers.BrailleLine(0, "Speak cell", "Speak cell", "\x00" * 10)],
    )
    session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
    assert helpers.capture(session) == (
        ["Speak row"],
        [helpers.BrailleLine(0, "Speak row", "Speak row", "\x00" * 9)],
    )


@pytest.mark.native_app
def test_word_wrap_ends_table_row_window_at_word_boundary(gtk_tree_view: NativeAppSession) -> None:
    """Tests that braille word wrap ends a table row's visible window on a word boundary."""

    session = gtk_tree_view
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    session.orca.set("BraillePresenter", "WordWrapIsEnabled", True)
    try:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        # The window ends after the whole word "check" rather than cutting "box" to "b".
        assert helpers.capture(session) == (
            ["Grace", "Admiral", "Boston", "Done check box checked"],
            [
                helpers.BrailleLine(
                    1,
                    " Name column header Grace Admiral Boston <x> check box Done",
                    "Grace Admiral Boston <x> check ",
                    "\x00" * 59,
                )
            ],
        )
    finally:
        session.orca.set("BraillePresenter", "WordWrapIsEnabled", False)


@pytest.mark.native_app
def test_context_menu_go_to_last_row(gtk_tree_view: NativeAppSession) -> None:
    """Presents the row reached by choosing Go to, Last row from the context menu."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    helpers.capture(session)
    for key, text in (
        (keyboard.KEYSYM_DOWN, "Go to menu"),
        (keyboard.KEYSYM_RIGHT, "First row"),
        (keyboard.KEYSYM_DOWN, "Last row"),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == (
            [text],
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session, quiescence=0.3)
    assert spoken == [
        "table with 3 rows 4 columns",
        "Alan",
        "Analyst",
        "Manchester",
        "Done check box not checked",
    ]
    text = " Name column header Alan Analyst Manchester < > check box Done"
    assert brailled[-1] == helpers.BrailleLine(
        1, text, "Alan Analyst Manchester < > chec", "\x00" * len(text)
    )


@pytest.mark.native_app
def test_delete_row(gtk_tree_view: NativeAppSession) -> None:
    """Presents the new row count and the next row after deleting the middle row."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    assert helpers.capture(session, wait_async=True) == (
        [
            "table with 2 rows 4 columns",
            "Alan",
            "Analyst",
            "Manchester",
            "Done check box not checked",
        ],
        [
            helpers.BrailleLine(
                1,
                " Name column header Alan Analyst Manchester < > check box Done",
                "Alan Analyst Manchester < > chec",
                "\x00" * 62,
            )
        ],
    )


@pytest.mark.native_app
def test_focus_without_selection(gtk_tree_view: NativeAppSession) -> None:
    """Presents the focused location when tabbing into the tree and arrowing down."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    frame = "OrcaTreeView application frame tree table"
    london = " Locations column header London TREE LEVEL 1"
    speech = ["Locations column header London", "tree level 1 not selected"]
    row = helpers.BrailleLine(1, london, "London TREE LEVEL 1", "\x00" * len(london))
    tree = helpers.BrailleLine(1, frame, "tree table", "\x00" * len(frame))
    # The second focus event for the tree can render the first one obsolete.
    assert helpers.capture(session, wait_async=True) in (
        (speech, [row]),
        (["tree table", *speech], [tree, row]),
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    boston = " Locations column header Boston TREE LEVEL 1"
    assert helpers.capture(session, wait_async=True) == (
        ["Boston", "not selected"],
        [helpers.BrailleLine(1, boston, "Boston TREE LEVEL 1", "\x00" * len(boston))],
    )


@pytest.mark.native_app
def test_table_size_changes(gtk_tree_view: NativeAppSession) -> None:
    """Where Am I reports the new table size when rows or columns change without moving focus."""

    session = gtk_tree_view
    _reset_to_first_cell(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)

    def check_size(rows: int, columns: int) -> None:
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        assert helpers.capture(session) == (
            ["Name Grace", f"column 1 of {columns} row 2 of {rows}"],
            [helpers.BrailleLine(1, " Name column header Grace", "Grace", "\x00" * 25)],
        )

    check_size(3, 4)
    for key, rows, columns in (
        (keyboard.KEYSYM_F6, 4, 4),
        (keyboard.KEYSYM_F6, 3, 4),
        (keyboard.KEYSYM_F7, 3, 5),
        (keyboard.KEYSYM_F7, 3, 4),
    ):
        keyboard.tap_key(key)
        helpers.capture(session)
        check_size(rows, columns)
