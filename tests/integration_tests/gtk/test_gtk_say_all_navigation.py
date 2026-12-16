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

"""Tests Say All in a GTK text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["rewind", "forward"]
)
def test_navigate_during_say_all(gtk_text_view: NativeAppSession, key: int) -> None:
    """Up and Down resume Say All at the adjacent visual line in the text view."""

    session = gtk_text_view
    helpers.move_to_top(session)
    session.orca.set("SayAllPresenter", "Style", "line")
    session.orca.set("SayAllPresenter", "OnlySpeakDisplayedText", True)
    spoken, brailled = helpers.navigate_during_say_all(session, "Line three.", key)
    newline = helpers.expected_for_gtk("\n", gtk4="")
    lines = [
        "Line four also has extra words to push it past the wrap ",
        f"boundary in the view.{newline}",
        "Last line.",
    ]
    if key == keyboard.KEYSYM_UP:
        lines = [f"the text view wraps it.{newline}", f"Line three.{newline}", *lines]
    assert spoken == lines
    assert [line.full for line in brailled] == [text.rstrip("\n") + " $l" for text in lines]
