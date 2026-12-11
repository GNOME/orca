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

"""Tests selection in web editables containing embedded objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_selected_text_separates_embedded_control(
    web_editable_embedded_selection: BrowserSession,
) -> None:
    """Tests that selected text separates an embedded control from its adjacent label."""

    session = web_editable_embedded_selection
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Editor", "multi-line entry", "Focus mode"]
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    helpers.speech(session)

    # Firefox exposes no text for the combo box or its option; Chromium exposes "Apple".
    expected = helpers.expected_for_browser(
        session,
        "Selected text is:  First link Fruit Apple Second paragraph.",
        firefox="Selected text is:  First link Fruit Second paragraph.",
    )
    assert helpers.say_selection(session) == [expected]
