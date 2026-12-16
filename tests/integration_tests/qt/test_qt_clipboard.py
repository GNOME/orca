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

"""Tests clipboard presentation with a Qt application."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, input_event_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _home(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    _discard_output(session)


def _discard_output(session: NativeAppSession) -> None:
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


@pytest.mark.native_app
def test_copy_and_paste(qt_two_entries: NativeAppSession) -> None:
    """Tests copying, presenting the clipboard, and pasting into another entry."""
    session = qt_two_entries
    _discard_output(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _discard_output(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Copied selection to clipboard."]
    assert brailled[-1].full == "Copied selection to clipboard."
    session.orca.call("ClipboardPresenter", "PresentClipboardContents", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Clipboard contains: Apple pie recipe"]
    assert brailled[-1].full == "Clipboard contains: Apple pie recipe"
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    _discard_output(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Pasted contents from clipboard.", "Text unselected."]
    assert brailled
    assert (
        brailled[-1].full == "OrcaTwoEntries application OrcaTwoEntries frame Apple pie recipe $l"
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
    prefix = "OrcaTwoEntries application OrcaTwoEntries frame "
    full = prefix + text + " $l"
    start, end = selection
    mask = "\x00" * (len(prefix) + start) + "\xc0" * (end - start)
    mask += "\x00" * (len(full) - len(mask))
    assert brailled
    assert brailled[-1] == helpers.BrailleLine(
        cursor, full, text + " $l" if visible is None else visible, mask
    )
    assert actual_speech == spoken


@pytest.mark.native_app
@pytest.mark.parametrize(("start", "end"), [(7, 10), (10, 7)], ids=["forward", "backward"])
def test_braille_copy(qt_two_entries: NativeAppSession, start: int, end: int) -> None:
    """Selecting in either direction with braille keys copies the same word."""

    session = qt_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    session.orca.press_braille_key("CUTBEGIN", start)
    _assert_text(session, [], "Apple pie recipe", start)
    helpers.check_braille_copy(session, end)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Completing a selection with braille keys leaves the selected cells unmarked",
    strict=True,
    raises=AssertionError,
)
def test_braille_selection_indicator(qt_two_entries: NativeAppSession) -> None:
    """Selecting a word with braille keys marks its three letters on the display."""

    session = qt_two_entries
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    session.orca.press_braille_key("CUTBEGIN", 7)
    helpers.capture(session)
    session.orca.press_braille_key("CUTLINE", 10)
    _assert_text(session, [], "Apple pie recipe", 10, (6, 9))


@pytest.mark.native_app
def test_cut(qt_two_entries: NativeAppSession) -> None:
    """Tests cutting selected text and presenting its clipboard contents."""
    session = qt_two_entries
    _home(session)
    for _ in range(5):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_X)
    _assert_text(
        session,
        ["Cut selection to clipboard."],
        " pie recipe",
        22,
        visible="OrcaTwoEntries frame  pie recipe",
    )
    session.orca.call("ClipboardPresenter", "PresentClipboardContents", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Clipboard contains: Apple"]
    assert brailled[-1].full == "Clipboard contains: Apple"


@pytest.mark.native_app
@pytest.mark.parametrize("replace_selection", [False, True])
def test_paste(qt_two_entries: NativeAppSession, replace_selection: bool) -> None:
    """Tests pasting at the caret and over selected text."""
    session = qt_two_entries
    _home(session)
    for _ in range(5):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Copied selection to clipboard."]
    assert brailled[-1].full == "Copied selection to clipboard."
    if replace_selection:
        _home(session)
        for _ in range(6):
            keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        for _ in range(3):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    else:
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_V)
    spoken = ["Pasted contents from clipboard."]
    if replace_selection:
        spoken.append("Text unselected.")
    text = "Apple Apple recipe" if replace_selection else "Apple pie recipeApple"
    _assert_text(session, spoken, text, 12 if replace_selection else 22)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "QWidgetLineControl::internalUndo() and internalRedo() change "
        "text without AT-SPI text-change notifications: "
        "https://qt-project.atlassian.net/browse/QTBUG-152372"
    ),
    strict=True,
    raises=AssertionError,
)
def test_undo_redo_cut(qt_two_entries: NativeAppSession) -> None:
    """Tests restoring a cut selection with undo and removing it again with redo."""
    session = qt_two_entries
    _home(session)
    for _ in range(5):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_X)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo", "Selection restored."], "Apple pie recipe", 6, (0, 5))
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(
        session,
        ["redo", "Text unselected."],
        " pie recipe",
        22,
        visible="OrcaTwoEntries frame  pie recipe",
    )


@pytest.mark.native_app
@pytest.mark.parametrize("replace_selection", [False, True])
@pytest.mark.xfail(
    reason=(
        "QWidgetLineControl::internalUndo() and internalRedo() change "
        "text without AT-SPI text-change notifications: "
        "https://qt-project.atlassian.net/browse/QTBUG-152372"
    ),
    strict=True,
    raises=AssertionError,
)
def test_undo_redo_paste(qt_two_entries: NativeAppSession, replace_selection: bool) -> None:
    """Tests undo and redo of an insertion or replacement from the clipboard."""
    session = qt_two_entries
    _home(session)
    for _ in range(5):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Copied selection to clipboard."]
    assert brailled[-1].full == "Copied selection to clipboard."
    if replace_selection:
        _home(session)
        for _ in range(6):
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
    if replace_selection:
        _assert_text(session, ["undo"], "Apple  recipe", 7)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
        _assert_text(session, ["undo", "Selection restored."], "Apple pie recipe", 10, (6, 9))
    else:
        _assert_text(session, ["undo"], "Apple pie recipe", 17)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    if replace_selection:
        _assert_text(session, ["redo", "Text unselected."], "Apple  recipe", 7)
        keyboard.press_chord(
            [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z
        )
    text = "Apple Apple recipe" if replace_selection else "Apple pie recipeApple"
    _assert_text(session, ["redo"], text, 12 if replace_selection else 22)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "QWidgetLineControl::internalUndo() and internalRedo() change "
        "text without AT-SPI text-change notifications: "
        "https://qt-project.atlassian.net/browse/QTBUG-152372"
    ),
    strict=True,
    raises=AssertionError,
)
def test_undo_redo_delete(qt_two_entries: NativeAppSession) -> None:
    """Tests undo and redo of deleting a character without a selection."""
    session = qt_two_entries
    _home(session)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    _assert_text(session, ["p"], "pple pie recipe", 1)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo"], "Apple pie recipe", 1)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["redo"], "pple pie recipe", 1)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "QWidgetLineControl::internalUndo() and internalRedo() change "
        "text without AT-SPI text-change notifications: "
        "https://qt-project.atlassian.net/browse/QTBUG-152372"
    ),
    strict=True,
    raises=AssertionError,
)
def test_undo_redo_replacement(qt_two_entries: NativeAppSession) -> None:
    """Tests undo and redo of typing over selected text."""
    session = qt_two_entries
    _home(session)
    for _ in range(5):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_Z)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["undo", "Selection restored."], "Apple pie recipe", 6, (0, 5))
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_Z)
    _assert_text(session, ["redo", "Text unselected."], "z pie recipe", 2)


@pytest.mark.native_app
@pytest.mark.parametrize("release_order", input_event_helpers.COPY_RELEASES)
def test_copy_release_order(
    qt_two_entries: NativeAppSession, release_order: tuple[int, ...]
) -> None:
    """Orca announces the copy whether Control or C is released first."""

    input_event_helpers.check_copy(qt_two_entries, release_order)


@pytest.mark.native_app
@pytest.mark.parametrize("release_order", input_event_helpers.PASTE_RELEASES)
def test_paste_release_order(
    qt_two_entries: NativeAppSession, release_order: tuple[int, ...]
) -> None:
    """Orca announces the paste and cleared selection even when C and V overlap."""

    input_event_helpers.check_paste(qt_two_entries, release_order)


@pytest.mark.native_app
def test_overlapping_copy_and_paste(qt_two_entries: NativeAppSession) -> None:
    """Orca announces the paste when Control is pressed again before C is released."""

    input_event_helpers.check_overlapping_copy_and_paste(qt_two_entries)
