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

"""Tests braille routing keys in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

_PLAIN = "\x00"
_LINK = "\xc0"
_ENTRY_LINE = "Name hello world $l"


def _line(cursor_cell: int, text: str, mask: str | None = None) -> helpers.BrailleLine:
    return helpers.BrailleLine(cursor_cell, text, text, mask or _PLAIN * len(text))


def _move_down(session: BrowserSession, lines: int) -> None:
    helpers.move_to_top(session)
    for _ in range(lines):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session)


def _press_routing_key(session: BrowserSession, cell: int) -> tuple[list[str], helpers.BrailleLine]:
    session.orca.press_routing_key(cell)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.4)
    assert brailled, "Nothing was shown in braille."
    return spoken, brailled[-1]


def _type(session: BrowserSession, character: str) -> tuple[list[str], helpers.BrailleLine]:
    keyboard.tap_key(ord(character))
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.4)
    assert brailled, "Nothing was shown in braille."
    return spoken, brailled[-1]


def _last_line(session: BrowserSession) -> tuple[list[str], helpers.BrailleLine]:
    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert brailled, "Nothing was shown in braille."
    return spoken, brailled[-1]


@pytest.mark.native_app
def test_routing_key_on_link(web_routing_keys: BrowserSession) -> None:
    """Tests the routing key on a link."""

    session = web_routing_keys
    _move_down(session, 1)
    assert _press_routing_key(session, 11) == (["guide", "link"], _line(1, "guide", _LINK * 5))
    assert _last_line(session) == (["Link activated."], _line(1, "Link activated."))


@pytest.mark.native_app
def test_routing_key_on_button(web_routing_keys: BrowserSession) -> None:
    """Tests the routing key on a button."""

    session = web_routing_keys
    _move_down(session, 2)
    assert _press_routing_key(session, 7) == (["Save", "button"], _line(1, "Save button"))
    assert _last_line(session) == (["Button activated."], _line(1, "Button activated."))


@pytest.mark.native_app
def test_routing_key_on_text(web_routing_keys: BrowserSession) -> None:
    """Tests the routing key on text."""

    session = web_routing_keys
    _move_down(session, 1)
    text = "Read the guide first."
    mask = _PLAIN * 9 + _LINK * 5 + _PLAIN * 7
    assert _press_routing_key(session, 3) == ([], _line(3, text, mask))


@pytest.mark.native_app
@pytest.mark.parametrize("where_am_i_first", [False, True])
def test_routing_key_in_entry_in_browse_mode(
    web_routing_keys: BrowserSession, where_am_i_first: bool
) -> None:
    """Tests the routing key in an entry in browse mode."""

    session = web_routing_keys
    _move_down(session, 3)
    if where_am_i_first:
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        helpers.capture(session)

    assert _press_routing_key(session, 9) == (["Focus mode"], _line(9, _ENTRY_LINE))
    assert session.orca.get("DocumentPresenter", "InFocusMode")
    assert _type(session, "x") == (["x"], _line(10, "Name helxlo world $l"))
    assert _press_routing_key(session, 13) == ([], _line(13, "Name helxlo world $l"))
    assert _type(session, "y") == (["y"], _line(14, "Name helxlo yworld $l"))


@pytest.mark.native_app
@pytest.mark.parametrize("where_am_i_first", [False, True])
def test_routing_key_in_entry_when_native_navigation_does_not_trigger_focus_mode(
    web_routing_keys: BrowserSession, where_am_i_first: bool
) -> None:
    """Tests the routing key in an entry when native navigation does not trigger focus mode."""

    session = web_routing_keys
    session.orca.set("DocumentPresenter", "NativeNavTriggersFocusMode", False)
    _move_down(session, 3)
    if where_am_i_first:
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        helpers.capture(session)

    assert _press_routing_key(session, 9) == ([], _line(9, _ENTRY_LINE))
    assert not session.orca.get("DocumentPresenter", "InFocusMode")
    assert _type(session, "x") == (["x", "No more check boxes."], _line(0, "No more check boxes."))


@pytest.mark.native_app
def test_selection_keys_on_button(web_routing_keys: BrowserSession) -> None:
    """Braille selection keys on a button leave the reading position unchanged."""

    session = web_routing_keys
    _move_down(session, 2)
    for command in ("CUTBEGIN", "CUTLINE"):
        session.orca.press_braille_key(command, 7)
        assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (["h"], [_line(2, "Then Save button your work.")])
