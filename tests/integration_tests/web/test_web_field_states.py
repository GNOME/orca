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

"""Tests presentation of required, invalid, described, and disclosure field states."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _tab(session: BrowserSession) -> list[str]:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    return helpers.speech(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("verbosity", "role"), [("brief", "entry"), ("verbose", "multi-line entry")]
)
def test_text_field_roles(web_field_states: BrowserSession, verbosity: str, role: str) -> None:
    """Tabs through native and ARIA text fields and hears which are read-only and multi-line."""

    session = web_field_states
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "VerbosityLevel", verbosity)
    for _ in range(5):
        helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    text = helpers.expected_for_browser(session, "First line.\nSecond line.", firefox="First line.")
    # Firefox began exposing READ_ONLY in https://bugzilla.mozilla.org/show_bug.cgi?id=1356018
    read_only, rdonly = "read only ", " rdonly"
    if version_helpers.firefox_is_older_than_build(162, 20261110053316):
        read_only, rdonly = "", ""
    assert spoken == ["Notes", f"{read_only}{role}", text, "Focus mode"]
    assert [line.full for line in brailled[-2:]] == [f"Notes {text}{rdonly}", "Focus mode"]

    for expected_speech, expected_braille in (
        (["Code", f"{read_only}entry", "ABC", "selected"], f"Code ABC{rdonly}"),
        (["Alias", "entry", "Robin"], "Alias Robin $l"),
        (["Comments", role, "A comment."], "Comments A comment. $l"),
        (["Reference", f"{read_only}entry", "DEF"], f"Reference DEF{rdonly}"),
        (["History", f"{read_only}{role}", "A note."], f"History A note.{rdonly}"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected_speech
        assert brailled[-1].full == expected_braille


@pytest.mark.native_app
def test_field_state_announcements_on_focus(web_field_states: BrowserSession) -> None:
    """Tests that required, invalid, and described states are announced as fields gain focus."""

    session = web_field_states
    helpers.reset_web_state(session)

    # Firefox exposes INVALID_ENTRY on this empty required field; Chromium omits it.
    assert _tab(session) == helpers.expected_for_browser(
        session,
        ["Name", "entry required", "Focus mode"],
        firefox=["Name", "entry required", "invalid entry", "Focus mode"],
    )
    assert _tab(session) == ["Email", "entry", "invalid entry"]
    assert _tab(session) == ["Password", "password text", "At least eight characters."]
    assert _tab(session) == ["City", "entry", "Where you live now."]
    # Firefox maps summary to a push button; Chromium maps it to a toggle button.
    assert _tab(session) == [
        "More options",
        helpers.expected_for_browser(
            session, "toggle button collapsed", firefox="collapsed button"
        ),
        "Browse mode",
    ]


@pytest.mark.native_app
@helpers.xfail_firefox_caret_tab()
def test_disclosure_expand_and_collapse(web_field_states: BrowserSession) -> None:
    """Tests that activating a disclosure widget announces the expanded and collapsed states."""

    session = web_field_states
    helpers.reset_web_state(session)

    for _ in range(5):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.speech(session) == ["expanded"]
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.speech(session) == ["collapsed"]


@pytest.mark.native_app
@pytest.mark.parametrize("automatic_focus_mode", [False, True])
def test_reading_native_disclosure_content(
    web_field_states: BrowserSession, automatic_focus_mode: bool
) -> None:
    """Tests that expanding native details leaves its content readable in browse mode."""

    session = web_field_states
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    session.reader.drain(quiescence_timeout=0.5, overall_timeout=3.0)
    session.reader.reset()
    helpers.reset_web_state(session)
    session.orca.set("StructuralNavigator", "TriggersFocusMode", automatic_focus_mode)
    session.orca.set("CaretNavigator", "TriggersFocusMode", automatic_focus_mode)

    collapsed = helpers.expected_for_browser(
        session,
        helpers.BrailleLine(
            1,
            "& y More options collapsed toggle button",
            "& y More options collapsed toggl",
            "\x00" * 40,
        ),
        firefox=helpers.BrailleLine(
            1, "More options collapsed button", "More options collapsed button", "\x00" * 29
        ),
    )
    expanded = helpers.expected_for_browser(
        session,
        helpers.BrailleLine(
            1,
            "& y More options expanded toggle button",
            "& y More options expanded toggle",
            "\x00" * 39,
        ),
        firefox=helpers.BrailleLine(
            1, "More options expanded button", "More options expanded button", "\x00" * 28
        ),
    )

    keyboard.tap_key(keyboard.KEYSYM_B)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "b",
        "More options",
        helpers.expected_for_browser(
            session, "toggle button collapsed", firefox="collapsed button"
        ),
    ]
    assert brailled[-1] == collapsed
    assert not session.orca.get("DocumentPresenter", "InFocusMode")

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["expanded"]
    assert brailled[-1] == expanded
    assert not session.orca.get("DocumentPresenter", "InFocusMode")

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Extra content."]
    assert brailled[-1] == helpers.BrailleLine(1, "Extra content.", "Extra content.", "\x00" * 14)
    assert not session.orca.get("DocumentPresenter", "InFocusMode")

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "More options",
        helpers.expected_for_browser(session, "toggle button expanded", firefox="expanded button"),
    ]
    assert brailled[-1] == expanded
    assert not session.orca.get("DocumentPresenter", "InFocusMode")

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["collapsed"]
    assert brailled[-1] == collapsed
    assert not session.orca.get("DocumentPresenter", "InFocusMode")
