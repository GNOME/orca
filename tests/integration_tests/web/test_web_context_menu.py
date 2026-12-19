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

"""Tests native browser context-menu presentation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import browser
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_context_menu(web_context_menu: BrowserSession) -> None:
    """Opens, navigates, and closes the context menu without repeated announcements."""

    session = web_context_menu
    helpers.reset_web_state(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "PresentMnemonics", False)
    session.orca.set("SpeechPresenter", "SpeakWidgetMnemonic", False)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, _brailled = helpers.capture(session)
    assert spoken == ["Tools", "collapsed button", "opens menu", "Focus mode"]

    for _ in range(3):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
        spoken, brailled = helpers.capture(session, quiescence=0.3)
        assert spoken == helpers.expected_for_browser(
            session, ["menu", "opens menu"], firefox=["menu"]
        )
        assert brailled[-1] == helpers.BrailleLine(1, "menu", "menu", "\x00" * 4)

        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == helpers.expected_for_browser(
            session, ["Back Alt+Left Arrow grayed"], firefox=["Reload"]
        )
        text = helpers.expected_for_browser(session, "Back Alt+Left Arrow", firefox="Reload")
        assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))

        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Inspect"]
        text = "Inspect"
        assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))

        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Tools", "collapsed button", "opens menu", "Focus mode"]
        assert brailled[-1] == helpers.BrailleLine(0, "Focus mode", "Focus mode", "\x00" * 10)


@pytest.mark.native_app
def test_reopen_image_context_menu(web_context_menu: BrowserSession) -> None:
    """Presents the image-specific menu item and returns to the image after Escape."""

    session = web_context_menu
    helpers.reset_web_state(session)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "PresentMnemonics", False)
    session.orca.set("SpeechPresenter", "SpeakWidgetMnemonic", False)
    keyboard.tap_key(keyboard.KEYSYM_K)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
        spoken, brailled = helpers.capture(session, quiescence=0.3)
        assert spoken == helpers.expected_for_browser(
            session, ["menu", "opens menu"], firefox=["menu"]
        )
        assert brailled[-1] == helpers.BrailleLine(1, "menu", "menu", "\x00" * 4)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        item = helpers.expected_for_browser(
            session, "Open image in new tab", firefox="Open Image in New Tab"
        )
        spoken, brailled = helpers.capture(session)
        assert spoken == [item]
        assert brailled[-1] == helpers.BrailleLine(1, item, item, "\x00" * len(item))
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        spoken, brailled = helpers.capture(session, quiescence=0.3)
        assert spoken == helpers.expected_for_browser(
            session, ["Blue square", "image"], firefox=["Blue square", "image", "Browse mode"]
        )
        assert brailled[-1] == helpers.expected_for_browser(
            session,
            helpers.BrailleLine(1, "Blue square image", "Blue square image", "\x00" * 17),
            firefox=helpers.BrailleLine(0, "Browse mode", "Browse mode", "\x00" * 11),
        )


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Orca keeps the closed menu as the locus of focus and is silent when it reopens",
    strict=True,
    raises=AssertionError,
)
def test_reopen_context_menu_on_heading(web_context_menu: BrowserSession) -> None:
    """Announces the context menu each time it opens on a nonfocusable heading."""

    session = web_context_menu
    helpers.reset_web_state(session)
    speech = helpers.expected_for_browser(session, ["menu", "opens menu"], firefox=["menu"])
    spoken, brailled = helpers.check_context_menu_reopening(session, speech, "menu", shift_f10=True)
    heading = ["Menu Button", "heading 1", "Browse mode"]
    assert spoken == helpers.expected_for_browser(
        session, ["Orca Web Menu Button ready frame", *heading], firefox=heading
    )
    assert brailled[-1] == helpers.BrailleLine(0, "Browse mode", "Browse mode", "\x00" * 11)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "Tools",
        "collapsed button",
        "opens menu",
        "Sort by",
        "collapsed button",
        "opens menu",
    ]
    text = "Tools collapsed button Sort by collapsed button"
    assert brailled[-1] == helpers.BrailleLine(1, text, text[:32], "\x00" * len(text))


@pytest.mark.native_app
@pytest.mark.xfail(
    browser.selected_browser() == "firefox",
    reason="Orca keeps the closed menu as the locus of focus and is silent when it reopens",
    strict=True,
    raises=AssertionError,
)
@pytest.mark.parametrize("target", ["link", "entry"])
def test_reopen_context_menu_on_link_or_entry(
    web_context_menu: BrowserSession, target: str
) -> None:
    """Returns to the link in browse mode or the entry in focus mode after Escape."""

    session = web_context_menu
    helpers.reset_web_state(session)
    if target == "link":
        keyboard.tap_key(keyboard.KEYSYM_K)
        helpers.capture(session)
        content = ["Return to tools", "link", "Browse mode"]
    else:
        for _ in range(3):
            helpers.tab_and_swallow_presentation(session)
        content = ["Last tool:", "entry", "Focus mode"]

    menu = helpers.expected_for_browser(session, ["menu", "opens menu"], firefox=["menu"])
    spoken, brailled = helpers.check_context_menu_reopening(session, menu, "menu", shift_f10=True)
    assert spoken == helpers.expected_for_browser(
        session, ["Orca Web Menu Button ready frame", *content], firefox=content
    )
    mode = content[-1]
    assert brailled[-1] == helpers.BrailleLine(0, mode, mode, "\x00" * len(mode))
