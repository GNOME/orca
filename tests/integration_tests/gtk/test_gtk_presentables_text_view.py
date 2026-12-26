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

"""Tests speech and braille customizations loaded at startup."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_indentation_changes(gtk_text_view_indentation: NativeAppSession) -> None:
    """Down Arrow announces the chosen indentation message only when the count changes."""

    session = gtk_text_view_indentation
    helpers.move_to_top(session)
    session.orca.set("SpeechPresenter", "SpeakIndentation", True)
    session.orca.set("SpeechPresenter", "SpeakIndentationOnlyIfChanged", True)
    for line, prefix in (
        ("    First.", ["Indent 4 "]),
        ("    Second.", []),
        (" Third.", ["Indent 1 "]),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == [*prefix, helpers.expected_for_gtk(line + "\n", gtk4=line)]
        assert brailled[-1].full == f"{line} $l"


@pytest.mark.native_app
def test_window_title(gtk_text_view_indentation: NativeAppSession) -> None:
    """Requesting the title of an unnamed window presents each chosen frame name."""

    session = gtk_text_view_indentation
    helpers.move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["spoken frame"]
    assert [line.full for line in brailled] == ["brailled frame"]
