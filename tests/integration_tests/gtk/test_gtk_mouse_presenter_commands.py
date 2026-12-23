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

import os
from contextlib import closing
from typing import TYPE_CHECKING

import gi
import pytest
from Xlib import X, display  # type: ignore[import-untyped]

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from tests.integration_tests import helpers
from tests.integration_tests.apps import gtk

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import NativeAppSession


pytestmark = pytest.mark.native_app


@pytest.fixture(scope="module", autouse=True)
def require_pointer_monitoring() -> None:
    """Skips the mouse review tests if AT-SPI cannot monitor the pointer on X11."""

    device = Atspi.Device.new_full("org.gnome.Orca.Tests")
    monitor = Atspi.DeviceCapability.POINTER_MONITOR
    if not device.set_capabilities(device.get_capabilities() | monitor) & monitor:
        reason = (
            "Mouse review is unavailable on X11 because AT-SPI could not enable pointer "
            "monitoring. Check that at-spi2-core was built with libXRes support."
        )
        # Meson runs one test file per process and treats exit status 77 as a skip.
        pytest.exit(reason, returncode=77)


@pytest.fixture
def mouse_review_key(gtk_buttons: NativeAppSession) -> Iterator[str]:
    """Binds the mouse review command."""

    session = gtk_buttons
    key, modifiers = session.orca.available_keybindings()[0]
    with session.orca.bound_command("toggleMouseReviewHandler", key, modifiers):
        session.reader.drain()
        yield key


def test_toggle_mouse_review(gtk_buttons: NativeAppSession, mouse_review_key: str) -> None:
    """Toggling mouse review twice announces that it is enabled and then disabled."""

    for message in ("Mouse review enabled.", "Mouse review disabled."):
        gtk_buttons.orca.press_bound_key(mouse_review_key)
        assert helpers.capture(gtk_buttons) == (
            [message],
            [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
        )


@pytest.mark.skipif(gtk.is_gtk4(), reason="GTK4 reports that the pointer is outside the window")
@pytest.mark.parametrize(
    "framed",
    [
        pytest.param(False, id="unframed"),
        pytest.param(
            True,
            id="framed",
            marks=pytest.mark.xfail(
                reason="AT-SPI reports the owner of the X11 frame instead of the application.",
                strict=True,
                raises=AssertionError,
            ),
        ),
    ],
)
def test_review_buttons(gtk_buttons: NativeAppSession, mouse_review_key: str, framed: bool) -> None:
    """Moving the mouse between buttons presents each button only while mouse review is on."""

    xvfb = os.environ.get("ORCA_TEST_XVFB_DISPLAY")
    if not xvfb or xvfb != os.environ.get("DISPLAY"):
        pytest.fail("This test requires the integration wrapper's Xvfb display.")

    session = gtk_buttons
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    with closing(display.Display()) as connection:
        window = connection.get_input_focus().focus
        # AT-SPI ignores pointer movement in windows at the screen origin.
        if framed:
            # Put the application inside another client's window as an X11 window manager would.
            root = connection.screen().root
            frame = root.create_window(100, 100, 320, 280, 0, X.CopyFromParent)
            frame.map()
            # Return the application window to the root when this connection closes.
            window.change_save_set(X.SetModeInsert)
            window.reparent(frame, 10, 30)
            window.set_input_focus(X.RevertToParent, X.CurrentTime)
        else:
            window.configure(x=100, y=100)
        connection.sync()
        session.orca.press_bound_key(mouse_review_key)
        session.reader.drain()
        for y, speech, braille in (
            (52, "Bold toggle button not pressed", "& y Bold toggle button"),
            (17, "Save button", "Save button"),
        ):
            window.warp_pointer(50, y)
            connection.sync()
            assert helpers.capture(session, wait_async=True) == (
                [speech],
                [helpers.BrailleLine(1, braille, braille, "\x00" * len(braille))],
            )

        session.orca.press_bound_key(mouse_review_key)
        session.reader.drain()
        window.warp_pointer(50, 52)
        connection.sync()
        assert helpers.capture(session, wait_async=True) == ([], [])
