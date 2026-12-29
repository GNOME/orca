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

"""Tests progress updates and navigation between a button and its details."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _line(text: str) -> helpers.BrailleLine:
    return helpers.BrailleLine(1, text, text[:32], "\x00" * len(text))


@pytest.mark.native_app
def test_download_details(web_progress_updates: BrowserSession) -> None:
    """Tab and arrow keys present both ends of the button's details relation."""

    session = web_progress_updates
    helpers.reset_web_state(session)
    button = ["Download", "button", "has details in paragraph"]
    description = "Download the report in four parts."
    for key, speech, text in (
        (keyboard.KEYSYM_TAB, button, "Download button"),
        (keyboard.KEYSYM_DOWN, [description, "details for Download"], description),
        (keyboard.KEYSYM_UP, button, "Download button"),
    ):
        keyboard.tap_key(key)
        assert helpers.capture(session) == (speech, [_line(text)])


@pytest.mark.native_app
def test_progress_updates(web_progress_updates: BrowserSession) -> None:
    """Announces the progress bar number when switching downloads in speech and braille."""

    session = web_progress_updates
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "ProgressBarSpeechInterval", 0)
    session.orca.set("BraillePresenter", "ProgressBarBrailleInterval", 0)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)
    for speak, braille, speech, lines in (
        (True, True, ["Progress bar 1. 25 percent."], [_line("25% progress bar 1")]),
        (False, True, [], [_line("50% progress bar")]),
        (True, False, ["75 percent."], []),
        (True, True, ["100 percent."], [_line("100% progress bar")]),
    ):
        session.orca.set("SpeechPresenter", "SpeakProgressBarUpdates", speak)
        session.orca.set("BraillePresenter", "BrailleProgressBarUpdates", braille)
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        assert helpers.capture(session, wait_async=True) == (speech, lines)

    for modifiers, speech, text in (
        ([], ["Progress bar 2. 25 percent."], "25% progress bar 2"),
        ([keyboard.KEYSYM_SHIFT_L], ["Progress bar 1. 25 percent."], "25% progress bar 1"),
        (None, ["50 percent."], "50% progress bar"),
        ([], ["Progress bar 2. 50 percent."], "50% progress bar 2"),
    ):
        if modifiers is not None:
            keyboard.press_chord(modifiers, keyboard.KEYSYM_TAB)
            helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        assert helpers.capture(session, wait_async=True) == (speech, [_line(text)])

    session.orca.set("SpeechPresenter", "ProgressBarSpeechInterval", 100)
    session.orca.set("BraillePresenter", "ProgressBarBrailleInterval", 100)
    for expected in (([], []), (["100 percent."], [_line("100% progress bar")])):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        assert helpers.capture(session, wait_async=True) == expected


@pytest.mark.native_app
def test_name_change_of_item_with_progress_bar(web_progress_updates: BrowserSession) -> None:
    """Tests name changes of a list item which contains a progress bar."""

    session = web_progress_updates
    helpers.reset_web_state(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", "\u2022 Report ", "10 percent."]
    assert brailled[-1].full == "Report"

    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_F8)
        assert helpers.capture(session, wait_async=True) == ([], [])
