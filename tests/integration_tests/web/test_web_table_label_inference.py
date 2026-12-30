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

"""Tests table-header label inference for unlabeled controls."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_ACCOUNT = helpers.BrailleLine(
    16, "Account Current $l", "Account Current $l", "\x00" * 8 + "\xc0" * 7 + "\x00" * 3
)
_EDITABLE = helpers.BrailleLine(9, "Editable $l", "Editable $l", "\xc0" * 8 + "\x00" * 3)
_EARLY = helpers.BrailleLine(6, "Early $l", "Early $l", "\xc0" * 5 + "\x00" * 3)
_LATE = helpers.BrailleLine(5, "Late $l", "Late $l", "\xc0" * 4 + "\x00" * 3)


@pytest.mark.native_app
def test_table_header_labels_on_tab(web_table_label_inference: BrowserSession) -> None:
    """Uses the correct header column and rejects editable headers and mixed controls."""

    session = web_table_label_inference
    helpers.reset_web_state(session)

    # The preceding row contains controls, so the label must come from the first row.
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        [
            "table with 3 rows 2 columns",
            "row 3",
            "column 2",
            "Account",
            "entry",
            "Current",
            "selected",
            "Focus mode",
        ],
        [_ACCOUNT, helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10)],
    )

    forward = (
        (
            [
                "leaving table.",
                "table with 3 rows 2 columns",
                "row 3",
                "column 2",
                "entry",
                "Editable",
                "selected",
            ],
            _EDITABLE,
        ),
        (
            [
                "leaving table.",
                "table with 3 rows 1 column",
                "row 3",
                "column 1",
                "entry",
                "Early",
                "selected",
            ],
            _EARLY,
        ),
        (
            [
                "leaving table.",
                "table with 4 rows 1 column",
                "row 3",
                "column 1",
                "entry",
                "Late",
                "selected",
            ],
            _LATE,
        ),
    )
    for expected_speech, expected_braille in forward:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected_speech
        assert brailled[-1] == expected_braille

    backward = (
        (
            [
                "leaving table.",
                "table with 3 rows 1 column",
                "row 3",
                "column 1",
                "entry",
                "Early",
                "selected",
            ],
            _EARLY,
        ),
        (
            [
                "leaving table.",
                "table with 3 rows 2 columns",
                "row 3",
                "column 2",
                "entry",
                "Editable",
                "selected",
            ],
            _EDITABLE,
        ),
        (
            [
                "leaving table.",
                "table with 3 rows 2 columns",
                "row 3",
                "column 2",
                "Account",
                "entry",
                "Current",
                "selected",
            ],
            _ACCOUNT,
        ),
    )
    for expected_speech, expected_braille in backward:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected_speech
        assert brailled[-1] == expected_braille


@pytest.mark.native_app
def test_labels_beside_controls_on_tab(web_table_label_inference: BrowserSession) -> None:
    """Tests Tab to entries whose labels are in the cells beside or below them."""

    session = web_table_label_inference
    helpers.reset_web_state(session)
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)

    table = ["leaving table.", "table with 4 rows 2 columns", "row 1", "column 2"]
    for expected, full in (
        ([*table, "Size", "entry", "Big", "selected"], "Size Big $l"),
        (["row 2", "column 1", "Color", "entry", "Red", "selected"], "Color Red $l"),
        (["row 3", "Wood", "entry", "Oak", "selected"], "Wood Oak $l"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == full
