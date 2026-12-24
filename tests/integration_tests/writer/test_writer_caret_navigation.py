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

# pylint: disable=too-many-arguments
"""Tests reading a LibreOffice Writer document."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_key(
    session: NativeAppSession,
    key: int,
    speech: str,
    line: str,
    *,
    control: bool = False,
    cursor: int | None = None,
) -> None:
    if control:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], key)
    else:
        keyboard.tap_key(key)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
    assert spoken == [speech]
    assert brailled[-1].full == line + " $l"
    if cursor is not None:
        assert brailled[-1].cursor_cell == cursor


@pytest.fixture(params=("focus", "browse"), name="writer_mode")
def _writer_mode(writer: NativeAppSession, request: pytest.FixtureRequest) -> str:
    """Switches Writer to the requested reading mode."""

    # Allow time for the release so the next Orca+A doesn't enable sticky focus mode.
    writer.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(writer, quiescence=0.25)[0] == ["Browse mode"]
    if request.param == "focus":
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Focus mode"]
    return request.param


@pytest.mark.native_app
@pytest.mark.usefixtures("writer_mode")
def test_read_paragraphs(writer: NativeAppSession) -> None:
    """Reads the next paragraph and returns to the first."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    _check_key(writer, keyboard.KEYSYM_DOWN, "Second line", "Second line")
    _check_key(writer, keyboard.KEYSYM_UP, "First line", "First line")


@pytest.mark.native_app
@pytest.mark.usefixtures("writer_mode")
def test_read_characters(writer: NativeAppSession) -> None:
    """Reads the next character and returns the braille cursor to the first character."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    for key, letter, cursor in (
        (keyboard.KEYSYM_RIGHT, "i", 2),
        (keyboard.KEYSYM_LEFT, "F", 1),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
        assert spoken == [letter]
        assert brailled[-1].full == "First line $l"
        assert brailled[-1].cursor_cell == cursor


@pytest.mark.native_app
def test_read_words_across_paragraphs(writer: NativeAppSession, writer_mode: str) -> None:
    """Reads words forward and backward across a paragraph boundary."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    if writer_mode == "browse":
        _check_key(writer, keyboard.KEYSYM_RIGHT, "First", "First line", control=True)
    _check_key(writer, keyboard.KEYSYM_RIGHT, "line", "First line", control=True)
    if writer_mode == "focus":
        _check_key(writer, keyboard.KEYSYM_RIGHT, "blank", "First line", control=True)
    _check_key(writer, keyboard.KEYSYM_RIGHT, "Second", "Second line", control=True)
    if writer_mode == "browse":
        _check_key(writer, keyboard.KEYSYM_LEFT, "Second", "Second line", control=True, cursor=1)
    else:
        _check_key(writer, keyboard.KEYSYM_LEFT, "line", "First line", control=True, cursor=11)
    _check_key(writer, keyboard.KEYSYM_LEFT, "line", "First line", control=True, cursor=7)
    _check_key(writer, keyboard.KEYSYM_LEFT, "First", "First line", control=True, cursor=1)


@pytest.mark.native_app
def test_return_to_open_document(writer: NativeAppSession, writer_directory: Path) -> None:
    """Resumes reading at the original paragraph when the second document closes."""

    other = writer_directory / "another.rtf"
    other.write_text(r"{\rtf1\ansi Four\par Five\par Six}")
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_bottom(writer)
    helpers.move_to_top(writer)
    writer.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(writer)[0] == ["Browse mode"]
    _check_key(writer, keyboard.KEYSYM_DOWN, "Second line", "Second line")

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_O)
    helpers.focus_window("Open")
    helpers.capture(writer, wait_async=True)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_L)
    helpers.capture(writer)
    for char in other.name:
        keyboard.tap_key(ord(char))
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.focus_window(other.name)
    writer.reader.wait_for_braille("Four $l", timeout=10)
    helpers.capture(writer)
    _check_key(writer, keyboard.KEYSYM_DOWN, "Five", "Five")

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_W)
    helpers.focus_window("Example.rtf")
    writer.reader.wait_for_braille("Second line $l", timeout=10)
    helpers.capture(writer)
    _check_key(writer, keyboard.KEYSYM_DOWN, "Third line", "Third line")
    _check_key(writer, keyboard.KEYSYM_UP, "Second line", "Second line")


@pytest.mark.native_app
def test_select_character(writer: NativeAppSession, writer_mode: str) -> None:
    """Selects and unselects the first character and reports the selection."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("CaretNavigator", "SelectionEnabled", True)
    helpers.move_to_top(writer)
    for key, change, cursor, mask, selection in (
        (keyboard.KEYSYM_RIGHT, "selected", 2, "\xc0", "Selected text is:  F"),
        (keyboard.KEYSYM_LEFT, "unselected", 1, "\x00", "No selected text."),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
        assert spoken == ["F", change]
        assert brailled[-1] == helpers.BrailleLine(
            cursor, "First line $l", "First line $l", mask + "\x00" * 12
        )
        assert helpers.say_selection(writer) == [selection]

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(writer, wait_async=True)[0] == ["F", "selected"]
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(writer, wait_async=True)
    letter, cursor = ("r", 3) if writer_mode == "focus" else ("i", 2)
    assert spoken == ["Text unselected.", letter]
    assert brailled[-1] == helpers.BrailleLine(
        cursor, "First line $l", "First line $l", "\x00" * 13
    )


@pytest.mark.native_app
def test_select_across_paragraphs(writer: NativeAppSession, writer_mode: str) -> None:
    """Extends the selection across two paragraphs and shrinks it back to the first."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("CaretNavigator", "SelectionEnabled", True)
    helpers.move_to_top(writer)
    for key, paragraph, change, line, selected in (
        (keyboard.KEYSYM_DOWN, "First line", "selected", "Second line", "First line"),
        (keyboard.KEYSYM_DOWN, "Second line", "selected", "Third line", "First line Second line"),
        (keyboard.KEYSYM_UP, "Second line", "unselected", "Second line", "First line"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
        selection = helpers.say_selection(writer)
        if (
            writer_mode == "browse"
            and selected == "First line Second line"
            and selection == ["Selected text is:  Second line"]
        ):
            pytest.xfail("Writer replaces the first paragraph selection (tdf#173972)")
        assert selection == [f"Selected text is:  {selected}"]
        assert spoken == [paragraph, change]
        assert brailled[-1].full == line + " $l"


@pytest.mark.native_app
@pytest.mark.usefixtures("writer_mode")
def test_document_endpoints(writer: NativeAppSession) -> None:
    """Reads the final and first paragraphs when jumping to the document endpoints."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    _check_key(writer, keyboard.KEYSYM_END, "Third line", "Third line", control=True, cursor=11)
    _check_key(writer, keyboard.KEYSYM_HOME, "First line", "First line", control=True, cursor=1)


@pytest.mark.native_app
@pytest.mark.usefixtures("writer_mode")
@pytest.mark.parametrize("writer_for_file", ["field-notes.fodt"], indirect=True)
def test_wrapped_line_and_word_navigation(writer: NativeAppSession) -> None:
    """Reads wrapped and blank lines, line endpoints, and words before the wrap."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    first = "The garden path follows the stone wall "
    second = "before turning toward the gate."
    for key, speech, line, cursor in (
        (keyboard.KEYSYM_DOWN, first, first, 1),
        (keyboard.KEYSYM_DOWN, second, second, 1),
        (keyboard.KEYSYM_DOWN, "blank", "", 1),
        (keyboard.KEYSYM_UP, second, second, 1),
        (keyboard.KEYSYM_END, "blank", second, len(second) + 1),
        (keyboard.KEYSYM_HOME, "b", second, 1),
    ):
        _check_key(writer, key, speech, line, cursor=cursor)
    _check_key(writer, keyboard.KEYSYM_LEFT, "wall", first, control=True)
    _check_key(writer, keyboard.KEYSYM_LEFT, "stone", first, control=True)


@pytest.mark.native_app
def test_select_word_and_line(writer: NativeAppSession, writer_mode: str) -> None:
    """Reports the selection as it grows to the line end and shrinks to the start."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    writer.orca.set("CaretNavigator", "SelectionEnabled", True)
    helpers.move_to_top(writer)
    shift = keyboard.KEYSYM_SHIFT_L
    first = "First " if writer_mode == "focus" else "First"
    for modifiers, key, speech, selected in (
        ([keyboard.KEYSYM_CONTROL_L, shift], keyboard.KEYSYM_RIGHT, [first, "selected"], first),
        ([shift], keyboard.KEYSYM_END, ["line", "selected"], "First line"),
        ([shift], keyboard.KEYSYM_HOME, ["First line", "unselected"], ""),
    ):
        keyboard.press_chord(modifiers, key)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.2)
        assert spoken == speech
        line = "First line $l"
        mask = "\xc0" * len(selected) + "\x00" * (len(line) - len(selected))
        assert brailled[-1] == helpers.BrailleLine(len(selected) + 1, line, line, mask)
        reported = f"Selected text is:  {selected}" if selected else "No selected text."
        assert helpers.say_selection(writer) == [reported]


@pytest.mark.native_app
def test_reopen_context_menu(writer: NativeAppSession) -> None:
    """Announces the context menu each time it opens and the paragraph after Escape."""

    helpers.move_to_top(writer)
    spoken, brailled = helpers.check_context_menu_reopening(writer, ["menu"], "menu")
    assert spoken == ["Example.rtf \u2014 LibreOffice Writer", "Focus mode", "First line"]
    text = "First line $l"
    assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))


@pytest.mark.native_app
def test_move_by_paragraph(writer: NativeAppSession) -> None:
    """Reads the next and previous paragraph."""

    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    for key, text in (
        (keyboard.KEYSYM_DOWN, "Second line"),
        (keyboard.KEYSYM_DOWN, "Third line"),
        (keyboard.KEYSYM_UP, "Second line"),
    ):
        _check_key(writer, key, text, text, control=True, cursor=1)
