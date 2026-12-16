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

"""Tests keyboard navigation in Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_move(
    session: NativeAppSession, key: int, speech: list[str], braille: str, *, shift: bool = False
) -> None:
    """Checks the speech and final braille for one keypress."""

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L] if shift else [], key)
    spoken, brailled = helpers.capture(session, quiescence=0.2)
    assert spoken == speech
    assert brailled[-1].full.endswith(braille)


def _check_return_to_sidebar(session: NativeAppSession, category: str) -> None:
    """Checks that Left returns to the selected category."""

    _check_move(
        session,
        keyboard.KEYSYM_LEFT,
        ["Categories List with 17 items", category],
        f"Categories list box {category}",
    )


def _check_switch(
    session: NativeAppSession, key: int, label: str, enabled: bool, *, shift: bool = False
) -> None:
    """Checks the name and state of the switch reached with the given key."""

    state = "on" if enabled else "off"
    indicator = "&=y" if enabled else "& y"
    _check_move(
        session, key, [f"{label} {state} switch"], f"{indicator} {label} switch", shift=shift
    )


@pytest.mark.native_app
def test_tab_through_switches(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab present each switch in Braille Verbosity in a single step."""

    session = preferences
    preferences_helpers.go_to_page(session, "Braille")
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Braille support on switch"],
        "&=y Braille support switch",
    )
    category = ["List with 5 items", "Verbosity", "button"]
    _check_move(session, keyboard.KEYSYM_TAB, category, "Verbosity button")
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Verbosity List with 4 items", "Object presentation is detailed on switch"],
        "&=y Object presentation is detailed switch",
    )

    for label, enabled, backward in (
        ("Show context (ancestors)", True, False),
        ("Abbreviated role names", False, False),
        ("Mnemonics", True, False),
        ("Abbreviated role names", False, True),
        ("Show context (ancestors)", True, True),
        ("Object presentation is detailed", True, True),
    ):
        _check_switch(session, keyboard.KEYSYM_TAB, label, enabled, shift=backward)

    _check_move(session, keyboard.KEYSYM_LEFT, category, "Verbosity button")
    _check_return_to_sidebar(session, "Braille")


@pytest.mark.native_app
def test_sidebar_and_options(preferences: NativeAppSession) -> None:
    """Left returns to the current category and Shift+Tab reaches Options."""

    session = preferences
    preferences_helpers.go_to_page(session, "Spell Check")
    info = (
        "These settings apply when the screen reader can identify the elements of the "
        "application's spell check dialog."
    )
    first = ["Spell Check List with 3 items", "Spell error on switch"]
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ")
    _check_move(session, keyboard.KEYSYM_TAB, first, "&=y Spell error switch")
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ", shift=True)
    _check_move(session, keyboard.KEYSYM_TAB, first, "&=y Spell error switch")
    category = ["Categories List with 17 items", "Spell Check"]
    _check_move(session, keyboard.KEYSYM_LEFT, category, "Categories list box Spell Check")
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Options toggle button not pressed"],
        "& y Options toggle button",
        shift=True,
    )
    _check_move(session, keyboard.KEYSYM_TAB, category, "Categories list box Spell Check")
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ")


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
@pytest.mark.xfail(
    reason="After a voice set change, Shift+Tab gets stuck on Default Settings.",
    raises=AssertionError,
    strict=True,
)
def test_shift_tab_after_changing_voice_sets(preferences: NativeAppSession) -> None:
    """After switching back to Global, Shift+Tab returns from Default Settings to Voice set."""

    session = preferences
    preferences_helpers.add_first_voice_set(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Voice set: aa combo box")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Global")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Default Settings button")
    session.reader.wait_for_braille("Default Settings button")
    session.reader.drain()
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Voice set: Global combo box"],
        "Voice set: Global combo box",
        shift=True,
    )


@pytest.mark.native_app
def test_tab_skips_disabled_switch(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab skip the disabled room name setting in Chat."""

    session = preferences
    preferences_helpers.go_to_page(session, "Chat")
    first = "Speak room name"
    second = "Speak room name last"
    third = "Announce when your buddies are typing"
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Chat List with 4 available items", f"{first} off switch"],
        f"& y {first} switch",
    )
    _check_move(session, keyboard.KEYSYM_SPACE, ["on"], f"&=y {first} switch")
    _check_switch(session, keyboard.KEYSYM_TAB, second, False)
    _check_switch(session, keyboard.KEYSYM_TAB, first, True, shift=True)
    _check_move(session, keyboard.KEYSYM_SPACE, ["off"], f"& y {first} switch")
    _check_switch(session, keyboard.KEYSYM_TAB, third, False)
    _check_switch(session, keyboard.KEYSYM_TAB, first, False, shift=True)


@pytest.mark.native_app
def test_adjust_sound_settings(preferences: NativeAppSession) -> None:
    """Arrows adjust the volume and frequency. Escape returns to Progress Bars."""

    session = preferences
    preferences_helpers.go_to_page(session, "Sound")
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Sound support on switch"],
        "&=y Sound support switch",
    )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Volume 0.5 horizontal slider 0.5 50 percent."],
        "0.5 horizontal slider",
    )
    _check_move(session, keyboard.KEYSYM_LEFT, ["0.4"], "0.4 horizontal slider")
    _check_move(session, keyboard.KEYSYM_RIGHT, ["0.5"], "0.5 horizontal slider")
    category = ["List with 1 item", "Progress Bars", "button"]
    _check_move(session, keyboard.KEYSYM_TAB, category, "Progress Bars button")
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Progress Bars List with 3 items", "Beep updates off switch"],
        "& y Beep updates switch",
    )
    frequency = "Frequency (secs):"
    _check_move(session, keyboard.KEYSYM_TAB, [f"{frequency} spin button 0"], f"{frequency} 0 $l")
    _check_move(session, keyboard.KEYSYM_LEFT, ["Text unselected.", "0"], f"{frequency} 0 $l")
    _check_move(session, keyboard.KEYSYM_RIGHT, ["blank"], f"{frequency} 0 $l")
    _check_move(session, keyboard.KEYSYM_UP, ["1"], f"{frequency} 1 $l")
    _check_move(session, keyboard.KEYSYM_DOWN, ["0"], f"{frequency} 0 $l")
    _check_switch(session, keyboard.KEYSYM_TAB, "Beep updates", False, shift=True)
    _check_move(session, keyboard.KEYSYM_ESCAPE, category, "Progress Bars button")


def _go_to_modifier_keys(session: NativeAppSession) -> None:
    """Tabs from Commands in the sidebar to the first modifier switch."""

    preferences_helpers.go_to_page(session, "Commands")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Keyboard Layout Desktop combo box")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Insert on switch")
    session.reader.wait_for_braille("Insert switch")
    session.reader.drain()


@pytest.mark.native_app
def test_move_between_modifier_keys(preferences: NativeAppSession) -> None:
    """Arrows move one switch at a time. Home, End and page keys reach the ends of the list."""

    session = preferences
    _go_to_modifier_keys(session)
    for key, label, enabled in (
        (keyboard.KEYSYM_DOWN, "Keypad Insert", True),
        (keyboard.KEYSYM_DOWN, "Caps Lock", False),
        (keyboard.KEYSYM_UP, "Keypad Insert", True),
        (keyboard.KEYSYM_UP, "Insert", True),
        (keyboard.KEYSYM_END, "Caps Lock", False),
        (keyboard.KEYSYM_HOME, "Insert", True),
        (keyboard.KEYSYM_DOWN, "Keypad Insert", True),
        (keyboard.KEYSYM_PAGE_DOWN, "Caps Lock", False),
        (keyboard.KEYSYM_UP, "Keypad Insert", True),
        (keyboard.KEYSYM_PAGE_UP, "Insert", True),
    ):
        _check_switch(session, key, label, enabled)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key, speech, braille",
    [
        (keyboard.KEYSYM_UP, "Insert on switch", "&=y Insert switch"),
        (keyboard.KEYSYM_DOWN, "Caps Lock off switch", "& y Caps Lock switch"),
    ],
    ids=["up", "down"],
)
@pytest.mark.xfail(
    reason="Up and Down do not move from the switch reached with Tab.",
    raises=AssertionError,
    strict=True,
)
def test_arrow_after_tab(
    preferences: NativeAppSession, key: int, speech: str, braille: str
) -> None:
    """After Tab reaches Keypad Insert, Up presents Insert and Down presents Caps Lock."""

    session = preferences
    _go_to_modifier_keys(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Keypad Insert on switch")
    session.reader.wait_for_braille("Keypad Insert switch")
    session.reader.drain()
    _check_move(session, key, [speech], braille)


@pytest.mark.native_app
def test_profile_actions(preferences: NativeAppSession) -> None:
    """Tab visits a profile's actions, while arrows select profiles and wrap at either end."""

    session = preferences
    preferences_helpers.create_profile(session, "Reading")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default not selected radio button")
    session.reader.drain()
    for label, braille, backward in (
        ("Reading selected radio button", "&=y Reading radio button", False),
        ("Rename... button", "Rename... button", False),
        ("Remove Profile... button", "Remove Profile... button", False),
        ("Rename... button", "Rename... button", True),
        ("Reading selected radio button", "&=y Reading radio button", True),
        ("Default not selected radio button", "& y Default radio button", True),
    ):
        _check_move(session, keyboard.KEYSYM_TAB, [label], braille, shift=backward)

    for key in (keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN):
        for profile in ("Reading", "Default"):
            _check_move(
                session, key, [f"{profile} selected radio button"], f"&=y {profile} radio button"
            )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Reading not selected radio button"],
        "& y Reading radio button",
    )
    _check_move(session, keyboard.KEYSYM_TAB, ["Rename... button"], "Rename... button")
    _check_return_to_sidebar(session, "Profiles")


@pytest.mark.native_app
def test_voice_type_buttons(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab move between the voice set and its settings buttons."""

    session = preferences
    preferences_helpers.open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    session.reader.drain()
    _check_move(session, keyboard.KEYSYM_TAB, ["New Voice Set button"], "New Voice Set button")
    voice_set = "Voice set: Global combo box"
    _check_move(session, keyboard.KEYSYM_TAB, ["List with 1 item", voice_set], voice_set)
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Voice Type Settings List with 4 items", "Default Settings button"],
        "Default Settings button",
    )
    for voice, backward in (
        ("Uppercase", False),
        ("Hyperlink", False),
        ("Uppercase", True),
        ("Default", True),
    ):
        label = f"{voice} Settings button"
        _check_move(session, keyboard.KEYSYM_TAB, [label], label, shift=backward)
    _check_move(
        session, keyboard.KEYSYM_TAB, ["List with 1 item", voice_set], voice_set, shift=True
    )
    _check_move(
        session, keyboard.KEYSYM_TAB, ["New Voice Set button"], "New Voice Set button", shift=True
    )


def _check_group(session: NativeAppSession, key: int, group: str, *, alt: bool = False) -> None:
    """Checks the focused group even when the number of available groups varies."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L] if alt else [], key)
    spoken, brailled = helpers.capture(session, quiescence=0.2)
    assert spoken[-2:] == [group, "button"]
    assert brailled[-1].full.endswith(f"list box {group} button")


@pytest.mark.native_app
def test_document_groups(preferences: NativeAppSession) -> None:
    """Right, Enter and Space open Table navigation. Each return presents the same group."""

    session = preferences
    preferences_helpers.go_to_page(session, "Documents")
    _check_group(session, keyboard.KEYSYM_TAB, "Caret navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Structural navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Table navigation")

    for enter, leave, alt in (
        (keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_LEFT, False),
        (keyboard.KEYSYM_RETURN, keyboard.KEYSYM_ESCAPE, False),
        (keyboard.KEYSYM_SPACE, keyboard.KEYSYM_LEFT, True),
    ):
        _check_move(
            session,
            enter,
            ["Table navigation List with 2 items", "Table navigation on switch"],
            "&=y Table navigation switch",
        )
        if enter == keyboard.KEYSYM_RIGHT:
            _check_move(
                session,
                keyboard.KEYSYM_TAB,
                ["Skip blank cells off switch"],
                "& y Skip blank cells switch",
            )
        _check_group(session, leave, "Table navigation", alt=alt)

    _check_group(session, keyboard.KEYSYM_UP, "Structural navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Table navigation")
    _check_return_to_sidebar(session, "Documents")


@pytest.mark.native_app
def test_command_groups(preferences: NativeAppSession) -> None:
    """Left, Escape and Alt+Left return from a command to its group."""

    session = preferences
    preferences_helpers.go_to_commands(session)
    session.reader.drain()
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Screen Reader Management List with 3 items", "Quit the screen reader application"],
        "Screen Reader Management list box Quit the screen reader application",
    )
    _check_move(
        session,
        keyboard.KEYSYM_DOWN,
        ["Display the preferences window", "Orca+space"],
        "Display the preferences window Orca+space",
    )
    _check_group(session, keyboard.KEYSYM_LEFT, "Screen Reader Management")
    _check_group(session, keyboard.KEYSYM_DOWN, "Actions")
    actions = ["Actions List with 1 item", "Show actions list", "Orca+Shift+a"]
    binding = "Actions list box Show actions list Orca+Shift+a"
    _check_move(session, keyboard.KEYSYM_RETURN, actions, binding)
    _check_group(session, keyboard.KEYSYM_ESCAPE, "Actions")
    _check_move(session, keyboard.KEYSYM_SPACE, actions, binding)
    _check_group(session, keyboard.KEYSYM_LEFT, "Actions", alt=True)
    _check_group(session, keyboard.KEYSYM_UP, "Screen Reader Management")
    _check_group(session, keyboard.KEYSYM_DOWN, "Actions")
    _check_return_to_sidebar(session, "Commands")
