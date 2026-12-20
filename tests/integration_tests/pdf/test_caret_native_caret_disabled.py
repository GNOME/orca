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
"""Tests navigation and selection with the PDF viewer's native caret disabled."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import caret_selection_helpers as commands
from tests.integration_tests import helpers, pdf_helpers, version_helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.fixture(name="native_caret_disabled")
def _native_caret_disabled(pdf: NativeAppSession) -> Iterator[NativeAppSession]:
    """Disables the viewer's native caret."""

    keyboard.tap_key(keyboard.KEYSYM_F7)
    helpers.capture(pdf)
    try:
        with pdf_helpers.selection_session(pdf, native=False):
            yield pdf
    finally:
        keyboard.tap_key(keyboard.KEYSYM_F7)
        helpers.capture(pdf)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "forward,backward,modifiers,spoken,reverse_spoken,brailled",
    [
        (
            keyboard.KEYSYM_RIGHT,
            keyboard.KEYSYM_LEFT,
            [],
            ["o"],
            ["D"],
            helpers.BrailleLine(2, "Do headings work?", "Do headings work?", "\x00" * 17),
        ),
        (
            keyboard.KEYSYM_RIGHT,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Do"],
            ["Do"],
            helpers.BrailleLine(3, "Do headings work?", "Do headings work?", "\x00" * 17),
        ),
        (
            keyboard.KEYSYM_DOWN,
            keyboard.KEYSYM_UP,
            [],
            ["Hello world.\n"],
            ["Do headings work?\n"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        ),
    ],
    ids=["character", "word", "line"],
)
def test_navigation(
    native_caret_disabled: NativeAppSession,
    forward: int,
    backward: int,
    modifiers: list[int],
    spoken: list[str],
    reverse_spoken: list[str],
    brailled: helpers.BrailleLine,
) -> None:
    """Checks forward and reverse movement without a native caret or selection."""

    session = native_caret_disabled
    pdf_helpers.assert_navigation(
        session,
        forward,
        modifiers,
        spoken,
        brailled,
    )
    pdf_helpers.assert_navigation(
        session,
        backward,
        modifiers,
        reverse_spoken,
        helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_PAGE,
)
def test_navigation_between_pages(native_caret_disabled: NativeAppSession) -> None:
    """Checks crossing a page boundary in both directions without the native caret."""

    session = native_caret_disabled
    for spoken, text, mask in (
        ("Hello world.\n", "Hello world.", "\x00" * 12),
        ("I am a test.\n", "I am a test.", "\x00" * 12),
        (
            "Look, a link link! In a PDF.\n",
            "Look, a link! In a PDF.",
            "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
        ),
        ("Another one! link\n", "Another one!", "\x40" * 12),
        ("The end.", "The end.", "\x00" * 8),
    ):
        pdf_helpers.assert_navigation(
            session,
            keyboard.KEYSYM_DOWN,
            [],
            [spoken],
            helpers.BrailleLine(1, text, text, mask),
        )
    pdf_helpers.assert_navigation(
        session,
        keyboard.KEYSYM_DOWN,
        [],
        ["More pages!\n", "Page 2"],
        helpers.BrailleLine(1, "More pages!", "More pages!", "\x00" * 11),
        helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
    )
    pdf_helpers.assert_navigation(
        session,
        keyboard.KEYSYM_UP,
        [],
        ["The end.", "page", "Page 1"],
        helpers.BrailleLine(1, "The end.", "The end.", "\x00" * 8),
        helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "forward,backward,steps,selected_text",
    [
        (
            commands.NEXT_CHARACTER,
            commands.PREVIOUS_CHARACTER,
            [
                (
                    ["D", "selected"],
                    helpers.BrailleLine(
                        2, "Do headings work?", "Do headings work?", "\xc0" + "\x00" * 16
                    ),
                    1,
                ),
                (
                    ["o", "selected"],
                    helpers.BrailleLine(
                        3, "Do headings work?", "Do headings work?", "\xc0" * 2 + "\x00" * 15
                    ),
                    2,
                ),
                (
                    ["o", "unselected"],
                    helpers.BrailleLine(
                        2, "Do headings work?", "Do headings work?", "\xc0" + "\x00" * 16
                    ),
                    1,
                ),
            ],
            "D",
        ),
        (
            commands.NEXT_WORD,
            commands.PREVIOUS_WORD,
            [
                (
                    ["Do", "selected"],
                    helpers.BrailleLine(
                        3, "Do headings work?", "Do headings work?", "\xc0" * 2 + "\x00" * 15
                    ),
                    2,
                ),
                (
                    ["headings", "selected"],
                    helpers.BrailleLine(
                        12, "Do headings work?", "Do headings work?", "\xc0" * 11 + "\x00" * 6
                    ),
                    11,
                ),
                (
                    ["headings", "unselected"],
                    helpers.BrailleLine(
                        4, "Do headings work?", "Do headings work?", "\xc0" * 3 + "\x00" * 14
                    ),
                    3,
                ),
            ],
            "Do ",
        ),
        (
            commands.NEXT_LINE,
            commands.PREVIOUS_LINE,
            [
                (
                    ["Do headings work?", "selected"],
                    helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
                    17,
                ),
                (
                    ["Hello world.", "selected"],
                    helpers.BrailleLine(1, "I am a test.", "I am a test.", "\x00" * 12),
                    30,
                ),
                (
                    ["Hello world.", "unselected"],
                    helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
                    17,
                ),
            ],
            "Do headings work?",
        ),
    ],
    ids=["character", "word", "line"],
)
@version_helpers.requires_atril_version(1, 28, 7)
def test_selection(
    native_caret_disabled: NativeAppSession,
    forward: str,
    backward: str,
    steps: list[tuple[list[str], helpers.BrailleLine, int]],
    selected_text: str,
) -> None:
    """Checks extending, shrinking, and querying selection without the native caret."""

    session = native_caret_disabled
    for command, (spoken, brailled, end) in zip((forward, forward, backward), steps, strict=True):
        pdf_helpers.assert_step(session, command, spoken, brailled, ([(0, end)], []), native=False)
    assert helpers.say_selection(session) == [f"Selected text is:  {selected_text}"]
