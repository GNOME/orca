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

"""Tests presentation of alerts, logs, marquees, and timers in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
@pytest.mark.xfail(
    version_helpers.firefox_is_older_than_build(161, 20261029094000),
    reason="Gecko maps ARIA alertdialog to AT-SPI DIALOG instead of ALERT: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=2086310",
    raises=AssertionError,
    strict=True,
)
def test_inserted_alertdialog_is_presented(web_alert: BrowserSession) -> None:
    """Tests that appending a role=alertdialog element into a plain container presents it."""

    session = web_alert
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Submit", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["alert", "Notice", "Form submitted"]
    assert brailled[-1] == helpers.BrailleLine(1, "Notice alert", "Notice alert", "\x00" * 12)


@pytest.mark.native_app
def test_log_marquee_and_timer(web_alert: BrowserSession) -> None:
    """Tests a log, a marquee, and a timer by line and by word."""

    session = web_alert
    helpers.reset_web_state(session)
    log = (["Chat Ana joined", "log"], ["Ana ", "joined"], "Chat Ana joined log")
    if session.browser == "firefox" and not version_helpers.browser_is_at_least("firefox", 164):
        log = (["Ana joined"], ["Ana ", "joined"], "Chat Ana joined")
    marquee = (
        ["Prices Apples and pears", "marquee"],
        ["Apples ", "and ", "pears"],
        "Prices Apples and pears marquee",
    )
    timer = helpers.expected_for_browser(
        session,
        (["Time left 5 minutes", "timer"], ["5 ", "minutes"], "Time left 5 minutes timer"),
        firefox=(["5 minutes"], ["5 ", "minutes"], "Time left 5 minutes"),
    )
    same_name = (["Sale today", "marquee"], ["Sale ", "today"], "Sale today marquee")
    expected = (log, marquee, timer, same_name)
    for line, _words, text in expected:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == line
        assert brailled[-1].full == text

    helpers.move_to_top(session)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
    for _line, words, text in expected:
        for word in words:
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
            spoken, brailled = helpers.capture(session)
            assert spoken == [word]
            assert brailled[-1].full == text
