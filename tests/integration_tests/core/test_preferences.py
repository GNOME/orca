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

"""Tests navigation and profile management in Orca preferences."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession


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
    assert title in session.reader.wait_for_speech("Screen Reader Preferences, Profiles").text
    session.reader.wait_for_braille(title)
    preferences_helpers.go_to_profile_list(session)
    session.reader.wait_for_speech("Default not selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{name} selected radio button"]
    assert brailled[-1].full.endswith(f"&=y {name} radio button")


def _open_with_work_profile(session: NativeAppSession) -> None:
    """Reopens preferences with Work active and focuses its radio button."""

    preferences_helpers.create_profile(session, "Work")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Work selected radio button")


def _apply_rename(session: NativeAppSession) -> None:
    """Renames Work to Job, applies the change, and returns to the sidebar."""

    preferences_helpers.rename_profile(session, "Job")
    preferences_helpers.choose_option(session, "Apply")
    session.reader.wait_for_speech("Screen reader settings reloaded.")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Categories")


def _switch_to_default_after_rename(session: NativeAppSession) -> None:
    """Renames Work to Job and switches to Default without reopening preferences."""

    _open_with_work_profile(session)
    _apply_rename(session)
    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Job selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")


@pytest.mark.native_app
@pytest.mark.parametrize("conflict", [False, True], ids=["name", "conflict"])
def test_cancel_save_profile_as(preferences: NativeAppSession, conflict: bool) -> None:
    """Escape in the name or conflict dialog returns to preferences with Default selected."""

    session = preferences
    preferences_helpers.choose_option(session, "Save Profile As")
    session.reader.wait_for_speech("Save Profile As dialog")
    session.reader.wait_for_speech("Profile Name: text", consume=False)
    session.reader.wait_for_braille("Profile Name:  $l")

    if conflict:
        preferences_helpers.enter_profile_name(session, "Default")
        session.reader.wait_for_speech(
            "Profile Default already exists.\nContinue updating the existing profile"
        )
        session.reader.wait_for_speech("OK button")
        session.reader.wait_for_braille("Question alert OK button")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences, Profiles, Default")
    session.reader.wait_for_braille("Screen Reader Preferences, Profiles, Default")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Categories")
    preferences_helpers.go_to_profile_list(session)
    spoken, brailled = helpers.capture(session)
    assert spoken[-1] == "Default selected radio button"
    assert brailled[-1].full.endswith("&=y Default radio button")


@pytest.mark.native_app
@pytest.mark.parametrize("dialog", ["save-changes", "name", "conflict"])
def test_cancel_close_with_unsaved_changes(preferences: NativeAppSession, dialog: str) -> None:
    """Cancelling a close request returns to the switch and presents its unsaved value."""

    session = preferences
    preferences_helpers.go_to_page(session, "Commands")
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Keypad Insert on switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("off")

    preferences_helpers.close_preferences()
    session.reader.wait_for_speech("Save to Default and close button")
    session.reader.wait_for_braille("Save to Default and close button")
    if dialog != "save-changes":
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("New Profile button")
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        session.reader.wait_for_speech("Profile Name: text", consume=False)
        if dialog == "conflict":
            preferences_helpers.enter_profile_name(session, "Default")
            session.reader.wait_for_speech("Profile Default already exists.")
            session.reader.wait_for_speech("OK button")
            session.reader.wait_for_braille("Question alert OK button")
            keyboard.tap_key(keyboard.KEYSYM_TAB)
            session.reader.wait_for_speech("Cancel button")
            session.reader.wait_for_braille("Question alert Cancel button")

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN if dialog == "conflict" else keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "Screen Reader Preferences, Commands, Default",
        "Screen Reader Modifier Keys List with 3 items",
        "Keypad Insert off switch",
    ]
    assert brailled[-1].full.endswith(
        "Screen Reader Modifier Keys list box  & y Keypad Insert switch"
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
    assert brailled[-1].full.endswith("&=y ITALIAN radio button")
    preferences_helpers.go_to_first_command(session)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken[-2:] == [command, "F8"]
    assert brailled[-1].full.endswith(f"{command} F8")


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
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert any(text.startswith("Profile Editing already exists.") for text in spoken)
    assert brailled[-1].full.endswith("Error alert OK button Alt+O")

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
    """Renaming Work to Default announces the conflict and leaves Work selected."""

    session = preferences
    preferences_helpers.create_profile(session, "Work")
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    preferences_helpers.open_rename_dialog(session)
    preferences_helpers.enter_profile_name(session, "Default")
    session.reader.wait_for_speech("Profile Default already exists.")
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Rename... button")
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Work selected radio button"]
    assert brailled[-1].full.endswith("&=y Work radio button")


@pytest.mark.native_app
@pytest.mark.parametrize("action", ["save", "save-as", "update"])
def test_profile_keybinding(preferences: NativeAppSession, action: str) -> None:
    """After saving F8 in Work, switching profiles presents F8 only in Work."""

    session = preferences
    if action == "save":
        preferences_helpers.create_profile(session, "Work")
    elif action == "update":
        _open_with_work_profile(session)
        keyboard.tap_key(keyboard.KEYSYM_UP)
        session.reader.wait_for_speech("Default selected radio button")

    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8")
    if action == "save":
        preferences_helpers.save_and_reopen(session)
    else:
        preferences_helpers.choose_option(session, "Save Profile As")
        preferences_helpers.enter_profile_name(session, "work" if action == "update" else "Work")
        if action == "update":
            session.reader.wait_for_speech(
                "Profile Work already exists.\nContinue updating the existing profile"
            )
            session.reader.wait_for_speech("OK button")
            session.reader.wait_for_braille("Question alert OK button")
            keyboard.tap_key(keyboard.KEYSYM_RETURN)
        session.reader.wait_for_speech("Screen reader settings reloaded.")
        session.reader.wait_for_speech("Options")
        preferences_helpers.go_to_page(session, "Profiles", from_options=True)

    preferences_helpers.go_to_profile_list(session)
    spoken, brailled = helpers.capture(session)
    assert spoken[-1] == "Default not selected radio button"
    assert brailled[-1].full.endswith("& y Default radio button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Work selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")
    preferences_helpers.go_to_first_command(session)
    spoken, brailled = helpers.capture(session)
    command = "Quit the screen reader application"
    assert spoken[-1] == command
    assert brailled[-1].full.endswith(command)

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    preferences_helpers.go_to_first_command(session)
    spoken, brailled = helpers.capture(session)
    assert spoken[-2:] == [command, "F8"]
    assert brailled[-1].full.endswith(f"{command} F8")


def _go_to_global_voice_settings(session: NativeAppSession) -> None:
    """Moves to Global Voice Settings in the list of Speech pages."""

    preferences_helpers.go_to_page(session, "Speech")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Global Voice Settings")


@pytest.mark.native_app
def test_tab_past_empty_synthesizer(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab skip the empty synthesizer combo box in both directions."""

    session = preferences
    _go_to_global_voice_settings(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    system = "Speech system: Speech Dispatcher combo box"
    session.reader.wait_for_speech(system)
    session.reader.wait_for_braille(system)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Punctuation Level Most combo box"]
    assert brailled[-1].full.endswith("Punctuation Level Most combo box")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [system, "Alt+S"]
    assert brailled[-1].full.endswith(f"{system} Alt+S")


def _open_voice_sets(session: NativeAppSession) -> None:
    """Opens Voice Sets from the Speech page."""

    _go_to_global_voice_settings(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Voice Sets")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


@pytest.mark.native_app
def test_voice_sets(preferences: NativeAppSession) -> None:
    """Opening Voice Sets reads its description and Escape returns to the Voice Sets row."""

    session = preferences
    _open_voice_sets(session)
    description = (
        "Voice sets are collections of voice types (such as default, uppercase, hyperlink, "
        'and system). The "Global" voice set contains the voice types for the current profile. '
        "Additional voice sets can be created for specific languages. "
        "You can assign keybindings to any configured voice set in Commands."
    )
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [description]
    assert brailled[-1].full == f"{description} "

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    assert spoken[-2:] == ["Voice Sets", "button"]
    assert brailled[-1].full.endswith("Voice Sets button")


@pytest.fixture
def _without_babel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Makes importing Babel fail in the test session even when it is installed."""

    # Orca puts its installation directory ahead of PYTHONPATH, and Babel may be there too.
    (tmp_path / "sitecustomize.py").write_text(
        'import sys\nsys.modules["babel"] = None\n', encoding="utf-8"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path), prepend=os.pathsep)


def _open_new_voice_set(session: NativeAppSession) -> None:
    """Opens the language combo box in the New Voice Set dialog."""

    _open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New Voice Set button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Voice Sets")
    session.reader.wait_for_speech("Voice Sets dialog")
    session.reader.wait_for_speech("Language: aa combo box")
    session.reader.wait_for_braille("Language: aa combo box")


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_new_voice_set_without_babel(preferences: NativeAppSession) -> None:
    """New Voice Set offers language codes and presents the added voice set by code."""

    session = preferences
    _open_new_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("OK button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("New Voice Set button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", "Voice set: aa combo box"]
    assert brailled[-1].full.endswith("Voice set: aa combo box")


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_voice_set_language_navigation(preferences: NativeAppSession) -> None:
    """Shortcuts leave the language at aa. Typing b then Shift+A presents be then aa."""

    session = preferences
    _open_new_voice_set(session)
    for modifier in (keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SUPER_L):
        keyboard.press_chord([modifier], keyboard.KEYSYM_B)
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Cancel button")
        session.reader.reset()
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert "Language: aa combo box" in spoken
        assert brailled[-1].full.endswith("Language: aa combo box Alt+L")

    keyboard.tap_key(keyboard.KEYSYM_B)
    spoken, brailled = helpers.capture(session)
    assert spoken[-1] == "be"
    assert brailled[-1].full.endswith("Language: be combo box Alt+L")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_A)
    spoken, brailled = helpers.capture(session)
    assert spoken[-1] == "aa"
    assert brailled[-1].full.endswith("Language: aa combo box Alt+L")
