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

"""Tests for controls that recreate or relabel themselves in response to focus and activation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_focus_replaces_element(web_focus_mutations: BrowserSession) -> None:
    """Tests that focusing a self-replacing button announces the recreated element."""

    session = web_focus_mutations
    helpers.reset_web_state(session)

    # The button's onfocus destroys the original DOM node and focuses a new one.
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session, wait_async=True) == (
        ["Replacement button", "button"],
        [
            helpers.BrailleLine(
                1, "Replacement button button", "Replacement button button", "\x00" * 25
            ),
        ],
    )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_similar_relabel_is_suppressed(web_focus_mutations: BrowserSession) -> None:
    """Tests that relabeling the focused button to a near-identical name is not spoken."""

    session = web_focus_mutations
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Save", "button"],
        [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)],
    )

    # "Save" -> "Saved" exceeds the name-similarity threshold, so we suppress speech.
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == []
    assert brailled[-1:] == helpers.expected_for_browser(
        session,
        [],
        firefox=[helpers.BrailleLine(1, "Saved button", "Saved button", "\x00" * 12)],
    )


@pytest.mark.native_app
@helpers.skip_firefox_caret_tab()
def test_distinct_relabel_is_announced(web_focus_mutations: BrowserSession) -> None:
    """Tests that relabeling the focused button to a distinct name re-announces it."""

    session = web_focus_mutations
    helpers.reset_web_state(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    helpers.capture(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Refresh", "button"],
        [helpers.BrailleLine(1, "Refresh button", "Refresh button", "\x00" * 14)],
    )

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Loading complete"]
    assert brailled[-1] == helpers.BrailleLine(
        1, "Loading complete button", "Loading complete button", "\x00" * 23
    )


@pytest.mark.native_app
def test_focus_change_in_sticky_browse_mode(web_focus_mutations: BrowserSession) -> None:
    """Tests the page changing focus in sticky browse mode."""

    session = web_focus_mutations
    helpers.reset_web_state(session)
    for key, speech, braille in (
        (keyboard.KEYSYM_2, ["2", "Notes", "heading 2"], "Notes h2"),
        (keyboard.KEYSYM_DOWN, ["Edit note", "button"], "Edit note button"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled[-1].full == braille

    message = "Browse mode is sticky."
    session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1].full == message

    for key, speech in (
        (keyboard.KEYSYM_RETURN, []),
        (keyboard.KEYSYM_KP_ENTER, ["Edit note", "button"]),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == speech
        assert brailled[-1].full == "Edit note button"
