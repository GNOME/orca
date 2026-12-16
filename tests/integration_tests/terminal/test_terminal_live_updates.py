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

"""Integration tests for terminal content changing in place during flat review."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers
from tests.integration_tests.apps import terminal
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplayAccessible::characterRect() uses cell offsets inconsistent "
        "with inherited textAtOffset()"
        " (https://bugs.kde.org/show_bug.cgi?id=528946)"
    ),
    raises=AssertionError,
    strict=True,
)


def _navigate_to_c1_line(session: NativeAppSession) -> None:
    """Moves flat review to the c1/c2 output line and discards the output."""

    terminal_helpers.review_first_line(session)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    session.orca.call("FlatReviewPresenter", "GoNextLine", True)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


@pytest.mark.native_app
def test_flat_review_speaks_live_update(terminal_flatrev: NativeAppSession) -> None:
    """Tests that a terminal line changing in place is spoken when SpeaksUpdates is on."""

    session = terminal_flatrev
    terminal_helpers.settle(session)

    terminal_helpers.type_text("bash t.sh")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    time.sleep(0.5)

    session.orca.set("FlatReviewPresenter", "SpeaksUpdates", True)
    helpers.toggle_flat_review(session)
    _navigate_to_c1_line(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    assert helpers.capture(session) == (
        ["c1\n"],
        [helpers.BrailleLine(1, "c1 $l", "c1 $l", "\x00" * 5)],
    )

    spoken, brailled = helpers.capture(session, wait_async=True, overall=5.0)
    assert spoken == ["c2\n"]
    expected_line = helpers.BrailleLine(1, "c2 $l", "c2 $l", "\x00" * 5)
    assert brailled in ([expected_line], [expected_line, expected_line])

    session.orca.set("FlatReviewPresenter", "SpeaksUpdates", False)
    helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_flat_review_silent_live_update_when_disabled(
    terminal_flatrev: NativeAppSession,
) -> None:
    """Tests that a terminal line changing in place is not spoken when SpeaksUpdates is off."""

    session = terminal_flatrev
    terminal_helpers.settle(session)

    terminal_helpers.type_text("bash t.sh")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    time.sleep(0.5)

    helpers.toggle_flat_review(session)
    _navigate_to_c1_line(session)

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    assert helpers.capture(session) == (
        ["c1\n"],
        [helpers.BrailleLine(1, "c1 $l", "c1 $l", "\x00" * 5)],
    )

    spoken, brailled = helpers.capture(session, wait_async=True, overall=5.0)
    assert spoken == []
    expected_line = helpers.BrailleLine(1, "c2 $l", "c2 $l", "\x00" * 5)
    assert brailled in ([expected_line], [expected_line, expected_line])

    helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_flat_review_location_survives_terminal_live_update(
    terminal_review_update: NativeAppSession,
) -> None:
    """Tests that a terminal update does not undo a preceding flat-review command."""

    session = terminal_review_update
    terminal_helpers.settle(session)

    terminal_helpers.type_text("bash review.sh")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    time.sleep(0.5)

    original_layout = session.orca.get("CommandManager", "KeyboardLayoutIsDesktop")
    assert session.orca.get("CommandManager", "LaptopModifierKeys")[0] == "Caps_Lock"
    if original_layout:
        session.orca.call("CommandManager", "ToggleKeyboardLayout", False)
    assert not session.orca.get("CommandManager", "KeyboardLayoutIsDesktop")
    session.orca.set("FlatReviewPresenter", "FocusTracking", 2)
    session.orca.press_orca_key(keyboard.KEYSYM_P)
    helpers.capture(session)
    try:
        session.orca.press_orca_key(keyboard.KEYSYM_U)
        anchor = (["anchor\n"], [helpers.BrailleLine(1, "anchor $l", "anchor $l", "\x00" * 9)])
        assert helpers.capture(session) == anchor

        helpers.capture(session, wait_async=True, overall=6.0)
        session.reader.reset()
        session.orca.call("FlatReviewPresenter", "PresentLine", True)
        assert helpers.capture(session) == anchor
    finally:
        session.orca.press_orca_key(keyboard.KEYSYM_P)
        helpers.capture(session)
        session.orca.set("FlatReviewPresenter", "FocusTracking", 1)
        if original_layout:
            session.orca.call("CommandManager", "ToggleKeyboardLayout", False)


@pytest.mark.native_app
@pytest.mark.xfail(
    terminal.selected_toolkit() != "konsole",
    strict=True,
    raises=AssertionError,
    reason="Flat review does not refresh the line after a braille command.",
)
def test_braille_line_down_live_update(terminal_flatrev: NativeAppSession) -> None:
    """Line Down shows the changing terminal line and braille follows its update silently."""

    session = terminal_flatrev
    terminal_helpers.settle(session)
    terminal_helpers.type_text("bash t.sh")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("c1")
    session.reader.drain()

    session.orca.press_braille_key("TOP_LEFT")
    helpers.capture(session)
    if terminal.selected_toolkit() == "konsole":
        session.orca.press_braille_key("LNDN")
        helpers.capture(session)
    session.orca.press_braille_key("LNDN")
    assert helpers.capture(session) == (
        [],
        [helpers.BrailleLine(1, "c1 $l", "c1 $l", "\x00" * 5)],
    )

    spoken, brailled = helpers.capture(session, wait_async=True, overall=5.0)
    assert spoken == []
    expected_line = helpers.BrailleLine(1, "c2 $l", "c2 $l", "\x00" * 5)
    assert brailled in ([expected_line], [expected_line, expected_line])
