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

"""Integration tests for mouse commands."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from tests.integration_tests import helpers, version_helpers

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@version_helpers.requires_version("AT-SPI", version_helpers.atspi_version(), 2, 60)
def test_toggle_mouse_review(gtk_text_view: NativeAppSession) -> None:
    """Toggling mouse review twice announces that it is enabled and then disabled."""

    device = Atspi.Device.new_full("org.gnome.Orca.Tests")
    monitor = Atspi.DeviceCapability.POINTER_MONITOR
    if not device.set_capabilities(device.get_capabilities() | monitor) & monitor:
        pytest.skip("AT-SPI was built without X11 pointer monitoring support")

    session = gtk_text_view
    key, modifiers = session.orca.available_keybindings()[0]
    with session.orca.bound_command("toggleMouseReviewHandler", key, modifiers):
        session.reader.drain()
        for message in ("Mouse review enabled.", "Mouse review disabled."):
            session.orca.press_bound_key(key)
            assert helpers.capture(session) == (
                [message],
                [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
            )
