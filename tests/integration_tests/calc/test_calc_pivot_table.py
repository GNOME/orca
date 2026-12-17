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

"""Tests the pivot table filter in Calc."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("calc", ["pivot.ods"], indirect=True)
def test_filter_options(calc: NativeAppSession) -> None:
    """Announces expansion and collapse of Options without reading the hidden data range."""

    calc.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(calc)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(calc, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    helpers.capture(calc, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_F)
    helpers.focus_window("Filter")
    helpers.capture(calc, wait_async=True)
    for _ in range(4):
        helpers.tab_and_swallow_presentation(calc)

    for state, indicator in (("expanded", "&=y"), ("collapsed", "& y")):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        text = f"{indicator} Options {state} toggle button Alt+T"
        assert helpers.capture(calc, wait_async=True) == (
            [state],
            [helpers.BrailleLine(1, text, text[:32], "\x00" * len(text))],
        )
