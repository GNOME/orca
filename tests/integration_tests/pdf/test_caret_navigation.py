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

"""Tests navigation with Orca controlling the caret."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, pdf_helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_OFFSCREEN_PAGE = pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_PAGE,
)


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_lines_across_pages(pdf: NativeAppSession) -> None:
    """Reads lines across a page break."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Hello world.\n"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["I am a test.\n"],
            helpers.BrailleLine(1, "I am a test.", "I am a test.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Look, a link! In a PDF.\n"],
            helpers.BrailleLine(
                1,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Another one!\n"],
            helpers.BrailleLine(1, "Another one!", "Another one!", "\x40" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["The end."],
            helpers.BrailleLine(1, "The end.", "The end.", "\x00" * 8),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["More pages!\n", "Page 2"],
            helpers.BrailleLine(1, "More pages!", "More pages!", "\x00" * 11),
            helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Here’s a new page.\n"],
            helpers.BrailleLine(1, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["I really like pages."],
            helpers.BrailleLine(1, "I really like pages.", "I really like pages.", "\x00" * 20),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["Here’s a new page.\n"],
            helpers.BrailleLine(1, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["More pages!\n"],
            helpers.BrailleLine(1, "More pages!", "More pages!", "\x00" * 11),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["The end.", "page", "Page 1"],
            helpers.BrailleLine(1, "The end.", "The end.", "\x00" * 8),
            helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["Another one!\n"],
            helpers.BrailleLine(1, "Another one!", "Another one!", "\x40" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["Look, a link! In a PDF.\n"],
            helpers.BrailleLine(
                1,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["I am a test.\n"],
            helpers.BrailleLine(1, "I am a test.", "I am a test.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["Hello world.\n"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            ["Do headings work?\n"],
            helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
        )


@pytest.mark.native_app
def test_characters(pdf: NativeAppSession) -> None:
    """Reads characters with Left and Right."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["o"],
            helpers.BrailleLine(2, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            [" "],
            helpers.BrailleLine(3, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["h"],
            helpers.BrailleLine(4, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["e"],
            helpers.BrailleLine(5, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["h"],
            helpers.BrailleLine(4, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            [" "],
            helpers.BrailleLine(3, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["o"],
            helpers.BrailleLine(2, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["D"],
            helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
        )


@pytest.mark.native_app
def test_words(pdf: NativeAppSession) -> None:
    """Reads words with Ctrl+Left and Ctrl+Right."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Do"],
            helpers.BrailleLine(3, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["headings"],
            helpers.BrailleLine(12, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["work?"],
            helpers.BrailleLine(18, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Hello"],
            helpers.BrailleLine(6, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["world."],
            helpers.BrailleLine(13, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["world."],
            helpers.BrailleLine(7, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Hello"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["work?"],
            helpers.BrailleLine(13, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["headings"],
            helpers.BrailleLine(4, "Do headings work?", "Do headings work?", "\x00" * 17),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Do"],
            helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
        )


@pytest.mark.native_app
def test_line_boundaries(pdf: NativeAppSession) -> None:
    """Presents the line start and end on Home and End."""

    with pdf_helpers.navigation_session(pdf, native=False):
        keyboard.press_chord([], keyboard.KEYSYM_DOWN)
        helpers.capture(pdf)
        for _ in range(4):
            keyboard.press_chord([], keyboard.KEYSYM_RIGHT)
            helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_END,
            [],
            ["blank"],
            helpers.BrailleLine(13, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_HOME,
            [],
            ["H"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_END,
            [],
            ["blank"],
            helpers.BrailleLine(13, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_HOME,
            [],
            ["H"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )


@pytest.mark.native_app
def test_characters_across_lines(pdf: NativeAppSession) -> None:
    """Reads characters across a line break."""

    with pdf_helpers.navigation_session(pdf, native=False):
        keyboard.press_chord([], keyboard.KEYSYM_END)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["H"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["e"],
            helpers.BrailleLine(2, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["l"],
            helpers.BrailleLine(3, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["e"],
            helpers.BrailleLine(2, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["H"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["blank"],
            helpers.BrailleLine(18, "Do headings work?", "Do headings work?", "\x00" * 17),
        )


@pytest.mark.native_app
def test_words_across_lines(pdf: NativeAppSession) -> None:
    """Reads words across a line break."""

    with pdf_helpers.navigation_session(pdf, native=False):
        keyboard.press_chord([], keyboard.KEYSYM_END)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Hello"],
            helpers.BrailleLine(6, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["world."],
            helpers.BrailleLine(13, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["I"],
            helpers.BrailleLine(2, "I am a test.", "I am a test.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["I"],
            helpers.BrailleLine(1, "I am a test.", "I am a test.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["world."],
            helpers.BrailleLine(7, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["Hello"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_characters_across_pages(pdf: NativeAppSession) -> None:
    """Reads characters across a page break."""

    with pdf_helpers.navigation_session(pdf, native=False):
        for _ in range(5):
            keyboard.press_chord([], keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        keyboard.press_chord([], keyboard.KEYSYM_END)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["M", "Page 2"],
            helpers.BrailleLine(1, "More pages!", "More pages!", "\x00" * 11),
            helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["o"],
            helpers.BrailleLine(2, "More pages!", "More pages!", "\x00" * 11),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["r"],
            helpers.BrailleLine(3, "More pages!", "More pages!", "\x00" * 11),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["o"],
            helpers.BrailleLine(2, "More pages!", "More pages!", "\x00" * 11),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["M"],
            helpers.BrailleLine(1, "More pages!", "More pages!", "\x00" * 11),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            [".", "Page 1"],
            helpers.BrailleLine(8, "The end.", "The end.", "\x00" * 8),
            helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_atril(),
    strict=True,
    raises=AssertionError,
    reason=(
        "Atril page accessibles return index -1, preventing word navigation between pages: "
        "https://github.com/mate-desktop/atril/issues/732"
    ),
)
@_OFFSCREEN_PAGE
def test_words_to_next_page(pdf: NativeAppSession) -> None:
    """Reads words across a page break."""

    with pdf_helpers.navigation_session(pdf, native=False):
        for _ in range(5):
            keyboard.press_chord([], keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        keyboard.press_chord([], keyboard.KEYSYM_HOME)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["The"],
            helpers.BrailleLine(4, "The end.", "The end.", "\x00" * 8),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["end."],
            helpers.BrailleLine(9, "The end.", "The end.", "\x00" * 8),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["More", "Page 2"],
            helpers.BrailleLine(5, "More pages!", "More pages!", "\x00" * 11),
            helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
        )


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_unicode(pdf: NativeAppSession) -> None:
    """Reads through a curly apostrophe."""

    with pdf_helpers.navigation_session(pdf, native=False):
        for _ in range(7):
            keyboard.press_chord([], keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        keyboard.press_chord([], keyboard.KEYSYM_HOME)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["e"],
            helpers.BrailleLine(2, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["r"],
            helpers.BrailleLine(3, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["e"],
            helpers.BrailleLine(4, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["’"],
            helpers.BrailleLine(5, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["s"],
            helpers.BrailleLine(6, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            [" "],
            helpers.BrailleLine(7, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["s"],
            helpers.BrailleLine(6, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["’"],
            helpers.BrailleLine(5, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["e"],
            helpers.BrailleLine(4, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["r"],
            helpers.BrailleLine(3, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["e"],
            helpers.BrailleLine(2, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["H"],
            helpers.BrailleLine(1, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_LINKS,
)
def test_links(pdf: NativeAppSession) -> None:
    """Reads linked text and marks the link in braille."""

    check_link = partial(pdf_helpers.assert_navigation, check_link=True)
    with pdf_helpers.navigation_session(pdf, native=False):
        for _ in range(3):
            keyboard.press_chord([], keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        keyboard.press_chord([], keyboard.KEYSYM_HOME)
        helpers.capture(pdf)
        for _ in range(7):
            keyboard.press_chord([], keyboard.KEYSYM_RIGHT)
            helpers.capture(pdf)
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["l"],
            helpers.BrailleLine(
                9,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["i"],
            helpers.BrailleLine(
                10,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["n"],
            helpers.BrailleLine(
                11,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["k"],
            helpers.BrailleLine(
                12,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["!"],
            helpers.BrailleLine(
                13,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            [" "],
            helpers.BrailleLine(
                14,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["I"],
            helpers.BrailleLine(
                15,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            [" "],
            helpers.BrailleLine(
                14,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["!"],
            helpers.BrailleLine(
                13,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["k"],
            helpers.BrailleLine(
                12,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["n"],
            helpers.BrailleLine(
                11,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["i"],
            helpers.BrailleLine(
                10,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["l"],
            helpers.BrailleLine(
                9,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
        check_link(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            [" "],
            helpers.BrailleLine(
                8,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )


@pytest.mark.native_app
def test_start_boundary(pdf: NativeAppSession) -> None:
    """Stays silent when moving backward at the document start."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            [],
            None,
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_UP,
            [],
            [],
            None,
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            [],
            None,
        )


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_end_boundary(pdf: NativeAppSession) -> None:
    """Presents caret movement at the document end."""

    with pdf_helpers.navigation_session(pdf, native=False, bottom=True):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            [],
            helpers.BrailleLine(21, "I really like pages.", "I really like pages.", "\x00" * 20),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            [],
            None,
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [keyboard.KEYSYM_CONTROL_L],
            ["pages."],
            helpers.BrailleLine(21, "I really like pages.", "I really like pages.", "\x00" * 20),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [],
            ["."],
            helpers.BrailleLine(20, "I really like pages.", "I really like pages.", "\x00" * 20),
        )


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_file_boundaries(pdf: NativeAppSession) -> None:
    """Reads the last and first lines on Ctrl+End and Ctrl+Home."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_END,
            [keyboard.KEYSYM_CONTROL_L],
            ["I really like pages.", "Page 2"],
            helpers.BrailleLine(21, "I really like pages.", "I really like pages.", "\x00" * 20),
            helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_HOME,
            [keyboard.KEYSYM_CONTROL_L],
            ["Do headings work?\n", "Page 1"],
            helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
            helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_END,
            [keyboard.KEYSYM_CONTROL_L],
            ["I really like pages.", "Page 2"],
            helpers.BrailleLine(21, "I really like pages.", "I really like pages.", "\x00" * 20),
            helpers.BrailleLine(0, "Page 2", "Page 2", "\x00" * 6),
        )
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_HOME,
            [keyboard.KEYSYM_CONTROL_L],
            ["Do headings work?\n", "Page 1"],
            helpers.BrailleLine(1, "Do headings work?", "Do headings work?", "\x00" * 17),
            helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_atril(),
    strict=True,
    raises=AssertionError,
    reason=(
        "Atril returns the whole page and bounds (-1, -1) at the text end offset: "
        "https://github.com/mate-desktop/atril/issues/731"
    ),
)
@_OFFSCREEN_PAGE
def test_character_to_document_end(pdf: NativeAppSession) -> None:
    """Checks moving from the final character to the document end."""

    with pdf_helpers.navigation_session(pdf, native=False, bottom=True):
        keyboard.press_chord([], keyboard.KEYSYM_LEFT)
        helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_RIGHT,
            [],
            ["blank"],
            helpers.BrailleLine(21, "I really like pages.", "I really like pages.", "\x00" * 20),
        )


@pytest.mark.native_app
@_OFFSCREEN_PAGE
def test_word_to_previous_page(pdf: NativeAppSession) -> None:
    """Checks backward word navigation across the page boundary."""

    with pdf_helpers.navigation_session(pdf, native=False):
        for _ in range(6):
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_LEFT,
            [keyboard.KEYSYM_CONTROL_L],
            ["end.", "Page 1"],
            helpers.BrailleLine(5, "The end.", "The end.", "\x00" * 8),
            helpers.BrailleLine(0, "Page 1", "Page 1", "\x00" * 6),
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_CARET,
)
def test_toggle_caret_navigation(pdf: NativeAppSession) -> None:
    """Checks that native and Orca navigation resume from the same caret."""

    with pdf_helpers.navigation_session(pdf, native=False):
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Hello world.\n"],
            helpers.BrailleLine(1, "Hello world.", "Hello world.", "\x00" * 12),
        )
        pdf.orca.press_orca_key(keyboard.KEYSYM_F12)
        try:
            assert helpers.capture(pdf)[0] == ["The application is controlling the caret."]
            pdf_helpers.assert_navigation(
                pdf,
                keyboard.KEYSYM_DOWN,
                [],
                ["I am a test.\n"],
                helpers.BrailleLine(1, "I am a test.", "I am a test.", "\x00" * 12),
            )
        finally:
            pdf.orca.press_orca_key(keyboard.KEYSYM_F12)
            assert helpers.capture(pdf)[0] == ["The screen reader is controlling the caret."]
        pdf_helpers.assert_navigation(
            pdf,
            keyboard.KEYSYM_DOWN,
            [],
            ["Look, a link! In a PDF.\n"],
            helpers.BrailleLine(
                1,
                "Look, a link! In a PDF.",
                "Look, a link! In a PDF.",
                "\x00" * 8 + "\x40" * 4 + "\x00" * 11,
            ),
        )
