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

"""Tests Say All through a control which is replaced when it receives focus."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


@pytest.mark.native_app
def test_say_all_continues_past_replaced_control(
    web_say_all_focus_replacement: BrowserSession,
) -> None:
    """Tests Say All through a button which is replaced by a toolbar when it receives focus."""

    session = web_say_all_focus_replacement
    helpers.reset_web_state(session)
    session.orca.set("DocumentPresenter", "SayAllOnLoad", False)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_R)
    helpers.capture(session, wait_async=True, quiescence=0.5, overall=3.0)

    keyboard.tap_key(ord("h"))
    helpers.capture(session)

    session.orca.call("SayAllPresenter", "SayAll", True)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [
        "Reading start",
        "This is the end of the first message. ",
        "Keep reading to reach the second message.",
        "Show message actions",
        "button",
        "Second message. ",
        "Say All reached the end.",
    ]
    following = "Second message. Say All reached the end."
    assert brailled[-1] == helpers.BrailleLine(
        17, following, "Second message. Say All reached ", "\x00" * len(following)
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["rewind", "forward"]
)
def test_navigate_during_say_all_by_sentence(
    web_say_all_focus_replacement: BrowserSession, key: int
) -> None:
    """Up and Down resume Say All at the adjacent sentence on the same line."""

    session = web_say_all_focus_replacement
    helpers.reset_web_state(session)
    session.orca.set("SayAllPresenter", "Style", "sentence")
    first = "Second message."
    last = "Say All reached the end."
    utterance = last if key == keyboard.KEYSYM_UP else first
    spoken, brailled = helpers.navigate_during_say_all(session, utterance, key)
    assert spoken == ([first + " ", last] if key == keyboard.KEYSYM_UP else [last])
    assert brailled[-1].full == f"{first} {last}"
