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

"""Tests reading word counts with multiple labels."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@version_helpers.requires_gtk_version("4.0", 4, 14, when=gtk.is_gtk4())
def test_label_order(gtk_word_counts: NativeAppSession) -> None:
    """Reads each count with its labels in order when tabbing forward and backward."""

    session = gtk_word_counts
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    for modifiers, expected in (
        ([], "Words Selection 12"),
        ([], "Selection Words 34"),
        ([keyboard.KEYSYM_SHIFT_L], "Words Selection 12"),
    ):
        keyboard.press_chord(modifiers, keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        if gtk.is_gtk4():
            assert spoken == [f"{expected} selected opens popup"]
            full = expected
        else:
            assert spoken == [f"{expected} selected"]
            full = f"{expected} {expected[-2:]}"
        mask = "\x00" * (len(full) - 2) + "\xc0\xc0"
        assert brailled[-1] == helpers.BrailleLine(len(full) + 1, full, full, mask)
