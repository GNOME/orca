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

"""Tests list item positions when navigating web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _line(text: str, link: str = "") -> helpers.BrailleLine:
    mask = "\x00" * len(text)
    if link:
        start = text.index(link)
        mask = mask[:start] + "\xc0" * len(link) + mask[start + len(link) :]
    return helpers.BrailleLine(1, text, text, mask)


@pytest.mark.native_app
def test_positions_disabled(web_list_positions: BrowserSession) -> None:
    """I presents each item's contents without announcing its position."""

    session = web_list_positions
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
    for speech, line in (
        (["List with 15 items", "Plain"], _line("Plain")),
        (["Apple", "image"], _line("Apple image")),
        (["Bread"], _line("Bread")),
        (["Cheese", "button"], _line("Cheese button")),
    ):
        keyboard.tap_key(keyboard.KEYSYM_I)
        assert helpers.capture(session) == (["i", *speech], [line])


@pytest.mark.native_app
@pytest.mark.parametrize("key", [keyboard.KEYSYM_I, keyboard.KEYSYM_DOWN])
@pytest.mark.xfail(
    reason="Orca omits the list position when presenting an item's child.",
    raises=AssertionError,
    strict=True,
)
def test_item_positions(web_list_positions: BrowserSession, key: int) -> None:
    """I and Down announce the position once after all the contents of each list item."""

    session = web_list_positions
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    items = (
        (["Plain"], _line("Plain")),
        (["Apple", "image"], _line("Apple image")),
        (["Bread"], _line("Bread")),
        (["Cheese", "button"], _line("Cheese button")),
        (["Date", "link"], _line("Date", "Date")),
        (["Egg"], _line("Egg")),
        (["Fig"], _line("Fig")),
        (["Grape", "image link"], _line("Grape image", "Grape image")),
        (["Honey"], _line("Honey")),
        (["Ice", "link"], _line("Ice", "Ice")),
        (["Jam", "link", " jar"], _line("Jam jar", "Jam")),
        (["Buy ", "Kiwi", "link"], _line("Buy Kiwi", "Kiwi")),
        (["Lime", "link", "More", "button"], _line("Lime More button", "Lime")),
        (["Milk", "check box not checked"], _line("< > Milk check box")),
        (["Nuts", "heading 2"], _line("Nuts h2")),
    )
    for index, (speech, line) in enumerate(items, 1):
        keyboard.tap_key(key)
        expected = ["i"] if key == keyboard.KEYSYM_I else []
        if index == 1:
            expected.append(f"List with {len(items)} items")
        assert helpers.capture(session) == (
            [*expected, *speech, f"{index} of {len(items)}"],
            [line],
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Orca omits the list position when presenting an item's child.",
    raises=AssertionError,
    strict=True,
)
def test_tab_positions(web_list_positions: BrowserSession) -> None:
    """Tab announces the containing item's position for each focusable control."""

    session = web_list_positions
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    for index, speech, line in (
        (4, ["List with 15 items", "Cheese", "button"], _line("Cheese button")),
        (5, ["Date", "link"], _line("Date", "Date")),
        (8, ["Grape", "link"], _line("Grape", "Grape")),
        (10, ["Ice", "link"], _line("Ice", "Ice")),
        (11, ["Jam", "link"], _line("Jam", "Jam")),
        (12, ["Kiwi", "link"], _line("Kiwi", "Kiwi")),
        (13, ["Lime", "link"], _line("Lime", "Lime")),
        (13, ["More", "button"], _line("More button")),
        (14, ["Milk", "check box not checked"], _line("< > Milk check box")),
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        assert helpers.capture(session) == ([*speech, f"{index} of 15"], [line])
