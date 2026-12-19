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

"""Tests navigation, selection, and review in Dolphin's icon and Details views."""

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

    label = name
    if session.view == "list" and name in ("02 Nested", "03 Scrolling"):
        label += " expanded" if expanded else " collapsed"
    full = (
        f"dolphin application {folder} \u2014 Dolphin frame Location View layered pane "
        f"split pane {folder} list {label}"
    )
    return helpers.BrailleLine(1, full, label[:32], "\x00" * len(full))


def _assert_item(
    session: FileManagerSession,
    name: str,
    *,
    unselected: bool = False,
    folder: str = "Test Files",
) -> None:
    """Checks the file or folder announcement in speech and braille."""

    spoken, brailled = helpers.capture(session)
    expected = [name]
    if unselected:
        expected.append("not selected")
    if session.view == "list" and name in ("02 Nested", "03 Scrolling"):
        expected.append("collapsed")
    expected.append(", Plain text document" if name.endswith(".txt") else ", Folder")
    assert spoken == expected
    assert brailled[-1] == _item_braille(session, name, folder)


def _assert_message(session: FileManagerSession, message: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))


def _start_at_first_file(session: FileManagerSession) -> None:
    """Navigates to the first file and checks its presentation."""

    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
def test_application_menu_opening(dolphin: FileManagerSession) -> None:
    """Announces the application menu once when F10 opens it."""

    session = dolphin
    _start_at_first_file(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_F10)
    try:
        assert helpers.capture(session, quiescence=0.3) == (
            ["Dolphin popup menu"],
            [helpers.BrailleLine(1, "Dolphin popup menu", "Dolphin popup menu", "\x00" * 18)],
        )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["list"], indirect=True)
@pytest.mark.parametrize("expanded", [True, False], ids=["expand", "collapse"])
@pytest.mark.xfail(
    reason=(
        "Dolphin does not emit expanded/collapsed-state events: "
        "https://bugs.kde.org/show_bug.cgi?id=528699"
    ),
    raises=AssertionError,
    strict=True,
)
def test_expansion_state(dolphin: FileManagerSession, expanded: bool) -> None:
    """Announces folder expansion and collapse in speech and braille."""

    session = dolphin
    _start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_item(session, "02 Nested")
    if not expanded:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT if expanded else keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    state = "expanded" if expanded else "collapsed"
    assert spoken == [state]
    assert brailled and brailled[-1] == _item_braille(session, "02 Nested", expanded=expanded)


@pytest.mark.native_app
@pytest.mark.parametrize("control", [False, True])
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_arrow_navigation(dolphin: FileManagerSession, control: bool) -> None:
    """Checks file announcements after arrow and Ctrl+arrow keys."""

    session = dolphin
    _start_at_first_file(session)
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
@pytest.mark.parametrize("dolphin", ["icon"], indirect=True)
def test_icon_row_boundary(dolphin: FileManagerSession) -> None:
    """Checks Right into the next icon row and Left back into the previous row."""

    session = dolphin
    _start_at_first_file(session)
    names = ["02 Nested", "03 Scrolling", "alpha.txt", "bravo.txt", "charlie.txt", "delta.txt"]
    for name in names:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _assert_item(session, name)
    for name in reversed(["01 Empty", *names[:-1]]):
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        _assert_item(session, name)


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_home_end_and_boundaries(dolphin: FileManagerSession) -> None:
    """Checks Home and End navigation, and pressing Up on the first item."""

    session = dolphin
    _start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert all(line == _item_braille(session, "01 Empty") for line in brailled)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
@pytest.mark.xfail(
    reason=(
        "Dolphin get_child_at_index() intermittently returns the wrong item: "
        "https://bugs.kde.org/show_bug.cgi?id=528622"
    ),
    raises=AssertionError,
    strict=False,
)
def test_scrolling(dolphin: FileManagerSession) -> None:
    """Checks End, Up, Down, and Home in a folder that requires scrolling."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for name in ("02 Nested", "03 Scrolling"):
        keyboard.tap_key(forward)
        _assert_item(session, name)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    stride = 6 if session.view == "icon" else 1
    for key, name in (
        (keyboard.KEYSYM_END, "item 60.txt"),
        (keyboard.KEYSYM_UP, f"item {60 - stride:02}.txt"),
        (keyboard.KEYSYM_DOWN, "item 60.txt"),
        (keyboard.KEYSYM_HOME, "item 01.txt"),
    ):
        keyboard.tap_key(key)
        _assert_item(session, name, folder="03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_control_space_selection(dolphin: FileManagerSession) -> None:
    """Adds a second selection, returns to the first, and removes both selections."""

    session = dolphin
    _start_at_first_file(session)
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
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
    _assert_item(session, "02 Nested")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "unselected")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_control_space_single_selection(dolphin: FileManagerSession) -> None:
    """Unselects and reselects the only selected item."""

    session = dolphin
    _start_at_first_file(session)
    for message in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, message)


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_range_selection(dolphin: FileManagerSession) -> None:
    """Checks file announcements as Shift+arrows extend and shrink a selection."""

    session = dolphin
    _start_at_first_file(session)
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
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_select_all(dolphin: FileManagerSession) -> None:
    """Selects all files, toggles one selection, and resumes navigation."""

    session = dolphin
    _start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _assert_message(session, "all items selected")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1] == _item_braille(session, "01 Empty")
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
    _assert_item(session, "02 Nested")
    for message in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, message)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "unselected")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _assert_message(session, "all items selected")
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
    _assert_item(session, "02 Nested")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_select_all_after_navigation(dolphin: FileManagerSession) -> None:
    """Announces Select All again after navigation replaces the selection."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for _ in range(2):
        keyboard.tap_key(forward)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=1.0, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    for _ in range(2):
        keyboard.tap_key(forward)
        helpers.capture(session)
        keyboard.tap_key(backward)
        _assert_item(session, "item 01.txt", folder="03 Scrolling")
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
        _assert_message(session, "all items selected")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_range_to_all_files(dolphin: FileManagerSession) -> None:
    """Selects every file with Shift+End, then shrinks the selection with Shift+Home."""

    session = dolphin
    _start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Dolphin returns null selected children: https://bugs.kde.org/show_bug.cgi?id=528369",
)
def test_selection_reporting(dolphin: FileManagerSession) -> None:
    """Reports selected files in folder order as the selection shrinks and grows."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    names = ["01 Empty", "02 Nested", "03 Scrolling"]
    for key, count in ((None, 3), (backward, 2), (forward, 3)):
        if key is not None:
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
            helpers.capture(session)
        session.orca.press_orca_key(keyboard.KEYSYM_UP, extra_modifiers=[keyboard.KEYSYM_SHIFT_L])
        spoken, brailled = helpers.capture(session)
        message = f"{count} of 14 items selected"
        assert spoken == [message, ",".join(names[:count])]
        assert brailled and brailled[-1] == helpers.BrailleLine(
            0, message, message, "\x00" * len(message)
        )


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_braille_panning(dolphin: FileManagerSession) -> None:
    """Checks speech and braille when panning a long filename forward and back."""

    session = dolphin
    _start_at_first_file(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    original = _item_braille(session, file_manager_helpers.LONG_NAME)
    with helpers.bound_pan_keys(session) as (left, right):
        for key, cursor, visible in (
            (right, 0, "braille panning and file navigat"),
            (right, 0, "navigation.txt"),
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
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_where_am_i(dolphin: FileManagerSession) -> None:
    """Checks Where Am I after selecting three items."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    expected = ["03 Scrolling list item"]
    if session.view == "list":
        expected.append("collapsed")
    expected.append(", Folder")
    assert spoken == expected
    assert brailled[-1] == _item_braille(session, "03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
@pytest.mark.xfail(
    reason=(
        "Dolphin get_accessible_at_point() returns incorrect results: "
        "https://bugs.kde.org/show_bug.cgi?id=528589"
    ),
    raises=AssertionError,
    strict=True,
)
def test_flat_review(dolphin: FileManagerSession) -> None:
    """Reviews the focused file's line and moves forward and back."""

    session = dolphin
    _start_at_first_file(session)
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
    for key, expected, line, cursor in (
        (keyboard.KEYSYM_KP_UP, first, first, 1),
        (keyboard.KEYSYM_KP_RIGHT, "Empty", first, 4),
        (keyboard.KEYSYM_KP_LEFT, "01", first, 1),
        (keyboard.KEYSYM_KP_PAGE_UP, second, second, 1),
        (keyboard.KEYSYM_KP_HOME, first, first, 1),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert "".join(spoken).strip() == expected
        full = line + " $l"
        assert brailled[-1] == helpers.BrailleLine(cursor, full, full[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_space_behavior(dolphin: FileManagerSession) -> None:
    """Checks Space announcing selection mode enabled and then disabled."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for unselected in (False, True):
        if unselected:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
            _assert_item(session, "02 Nested", unselected=True)
        for message in ("Selection mode enabled", "Selection mode disabled"):
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            _assert_message(session, message)


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
@pytest.mark.parametrize("parent", ["02 Nested", "Sibling"], ids=["two-items", "one-item"])
def test_return_to_parent(dolphin: FileManagerSession, parent: str) -> None:
    """Checks the Child folder announcement after returning with Alt+Up."""

    session = dolphin
    _start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    keyboard.tap_key(forward)
    _assert_item(session, "02 Nested")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=0.5)
    if parent == "Sibling":
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        helpers.capture(session, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=0.5)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session, quiescence=0.5)
    assert spoken == [f"{parent} \u2014 Dolphin", "Child", ", Folder"]
    assert brailled[-1] == _item_braille(session, "Child", parent)


@pytest.mark.native_app
def test_icon_clipboard(dolphin: FileManagerSession) -> None:
    """Orca presents copy, cut, and paste and the result of undoing and redoing the move."""

    session = dolphin
    icon = _item_braille(session, "bravo.txt", "01 Empty")
    file_manager_helpers.check_icon_clipboard(
        session,
        ["bravo.txt", ", Plain text document"],
        icon,
        selection_message="Selection mode disabled",
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    empty = f"Folder is empty at location file://{session.folder}/01 Empty"
    assert spoken == [
        "undo",
        "01 Empty \u2014 Dolphin",
        "Location View 0 items",
        f"01 Empty {empty}",
    ]
    label = f"01 Empty list {empty}"
    full = (
        "dolphin application 01 Empty \u2014 Dolphin frame Location View layered pane "
        f"split pane {label}"
    )
    assert brailled[-2:] == [
        file_manager_helpers.flash("undo"),
        helpers.BrailleLine(1, full, label[:32], "\x00" * len(full)),
    ]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    assert spoken == ["redo", "bravo.txt", "not selected", ", Plain text document"]
    assert brailled[-2:] == [file_manager_helpers.flash("redo"), icon]


@pytest.mark.native_app
@pytest.mark.parametrize("dolphin", ["icon", "list"], indirect=True)
def test_reopen_context_menu(dolphin: FileManagerSession) -> None:
    """Announces the context menu again after Escape on the same folder."""

    _start_at_first_file(dolphin)
    helpers.check_context_menu_reopening(dolphin, ["Dolphin popup menu"], "Dolphin popup menu")
