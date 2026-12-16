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

"""Tests presentation of application announcements in a GTK window."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_announcement_with_focus_change(gtk_announcement: NativeAppSession) -> None:
    """Tests an announcement made when focus changes."""

    session = gtk_announcement

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, _brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Event deleted", "Undo button"]


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Moving focus to the button interrupts the undo announcement.",
    raises=AssertionError,
    strict=True,
)
def test_undo_with_focus_change(gtk_announcement: NativeAppSession) -> None:
    """Orca announces undo before presenting the button that gains focus."""

    session = gtk_announcement
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_Z)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["undo", "Delete button"]
    assert [line.full for line in brailled] == [
        "undo",
        "OrcaAnnouncement application frame Delete button",
    ]
