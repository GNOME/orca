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

"""Tests navigation and editing in Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_cancel_close_with_unsaved_changes(preferences: NativeAppSession) -> None:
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

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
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
def test_tab_past_empty_synthesizer(preferences: NativeAppSession) -> None:
    """Tab and Shift+Tab skip the empty synthesizer combo box in both directions."""

    session = preferences
    preferences_helpers.go_to_global_voice_settings(session)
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


@pytest.mark.native_app
def test_voice_sets(preferences: NativeAppSession) -> None:
    """Opening Voice Sets reads its description and Escape returns to the Voice Sets row."""

    session = preferences
    preferences_helpers.open_voice_sets(session)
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


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_new_voice_set_without_babel(preferences: NativeAppSession) -> None:
    """New Voice Set offers language codes and presents the added voice set by code."""

    session = preferences
    preferences_helpers.add_first_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", "Voice set: aa combo box"]
    assert brailled[-1].full.endswith("Voice set: aa combo box")


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_voice_set_language_navigation(preferences: NativeAppSession) -> None:
    """Shortcuts leave the language at aa. Typing b then Shift+A presents be then aa."""

    session = preferences
    preferences_helpers.open_new_voice_set(session)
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
