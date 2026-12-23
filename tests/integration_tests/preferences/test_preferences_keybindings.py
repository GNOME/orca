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

"""Tests editing keybindings in Orca preferences."""

from __future__ import annotations

from itertools import groupby
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.apps import gtk3_text_view
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_GROUP = (
    "orca application Screen Reader Preferences, Screen Reader Management, Default frame "
    "viewport viewport Screen Reader Management list box"
)
_QUIT = "Quit the screen reader application"


def _quit_line(binding: str = "") -> helpers.BrailleLine:
    text = f"{_QUIT} {binding}" if binding else _QUIT
    full = f"{_GROUP} {text}"
    return helpers.BrailleLine(1, full, text[:32], "\x00" * len(full))


@pytest.mark.native_app
@pytest.mark.parametrize("confirm", [True, False], ids=["confirm", "cancel"])
def test_edit_keybinding(preferences: NativeAppSession, confirm: bool) -> None:
    """Enter adds F8 to the command and Escape leaves it unbound."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    message = "Key captured: F8. Press enter to confirm."
    session.reader.wait_for_speech(message)
    session.reader.wait_for_braille(message)

    keyboard.tap_key(keyboard.KEYSYM_RETURN if confirm else keyboard.KEYSYM_ESCAPE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ([_QUIT, "F8"] if confirm else [_QUIT])
    assert brailled[-1] == _quit_line("F8" if confirm else "")


def _confirm_captured_binding(session: NativeAppSession, binding: str) -> None:
    """Checks the captured key and confirms it as the binding for Quit."""

    spoken, brailled = helpers.capture(session)
    message = f"Key captured: {binding}. Press enter to confirm."
    assert spoken == [message]
    field = f"{_GROUP}  {binding} $l"
    assert [text for text, _ in groupby(line.full for line in brailled)] == [message, field]
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_QUIT, binding]
    assert [line.full for line in brailled] == [
        f"The new key is: {binding}",
        field,
        _quit_line(binding).full,
    ]


def _bind_quit_to_f8(session: NativeAppSession) -> None:
    """Assigns F8 to Quit and leaves the change unsaved."""

    preferences_helpers.start_keybinding_capture(session)
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Quit the screen reader application")
    session.reader.wait_for_braille("Quit the screen reader application F8")


def _return_to_quit(session: NativeAppSession) -> None:
    """Reopens Screen Reader Management and moves to Quit."""

    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Screen Reader Preferences, Screen Reader Management")
    session.reader.drain(quiescence_timeout=0.25)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Quit the screen reader application", consume=False)


def _check_quit_binding(session: NativeAppSession, *, entering: bool = True) -> None:
    """Checks that Quit is presented with F8."""

    spoken, brailled = helpers.capture(session)
    expected = [_QUIT, "F8"]
    if entering:
        expected.insert(0, "Screen Reader Management List with 3 items")
    assert spoken == expected
    assert brailled[-1] == _quit_line("F8")


@pytest.mark.native_app
def test_confirm_after_binding_conflict(preferences: NativeAppSession) -> None:
    """After Orca rejects Orca+H, pressing Enter again presents Quit with its original F8."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    session.orca.press_orca_key(keyboard.KEYSYM_H)
    session.reader.wait_for_speech("Key captured: Orca+h")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    conflict = "The key entered is already bound to Enter learn mode"
    session.reader.wait_for_speech(conflict)
    session.reader.wait_for_braille(conflict)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _check_quit_binding(session, entering=False)


@pytest.mark.native_app
def test_confirm_empty_binding(preferences: NativeAppSession) -> None:
    """Enter on an unbound command presents the command without announcing a removal."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_QUIT]
    assert brailled == [_quit_line()]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "key", [keyboard.KEYSYM_DELETE, keyboard.KEYSYM_BACKSPACE], ids=["delete", "backspace"]
)
def test_remove_keybinding(preferences: NativeAppSession, key: int) -> None:
    """Delete or Backspace asks for confirmation and Enter presents Quit without F8."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    keyboard.tap_key(key)
    message = "Key binding deleted. Press enter to confirm."
    session.reader.wait_for_speech(message)
    session.reader.wait_for_braille(message)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_QUIT]
    assert [line.full for line in brailled] == [
        "The keybinding has been removed.",
        " $l",
        _quit_line().full,
    ]


@pytest.mark.native_app
def test_capture_modified_delete(preferences: NativeAppSession) -> None:
    """Pressing Ctrl+Delete before confirming removal binds Quit to Control+Delete."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("F8 selected")
    keyboard.tap_key(keyboard.KEYSYM_DELETE)
    session.reader.wait_for_speech("Key binding deleted. Press enter to confirm.")
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_DELETE)
    _confirm_captured_binding(session, "Control+Delete")


@pytest.mark.native_app
def test_capture_after_triple_click(preferences: NativeAppSession) -> None:
    """The fifth press of F9 presents and assigns a double click."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    for binding in ("F9", "F9 (double click)", "F9 (triple click)", "F9"):
        keyboard.tap_key(keyboard.KEYSYM_F9)
        message = f"Key captured: {binding}. Press enter to confirm."
        session.reader.wait_for_speech(message)
        session.reader.wait_for_braille(message)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F9)
    _confirm_captured_binding(session, "F9 (double click)")


@pytest.mark.native_app
def test_capture_after_releasing_orca_modifier(preferences: NativeAppSession) -> None:
    """After releasing Orca+F8, pressing F9 presents and assigns F9 alone."""

    session = preferences
    preferences_helpers.start_keybinding_capture(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: Orca+F8")
    session.reader.wait_for_braille("Key captured: Orca+F8")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F9)
    _confirm_captured_binding(session, "F9")


@pytest.mark.native_app
def test_unsaved_binding_after_page_change(preferences: NativeAppSession) -> None:
    """Orca presents F8 on Quit after visiting Speech and after saving and reopening."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    preferences_helpers.go_to_page(session, "Speech")
    preferences_helpers.go_to_commands(session)
    _return_to_quit(session)
    _check_quit_binding(session)

    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_first_command(session)
    _check_quit_binding(session)


@pytest.mark.native_app
@pytest.mark.parametrize("check_conflict", [False, True], ids=["binding", "conflict"])
def test_unsaved_binding_after_layout_change(
    preferences: NativeAppSession, check_conflict: bool
) -> None:
    """Returning to Desktop presents F8 on Quit and reports a conflict if F8 is reused."""

    session = preferences
    _bind_quit_to_f8(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Screen Reader Management")
    session.reader.drain(quiescence_timeout=0.25)
    for _ in range(4):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Keyboard Layout Desktop combo box")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Laptop")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Desktop")
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Screen Reader Management")
    _return_to_quit(session)
    if not check_conflict:
        _check_quit_binding(session)
        return

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Display the preferences window")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Orca+space selected")
    keyboard.tap_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: F8")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    conflict = "The key entered is already bound to Quit the screen reader application"
    assert spoken == [conflict]
    assert [line.full for line in brailled] == [conflict, " $l"]


_SLEEP = "Toggle sleep mode for the current application"
_BYPASS = "Toggle all Orca command keys"
_SLEEP_ORCA_Q = "entries={'toggle_sleep_mode': [['q', '255', '256', '1']]}\n"
_BYPASS_ORCA_F8 = "entries={'bypass_mode_toggle': [['F8', '255', '256', '1']]}\n"
_SLEEP_CHORD = [keyboard.KEYSYM_SHIFT_L, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_CONTROL_L]


def _command_line(group: str, presentation: list[str]) -> str:
    """Returns the braille line of the only command in a group."""

    frame = f"orca application Screen Reader Preferences, {group}, Default frame"
    return f"{frame} viewport viewport {group} list box {' '.join(presentation)}"


def _check_command(session: NativeAppSession, group: str, presentation: list[str]) -> None:
    """Moves from a preferences control into the group and checks its only command."""

    preferences_helpers.go_to_commands(session)
    if group == "Sleep mode":
        # The optional Math navigation group precedes Sleep mode.
        keyboard.tap_key(keyboard.KEYSYM_END)
        for _ in range(4):
            keyboard.tap_key(keyboard.KEYSYM_UP, quick=True)
    else:
        for _ in range(3):
            keyboard.tap_key(keyboard.KEYSYM_DOWN, quick=True)
    session.reader.wait_for_speech(group)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session)[0] == [f"{group} List with 1 item", *presentation]
    # The braille of a new row can show its label wrapped to a smaller width than the final one.
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["list item", *presentation]
    assert [line.full for line in brailled] == [_command_line(group, presentation)]


@pytest.mark.native_app
def test_orca_modifier_binding_refused(preferences: NativeAppSession) -> None:
    """Orca refuses Orca+F8 for sleep mode, which keeps its binding."""

    session = preferences
    presentation = [_SLEEP, "Alt+Control+Shift+q"]
    _check_command(session, "Sleep mode", presentation)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("enter new key")
    session.orca.press_orca_key(keyboard.KEYSYM_F8)
    session.reader.wait_for_speech("Key captured: Orca+F8")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    message = "This command cannot be bound to a key using the Orca modifier"
    assert spoken == [message]
    assert [line.full for line in brailled] == [message, " $l"]
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == presentation
    assert [line.full for line in brailled] == [_command_line("Sleep mode", presentation)]


def _go_to_text_view(session: NativeAppSession) -> None:
    """Closes preferences and moves to the text view."""

    preferences_helpers.close_preferences()
    helpers.focus_window(gtk3_text_view.APP_TITLE)
    session.reader.wait_for_speech("Line one.")
    session.reader.drain()


def _check_sleep_mode_unbound(session: NativeAppSession) -> None:
    """Checks in the text view that neither Orca+q nor the default toggles sleep mode."""

    _go_to_text_view(session)
    session.orca.press_orca_key(keyboard.KEYSYM_Q)
    assert helpers.capture(session) == ([], [])
    keyboard.press_chord(_SLEEP_CHORD, keyboard.KEYSYM_Q)
    assert helpers.capture(session) == ([], [])


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences", [f"[default/keybindings]\n{_SLEEP_ORCA_Q}"], indirect=True, ids=["orca-q"]
)
def test_saved_orca_modifier_binding_ignored(preferences: NativeAppSession) -> None:
    """A saved Orca+q leaves sleep mode unbound, is shown as not valid and is kept on save."""

    session = preferences
    _check_command(session, "Sleep mode", [_SLEEP, "Orca+q (not valid)"])
    preferences_helpers.save_and_reopen(session)
    _check_command(session, "Sleep mode", [_SLEEP, "Orca+q (not valid)"])
    _check_sleep_mode_unbound(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences", [f"[default/keybindings]\n{_SLEEP_ORCA_Q}"], indirect=True, ids=["orca-q"]
)
@pytest.mark.parametrize(
    ("key", "message", "feedback", "presentation"),
    [
        (
            keyboard.KEYSYM_F8,
            "Key captured: F8. Press enter to confirm.",
            ["The new key is: F8", _command_line("Sleep mode", [" F8 $l"])],
            [_SLEEP, "F8"],
        ),
        (
            keyboard.KEYSYM_DELETE,
            "Key binding deleted. Press enter to confirm.",
            ["The keybinding has been removed.", " $l"],
            [_SLEEP],
        ),
    ],
    ids=["replace", "remove"],
)
def test_change_saved_orca_modifier_binding(
    preferences: NativeAppSession,
    key: int,
    message: str,
    feedback: list[str],
    presentation: list[str],
) -> None:
    """F8 replaces and Delete removes a saved Orca+q for sleep mode, also after saving."""

    session = preferences
    _check_command(session, "Sleep mode", [_SLEEP, "Orca+q (not valid)"])
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("enter new key")
    keyboard.tap_key(key)
    session.reader.wait_for_speech(message)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == presentation
    assert [line.full for line in brailled] == [
        *feedback,
        _command_line("Sleep mode", presentation),
    ]
    preferences_helpers.save_and_reopen(session)
    _check_command(session, "Sleep mode", presentation)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "preferences",
    [f"[default/apps/orcatextview/keybindings]\n{_BYPASS_ORCA_F8}"],
    indirect=True,
    ids=["app-orca-f8"],
)
def test_app_orca_modifier_binding_ignored(preferences: NativeAppSession) -> None:
    """An app-specific Orca+F8 leaves bypass mode unbound in that app only."""

    session = preferences
    _check_command(session, "Bypass mode", [_BYPASS, "Alt+BackSpace"])
    _go_to_text_view(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F8)
    assert helpers.capture(session) == ([], [])
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_BACKSPACE)
    assert helpers.capture(session) == ([], [])
