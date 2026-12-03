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

"""Tests selection across PDF page boundaries."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import caret_selection_helpers as commands
from tests.integration_tests import helpers, pdf_helpers, version_helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

# Confirmed directly through AT-SPI on Atril 1.28.7, without Orca.
# Both pages are present in their parent but return -1 for get_index_in_parent().
_INDEX_BUG = pytest.mark.xfail(
    pdf_viewer.is_atril(),
    strict=True,
    raises=AssertionError,
    reason=(
        "Atril pages return index-in-parent -1, breaking cross-page selection: "
        "https://github.com/mate-desktop/atril/issues/732"
    ),
)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "native",
    [
        True,
        pytest.param(
            False,
            marks=[
                version_helpers.requires_atril_version(1, 28, 7),
                pytest.mark.xfail(
                    pdf_viewer.is_papers(),
                    strict=True,
                    raises=AssertionError,
                    reason=pdf_helpers.PAPERS_CARET,
                ),
            ],
        ),
    ],
    ids=["native", "orca"],
)
@_INDEX_BUG
def test_say_selection_includes_both_pages(pdf: NativeAppSession, native: bool) -> None:
    """Reports the complete selection, including the first page."""

    with pdf_helpers.selection_session(pdf, native=False):
        pdf_helpers.display_second_page(pdf)
    with pdf_helpers.selection_session(pdf, native=native):
        if native:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
        else:
            pdf_helpers.press_selection_key(commands.END_OF_FILE)
        helpers.capture(pdf)
        assert helpers.say_selection(pdf) == [
            f"Selected text is:  {pdf_helpers.FIRST_PAGE} {pdf_helpers.SECOND_PAGE}"
        ]


@pytest.mark.native_app
@pytest.mark.parametrize("backward", [False, True], ids=["forward", "backward"])
@_INDEX_BUG
@version_helpers.requires_atril_version(1, 28, 7)
def test_line_unselection_after_crossing_pages(pdf: NativeAppSession, backward: bool) -> None:
    """Announces the line removed when shrinking a selection across a page boundary."""

    with pdf_helpers.selection_session(pdf, native=False):
        pdf_helpers.display_second_page(pdf)
        helpers.move_to_top(pdf)
        if backward:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
            helpers.capture(pdf)
        extend = commands.PREVIOUS_LINE if backward else commands.NEXT_LINE
        shrink = commands.NEXT_LINE if backward else commands.PREVIOUS_LINE
        for _ in range(9):
            pdf_helpers.press_selection_key(extend)
            helpers.capture(pdf)
        for _ in range(6 if backward else 3):
            pdf_helpers.press_selection_key(shrink)
            helpers.capture(pdf)
        if backward:
            pdf_helpers.assert_step(
                pdf,
                shrink,
                ["More pages!", "unselected"],
                helpers.BrailleLine(1, "Here’s a new page.", "Here’s a new page.", "\xc0" * 18),
                ([], [(12, 51)]),
                native=False,
            )
        else:
            pdf_helpers.assert_step(
                pdf,
                shrink,
                ["The end.", "unselected"],
                helpers.BrailleLine(1, "The end.", "The end.", "\x00" * 8),
                ([(0, 80)], []),
                native=False,
            )


@pytest.mark.native_app
@_INDEX_BUG
@version_helpers.requires_atril_version(1, 28, 7)
@pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_CARET,
)
def test_word_selection_crosses_page_boundary(pdf: NativeAppSession) -> None:
    """Extends a selection from the last word on page one into page two."""

    with pdf_helpers.selection_session(pdf, native=False):
        pdf_helpers.display_second_page(pdf)
        helpers.move_to_top(pdf)
        for _ in range(5):
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            helpers.capture(pdf)
        for _ in range(2):
            pdf_helpers.press_selection_key(commands.NEXT_WORD)
            helpers.capture(pdf)
        assert helpers.say_selection(pdf) == ["Selected text is:  The end."]
        pdf_helpers.assert_step(
            pdf,
            commands.NEXT_WORD,
            ["More", "selected"],
            helpers.BrailleLine(5, "More pages!", "More pages!", "\xc0" * 4 + "\x00" * 7),
            ([(81, 89)], [(0, 4)]),
            native=False,
        )
