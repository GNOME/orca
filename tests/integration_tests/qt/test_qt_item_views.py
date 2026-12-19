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

"""Tests list, table, and tree navigation and selection."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _prepare(session: NativeAppSession, view: str = "list") -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
    keyboard.tap_key(keyboard.KEYSYM_F12)
    helpers.capture(session)
    if view == "table":
        helpers.tab_and_swallow_presentation(session)
    if view == "tree":
        for _ in range(2):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
            helpers.capture(session)


def _assert_item(session: NativeAppSession, name: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == [name]
    assert brailled
    assert brailled[-1].visible == name


@pytest.mark.native_app
def test_list_navigation(qt_item_views: NativeAppSession) -> None:
    """Reads list items when arrowing and moving to the first and last items."""

    session = qt_item_views
    _prepare(session)
    for key, name in (
        (keyboard.KEYSYM_DOWN, "Olives"),
        (keyboard.KEYSYM_UP, "Cheese"),
        (keyboard.KEYSYM_END, "Onions"),
        (keyboard.KEYSYM_HOME, "Cheese"),
    ):
        keyboard.tap_key(key)
        _assert_item(session, name)


@pytest.mark.native_app
def test_list_selection(qt_item_views: NativeAppSession) -> None:
    """Announces selection and deselection of the focused item."""

    session = qt_item_views
    _prepare(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_item(session, "Olives")
    for state in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session)
        assert (spoken, brailled[-1:]) == (
            [state],
            [helpers.BrailleLine(0, state, state, "\x00" * len(state))],
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's AT-SPI adaptor lacks Selection on QListWidget",
    strict=True,
    raises=AssertionError,
)
def test_list_select_all(qt_item_views: NativeAppSession) -> None:
    """Announces that all four list items have been selected."""

    session = qt_item_views
    _prepare(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    assert helpers.capture(session) == (
        ["all items selected"],
        [helpers.BrailleLine(0, "all items selected", "all items selected", "\x00" * 18)],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's AT-SPI adaptor lacks Selection on QListWidget",
    strict=True,
    raises=AssertionError,
)
def test_present_selected_list_items(qt_item_views: NativeAppSession) -> None:
    """Reports the names of selected list items in their displayed order."""

    session = qt_item_views
    _prepare(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    session.orca.press_orca_key(keyboard.KEYSYM_UP, extra_modifiers=[keyboard.KEYSYM_SHIFT_L])
    spoken, _ = helpers.capture(session)
    assert spoken == ["2 of 4 items selected", "Cheese,Olives"]


@pytest.mark.native_app
def test_table_rows(qt_item_views: NativeAppSession) -> None:
    """Reads all visible columns when moving between table rows."""

    session = qt_item_views
    _prepare(session, "table")
    grace = ["Grace", "Admiral", "Boston", "check box checked"]
    grace_line = " 2 row header Name column header Grace Admiral Boston <x> check box"
    alan = ["Alan", "Analyst", "Manchester"]
    alan_line = "Alan Analyst Manchester "
    if not qt.is_qt5():
        alan.append("check box not checked")
        alan_line = " 3 row header Name column header Alan Analyst Manchester < > check box"
    for key, speech, line in (
        (keyboard.KEYSYM_DOWN, grace, grace_line),
        (keyboard.KEYSYM_DOWN, alan, alan_line),
        (keyboard.KEYSYM_UP, grace, grace_line),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled[-1].full == line


@pytest.mark.native_app
def test_toggle_cell(qt_item_views: NativeAppSession) -> None:
    """Checks row and cell presentation, then toggles Done twice with Space."""

    session = qt_item_views
    _prepare(session, "table")

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    row = "Grace Admiral Boston <x> check box"
    full = f" 2 row header Name column header {row}"
    assert helpers.capture(session) == (
        ["Grace", "Admiral", "Boston", "check box checked"],
        [helpers.BrailleLine(1, full, "Grace Admiral Boston <x> check b", "\x00" * len(full))],
    )

    qt5 = qt.is_qt5()
    for header, value in (("Role", "Admiral"), ("Office", "Boston")):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        speech = value if qt5 else f"{header} column header {value}"
        full = value if qt5 else f" 2 row header {speech}"
        assert helpers.capture(session) == (
            [speech],
            [helpers.BrailleLine(1, full, value, "\x00" * len(full))],
        )

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    prefix = "" if qt5 else " 2 row header Done column header "
    full = f"{prefix}<x> check box"
    checked_cell = (
        ["check box checked" if qt5 else "Done column header check box checked"],
        [helpers.BrailleLine(1, full, "<x> check box", "\x00" * len(full))],
    )
    assert helpers.capture(session) == checked_cell

    for state, indicator in (("not checked", "< >"), ("checked", "<x>")):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        if qt5:
            # Qt5 emits no checked-state change when Space toggles the cell.
            assert helpers.capture(session) == ([], [])
        else:
            visible = f"{indicator} check box"
            full = prefix + visible
            assert helpers.capture(session) == (
                [state],
                [helpers.BrailleLine(1, full, visible, "\x00" * len(full))],
            )

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == checked_cell


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's QTableWidget lacks AT-SPI Selection to identify its focused cell",
    strict=True,
    raises=AssertionError,
)
def test_table_cells(qt_item_views: NativeAppSession) -> None:
    """Reads individual cells with arrows and Tab, including across row boundaries."""

    session = qt_item_views
    _prepare(session, "table")
    for key, header, value in (
        (keyboard.KEYSYM_RIGHT, "Role", "Engineer"),
        (keyboard.KEYSYM_RIGHT, "Office", "London"),
        (keyboard.KEYSYM_LEFT, "Role", "Engineer"),
        (keyboard.KEYSYM_TAB, "Office", "London"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [f"{header} column header {value}"]
        assert brailled[-1].visible == value

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["2 row header Name column header Grace"]
    assert brailled[-1].visible == "Grace"
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Office column header London"]
    assert brailled[-1].visible == "London"


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's QTableWidget lacks AT-SPI Selection to identify its focused cell",
    strict=True,
    raises=AssertionError,
)
def test_table_cell_reading_mode(qt_item_views: NativeAppSession) -> None:
    """Reads only the focused cell after switching to cell-reading mode."""

    session = qt_item_views
    _prepare(session, "table")
    session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Speak cell"]
    assert brailled[-1].full == "Speak cell"
    try:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["2 row header Grace"]
        assert brailled[-1].visible == "Grace"
    finally:
        session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
        helpers.capture(session)


def _check_download(session: NativeAppSession, name: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == [name, "Complete"]
    assert brailled[-1].full == f" Name column header {name} Complete"


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=("Qt does not identify QTreeView's focused cell in a focus or active-descendant event"),
    strict=True,
    raises=AssertionError,
)
@pytest.mark.parametrize("return_to_tree", [False, True], ids=["entry", "return"])
@pytest.mark.parametrize("item_count", [1, 2], ids=["one-item", "two-items"])
def test_tree_focus(qt_item_views: NativeAppSession, return_to_tree: bool, item_count: int) -> None:
    """Reads the focused tree item on entry and after tabbing away and back."""

    session = qt_item_views
    _prepare(session, "tree")
    if item_count == 1:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    if return_to_tree:
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check_download(session, "Readme.txt")


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5 lacks AT-SPI Selection to identify the selected QTreeView item on focus return",
    strict=True,
    raises=AssertionError,
)
def test_tree_focus_after_navigation(qt_item_views: NativeAppSession) -> None:
    """Reads the selected tree item when returning after arrow navigation."""

    session = qt_item_views
    _prepare(session, "tree")
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    helpers.capture(session)
    for key, name in ((keyboard.KEYSYM_DOWN, "Notes.txt"), (keyboard.KEYSYM_UP, "Readme.txt")):
        keyboard.tap_key(key)
        _check_download(session, name)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check_download(session, "Readme.txt")
    session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
    helpers.capture(session)
    try:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Name column header Readme.txt"]
        assert brailled[-1].full == " Name column header Readme.txt"
    finally:
        session.orca.call("SpeechPresenter", "ToggleTableCellReadingMode", True)
        helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5's QTreeView lacks AT-SPI Selection and emits no selection-changed event on Space",
    strict=True,
    raises=AssertionError,
)
def test_select_only_tree_row(qt_item_views: NativeAppSession) -> None:
    """Reads the only tree row when Space selects it."""

    session = qt_item_views
    _prepare(session, "tree")
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check_download(session, "Readme.txt")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt emits no AT-SPI expanded state-change event when a QTreeWidget item expands: "
        "https://qt-project.atlassian.net/browse/QTBUG-152408"
    ),
    strict=True,
    raises=AssertionError,
)
def test_tree_expansion(qt_item_views: NativeAppSession) -> None:
    """Announces a tree item's expansion and collapse."""

    session = qt_item_views
    _prepare(session, "tree")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["expanded", "2 items"]
    assert brailled[-1].full == " Projects column header Work expanded"
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["collapsed"]
    assert brailled[-1].full == " Projects column header Work collapsed"


@pytest.mark.native_app
def test_tree_navigation(qt_item_views: NativeAppSession) -> None:
    """Reads child items and returns to their parent with Left."""

    session = qt_item_views
    _prepare(session, "tree")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    for key, name in ((keyboard.KEYSYM_DOWN, "Report"), (keyboard.KEYSYM_DOWN, "Notes")):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        speech = ["OrcaItemViews", name] if name == "Report" and not qt.is_qt5() else [name]
        assert spoken == speech
        assert brailled[-1].full == f" Projects column header {name}"
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Work expanded"]
    assert brailled[-1].full == " Projects column header Work expanded"


@pytest.mark.native_app
def test_checkable_tree_item(qt_item_views: NativeAppSession) -> None:
    """Presents a checked tree item when arrowing down to it."""

    session = qt_item_views
    _prepare(session, "tree")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Home check box checked", "collapsed"]
    assert brailled[-1].full == " Projects column header <x> Home check box collapsed"


@pytest.mark.native_app
@pytest.mark.parametrize(
    "view",
    [
        "list",
        "tree",
        pytest.param(
            "table",
            marks=pytest.mark.xfail(
                reason="Qt omits focus on the submenu item when recreating the context menu",
                strict=True,
                raises=AssertionError,
            ),
        ),
    ],
)
def test_reopen_context_submenu(qt_item_views: NativeAppSession, view: str) -> None:
    """Presents the Go to submenu and its items each time the context menu opens."""

    session = qt_item_views
    opener = "Go to" if version_helpers.qt_exposes_submenus_as_items() else "Go to menu"
    _prepare(session, view)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_MENU)
        helpers.capture(session, quiescence=0.3)
        try:
            for key, text in (
                (keyboard.KEYSYM_DOWN, opener),
                (keyboard.KEYSYM_RIGHT, "First item"),
                (keyboard.KEYSYM_DOWN, "Last item"),
                (keyboard.KEYSYM_UP, "First item"),
            ):
                keyboard.tap_key(key)
                assert helpers.capture(session) == (
                    [text],
                    [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
                )
        finally:
            keyboard.tap_key(keyboard.KEYSYM_LEFT)
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            helpers.capture(session, quiescence=0.3)
