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


@pytest.fixture(name="extensions")
def _extensions(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Iterator[NativeAppSession]:
    """Opens the User Extensions page with one unapproved extension."""

    source = getattr(request, "param", _EXTENSION)
    with orca_fixtures.text_view_with_dconf(tmp_path_factory, extension=source) as session:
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
    assert brailled[-1] == helpers.BrailleLine(cursor, full, text, "\x00" * len(full))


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
        tmp_path_factory, settings, extension=_EXTENSION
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
    _tab_to_button(session, 4, "Delete")
    _request_deletion(session)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_Y)
    session.reader.wait_for_speech("Screen Reader Preferences", consume=False)
    _check_empty_list(session, after_deletion=True)
