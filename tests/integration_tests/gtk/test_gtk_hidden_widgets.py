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

"""Tests changes to visible and hidden GTK widgets."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_progress_updates(gtk_hidden_widgets: NativeAppSession) -> None:
    """Presents progress updates only while the bar is visible."""

    helpers.check_progress_updates(gtk_hidden_widgets)


@pytest.mark.native_app
def test_tree_expansion(gtk_hidden_widgets: NativeAppSession) -> None:
    """Announces expansion of a group only while the tree is visible."""

    session = gtk_hidden_widgets
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)

    for visible in (False, True):
        helpers.tab_and_swallow_presentation(session)
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        helpers.capture(session)
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        if visible:
            text = "Team expanded TREE LEVEL 1"
            full = f" People column header {text}"
            assert helpers.capture(session) == (
                ["expanded", "2 items"],
                [helpers.BrailleLine(1, full, text, "\x00" * len(full))],
            )
        else:
            assert helpers.capture(session, wait_async=True) == ([], [])
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            assert helpers.capture(session, wait_async=True) == ([], [])
