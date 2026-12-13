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

"""Tests Say All by line and by sentence in a GTK text view."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_SPOKEN = {
    "line": helpers.expected_for_gtk(
        [
            "The first sentence starts here\n",
            "and ends here. The second is short.\n",
            "The third is last.",
        ],
        gtk4=[
            "The first sentence starts here",
            "and ends here. The second is short.",
            "The third is last.",
        ],
    ),
    "sentence": helpers.expected_for_gtk(
        [
            "The first sentence starts here\n",
            "and ends here. ",
            "The second is short.\n",
            "The third is last.",
        ],
        gtk4=[
            "The first sentence starts here",
            "and ends here. ",
            "The second is short.",
            "The third is last.",
        ],
    ),
}
_SECOND_LINE = "and ends here. The second is short. $l"
_BRAILLED = {
    "line": [(1, _SECOND_LINE), (1, "The third is last. $l")],
    "sentence": [(1, _SECOND_LINE), (16, _SECOND_LINE), (1, "The third is last. $l")],
}


@pytest.mark.native_app
@pytest.mark.parametrize("style", ["line", "sentence"])
def test_say_all(gtk_text_view_sentences: NativeAppSession, style: str) -> None:
    """Tests Say All by line and by sentence."""

    session = gtk_text_view_sentences
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("SayAllPresenter", "Style", style)
    session.orca.set("SayAllPresenter", "OnlySpeakDisplayedText", True)
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken, brailled = helpers.capture(session, quiescence=0.4, overall=10.0)
    assert spoken == _SPOKEN[style]
    assert [(line.cursor_cell, line.full) for line in brailled] == _BRAILLED[style]
