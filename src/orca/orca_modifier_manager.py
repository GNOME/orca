# Orca
#
# Copyright 2023 Igalia, S.L.
# Copyright 2023 GNOME Foundation Inc.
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

# pylint: disable=too-many-locals
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-instance-attributes

"""Manages the Orca modifier key."""

from __future__ import annotations

import os
import re
import subprocess
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gdk", "3.0")
from gi.repository import (
    Atspi,
    Gdk,  # pylint: disable=no-name-in-module
    GLib,
)

from . import ax_device_manager, debug, gsettings_registry, keymap
from .command_manager_settings import KeybindingsSettings

if TYPE_CHECKING:
    from .input_event import KeyboardEvent

DESKTOP_MODIFIER_KEYS: list[str] = ["Insert", "KP_Insert"]
LAPTOP_MODIFIER_KEYS: list[str] = ["Caps_Lock", "Shift_Lock"]


class OrcaModifierManager:
    """Manages the Orca modifier."""

    _SCHEMA = "keybindings"

    def __init__(self) -> None:
        self._modifier_keys_override: list[str] | None = None
        self._applied_modifier_keys: list[str] = []
        self._grabbed_modifiers: dict[str, int] = {}
        self._pressed_modifiers: set[int | str] = set()
        self._modifiers_are_set: bool = False

        # Related to hacks which will soon die.
        self._original_xmodmap: bytes = b""
        self._caps_lock_cleared: bool = False
        self._need_to_restore_orca_modifier: bool = False
        self._keymap_check_id: int = 0

        # Event handlers for input devices being plugged in/unplugged.
        display = Gdk.Display.get_default()  # pylint: disable=no-value-for-parameter
        if display is not None:
            device_manager = display.get_device_manager()
            device_manager.connect("device-added", self._on_device_changed)
            device_manager.connect("device-removed", self._on_device_changed)
        else:
            msg = "ORCA MODIFIER MANAGER: Cannot listen for input device changes."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        if display is not None and os.environ.get("XDG_SESSION_TYPE", "").lower() != "wayland":
            Gdk.Keymap.get_for_display(display).connect("keys-changed", self._on_keys_changed)

    def _on_device_changed(self, _device_manager: Gdk.DeviceManager, device: Gdk.Device) -> None:
        """Handles device-* signals."""

        source = device.get_source()
        tokens = ["ORCA MODIFIER MANAGER: Device changed", source]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if source == Gdk.InputSource.KEYBOARD and self._modifiers_are_set:
            self.refresh_orca_modifiers("Keyboard change detected.")

    def _on_keys_changed(self, _keymap: Gdk.Keymap) -> None:
        """Handles the keys-changed signal, which our own keymap updates also cause."""

        if not self._caps_lock_cleared or self._keymap_check_id:
            return

        msg = "ORCA MODIFIER MANAGER: Keymap changed. Scheduling check of the lock keys."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._keymap_check_id = GLib.idle_add(self._check_lock_keys_after_keymap_change)

    def _check_lock_keys_after_keymap_change(self) -> bool:
        """Disables the lock keys again if another client replaced the keymap."""

        self._keymap_check_id = 0
        display = os.environ.get("DISPLAY")
        if not self._caps_lock_cleared or not display:
            return False

        keymap = self._get_xkbcomp_keymap(display)
        orca_keymap = self._update_lock_key_actions(keymap, enable=True)
        if orca_keymap is None:
            msg = "ORCA MODIFIER MANAGER: Lock keys are still disabled"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "ORCA MODIFIER MANAGER: Keymap was replaced. Disabling the lock keys again."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._original_xmodmap = keymap
        self._apply_xkbcomp_keymap(display, orca_keymap)
        return False

    def is_orca_modifier(self, modifier: str) -> bool:
        """Returns True if modifier is one of the user's Orca modifier keys."""

        if modifier not in self.get_orca_modifier_keys():
            return False

        if modifier in ["Insert", "KP_Insert"]:
            return self.is_modifier_grabbed(modifier)

        return self._modifiers_are_set

    def get_pressed_state(self) -> bool:
        """Returns True if the Orca modifier has been pressed but not yet released."""

        return bool(self._pressed_modifiers)

    def update_pressed_state(self, keycode: int, key_name: str, *, pressed: bool) -> bool:
        """Tracks held Orca modifiers and returns whether this event is one of them."""

        # Without a hardware keycode, account for Num Lock renaming Keypad Insert.
        key = keycode or ("KP_Insert" if key_name == "KP_0" else key_name)
        if pressed:
            if self.is_orca_modifier(key_name):
                self._pressed_modifiers.add(key)
                return True

            # A new press as a regular key supersedes a missed modifier release.
            self._pressed_modifiers.discard(key)
            return False

        if key not in self._pressed_modifiers:
            return False

        self._pressed_modifiers.remove(key)
        return True

    def is_modifier_grabbed(self, modifier: str) -> bool:
        """Returns True if there is an existing grab for modifier."""

        return modifier in self._grabbed_modifiers

    def add_grabs_for_orca_modifiers(self) -> None:
        """Adds grabs for all of the user's Orca modifier keys."""

        for modifier in self.get_orca_modifier_keys():
            if modifier in ["Insert", "KP_Insert"]:
                self.add_modifier_grab(modifier)

    def remove_grabs_for_orca_modifiers(self) -> None:
        """Removes all grabs we hold for Orca modifier keys."""

        for modifier in list(self._grabbed_modifiers):
            self.remove_modifier_grab(modifier)

        msg = "ORCA MODIFIER MANAGER: Setting pressed state to False for grab removal"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._pressed_modifiers.clear()

    def add_modifier_grab(self, modifier: str) -> None:
        """Adds a grab for modifier."""

        if modifier in self._grabbed_modifiers or not self._modifiers_are_set:
            return

        keyval, keycode = keymap.get_keymap().get_keycodes(modifier)
        grab_id = ax_device_manager.get_manager().add_grab_for_modifier(modifier, keyval, keycode)
        if grab_id != 0:
            self._grabbed_modifiers[modifier] = grab_id

    def remove_modifier_grab(self, modifier: str) -> None:
        """Removes the grab for modifier."""

        grab_id = self._grabbed_modifiers.get(modifier)
        if grab_id is None:
            return

        ax_device_manager.get_manager().remove_grab_for_modifier(modifier, grab_id)
        del self._grabbed_modifiers[modifier]

    def toggle_modifier(self, keyboard_event: KeyboardEvent) -> None:
        """Toggles the modifier to enable double-clicking causing normal behavior."""

        if keyboard_event.keyval_name in ["Caps_Lock", "Shift_Lock"]:
            self._toggle_modifier_lock(keyboard_event)
            return

        self._toggle_modifier_grab(keyboard_event)

    def _toggle_modifier_grab(self, keyboard_event: KeyboardEvent) -> None:
        """Toggles the grab for a modifier to enable double-clicking causing normal behavior."""

        # Because we will synthesize another press and release, wait until the real release.
        if keyboard_event.is_pressed_key():
            return

        def toggle(hw_code: int) -> bool:
            Atspi.generate_keyboard_event(hw_code, "", Atspi.KeySynthType.PRESSRELEASE)
            return False

        def restore_grab(modifier: str) -> bool:
            self.add_modifier_grab(modifier)
            return False

        msg = "ORCA MODIFIER MANAGER: Removing grab pre-toggle"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self.remove_modifier_grab(keyboard_event.keyval_name)

        tokens = ["ORCA MODIFIER MANAGER: Scheduling toggle of", keyboard_event.keyval_name]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        GLib.timeout_add(1, toggle, keyboard_event.hw_code)

        msg = "ORCA MODIFIER MANAGER: Scheduling re-adding grab post-toggle"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        GLib.timeout_add(500, restore_grab, keyboard_event.keyval_name)

    def _toggle_modifier_lock(self, keyboard_event: KeyboardEvent) -> None:
        """Toggles the lock for a modifier to enable double-clicking causing normal behavior."""

        if not keyboard_event.is_pressed_key():
            return

        def toggle(modifiers: int, modifier: int) -> None:
            if modifiers & modifier:
                lock = Atspi.KeySynthType.UNLOCKMODIFIERS
                msg = "ORCA MODIFIER MANAGER: Unlocking CapsLock"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            else:
                lock = Atspi.KeySynthType.LOCKMODIFIERS
                msg = "ORCA MODIFIER MANAGER: Locking CapsLock"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            Atspi.generate_keyboard_event(modifier, "", lock)

        if keyboard_event.keyval_name == "Caps_Lock":
            modifier = 1 << Atspi.ModifierType.SHIFTLOCK
        elif keyboard_event.keyval_name == "Shift_Lock":
            modifier = 1 << Atspi.ModifierType.SHIFT
        else:
            return

        msg = "ORCA MODIFIER MANAGER: Scheduling lock change"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        GLib.timeout_add(1, toggle, keyboard_event.modifiers, modifier)

    def get_orca_modifier_keys(self) -> list[str]:
        """Returns the active Orca modifier keys via override or layered lookup."""

        if self._modifier_keys_override is not None:
            return self._modifier_keys_override
        return self._lookup_modifier_keys()

    def _lookup_modifier_keys(self) -> list[str]:
        """Returns modifier keys via two-part layered lookup: layout then per-layout keys."""

        registry = gsettings_registry.get_registry()
        layout = registry.layered_lookup(
            self._SCHEMA,
            KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
            "",
            genum="org.gnome.Orca.KeyboardLayout",
            default="desktop",
        )
        if layout == "desktop":
            return registry.layered_lookup(
                self._SCHEMA,
                KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS,
                "as",
                default=DESKTOP_MODIFIER_KEYS,
            )
        return registry.layered_lookup(
            self._SCHEMA,
            KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS,
            "as",
            default=LAPTOP_MODIFIER_KEYS,
        )

    def set_modifier_keys_override(self, keys: list[str] | None) -> None:
        """Sets or clears a temporary override for the modifier keys."""

        self._modifier_keys_override = keys

    def needs_modifier_refresh(self) -> bool:
        """Returns True if the modifiers are set and the keys differ from what was last applied."""

        if not self._modifiers_are_set:
            return False

        return self.get_orca_modifier_keys() != self._applied_modifier_keys

    def set_modifiers_for_layout(self) -> None:
        """Unsets and refreshes modifier keys for the current layout."""

        self.unset_orca_modifiers("Keyboard layout changing.")
        self.refresh_orca_modifiers("Keyboard layout changed.")

    def refresh_orca_modifiers(self, reason: str = "") -> None:
        """Refreshes the Orca modifier keys, including grabs and xmodmap."""

        tokens = ["ORCA MODIFIER MANAGER: Refreshing Orca modifiers"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        self.remove_grabs_for_orca_modifiers()
        self._applied_modifier_keys = list(self.get_orca_modifier_keys())
        # add_modifier_grab() only grabs while the modifiers are set.
        self._modifiers_are_set = True
        self.add_grabs_for_orca_modifiers()

        display = os.environ.get("DISPLAY")
        if not display:
            msg = "ORCA MODIFIER MANAGER: DISPLAY not set, skipping xkbcomp operations"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        self._restore_original_xkbcomp()
        self._original_xmodmap = self._get_xkbcomp_keymap(display)
        self._create_orca_xmodmap()

    @staticmethod
    def _get_xkbcomp_keymap(display: str) -> bytes:
        """Returns the current keymap of display in xkbcomp format."""

        with subprocess.Popen(  # noqa: S603 - xkbcomp is a system dependency, not untrusted input
            ["xkbcomp", display, "-"],  # noqa: S607 - full path would break across distros
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as p:
            keymap, _ = p.communicate()
        return keymap

    @staticmethod
    def _apply_xkbcomp_keymap(display: str, keymap: bytes) -> None:
        """Uploads keymap in xkbcomp format to display."""

        msg = "ORCA MODIFIER MANAGER: Updating xmodmap"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        with subprocess.Popen(  # noqa: S603 - xkbcomp is a system dependency, not untrusted input
            ["xkbcomp", "-w0", "-", display],  # noqa: S607 - full path would break across distros
            stdin=subprocess.PIPE,
            stdout=None,
            stderr=None,
        ) as p:
            p.communicate(keymap)

    def _create_orca_xmodmap(self) -> None:
        """Makes an Orca-specific Xmodmap so that the Orca modifier works."""

        msg = "ORCA MODIFIER MANAGER: Creating Orca xmodmap"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        orca_modifiers = self.get_orca_modifier_keys()
        if "Caps_Lock" in orca_modifiers or "Shift_Lock" in orca_modifiers:
            self.set_caps_lock_as_orca_modifier(True)
            self._caps_lock_cleared = True
        elif self._caps_lock_cleared:
            self.set_caps_lock_as_orca_modifier(False)
            self._caps_lock_cleared = False

    def unset_orca_modifiers(self, reason: str = "") -> None:
        """Turns the Orca modifiers back into their original purpose."""

        tokens = ["ORCA MODIFIER MANAGER: Unsetting Orca modifiers"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        self._modifiers_are_set = False
        self.remove_grabs_for_orca_modifiers()
        self._restore_original_xkbcomp()
        ax_device_manager.get_manager().unmap_all_modifiers()

    def _restore_original_xkbcomp(self) -> None:
        """Restores the original xkbcomp keymap if we changed it."""

        if not self._caps_lock_cleared or not self._original_xmodmap:
            msg = "ORCA MODIFIER MANAGER: No changed xmodmap to restore"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        display = os.environ.get("DISPLAY")
        if not display:
            msg = "ORCA MODIFIER MANAGER: DISPLAY not set, skipping xmodmap restoration"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        self._caps_lock_cleared = False
        self._apply_xkbcomp_keymap(display, self._original_xmodmap)

        msg = "ORCA MODIFIER MANAGER: Original xmodmap restored"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

    @staticmethod
    def _update_xkb_line(
        line: str,
        *,
        enable: bool,
        normal_pattern: re.Pattern[str],
        normal_line: str,
        disabled_pattern: re.Pattern[str],
        disabled_line: str,
    ) -> tuple[str, bool]:
        """Returns the possibly-updated line and whether it was modified."""

        if enable and normal_pattern.match(line):
            return disabled_line, True
        if not enable and disabled_pattern.match(line):
            return normal_line, True
        return line, False

    def set_caps_lock_as_orca_modifier(self, enable: bool) -> None:
        """Enable or disable use of the caps lock key as an Orca modifier key."""

        msg = "ORCA MODIFIER MANAGER: Setting caps lock as the Orca modifier"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        display = os.environ.get("DISPLAY")
        if not display:
            msg = "ORCA MODIFIER MANAGER: DISPLAY not set, cannot modify caps lock"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        if not self._original_xmodmap:
            msg = "ORCA MODIFIER MANAGER: No xmodmap available, cannot modify caps lock"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        keymap = self._update_lock_key_actions(self._original_xmodmap, enable=enable)
        if keymap is None:
            msg = "ORCA MODIFIER MANAGER: Not updating xmodmap"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        self._apply_xkbcomp_keymap(display, keymap)

    @staticmethod
    def _update_lock_key_actions(keymap: bytes, *, enable: bool) -> bytes | None:
        """Returns keymap with the lock actions disabled or restored, or None if unchanged."""

        interpret_caps_line_prog = re.compile(
            r"^\s*interpret\s+Caps[_+]Lock[_+]AnyOfOrNone\s*\(all\)\s*{\s*$",
            re.IGNORECASE,
        )
        normal_caps_line_prog = re.compile(
            r"^\s*action\s*=\s*LockMods\s*\(\s*modifiers\s*=\s*Lock\s*\)\s*;\s*$",
            re.IGNORECASE,
        )
        interpret_shift_line_prog = re.compile(
            r"^\s*interpret\s+Shift[_+]Lock[_+]AnyOf\s*\(\s*Shift\s*\+\s*Lock\s*\)\s*{\s*$",
            re.IGNORECASE,
        )
        normal_shift_line_prog = re.compile(
            r"^\s*action\s*=\s*LockMods\s*\(\s*modifiers\s*=\s*Shift\s*\)\s*;\s*$",
            re.IGNORECASE,
        )
        disabled_mod_line_prog = re.compile(
            r"^\s*action\s*=\s*NoAction\s*\(\s*\)\s*;\s*$",
            re.IGNORECASE,
        )
        normal_caps_line = "        action= LockMods(modifiers=Lock);"
        normal_shift_line = "        action= LockMods(modifiers=Shift);"
        disabled_mod_line = "        action= NoAction();"
        lines = keymap.decode("UTF-8").split("\n")
        found_caps_interpret_section = False
        found_shift_interpret_section = False
        modified = False
        for i, line in enumerate(lines):
            if not found_caps_interpret_section and not found_shift_interpret_section:
                if interpret_caps_line_prog.match(line):
                    found_caps_interpret_section = True
                elif interpret_shift_line_prog.match(line):
                    found_shift_interpret_section = True
            elif found_caps_interpret_section:
                lines[i], changed = OrcaModifierManager._update_xkb_line(
                    line,
                    enable=enable,
                    normal_pattern=normal_caps_line_prog,
                    normal_line=normal_caps_line,
                    disabled_pattern=disabled_mod_line_prog,
                    disabled_line=disabled_mod_line,
                )
                modified = modified or changed
                if line.find("}"):
                    found_caps_interpret_section = False
            elif found_shift_interpret_section:
                lines[i], changed = OrcaModifierManager._update_xkb_line(
                    line,
                    enable=enable,
                    normal_pattern=normal_shift_line_prog,
                    normal_line=normal_shift_line,
                    disabled_pattern=disabled_mod_line_prog,
                    disabled_line=disabled_mod_line,
                )
                modified = modified or changed
                if line.find("}"):
                    found_shift_interpret_section = False

        if not modified:
            return None

        return bytes("\n".join(lines), "UTF-8")


_manager: OrcaModifierManager = OrcaModifierManager()


def get_manager() -> OrcaModifierManager:
    """Returns the OrcaModifierManager singleton."""

    return _manager
