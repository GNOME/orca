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

"""Tests speech and braille customizations loaded at startup."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

_PREFIX = "OrcaTriStateCheckbox application frame "


@pytest.mark.native_app
def test_customized_checkbox(gtk_customized_checkbox: NativeAppSession) -> None:
    """Tab and Space present the chosen states and braille names without speaking the role."""

    session = gtk_customized_checkbox
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Backward yes"]
    assert brailled[-1].full == f"{_PREFIX}[+] Backward box"

    session.orca.set("BraillePresenter", "RolenameStyle", "brief")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["mixed"]
    assert brailled[-1].full.endswith("<-> Backward cb")


@pytest.mark.native_app
def test_customized_messages(gtk_customized_checkbox: NativeAppSession) -> None:
    """Requesting the status bar and default button presents independent speech and braille."""

    session = gtk_customized_checkbox
    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER, click_count=2)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["No status"]
    assert brailled[-1].full == "No bar"

    session.orca.press_orca_key(keyboard.KEYSYM_E)
    spoken, brailled = helpers.capture(session)
    assert spoken == []
    assert brailled[-1].full == "Not in a dialog"
