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

# pylint: disable=too-many-statements
"""Tests navigation and editing in Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


@pytest.mark.native_app
def test_exit_learn_mode_after_closing_preferences(preferences: NativeAppSession) -> None:
    """Orca announces entering and exiting learn mode as Preferences closes."""

    session = preferences
    preferences_helpers.choose_option(session, "Cancel")

    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Entering learn mode")
    session.reader.wait_for_braille("Learn mode")

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Exiting learn mode")
    session.reader.wait_for_braille("Exiting learn mode")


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
    frame = "orca application Screen Reader Preferences, Commands, Default frame"
    assert [line.full for line in brailled] == [
        frame,
        f"{frame} viewport Screen Reader Modifier Keys list box  & y Keypad Insert switch",
    ]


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
    group = (
        "orca application Screen Reader Preferences, Global Voice Settings, Default frame "
        "viewport Global Voice Settings list box"
    )
    text = "Punctuation Level Most combo box"
    full = f"{group}  {text}"
    assert brailled == [helpers.BrailleLine(19, full, text, "\x00" * len(full))]

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [system, "Alt+S"]
    full = f"{group}  {system} Alt+S"
    assert brailled == [
        helpers.BrailleLine(16, full, "Speech system: Speech Dispatcher", "\x00" * len(full))
    ]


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
    assert brailled[-1] == helpers.BrailleLine(10, description + " ", "Commands. ")
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session) == (
        [description],
        [helpers.BrailleLine(10, description + " ", "Commands. ")],
    )

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 7 items", "Voice Sets", "button"]
    frame = "orca application Screen Reader Preferences, Speech, Default frame"
    full = f"{frame} viewport list box Voice Sets button"
    assert brailled[-1] == helpers.BrailleLine(1, full, "Voice Sets button", "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_new_voice_set_without_babel(preferences: NativeAppSession) -> None:
    """New Voice Set offers language codes and presents the added voice set by code."""

    session = preferences
    preferences_helpers.add_first_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 item", "Voice set: aa combo box"]
    assert brailled[-1] == _voice_set_line("aa")


def _language_line(language: str) -> helpers.BrailleLine:
    text = f"Language: {language} combo box Alt+L"
    full = f"orca application Voice Sets dialog list box  {text}"
    return helpers.BrailleLine(11, full, text, "\x00" * len(full))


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
        assert helpers.capture(session) == (
            ["List with 1 item", "Language: aa combo box", "Alt+L"],
            [_language_line("aa")],
        )

    keyboard.tap_key(keyboard.KEYSYM_B)
    assert helpers.capture(session) == (["b", "be"], [_language_line("be")])

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_A)
    assert helpers.capture(session) == (["A", "aa"], [_language_line("aa")])


def _go_to_voice_set(session: NativeAppSession) -> None:
    preferences_helpers.open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Voice set: Global")
    session.reader.drain()


def _voice_set_line(language: str) -> helpers.BrailleLine:
    frame = "orca application Screen Reader Preferences, Voice Sets, Default frame"
    text = f"Voice set: {language} combo box"
    full = f"{frame} viewport list box  {text}"
    return helpers.BrailleLine(12, full, text, "\x00" * len(full))


def _request_voice_set_deletion(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
@pytest.mark.parametrize(
    "preferences",
    [
        (
            "[default/voice-sets/fr/default]\nestablished=true\n"
            "[default/voice-sets/it/default]\nestablished=true\n"
        )
    ],
    indirect=True,
    ids=["two-sets"],
)
def test_delete_voice_set(preferences: NativeAppSession) -> None:
    """Escape keeps Italian selected. After deleting it and saving, End presents French."""

    session = preferences
    _go_to_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (["it"], [_voice_set_line("it")])

    _request_voice_set_deletion(session)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["alert Warning", "Delete voice set 'it'?", "No button", "Alt+N"]
    assert brailled[-1] == helpers.BrailleLine(
        1, "orca application Warning alert No button Alt+N", "No button Alt+N", "\x00" * 46
    )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (["Voice set: it combo box"], [_voice_set_line("it")])

    _request_voice_set_deletion(session)
    session.reader.wait_for_speech("No button")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences")
    session.reader.drain()
    preferences_helpers.save_and_reopen(session)
    _go_to_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (["fr"], [_voice_set_line("fr")])


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
def test_delete_voice_set_focus(preferences: NativeAppSession) -> None:
    """After deleting the only additional voice set, Orca presents the Global voice set."""

    session = preferences
    preferences_helpers.add_first_voice_set(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Voice set: aa combo box")
    _request_voice_set_deletion(session)
    session.reader.wait_for_speech("No button")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.drain()
    helpers.focus_window("Screen Reader")
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        "Screen Reader Preferences, Voice Sets, Default",
        "List with 1 item",
        "Voice set: Global combo box",
    ]
    assert brailled[-1] == _voice_set_line("Global")


def _open_default_voice(session: NativeAppSession, *, additional: bool = False) -> None:
    _go_to_voice_set(session)
    if additional:
        keyboard.tap_key(keyboard.KEYSYM_END)
        session.reader.wait_for_speech("aa")
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Default Settings button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Default")


def _voice_control(title: str, text: str, cursor: int) -> helpers.BrailleLine:
    full = f"orca application {title} dialog list box  {text}"
    return helpers.BrailleLine(cursor, full, text[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.usefixtures("_without_babel")
@pytest.mark.parametrize("additional", [False, True], ids=["global", "additional"])
def test_voice_dialog_save_and_cancel(preferences: NativeAppSession, additional: bool) -> None:
    """After cancelling a second edit, Orca uses the saved voice and rate on reopening."""

    session = preferences
    title = "Default (aa)" if additional else "Default"

    def check(speech: list[str], text: str, cursor: int, voice: str, rate: int) -> None:
        spoken, brailled = helpers.capture_records(session)
        assert [(r.text, r.voice_name, r.rate) for r in spoken] == [
            (message, voice, rate) for message in speech
        ]
        assert brailled[-1] == _voice_control(title, text, cursor)

    if additional:
        preferences_helpers.add_first_voice_set(session)
        session.reader.drain()
        for _ in range(3):
            keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Default Settings button")
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        helpers.focus_window("Default")
    else:
        _open_default_voice(session)
    session.reader.wait_for_speech("Language: en-GB combo box")
    session.reader.drain()

    first = "Test Italian voice"
    second = "Test second Italian voice"
    language = "Language: it-IT combo box"
    keyboard.tap_key(keyboard.KEYSYM_END)
    check(["it-IT"], f"{language} Alt+L", 11, first, 50)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    person = f"Person: {first} combo box"
    check([person, "Alt+P"], f"{person} Alt+P", 9, first, 50)
    keyboard.tap_key(keyboard.KEYSYM_END)
    person = f"Person: {second} combo box"
    check([second], f"{person} Alt+P", 9, second, 50)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Rate:")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.wait_for_speech("51")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.drain()
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Default Settings button")
    session.reader.drain()

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Default")
    session.reader.wait_for_speech(language)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    session.reader.wait_for_speech("en-GB")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_R)
    session.reader.wait_for_speech("Rate:")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.wait_for_speech("52")
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Default Settings button")

    preferences_helpers.save_and_reopen(session)
    _open_default_voice(session, additional=additional)
    check(
        [f"{title} dialog", "List with 6 items", language, "Alt+L"],
        f"{language} Alt+L",
        11,
        second,
        51,
    )
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    check([person, "Alt+P"], f"{person} Alt+P", 9, second, 51)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "mnemonic, name, arrow, value",
    [
        (keyboard.KEYSYM_R, "Rate", keyboard.KEYSYM_RIGHT, "51"),
        (keyboard.KEYSYM_T, "Pitch", keyboard.KEYSYM_LEFT, "4.9"),
    ],
    ids=["rate", "pitch"],
)
def test_voice_dialog_slider(
    preferences: NativeAppSession, mnemonic: int, name: str, arrow: int, value: str
) -> None:
    """Arrowing a voice slider speaks the new value and shows it once in braille."""

    session = preferences
    _open_default_voice(session)
    session.reader.wait_for_speech("Language:")
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], mnemonic)
    session.reader.wait_for_speech(f"{name}:")
    session.reader.drain()

    keyboard.tap_key(arrow)
    assert helpers.capture(session) == (
        [value],
        [_voice_control("Default", f"{name}: {value} horizontal slider", 1)],
    )


@pytest.mark.native_app
def test_sleep_mode_for_application(preferences: NativeAppSession) -> None:
    """Tests turning on sleep mode for an application."""

    session = preferences
    preferences_helpers.go_to_page(session, "Sleep mode")
    helpers.tab_and_swallow_presentation(session)
    group = "Always use sleep mode with these applications"
    row = (
        "orca application Screen Reader Preferences, Sleep mode, Default frame viewport viewport "
        f"{group} list box "
    )
    for key, speech, indicator in (
        (keyboard.KEYSYM_TAB, [f"{group} List with 1 item", "OrcaTextView off switch"], "& y"),
        (keyboard.KEYSYM_SPACE, ["on"], "&=y"),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        assert brailled[-1].full == f"{row} {indicator} OrcaTextView switch"

    preferences_helpers.choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.", timeout=3.0)
    session.reader.drain()
    helpers.focus_window("OrcaTextView")
    message = "Sleep mode enabled for OrcaTextView."
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [message]
    assert brailled[-1].full == message

    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    assert helpers.capture(session, wait_async=True) == ([], [])
    session.orca.press_orca_key(keyboard.KEYSYM_T)
    assert helpers.capture(session, wait_async=True) == ([], [])

    modifiers = [keyboard.KEYSYM_SHIFT_L, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_CONTROL_L]
    keyboard.press_chord(modifiers, keyboard.KEYSYM_Q)
    message = "Sleep mode disabled for OrcaTextView."
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [message]
    assert brailled[-1].full == message
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session, wait_async=True)
    line = "Line two has additional words to make it long enough that "
    assert spoken == [line]
    assert brailled[-1].full == f"{line} $l"
