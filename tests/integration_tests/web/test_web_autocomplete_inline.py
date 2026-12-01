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

"""Tests an ARIA autocomplete combobox which puts the current suggestion in the entry."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_arrow_through_suggestions_then_close(web_autocomplete_inline: BrowserSession) -> None:
    """Tests arrowing through suggestions, then closing them."""

    session = web_autocomplete_inline
    helpers.reset_web_state(session)

    # Firefox exposes HAS_POPUP without a type; Chromium exposes haspopup=listbox.
    popup = helpers.expected_for_browser(session, "opens listbox", firefox="opens popup")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Fruit", "editable combo box", popup, "Focus mode"]

    for key, name in (
        (keyboard.KEYSYM_DOWN, "Apricot"),
        (keyboard.KEYSYM_DOWN, "Apple"),
        (keyboard.KEYSYM_DOWN, "Avocado"),
        (keyboard.KEYSYM_UP, "Apple"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [name]
        assert brailled[-1] == helpers.BrailleLine(1, name, name, "\x00" * len(name))

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Fruit", "editable combo box", "Apple", popup]
    assert brailled[-1] == helpers.BrailleLine(12, "Fruit Apple $l", "Fruit Apple $l", "\x00" * 14)
