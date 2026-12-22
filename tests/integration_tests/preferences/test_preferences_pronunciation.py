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

"""Tests the pronunciation dictionary in Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_entry(
    session: NativeAppSession, phrase: str, replacement: str, profile: str = "Default"
) -> None:
    """Tabs from New entry to the pronunciation and checks both strings and actions."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", phrase, replacement, "Delete button", "Edit button"]
    frame = f"orca application Screen Reader Preferences, Pronunciation, {profile} frame"
    row = f"{phrase} {replacement} Delete button Edit button"
    assert brailled[-1].full == f"{frame} viewport viewport list box {row}"


@pytest.mark.native_app
def test_pronunciation_entry(preferences: NativeAppSession) -> None:
    """Orca presents the added and edited pronunciation and reports an empty list after deletion."""

    session = preferences
    preferences_helpers.go_to_pronunciations(session)
    preferences_helpers.add_pronunciation(session, "foo", "few")
    session.reader.wait_for_speech("New entry button")
    _check_entry(session, "foo", "few")

    preferences_helpers.edit_pronunciation(session, "bar", "bear")
    spoken, brailled = helpers.capture(session, wait_async=True)
    title = "Screen Reader Preferences, Pronunciation, Default"
    frame = f"orca application {title} frame"
    assert spoken == [
        title,
        "List with 1 item",
        "bar",
        "bear",
        "Delete button",
        "Edit button",
    ]
    assert [line.full for line in brailled] == [
        frame,
        f"{frame} viewport viewport list box bar bear Delete button Edit button",
    ]
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_pronunciations(session)
    _check_entry(session, "bar", "bear")

    preferences_helpers.delete_pronunciation(session)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["bar deleted", "New entry button"]
    assert [line.full for line in brailled] == ["bar deleted", f"{frame} viewport New entry button"]

    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_pronunciations(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["list box", "No pronunciation entries"]
    assert brailled[-1].full == "No pronunciation entries "


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    [
        (
            "[default/speech]\nspeak-position-in-set=true\n"
            "[default/pronunciations]\n"
            'entries={"bow": "boe", "does": "duz", "lead": "led", "read": "reed"}\n'
        )
    ],
    indirect=True,
    ids=["four-entries"],
)
def test_pronunciation_positions(preferences: NativeAppSession) -> None:
    """Orca presents the focused entry and its position after editing, deleting, and adding."""

    session = preferences
    preferences_helpers.go_to_pronunciations(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("bow")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("does")

    preferences_helpers.edit_pronunciation(session, "dove", "duv")
    spoken, brailled = helpers.capture(session, wait_async=True)
    title = "Screen Reader Preferences, Pronunciation, Default"
    frame = f"orca application {title} frame"
    assert spoken == [
        title,
        "List with 4 items",
        "dove",
        "duv",
        "Delete button",
        "Edit button",
        "2 of 4",
    ]
    assert [line.full for line in brailled] == [
        frame,
        f"{frame} viewport viewport list box dove duv Delete button Edit button",
    ]

    for phrase, count, position in (
        ("dove", "List with 3 items", "2 of 3"),
        ("bow", "List with 2 items", "1 of 2"),
        ("read", "List with 1 item", "1 of 1"),
    ):
        preferences_helpers.delete_pronunciation(session)
        spoken, brailled = helpers.capture(session)
        assert spoken == [
            f"{phrase} deleted",
            count,
            "lead",
            "led",
            "Delete button",
            "Edit button",
            position,
        ]
        assert [line.full for line in brailled] == [
            f"{phrase} deleted",
            f"{frame} viewport viewport list box lead led Delete button Edit button",
        ]
        if phrase == "dove":
            keyboard.tap_key(keyboard.KEYSYM_UP)
            session.reader.wait_for_speech("bow")
        elif phrase == "bow":
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            session.reader.wait_for_speech("read")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New entry button")
    preferences_helpers.add_pronunciation(session, "wind", "wined")
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [title, "New entry button"]
    assert [line.full for line in brailled] == [frame, f"{frame} viewport New entry button"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 2 items", "lead", "led", "Delete button", "Edit button", "1 of 2"]
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport list box lead led Delete button Edit button"
    ]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["wind", "wined", "Delete button", "Edit button", "2 of 2"]
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport list box wind wined Delete button Edit button"
    ]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    ['[default/pronunciations]\nentries={"read": "reed"}\n'],
    indirect=True,
    ids=["inherited"],
)
@pytest.mark.parametrize("replace", [False, True], ids=["delete", "replace"])
def test_inherited_pronunciation(preferences: NativeAppSession, replace: bool) -> None:
    """Orca presents the new pronunciation or keeps the inherited entry deleted across saves."""

    session = preferences
    preferences_helpers.create_profile(session, "Reading")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_pronunciations(session)
    session.reader.drain()
    _check_entry(session, "read", "reed", "Reading")
    preferences_helpers.delete_pronunciation(session)
    session.reader.wait_for_speech("read deleted")

    if replace:
        preferences_helpers.go_to_pronunciations(session)
        preferences_helpers.add_pronunciation(session, "read", "red")
        session.reader.wait_for_speech("New entry button")

    preferences_helpers.save_and_reopen(session)
    if not replace:
        preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_pronunciations(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    if replace:
        assert spoken == ["List with 1 item", "read", "red", "Delete button", "Edit button"]
        frame = "orca application Screen Reader Preferences, Pronunciation, Reading frame"
        assert [line.full for line in brailled] == [
            f"{frame} viewport viewport list box read red Delete button Edit button"
        ]
    else:
        assert spoken == ["list box", "No pronunciation entries"]
        assert [line.full for line in brailled] == ["No pronunciation entries "]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    ['[default/pronunciations]\nentries={"read": "reed"}\n'],
    indirect=True,
)
def test_delete_app_pronunciation(preferences: NativeAppSession) -> None:
    """The editor's dictionary stays empty after deleting an inherited pronunciation."""

    session = preferences

    def open_dictionary() -> None:
        preferences_helpers.reopen_app_preferences(session)
        keyboard.tap_key(keyboard.KEYSYM_END)
        for _ in range(4):
            keyboard.tap_key(keyboard.KEYSYM_UP)
        session.reader.wait_for_speech("Pronunciation")
        session.reader.drain(quiescence_timeout=0.2)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("New entry button")
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_TAB)

    preferences_helpers.choose_option(session, "Cancel")
    open_dictionary()
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", "read", "reed", "Delete button", "Edit button"]
    frame = (
        "orca application Screen Reader Preferences for OrcaTextView, Pronunciation, Default frame"
    )
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport list box read reed Delete button Edit button"
    ]
    preferences_helpers.delete_pronunciation(session)
    session.reader.wait_for_speech("read deleted")
    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.", timeout=3.0)

    open_dictionary()
    spoken, brailled = helpers.capture(session)
    assert spoken == ["list box", "No pronunciation entries"]
    assert [line.full for line in brailled] == ["No pronunciation entries "]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    ['[default/pronunciations]\nentries={"read": "reed"}\n'],
    indirect=True,
    ids=["inherited"],
)
def test_delete_pronunciation_override(preferences: NativeAppSession) -> None:
    """Orca presents Default's pronunciation after deleting a saved profile override."""

    session = preferences

    def save_and_check(replacement: str) -> None:
        preferences_helpers.save_and_reopen(session)
        preferences_helpers.go_to_pronunciations(session)
        session.reader.drain()
        _check_entry(session, "read", replacement, "Reading")

    preferences_helpers.create_profile(session, "Reading")
    save_and_check("reed")
    preferences_helpers.edit_pronunciation(session, "read", "red")
    session.reader.wait_for_speech("Edit button")
    save_and_check("red")

    preferences_helpers.delete_pronunciation(session)
    session.reader.wait_for_speech("read deleted")
    save_and_check("reed")


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences, edit",
    [
        ('[default/pronunciations]\nentries={"read": "reed"}\n', False),
        ('[default/pronunciations]\nentries={"lead": "led", "read": "reed"}\n', True),
    ],
    indirect=["preferences"],
    ids=["add", "edit"],
)
def test_duplicate_pronunciation(preferences: NativeAppSession, edit: bool) -> None:
    """Orca reports a duplicate phrase and presents both entries after correction."""

    session = preferences
    preferences_helpers.go_to_pronunciations(session)
    if edit:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("lead")
        preferences_helpers.edit_pronunciation(session, "read", "leed")
        dialog = "Edit Pronunciation"
        phrase = "read"
    else:
        preferences_helpers.add_pronunciation(session, "Read", "leed")
        dialog = "Add New Pronunciation"
        phrase = "Read"

    helpers.focus_window(dialog, dialog=True)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [
        "alert Error",
        f'A pronunciation for "{phrase}" already exists.',
        "OK button",
        "Alt+O",
    ]
    assert [line.full for line in brailled] == [
        "orca application Error alert",
        "orca application Error alert OK button Alt+O",
    ]

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [
        f"{dialog} dialog",
        "List with 2 items",
        "Actual String text",
        phrase,
        "selected",
    ]
    assert [line.full for line in brailled] == [
        f"orca application {dialog} dialog",
        f"orca application {dialog} dialog list box  Actual String {phrase} $l",
    ]
    keyboard.type_text("Lead")
    session.reader.wait_for_braille("Lead $l")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_braille("Screen Reader Preferences, Pronunciation")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_pronunciations(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    frame = "orca application Screen Reader Preferences, Pronunciation, Default frame"
    assert spoken == ["List with 2 items", "lead", "leed", "Delete button", "Edit button"]
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport list box lead leed Delete button Edit button"
    ]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["read", "reed", "Delete button", "Edit button"]
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport list box read reed Delete button Edit button"
    ]
