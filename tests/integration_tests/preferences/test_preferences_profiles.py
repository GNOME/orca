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

"""Tests creating, switching, renaming, and removing settings profiles."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_quit_command(session: NativeAppSession, profile: str, binding: str = "") -> None:
    """Checks the Quit command and its binding in the selected profile."""

    preferences_helpers.go_to_first_command(session)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    speech = ["Screen Reader Management List with 3 items", command]
    if binding:
        speech.append(binding)
        command = f"{command} {binding}"
    assert spoken == speech
    frame = f"orca application Screen Reader Preferences, Screen Reader Management, {profile} frame"
    assert (
        brailled[-1].full
        == f"{frame} viewport viewport Screen Reader Management list box {command}"
    )


@pytest.mark.native_app
@pytest.mark.parametrize("rename_to", [None, "Home"], ids=["new", "renamed"])
def test_save_profile(preferences: NativeAppSession, rename_to: str | None) -> None:
    """Reopening preferences presents the new or renamed profile as the current profile."""

    session = preferences
    preferences_helpers.create_profile(session, "Work")
    if rename_to:
        preferences_helpers.select_first_custom_profile(session)
        session.reader.wait_for_speech("Work selected radio button")
        preferences_helpers.rename_profile(session, rename_to)

    preferences_helpers.save_and_reopen(session)
    name = rename_to or "Work"
    title = f"Screen Reader Preferences, Profiles, {name}"
    spoken, brailled = helpers.capture(session)
    frame = f"orca application {title} frame"
    # The frame role is spoken if the previous window still had focus.
    sidebar = ["Categories List with 17 items", "Profiles"]
    assert spoken in ([title, *sidebar], [f"{title} frame", *sidebar])
    assert [line.full for line in brailled[-2:]] == [
        frame,
        f"{frame} viewport Categories list box Profiles",
    ]
    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default not selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{name} selected radio button"]
    text = f"&=y {name} radio button"
    full = f"{frame} viewport viewport  Current Profile list box  {text}"
    assert brailled[-1] == helpers.BrailleLine(1, full, text, "\x00" * len(full))


def _open_with_profile(session: NativeAppSession, name: str) -> None:
    """Reopens preferences and focuses the new profile's radio button."""

    preferences_helpers.create_profile(session, name)
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech(f"{name} selected radio button")


def _apply_rename(session: NativeAppSession) -> None:
    """Applies the new profile name and returns to the sidebar."""

    preferences_helpers.rename_profile(session, "Reading")
    preferences_helpers.choose_option(session, "Apply")
    session.reader.wait_for_speech("Screen reader settings reloaded.", timeout=5.0)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Categories")


def _switch_to_default_after_rename(session: NativeAppSession) -> None:
    """Switches to Default after applying a rename without reopening preferences."""

    _open_with_profile(session, "Italian")
    _apply_rename(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Reading selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")


def _check_apply_profile(
    session: NativeAppSession, name: str, *, from_options: bool = False
) -> None:
    """Checks which profile the Options menu offers to apply changes to."""

    if from_options:
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        session.reader.wait_for_speech("Help button")
    else:
        preferences_helpers.go_to_option(session, "Help")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"Apply to {name} button"]
    frame = f"orca application Screen Reader Preferences, Profiles, {name} frame"
    assert [line.full for line in brailled] == [
        f"{frame} &=y Options toggle button Apply to {name} button"
    ]


@pytest.mark.native_app
@pytest.mark.parametrize("remove", [False, True], ids=["rename", "remove"])
def test_close_after_profile_change(preferences: NativeAppSession, remove: bool) -> None:
    """Reopening preferences presents the renamed profile or Default after removal."""

    session = preferences
    _open_with_profile(session, "My Profile")
    if remove:
        preferences_helpers.remove_profile(session)
        session.reader.drain(quiescence_timeout=0.2)
        helpers.focus_window("Screen Reader")
    else:
        _apply_rename(session)

    session.reader.drain()
    preferences_helpers.close_preferences()
    session.reader.drain(quiescence_timeout=0.2)
    preferences_helpers.reopen_preferences(session)
    if remove:
        preferences_helpers.go_to_profile_list(session)
        spoken, brailled = helpers.capture(session)
        assert spoken == [" Current Profile List with 1 item", "Default selected radio button"]
        frame = "orca application Screen Reader Preferences, Profiles, Default frame"
        assert (
            brailled[-1].full
            == f"{frame} viewport viewport  Current Profile list box  &=y Default radio button"
        )
    _check_apply_profile(session, "Default" if remove else "Reading")


@pytest.mark.native_app
def test_reselect_renamed_profile(preferences: NativeAppSession) -> None:
    """Reselecting a renamed profile presents its new name in the Options menu."""

    session = preferences
    _switch_to_default_after_rename(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Reading selected radio button")
    session.reader.wait_for_braille("&=y Reading radio button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Categories List with 17 items", "Profiles"]
    frame = "orca application Screen Reader Preferences, Profiles, Reading frame"
    assert [line.full for line in brailled] == [f"{frame} viewport Categories list box Profiles"]
    _check_apply_profile(session, "Reading")


@pytest.mark.native_app
@pytest.mark.parametrize("rename", [False, True])
def test_close_after_profile_switch(preferences: NativeAppSession, rename: bool) -> None:
    """Closing preferences offers to switch back using the profile's latest name."""

    session = preferences
    if rename:
        _switch_to_default_after_rename(session)
        name = "Reading"
    else:
        name = "Italian"
        _open_with_profile(session, name)
        keyboard.tap_key(keyboard.KEYSYM_UP)
        session.reader.wait_for_speech("Default selected radio button")
    session.reader.drain()
    preferences_helpers.close_preferences()
    helpers.focus_window("Screen Reader", dialog=True)
    spoken, brailled = helpers.capture(session, wait_async=True)
    alert = "orca application Profiles alert"
    assert spoken == ["alert Profiles", "You switched profiles.", "Use Default button"]
    assert [line.full for line in brailled] == [alert, f"{alert} Use Default button"]

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Default selected radio button", consume=False)
    spoken, brailled = helpers.capture(session)
    title = "Screen Reader Preferences, Profiles, Default"
    assert spoken == [title, " Current Profile List with 2 items", "Default selected radio button"]
    frame = f"orca application {title} frame"
    assert [line.full for line in brailled] == [
        frame,
        f"{frame} viewport viewport  Current Profile list box  &=y Default radio button",
    ]

    preferences_helpers.close_preferences()
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("Use Default button")
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"Switch back to {name} button"]
    assert [line.full for line in brailled] == [f"{alert} Switch back to {name} button"]
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.drain(quiescence_timeout=0.2)
    preferences_helpers.reopen_preferences(session)
    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default not selected radio button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{name} selected radio button"]
    frame = f"orca application Screen Reader Preferences, Profiles, {name} frame"
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport  Current Profile list box  &=y {name} radio button"
    ]


@pytest.mark.native_app
def test_escape_profile_choice_from_cancel(preferences: NativeAppSession) -> None:
    """Escape after choosing Cancel returns to preferences with unsaved edits intact."""

    session = preferences
    preferences_helpers.create_profile(session, "Italian")
    _check_spell_settings(session, "Italian", spell_error=True, spell_suggestion=True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.choose_option(session, "Cancel")
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("Use Italian button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    spoken, brailled = helpers.capture(session, wait_async=True)
    title = "Screen Reader Preferences, Spell Check, Italian"
    assert spoken == [title, "Options toggle button not pressed"]
    frame = f"orca application {title} frame"
    assert [line.full for line in brailled] == [frame, f"{frame} & y Options toggle button"]
    _check_spell_settings(
        session, "Italian", spell_error=True, spell_suggestion=False, from_options=True
    )


@pytest.mark.native_app
def test_rename_profile_case(preferences: NativeAppSession) -> None:
    """Renaming a profile by changing only its capitalization preserves its settings."""

    session = preferences
    preferences_helpers.create_profile(session, "italian")
    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("italian selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("italian not selected radio button")
    preferences_helpers.rename_profile(session, "ITALIAN")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["ITALIAN selected radio button"]
    frame = "orca application Screen Reader Preferences, Profiles, ITALIAN frame"
    assert (
        brailled[-1].full
        == f"{frame} viewport viewport  Current Profile list box  &=y ITALIAN radio button"
    )
    _check_quit_command(session, "ITALIAN", "F8")


def _dismiss_profile_name_conflict(
    session: NativeAppSession, dialog: str, name: str, key: int
) -> None:
    """Dismisses the error and checks that Orca presents the name for editing."""

    helpers.focus_window(dialog, dialog=True)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [
        "alert Error",
        f'The profile "{name}" already exists. Choose a different name.',
        "OK button",
        "Alt+O",
    ]
    assert [line.full for line in brailled] == [
        "orca application Error alert",
        "orca application Error alert OK button Alt+O",
    ]
    keyboard.tap_key(key)
    spoken, brailled = helpers.capture(session, wait_async=True)
    title = f"{dialog} dialog"
    assert spoken == [title, "Profile Name: text", name, "selected", "Alt+P"]
    assert [line.full for line in brailled] == [
        f"orca application {title}",
        f"orca application {title} Profile Name: {name} $l Alt+P",
    ]


@pytest.mark.native_app
def test_default_button_in_new_profile(preferences: NativeAppSession) -> None:
    """Orca+E reports whether OK is available as the user enters and clears a name."""

    session = preferences
    preferences_helpers.open_new_profile_dialog(session)
    session.reader.wait_for_speech("Profile Name")
    disabled = "Default button is OK. Grayed"
    for key, message in (
        (None, disabled),
        (keyboard.KEYSYM_A, "Default button is OK"),
        (keyboard.KEYSYM_BACKSPACE, disabled),
    ):
        if key is not None:
            keyboard.tap_key(key)
        session.reader.drain()
        session.orca.press_orca_key(keyboard.KEYSYM_E)
        assert helpers.capture(session) == (
            [message],
            [helpers.BrailleLine(0, message, message, "\x00" * len(message))],
        )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("New Profile button")


@pytest.mark.native_app
def test_new_profile_name_conflict(preferences: NativeAppSession) -> None:
    """Correcting a duplicate name in New Profile presents the new profile as selected."""

    session = preferences
    preferences_helpers.open_new_profile_dialog(session)
    preferences_helpers.enter_profile_name(session, "Default")
    _dismiss_profile_name_conflict(session, "New Profile", "Default", keyboard.KEYSYM_RETURN)
    preferences_helpers.accept_profile_name(session, "Reading")
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Screen Reader Preferences, Profiles, Reading"]
    assert [line.full for line in brailled] == [
        "orca application Screen Reader Preferences, Profiles, Reading frame"
    ]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    ["[reading/apps/editor/typing-echo]\nkey-echo=true\n"],
    indirect=True,
    ids=["leftover"],
)
@pytest.mark.parametrize("rename", [False, True], ids=["create", "rename"])
def test_profile_save_failure(preferences: NativeAppSession, rename: bool) -> None:
    """A failed save announces an error and still offers to apply to the original profile."""

    session = preferences
    if rename:
        _open_with_profile(session, "Italian")
        preferences_helpers.rename_profile(session, "Reading")
        preferences_helpers.choose_option(session, "Save")
        session.reader.wait_for_speech("Options toggle button not pressed")
        session.reader.wait_for_braille("& y Options toggle button")
    else:
        preferences_helpers.open_new_profile_dialog(session)
        preferences_helpers.enter_profile_name(session, "Reading")

    helpers.focus_window("Error")
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [
        "alert Error",
        'Orca could not save the profile "Reading".',
        "OK button",
        "Alt+O",
    ]
    assert [line.full for line in brailled] == [
        "orca application Error alert",
        "orca application Error alert OK button Alt+O",
    ]

    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.focus_window("Screen Reader")
    if rename:
        spoken, brailled = helpers.capture(session, wait_async=True)
        title = "Screen Reader Preferences, Profiles, Italian"
        frame = f"orca application {title} frame"
        assert spoken == [title, "Options toggle button not pressed"]
        assert [line.full for line in brailled] == [frame, f"{frame} & y Options toggle button"]
        _check_apply_profile(session, "Italian", from_options=True)
    else:
        session.reader.wait_for_speech("Screen Reader Preferences")
        _check_apply_profile(session, "Default")


@pytest.mark.native_app
def test_rename_profiles_to_same_name(preferences: NativeAppSession) -> None:
    """Renaming two profiles to the same name before saving announces a conflict."""

    session = preferences
    preferences_helpers.create_profile(session, "Reading")
    preferences_helpers.go_to_page(session, "Profiles")
    preferences_helpers.create_profile(session, "Writing")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Reading not selected radio button")
    preferences_helpers.rename_profile(session, "Editing")

    preferences_helpers.go_to_page(session, "Profiles")
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Editing not selected radio button")
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Writing selected radio button")
    preferences_helpers.open_rename_dialog(session)
    preferences_helpers.enter_profile_name(session, "Editing")
    _dismiss_profile_name_conflict(session, "Rename...", "Editing", keyboard.KEYSYM_RETURN)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Rename... button")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Editing not selected radio button")
    session.reader.wait_for_braille("& y Editing radio button")
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Writing selected radio button")
    session.reader.wait_for_braille("&=y Writing radio button")


@pytest.mark.native_app
def test_rename_conflict(preferences: NativeAppSession) -> None:
    """Routing to Cancel after a rename conflict returns to Rename with Work selected."""

    session = preferences
    preferences_helpers.create_profile(session, "Work")
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    preferences_helpers.open_rename_dialog(session)
    preferences_helpers.enter_profile_name(session, "Default")
    _dismiss_profile_name_conflict(session, "Rename...", "Default", keyboard.KEYSYM_ESCAPE)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Cancel button"]
    assert [line.visible for line in brailled] == ["Cancel button"]

    session.orca.press_routing_key(1)
    spoken, brailled = helpers.capture(session, wait_async=True)
    title = "Screen Reader Preferences, Profiles, Work"
    assert spoken == [title, " Current Profile List with 2 items", "Rename... button"]
    frame = f"orca application {title} frame"
    profiles = f"{frame} viewport viewport  Current Profile list box"
    assert [line.full for line in brailled] == [frame, f"{profiles}  Rename... button"]

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Work selected radio button"]
    assert [line.full for line in brailled] == [f"{profiles}  &=y Work radio button"]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    [
        (
            "[default/typing-echo]\nkey-echo=false\nword-echo=true\n"
            "[work/metadata]\ndisplay-name='Work'\ninternal-name='work'\n"
        )
    ],
    indirect=True,
    ids=["word-echo"],
)
def test_override_inherited_setting(preferences: NativeAppSession) -> None:
    """After turning off word echo in Work, reopening preferences presents it as off."""

    session = preferences
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    frame = "orca application Screen Reader Preferences, Echo, Work frame"
    for state, marker in (("on", "&=y"), ("off", "& y")):
        preferences_helpers.go_to_page(session, "Echo")
        for _ in range(3):
            helpers.tab_and_swallow_presentation(session)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        text = f"{marker} Word switch"
        full = f"{frame} viewport viewport Typing Echo list box  {text}"
        assert helpers.capture(session) == (
            [f"Word {state} switch"],
            [helpers.BrailleLine(1, full, text, "\x00" * len(full))],
        )
        if state == "on":
            keyboard.tap_key(keyboard.KEYSYM_SPACE)
            session.reader.wait_for_speech("off")
            preferences_helpers.save_and_reopen(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    [
        (
            "[default/spellcheck]\nspell-error=false\n"
            "[work/metadata]\ndisplay-name='Work'\ninternal-name='work'\n"
        )
    ],
    indirect=True,
    ids=["spell-error"],
)
def test_override_inherited_setting_for_app(preferences: NativeAppSession) -> None:
    """The editor presents Spell error as on after overriding Work's inherited setting."""

    session = preferences
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    preferences_helpers.choose_option(session, "Cancel")
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("Use Work button")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _open_app_spell_check(session)
    session.reader.wait_for_speech("Spell error off switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("on")
    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.")
    _open_app_spell_check(session)
    frame = "orca application Screen Reader Preferences for OrcaTextView, Spell Check, Work frame"
    text = "&=y Spell error switch"
    full = f"{frame} viewport viewport Spell Check list box  {text}"
    assert helpers.capture(session) == (
        ["Spell Check List with 3 items", "Spell error on switch"],
        [helpers.BrailleLine(1, full, text, "\x00" * len(full))],
    )


@pytest.mark.native_app
def test_profile_keybinding(preferences: NativeAppSession) -> None:
    """After saving F8 in Work, switching profiles presents F8 only in Work."""

    session = preferences
    preferences_helpers.create_profile(session, "Work")
    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.go_to_profile_list(session)
    spoken, brailled = helpers.capture(session)
    assert spoken == [" Current Profile List with 2 items", "Default not selected radio button"]
    frame = "orca application Screen Reader Preferences, Profiles, Work frame"
    assert (
        brailled[-1].full
        == f"{frame} viewport viewport  Current Profile list box  & y Default radio button"
    )
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Work selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")
    _check_quit_command(session, "Default")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    _check_quit_command(session, "Work", "F8")


def _check_spell_settings(
    session: NativeAppSession,
    profile: str,
    *,
    spell_error: bool,
    spell_suggestion: bool,
    from_options: bool = False,
) -> None:
    """Checks the two spelling switches and leaves focus on Spell suggestion."""

    preferences_helpers.go_to_page(session, "Spell Check", from_options=from_options)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain()
    frame = f"orca application Screen Reader Preferences, Spell Check, {profile} frame"
    group = f"{frame} viewport viewport Spell Check list box"
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    state, marker = ("on", "&=y") if spell_error else ("off", "& y")
    assert spoken == ["Spell Check List with 3 items", f"Spell error {state} switch"]
    assert [line.full for line in brailled] == [f"{group}  {marker} Spell error switch"]

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    state, marker = ("on", "&=y") if spell_suggestion else ("off", "& y")
    assert spoken == [f"Spell suggestion {state} switch"]
    assert [line.full for line in brailled] == [f"{group}  {marker} Spell suggestion switch"]


@pytest.mark.native_app
@pytest.mark.parametrize("action", ["new", "cancel", "continue"])
def test_unsaved_profile_changes(preferences: NativeAppSession, action: str) -> None:
    """Orca warns before changing profiles and presents the unsaved value after Cancel."""

    session = preferences
    preferences_helpers.create_profile(session, "Italian")
    _check_spell_settings(session, "Italian", spell_error=True, spell_suggestion=True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.go_to_page(session, "Profiles")
    if action == "new":
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("New Profile")
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        message = (
            "You have unsaved changes. Creating a new profile will copy your current saved "
            "settings, not your unsaved changes. Your unsaved changes will be lost."
            "\n\nDo you want to continue?"
        )
    else:
        preferences_helpers.go_to_profile_list(session)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Italian selected radio button")
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_UP)
        session.reader.wait_for_speech("Default selected radio button")
        session.reader.wait_for_braille("&=y Default radio button")
        message = "Switching profiles will discard your unsaved changes. Do you want to continue?"

    helpers.focus_window("Screen Reader", dialog=True)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["alert Warning", message, "Cancel button"]
    assert [line.full for line in brailled] == [
        "orca application Warning alert",
        "orca application Warning alert Cancel button",
    ]
    if action == "continue":
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Continue button")
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
    elif action == "cancel":
        session.orca.press_routing_key(1)
    else:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences")
    if action == "continue":
        _check_spell_settings(session, "Default", spell_error=True, spell_suggestion=True)
    else:
        _check_spell_settings(session, "Italian", spell_error=True, spell_suggestion=False)


@pytest.mark.native_app
def test_new_profile_from_custom_profile(preferences: NativeAppSession) -> None:
    """Italian2 starts with Italian's spelling settings and saves its own changes."""

    session = preferences
    preferences_helpers.create_profile(session, "Italian")
    _check_spell_settings(session, "Italian", spell_error=True, spell_suggestion=True)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Spell error on switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.create_profile(session, "Italian2")
    _check_spell_settings(session, "Italian2", spell_error=False, spell_suggestion=True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.save_and_reopen(session)
    _check_spell_settings(session, "Italian2", spell_error=False, spell_suggestion=False)
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Italian selected radio button")
    _check_spell_settings(session, "Italian", spell_error=False, spell_suggestion=True)


def _open_app_spell_check(session: NativeAppSession) -> None:
    """Opens the text editor's preferences and moves to Spell error."""

    preferences_helpers.reopen_app_preferences(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Spell Check")
    session.reader.drain(quiescence_timeout=0.2)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)


@pytest.mark.native_app
@pytest.mark.parametrize("copy_apps", [False, True])
def test_copy_application_settings(preferences: NativeAppSession, copy_apps: bool) -> None:
    """The editor presents Spell error as off only when its settings were copied."""

    session = preferences
    preferences_helpers.choose_option(session, "Cancel")
    _open_app_spell_check(session)
    session.reader.wait_for_speech("Spell error on switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.open_new_profile_dialog(session)
    session.reader.wait_for_speech("Profile Name")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    label = "Copy application-specific settings"
    dialog = "orca application New Profile dialog"
    assert spoken == [f"{label} off switch"]
    assert [line.full for line in brailled] == [f"{dialog} & y {label} switch"]
    if copy_apps:
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["on"]
        assert [line.full for line in brailled] == [f"{dialog} &=y {label} switch"]

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Profile Name")
    preferences_helpers.accept_profile_name(session, "Italian")
    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.")
    _check_app_spell_error(session, "Italian", customized=copy_apps)


def _check_app_spell_error(session: NativeAppSession, name: str, *, customized: bool) -> None:
    """Checks the editor's Spell error switch in the named profile."""

    _open_app_spell_check(session)
    spoken, brailled = helpers.capture(session)
    state, marker = ("off", "& y") if customized else ("on", "&=y")
    assert spoken == ["Spell Check List with 3 items", f"Spell error {state} switch"]
    frame = (
        f"orca application Screen Reader Preferences for OrcaTextView, Spell Check, {name} frame"
    )
    assert [line.full for line in brailled] == [
        f"{frame} viewport viewport Spell Check list box  {marker} Spell error switch"
    ]


@pytest.mark.native_app
@pytest.mark.parametrize("reuse_name", [False, True])
def test_rename_application_settings(preferences: NativeAppSession, reuse_name: bool) -> None:
    """Only the renamed profile presents the editor's customized Spell error setting."""

    session = preferences
    preferences_helpers.create_profile(session, "Italian")
    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.")
    _open_app_spell_check(session)
    session.reader.wait_for_speech("Spell error on switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Italian selected radio button")
    preferences_helpers.rename_profile(session, "Reading")
    if reuse_name:
        preferences_helpers.save_and_reopen(session)
        preferences_helpers.create_profile(session, "Italian")
    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.")
    _check_app_spell_error(
        session, "Italian" if reuse_name else "Reading", customized=not reuse_name
    )


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
@pytest.mark.parametrize("rename", [False, True], ids=["copy", "rename"])
def test_profile_voice_sets(preferences: NativeAppSession, rename: bool) -> None:
    """The voice set combo box includes the saved language after copying or renaming."""

    session = preferences
    preferences_helpers.create_profile(session, "Italian")
    preferences_helpers.add_first_voice_set(session)
    preferences_helpers.save_and_reopen(session)
    if rename:
        preferences_helpers.go_to_profile_list(session)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Italian selected radio button")
        preferences_helpers.rename_profile(session, "Italian2")
    else:
        preferences_helpers.create_profile(session, "Italian2")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New Voice Set button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Voice set: Global combo box")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["aa"]
    frame = "orca application Screen Reader Preferences, Voice Sets, Italian2 frame"
    assert [line.full for line in brailled] == [
        f"{frame} viewport list box  Voice set: aa combo box"
    ]


@pytest.mark.native_app
def test_profile_name_context_menu(preferences: NativeAppSession) -> None:
    """Presents the profile name after dismissing the menu and after choosing Select All."""

    session = preferences
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    preferences_helpers.open_new_profile_dialog(session)
    session.reader.wait_for_speech("Profile Name")
    keyboard.type_text("Test")
    session.reader.wait_for_braille("Test $l")
    helpers.capture(session)
    dialog = "New Profile dialog"
    entry = "Profile Name: Test $l Alt+P"
    try:
        for select in (False, True):
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
            spoken, brailled = helpers.capture(session, quiescence=0.3)
            assert spoken == ["menu"]
            assert brailled[-1] == helpers.BrailleLine(1, "menu", "menu", "\x00" * 4)
            if select:
                keyboard.tap_key(keyboard.KEYSYM_DOWN)
                assert helpers.capture(session) == (
                    ["Select All", "A"],
                    [helpers.BrailleLine(1, "Select All A", "Select All A", "\x00" * 12)],
                )
                keyboard.tap_key(keyboard.KEYSYM_RETURN)
            else:
                keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            speech = [dialog, "Profile Name: text", "Test"]
            if select:
                speech.append("selected")
            mask = ("\x00" * 14 + "\xc0" * 4 + "\x00" * 9) if select else "\x00" * len(entry)
            assert helpers.capture(session, quiescence=0.3) == (
                [*speech, "Alt+P"],
                [
                    helpers.BrailleLine(1, dialog, dialog, "\x00" * len(dialog)),
                    helpers.BrailleLine(19, entry, entry, mask),
                ],
            )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)
