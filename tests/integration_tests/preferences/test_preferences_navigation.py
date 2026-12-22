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
"""Tests keyboard navigation in Orca preferences."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _viewport(page: str, profile: str = "Default") -> str:
    return f"orca application Screen Reader Preferences, {page}, {profile} frame viewport"


def _settings(page: str) -> str:
    return f"{_viewport(page)} viewport {page} list box"


_MODIFIERS = f"{_viewport('Commands')} Screen Reader Modifier Keys list box"


def _check_move(
    session: NativeAppSession,
    key: int,
    speech: list[str],
    braille: str,
    *,
    shift: bool = False,
    wait_async: bool = False,
) -> None:
    """Checks the speech and final braille for one keypress."""

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L] if shift else [], key)
    spoken, brailled = helpers.capture(session, quiescence=0.2, wait_async=wait_async)
    assert spoken == speech
    assert brailled[-1].full == braille


def _check_return_to_sidebar(session: NativeAppSession, category: str) -> None:
    """Checks that Left returns to the selected category."""

    _check_move(
        session,
        keyboard.KEYSYM_LEFT,
        ["Categories List with 17 items", category],
        f"{_viewport(category)} Categories list box {category}",
    )


def _check_switch(
    session: NativeAppSession,
    key: int,
    group: str,
    label: str,
    enabled: bool,
    *,
    shift: bool = False,
) -> None:
    """Checks the name and state of the switch reached with the given key."""

    state = "on" if enabled else "off"
    indicator = "&=y" if enabled else "& y"
    _check_move(
        session,
        key,
        [f"{label} {state} switch"],
        f"{group}  {indicator} {label} switch",
        shift=shift,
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
        f"{_viewport('Braille')} list box  &=y Braille support switch",
    )
    button = f"{_viewport('Braille')} list box Verbosity button"
    category = ["List with 5 items", "Verbosity", "button"]
    _check_move(session, keyboard.KEYSYM_TAB, category, button)
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Verbosity List with 4 items", "Object presentation is detailed on switch"],
        f"{_settings('Verbosity')}  &=y Object presentation is detailed switch",
    )

    for label, enabled, backward in (
        ("Show context (ancestors)", True, False),
        ("Abbreviated role names", False, False),
        ("Mnemonics", True, False),
        ("Abbreviated role names", False, True),
        ("Show context (ancestors)", True, True),
        ("Object presentation is detailed", True, True),
    ):
        _check_switch(
            session, keyboard.KEYSYM_TAB, _settings("Verbosity"), label, enabled, shift=backward
        )

    _check_move(session, keyboard.KEYSYM_LEFT, category, button)
    _check_return_to_sidebar(session, "Braille")


@pytest.mark.native_app
def test_save_braille_verbosity(preferences: NativeAppSession) -> None:
    """Presents the saved verbosity and abbreviated role name settings on reopening Preferences."""

    session = preferences

    def go_to_verbosity() -> None:
        preferences_helpers.go_to_page(session, "Braille")
        helpers.tab_and_swallow_presentation(session)
        helpers.tab_and_swallow_presentation(session)

    go_to_verbosity()
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.wait_for_speech("Object presentation is detailed")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("on")
    preferences_helpers.save_and_reopen(session)

    go_to_verbosity()
    group = "orca Screen Reader Preferences, Verbosity, Default   Verbosity"
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Verbosity List with 4 items", "Object presentation is detailed off switch"],
        f"{group}  & y Object presentation is detailed",
    )
    helpers.tab_and_swallow_presentation(session)
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Abbreviated role names on switch"],
        f"{group}  &=y Abbreviated role names",
    )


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
    frame = "orca application Screen Reader Preferences, Spell Check, Default frame"
    sidebar = f"{frame} viewport Categories list box Spell Check"
    switch = f"{_settings('Spell Check')}  &=y Spell error switch"
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ")
    _check_move(session, keyboard.KEYSYM_TAB, first, switch)
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ", shift=True)
    _check_move(session, keyboard.KEYSYM_TAB, first, switch)
    category = ["Categories List with 17 items", "Spell Check"]
    _check_move(session, keyboard.KEYSYM_LEFT, category, sidebar)
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Options toggle button not pressed"],
        f"{frame} & y Options toggle button",
        shift=True,
    )
    _check_move(session, keyboard.KEYSYM_TAB, category, sidebar)
    _check_move(session, keyboard.KEYSYM_TAB, [info], info + " ")


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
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
        f"{_viewport('Voice Sets')} list box  Voice set: Global combo box",
        shift=True,
    )


@pytest.mark.native_app
def test_tab_skips_disabled_switch(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab skip the disabled room name setting in Chat."""

    session = preferences
    preferences_helpers.go_to_page(session, "Chat")
    chat = _settings("Chat")
    first = "Speak room name"
    second = "Speak room name last"
    third = "Announce when your buddies are typing"
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Chat List with 4 available items", f"{first} off switch"],
        f"{chat}  & y {first} switch",
    )
    _check_move(session, keyboard.KEYSYM_SPACE, ["on"], f"{chat}  &=y {first} switch")
    _check_switch(session, keyboard.KEYSYM_TAB, chat, second, False)
    _check_switch(session, keyboard.KEYSYM_TAB, chat, first, True, shift=True)
    _check_move(session, keyboard.KEYSYM_SPACE, ["off"], f"{chat}  & y {first} switch")
    _check_switch(session, keyboard.KEYSYM_TAB, chat, third, False)
    _check_switch(session, keyboard.KEYSYM_TAB, chat, first, False, shift=True)


@pytest.mark.native_app
def test_adjust_sound_settings(preferences: NativeAppSession) -> None:
    """Arrows adjust the volume and frequency. Escape returns to Progress Bars."""

    session = preferences
    preferences_helpers.go_to_page(session, "Sound")
    sound = f"{_viewport('Sound')} list box"
    progress = _settings("Progress Bars")
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Sound support on switch"],
        f"{sound}  &=y Sound support switch",
    )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", "Volume horizontal slider 0.5 50 percent."],
        f"{sound}  Volume 0.5 horizontal slider",
    )
    _check_move(session, keyboard.KEYSYM_LEFT, ["0.4"], f"{sound}  Volume 0.4 horizontal slider")
    _check_move(session, keyboard.KEYSYM_RIGHT, ["0.5"], f"{sound}  Volume 0.5 horizontal slider")
    category = ["List with 1 item", "Progress Bars", "button"]
    _check_move(session, keyboard.KEYSYM_TAB, category, f"{sound} Progress Bars button")
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        ["Progress Bars List with 3 items", "Beep updates off switch"],
        f"{progress}  & y Beep updates switch",
    )
    frequency = "Frequency (secs):"
    zero = f"{progress}  {frequency} 0 $l"
    _check_move(session, keyboard.KEYSYM_TAB, [f"{frequency} spin button 0"], zero)
    _check_move(session, keyboard.KEYSYM_LEFT, ["Text unselected.", "0"], zero)
    _check_move(session, keyboard.KEYSYM_RIGHT, ["blank"], zero)
    _check_move(session, keyboard.KEYSYM_UP, ["1"], f"{progress}  {frequency} 1 $l")
    _check_move(session, keyboard.KEYSYM_DOWN, ["0"], zero)
    _check_switch(session, keyboard.KEYSYM_TAB, progress, "Beep updates", False, shift=True)
    _check_move(session, keyboard.KEYSYM_ESCAPE, category, f"{sound} Progress Bars button")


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
        _check_switch(session, key, _MODIFIERS, label, enabled)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key, speech, braille",
    [
        (keyboard.KEYSYM_UP, "Insert on switch", "&=y Insert switch"),
        (keyboard.KEYSYM_DOWN, "Caps Lock off switch", "& y Caps Lock switch"),
    ],
    ids=["up", "down"],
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
    _check_move(session, key, [speech], f"{_MODIFIERS}  {braille}")


@pytest.mark.native_app
def test_profile_actions(preferences: NativeAppSession) -> None:
    """Tab visits a profile's actions, while arrows select profiles and wrap at either end."""

    session = preferences
    preferences_helpers.create_profile(session, "Reading")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default not selected radio button")
    session.reader.drain()

    def profiles(profile: str) -> str:
        return f"{_viewport('Profiles', profile)} viewport  Current Profile list box"

    for label, braille, backward in (
        ("Reading selected radio button", "&=y Reading radio button", False),
        ("Rename... button", "Rename... button", False),
        ("Remove Profile... button", "Remove Profile... button", False),
        ("Rename... button", "Rename... button", True),
        ("Reading selected radio button", "&=y Reading radio button", True),
        ("Default not selected radio button", "& y Default radio button", True),
    ):
        _check_move(
            session,
            keyboard.KEYSYM_TAB,
            [label],
            f"{profiles('Reading')}  {braille}",
            shift=backward,
        )

    for key in (keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN):
        for profile in ("Reading", "Default"):
            _check_move(
                session,
                key,
                [f"{profile} selected radio button"],
                f"{profiles(profile)}  &=y {profile} radio button",
                wait_async=True,
            )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Reading not selected radio button"],
        f"{profiles('Default')}  & y Reading radio button",
    )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Rename... button"],
        f"{profiles('Default')}  Rename... button",
    )
    _check_return_to_sidebar(session, "Profiles")


@pytest.mark.native_app
def test_voice_type_buttons(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab move between the voice set and its settings buttons."""

    session = preferences
    preferences_helpers.open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    session.reader.drain()
    page = _viewport("Voice Sets")
    settings = f"{page} Voice Type Settings list box"
    _check_move(
        session, keyboard.KEYSYM_TAB, ["New Voice Set button"], f"{page} New Voice Set button"
    )
    voice_set = "Voice set: Global combo box"
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", voice_set],
        f"{page} list box  {voice_set}",
    )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["Voice Type Settings List with 4 items", "Default Settings button"],
        f"{settings}  Default Settings button",
    )
    for voice, backward in (
        ("Uppercase", False),
        ("Hyperlink", False),
        ("Uppercase", True),
        ("Default", True),
    ):
        label = f"{voice} Settings button"
        _check_move(session, keyboard.KEYSYM_TAB, [label], f"{settings}  {label}", shift=backward)
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["List with 1 item", voice_set],
        f"{page} list box  {voice_set}",
        shift=True,
    )
    _check_move(
        session,
        keyboard.KEYSYM_TAB,
        ["New Voice Set button"],
        f"{page} New Voice Set button",
        shift=True,
    )


def _check_group(
    session: NativeAppSession, key: int, page: str, group: str, *, alt: bool = False
) -> None:
    """Checks the focused group even when the number of available groups varies."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L] if alt else [], key)
    spoken, brailled = helpers.capture(session, quiescence=0.2)
    if key not in (keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN):
        count, *spoken = spoken
        if page == "Commands":
            assert re.fullmatch(r"Commands List with [1-9][0-9]* items", count)
        else:
            groups = 5 if helpers.mathcat_is_installed() else 4
            assert count == f"List with {groups} items"
    assert spoken == [group, "button"]
    group_list = _settings(page) if page == "Commands" else f"{_viewport(page)} list box"
    assert brailled[-1].full == f"{group_list} {group} button"


@pytest.mark.native_app
def test_document_groups(preferences: NativeAppSession) -> None:
    """Right, Enter and Space open Table navigation. Each return presents the same group."""

    session = preferences
    preferences_helpers.go_to_page(session, "Documents")
    _check_group(session, keyboard.KEYSYM_TAB, "Documents", "Caret navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Documents", "Structural navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Documents", "Table navigation")

    for enter, leave, alt in (
        (keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_LEFT, False),
        (keyboard.KEYSYM_RETURN, keyboard.KEYSYM_ESCAPE, False),
        (keyboard.KEYSYM_SPACE, keyboard.KEYSYM_LEFT, True),
    ):
        _check_move(
            session,
            enter,
            ["Table navigation List with 2 items", "Table navigation on switch"],
            f"{_settings('Table navigation')}  &=y Table navigation switch",
        )
        if enter == keyboard.KEYSYM_RIGHT:
            _check_move(
                session,
                keyboard.KEYSYM_TAB,
                ["Skip blank cells off switch"],
                f"{_settings('Table navigation')}  & y Skip blank cells switch",
            )
        _check_group(session, leave, "Documents", "Table navigation", alt=alt)

    _check_group(session, keyboard.KEYSYM_UP, "Documents", "Structural navigation")
    _check_group(session, keyboard.KEYSYM_DOWN, "Documents", "Table navigation")
    _check_return_to_sidebar(session, "Documents")


@pytest.mark.native_app
def test_command_groups(preferences: NativeAppSession) -> None:
    """Left, Escape and Alt+Left return from a command to its group."""

    session = preferences
    management = _settings("Screen Reader Management")
    preferences_helpers.go_to_commands(session)
    session.reader.drain()
    _check_move(
        session,
        keyboard.KEYSYM_RIGHT,
        [
            "Screen Reader Management List with 3 items",
            "Quit the screen reader application",
        ],
        f"{management} Quit the screen reader application",
    )
    _check_move(
        session,
        keyboard.KEYSYM_DOWN,
        ["Display the preferences window", "Orca+space"],
        f"{management} Display the preferences window Orca+space",
    )
    _check_group(session, keyboard.KEYSYM_LEFT, "Commands", "Screen Reader Management")
    _check_group(session, keyboard.KEYSYM_DOWN, "Commands", "Actions")
    actions = ["Actions List with 1 item", "Show actions list", "Orca+Shift+a"]
    binding = f"{_settings('Actions')} Show actions list Orca+Shift+a"
    _check_move(session, keyboard.KEYSYM_RETURN, actions, binding)
    _check_group(session, keyboard.KEYSYM_ESCAPE, "Commands", "Actions")
    _check_move(session, keyboard.KEYSYM_SPACE, actions, binding)
    _check_group(session, keyboard.KEYSYM_LEFT, "Commands", "Actions", alt=True)
    _check_group(session, keyboard.KEYSYM_UP, "Commands", "Screen Reader Management")
    _check_group(session, keyboard.KEYSYM_DOWN, "Commands", "Actions")
    _check_return_to_sidebar(session, "Commands")
