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

"""Keyboard navigation in Orca's global preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import helpers
from .apps import gtk3_text_view
from .harness import keyboard

if TYPE_CHECKING:
    from .orca_fixtures import NativeAppSession


_PAGES = (
    "Profiles",
    "Sleep mode",
    "Speech",
    "Braille",
    "Sound",
    "Commands",
    "Echo",
    "Flat Review",
    "Mouse",
    "Documents",
    "Say All",
    "Pronunciation",
    "Spell Check",
    "Chat",
    "Text Attributes",
    "System information",
    "User Extensions",
)
_OPTIONS = ("Help", "Apply", "Save", "Cancel")


def open_preferences(session: NativeAppSession) -> None:
    """Opens preferences with Profiles selected in the sidebar."""

    session.reader.reset()
    session.orca.press_orca_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences, Profiles", consume=False)


def close_preferences() -> None:
    """Sends the close request a window manager would send for Alt+F4 on X11."""

    # pylint: disable-next=import-outside-toplevel
    from Xlib import X, display  # type: ignore[import-untyped]

    # pylint: disable-next=import-outside-toplevel
    from Xlib.protocol import event  # type: ignore[import-untyped]

    connection = display.Display()
    try:
        window = connection.get_input_focus().focus
        if not (window.get_wm_name() or "").startswith("Screen Reader"):
            raise RuntimeError("Could not find the preferences window to close")
        window.send_event(
            event.ClientMessage(
                window=window,
                client_type=connection.intern_atom("WM_PROTOCOLS"),
                data=(32, [connection.intern_atom("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0]),
            )
        )
        connection.sync()
    finally:
        connection.close()


def go_to_page(session: NativeAppSession, page: str, *, from_options: bool = False) -> None:
    """Moves from a preferences control to the named page in the sidebar."""

    index = _PAGES.index(page)
    session.reader.reset()
    if not from_options:
        keyboard.tap_key(keyboard.KEYSYM_F10)
        session.reader.wait_for_speech("Options")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Categories")
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    for _ in range(index):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech(page, timeout=5.0)
    session.reader.drain(quiescence_timeout=0.2)


def go_to_option(session: NativeAppSession, option: str) -> None:
    """Moves to an item in the preferences window's Options menu."""

    index = _OPTIONS.index(option)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_F10)
    session.reader.wait_for_speech("Options")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("Help", consume=False)
    for _ in range(index):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech(option, consume=False)


def choose_option(session: NativeAppSession, option: str) -> None:
    """Activates an item in the preferences window's Options menu."""

    go_to_option(session, option)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


def save_and_reopen(session: NativeAppSession) -> None:
    """Saves the current settings and reopens preferences from the text view."""

    choose_option(session, "Save")
    session.reader.wait_for_speech("Screen reader settings reloaded.", timeout=3.0)
    reopen_preferences(session)


def reopen_preferences(session: NativeAppSession) -> None:
    """Returns to the text view and opens preferences again."""

    helpers.focus_window(gtk3_text_view.APP_TITLE)
    session.reader.wait_for_speech("Line one.")
    open_preferences(session)


def reopen_app_preferences(session: NativeAppSession) -> None:
    """Returns to the text view and opens its application preferences."""

    helpers.focus_window(gtk3_text_view.APP_TITLE)
    session.reader.wait_for_speech("Line one.")
    session.reader.reset()
    session.orca.press_orca_key(keyboard.KEYSYM_SPACE, [keyboard.KEYSYM_CONTROL_L])
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences for OrcaTextView")


def go_to_commands(session: NativeAppSession) -> None:
    """Moves to Screen Reader Management in the list of command groups."""

    go_to_page(session, "Commands")
    for label in (
        "Keyboard Layout",
        "Insert",
        "Keypad Insert",
        "Caps Lock",
        "Screen Reader Management",
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech(label, consume=False)


def go_to_first_command(session: NativeAppSession) -> None:
    """Moves to Quit in Screen Reader Management."""

    go_to_commands(session)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Quit the screen reader application", consume=False)


def start_keybinding_capture(session: NativeAppSession) -> None:
    """Starts editing the first command in Screen Reader Management."""

    go_to_first_command(session)
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("enter new key", consume=False)
    session.reader.wait_for_braille(" $l")


def enter_profile_name(session: NativeAppSession, name: str) -> None:
    """Submits a profile name, leaving any subsequent dialog for the caller."""

    session.reader.wait_for_speech("Profile Name")
    _submit_profile_name(session, name)


def _submit_profile_name(session: NativeAppSession, name: str) -> None:
    """Types a name in the focused entry and presses Enter."""

    keyboard.type_text(name)
    session.reader.wait_for_braille(f"{name} $l")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


def accept_profile_name(session: NativeAppSession, name: str) -> None:
    """Submits a unique name and returns focus to preferences."""

    _submit_profile_name(session, name)
    session.reader.wait_for_speech("Screen Reader Preferences", timeout=5.0, consume=False)
    helpers.focus_window("Screen Reader")


def open_new_profile_dialog(session: NativeAppSession) -> None:
    """Opens the name dialog from New Profile on the Profiles page."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New Profile")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("New Profile")


def create_profile(session: NativeAppSession, name: str) -> None:
    """Creates a profile from the Profiles page and makes it current."""

    open_new_profile_dialog(session)
    session.reader.wait_for_speech("Profile Name")
    accept_profile_name(session, name)


def go_to_profile_list(session: NativeAppSession) -> None:
    """Moves from Profiles in the sidebar to the first current profile radio button."""

    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Current Profile", consume=False)


def select_first_custom_profile(session: NativeAppSession) -> None:
    """Selects the first profile after Default on the Profiles page."""

    go_to_page(session, "Profiles")
    go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)


def open_rename_dialog(session: NativeAppSession) -> None:
    """Opens Rename for the profile whose radio button has focus."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Rename...")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Rename")


def rename_profile(session: NativeAppSession, name: str) -> None:
    """Renames the profile whose radio button has focus."""

    open_rename_dialog(session)
    session.reader.wait_for_speech("Profile Name")
    accept_profile_name(session, name)


def remove_profile(session: NativeAppSession) -> None:
    """Removes the profile whose radio button has focus."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Remove Profile... button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("Remove user profile")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Yes button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)


def go_to_global_voice_settings(session: NativeAppSession) -> None:
    """Moves to Global Voice Settings in the list of Speech pages."""

    go_to_page(session, "Speech")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Global Voice Settings")


def open_voice_sets(session: NativeAppSession) -> None:
    """Opens Voice Sets from the Speech page."""

    go_to_global_voice_settings(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.wait_for_speech("Voice Sets")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


def open_new_voice_set(session: NativeAppSession) -> None:
    """Opens the language combo box in the New Voice Set dialog."""

    open_voice_sets(session)
    session.reader.wait_for_speech("Voice sets are collections of voice types")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New Voice Set button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Voice Sets")
    session.reader.wait_for_speech("Voice Sets dialog")
    session.reader.wait_for_speech("Language: aa combo box")
    session.reader.wait_for_braille("Language: aa combo box")


def add_first_voice_set(session: NativeAppSession) -> None:
    """Adds the first language in the New Voice Set dialog."""

    open_new_voice_set(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("OK button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.wait_for_speech("New Voice Set button", timeout=5.0)


def go_to_pronunciations(session: NativeAppSession) -> None:
    """Moves to the New entry button on the Pronunciation page."""

    go_to_page(session, "Pronunciation")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("New entry button", consume=False)


def _enter_pronunciation(session: NativeAppSession, phrase: str, replacement: str) -> None:
    """Fills in both pronunciation fields and presses Enter."""

    session.reader.wait_for_speech("Actual String text")
    keyboard.type_text(phrase)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Replacement String text")
    keyboard.type_text(replacement)
    session.reader.wait_for_braille(f"{replacement} $l")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)


def add_pronunciation(session: NativeAppSession, phrase: str, replacement: str) -> None:
    """Adds a pronunciation from the New entry button."""

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Add New Pronunciation")
    _enter_pronunciation(session, phrase, replacement)


def edit_pronunciation(session: NativeAppSession, phrase: str, replacement: str) -> None:
    """Changes the phrase and replacement of the focused pronunciation row."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Edit button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Edit Pronunciation")
    _enter_pronunciation(session, phrase, replacement)


def delete_pronunciation(session: NativeAppSession) -> None:
    """Deletes the focused pronunciation row."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Delete button")
    session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
