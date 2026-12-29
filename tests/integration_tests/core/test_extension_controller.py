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

"""Tests speech and braille from commands in a user extension."""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, orca_fixtures
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import NativeAppSession

_CONTROLLER = """
from gi.repository import Atspi

from orca import keybindings
from orca.command import KeyboardCommand
from orca.extension import Extension


class Sample(Extension):
    GROUP_LABEL = "Sample"

    def __init__(self):
        super().__init__()
        self._is_ready = False
        self._change = None

    def _get_commands(self):
        bindings = (
            ("F1", self.speak),
            ("F2", self.display),
            ("F3", self.display_until_replaced),
            ("F4", self.present_versions),
            ("F5", self.present_window),
            ("F6", self.present_object),
            ("F7", self.play_tone),
            ("F8", self.play_missing_sound),
            ("F9", self.set_clipboard),
            ("F10", self.append_to_clipboard),
            ("F11", self.where_am_i),
            ("F12", self.change_rate),
            ("1", self.save_settings),
            ("2", self.present_settings),
            ("3", self.reset_setting),
            ("4", self.present_location),
        )
        return [
            KeyboardCommand(
                function.__name__,
                function,
                self.GROUP_LABEL,
                function.__name__,
                desktop_keybinding=keybindings.KeyBinding(
                    key, keybindings.ORCA_ALT_MODIFIER_MASK
                ),
            )
            for key, function in bindings
        ]

    def on_ready(self):
        self._is_ready = True

    def on_region_changed(self, change):
        self._change = change

    def speak(self):
        return self.controller.speak_message_internal("Only spoken")

    def display(self):
        return self.controller.display_message_internal("Only brailled")

    def display_until_replaced(self):
        return self.controller.display_message_internal("Still here", persistent=True)

    def present_versions(self):
        version = self.controller.get_version_internal()
        atspi_version = self.controller.get_atspi_version_internal()
        return self.controller.present_message_internal(f"{version} / {atspi_version}")

    def present_window(self):
        window = self.controller.get_active_window_internal()
        return self.controller.present_message_internal(Atspi.Accessible.get_role_name(window))

    def present_object(self):
        obj = self.controller.get_current_object_internal()
        return self.controller.present_message_internal(Atspi.Accessible.get_role_name(obj))

    def play_tone(self):
        played = self.controller.play_tone_internal(0.1, 440, wave="triangle")
        return self.controller.present_message_internal(f"Tone: {played}")

    def play_missing_sound(self):
        played = self.controller.play_sound_file_internal("/missing.ogg")
        return self.controller.present_message_internal(f"Sound: {played}")

    def set_clipboard(self):
        return self.controller.set_clipboard_text_internal("First")

    def append_to_clipboard(self):
        return self.controller.append_clipboard_text_internal("second", " ")

    def where_am_i(self):
        return self.controller.execute_command_internal("WhereAmIPresenter", "WhereAmIBasic")

    def change_rate(self):
        self.controller.set_value_internal("SpeechManager", "Rate", 61)
        rate = self.controller.get_value_internal("SpeechManager", "Rate")
        return self.controller.present_message_internal(f"Rate: {rate}")

    def save_settings(self):
        self.settings.set("words", ["one", "two"])
        self.settings.set("count", 3)
        return True

    def present_settings(self):
        words = self.settings.get("words", default=[])
        count = self.settings.get("count", default=0)
        message = f"Ready: {self._is_ready} Words: {words} Count: {count}"
        return self.controller.present_message_internal(message)

    def reset_setting(self):
        return self.settings.reset("count")

    def present_location(self):
        change = self._change
        message = f"{change.mode.value} {change.start_offset} {change.end_offset}"
        return self.controller.present_message_internal(message)
"""


_LINE = "Line two has additional words to make it long enough that "
_TEXT = _LINE + " $l"
_BRAILLE = helpers.BrailleLine(1, _TEXT, _TEXT[:32], "\x00" * len(_TEXT))


@pytest.fixture(scope="module", name="extension")
def _extension(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Runs the text view with the sample extension approved."""

    approved = {"sample.py": hashlib.sha256(_CONTROLLER.encode()).hexdigest()}
    settings = f"[default/extensions]\napproved-user-extensions={approved}\n"
    with orca_fixtures.text_view_with_dconf(
        tmp_path_factory, settings, extensions={"sample.py": _CONTROLLER}
    ) as session:
        yield session


@pytest.fixture(name="controller")
def _controller(extension: NativeAppSession) -> NativeAppSession:
    """Starts each test on the second line of text."""

    extension.orca.set("ProfileManager", "ActiveProfile", "default")
    helpers.move_to_top(extension)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(extension) == ([_LINE], [_BRAILLE])
    return extension


def _run_command(
    session: NativeAppSession, key: int
) -> tuple[list[str], list[helpers.BrailleLine]]:
    session.orca.press_orca_key(key, [keyboard.KEYSYM_ALT_L])
    return helpers.capture(session, wait_async=True)


def _message(text: str) -> helpers.BrailleLine:
    return helpers.BrailleLine(0, text, text[:32], "\x00" * len(text))


@pytest.mark.native_app
def test_extension_messages(controller: NativeAppSession) -> None:
    """Tests speech and braille messages from a user extension."""

    session = controller
    session.orca.set("BraillePresenter", "FlashMessageDuration", 200)
    assert _run_command(session, keyboard.KEYSYM_F1) == (["Only spoken"], [])
    assert _run_command(session, keyboard.KEYSYM_F2) == ([], [_message("Only brailled"), _BRAILLE])
    assert _run_command(session, keyboard.KEYSYM_F3) == ([], [_message("Still here")])
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Line one.\n"]
    full = "OrcaTextView application frame Line one. $l"
    assert brailled == [_BRAILLE, helpers.BrailleLine(1, full, "Line one. $l", "\x00" * len(full))]


@pytest.mark.native_app
def test_extension_clipboard(controller: NativeAppSession) -> None:
    """Copies and appends text, then reads the clipboard after each command."""

    session = controller
    assert _run_command(session, keyboard.KEYSYM_F9) == ([], [])
    helpers.check_clipboard_contents(session, "First")
    assert _run_command(session, keyboard.KEYSYM_F10) == ([], [_BRAILLE])
    helpers.check_clipboard_contents(session, "First second")


@pytest.mark.native_app
def test_extension_controller(controller: NativeAppSession) -> None:
    """Tests using the controller from a user extension."""

    session = controller
    spoken, brailled = _run_command(session, keyboard.KEYSYM_F4)
    assert len(spoken) == 1
    assert re.fullmatch(r"\d+\..+ / \d+\.\d+\.\d+", spoken[0])
    assert brailled == [_message(spoken[0])]
    for key, message in (
        (keyboard.KEYSYM_F5, "frame"),
        (keyboard.KEYSYM_F6, "text"),
        (keyboard.KEYSYM_F7, "Tone: True"),
        (keyboard.KEYSYM_F8, "Sound: False"),
        (keyboard.KEYSYM_F12, "Rate: 61"),
    ):
        assert _run_command(session, key) == ([message], [_BRAILLE, _message(message)])

    assert _run_command(session, keyboard.KEYSYM_F11) == (
        ["multi-line text", _LINE],
        [_BRAILLE, _BRAILLE],
    )


def _check_presented(session: NativeAppSession, key: int, message: str) -> None:
    assert _run_command(session, key) == ([message], [_message(message)])


@pytest.mark.native_app
def test_extension_saved_settings(controller: NativeAppSession) -> None:
    """The extension reports its saved settings after a reset."""

    session = controller
    save, present, reset = keyboard.KEYSYM_1, keyboard.KEYSYM_2, keyboard.KEYSYM_3
    _check_presented(session, present, "Ready: True Words: [] Count: 0")
    assert _run_command(session, save) == ([], [_BRAILLE])
    _check_presented(session, present, "Ready: True Words: ['one', 'two'] Count: 3")
    assert _run_command(session, reset) == ([], [_BRAILLE])
    _check_presented(session, present, "Ready: True Words: ['one', 'two'] Count: 0")


@pytest.mark.native_app
def test_extension_location(controller: NativeAppSession) -> None:
    """The extension reports where flat review starts."""

    session = controller
    _check_presented(session, keyboard.KEYSYM_4, "caret-tracking 10 68")
    helpers.toggle_flat_review(session)
    _check_presented(session, keyboard.KEYSYM_4, "flat-review 0 0")
    helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_extension_caret_navigation(controller: NativeAppSession) -> None:
    """The extension reports the new position after Right Arrow."""

    session = controller
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    helpers.capture(session)
    try:
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.capture(session) == (
            ["i"],
            [_BRAILLE, helpers.BrailleLine(2, _TEXT, _TEXT[:32], "\x00" * len(_TEXT))],
        )
        _check_presented(session, keyboard.KEYSYM_4, "caret-navigator 11 11")
    finally:
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        helpers.capture(session)
