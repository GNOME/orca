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

"""Tests announcement of a modal dialog and an alert in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom(web_dialogs: BrowserSession) -> None:
    """Tests Down-arrow caret navigation through the page's buttons (layout mode on)."""

    session = web_dialogs
    helpers.reset_web_state(session)

    for expected in (
        ["Open dialog", "button"],
        ["Open colors", "button"],
        ["Trigger alert", "button"],
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom_layout_off(web_dialogs: BrowserSession) -> None:
    """Tests the same Down-arrow navigation with layout mode disabled."""

    session = web_dialogs
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    for expected in (
        ["Open dialog", "button"],
        ["Open colors", "button"],
        ["Trigger alert", "button"],
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


_BOTTOM_TO_TOP = (
    ["Trigger alert", "button"],
    ["Open colors", "button"],
    ["Open dialog", "button"],
    ["Dialogs", "heading 1"],
)


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top(web_dialogs: BrowserSession) -> None:
    """Tests Up-arrow caret navigation from the bottom of the page (layout mode on)."""

    session = web_dialogs
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    for expected in _BOTTOM_TO_TOP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top_layout_off(web_dialogs: BrowserSession) -> None:
    """Tests the same Up-arrow navigation with layout mode disabled."""

    session = web_dialogs
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    helpers.move_to_bottom(session)
    for expected in _BOTTOM_TO_TOP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
@pytest.mark.parametrize(
    "tab_count, name, text, button",
    [
        (1, "Confirm deletion", "Delete this item?", "OK"),
        (2, "Colors", "Choose one.", "Blue"),
    ],
    ids=["label", "heading"],
)
def test_dialog_appearance(
    web_dialogs: BrowserSession, tab_count: int, name: str, text: str, button: str
) -> None:
    """Tests opening dialogs which are named by a label and by a heading."""

    session = web_dialogs
    helpers.reset_web_state(session)
    for _ in range(tab_count):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    try:
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [name, f"dialog {text}", button, "button"]
        assert brailled[-1].full == f"{button} button"
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session, wait_async=True)


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Gecko maps ARIA alert to AT-SPI ALERT instead of NOTIFICATION: "
    "https://www.w3.org/TR/core-aam-1.2/#role-map-alert",
    raises=AssertionError,
    strict=True,
)
def test_alert_announcement(web_dialogs: BrowserSession) -> None:
    """Tests that activating Trigger alert announces the alert text."""

    session = web_dialogs
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Open dialog", "button"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Open colors", "button"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Trigger alert", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Item deleted"]
