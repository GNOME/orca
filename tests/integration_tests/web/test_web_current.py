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

"""Tests presentation of links with aria-current."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_current_links(web_current: BrowserSession) -> None:
    """Arrow through links and hear and read which one is current."""

    session = web_current
    helpers.reset_web_state(session)
    for name, status in (
        ("Overview", "(Current page)"),
        ("Payment", "(Current step)"),
        ("Library", "(Current location)"),
        ("Monday", "(Current date)"),
        ("Noon", "(Current time)"),
        ("First draft", "(Current item)"),
        ("Revision", "(Current item)"),
        ("Receipt", ""),
        ("Notes", ""),
        ("Contact", ""),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == ([name, "link", status] if status else [name, "link"])
        line = f"{name} {status}" if status else name
        assert brailled[-1].visible == line


@pytest.mark.native_app
def test_current_page_changed(web_current: BrowserSession) -> None:
    """Activate each page link and hear and read which page is now current."""

    session = web_current
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    mask = "\xc0" * 8
    for page, previous in (("Page two", "Page one"), ("Page one", "Page two")):
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        line = f"{page} (Current page)"
        assert helpers.capture(session, wait_async=True) == (
            ["Current page"],
            [helpers.BrailleLine(1, line, line, mask + "\x00" * 15)],
        )

        if previous == "Page one":
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        else:
            keyboard.tap_key(keyboard.KEYSYM_TAB)
        assert helpers.capture(session) == (
            [previous, "link"],
            [helpers.BrailleLine(1, previous, previous, mask)],
        )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    line = "Page one (Current page)"
    assert helpers.capture(session) == (
        ["Page one", "link", "(Current page)"],
        [helpers.BrailleLine(1, line, line, mask + "\x00" * 15)],
    )


@pytest.mark.native_app
def test_current_page_only_speak_displayed_text(web_current: BrowserSession) -> None:
    """Update the current page in braille when only displayed text should be spoken."""

    session = web_current
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    line = "Page two (Current page)"
    assert helpers.capture(session, wait_async=True) == (
        [],
        [helpers.BrailleLine(1, line, line, "\xc0" * 8 + "\x00" * 15)],
    )
