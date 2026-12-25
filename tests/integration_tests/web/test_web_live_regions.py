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

"""Tests announcement of aria-live region updates in web content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom(web_live_regions: BrowserSession) -> None:
    """Tests Down-arrow caret navigation through the page's buttons (layout mode on)."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for expected in _TOP_TO_BOTTOM:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_top_to_bottom_layout_off(web_live_regions: BrowserSession) -> None:
    """Tests the same Down-arrow navigation with layout mode disabled."""

    session = web_live_regions
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    for expected in _TOP_TO_BOTTOM:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.speech(session) == expected


_TOP_TO_BOTTOM = (
    ["Save", "button"],
    ["Break", "button"],
    ["Quiet", "button"],
    ["Status", "button"],
    ["status bar", "blank"],
    ["Remove", "button"],
    ["Removable"],
)


_BOTTOM_TO_TOP = (
    ["Fill", "button"],
    ["Finalize", "button"],
    ["Append", "button"],
    ["Rewrite", "button"],
    ["blank"],
    ["Bezel", "button"],
    ["Removable"],
    ["Remove", "button"],
    ["status bar", "blank"],
    ["Status", "button"],
    ["Quiet", "button"],
    ["Break", "button"],
    ["Save", "button"],
    ["Live regions", "heading 1"],
)


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top(web_live_regions: BrowserSession) -> None:
    """Tests Up-arrow caret navigation from the bottom of the page (layout mode on)."""

    session = web_live_regions
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)

    for expected in _BOTTOM_TO_TOP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


@pytest.mark.native_app
def test_caret_navigation_bottom_to_top_layout_off(web_live_regions: BrowserSession) -> None:
    """Tests the same Up-arrow navigation with layout mode disabled."""

    session = web_live_regions
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", False)
    helpers.move_to_bottom(session)
    for expected in _BOTTOM_TO_TOP:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        assert helpers.speech(session) == expected


def _tab_to_button(session: BrowserSession, name: str) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [name, "button"]
    assert brailled[-1].full == f"{name} button"


def _check_message(session: BrowserSession, *messages: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == list(messages)
    message = messages[-1]
    assert brailled[-1] == helpers.BrailleLine(0, message, message[:32], "\x00" * len(message))


@pytest.mark.native_app
def test_live_region_monitoring(web_live_regions: BrowserSession) -> None:
    """Orca distinguishes an empty history from disabled live region support."""

    session = web_live_regions
    helpers.reset_web_state(session)
    (previous, mods), (following, next_mods) = session.orca.available_keybindings(2)
    with (
        session.orca.bound_command("present_previous_live_region_message", previous, mods),
        session.orca.bound_command("present_next_live_region_message", following, next_mods),
    ):
        for key in (previous, following):
            session.orca.press_bound_key(key)
            _check_message(session, "No live region messages")

        session.orca.press_orca_key(keyboard.KEYSYM_BACKSLASH)
        try:
            _check_message(session, "Live regions disabled")
            session.orca.press_bound_key(previous)
            _check_message(session, "Live region support is disabled")
        finally:
            session.orca.press_orca_key(keyboard.KEYSYM_BACKSLASH)
        _check_message(session, "Live regions enabled")


@pytest.mark.native_app
def test_cycle_live_region_politeness(web_live_regions: BrowserSession) -> None:
    """Orca announces each new politeness level for the current live region."""

    session = web_live_regions
    helpers.reset_web_state(session)
    for name in ("Save", "Break", "Quiet", "Status", "Remove"):
        _tab_to_button(session, name)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Removable"]
    assert brailled[-1].full == "Removable"

    ((advance, modifiers),) = session.orca.available_keybindings(1)
    with session.orca.bound_command("advance_live_politeness", advance, modifiers):
        for level in ("assertive", "off", "polite"):
            session.orca.press_bound_key(advance)
            _check_message(session, f"setting live region to {level}")


@pytest.mark.native_app
def test_live_region_politeness(web_live_regions: BrowserSession) -> None:
    """Orca announces polite and assertive updates and omits silent updates from history."""

    session = web_live_regions
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Save", "button"]
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Changes saved"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Break", "button"]
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Connection lost"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Quiet", "button"]
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session) == []

    (previous, mods), (following, next_mods) = session.orca.available_keybindings(2)
    with (
        session.orca.bound_command("present_previous_live_region_message", previous, mods),
        session.orca.bound_command("present_next_live_region_message", following, next_mods),
    ):
        for key, messages in (
            (previous, ["Connection lost"]),
            (previous, ["Changes saved"]),
            (previous, ["Top", "Changes saved"]),
            (following, ["Connection lost"]),
            (following, ["Bottom", "Connection lost"]),
        ):
            session.orca.press_bound_key(key)
            _check_message(session, *messages)


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_status_role_live_region_is_announced(web_live_regions: BrowserSession) -> None:
    """Tests that an update to a polite role=status live region is announced."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Status", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Status updated"]


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_live_region_with_icon_content_is_announced_by_name(
    web_live_regions: BrowserSession,
) -> None:
    """Tests that an atomic live region whose only content is an icon is announced by its name."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(6):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Bezel", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Play"]


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_live_region_child_removal_is_silent(web_live_regions: BrowserSession) -> None:
    """Tests that removing a child of a polite live region away from focus is not announced."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(5):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Remove", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session, wait_async=True) == ([], [])


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_busy_live_region_rewritten_in_place(web_live_regions: BrowserSession) -> None:
    """Tests that a region rewritten while aria-busy is announced once it is no longer busy."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(7):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Rewrite", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["First second third"]


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_busy_live_region_finalized_with_its_content(web_live_regions: BrowserSession) -> None:
    """Tests that clearing aria-busy along with a final rewrite yields one announcement."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(9):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Finalize", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Complete rewritten answer"]


@pytest.mark.native_app
def test_live_region_inserted_empty_and_then_filled(web_live_regions: BrowserSession) -> None:
    """Tests adding an empty live region to the page and then putting text in it."""

    session = web_live_regions
    helpers.reset_web_state(session)

    for _ in range(10):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.speech(session) == ["Fill", "button"]

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.speech(session, wait_async=True) == ["Message read"]


def _reload(session: BrowserSession) -> None:
    """Clears earlier updates so the buttons change the contents of their live regions."""

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    session.reader.drain(quiescence_timeout=0.5, overall_timeout=3.0)
    helpers.reset_web_state(session)


@pytest.mark.native_app
def test_last_live_region(web_live_regions: BrowserSession) -> None:
    """Y moves to the last live region and presents its contents."""

    session = web_live_regions
    _reload(session)
    _tab_to_button(session, "Save")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Changes saved"]
    assert brailled == [helpers.BrailleLine(0, "Changes saved", "Changes saved", "\x00" * 13)]

    _tab_to_button(session, "Break")
    keyboard.tap_key(keyboard.KEYSYM_Y)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["y", "Changes saved"]
    assert brailled == [helpers.BrailleLine(1, "Changes saved", "Changes saved", "\x00" * 13)]


@pytest.mark.native_app
def test_restore_live_regions(web_live_regions: BrowserSession) -> None:
    """Orca suppresses live updates until the user restores the politeness levels."""

    session = web_live_regions
    _reload(session)
    ((toggle, modifiers),) = session.orca.available_keybindings(1)
    with session.orca.bound_command("toggle_live_region_presentation", toggle, modifiers):
        session.orca.press_bound_key(toggle)
        try:
            _check_message(session, "All live regions set to off")
            _tab_to_button(session, "Save")
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            assert helpers.capture(session, wait_async=True, overall=1.0) == ([], [])
        finally:
            session.orca.press_bound_key(toggle)
        _check_message(session, "live regions politeness levels restored")

    _tab_to_button(session, "Break")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Connection lost"]
    assert brailled == [helpers.BrailleLine(0, "Connection lost", "Connection lost", "\x00" * 15)]


@pytest.mark.native_app
def test_live_regions_disabled(web_live_regions: BrowserSession) -> None:
    """Tests live region commands and updates when live regions are disabled."""

    session = web_live_regions
    _reload(session)
    ((key, modifiers),) = session.orca.available_keybindings(1)
    session.orca.press_orca_key(keyboard.KEYSYM_BACKSLASH)
    try:
        _check_message(session, "Live regions disabled")
        for command in (
            "present_previous_live_region_message",
            "present_next_live_region_message",
            "advance_live_politeness",
            "toggle_live_region_presentation",
        ):
            with session.orca.bound_command(command, key, modifiers):
                session.orca.press_bound_key(key)
                _check_message(session, "Live region support is disabled")

        _tab_to_button(session, "Save")
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        assert helpers.capture(session, wait_async=True, overall=1.0) == ([], [])
    finally:
        session.orca.press_orca_key(keyboard.KEYSYM_BACKSLASH)
    _check_message(session, "Live regions enabled")

    _tab_to_button(session, "Break")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Connection lost"]
    assert brailled == [helpers.BrailleLine(0, "Connection lost", "Connection lost", "\x00" * 15)]
