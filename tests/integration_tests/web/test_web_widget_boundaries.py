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

"""Tests caret navigation around and into compound widgets in browse modes."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_sticky_focus_mode(web_widget_boundaries: BrowserSession) -> None:
    """Orca+A twice enables sticky focus mode and a single press returns to browse mode."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    for count, message in ((2, "Focus mode is sticky."), (1, "Browse mode")):
        session.orca.press_orca_key(keyboard.KEYSYM_A, click_count=count)
        spoken, brailled = helpers.capture(session)
        assert spoken == [message]
        assert brailled[-1] == helpers.BrailleLine(0, message, message, "\x00" * len(message))


@pytest.mark.native_app
@pytest.mark.parametrize(
    "sticky",
    [
        pytest.param(False, id="browse"),
        # Reverse navigation skips the child tree items in Firefox 156.
        pytest.param(
            True,
            id="sticky-browse",
            marks=pytest.mark.skipif(
                version_helpers.firefox_is_older_than_build(157, 0),
                reason="Needs Firefox 157 or later",
            ),
        ),
    ],
)
def test_caret_navigation_through_widgets(
    web_widget_boundaries: BrowserSession, sticky: bool
) -> None:
    """Tests both directions, descending into widgets only in sticky browse mode."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    if sticky:
        session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
        helpers.speech(session)

    lines = [
        "Widget boundaries",
        "Before colors.",
        *(["Red", "Green", "Blue"] if sticky else ["Colors Red"]),
        "After colors.",
        "Before animals.",
        *(["Cat", "Dog", "Bird"] if sticky else ["Animals Cat"]),
        "After animals.",
        "Before food.",
        *(["Fruits", "Apple", "Banana", "Vegetables"] if sticky else ["Food"]),
        "After food.",
        "Before cities.",
        *(["Oslo", "Lima", "Rome"] if sticky else ["Cities Oslo"]),
        "After cities.",
        "End of page.",
    ]
    for key, expected_lines in (
        (keyboard.KEYSYM_DOWN, lines[1:]),
        (keyboard.KEYSYM_UP, list(reversed(lines[:-1]))),
    ):
        for expected in expected_lines:
            keyboard.tap_key(key)
            spoken = helpers.speech(session)
            assert expected in " ".join(spoken), (expected, spoken)
            assert not session.orca.get("DocumentPresenter", "InFocusMode")
            assert session.orca.get("DocumentPresenter", "BrowseModeIsSticky") == sticky


@pytest.mark.native_app
def test_reading_in_browse_mode_after_tree_item_toggles(
    web_widget_boundaries: BrowserSession,
) -> None:
    """Down reads the sibling after collapse and the first child after expansion."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
    assert helpers.speech(session) == ["Browse mode is sticky."]

    for state, speech, text in (
        ("collapsed", ["Vegetables"], "Vegetables TREE LEVEL 1"),
        ("expanded", ["Apple", "tree level 2"], "Apple TREE LEVEL 2"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session)
        assert spoken == [state]
        assert brailled[-1].full == f"Fruits {state} TREE LEVEL 1"

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))

        if state == "collapsed":
            keyboard.tap_key(keyboard.KEYSYM_UP)
            assert helpers.speech(session) == ["Fruits", "collapsed"]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key, line",
    [(keyboard.KEYSYM_DOWN, "After colors."), (keyboard.KEYSYM_UP, "Before colors.")],
    ids=["down", "up"],
)
def test_browse_from_list_box_option(
    web_widget_boundaries: BrowserSession, key: int, line: str
) -> None:
    """After leaving focus mode on Green, the next arrow reads the line outside the list box."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Green"]

    session.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.speech(session) == ["Browse mode"]
    keyboard.tap_key(key)
    spoken, brailled = helpers.capture(session)
    assert spoken == [line]
    assert brailled[-1] == helpers.BrailleLine(1, line, line, "\x00" * len(line))
