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

"""Tests navigation, selection, and review in Nautilus's icon and list views."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import file_manager_helpers, helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import FileManagerSession


def _item_braille(
    session: FileManagerSession, name: str, folder: str = "Test Files"
) -> helpers.BrailleLine:
    """Builds the expected braille for a file or folder."""

    label = name + (". File" if name.endswith(".txt") else ". Folder")
    if session.view == "icon":
        full = label
    else:
        label += " table row"
        full = (
            f"org.gnome.Nautilus application {folder} frame {folder} panel "
            "Content View tree table list " + label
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
    expected = [name + (". File" if name.endswith(".txt") else ". Folder")]
    if unselected and session.view == "icon":
        expected.append("not selected")
    assert spoken == expected
    assert brailled[-1] == _item_braille(session, name, folder)


def _assert_message(session: FileManagerSession, message: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))


@pytest.mark.native_app
@pytest.mark.parametrize("control", [False, True])
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_arrow_navigation(nautilus: FileManagerSession, control: bool) -> None:
    """Checks file announcements after arrow and Ctrl+arrow keys."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    modifiers = [keyboard.KEYSYM_CONTROL_L] if control else []
    if session.view == "icon":
        moves = [
            (keyboard.KEYSYM_RIGHT, "02 Nested"),
            (keyboard.KEYSYM_DOWN, "delta.txt"),
            (keyboard.KEYSYM_LEFT, "charlie.txt"),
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
@pytest.mark.parametrize("nautilus", ["icon"], indirect=True)
def test_icon_row_boundary(nautilus: FileManagerSession) -> None:
    """Checks Right into the next icon row and Left back into the previous row."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    names = ["02 Nested", "03 Scrolling", "alpha.txt", "bravo.txt"]
    names.append("charlie.txt")
    for name in names:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        _assert_item(session, name)
    for name in reversed(["01 Empty", *names[:-1]]):
        keyboard.tap_key(keyboard.KEYSYM_LEFT)
        _assert_item(session, name)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "nautilus",
    [
        "icon",
        pytest.param(
            "list",
            marks=pytest.mark.xfail(
                strict=False,
                raises=AssertionError,
                reason="Intermittent missing name: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8530",
            ),
        ),
    ],
    indirect=True,
)
def test_home_end_and_boundaries(nautilus: FileManagerSession) -> None:
    """Checks Home and End navigation, and pressing Up on the first item."""

    session = nautilus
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
@pytest.mark.parametrize(
    "nautilus",
    [
        "icon",
        pytest.param(
            "list",
            marks=pytest.mark.xfail(
                strict=False,
                raises=AssertionError,
                reason="Intermittent missing name: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8530",
            ),
        ),
    ],
    indirect=True,
)
def test_scrolling(nautilus: FileManagerSession) -> None:
    """Checks End, Up, Down, and Home in a folder that requires scrolling."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for name in ("02 Nested", "03 Scrolling"):
        keyboard.tap_key(forward)
        _assert_item(session, name)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, quiescence=1.0, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    stride = 5 if session.view == "icon" else 1
    for key, name in (
        (keyboard.KEYSYM_END, "item 60.txt"),
        (keyboard.KEYSYM_UP, f"item {60 - stride:02}.txt"),
        (keyboard.KEYSYM_DOWN, "item 60.txt"),
        (keyboard.KEYSYM_HOME, "item 01.txt"),
    ):
        keyboard.tap_key(key)
        _assert_item(session, name, folder="03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_control_space_selection(nautilus: FileManagerSession) -> None:
    """Adds a second selection, returns to the first, and removes both selections."""

    session = nautilus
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
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
    _assert_item(session, "02 Nested")
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
    _assert_message(session, "unselected")


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_control_space_single_selection(nautilus: FileManagerSession) -> None:
    """Unselects and reselects the only selected item."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    for message in ("unselected", "selected"):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_SPACE)
        _assert_message(session, message)


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_range_selection(nautilus: FileManagerSession) -> None:
    """Checks file announcements as Shift+arrows extend and shrink a selection."""

    session = nautilus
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
@pytest.mark.parametrize(
    "nautilus",
    [
        "icon",
        pytest.param(
            "list",
            marks=pytest.mark.xfail(
                strict=False,
                raises=AssertionError,
                reason="Intermittent missing name: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8530",
            ),
        ),
    ],
    indirect=True,
)
def test_selection_reporting(nautilus: FileManagerSession) -> None:
    """Reports selected files in folder order as the selection shrinks and grows."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    backward = keyboard.KEYSYM_LEFT if session.view == "icon" else keyboard.KEYSYM_UP
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    names = ["01 Empty. Folder", "02 Nested. Folder", "03 Scrolling. Folder"]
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
@pytest.mark.parametrize(
    "nautilus",
    [
        "icon",
        pytest.param(
            "list",
            marks=pytest.mark.xfail(
                strict=False,
                raises=AssertionError,
                reason="Intermittent missing name: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8530",
            ),
        ),
    ],
    indirect=True,
)
def test_braille_panning(nautilus: FileManagerSession) -> None:
    """Checks braille while panning a long filename forward and back."""

    session = nautilus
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
                "navigation.txt. File"
                if session.view == "icon"
                else "navigation.txt. File table row",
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
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_where_am_i(nautilus: FileManagerSession) -> None:
    """Checks Where Am I after selecting three items."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], forward)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["03 Scrolling. Folder"]
    assert brailled[-1] == _item_braille(session, "03 Scrolling")


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_flat_review(nautilus: FileManagerSession) -> None:
    """Reviews the focused file's screen line and moves forward and back."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    helpers.toggle_flat_review(session)
    first = (
        "01 Empty. Folder 02 Nested. Folder 03 Scrolling. Folder alpha.txt. File bravo.txt. File"
        if session.view == "icon"
        else "table row 01 Empty Star"
    )
    full = first + " $l"
    expectations = [
        (keyboard.KEYSYM_KP_UP, first, full, 1),
        (
            keyboard.KEYSYM_KP_RIGHT,
            "Empty." if session.view == "icon" else "row",
            full,
            4 if session.view == "icon" else 7,
        ),
        (keyboard.KEYSYM_KP_LEFT, "01" if session.view == "icon" else "table", full, 1),
    ]
    for key, spoken_expected, full, cursor in expectations:
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert "".join(spoken).strip() == spoken_expected
        assert brailled[-1] == helpers.BrailleLine(cursor, full, full[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_space_behavior(nautilus: FileManagerSession) -> None:
    """Checks that repeated Space presses produce no speech or changed braille."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    forward = keyboard.KEYSYM_RIGHT if session.view == "icon" else keyboard.KEYSYM_DOWN
    for unselected in (False, True):
        name = "01 Empty"
        if unselected:
            name = "02 Nested"
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], forward)
            _assert_item(session, name, unselected=True)
        for _ in range(2):
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            spoken, brailled = helpers.capture(session)
            assert spoken == []
            assert all(line == _item_braille(session, name) for line in brailled)


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
@pytest.mark.parametrize("parent", ["02 Nested", "Sibling"], ids=["two-items", "one-item"])
def test_return_to_parent(nautilus: FileManagerSession, parent: str) -> None:
    """Checks the Child folder announcement after returning with Alt+Up."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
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
    _assert_item(session, "Child", folder=parent)


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_select_all(nautilus: FileManagerSession) -> None:
    """Announces that all files are selected."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _assert_message(session, "all items selected")


@pytest.mark.native_app
@pytest.mark.parametrize(
    "nautilus",
    [
        "icon",
        pytest.param(
            "list",
            marks=pytest.mark.xfail(
                reason="Intermittent missing name: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8530",
                raises=AssertionError,
                strict=False,
            ),
        ),
    ],
    indirect=True,
)
def test_repeated_select_all(nautilus: FileManagerSession) -> None:
    """Selects all files, toggles one selection, and resumes navigation."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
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
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_select_all_after_navigation(nautilus: FileManagerSession) -> None:
    """Announces Select All again after navigation replaces the selection."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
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
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_range_to_all_files(nautilus: FileManagerSession) -> None:
    """Selects every file with Shift+End, then shrinks the selection with Shift+Home."""

    session = nautilus
    file_manager_helpers.start_at_first_file(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    _assert_item(session, file_manager_helpers.LONG_NAME)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    _assert_item(session, "01 Empty")


@pytest.mark.native_app
def test_icon_clipboard(nautilus: FileManagerSession) -> None:
    """Orca presents copy, cut, and paste and the result of undoing and redoing the move."""

    session = nautilus
    icon = _item_braille(session, "bravo.txt", "01 Empty")
    file_manager_helpers.check_icon_clipboard(session, ["bravo.txt. File"], icon)

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    toast = (
        "A toast appeared: Moved \u201cbravo.txt\u201d to \u201cTest Files\u201d, "
        "has a button: Open Folder"
    )
    assert spoken == [toast, "undo", "Folder is Empty grouping", "scroll pane"]
    full = (
        "org.gnome.Nautilus application 01 Empty frame 01 Empty panel "
        "Folder is Empty grouping scroll pane"
    )
    assert brailled[-3:] == [
        file_manager_helpers.flash(toast),
        file_manager_helpers.flash("undo"),
        helpers.BrailleLine(1, full, "scroll pane", "\x00" * len(full)),
    ]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.5)
    assert spoken == ["redo", "bravo.txt. File", "not selected"]
    assert brailled[-2:] == [file_manager_helpers.flash("redo"), icon]


@pytest.mark.native_app
@pytest.mark.parametrize("nautilus", ["icon", "list"], indirect=True)
def test_reopen_context_menu(nautilus: FileManagerSession) -> None:
    """Presents the menu each time it opens and the same folder after Escape."""

    file_manager_helpers.start_at_first_file(nautilus)
    nautilus.orca.set("BraillePresenter", "DisplayAncestors", False)
    menu = ["menu", "Open collapsed", "O", "Alt+O", "opens popup"]
    item = "Open collapsed O (Alt+O)"
    item_line = helpers.BrailleLine(1, item, item, "\x00" * len(item))
    folder = "01 Empty. Folder"
    speech = [folder] if nautilus.view == "icon" else ["list", folder]
    text = folder if nautilus.view == "icon" else f"{folder} table row"
    frame = "Test Files frame"
    frame_line = helpers.BrailleLine(1, frame, frame, "\x00" * len(frame))
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_MENU)
        # GTK can deactivate and reactivate the frame while opening the menu.
        assert helpers.capture(nautilus, quiescence=0.3) in (
            (menu, [item_line]),
            (["Test Files", "Test Files panel", *menu], [frame_line, item_line]),
        )
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        assert helpers.capture(nautilus, quiescence=0.3) == (
            speech,
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )
