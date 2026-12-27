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

"""Tests managing user extensions in Orca preferences."""

from __future__ import annotations

import hashlib
import struct
import subprocess
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, orca_fixtures, preferences_helpers
from tests.integration_tests.harness import keyboard
from tests.integration_tests.harness.sandboxed_dconf import SandboxedDconf

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from tests.integration_tests.orca_fixtures import NativeAppSession

_CELLS = "\u2813\u2811\u2807\u2807\u2815"

_EXTENSION = f"""
from orca import keybindings
from orca.command import KeyboardCommand
from orca.extension import Extension
from orca.extension_preferences import ExtensionPreference


class Sample(Extension):
    GROUP_LABEL = "Sample"
    DESCRIPTION = "Example settings"
    VERSION = "1.0"

    def _get_commands(self):
        return [
            KeyboardCommand(
                "display_cells",
                self.display_cells,
                self.GROUP_LABEL,
                "Display braille cells",
                desktop_keybinding=keybindings.KeyBinding("F9", keybindings.ORCA_MODIFIER_MASK),
            )
        ]

    def display_cells(self):
        return self.controller.present_pretranslated_braille_internal({_CELLS!a})

    def get_preferences(self):
        return [
            ExtensionPreference.boolean("details", "Show details"),
            ExtensionPreference.integer("limit", "Limit", 3),
            ExtensionPreference.string("prefix", "Prefix", "Note"),
        ]
"""


_ROLE_HOOK = """
    _reviewed_switch = False

    def on_spoken_role(self, role):
        from orca.extension import ActivePresentationMode

        if role.is_ancestor:
            return None
        if role.mode == ActivePresentationMode.FLAT_REVIEW and role.role_id == "role-switch":
            if self._reviewed_switch:
                return ""
            self._reviewed_switch = True
            return "toggle"
        if role.mode != ActivePresentationMode.FOCUS_TRACKING:
            return None
        if role.role_id == "role-switch":
            return ""
        if role.role_id == "role-button":
            name = role.obj.get_name()
            if name == "Delete":
                return ""
            if name == "Settings":
                return "control"
            if name == "Info":
                raise RuntimeError("Cannot handle this button")
        return None
"""


_OUTPUT_HOOKS = """
    def on_speech_output(self, output):
        from orca.extension import SpeechOutputResult

        if output.text == "Delete button":
            return SpeechOutputResult.replace("Remove")
        if output.text == "Info button":
            raise RuntimeError("Cannot handle this button")
        return None

    def on_braille_output(self, output):
        from orca.extension import BrailleOutputResult

        region = output.focused_region
        if region is None or region not in output.regions:
            return None
        if region.string == "Delete button":
            return BrailleOutputResult.replace("Remove")
        if region.string == "Info button":
            return BrailleOutputResult.consume_output()
        return None
"""


_ALL_CONTROLS = """
from orca.extension import Extension, ExtensionPreference


class Sample(Extension):
    GROUP_LABEL = "Sample"

    def get_preferences(self):
        return [
            ExtensionPreference.info("Choose your settings."),
            ExtensionPreference.path("folder", "Folder", "/usr", directory=True),
            ExtensionPreference.path("file", "File", "/usr/notes.txt"),
            ExtensionPreference.color("color", "Color", "#ff0000"),
            ExtensionPreference.floating("speed", "Speed", 0.5),
            ExtensionPreference.enum("size", "Size", (("s", "Small"), ("l", "Large")), "s"),
            ExtensionPreference.string_list(
                "words",
                "Words",
                ["one"],
                item_validator=str.isalpha,
                item_error="Use only letters.",
            ),
            ExtensionPreference.dictionary(
                "names",
                "Names",
                {"a": "Ann"},
                key_validator=str.isalpha,
                value_validator=str.isalpha,
            ),
        ]
"""

_THREE_ITEMS = _ALL_CONTROLS.replace('["one"]', '["one", "two", "three"]').replace(
    '{"a": "Ann"}', '{"a": "Ann", "b": "Bob", "c": "Cat"}'
)

_CLOCK = """
from orca import keybindings
from orca.command import KeyboardCommand
from orca.extension import Extension


class Clock(Extension):
    GROUP_LABEL = "Clock"

    def _get_commands(self):
        key = keybindings.KeyBinding("t", keybindings.ORCA_MODIFIER_MASK)
        return [
            KeyboardCommand(
                "clock", self.present, self.GROUP_LABEL, "Clock", desktop_keybinding=key
            )
        ]

    def present(self):
        return True
"""

_HOME = """
from orca import keybindings
from orca.command import KeyboardCommand
from orca.extension import Extension


class Home(Extension):
    GROUP_LABEL = "Home"

    def _get_commands(self):
        key = keybindings.KeyBinding("F1", keybindings.ORCA_ALT_MODIFIER_MASK)
        return [
            KeyboardCommand(
                "home", self.present, self.GROUP_LABEL, "Home", desktop_keybinding=key
            )
        ]

    def present(self):
        return self.controller.present_message_internal(self.GROUP_LABEL)
"""

_OFFICE = _HOME.replace("Home", "Office").replace("home", "office").replace("F1", "F2")

_PACKAGE = """
from orca import extension

translation = extension.get_translation(__file__)
_ = translation.gettext


class Weather(extension.Extension):
    GROUP_LABEL: str = translation.pgettext("title", "Weather")
    DESCRIPTION = _("Checks the forecast")
    AUTHOR = "Someone"
    WEBSITE = "https://example.org"
"""


@pytest.fixture(name="extensions")
def _extensions(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Iterator[NativeAppSession]:
    """Opens the User Extensions page with one unapproved extension."""

    source = getattr(request, "param", _EXTENSION)
    with orca_fixtures.text_view_with_dconf(
        tmp_path_factory, extensions={"sample.py": source}
    ) as session:
        preferences_helpers.open_preferences(session)
        preferences_helpers.go_to_page(session, "User Extensions")
        yield session


_FRAME = "orca application Screen Reader Preferences, User Extensions, Default frame"
_ROW = f"{_FRAME} viewport viewport User Extensions list box "
_DIALOG = "orca application Sample dialog viewport list box "


def _check(
    session: NativeAppSession, speech: list[str], text: str, *, prefix: str = _ROW, cursor: int = 1
) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == speech
    full = f"{prefix} {text}"
    assert brailled[-1] == helpers.BrailleLine(cursor, full, text[:32], "\x00" * len(full))


def _tab_to_button(session: NativeAppSession, count: int, name: str) -> None:
    for _ in range(count):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech(f"{name} button")
    session.reader.drain()


def _approve(session: NativeAppSession) -> None:
    _tab_to_button(session, 5, "Approve")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["Revoke"], "Revoke button")


@pytest.fixture
def _lock_approval(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Locks the extension approval key in a private dconf profile."""

    if not SandboxedDconf.is_available():
        pytest.skip("dconf is not installed")
    locks = tmp_path / "policy" / "locks"
    locks.mkdir(parents=True)
    (locks / "extensions").write_text(
        "/org/gnome/orca/default/extensions/approved-user-extensions\n", encoding="utf-8"
    )
    database = tmp_path / "database"
    subprocess.run(["dconf", "compile", database, locks.parent], check=True)
    profile = tmp_path / "profile"
    profile.write_text(f"user-db:user\nfile-db:{database}\n", encoding="utf-8")
    monkeypatch.setenv("DCONF_PROFILE", str(profile))


@pytest.mark.native_app
@pytest.mark.usefixtures("_lock_approval")
def test_extension_approval_locked(extensions: NativeAppSession) -> None:
    """Approving an extension announces that the decision could not be saved."""

    _tab_to_button(extensions, 5, "Approve")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    message = 'Could not save the approval status of "Sample".'
    assert helpers.capture(extensions) == (
        [message],
        [helpers.BrailleLine(0, message, message[:32], "\x00" * len(message))],
    )


@pytest.mark.native_app
def test_extension_profile_approval(extensions: NativeAppSession) -> None:
    """Revoking an extension in another profile presents the Approve button."""

    session = extensions
    _approve(session)
    preferences_helpers.go_to_page(session, "Profiles")
    preferences_helpers.create_profile(session, "Work")
    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_page(session, "User Extensions")
    _tab_to_button(session, 7, "Revoke")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["Approve"], "Approve button", prefix=_ROW.replace("Default", "Work"))


@pytest.mark.native_app
def test_extension_approval(extensions: NativeAppSession) -> None:
    """Tab reaches Settings only while the extension is approved and enabled."""

    session = extensions
    _approve(session)
    for button in ("Delete button", "Settings button", "Info button"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        _check(session, [button], button)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check(session, ["on switch"], "&=y switch")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["off"], "& y switch")
    for button in ("Info button", "Delete button"):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        _check(session, [button], button)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check(session, ["Info button"], "Info button")
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check(session, ["off switch"], "& y switch")

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["on"], "&=y switch")
    for button in ("Info button", "Settings button", "Delete button", "Revoke button"):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        _check(session, [button], button)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["Approve"], "Approve button")
    for button in ("Delete button", "Info button"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        _check(session, [button], button)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_EXTENSION + _ROLE_HOOK, id="role")], indirect=True
)
def test_extension_spoken_roles(extensions: NativeAppSession) -> None:
    """Shift+Tab and flat review change spoken roles and preserve names, states and braille."""

    session = extensions
    _approve(session)
    for speech, braille in (
        ("Delete", "Delete button"),
        ("Settings control", "Settings button"),
        ("Info button", "Info button"),
        ("on", "&=y switch"),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        _check(session, [speech], braille)

    for key, expected in (
        (keyboard.KEYSYM_KP_UP, ["on toggle Info Settings Delete Revoke"]),
        (keyboard.KEYSYM_KP_BEGIN, ["on"]),
        (keyboard.KEYSYM_KP_RIGHT, []),
        (keyboard.KEYSYM_KP_RIGHT, ["Info"]),
        (keyboard.KEYSYM_KP_RIGHT, ["Settings"]),
        (keyboard.KEYSYM_KP_RIGHT, ["Delete"]),
        (keyboard.KEYSYM_KP_RIGHT, ["Revoke"]),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == expected
        assert brailled[-1].full == "&=y switch Info Settings Delete Revoke $l"
    helpers.toggle_flat_review(session)

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["off"], "& y switch")
    for button in ("Info button", "Delete button"):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        _check(session, [button], button)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_EXTENSION + _OUTPUT_HOOKS, id="hooks")], indirect=True
)
def test_extension_output_hooks(extensions: NativeAppSession) -> None:
    """Shift+Tab presents the buttons as modified by the enabled extension."""

    session = extensions
    _approve(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Remove"],
        [helpers.BrailleLine(1, "Remove", "Remove", "\x00" * 6)],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    text = "Settings button"
    full = f"{_ROW} {text}"
    assert helpers.capture(session) == (
        [text],
        [helpers.BrailleLine(1, full, text, "\x00" * len(full))],
    )

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (["Info button"], [])

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.capture(session)
    for button in ("Info button", "Delete button"):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        full = f"{_ROW} {button}"
        assert helpers.capture(session) == (
            [button],
            [helpers.BrailleLine(1, full, button, "\x00" * len(full))],
        )


@pytest.mark.native_app
def test_extension_pretranslated_braille(extensions: NativeAppSession) -> None:
    """Orca+F9 displays the extension's braille cells unchanged with contraction enabled."""

    session = extensions
    _approve(session)
    session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", True)
    session.orca.set("BraillePresenter", "ContractionTable", "en-us-g2")
    session.orca.press_orca_key(keyboard.KEYSYM_F9)
    assert helpers.capture(session) == ([], [helpers.BrailleLine(0, _CELLS, _CELLS, "\x00" * 5)])


def _open_settings(session: NativeAppSession, enabled: bool) -> None:
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    state = "on" if enabled else "off"
    indicator = "&=y" if enabled else "& y"
    _check(
        session,
        ["Sample dialog", "List with 3 items", f"Show details {state} switch"],
        f"{indicator} Show details switch",
        prefix=_DIALOG,
    )


def _check_saved_fields(session: NativeAppSession) -> None:
    for label, speech, value in (
        ("Limit", ["Limit spin button", "4"], "4"),
        ("Prefix", ["Prefix text", "New", "selected"], "New"),
    ):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        text = f"{label} {value} $l"
        full = f"{_DIALOG} {text}"
        mask = "\x00" * full.index(value) + "\xc0" * len(value) + "\x00" * 3
        assert brailled[-1] == helpers.BrailleLine(
            text.index(value) + len(value) + 1, full, text, mask
        )


@pytest.mark.native_app
def test_extension_settings(extensions: NativeAppSession) -> None:
    """Reopening Settings presents the saved values. Escape discards subsequent changes."""

    session = extensions
    _approve(session)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Settings button")
    session.reader.drain()
    _open_settings(session, enabled=False)

    keyboard.tap_key(keyboard.KEYSYM_KP_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Show details off switch"]
    assert brailled[-1].full == "Show details & y switch $l"
    helpers.toggle_flat_review(session)

    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["on"], "&=y Show details switch", prefix=_DIALOG)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Limit spin button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _check(session, ["4"], "Limit 4 $l", prefix=_DIALOG, cursor=7)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("selected")
    keyboard.type_text("New")
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_O)
    session.reader.wait_for_speech("Settings button")
    session.reader.drain()

    preferences_helpers.save_and_reopen(session)
    preferences_helpers.go_to_page(session, "User Extensions")
    _tab_to_button(session, 5, "Settings")
    _open_settings(session, enabled=True)
    _check_saved_fields(session)
    keyboard.type_text("Other")
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Settings button")
    session.reader.drain()
    _open_settings(session, enabled=True)
    _check_saved_fields(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


@pytest.fixture(name="extension_profiles")
def _extension_profiles(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Opens preferences with the same extension limit in Work and Default."""

    approved = {"sample.py": hashlib.sha256(_EXTENSION.encode()).hexdigest()}
    settings = f"""
[default/extensions]
approved-user-extensions={approved}
[default/extensions/sample]
settings={{'details': <true>, 'limit': <4>}}
[work/metadata]
display-name='Work'
internal-name='work'
[work/extensions/sample]
settings={{'limit': <4>}}
"""
    with orca_fixtures.text_view_with_dconf(
        tmp_path_factory, settings, extensions={"sample.py": _EXTENSION}
    ) as session:
        preferences_helpers.open_preferences(session)
        yield session


def _open_profile_settings(session: NativeAppSession, *, enabled: bool) -> None:
    preferences_helpers.go_to_page(session, "User Extensions")
    _tab_to_button(session, 5, "Settings")
    _open_settings(session, enabled=enabled)


def _turn_off_details(session: NativeAppSession) -> None:
    _open_profile_settings(session, enabled=True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["off"], "& y Show details switch", prefix=_DIALOG)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_O)
    session.reader.wait_for_speech("Settings button")


@pytest.mark.native_app
def test_extension_profile_settings(extension_profiles: NativeAppSession) -> None:
    """Changing Default's limit leaves Work's saved settings intact."""

    session = extension_profiles
    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    _turn_off_details(session)
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.go_to_profile_list(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Work selected radio button")
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.wait_for_speech("Default selected radio button")
    _open_profile_settings(session, enabled=True)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Limit spin button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_UP)
    _check(session, ["5"], "Limit 5 $l", prefix=_DIALOG, cursor=7)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_O)
    session.reader.wait_for_speech("Settings button")
    preferences_helpers.save_and_reopen(session)

    preferences_helpers.select_first_custom_profile(session)
    session.reader.wait_for_speech("Work selected radio button")
    _open_profile_settings(session, enabled=False)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Limit spin button", "4"]
    text = "Limit 4 $l"
    full = _DIALOG + " " + text
    mask = "\x00" * full.index("4") + "\xc0" + "\x00" * 3
    assert brailled[-1] == helpers.BrailleLine(8, full, text, mask)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


@pytest.mark.native_app
def test_discard_extension_settings(extension_profiles: NativeAppSession) -> None:
    """Switching profiles discards the unsaved change to Show details."""

    session = extension_profiles
    _turn_off_details(session)
    preferences_helpers.select_first_custom_profile(session)
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("Cancel button")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Continue button")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    helpers.focus_window("Screen Reader")
    session.reader.wait_for_speech("Screen Reader Preferences")
    preferences_helpers.save_and_reopen(session)
    _open_profile_settings(session, enabled=True)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


def _request_deletion(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    _check(
        session,
        [
            "alert Warning",
            (
                "Delete user extension? The following extension will be permanently deleted "
                "from your user extensions folder: Sample. Do you want to continue?"
            ),
            "No button",
            "Alt+N",
        ],
        "No button Alt+N",
        prefix="orca application Warning alert",
    )


def _check_empty_list(session: NativeAppSession, *, after_deletion: bool) -> None:
    message = "No user extensions found."
    speech = ["User Extensions list box", message]
    if after_deletion:
        speech.insert(0, "Screen Reader Preferences, User Extensions, Default")
    spoken, brailled = helpers.capture(session)
    assert spoken == speech
    assert brailled[-1] == helpers.BrailleLine(26, message + " ", message + " ")


@pytest.mark.native_app
def test_extension_info_and_deletion(extensions: NativeAppSession) -> None:
    """Info presents the extension's details. Deleting it requires confirmation."""

    session = extensions
    _tab_to_button(session, 3, "Info")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    info = "orca application Sample dialog list box"
    _check(
        session, ["Sample dialog", "List with 5 items", "Name: Sample"], "Name: Sample", prefix=info
    )
    for key, text in (
        (keyboard.KEYSYM_DOWN, "Description: Example settings"),
        (keyboard.KEYSYM_END, "Version: 1.0"),
        (keyboard.KEYSYM_UP, "Status: Not approved"),
    ):
        keyboard.tap_key(key)
        _check(session, [text], text, prefix=info)

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Info button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(session, ["Delete button"], "Delete button")
    _request_deletion(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    _request_deletion(session)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.wait_for_speech("Screen Reader Preferences")
    session.reader.drain()
    preferences_helpers.go_to_page(session, "User Extensions")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check_empty_list(session, after_deletion=False)


@pytest.mark.native_app
def test_delete_last_extension_focus(extensions: NativeAppSession) -> None:
    """Deleting the last extension presents the message that no extensions were found."""

    session = extensions
    _approve(session)
    session.orca.press_orca_key(keyboard.KEYSYM_F9)
    assert helpers.capture(session) == ([], [helpers.BrailleLine(0, _CELLS, _CELLS, "\x00" * 5)])
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check(session, ["Delete button"], "Delete button")
    _request_deletion(session)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.wait_for_speech("Screen Reader Preferences", consume=False)
    _check_empty_list(session, after_deletion=True)
    session.orca.press_orca_key(keyboard.KEYSYM_F9)
    assert helpers.capture(session) == ([], [])


_SAMPLE_DIALOG = "orca application Sample dialog viewport"
_SETTINGS_BUTTON = ["User Extensions List with 1 item", "Settings button"]


def _tab(
    session: NativeAppSession,
    speech: list[str],
    text: str,
    *,
    prefix: str = _DIALOG,
    cursor: int = 1,
) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(session, speech, text, prefix=prefix, cursor=cursor)


def _tab_to_text(session: NativeAppSession, label: str, value: str) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{label} text", value, "selected"]
    assert brailled[-1].full == f"{_DIALOG} {label} {value} $l"


def _open_all_controls(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    message = "Choose your settings."
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Sample dialog", message]
    assert brailled[-1].full == f"{message} "


def _approve_and_open_all_controls(session: NativeAppSession) -> None:
    _approve(session)
    for button in ("Delete button", "Settings button"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        _check(session, [button], button)
    _open_all_controls(session)


def _accept_and_reopen(session: NativeAppSession) -> None:
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_O)
    session.reader.wait_for_speech("Screen Reader Preferences", consume=False)
    _check(
        session,
        ["Screen Reader Preferences, User Extensions, Default", *_SETTINGS_BUTTON],
        "Settings button",
    )
    _open_all_controls(session)


def _open_dialog(session: NativeAppSession, title: str) -> tuple[list[str], str]:
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window(title)
    session.reader.wait_for_speech(title, consume=False)
    spoken, brailled = helpers.capture(session)
    return spoken, brailled[-1].full


def _return_to_settings(session: NativeAppSession, key: int, speech: list[str], text: str) -> None:
    keyboard.tap_key(key)
    session.reader.wait_for_speech("Sample dialog", consume=False)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Sample dialog", *speech]
    assert brailled[-1].full == text


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_ALL_CONTROLS, id="all_controls")], indirect=True
)
def test_extension_setting_controls(extensions: NativeAppSession) -> None:
    """Reopening the settings dialog presents the new values."""

    session = extensions
    _approve_and_open_all_controls(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 5 items", "Folder text", "/usr", "selected"]
    assert brailled[-1].full == f"{_DIALOG} Folder /usr $l"
    browse = "Folder: Browse... button"
    _tab(session, [browse], browse)
    # The folder chooser presents the contents of the local file system.
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Folder")
    session.reader.wait_for_speech("Folder file chooser")
    session.reader.drain()
    _return_to_settings(
        session, keyboard.KEYSYM_ESCAPE, ["List with 5 items", browse], f"{_DIALOG} {browse}"
    )

    _tab_to_text(session, "File", "/usr/notes.txt")
    browse = "File: Browse... button"
    _tab(session, [browse], browse)
    spoken, braille = _open_dialog(session, "File")
    assert spoken == ["File file chooser", "Name: text", "notes.txt", "Alt+N"]
    chooser = "orca application File file chooser File Chooser Widget file chooser"
    assert braille == f"{chooser} Name: notes.txt $l Alt+N"
    keyboard.type_text("other")
    session.reader.drain()
    _return_to_settings(
        session, keyboard.KEYSYM_RETURN, ["List with 5 items", browse], f"{_DIALOG} {browse}"
    )

    _tab(session, ["Color button"], "Color button")
    spoken, braille = _open_dialog(session, "Pick a Color")
    color = "Very Light Blue"
    assert spoken == ["Pick a Color dialog", f"{color} not selected radio button"]
    assert braille == f"orca application Pick a Color dialog & y {color} radio button"
    color = "Very Light Green"
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{color} not selected radio button"]
    assert brailled[-1].full == f"orca application Pick a Color dialog & y {color} radio button"
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["selected"]
    assert brailled[-1].full == f"orca application Pick a Color dialog &=y {color} radio button"
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_S)
    helpers.focus_window("Sample")
    session.reader.wait_for_speech("Color button")
    session.reader.drain()

    _tab(session, ["Speed horizontal slider 0.5 50 percent."], "Speed 0.5 horizontal slider")
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    _check(session, ["0.51"], "Speed 0.51 horizontal slider", prefix=_DIALOG)
    _tab(session, ["Size Small combo box"], "Size Small combo box", cursor=6)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check(session, ["Large"], "Size Large combo box", prefix=_DIALOG, cursor=6)

    _accept_and_reopen(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain()
    session.reader.reset()
    _tab_to_text(session, "File", "/usr/other.txt")
    _tab(session, [browse], browse)
    _tab(session, ["Color button"], "Color button")
    _tab(session, ["Speed horizontal slider 0.51 51 percent."], "Speed 0.51 horizontal slider")
    _tab(session, ["Size Large combo box"], "Size Large combo box", cursor=6)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


def _tab_to_button_after(session: NativeAppSession, button: str, count: int) -> None:
    for _ in range(20):
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        if helpers.speech(session)[-1:] == [button]:
            break
    else:
        pytest.fail(f"Tab did not reach {button}")
    for _ in range(count):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.drain()
    session.reader.reset()


def _check_editor(session: NativeAppSession, title: str, label: str, value: str = "") -> None:
    spoken, braille = _open_dialog(session, title)
    contents = [value, "selected"] if value else []
    assert spoken == [f"{title} dialog", f"{label} text", *contents]
    if value:
        assert braille == f"orca application {title} dialog {label} {value} $l"
    else:
        assert braille == f"{label}  $l"


def _type_invalid(session: NativeAppSession, title: str, label: str, text: str, error: str) -> None:
    keyboard.type_text(text)
    session.reader.wait_for_speech(f"invalid entry: {error}")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session) == ([], [])
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    full = f"orca application {title} dialog {error}"
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{error} selected"]
    assert brailled[-1].full == full
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [f"{label} text", text, "selected", f"invalid entry: {error}"]
    assert (
        brailled[-1].full == f"orca application {title} dialog {label} {text} $l invalid: {error}"
    )


def _submit(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.wait_for_speech("Sample dialog")
    session.reader.drain()


def _check_first_item(session: NativeAppSession, label: str, count: int, item: str) -> None:
    items = "1 item" if count == 1 else f"{count} items"
    buttons = "Delete button Edit button"
    _tab_to_button_after(session, f"{label}: New item button", 0)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(
        session,
        [f"{label} List with {items}", *item.split(), "Delete button", "Edit button"],
        f"{item} {buttons}",
        prefix=f"{_SAMPLE_DIALOG} viewport {label} list box",
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_ALL_CONTROLS, id="all_controls")], indirect=True
)
def test_extension_list_setting(extensions: NativeAppSession) -> None:
    """Reopening a list presents the edited items."""

    session = extensions
    _approve_and_open_all_controls(session)

    new_item = "Words: New item button"
    _tab_to_button_after(session, new_item, 0)
    _check_editor(session, "New item", "New item")
    _type_invalid(session, "New item", "New item", "1", "Use only letters.")
    _type_invalid(session, "New item", "New item", "one", "Item already exists.")
    _return_to_settings(session, keyboard.KEYSYM_ESCAPE, [new_item], f"{_SAMPLE_DIALOG} {new_item}")
    _check_editor(session, "New item", "New item")
    keyboard.type_text("two")
    session.reader.drain()
    _return_to_settings(session, keyboard.KEYSYM_RETURN, [new_item], f"{_SAMPLE_DIALOG} {new_item}")
    _accept_and_reopen(session)

    _check_first_item(session, "Words", 2, "one")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Edit button")
    session.reader.drain()
    _check_editor(session, "Edit", "Edit", "one")
    keyboard.type_text("three")
    session.reader.drain()
    _submit(session)
    _accept_and_reopen(session)

    _check_first_item(session, "Words", 2, "three")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.drain()
    _accept_and_reopen(session)
    _check_first_item(session, "Words", 1, "two")
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_ALL_CONTROLS, id="all_controls")], indirect=True
)
def test_extension_dictionary_setting(extensions: NativeAppSession) -> None:
    """Reopening a dictionary presents the edited items."""

    session = extensions
    _approve_and_open_all_controls(session)

    new_item = "Names: New item button"
    _tab_to_button_after(session, new_item, 0)
    _check_editor(session, "New item", "Name")
    _type_invalid(session, "New item", "Name", "1", "Invalid item.")
    _type_invalid(session, "New item", "Name", "a", "Item already exists.")
    keyboard.tap_key(keyboard.KEYSYM_END)
    keyboard.type_text("b")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Value text"]
    assert brailled[-1].full == "Value  $l"
    keyboard.type_text("2")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Invalid value. selected"]
    assert brailled[-1].full == "orca application New item dialog Invalid value."
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("selected")
    keyboard.type_text("Bob")
    session.reader.drain()
    _return_to_settings(session, keyboard.KEYSYM_RETURN, [new_item], f"{_SAMPLE_DIALOG} {new_item}")
    _accept_and_reopen(session)

    _check_first_item(session, "Names", 2, "a Ann")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Edit button")
    session.reader.drain()
    _check_editor(session, "Edit", "Name", "a")
    keyboard.type_text("c")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("selected")
    keyboard.type_text("Cat")
    session.reader.drain()
    _submit(session)
    _accept_and_reopen(session)

    _check_first_item(session, "Names", 2, "ab Bob")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    session.reader.drain()
    _accept_and_reopen(session)
    _check_first_item(session, "Names", 1, "c Cat")
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)


def _tab_to_first_item(session: NativeAppSession, setting: str) -> None:
    _approve_and_open_all_controls(session)
    _tab_to_button_after(session, f"{setting}: New item button", 2)


def _focused_item(setting: str, item: str) -> tuple[list[str], str]:
    """Returns the speech and braille for an item which has focus."""

    context = f"{_SAMPLE_DIALOG} viewport {setting} list box"
    speech = [*item.split(), "Delete button", "Edit button"]
    return speech, f"{context} {item} Delete button Edit button"


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_THREE_ITEMS, id="three_items")], indirect=True
)
@pytest.mark.parametrize(
    "setting,label,old,new,item",
    [("Words", "Edit", "one", "four", "four"), ("Names", "Name", "a", "d", "d Ann")],
    ids=["list", "dictionary"],
)
def test_focus_after_editing_item(
    extensions: NativeAppSession, setting: str, label: str, old: str, new: str, item: str
) -> None:
    """Saving an edit presents the updated item."""

    session = extensions
    _tab_to_first_item(session, setting)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    context = f"{_SAMPLE_DIALOG} viewport {setting} list box"
    _check(session, ["Edit button"], "Edit button", prefix=f"{context} ")
    _check_editor(session, "Edit", label, old)
    items = f"{setting} List with 3 items"
    _return_to_settings(
        session, keyboard.KEYSYM_ESCAPE, [items, "Edit button"], f"{context}  Edit button"
    )
    _check_editor(session, "Edit", label, old)
    keyboard.type_text(new)
    session.reader.drain()
    speech, braille = _focused_item(setting, item)
    _return_to_settings(session, keyboard.KEYSYM_RETURN, [items, *speech], braille)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_THREE_ITEMS, id="three_items")], indirect=True
)
@pytest.mark.parametrize(
    "setting,items",
    [("Words", ("one", "two", "three")), ("Names", ("a Ann", "b Bob", "c Cat"))],
    ids=["list", "dictionary"],
)
def test_focus_after_deleting_item(
    extensions: NativeAppSession, setting: str, items: tuple[str, str, str]
) -> None:
    """Deleting an item presents its neighbor or the New item button."""

    session = extensions
    _tab_to_first_item(session, setting)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain()
    first, _second, third = items
    for count, item in ((2, third), (1, first)):
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        session.reader.wait_for_speech("Delete button")
        session.reader.drain()
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        spoken, brailled = helpers.capture(session, wait_async=True)
        speech, braille = _focused_item(setting, item)
        # We also present the dialog and the list if the deleted button is already gone.
        size = "1 item" if count == 1 else "2 items"
        listing = f"{setting} List with {size}"
        assert spoken in (speech, [listing, *speech], ["Sample dialog", listing, *speech])
        assert brailled[-1].full == braille

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Delete button")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    new_item = f"{setting}: New item button"
    _check(session, [new_item], new_item, prefix=_SAMPLE_DIALOG)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_ALL_CONTROLS, id="all_controls")], indirect=True
)
def test_fix_invalid_name(extensions: NativeAppSession) -> None:
    """Correcting a duplicate name announces that the entry is valid."""

    session = extensions
    _approve_and_open_all_controls(session)
    _tab_to_button_after(session, "Names: New item button", 0)
    _check_editor(session, "New item", "Name")
    _type_invalid(session, "New item", "Name", "a", "Item already exists.")
    keyboard.tap_key(keyboard.KEYSYM_END)
    session.reader.drain()
    keyboard.type_text("b")
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert brailled[-1].full == "orca application New item dialog Name ab $l"
    assert spoken == ["b", "Entry valid."]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions", [pytest.param(_ALL_CONTROLS, id="all_controls")], indirect=True
)
def test_type_invalid_value(extensions: NativeAppSession) -> None:
    """Typing a number in a letters-only field presents the error."""

    session = extensions
    _approve_and_open_all_controls(session)
    _tab_to_button_after(session, "Names: New item button", 0)
    _check_editor(session, "New item", "Name")
    keyboard.type_text("b")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Value text"]
    assert brailled[-1].full == "Value  $l"
    keyboard.type_text("2")
    spoken, brailled = helpers.capture(session, wait_async=True)
    dialog = "orca application New item dialog"
    assert brailled[-1].full == f"{dialog} Value 2 $l invalid: Invalid value."
    assert spoken == ["2", "invalid entry: Invalid value."]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    session.reader.drain()
    keyboard.type_text("3")
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert brailled[-1].full == f"{dialog} Value 3 $l invalid: Invalid value."
    assert spoken == ["3", "Text unselected."]


@pytest.mark.native_app
@pytest.mark.parametrize(
    "extensions",
    [pytest.param(_ALL_CONTROLS.replace('["one"]', "[]"), id="empty_list")],
    indirect=True,
)
def test_tab_past_empty_list(extensions: NativeAppSession) -> None:
    """Tab skips an empty list and presents the next setting."""

    session = extensions
    _approve_and_open_all_controls(session)
    _tab_to_button_after(session, "Words: New item button", 0)
    new_item = "Names: New item button"
    _tab(session, [new_item], new_item, prefix=_SAMPLE_DIALOG)


def _approval(*sources: tuple[str, str]) -> str:
    """Returns the settings which approve each (filename, contents)."""

    approved = {name: hashlib.sha256(source.encode()).hexdigest() for name, source in sources}
    return f"[default/extensions]\napproved-user-extensions={approved}\n"


def _translations(messages: dict[str, str]) -> bytes:
    """Returns the contents of a compiled translation file."""

    entries = sorted({"": "Content-Type: text/plain; charset=UTF-8\n", **messages}.items())
    count = len(entries)
    offset = 28 + 16 * count
    tables = strings = b""
    for column in zip(*entries, strict=True):
        for text in column:
            encoded = text.encode()
            tables += struct.pack("<II", len(encoded), offset + len(strings))
            strings += encoded + b"\0"
    header = struct.pack("<7I", 0x950412DE, 0, count, 28, 28 + 8 * count, 0, 0)
    return header + tables + strings


@pytest.fixture(name="several_extensions")
def _several_extensions(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Opens the User Extensions page with extensions in different states."""

    timer = _CLOCK.replace("Clock", "Timer")
    sample = _CLOCK.replace("Clock", "Sample")
    extensions: dict[str, str | bytes] = {
        "clock.py": _CLOCK,
        "empty/readme.txt": "This is not an extension.",
        "notes.py": "class Notes:\n    pass\n",
        "sample.py": sample,
        "timer.py": timer,
        "weather/__init__.py": _PACKAGE,
        "weather/__init__.py~": "This is an old copy.",
        "weather/locale/en/LC_MESSAGES/weather.mo": _translations(
            {"Checks the forecast": "Checks your forecast"}
        ),
        "weather/locale/en_US/LC_MESSAGES/weather.mo": _translations(
            {"title\x04Weather": "Local weather"}
        ),
    }
    settings = _approval(("clock.py", _CLOCK), ("sample.py", "Something else"), ("timer.py", timer))
    settings += "disabled-extensions=['Timer']\n"
    with orca_fixtures.text_view_with_dconf(
        tmp_path_factory, settings, extensions=extensions
    ) as session:
        preferences_helpers.open_preferences(session)
        preferences_helpers.go_to_page(session, "User Extensions")
        yield session


def _check_extensions_in_profile(session: NativeAppSession, profile: str) -> None:
    for name, key, enabled_profile in (
        ("Home", keyboard.KEYSYM_F1, "default"),
        ("Office", keyboard.KEYSYM_F2, "work"),
    ):
        session.orca.press_orca_key(key, [keyboard.KEYSYM_ALT_L])
        spoken, brailled = helpers.capture(session)
        if profile == enabled_profile:
            assert spoken == [name]
            assert brailled == [helpers.BrailleLine(0, name, name, "\x00" * len(name))]
        else:
            assert (spoken, brailled) == ([], [])


@pytest.fixture(name="profile_extensions")
def _profile_extensions(
    tmp_path_factory: pytest.TempPathFactory, profile: str
) -> Iterator[NativeAppSession]:
    """Starts Orca with different extensions enabled in Default and Work."""

    settings = f"""{_approval(("home.py", _HOME), ("office.py", _OFFICE))}
disabled-extensions=['Office']
[work/metadata]
display-name='Work'
internal-name='work'
[work/extensions]
disabled-extensions=['Home']
[quiet/metadata]
display-name='Quiet'
internal-name='quiet'
[quiet/extensions]
disabled-extensions=['Home', 'Office']
"""
    with orca_fixtures.text_view_with_dconf(
        tmp_path_factory,
        settings,
        extensions={"home.py": _HOME, "office.py": _OFFICE},
        profile=profile,
    ) as session:
        yield session


@pytest.mark.native_app
@pytest.mark.parametrize("profile", ["default", "work"])
def test_extensions_enabled_in_one_profile(
    profile_extensions: NativeAppSession, profile: str
) -> None:
    """Only the active profile's enabled commands present messages."""

    session = profile_extensions
    other = "work" if profile == "default" else "default"
    _check_extensions_in_profile(session, profile)
    for new_profile in (other, profile):
        session.orca.set("ProfileManager", "ActiveProfile", new_profile)
        session.reader.drain()
        _check_extensions_in_profile(session, new_profile)


@pytest.mark.native_app
@pytest.mark.parametrize("profile", ["default", "work"])
def test_disable_modified_extension(profile_extensions: NativeAppSession, profile: str) -> None:
    """Switching profiles silences a command from a modified extension."""

    session = profile_extensions
    _check_extensions_in_profile(session, profile)
    if profile == "default":
        name, source, key = "home.py", _HOME, keyboard.KEYSYM_F1
    else:
        name, source, key = "office.py", _OFFICE, keyboard.KEYSYM_F2
    path = session.orca.get_extensions_directory() / name
    path.write_text(source + "\n", encoding="utf-8")
    for new_profile in ("quiet", profile):
        session.orca.set("ProfileManager", "ActiveProfile", new_profile)
        session.reader.drain()
        session.orca.press_orca_key(key, [keyboard.KEYSYM_ALT_L])
        assert helpers.capture(session) == ([], [])


def _extension_row_braille(text: str, switch: str, buttons: list[str]) -> str:
    names = " ".join(button.removesuffix(" grayed") for button in buttons)
    indicator = "&=y" if switch.startswith("on") else "& y"
    return f"{_ROW.rstrip()} {text} {indicator} switch {names}"


def _tab_to_extension_row(
    session: NativeAppSession, text: str, switch: str, buttons: list[str], *context: str
) -> None:
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == [*context, text, switch, *buttons]
    assert brailled[-1].full == _extension_row_braille(text, switch, buttons)


def _check_buttons(session: NativeAppSession, *buttons: str) -> None:
    for button in buttons:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        _check(session, [button], button)


def _open_info(session: NativeAppSession, name: str, count: int) -> str:
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    prefix = f"orca application {name} dialog list box"
    speech = [f"{name} dialog", f"List with {count} items", f"Name: {name}"]
    _check(session, speech, f"Name: {name}", prefix=prefix)
    return prefix


def _close_info(session: NativeAppSession) -> None:
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.wait_for_speech("Info button")
    session.reader.drain()


@pytest.mark.native_app
def test_extension_statuses(several_extensions: NativeAppSession) -> None:
    """Tab presents each extension's status and available actions."""

    session = several_extensions
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Only approve extensions that you trust.")
    session.reader.drain()

    info, settings, delete = "Info button", "Settings button grayed", "Delete button"
    row = ("Clock: clock.py", "on switch", [info, settings, delete, "Revoke button"])
    _tab_to_extension_row(session, *row, "User Extensions List with 5 items")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(session, ["on switch"], "&=y switch")
    _check_buttons(session, info)
    prefix = _open_info(session, "Clock", 3)
    keyboard.tap_key(keyboard.KEYSYM_END)
    status = "Status: Approved; Some commands were unbound due to conflicts."
    spoken, brailled = helpers.capture(session)
    assert spoken == [status]
    assert brailled[-1].full == f"{prefix} {status}"
    assert brailled[-1].visible == "Status: Approved; Some commands "
    _close_info(session)
    _check_buttons(session, delete, "Revoke button")

    off = "off switch grayed"
    _tab_to_extension_row(
        session,
        "Invalid: notes.py\nInvalid",
        off,
        [info, settings, delete, "Approve button grayed"],
    )
    _check_buttons(session, info, delete)

    _tab_to_extension_row(
        session,
        "Sample: sample.py\nModified; re-approval required",
        off,
        [info, settings, delete, "Re-approve button"],
    )
    _check_buttons(session, info, delete, "Re-approve button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["Revoke"], "Revoke button")

    row = ("Timer: timer.py", "off switch", [info, settings, delete, "Revoke button"])
    _tab_to_extension_row(session, *row)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(session, ["off switch"], "& y switch")
    _check_buttons(session, info, delete, "Revoke button")

    _tab_to_extension_row(
        session,
        "Local weather: weather\nChecks your forecast",
        off,
        [info, settings, delete, "Approve button"],
    )
    _check_buttons(session, info)
    prefix = _open_info(session, "Local weather", 6)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check(
        session,
        ["Description: Checks your forecast"],
        "Description: Checks your forecast",
        prefix=prefix,
    )
    keyboard.tap_key(keyboard.KEYSYM_END)
    website = "Website: https://example.org button"
    _check(session, [website], website, prefix=f"{prefix} ")
    _close_info(session)


@pytest.mark.native_app
def test_focus_after_deleting_extension(several_extensions: NativeAppSession) -> None:
    """Deleting an extension presents the next one."""

    session = several_extensions
    _tab_to_button(session, 12, "Delete")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    session.reader.wait_for_speech("No button")
    session.reader.drain()
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.wait_for_speech("Screen Reader Preferences", consume=False)
    spoken, brailled = helpers.capture(session, wait_async=True)
    text, switch = "Timer: timer.py", "off switch"
    buttons = ["Info button", "Settings button grayed", "Delete button", "Revoke button"]
    context = [
        "Screen Reader Preferences, User Extensions, Default",
        "User Extensions List with 4 items",
    ]
    assert spoken == [*context, text, switch, *buttons]
    assert brailled[-1].full == _extension_row_braille(text, switch, buttons)


@pytest.mark.native_app
def test_delete_extension_package(several_extensions: NativeAppSession) -> None:
    """Deleting the last package moves focus to the previous extension."""

    session = several_extensions
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.wait_for_speech("Only approve extensions that you trust.")
    session.reader.drain()
    for _ in range(17):
        helpers.tab_and_swallow_presentation(session)
    _tab_to_extension_row(
        session,
        "Local weather: weather\nChecks your forecast",
        "off switch grayed",
        ["Info button", "Settings button grayed", "Delete button", "Approve button"],
    )
    _check_buttons(session, "Info button", "Delete button", "Approve button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    _check(session, ["Revoke"], "Revoke button")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    _check(session, ["Delete button"], "Delete button")
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    helpers.focus_window("Screen Reader", dialog=True)
    _check(
        session,
        [
            "alert Warning",
            (
                "Delete user extension? The following extension will be permanently deleted from "
                "your user extensions folder: Local weather. Do you want to continue?"
            ),
            "No button",
            "Alt+N",
        ],
        "No button Alt+N",
        prefix="orca application Warning alert",
    )
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.wait_for_speech("User Extensions List with 4 items")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _check(session, ["off switch"], "& y switch")
    _check_buttons(session, "Info button")
    _open_info(session, "Timer", 3)
    _close_info(session)
