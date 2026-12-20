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
"""Navigation and selection helpers for the two-page PDF."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

import pytest

from . import caret_selection_helpers as commands
from . import helpers
from .apps import pdf_viewer
from .harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .orca_fixtures import NativeAppSession

FIRST_PAGE = (
    "Do headings work?\nHello world.\nI am a test.\nLook, a link! In a PDF.\nAnother one!\nThe end."
)
SECOND_PAGE = "More pages!\nHere’s a new page.\nI really like pages."


PAPERS_CARET = (
    "Papers cannot set the accessible caret or selection: "
    "https://gitlab.gnome.org/GNOME/papers/-/issues/731"
)
PAPERS_PAGE = "Papers omits offscreen pages (https://gitlab.gnome.org/GNOME/papers/-/issues/741)"
PAPERS_LINKS = (
    "Papers does not implement hypertext or expose links as children: "
    "https://gitlab.gnome.org/GNOME/papers/-/work_items/800"
)


@contextmanager
def navigation_session(
    session: NativeAppSession, *, native: bool, bottom: bool = False, clear_selection: bool = False
) -> Iterator[None]:
    """Positions the caret, starting and finishing with Orca navigation enabled."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "LinkIndicator", "dot7")
    session.orca.set("CaretNavigator", "SelectionEnabled", True)
    if clear_selection:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    helpers.move_to_top(session)
    if bottom:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
        helpers.capture(session)
    if native:
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        assert helpers.capture(session)[0] == ["The application is controlling the caret."]
        # Orca cannot position the native caret in Papers. This PDF has nine lines
        # and a page-end position. Traverse it once to establish either endpoint.
        keyboard.tap_key(keyboard.KEYSYM_DOWN if bottom else keyboard.KEYSYM_UP, click_count=11)
        helpers.capture(session, wait_async=True, quiescence=0.2)
        keys = (
            (keyboard.KEYSYM_HOME, keyboard.KEYSYM_END)
            if bottom
            else (keyboard.KEYSYM_END, keyboard.KEYSYM_HOME)
        )
        for key in keys:
            keyboard.tap_key(key)
            helpers.capture(session)
    try:
        yield
    finally:
        if native:
            session.orca.press_orca_key(keyboard.KEYSYM_F12)
            assert helpers.capture(session)[0] == ["The screen reader is controlling the caret."]


@contextmanager
def selection_session(
    session: NativeAppSession, *, native: bool, bottom: bool = False
) -> Iterator[None]:
    """Collapses the selection and moves to the document start or end."""

    with navigation_session(session, native=native, bottom=bottom, clear_selection=True):
        yield


def display_second_page(session: NativeAppSession) -> None:
    """Moves the native caret to page two."""

    with navigation_session(session, native=True):
        for _ in range(6):
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            helpers.capture(session, wait_async=True, quiescence=0.2)


def press_selection_key(command: str) -> None:
    """Presses the keys for a selection command."""

    key, control = {
        commands.NEXT_CHARACTER: (keyboard.KEYSYM_RIGHT, False),
        commands.PREVIOUS_CHARACTER: (keyboard.KEYSYM_LEFT, False),
        commands.NEXT_WORD: (keyboard.KEYSYM_RIGHT, True),
        commands.PREVIOUS_WORD: (keyboard.KEYSYM_LEFT, True),
        commands.NEXT_LINE: (keyboard.KEYSYM_DOWN, False),
        commands.PREVIOUS_LINE: (keyboard.KEYSYM_UP, False),
        commands.START_OF_LINE: (keyboard.KEYSYM_HOME, False),
        commands.END_OF_LINE: (keyboard.KEYSYM_END, False),
        commands.START_OF_FILE: (keyboard.KEYSYM_HOME, True),
        commands.END_OF_FILE: (keyboard.KEYSYM_END, True),
    }[command]
    modifiers = [keyboard.KEYSYM_SHIFT_L]
    if control:
        modifiers.insert(0, keyboard.KEYSYM_CONTROL_L)
    keyboard.press_chord(modifiers, key)


def assert_step(
    session: NativeAppSession,
    command: str,
    spoken: list[str],
    brailled: helpers.BrailleLine | None,
    ranges: tuple[list[tuple[int, int]], ...],
    *,
    native: bool,
    notify_user: bool = True,
) -> None:
    """Checks the selection announcement, braille, and selected text after one command."""
    if notify_user:
        press_selection_key(command)
    else:
        session.orca.select_with_caret_navigator(command, notify_user=False)
    actual_speech, actual_braille = helpers.capture(session)
    missing_selection = (
        pdf_viewer.is_papers()
        and not native
        and not actual_speech
        and all(not line.mask or "\xc0" not in line.mask for line in actual_braille)
        and bool(spoken or brailled)
    )
    # Cross-page reporting is checked independently in test_say_selection_includes_both_pages.
    if not all(ranges) or missing_selection:
        reported = helpers.say_selection(session)
        if missing_selection and reported == ["No selected text."]:
            pytest.xfail(PAPERS_CARET)
        selected = " ".join(
            text[start:end]
            for text, selections in zip((FIRST_PAGE, SECOND_PAGE), ranges, strict=True)
            for start, end in selections
        )
        expected = [f"Selected text is:  {selected}"] if selected else ["No selected text."]
        assert reported == expected, (command, reported, expected, actual_speech, actual_braille)
    expected_speech, brailled = _viewer_presentation(spoken, brailled)
    assert actual_speech == expected_speech, (command, actual_speech, expected_speech)
    actual_line = actual_braille[-1] if actual_braille else None
    assert actual_line == brailled, (command, actual_line, brailled)


def _viewer_presentation(
    spoken: list[str] | None, line: helpers.BrailleLine | None
) -> tuple[list[str] | None, helpers.BrailleLine | None]:
    """Adjusts expected speech and braille for plain-text links in Papers."""

    if pdf_viewer.is_papers():
        if spoken:
            spoken = [
                s.replace("link link!", "link!").replace("Another one! link", "Another one!")
                for s in spoken
            ]
        if line and line.mask and "\x40" in line.mask:
            line = line._replace(mask=line.mask.replace("\x40", "\x00"))
    return spoken, line


def assert_navigation(
    session: NativeAppSession,
    key: int,
    modifiers: list[int],
    spoken: list[str] | None,
    brailled: helpers.BrailleLine | None,
    message: helpers.BrailleLine | None = None,
    *,
    wait_async: bool = False,
    check_link: bool = False,
) -> None:
    """Checks speech and braille after navigation."""

    keyboard.press_chord(modifiers, key)
    actual_speech, actual_braille = helpers.capture(session, wait_async=wait_async)
    if not check_link:
        spoken, brailled = _viewer_presentation(spoken, brailled)
    if spoken is not None:
        assert actual_speech == spoken, (actual_speech, spoken)
    if message is not None:
        assert brailled in actual_braille, (actual_braille, brailled)
    actual_line = actual_braille[-1] if actual_braille else None
    expected_line = message if message is not None else brailled
    assert actual_line == expected_line, (actual_line, expected_line)
