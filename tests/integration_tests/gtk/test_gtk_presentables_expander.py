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
def test_flat_review_scroll_bar(gtk_customized_expander: NativeAppSession) -> None:
    """Reviewing a scroll bar with its braille role hidden still shows the value and line ending."""

    session = gtk_customized_expander
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    for key in (keyboard.KEYSYM_KP_UP, keyboard.KEYSYM_KP_PAGE_UP):
        keyboard.tap_key(key)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["vertical scroll bar 0 percent."]
    assert [line.full for line in brailled] == ["0 pct end"]


@pytest.mark.native_app
def test_silent_read_only_state(gtk_customized_expander: NativeAppSession) -> None:
    """Tab to the terms speaks the read-only state without adding a blank cell in braille."""

    session = gtk_customized_expander
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["read only multi-line text", "Terms of service"]
    assert brailled[-1].full == "Terms of service"
