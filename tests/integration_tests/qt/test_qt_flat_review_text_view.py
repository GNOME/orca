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

"""Tests flat review in a Qt text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_review_wrapped_line(qt_text_view: NativeAppSession) -> None:
    """Reviews both parts of a wrapped line on the way to the next paragraph and back."""

    session = qt_text_view
    helpers.move_to_top(session)
    second = "Line two has additional words to make it long enough that"
    if qt.is_qt5():
        continuation = "the text view wraps it."
    else:
        second += " the"
        continuation = "text view wraps it."

    for key, text in (
        (keyboard.KEYSYM_KP_UP, "Line one."),
        (keyboard.KEYSYM_KP_PAGE_UP, second),
        (keyboard.KEYSYM_KP_PAGE_UP, continuation),
        (keyboard.KEYSYM_KP_PAGE_UP, "Line three."),
        (keyboard.KEYSYM_KP_HOME, continuation),
        (keyboard.KEYSYM_KP_HOME, second),
        (keyboard.KEYSYM_KP_HOME, "Line one."),
    ):
        keyboard.tap_key(key)
        full = text + " $l"
        assert helpers.capture(session) == (
            [text],
            [helpers.BrailleLine(1, full, full[:32], "\x00" * len(full))],
        )
