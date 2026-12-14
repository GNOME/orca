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

"""Helpers for testing native text selection on the web."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import pytest

from . import helpers, version_helpers
from .harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .orca_fixtures import BrowserSession

LONG_PARAGRAPH = (
    "This is a sufficiently long paragraph of body text so that it qualifies as a "
    "large object for structural navigation, which targets substantial chunks of "
    "readable prose rather than short fragments or individual controls."
)

_ATSPI_VERSION = version_helpers.atspi_version()
# Chromium's document-selection bugs are exposed with AT-SPI 2.61.2 and the
# 2.60.7/2.58.9 backports, where Orca enables the document-selection API.
USES_DOCUMENT_SELECTION = (
    version_helpers.version_at_least(_ATSPI_VERSION, 2, 61, 2)
    or (_ATSPI_VERSION[:2] == (2, 60) and _ATSPI_VERSION[2] >= 7)
    or (_ATSPI_VERSION[:2] == (2, 58) and _ATSPI_VERSION[2] >= 9)
)


@contextlib.contextmanager
def native_selection(session: BrowserSession) -> Iterator[None]:
    """Runs the block in browse mode, where the browser's own caret performs the selection."""

    helpers.reset_web_state(session)
    assert not session.orca.get("DocumentPresenter", "InFocusMode")
    yield


def select_character(session: BrowserSession, key: str) -> list[str]:
    """Extends or retracts the browser's native selection by one character."""

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
    return helpers.speech(session)


def select_word(session: BrowserSession, key: int, *, release_modifiers: bool = False) -> list[str]:
    """Extends or retracts the browser's native selection by one word."""

    if release_modifiers:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], key)
        return helpers.speech(session)

    # Early modifier release can make Orca classify selection as word navigation.
    keyboard.press_key(keyboard.KEYSYM_CONTROL_L)
    keyboard.press_key(keyboard.KEYSYM_SHIFT_L)
    try:
        keyboard.tap_key(key)
        return helpers.speech(session)
    finally:
        keyboard.release_key(keyboard.KEYSYM_SHIFT_L)
        keyboard.release_key(keyboard.KEYSYM_CONTROL_L)


def select_line(session: BrowserSession, key: int) -> list[str]:
    """Extends or retracts the browser's native selection by one line."""

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
    return helpers.speech(session)


def assert_walks(
    selected: list[list[str]],
    unselected: list[list[str]],
    expected_selected: list[list[str]],
    expected_unselected: list[list[str]],
) -> None:
    """Asserts both walks after all keystrokes have been sent."""

    if (selected, unselected) != (expected_selected, expected_unselected):
        pytest.fail(
            f"Selected speech:\n{selected!r}\n\nUnselected speech:\n{unselected!r}",
            pytrace=False,
        )
