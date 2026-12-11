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

"""Tests opening and closing a GTK expander."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_SELECTABLE = "This label is selectable!"
_AGREEMENT = "I read and agreed to everything!"
_TERMS = (
    "Terms of service",
    "Please read these terms.",
    "Keep your account secure.",
    "Respect other users.",
    "Report any problems.",
    "End of terms.",
)


def _focus_expander(session: NativeAppSession) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        helpers.expected_for_gtk("Details toggle button collapsed", gtk4="Details collapsed button")
    ]
    _assert_line(
        brailled,
        helpers.expected_for_gtk(
            "& y Details collapsed toggle button", gtk4="Details collapsed button"
        ),
    )


def _assert_line(
    brailled: list[helpers.BrailleLine], text: str, cursor: int = 1, selected: int = 0
) -> None:
    mask = "\xc0" * selected + "\x00" * (len(text) - selected)
    assert brailled[-1] == helpers.BrailleLine(cursor, text, text[:32], mask)


@pytest.mark.native_app
@pytest.mark.parametrize("expand", [True, False], ids=["expand", "collapse"])
def test_state_change(gtk_expander: NativeAppSession, expand: bool) -> None:
    """Speaks the new state once when opening or closing Details."""

    session = gtk_expander
    _focus_expander(session)
    if not expand:
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session)
    state = "expanded" if expand else "collapsed"
    assert spoken[:1] == [state]
    assert spoken.count(state) == 1
    line = helpers.expected_for_gtk(
        f"{'&=y' if expand else '& y'} Details {state} toggle button",
        gtk4=f"Details {state} button",
    )
    _assert_line(brailled, line)


@pytest.mark.native_app
def test_disclosed_text(gtk_expander: NativeAppSession) -> None:
    """Reads the disclosed text on expansion and only the state on collapse."""

    session = gtk_expander
    _focus_expander(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, _ = helpers.capture(session)
    expected = ["expanded", "Hello world", _SELECTABLE, "\n".join(_TERMS)]
    if gtk.is_gtk4():
        expected.append(_AGREEMENT)
    assert spoken == expected
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, _ = helpers.capture(session)
    assert spoken == ["collapsed"]


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("verbosity", "role"), [("brief", "read only text"), ("verbose", "read only multi-line text")]
)
def test_tab_through_disclosed_controls(
    gtk_expander: NativeAppSession, verbosity: str, role: str
) -> None:
    """Tabs through the open panel in both directions and skips its controls after closing it."""

    session = gtk_expander
    session.orca.set("SpeechPresenter", "VerbosityLevel", verbosity)
    _focus_expander(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    label_speech = f"{_SELECTABLE} selected"
    if gtk.is_gtk4() and verbosity == "verbose":
        label_speech += " opens popup"
    label = ([label_speech], _SELECTABLE, len(_SELECTABLE) + 1, len(_SELECTABLE))
    terms = ([role, _TERMS[0]], f"{_TERMS[0]} rdonly", 1, 0)
    agreement = (f"{_AGREEMENT} check box not checked", f"< > {_AGREEMENT} check box")
    for shift, (expected, line, cursor, selected) in (
        (False, label),
        (False, terms),
        (False, ([agreement[0]], agreement[1], 1, 0)),
        (False, (["Done button"], "Done button", 1, 0)),
        (True, (["expanded", agreement[0]], agreement[1], 1, 0)),
        (True, terms),
        (True, label),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L] if shift else [], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        _assert_line(brailled, line, cursor, selected)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Done button"]
    _assert_line(brailled, "Done button")


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason=(
        "GTK4 includes disclosed content in the expander button's accessible name: "
        "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8596"
    ),
    strict=True,
    raises=AssertionError,
)
def test_refocus_expanded_button(gtk_expander: NativeAppSession) -> None:
    """Presents the expander's label and state when returning from the first disclosed control."""

    session = gtk_expander
    _focus_expander(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        helpers.expected_for_gtk("Details toggle button expanded", gtk4="Details expanded button")
    ]
    _assert_line(
        brailled,
        helpers.expected_for_gtk(
            "&=y Details expanded toggle button", gtk4="Details expanded button"
        ),
    )


@pytest.mark.native_app
def test_flat_review_disclosed_contents(gtk_expander: NativeAppSession) -> None:
    """Reads the visible contents of the open panel and skips them after collapse."""

    session = gtk_expander
    _focus_expander(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    for key, text, cursor, selected in (
        (keyboard.KEYSYM_KP_UP, _SELECTABLE, len(_SELECTABLE) + 1, len(_SELECTABLE)),
        (keyboard.KEYSYM_KP_HOME, "Hello world", 1, 0),
        (keyboard.KEYSYM_KP_PAGE_UP, _SELECTABLE, 1, len(_SELECTABLE)),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [text]
        _assert_line(brailled, f"{text} $l", cursor, selected)

    for speech, line in (
        (helpers.expected_for_gtk(_TERMS[0] + "\n", gtk4=_TERMS[0]), _TERMS[0]),
        ("vertical scroll bar 0 percent.", "vertical scroll bar 0%"),
        (helpers.expected_for_gtk(_TERMS[1] + "\n", gtk4=_TERMS[1]), _TERMS[1]),
        (helpers.expected_for_gtk(_TERMS[2] + "\n", gtk4=_TERMS[2]), _TERMS[2]),
        (f"not checked {_AGREEMENT}", f"< > {_AGREEMENT}"),
        ("Done", "Done"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == [speech]
        _assert_line(brailled, f"{line} $l")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Done"]
    _assert_line(brailled, "Done $l")


@pytest.mark.native_app
def test_scroll_disclosed_text(gtk_expander: NativeAppSession) -> None:
    """Reads the final terms in flat review after Ctrl+End scrolls them into view."""

    session = gtk_expander
    _focus_expander(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_TERMS[-1]]
    _assert_line(brailled, f"{_TERMS[-1]} rdonly", len(_TERMS[-1]) + 1)

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_TERMS[-1]]
    _assert_line(brailled, f"{_TERMS[-1]} $l", len(_TERMS[-1]) + 1)
    keyboard.tap_key(keyboard.KEYSYM_KP_HOME)
    spoken, brailled = helpers.capture(session)
    assert spoken == [helpers.expected_for_gtk(_TERMS[-2] + "\n", gtk4=_TERMS[-2])]
    _assert_line(brailled, f"{_TERMS[-2]} $l")
