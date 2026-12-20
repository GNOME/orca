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
from tests.integration_tests.apps import gtk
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
        "OrcaAnnouncement application Notices frame Delete button",
    ]


@pytest.mark.native_app
def test_error_dialog(gtk_announcement: NativeAppSession) -> None:
    """Presents the error message once and the focused Close button."""

    session = gtk_announcement
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Notices", dialog=True)
    if gtk.is_gtk4():
        spoken = ["dialog Could not save the file", "Close button", "C", "Alt+C"]
        lines = ["dialog Could not save the file", "Close button C (Alt+C)"]
    else:
        spoken = ["alert Error", "Could not save the file", "Close button", "Alt+C"]
        lines = ["Error alert", "Close button Alt+C"]
    assert helpers.capture(session, wait_async=True) == (
        spoken,
        [helpers.BrailleLine(1, text, text, "\x00" * len(text)) for text in lines],
    )


@pytest.mark.native_app
@pytest.mark.skipif(gtk.is_gtk4(), reason="GtkInfoBar is deprecated in GTK4")
def test_info_bar(gtk_announcement: NativeAppSession) -> None:
    """Reads the message each time the info bar appears and stays silent when it disappears."""

    session = gtk_announcement
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    text = "Information info bar"
    expected = (
        ["Information info bar Check your connection"],
        [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
    )
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session, wait_async=True) == expected
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session, wait_async=True) == ([], [])
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session, wait_async=True) == expected


@pytest.mark.native_app
@pytest.mark.skipif(gtk.is_gtk4(), reason="Uses GTK3's popup-for relation")
def test_popover_dialog(gtk_announcement: NativeAppSession) -> None:
    """Presents the dialog and its message when the user opens a popover."""

    session = gtk_announcement
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    for _ in range(4):
        helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    text = "dialog Working in offline mode"
    assert helpers.capture(session, wait_async=True) == (
        [text],
        [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
    )
