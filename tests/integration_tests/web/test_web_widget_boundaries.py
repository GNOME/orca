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

# pylint: disable=too-many-locals
"""Tests caret navigation around and into compound widgets in browse modes."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from pathlib import Path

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
    ("command", "message"),
    [
        ("EnableStickyFocusMode", "Focus mode is sticky."),
        ("EnableStickyBrowseMode", "Browse mode is sticky."),
    ],
    ids=["focus", "browse"],
)
def test_close_find_bar_in_sticky_mode(
    web_widget_boundaries: BrowserSession, command: str, message: str
) -> None:
    """Tests closing the browser's find bar in a sticky mode."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    session.orca.call("DocumentPresenter", command, True)
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1].full == message

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_F)
    helpers.capture(session, wait_async=True, quiescence=0.5)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session, wait_async=True)
    heading = ["Widget boundaries", "heading 1"]
    assert spoken == [*heading, message]
    assert brailled[-1].full == message
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == heading
    assert brailled[-1].full == "Widget boundaries h1"


@pytest.mark.native_app
def test_switch_windows_in_sticky_browse_mode(
    web_widget_boundaries: BrowserSession, tmp_path: Path
) -> None:
    """Tests switching to another window and back in sticky browse mode."""

    session = web_widget_boundaries
    helpers.reset_web_state(session)
    message = "Browse mode is sticky."
    session.orca.call("DocumentPresenter", "EnableStickyBrowseMode", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == [message]
    assert brailled[-1].full == message

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Before colors."]
    assert brailled[-1].full == "Before colors."

    title = "Orca Web Widget Boundaries ready"
    with helpers.xterm_window(tmp_path):
        session.reader.drain()
        helpers.focus_window(title)
        spoken, brailled = helpers.capture(session, wait_async=True)
        location = ["Before colors.", message]
        assert spoken == helpers.expected_for_browser(session, [title, *location], firefox=location)
        assert brailled[-1].full == message

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Colors", "List with 3 items", "Red"]
    assert brailled[-1].full == "Red"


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

    items = "List with 3 items"
    animals = f"multi-select {items}"
    fruits = helpers.expected_for_browser(
        session, ("Fruits TREE LEVEL 1", 1), firefox=("Fruits Fruits  TREE LEVEL 1", 8)
    )
    for key in (keyboard.KEYSYM_DOWN, keyboard.KEYSYM_UP):
        down = key == keyboard.KEYSYM_DOWN
        colors = [(["Colors Red", items], "Colors Red list box", 8)]
        pets = [(["Animals Cat", animals], "Animals Cat list box", 9)]
        food = [(["Food", "tree"], "Food tree", 1)]
        cities = [(["Cities Oslo", items], "Cities Oslo list box", 8)]
        if sticky:
            colors = [
                (["Colors", items, "Red"] if down else ["Red"], "Red", 1),
                (["Green"], "Green", 1),
                (["Blue"] if down else ["Colors", items, "Blue"], "Blue", 1),
            ]
            pets = [
                (["Animals", animals, "Cat"] if down else ["Cat"], "Cat", 1),
                (["Dog"], "Dog", 1),
                (["Bird"] if down else ["Animals", animals, "Bird"], "Bird", 1),
            ]
            food = [
                (["Fruits", "expanded", "tree level 1"], *fruits),
                (["Apple", "tree level 2"] if down else ["Apple"], "Apple TREE LEVEL 2", 1),
                (["Banana"] if down else ["Banana", "tree level 2"], "Banana TREE LEVEL 2", 1),
                (["Vegetables", "tree level 1"], "Vegetables TREE LEVEL 1", 1),
            ]
            cities = [
                (["Cities", items, "Oslo"] if down else ["Oslo"], "Oslo", 1),
                (["Lima"], "Lima", 1),
                (["Rome"] if down else ["Cities", items, "Rome"], "Rome", 1),
            ]

        lines = [
            (["Widget boundaries", "heading 1"], "Widget boundaries h1", 1),
            (["Before colors."], "Before colors.", 1),
            *colors,
            (["After colors."], "After colors.", 1),
            (["Before animals."], "Before animals.", 1),
            *pets,
            (["After animals."], "After animals.", 1),
            (["Before food."], "Before food.", 1),
            *food,
            (["After food."], "After food.", 1),
            (["Before cities."], "Before cities.", 1),
            *cities,
            (["After cities."], "After cities.", 1),
            (["End of page."], "End of page.", 1),
        ]
        for speech, text, cursor in lines[1:] if down else lines[-2::-1]:
            keyboard.tap_key(key)
            spoken, brailled = helpers.capture(session)
            assert spoken == speech
            assert brailled[-1] == helpers.BrailleLine(cursor, text, text, "\x00" * len(text))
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
