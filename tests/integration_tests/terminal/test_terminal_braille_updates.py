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

"""Integration tests for braille updates during continuous terminal output."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
@pytest.mark.parametrize("navigate", [False, True], ids=["live-updates", "review-command"])
def test_flat_review_updates(terminal_updates: NativeAppSession, navigate: bool) -> None:
    """Limits background updates without losing the final text or the review position."""

    session = terminal_updates
    terminal_helpers.settle(session)
    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    helpers.toggle_flat_review(session)
    keyboard.tap_key(keyboard.KEYSYM_F5)
    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    assert helpers.capture(session) == (
        ["value 000\n"],
        [helpers.BrailleLine(1, "value 000 $l", "value 000 $l", "\x00" * 12)],
    )
    if navigate:
        time.sleep(1.0)
        session.reader.reset()
        session.orca.press_orca_key(keyboard.KEYSYM_KP_HOME)

    start = time.monotonic()
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.4, overall=6.0)
    if not navigate:
        while not brailled or brailled[-1].full != "value 100 $l":
            remaining = start + 10.0 - time.monotonic()
            if remaining <= 0:
                break
            speech, lines = helpers.capture(
                session, wait_async=True, quiescence=0.4, overall=remaining
            )
            spoken.extend(speech)
            brailled.extend(lines)
        elapsed = time.monotonic() - start
        assert spoken == []
        # Allow scheduling slack, but reject refreshing on every output event.
        assert 2 <= len(brailled) <= int(elapsed / 0.2) + 4
        assert brailled[-1] == helpers.BrailleLine(1, "value 100 $l", "value 100 $l", "\x00" * 12)
        return

    assert spoken == ["anchor\n"]
    anchor = helpers.BrailleLine(1, "anchor $l", "anchor $l", "\x00" * 9)
    # Output already queued before the command may precede the new review position.
    first_anchor = brailled.index(anchor)
    assert all(line == anchor for line in brailled[first_anchor:])

    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
    assert helpers.capture(session) == (
        ["value 100\n"],
        [helpers.BrailleLine(1, "value 100 $l", "value 100 $l", "\x00" * 12)],
    )
    keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
    assert helpers.capture(session) == (["anchor\n"], [anchor])
