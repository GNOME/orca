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

"""Tests selection onto a previously undisplayed page."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import caret_selection_helpers as commands
from tests.integration_tests import helpers, pdf_helpers, version_helpers
from tests.integration_tests.apps import pdf_viewer

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.xfail(
    pdf_viewer.is_atril(),
    strict=True,
    raises=AssertionError,
    reason=(
        "Atril reports selection bounds (-1, -1) for a page that is not displayed: "
        "https://github.com/mate-desktop/atril/issues/734"
    ),
)
@version_helpers.requires_atril_version(1, 28, 7)
@pytest.mark.xfail(
    pdf_viewer.is_papers(),
    strict=True,
    raises=AssertionError,
    reason=pdf_helpers.PAPERS_CARET,
)
def test_selection_on_unvisited_page(pdf: NativeAppSession) -> None:
    """Retains the first page and selects text on the previously undisplayed second page."""

    # This file owns a fresh session: no earlier test can have rendered page two.
    with pdf_helpers.selection_session(pdf, native=False):
        for _ in range(6):
            pdf_helpers.press_selection_key(commands.NEXT_LINE)
            helpers.capture(pdf)
        assert helpers.say_selection(pdf) == [f"Selected text is:  {pdf_helpers.FIRST_PAGE}"]
        pdf_helpers.assert_step(
            pdf,
            commands.NEXT_LINE,
            ["More pages!", "selected"],
            helpers.BrailleLine(1, "Here’s a new page.", "Here’s a new page.", "\x00" * 18),
            ([(0, len(pdf_helpers.FIRST_PAGE))], [(0, 11)]),
            native=False,
        )
