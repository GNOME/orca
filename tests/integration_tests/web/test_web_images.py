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

"""Tests presentation of images in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

_Line = tuple[list[str], str, int]


def _check_keys(session: BrowserSession, key: int, lines: list[_Line]) -> None:
    for expected, full, cursor in lines:
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=key == keyboard.KEYSYM_TAB)
        assert spoken == expected
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)


@pytest.mark.native_app
def test_line_navigation(web_images: BrowserSession) -> None:
    """Tests line navigation through images."""

    session = web_images
    helpers.reset_web_state(session)
    lines: list[_Line] = [
        (["Sun", "image"], "Sun image", 1),
        (["Flag", "image"], "Flag image", 1),
        (["Five stars", "image"], "Five stars image", 1),
        (["Take ", "image", " two"], "Take image two", 1),
        (["After images"], "After images", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_DOWN, lines)
    _check_keys(session, keyboard.KEYSYM_UP, lines[-2::-1])


@pytest.mark.native_app
def test_only_displayed_text(web_images: BrowserSession) -> None:
    """Tests line navigation through images when only displayed text is spoken."""

    session = web_images
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    lines: list[_Line] = [
        (["Sun"], "Sun image", 1),
        (["Flag"], "Flag image", 1),
        (["Five stars"], "Five stars image", 1),
        (["Take ", " two"], "Take image two", 1),
        (["After images"], "After images", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_DOWN, lines)


@pytest.mark.native_app
def test_next_and_previous_image(web_images: BrowserSession) -> None:
    """Tests moving to the next and previous image."""

    session = web_images
    helpers.reset_web_state(session)
    images: list[_Line] = [
        (["Flag", "image"], "Flag image", 1),
        (["Five stars", "image"], "Five stars image", 1),
        (["image"], "image", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_G, [(["g", *x], full, cell) for x, full, cell in images])
    for expected, full, cursor in images[-2::-1]:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_G)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["G", *expected]
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)


@pytest.mark.native_app
def test_tab(web_images: BrowserSession) -> None:
    """Tests Tab to a focusable image which has no name."""

    session = web_images
    helpers.reset_web_state(session)
    _check_keys(session, keyboard.KEYSYM_TAB, [(["image"], "image", 1)])
