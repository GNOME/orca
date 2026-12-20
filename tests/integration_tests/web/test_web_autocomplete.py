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

"""Tests an ARIA autocomplete combobox's listbox navigation and the alert it raises on submit."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _popup_description(session: BrowserSession) -> str:
    # Firefox exposes HAS_POPUP without a type; Chromium exposes haspopup=listbox.
    return helpers.expected_for_browser(session, "opens listbox", firefox="opens popup")


@pytest.mark.native_app
def test_structural_navigation_then_typing(web_autocomplete: BrowserSession) -> None:
    """A popup entry reached structurally must accept typing after entering focus mode."""

    session = web_autocomplete
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_C)
    assert helpers.speech(session) == [
        "c",
        "Fruit",
        "editable combo box",
        _popup_description(session),
    ]

    session.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.speech(session) == ["Focus mode"]
    for key in "kiwi":
        keyboard.tap_key(ord(key))
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.speech(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["kiwi", "selected"]
    assert brailled[-1] == helpers.BrailleLine(
        11, "Fruit kiwi $l", "Fruit kiwi $l", "\x00" * 6 + "\xc0" * 4 + "\x00" * 3
    )
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    helpers.speech(session)


@pytest.mark.native_app
def test_combobox_listbox_navigation(web_autocomplete: BrowserSession) -> None:
    """Tests opening the listbox and moving selection through the option list."""

    session = web_autocomplete
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == [
        "Fruit",
        "editable combo box",
        _popup_description(session),
        "Focus mode",
    ]

    # Down opens the popup and lands on the first option; further arrows move selection.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Apricot"]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Apple"]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Avocado"]
    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.speech(session) == ["Apple"]

    # Close the popup so the combobox is pristine for the next test (session-scoped app).
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko maps ARIA alert to AT-SPI ALERT instead of NOTIFICATION: "
    "https://www.w3.org/TR/core-aam-1.2/#role-map-alert",
    raises=AssertionError,
    strict=True,
)
@helpers.xfail_firefox_caret_tab()
def test_alert_region_announced(web_autocomplete: BrowserSession) -> None:
    """Tests that populating a role=alert region after activating Submit is announced."""

    session = web_autocomplete
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == [
        "Fruit",
        "editable combo box",
        _popup_description(session),
        "Focus mode",
    ]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Submit", "button", "Browse mode"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Form could not be submitted"]


def _entry_line(session: BrowserSession, text: str, cursor: int) -> helpers.BrailleLine:
    # Firefox reports a caret offset of -1 for the entry while it has an active descendant.
    cursor = helpers.expected_for_browser(session, cursor, firefox=6)
    full = f"Fruit {text} $l"
    return helpers.BrailleLine(cursor, full, full, "\x00" * len(full))


@pytest.mark.native_app
def test_entry_navigation_and_typing_after_suggestion(web_autocomplete: BrowserSession) -> None:
    """Tests caret navigation and typing in the entry after arrowing to a suggestion."""

    session = web_autocomplete
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    for letter in "ap":
        keyboard.tap_key(ord(letter))
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Apple"]

    for key, character, cursor in (
        (keyboard.KEYSYM_LEFT, "p", 8),
        (keyboard.KEYSYM_LEFT, "a", 7),
        (keyboard.KEYSYM_RIGHT, "p", 8),
        (keyboard.KEYSYM_HOME, "a", 7),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [character]
        assert brailled[-1] == _entry_line(session, "ap", cursor)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Avocado"]
    assert brailled[-1] == helpers.BrailleLine(1, "Avocado", "Avocado", "\x00" * 7)

    keyboard.tap_key(ord("x"))
    spoken, brailled = helpers.capture(session)
    assert spoken == ["x"]
    assert brailled[-1] == _entry_line(session, "xap", 8)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Apricot"]

    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["x"]
    assert brailled[-1] == _entry_line(session, "ap", 7)

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
