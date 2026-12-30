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

"""Tests the voices used for uppercase text in a native text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_line_navigation(gtk_text_view_uppercase: NativeAppSession) -> None:
    """Tests the voices used for lines containing uppercase text."""

    session = gtk_text_view_uppercase
    helpers.move_to_top(session)

    for line, voice in (
        ("WARNING do not open.", "default"),
        ("WARNING do not open.", "default"),
        ("Watch your step.", "default"),
        ("WARNING", "uppercase"),
        ("WARNING", "uppercase"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture_records(session)
        assert [(record.text.rstrip("\n"), record.voice_type) for record in spoken] == [
            (line, voice)
        ]
        full = f"{line} $l"
        assert brailled == [helpers.BrailleLine(1, full, full, "\x00" * len(full))]
