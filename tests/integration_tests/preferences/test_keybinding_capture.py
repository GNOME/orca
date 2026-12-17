# Orca
#
# Copyright 2026 Emanuel Helms
# Author: Emanuel Helms <emanuel@helmsaccess.de>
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

"""Tests leaving keybinding capture through the window menu."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_commands_work_after_capture_is_left_through_the_window_menu(
    preferences: NativeAppSession,
) -> None:
    """F10 during a capture and Cancel from the window menu leave Orca's commands working."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    preferences_helpers.choose_option(session, "Cancel")

    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Entering learn mode")
    session.reader.wait_for_braille("Learn mode")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Exiting learn mode")
    session.reader.wait_for_braille("Exiting learn mode")
