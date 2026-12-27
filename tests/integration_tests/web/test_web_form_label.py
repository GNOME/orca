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

"""Tests presentation of the labels of form fields."""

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
def test_say_all_from_label_keeps_control_name(web_form_label: BrowserSession) -> None:
    """A label filtered out of Say All must not also suppress its control's name."""

    session = web_form_label
    helpers.reset_web_state(session)
    for _ in range(4):
        helpers.tab_and_swallow_presentation(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert " ".join(helpers.speech(session)) == "Name entry Jane Doe"


@pytest.mark.native_app
@pytest.mark.parametrize("only_displayed", [False, True], ids=["all", "only-displayed-text"])
def test_line_navigation(web_form_label: BrowserSession, only_displayed: bool) -> None:
    """Tests line navigation through entries which are labelled in different ways."""

    session = web_form_label
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", only_displayed)
    role = [] if only_displayed else ["entry"]
    lines: list[_Line] = [
        (["Search here", *role], "Search here  $l", 13),
        (["Phone", *role, " ext 5"], "Phone  $l ext 5", 7),
        (["Street"], "Street", 1),
        (["and number"], "and number", 1),
        (["Street and number", *role], "Street and number  $l", 19),
        (["About you"], "About you", 1),
    ]
    _check_keys(session, keyboard.KEYSYM_DOWN, lines)
    _check_keys(session, keyboard.KEYSYM_UP, lines[-2::-1])


@pytest.mark.native_app
def test_next_and_previous_entry(web_form_label: BrowserSession) -> None:
    """Tests moving to the next and previous entry."""

    session = web_form_label
    helpers.reset_web_state(session)
    entries: list[_Line] = [
        (["Search here", "entry"], "Search here  $l", 13),
        (["Phone", "entry"], "Phone  $l", 7),
        (["Street and number", "entry"], "Street and number  $l", 19),
    ]
    _check_keys(session, keyboard.KEYSYM_E, [(["e", *x], full, cell) for x, full, cell in entries])
    for expected, full, cursor in entries[-2::-1]:
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_E)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["E", *expected]
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)


@pytest.mark.native_app
def test_tab(web_form_label: BrowserSession) -> None:
    """Tests Tab and Shift+Tab through entries which are labelled in different ways."""

    session = web_form_label
    helpers.reset_web_state(session)
    phone: _Line = (["Phone", "entry"], "Phone  $l", 7)
    lines: list[_Line] = [
        (["Search here", "entry", "Focus mode"], "Focus mode", 0),
        phone,
        (["Street and number", "entry"], "Street and number  $l", 19),
    ]
    _check_keys(session, keyboard.KEYSYM_TAB, lines)
    for expected, full, cursor in (phone, (["Search here", "entry"], "Search here  $l", 13)):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == expected
        assert (brailled[-1].full, brailled[-1].cursor_cell) == (full, cursor)
