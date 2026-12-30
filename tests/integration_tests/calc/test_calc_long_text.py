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

"""Tests text which is wider than its cell in Calc."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("calc", ["long-text.fods"], indirect=True)
def test_long_text(calc: NativeAppSession) -> None:
    """Tests long text in a cell which does not wrap, and in one which does."""

    calc.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(calc)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    assert spoken == ["Water the plums on Friday", "A2", "12 characters too long"]
    assert brailled[-1].full == "Water the plums on Friday A2"

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(calc, wait_async=True)
    assert spoken == ["Water the beans on Monday", "A3"]
    assert brailled[-1].full == "Water the beans on Monday A3"
