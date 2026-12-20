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

# pylint: disable=too-many-arguments,too-many-positional-arguments
"""Tests clipboard operations and edit history in GTK TextViews."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_UNDO_REDO = pytest.mark.skipif(
    not gtk.is_gtk4(), reason="GTK3 TextViews have no built-in undo/redo"
)

_GTK_VERSION = (version_helpers.gtk_version("4.0") or ()) if gtk.is_gtk4() else ()
_OMITS_SELECTION_CLEAR = (4, 23, 1) <= _GTK_VERSION < (4, 25)
_SELECTION_CLEAR = pytest.mark.xfail(
    _OMITS_SELECTION_CLEAR,
    reason=(
        "GTK4 TextView omits text-selection-changed when redo clears the selection: "
        "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8506"
    ),
    strict=True,
    raises=AssertionError,
)

_LATE_SELECTION_CLEAR = pytest.mark.xfail(
    gtk.is_gtk4() and not _OMITS_SELECTION_CLEAR,
    reason=(
        "GTK4 TextView reports the selection cleared by typing when Undo is pressed. "
        "Related: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8506"
    ),
    strict=True,
    raises=AssertionError,
)


def _assert_text(
    session: NativeAppSession,
    spoken: list[str],
    text: str,
    cursor: int,
    selection: tuple[int, int] = (0, 0),
    visible: str | None = None,
) -> None:
    """Checks speech and the final braille text, cursor, and selection mask."""

    actual_speech, brailled = helpers.capture(session)
    prefix = "OrcaTextView application frame "
    full = prefix + text + " $l"
    start, end = selection
    mask = "\x00" * (len(prefix) + start) + "\xc0" * (end - start)
    mask += "\x00" * (len(full) - len(mask))
    assert brailled[-1] == helpers.BrailleLine(
        cursor, full, text + " $l" if visible is None else visible, mask
    )
    assert actual_speech == spoken


@pytest.mark.native_app
def test_cut(gtk_text_view_selection: NativeAppSession) -> None:
    """Tests cutting selected text and presenting its clipboard contents."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_X)
    _assert_text(
        session,
        ["Cut selection to clipboard."],
        " one.",
        32,
        visible="OrcaTextView application frame  ",
    )
    session.orca.call("ClipboardPresenter", "PresentClipboardContents", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Clipboard contains: Line"]
    assert brailled[-1].full == "Clipboard contains: Line"


@pytest.mark.native_app
@pytest.mark.parametrize("replace_selection", [False, True])
def test_paste(gtk_text_view_selection: NativeAppSession, replace_selection: bool) -> None:
    """Tests pasting at the caret and over selected text."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Copied selection to clipboard."]
    assert brailled[-1].full == "Copied selection to clipboard."
    if replace_selection:
        helpers.move_to_top(session)
        for _ in range(5):
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        for _ in range(3):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    else:
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    spoken = ["Pasted contents from clipboard."]
    if replace_selection and not gtk.is_gtk4():
        spoken.append("Text unselected.")
    text = "Line Line." if replace_selection else "Line one.Line"
    _assert_text(session, spoken, text, 10 if replace_selection else 14)


@pytest.mark.native_app
def test_paste_with_control_released_first(gtk_text_view_selection: NativeAppSession) -> None:
    """Orca announces the paste when Control is released before V."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    assert helpers.speech(session) == ["Copied selection to clipboard."]
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(session)
    keyboard.press_key(keyboard.KEYSYM_CONTROL_L)
    try:
        keyboard.press_key(keyboard.KEYSYM_V)
    finally:
        keyboard.release_key(keyboard.KEYSYM_CONTROL_L)
        keyboard.release_key(keyboard.KEYSYM_V)
    _assert_text(session, ["Pasted contents from clipboard."], "Line one.Line", 14)


@pytest.mark.native_app
@_UNDO_REDO
@_SELECTION_CLEAR
def test_undo_redo_cut(gtk_text_view_selection: NativeAppSession) -> None:
    """Tests restoring a cut selection with undo and removing it again with redo."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_X)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo", "Selection restored."], "Line one.", 1, (0, 4))
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(
        session,
        ["redo", "Text unselected."],
        " one.",
        32,
        visible="OrcaTextView application frame  ",
    )


@pytest.mark.native_app
@_UNDO_REDO
@pytest.mark.parametrize("replace_selection", [False, pytest.param(True, marks=_SELECTION_CLEAR)])
def test_undo_redo_paste(
    gtk_text_view_selection: NativeAppSession, replace_selection: bool
) -> None:
    """Tests undo and redo of an insertion or replacement from the clipboard."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    assert helpers.speech(session) == ["Copied selection to clipboard."]
    if replace_selection:
        helpers.move_to_top(session)
        for _ in range(5):
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        for _ in range(3):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    else:
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    spoken = ["undo", "Selection restored."] if replace_selection else ["undo"]
    _assert_text(
        session,
        spoken,
        "Line one.",
        6 if replace_selection else 10,
        (5, 8) if replace_selection else (0, 0),
    )
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    spoken = ["redo", "Text unselected."] if replace_selection else ["redo"]
    text = "Line Line." if replace_selection else "Line one.Line"
    _assert_text(session, spoken, text, 10 if replace_selection else 14)


@pytest.mark.native_app
@_UNDO_REDO
def test_undo_redo_delete(gtk_text_view_selection: NativeAppSession) -> None:
    """Tests undo and redo of deleting a character without a selection."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    _assert_text(session, ["i"], "ine one.", 1)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo"], "Line one.", 1)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["redo"], "ine one.", 1)


@pytest.mark.native_app
@_UNDO_REDO
@_SELECTION_CLEAR
def test_undo_redo_replacement(gtk_text_view_selection: NativeAppSession) -> None:
    """Tests undo and redo of typing over selected text."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_Z)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo", "Selection restored."], "Line one.", 1, (0, 4))
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(
        session,
        ["redo", "Text unselected."],
        " one.",
        32,
        visible="OrcaTextView application frame  ",
    )
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["redo"], "z one.", 2)


@pytest.mark.native_app
@_UNDO_REDO
@pytest.mark.parametrize(
    "edit",
    [
        "cut",
        "paste",
        pytest.param("replacement", marks=_LATE_SELECTION_CLEAR),
    ],
)
def test_undo_restores_selection(gtk_text_view_selection: NativeAppSession, edit: str) -> None:
    """Tests restoring the text and selection removed by a cut, paste, or typed replacement."""

    session = gtk_text_view_selection
    if edit == "paste":
        helpers.move_to_top(session)
        for _ in range(4):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
        assert helpers.speech(session) == ["Copied selection to clipboard."]
        helpers.move_to_top(session)
        for _ in range(5):
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        for _ in range(3):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    else:
        helpers.move_to_top(session)
        for _ in range(4):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
        if edit == "cut":
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_X)
        else:
            keyboard.tap_key(keyboard.KEYSYM_Z)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    if edit == "replacement":
        _assert_text(session, ["undo"], " one.", 32, visible="OrcaTextView application frame  ")
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(
        session,
        ["undo", "Selection restored."],
        "Line one.",
        6 if edit == "paste" else 1,
        (5, 8) if edit == "paste" else (0, 4),
    )


@pytest.mark.native_app
def test_reopen_context_menu(gtk_text_view_selection: NativeAppSession) -> None:
    """Announces the context menu each time it opens in an editable text view."""

    session = gtk_text_view_selection
    helpers.move_to_top(session)
    speech = helpers.expected_for_gtk(["menu"], gtk4=["Context menu menu", "Select All", "Alt+A"])
    text = helpers.expected_for_gtk("menu", gtk4="Select All (Alt+A)")
    helpers.check_context_menu_reopening(session, speech, text, shift_f10=True)
