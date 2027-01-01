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

"""Tests arrow navigation across the tool buttons of a GTK toolbar."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _tool_button(name: str, length: int) -> tuple[list[str], list[helpers.BrailleLine]]:
    return (
        [f"{name} button"],
        [
            helpers.BrailleLine(
                1,
                f"OrcaToolbar application frame tool bar {name} button",
                f"{name} button",
                "\x00" * length,
            )
        ],
    )


def _press(session: NativeAppSession, keysym: int) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keysym)
    return helpers.capture(session)


@pytest.mark.native_app
def test_toolbar_arrow_navigation(gtk_toolbar: NativeAppSession) -> None:
    """Tests that arrowing across a toolbar announces each tool button in its tool bar."""

    session = gtk_toolbar
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    assert _press(session, keyboard.KEYSYM_RIGHT) == _tool_button("Copy", 50)
    assert _press(session, keyboard.KEYSYM_RIGHT) == _tool_button("Paste", 51)
    assert _press(session, keyboard.KEYSYM_LEFT) == _tool_button("Copy", 50)
    assert _press(session, keyboard.KEYSYM_LEFT) == _tool_button("Cut", 49)


@pytest.mark.native_app
def test_flat_review_ends_of_toolbar(gtk_toolbar: NativeAppSession) -> None:
    """Tests jumping to the bottom right and bottom left in Flat Review."""

    session = gtk_toolbar
    helpers.capture(session, wait_async=True)
    line = "Cut Copy Paste $l"
    last = helpers.BrailleLine(5, line, "Paste $l", "\x00" * len(line))
    first = helpers.BrailleLine(1, line, line, "\x00" * len(line))

    session.orca.press_orca_key(keyboard.KEYSYM_KP_PAGE_UP)
    assert helpers.capture(session) == (["Cut Copy Paste"], [last])
    assert _press(session, keyboard.KEYSYM_KP_BEGIN) == (["Paste"], [last])

    session.orca.press_braille_key("BOT_LEFT")
    assert helpers.capture(session) == ([], [first])
    assert _press(session, keyboard.KEYSYM_KP_BEGIN) == (["Cut"], [first])
