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

"""Keyboard sequences shared by GTK and Qt entry tests."""

from __future__ import annotations

from itertools import permutations
from typing import TYPE_CHECKING

import pytest

from . import helpers
from .harness import keyboard

if TYPE_CHECKING:
    from .orca_fixtures import NativeAppSession

_CTRL = keyboard.KEYSYM_CONTROL_L
_C = keyboard.KEYSYM_C
_V = keyboard.KEYSYM_V
_SHIFT = keyboard.KEYSYM_SHIFT_L
_LEFT = keyboard.KEYSYM_LEFT
_INSERT = keyboard.KEYSYM_INSERT
_KEYPAD = keyboard.KEYSYM_KP_INSERT
_LINE = "Apple pie recipe $l"

LOST_COMMAND = pytest.mark.xfail(
    reason=(
        "A key release changes which command we present. "
        "https://gitlab.gnome.org/GNOME/orca/-/work_items/787"
    ),
    raises=AssertionError,
    strict=True,
)
LOST_MODIFIER = pytest.mark.xfail(
    reason=(
        "We lose track of which Insert keys are held. "
        "https://gitlab.gnome.org/GNOME/orca/-/work_items/788"
    ),
    raises=AssertionError,
    strict=True,
)
COPY_RELEASES = [
    pytest.param((_C, _CTRL), id="c-ctrl"),
    pytest.param((_CTRL, _C), id="ctrl-c", marks=LOST_COMMAND),
]
PASTE_RELEASES = [
    pytest.param((_V, _CTRL), id="v-ctrl"),
    pytest.param((_CTRL, _V), id="ctrl-v", marks=LOST_COMMAND),
    pytest.param((_C, _V, _CTRL), id="c-v-ctrl"),
    pytest.param((_C, _CTRL, _V), id="c-ctrl-v", marks=LOST_COMMAND),
    pytest.param((_V, _C, _CTRL), id="v-c-ctrl", marks=LOST_COMMAND),
    pytest.param((_V, _CTRL, _C), id="v-ctrl-c", marks=LOST_COMMAND),
    pytest.param((_CTRL, _C, _V), id="ctrl-c-v", marks=LOST_COMMAND),
    pytest.param((_CTRL, _V, _C), id="ctrl-v-c", marks=LOST_COMMAND),
]
SELECTION_RELEASES = list(permutations(("ctrl", "shift", "arrow")))
INSERT_KEYS = [
    pytest.param(_INSERT, _KEYPAD, _INSERT, id="insert-first-release-insert"),
    pytest.param(_INSERT, _KEYPAD, _KEYPAD, id="insert-first-release-keypad"),
    pytest.param(_KEYPAD, _INSERT, _INSERT, id="keypad-first-release-insert"),
    pytest.param(_KEYPAD, _INSERT, _KEYPAD, id="keypad-first-release-keypad"),
]


def _select_all(session: NativeAppSession) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.press_chord([_CTRL], keyboard.KEYSYM_A)
    helpers.capture(session)


def _assert_copy(session: NativeAppSession) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Copied selection to clipboard."]
    assert brailled[-1].full == "Copied selection to clipboard."


def check_copy(session: NativeAppSession, release_order: tuple[int, ...]) -> None:
    """Checks that Ctrl+C announces the copy in either release order."""

    _select_all(session)
    keyboard.press_key(_CTRL)
    keyboard.press_key(_C)
    for key in release_order:
        keyboard.release_key(key)
    _assert_copy(session)


def check_paste(session: NativeAppSession, release_order: tuple[int, ...]) -> None:
    """Checks that Ctrl+V announces replacement of the selection even with C held."""

    _select_all(session)
    keyboard.press_key(_CTRL)
    keyboard.press_key(_C)
    if _C not in release_order:
        keyboard.release_key(_C)
    try:
        _assert_copy(session)
        keyboard.press_key(_V)
    finally:
        for key in release_order:
            keyboard.release_key(key)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Pasted contents from clipboard.", "Text unselected."]
    assert brailled[-1] == helpers.BrailleLine(17, _LINE, _LINE, "\x00" * len(_LINE))


def check_overlapping_copy_and_paste(session: NativeAppSession) -> None:
    """Checks the paste when Control is pressed again while C is still held."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    for _ in "Apple":
        keyboard.press_chord([_SHIFT], keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.press_key(_CTRL)
    keyboard.press_key(_C)
    keyboard.release_key(_CTRL)
    try:
        _assert_copy(session)
        keyboard.tap_key(keyboard.KEYSYM_END)
        helpers.capture(session)
        keyboard.press_key(_CTRL)
        keyboard.press_key(_V)
    finally:
        keyboard.release_key(_C)
    keyboard.release_key(_CTRL)
    keyboard.release_key(_V)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Pasted contents from clipboard."]
    line = "Apple pie recipeApple $l"
    assert brailled[-1] == helpers.BrailleLine(22, line, line, "\x00" * len(line))


def check_word_navigation(session: NativeAppSession, arrow: int) -> None:
    """Checks that releasing Control first still reads the word traversed."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_END)
    if arrow == keyboard.KEYSYM_RIGHT:
        keyboard.press_chord([_CTRL], _LEFT)
    helpers.capture(session)
    keyboard.press_key(_CTRL)
    keyboard.press_key(arrow)
    keyboard.release_key(_CTRL)
    keyboard.release_key(arrow)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["recipe"]
    cursor = 11 if arrow == _LEFT else 17
    assert brailled[-1] == helpers.BrailleLine(cursor, _LINE, _LINE, "\x00" * len(_LINE))


def check_word_selection(
    session: NativeAppSession, arrow: int, release_order: tuple[str, ...]
) -> None:
    """Checks that Ctrl+Shift+Arrow selects the last word in every release order."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_END)
    if arrow == keyboard.KEYSYM_RIGHT:
        keyboard.press_chord([_CTRL], _LEFT)
    helpers.capture(session)
    keys = {"ctrl": _CTRL, "shift": _SHIFT, "arrow": arrow}
    for key in keys.values():
        keyboard.press_key(key)
    for name in release_order:
        keyboard.release_key(keys[name])
    spoken, brailled = helpers.capture(session)
    assert spoken == ["recipe", "selected"], spoken
    mask = "\x00" * 10 + "\xc0" * 6 + "\x00" * 3
    line = brailled[-1]
    assert (line.full, line.visible, line.mask) == (_LINE, _LINE, mask), line
    cursor = 11 if arrow == _LEFT else 17
    if line.cursor_cell != cursor:
        pytest.fail(f"Expected braille cursor at cell {cursor}, got {line.cursor_cell}")


def _check_insert_release(session: NativeAppSession, held: int) -> None:
    """Checks that Insert modifies F12 while held and F types a letter after release."""

    try:
        helpers.capture(session)
        keyboard.tap_key(keyboard.KEYSYM_F12)
    finally:
        keyboard.release_key(held)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["The screen reader is controlling the caret."]
    assert brailled[-1].full == "The screen reader is controlling the caret."
    keyboard.tap_key(keyboard.KEYSYM_F)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["f"]
    line = "fApple pie recipe $l"
    assert brailled[-1] == helpers.BrailleLine(2, line, line, "\x00" * len(line))


def check_keypad_modifier_release(session: NativeAppSession, overlap: bool) -> None:
    """Checks that turning on Num Lock does not leave Keypad Insert stuck."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    if overlap:
        keyboard.press_key(_INSERT)
    keyboard.press_key(_KEYPAD)
    if overlap:
        keyboard.release_key(_INSERT)
    keyboard.tap_key(keyboard.KEYSYM_NUM_LOCK)
    try:
        _check_insert_release(session, _KEYPAD)
    finally:
        keyboard.tap_key(keyboard.KEYSYM_NUM_LOCK)


def check_overlapping_inserts(
    session: NativeAppSession, first: int, second: int, released: int
) -> None:
    """Checks that either Insert still works while the other is released."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    keyboard.press_key(first)
    keyboard.press_key(second)
    keyboard.release_key(released)
    _check_insert_release(session, second if released == first else first)
