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

"""Tests reading across browser documents."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_reading_in_new_document(web_document_switch: BrowserSession) -> None:
    """Reads the new document after opening a link and the original after closing it."""

    session = web_document_switch
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.capture(session, wait_async=True, quiescence=0.6, overall=5.0)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Second document ending."]
    assert brailled[-1].full == "Second document ending."

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_W)
    helpers.capture(session, wait_async=True, quiescence=0.6, overall=5.0)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["First document ending."]
    assert brailled[-1].full == "First document ending."
