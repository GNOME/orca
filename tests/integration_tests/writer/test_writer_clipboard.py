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

"""Tests clipboard commands in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_edit(
    session: NativeAppSession,
    key: int,
    speech: list[str],
    line: str,
    cursor: int,
    selection: tuple[int, int] = (0, 0),
) -> None:
    """Checks the command, resulting text, caret, and selection."""

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
    assert spoken == speech
    text = line + " $l"
    start, end = selection
    mask = "\x00" * start + "\xc0" * (end - start) + "\x00" * (len(text) - end)
    assert brailled[-1] == helpers.BrailleLine(cursor, text, text, mask)


@pytest.mark.native_app
def test_undo_redo_cut(writer: NativeAppSession) -> None:
    """Orca presents the text and selection when cutting, undoing, and redoing a cut."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(writer)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.capture(writer)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT)
    helpers.capture(writer)
    _check_edit(writer, keyboard.KEYSYM_X, ["Cut selection to clipboard."], "Second ", 8)
    _check_edit(
        writer, keyboard.KEYSYM_Z, ["undo", "Selection restored."], "Second line", 12, (7, 11)
    )
    _check_edit(writer, keyboard.KEYSYM_Y, ["redo", "Text unselected."], "Second ", 8)
    _check_edit(writer, keyboard.KEYSYM_V, ["Pasted contents from clipboard."], "Second line", 12)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Writer reports two clipboard changes for one copy, and we announce both.",
    raises=AssertionError,
    strict=True,
)
def test_undo_redo_paste(writer: NativeAppSession) -> None:
    """Orca announces each copy once and presents the pasted word on redo."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    message = "Copied selection to clipboard."
    for modifiers, key in (
        ([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END),
        ([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT),
    ):
        keyboard.press_chord(modifiers, key)
        helpers.capture(writer)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_C)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
        assert spoken == [message]
        assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))
        keyboard.tap_key(keyboard.KEYSYM_HOME)
        helpers.capture(writer)
    _check_edit(
        writer, keyboard.KEYSYM_V, ["Pasted contents from clipboard."], "First First line", 7
    )
    _check_edit(writer, keyboard.KEYSYM_Z, ["undo"], "First line", 1)
    _check_edit(
        writer, keyboard.KEYSYM_Y, ["redo", "Selection restored."], "First First line", 7, (0, 6)
    )
    _check_edit(writer, keyboard.KEYSYM_Z, ["undo", "Text unselected."], "First line", 1)
