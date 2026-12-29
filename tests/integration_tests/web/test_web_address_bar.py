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

"""Tests presentation of the browser's address bar."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
@pytest.mark.skipif(
    browser.selected_browser() == "firefox", reason="Firefox's address bar is a combo box"
)
def test_address_bar_in_a_new_window(web_basic: BrowserSession) -> None:
    """Tests the address bar of a new window."""

    session = web_basic
    helpers.reset_web_state(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], ord("n"))
    helpers.capture(session, wait_async=True)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(session)
        assert len(spoken) == 1
        assert spoken[0].startswith("Address and search bar autocomplete")
        assert brailled[-1].full == "Address and search bar  $l"
    finally:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], ord("w"))
        helpers.capture(session, wait_async=True)
