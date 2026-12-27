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

"""Tests navigation, selection, and review in Caja's icon and list views."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import file_manager_helpers, helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import FileManagerSession


def _item_braille(
    session: FileManagerSession,
    name: str,
    folder: str = "Test Files",
    *,
    expanded: bool = False,
) -> helpers.BrailleLine:
    """Builds the expected braille for a file or folder."""

    is_folder = not name.endswith(".txt")
    if session.view == "icon":
        label = name + (" Folder" if is_folder else " Plain text document")
        full = (
            f"caja application {folder} frame vertical splitter vertical splitter "
            "page tab list page tab Icon View layered pane " + label
        )
    else:
        state = "expanded" if expanded else "collapsed"
        label = name + (f" {state}" if is_folder else "") + " TREE LEVEL 1"
        full = " Name column header " + label
    return helpers.BrailleLine(1, full, label[:32], "\x00" * len(full))


def _assert_item(
    session: FileManagerSession,
    name: str,
    *,
    unselected: bool = False,
    folder: str = "Test Files",
    tree_level: int | None = None,
) -> None:
    """Checks the file or folder announcement in speech and braille."""

    spoken, brailled = helpers.capture(session)
    is_folder = not name.endswith(".txt")
    if session.view == "icon":
        expected = [name + (" Folder" if is_folder else " Plain text document")]
    else:
        expected = [name + (" collapsed" if is_folder else "")]
        if unselected:
            expected.append("not selected")
    if tree_level is not None:
        expected.append(f"tree level {tree_level}")
    assert spoken == expected
    assert brailled[-1] == _item_braille(session, name, folder)


def _assert_return(session: FileManagerSession, name: str) -> None:
    spoken, brailled = helpers.capture(session, quiescence=0.5)
    if session.view == "icon":
        assert spoken == [name + " Folder"]
        assert brailled[-1] == _item_braille(session, name)
    else:
        assert spoken == ["Test Files", name + " collapsed", "tree level 1"]
        assert brailled[-1] == _item_braille(session, name)


def _assert_message(session: FileManagerSession, message: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["list"], indirect=True)
@pytest.mark.parametrize("expanded", [True, False], ids=["expand", "collapse"])
def test_expansion_state(caja: FileManagerSession, expanded: bool) -> None:
    """Announces folder expansion and collapse in speech and braille."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_item(session, "02 Nested")
    if not expanded:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT if expanded else keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    state = "expanded" if expanded else "collapsed"
    assert spoken and spoken[0] == state
    assert brailled and brailled[-1] == _item_braille(session, "02 Nested", expanded=expanded)


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["list"], indirect=True)
@pytest.mark.xfail(
    reason="Caja exposes a loading placeholder: https://github.com/mate-desktop/caja/issues/1951",
    raises=pytest.fail.Exception,
    strict=True,
)
def test_item_count_on_expansion(caja: FileManagerSession) -> None:
    """Orca announces 60 items when Right expands the folder and shows it expanded in braille."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    for name in ("02 Nested", "03 Scrolling"):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _assert_item(session, name)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert brailled and brailled[-1] == _item_braille(session, "03 Scrolling", expanded=True)
    if spoken == ["expanded", "1 item"]:
        pytest.fail("Orca counted the loading placeholder as the only item")
    assert spoken == ["expanded", "60 items"]


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["list"], indirect=True)
def test_item_count_after_loading(caja: FileManagerSession) -> None:
    """Orca announces the loaded item count when returning to an expanded folder."""

    file_manager_helpers.start_at_first_file(caja)
    for name in ("02 Nested", "03 Scrolling"):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _assert_item(caja, name)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(caja, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _assert_item(caja, "02 Nested")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(caja)
    assert spoken == ["03 Scrolling expanded 60 items"]
    assert brailled[-1] == _item_braille(caja, "03 Scrolling", expanded=True)


@pytest.mark.native_app
@pytest.mark.parametrize("control", [False, True])
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_arrow_navigation(caja: FileManagerSession, control: bool) -> None:
    """Checks file announcements after arrow and Ctrl+arrow keys."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    modifiers = [keyboard.KEYSYM_CONTROL_L] if control else []
    if session.view == "icon":
        moves = [
            (keyboard.KEYSYM_RIGHT, "02 Nested"),
            (keyboard.KEYSYM_DOWN, "echo.txt"),
            (keyboard.KEYSYM_LEFT, "delta.txt"),
            (keyboard.KEYSYM_UP, "01 Empty"),
        ]
    else:
        moves = [
            (keyboard.KEYSYM_DOWN, "02 Nested"),
            (keyboard.KEYSYM_DOWN, "03 Scrolling"),
            (keyboard.KEYSYM_UP, "02 Nested"),
            (keyboard.KEYSYM_UP, "01 Empty"),
        ]
    for key, name in moves:
        keyboard.press_chord(modifiers, key)
        _assert_item(session, name, unselected=control and name != "01 Empty")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon"], indirect=True)
def test_icon_row_boundary(caja: FileManagerSession) -> None:
    """Checks Right into the next icon row and Left back into the previous row."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    names = ["02 Nested", "03 Scrolling", "alpha.txt", "bravo.txt"]
    names.append("charlie.txt")
    names.append("delta.txt")
    for name in names:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _assert_item(session, name)
    for name in reversed(["01 Empty", *names[:-1]]):
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        _assert_item(session, name)


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_home_end_and_boundaries(caja: FileManagerSession) -> None:
    """Checks Home and End navigation, and pressing Up on the first item."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert all(line == _item_braille(session, "01 Empty") for line in brailled)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_control_space_selection(caja: FileManagerSession) -> None:
    """Adds a second selection, returns to the first, and removes the original selection."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
    _assert_item(session, "02 Nested", unselected=True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "selected")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], backward)
    _assert_item(session, "01 Empty")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "unselected")


@pytest.mark.native_app
@pytest.mark.parametrize(
    "caja",
    [
        pytest.param(
            "icon",
            marks=pytest.mark.xfail(
                reason="Icons lack SELECTED state: "
                "https://github.com/mate-desktop/caja/issues/1921",
                raises=AssertionError,
                strict=False,
            ),
        ),
        "list",
    ],
    indirect=True,
)
def test_control_space_single_selection(caja: FileManagerSession) -> None:
    """Unselects and reselects the only selected item."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    if session.view == "icon":
        # Caja's first Ctrl+Space establishes keyboard focus without changing selection.
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        helpers.capture(session)
    for message in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, message)


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_range_selection(caja: FileManagerSession) -> None:
    """Checks file announcements as Shift+arrows extend and shrink a selection."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    names = ["01 Empty", "02 Nested", "03 Scrolling"]
    for index in (1, 2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        _assert_item(session, names[index])
    for index in (1, 0):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], backward)
        _assert_item(session, names[index])


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list", "list-multiple-columns"], indirect=True)
def test_selection_reporting(caja: FileManagerSession) -> None:
    """Reports selected files and visible columns in folder order."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    if session.view == "list-multiple-columns":
        rows = [
            "01 Empty,0 items,Folder",
            "02 Nested,2 items,Folder",
            "03 Scrolling,60 items,Folder",
        ]
    else:
        rows = ["01 Empty", "02 Nested", "03 Scrolling"]
    for key, count in ((None, 3), (backward, 2), (forward, 3)):
        if key is not None:
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
            helpers.capture(session)
        session.orca.press_orca_key(keyboard.KEYSYM_UP, extra_modifiers=[keyboard.KEYSYM_SHIFT_L])
        spoken, brailled = helpers.capture(session)
        message = f"{count} of 14 items selected"
        assert spoken == [message, ",".join(rows[:count])]
        assert brailled and brailled[-1] == helpers.BrailleLine(
            0, message, message, "\x00" * len(message)
        )


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_scrolling_and_return(caja: FileManagerSession) -> None:
    """Checks offscreen files, reverse movement, and returning to their parent folder."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for name in ("02 Nested", "03 Scrolling"):
        keyboard.tap_key(forward)
        _assert_item(session, name)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _assert_item(session, "item 60.txt", folder="03 Scrolling")
    stride = 6 if session.view == "icon" else 1
    indices = list(range(60 - stride, max(0, 60 - 31 * stride), -stride))
    for key, numbers in (
        (keyboard.KEYSYM_UP, indices),
        (keyboard.KEYSYM_DOWN, list(reversed([60, *indices[:-1]]))),
    ):
        for index in numbers:
            name = f"item {index:02}.txt"
            keyboard.tap_key(key)
            _assert_item(session, name, folder="03 Scrolling")
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "item 01.txt", folder="03 Scrolling")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_LEFT)
    _assert_return(session, "03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_braille_panning(caja: FileManagerSession) -> None:
    """Checks braille while panning a long filename forward and back."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    original = _item_braille(session, file_manager_helpers.LONG_NAME)
    with helpers.bound_pan_keys(session) as (left, right):
        for key, cursor, visible in (
            (right, 0, "braille panning and file navigat"),
            (
                right,
                0,
                "navigation.txt Plain text docume"
                if session.view == "icon"
                else "navigation.txt TREE LEVEL 1",
            ),
            (left, 0, "braille panning and file navigat"),
            (left, 1, "long filename for testing braill"),
        ):
            session.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(session)
            assert spoken == []
            assert brailled[-1] == helpers.BrailleLine(
                cursor, original.full, visible, original.mask
            )


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_where_am_i(caja: FileManagerSession) -> None:
    """Checks Where Am I after selecting three items."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    if session.view == "icon":
        assert spoken[:3] == [
            "Icon panel.",
            "03 Scrolling Folder",
            "3 of 14 items selected on 3 of 14",
        ]
        assert spoken[3:] == ["01 Empty", "02 Nested", "03 Scrolling"]
    else:
        assert spoken == [
            "Name 03 Scrolling collapsed",
            "tree level 1",
            "column 1 of 1 row 3 of 14",
        ]
    assert brailled[-1] == _item_braille(session, "03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_flat_review(caja: FileManagerSession) -> None:
    """Reviews the focused file's screen line and moves forward and back."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    helpers.toggle_flat_review(session)
    first = (
        "01 Empty 02 Nested 03 Scrolling alpha.txt bravo.txt charlie.txt"
        if session.view == "icon"
        else "01 Empty"
    )
    second = (
        "delta.txt echo.txt file with spaces.txt golf.txt hotel.txt india.txt"
        if session.view == "icon"
        else "02 Nested"
    )
    expectations = [
        (keyboard.KEYSYM_KP_UP, first, first + " $l", 1),
        (keyboard.KEYSYM_KP_PAGE_UP, second, second + " $l", 1),
        (keyboard.KEYSYM_KP_HOME, first, first + " $l", 1),
    ]
    for key, spoken_expected, full, cursor in expectations:
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [spoken_expected]
        assert brailled[-1] == helpers.BrailleLine(cursor, full, full[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_space_behavior(caja: FileManagerSession) -> None:
    """Checks Space opening the selected folder, including when another item has focus."""

    session = caja
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for unselected in (False, True):
        file_manager_helpers.start_at_first_file(session)
        if unselected:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
            _assert_item(session, "02 Nested", unselected=True)
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        _assert_message(session, "01 Empty")
        keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_LEFT)
        helpers.capture(session, quiescence=0.5)


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
@pytest.mark.parametrize("parent", ["02 Nested", "Sibling"], ids=["two-items", "one-item"])
def test_return_to_parent(caja: FileManagerSession, parent: str) -> None:
    """Checks the Child folder announcement after returning with Alt+Up."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    keyboard.tap_key(forward)
    _assert_item(session, "02 Nested")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _assert_message(session, "02 Nested")
    if parent == "Sibling":
        file_manager_helpers.start_at_first_file(session)
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        _assert_message(session, "Sibling")
    file_manager_helpers.start_at_first_file(session)
    if parent == "Sibling" and session.view == "list":
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, "selected")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _assert_message(session, "Child")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session, quiescence=0.5)
    if session.view == "icon":
        assert spoken == ["Child Folder"]
    else:
        assert spoken == [parent, "Child collapsed", "tree level 1"]
    assert brailled[-1] == _item_braille(session, "Child", parent)


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_select_all(caja: FileManagerSession) -> None:
    """Selects all files, toggles one selection, and resumes navigation."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _assert_message(session, "all items selected")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1] == _item_braille(session, "01 Empty")
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    tree_level = 1 if session.view == "list" else None
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
    _assert_item(session, "02 Nested", tree_level=tree_level)
    for message in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, message)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "unselected")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _assert_message(session, "all items selected")
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty", tree_level=tree_level)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
    _assert_item(session, "02 Nested")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_select_all_after_navigation(caja: FileManagerSession) -> None:
    """Announces Select All again after navigation replaces the selection."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for _ in range(2):
        keyboard.tap_key(forward)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=1.0, wait_async=True)
    file_manager_helpers.start_at_first_file(session)
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    for _ in range(2):
        keyboard.tap_key(forward)
        helpers.capture(session)
        keyboard.tap_key(backward)
        _assert_item(session, "item 01.txt", folder="03 Scrolling")
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
        _assert_message(session, "all items selected")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_range_to_all_files(caja: FileManagerSession) -> None:
    """Selects every file with Shift+End, then shrinks the selection with Shift+Home."""

    session = caja
    file_manager_helpers.start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
def test_icon_clipboard(caja: FileManagerSession) -> None:
    """Orca presents copy, cut, and paste and the result of undoing and redoing the move."""

    session = caja
    icon = _item_braille(session, "bravo.txt", "01 Empty")
    file_manager_helpers.check_icon_clipboard(session, ["bravo.txt Plain text document"], icon)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    assert spoken == ["undo"]
    assert brailled[-1] == file_manager_helpers.flash("undo")

    # Caja does not focus the restored icon until we navigate to it.
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Y)
    helpers.capture(session, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "bravo.txt", folder="01 Empty")


@pytest.mark.native_app
@pytest.mark.parametrize("caja", ["icon", "list"], indirect=True)
def test_reopen_context_menu(caja: FileManagerSession) -> None:
    """Announces the context menu again after Escape on the same folder."""

    file_manager_helpers.start_at_first_file(caja)
    helpers.check_context_menu_reopening(caja, ["menu"], "menu")


@pytest.mark.parametrize("caja", ["list"], indirect=True)
def test_view_menu(caja: FileManagerSession) -> None:
    """Tests moving through the View menu."""

    prefix = "caja application Test Files frame menu bar "
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_V)
    spoken, brailled = helpers.capture(caja, wait_async=True)
    try:
        assert spoken[-3:] == ["Reload", "R", "Ctrl+R"]
        assert brailled[-1].full == f"{prefix}Reload R (Ctrl+R)"
        items = {}
        for _ in range(12):
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            spoken, brailled = helpers.capture(caja, wait_async=True)
            items[spoken[0]] = (spoken[1:], brailled[-1].full.removeprefix(prefix))
    finally:
        for _ in range(2):
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            helpers.capture(caja, wait_async=True)
    side_pane = "Side Pane check menu item"
    assert items[f"{side_pane} not checked"] == (["S", "F9"], f"< > {side_pane} S (F9)")
    location = "Location Bar check menu item"
    assert items[f"{location} checked"] == (["B"], f"<x> {location} B")
    assert items["Zoom In"] == (["I", "Ctrl++"], "Zoom In I (Ctrl++)")
