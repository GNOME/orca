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

"""Tests presentation of focusable ARIA separators used as window splitters in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_moving_the_splitters(web_window_splitter: BrowserSession) -> None:
    """Tests tabbing to a vertical and a horizontal splitter and moving each one."""

    session = web_window_splitter
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Notes pane size", "vertical splitter 50 percent.", "Focus mode"]
    assert brailled[-1] == helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10)

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["60"]
    assert brailled[-1] == helpers.BrailleLine(
        1, "Notes pane size 60 vertical splitter", "Notes pane size 60 vertical spli", "\x00" * 36
    )

    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["50"]
    assert brailled[-1] == helpers.BrailleLine(
        1, "Notes pane size 50 vertical splitter", "Notes pane size 50 vertical spli", "\x00" * 36
    )

    keyboard.tap_key(keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["100"]
    assert brailled[-1] == helpers.BrailleLine(
        1, "Notes pane size 100 vertical splitter", "Notes pane size 100 vertical spl", "\x00" * 37
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Notes pane size", "vertical splitter 100 percent."]
    assert brailled[-1] == helpers.BrailleLine(
        1, "Notes pane size 100 vertical splitter", "Notes pane size 100 vertical spl", "\x00" * 37
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Message list size", "horizontal splitter 40 percent."]
    assert brailled[-1] == helpers.BrailleLine(
        1,
        "Message list size 40 horizontal splitter",
        "Message list size 40 horizontal ",
        "\x00" * 40,
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["50"]
    assert brailled[-1] == helpers.BrailleLine(
        1,
        "Message list size 50 horizontal splitter",
        "Message list size 50 horizontal ",
        "\x00" * 40,
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["40"]
    assert brailled[-1] == helpers.BrailleLine(
        1,
        "Message list size 40 horizontal splitter",
        "Message list size 40 horizontal ",
        "\x00" * 40,
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["0"]
    assert brailled[-1] == helpers.BrailleLine(
        1,
        "Message list size 0 horizontal splitter",
        "Message list size 0 horizontal s",
        "\x00" * 39,
    )

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Message list size", "horizontal splitter 0 percent."]
    assert brailled[-1] == helpers.BrailleLine(
        1,
        "Message list size 0 horizontal splitter",
        "Message list size 0 horizontal s",
        "\x00" * 39,
    )


@pytest.mark.native_app
def test_splitter_ranges(web_window_splitter: BrowserSession) -> None:
    """Tab to splitters with different ranges and hear only meaningful percentages."""

    session = web_window_splitter
    helpers.reset_web_state(session)
    for _ in range(2):
        helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    folder = "Folder pane 72 vertical splitter"
    assert helpers.capture(session) == (
        ["Folder pane", "vertical splitter", "72", "3 percent."],
        [helpers.BrailleLine(1, folder, folder[:32], "\x00" * len(folder))],
    )

    # Chromium clamps the out-of-range value to the maximum.
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    value = helpers.expected_for_browser(session, "100", firefox="782")
    speech = helpers.expected_for_browser(
        session,
        ["Preview pane", "vertical splitter 100 percent."],
        firefox=["Preview pane", "vertical splitter", "782"],
    )
    preview = f"Preview pane {value} vertical splitter"
    assert helpers.capture(session) == (
        speech,
        [helpers.BrailleLine(1, preview, preview[:32], "\x00" * len(preview))],
    )
