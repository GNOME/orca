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

# pylint: disable=too-many-arguments
"""Tests a Qt dialog with a disclosure button."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_SELECTABLE = "This label is selectable!"
_AGREEMENT = "I read and agreed to everything!"


def _press(
    session: NativeAppSession,
    key: int,
    speech: list[str],
    line: str,
    *,
    shift: bool = False,
    cursor: int = 1,
    mask: str | None = None,
) -> None:
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L] if shift else [], key)
    spoken, brailled = helpers.capture(session)
    assert spoken == speech
    assert brailled[-1] == helpers.BrailleLine(
        cursor, line, line[:32], mask if mask is not None else "\x00" * len(line)
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("verbosity", "role"), [("brief", "read only text"), ("verbose", "read only multi-line text")]
)
def test_disclosure_navigation(qt_disclosure: NativeAppSession, verbosity: str, role: str) -> None:
    """Tabs through the disclosed controls and skips them when the panel is closed."""

    session = qt_disclosure
    session.orca.set("SpeechPresenter", "VerbosityLevel", verbosity)
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    tab = keyboard.KEYSYM_TAB
    space = keyboard.KEYSYM_SPACE
    _press(session, tab, ["Details check box not checked", "Enter"], "< > Details check box")
    _press(session, tab, ["Done button", "Enter"], "Done button Enter")
    _press(
        session,
        tab,
        ["Details check box not checked", "Enter"],
        "< > Details check box",
        shift=True,
    )
    _press(session, space, ["checked"], "<x> Details check box")
    label_line = f"{_SELECTABLE}  rdonly"
    agreement = f"{_AGREEMENT} check box not checked"
    agreement_line = f"< > {_AGREEMENT} check box"
    _press(session, tab, [_SELECTABLE], label_line, cursor=26)
    _press(session, tab, [role, "Terms of service"], "Terms of service rdonly")
    _press(session, tab, [agreement], agreement_line)
    _press(session, tab, ["Done button", "Enter"], "Done button Enter")
    _press(session, tab, [agreement], agreement_line, shift=True)
    _press(session, tab, [role, "Terms of service"], "Terms of service rdonly", shift=True)
    _press(session, tab, [_SELECTABLE], label_line, shift=True, cursor=26)
    _press(
        session, tab, ["Details check box checked", "Enter"], "<x> Details check box", shift=True
    )
    _press(session, space, ["not checked"], "< > Details check box")
    _press(session, tab, ["Done button", "Enter"], "Done button Enter")


@pytest.mark.native_app
def test_flat_review_disclosed_contents(qt_disclosure: NativeAppSession) -> None:
    """Reads the two labels and the beginning of the terms by line."""

    session = qt_disclosure
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)

    previous = keyboard.KEYSYM_KP_HOME
    following = keyboard.KEYSYM_KP_PAGE_UP
    scrollbar = "scroll bar" if qt.is_qt5() else "vertical scroll bar"
    _press(session, keyboard.KEYSYM_KP_UP, [_SELECTABLE], f"{_SELECTABLE} $l")
    _press(session, previous, ["Hello world"], "Hello world $l")
    _press(session, following, [_SELECTABLE], f"{_SELECTABLE} $l")
    _press(session, following, [f"{scrollbar} 0 percent."], f"{scrollbar} 0% $l")
    for line in ("Terms of service", "Please read these terms."):
        _press(session, following, [line], f"{line} $l")


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Flat review currently includes off-screen text.",
    strict=True,
    raises=AssertionError,
)
def test_flat_review_after_agreement(qt_disclosure: NativeAppSession) -> None:
    """Reads Done on the next line after the agreement check box."""

    session = qt_disclosure
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    for _ in range(3):
        helpers.tab_and_swallow_presentation(session)
    _press(session, keyboard.KEYSYM_KP_UP, [f"not checked {_AGREEMENT}"], f"< > {_AGREEMENT} $l")
    _press(session, keyboard.KEYSYM_KP_PAGE_UP, ["Done"], "Done $l")


@pytest.mark.native_app
def test_scroll_disclosed_text(qt_disclosure: NativeAppSession) -> None:
    """Reads the final terms in flat review after Ctrl+End scrolls them into view."""

    session = qt_disclosure
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["End of terms."]
    line = "End of terms. rdonly"
    assert brailled[-1] == helpers.BrailleLine(14, line, line, "\x00" * len(line))
    _press(session, keyboard.KEYSYM_KP_UP, ["End of terms."], "End of terms. $l", cursor=14)
    _press(
        session, keyboard.KEYSYM_KP_PAGE_UP, [f"not checked {_AGREEMENT}"], f"< > {_AGREEMENT} $l"
    )
