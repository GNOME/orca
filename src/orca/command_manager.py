# Orca
#
# Copyright 2025 Igalia, S.L.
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

# pylint: disable=too-many-lines
# pylint: disable=too-many-public-methods
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-statements
# pylint: disable=too-many-locals

"""Manager for script commands and keybindings."""

from __future__ import annotations

import contextlib
import time
import weakref
from typing import TYPE_CHECKING, Protocol

import gi

gi.require_version("Atk", "1.0")
from gi.repository import GLib  # pylint: disable=no-name-in-module

from . import (
    ax_device_manager,
    command_manager_command_definitions,
    dbus_service,
    debug,
    gsettings_registry,
    keybindings,
    messages,
    orca_modifier_manager,
)
from .command import BrailleCommand, Command, KeyboardCommand
from .command_manager_preferences_grid import KeybindingsPreferencesGrid
from .command_manager_settings import KeybindingsSettings, KeyboardLayout

if TYPE_CHECKING:
    from collections.abc import Callable

    from . import input_event
    from .scripts import default

    _BindingMaps = tuple[
        dict[tuple[str, int, int], keybindings.KeyBinding],
        dict[tuple[str, int, int], str],
    ]


class ModalInputHandler(Protocol):
    """Something that can claim keyboard events while active, e.g. learn mode."""

    def will_handle_event(
        self,
        script: default.Script,
        event: input_event.KeyboardEvent,
        command: KeyboardCommand | None,
    ) -> bool:
        """Returns True to claim the event; False lets it pass through."""

    def handle_event(
        self,
        script: default.Script,
        event: input_event.KeyboardEvent,
        command: KeyboardCommand | None,
    ) -> bool:
        """Handles a claimed event (runs deferred)."""


class ModalBrailleHandler(Protocol):
    """Something that can claim braille events while active, e.g. learn mode."""

    def will_handle_braille_event(
        self,
        script: default.Script,
        event: input_event.BrailleEvent,
        command: BrailleCommand,
    ) -> bool:
        """Returns True to claim the event; False lets it pass through."""

    def handle_braille_event(
        self,
        script: default.Script,
        event: input_event.BrailleEvent,
        command: BrailleCommand,
    ) -> bool:
        """Handles a claimed event."""


# pylint: disable-next=too-many-public-methods
@gsettings_registry.get_registry().gsettings_schema(
    "org.gnome.Orca.Keybindings",
    name="keybindings",
)
class CommandManager:  # pylint: disable=too-many-instance-attributes
    """Singleton manager for coordinating commands between scripts and UI."""

    _SCHEMA = "keybindings"

    def __init__(self) -> None:
        """Initializes the command manager."""

        self._keyboard_commands: dict[str, KeyboardCommand] = {}
        self._braille_commands: dict[str, BrailleCommand] = {}
        self._commands_by_activation_group: dict[str, tuple[KeyboardCommand, ...]] = {}
        self._commands_by_keyval: dict[int, list[KeyboardCommand]] = {}
        self._commands_by_keycode: dict[int, list[KeyboardCommand]] = {}
        self._is_desktop: bool = True
        self._initialized: bool = False
        self._group_enabled: dict[str, bool | None] = {}
        self._exclusive_groups: list[set[str]] = []
        self._numlock_on: bool = False
        self._orca_modifiers_used_for_grabs: list[str] = []
        self._modal_handler: ModalInputHandler | None = None
        self._modal_braille_handler: ModalBrailleHandler | None = None
        self._user_extensions: weakref.WeakSet[object] = weakref.WeakSet()
        self._user_extension_command_names: dict[str, str] = {}
        self._user_extension_binding_conflicts: dict[str, set[str]] = {}
        self._prior_suspended: set[str] = set()
        self._ignored_overrides: dict[str, keybindings.KeyBinding] = {}

        msg = "COMMAND MANAGER: Registering D-Bus commands."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        controller = dbus_service.get_remote_controller()
        controller.register_decorated_module("CommandManager", self)

    def is_desktop_layout(self) -> bool:
        """Returns True if the current keyboard layout is desktop."""

        return self._is_desktop

    @gsettings_registry.get_registry().gsetting(
        key=KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
        schema="keybindings",
        genum="org.gnome.Orca.KeyboardLayout",
        default="desktop",
        summary="Keyboard layout (desktop, laptop)",
        migration_key="keyboardLayout",
    )
    @dbus_service.getter
    def get_keyboard_layout_is_desktop(self) -> bool:
        """Returns True if the current keyboard layout is desktop."""

        return self._is_desktop

    def get_keyboard_layout_value(self) -> int:
        """Returns the keyboard layout as an integer value for saving."""

        if self._is_desktop:
            return KeyboardLayout.DESKTOP.value
        return KeyboardLayout.LAPTOP.value

    @dbus_service.setter
    def set_keyboard_layout_is_desktop(self, is_desktop: bool) -> bool:
        """Sets whether the keyboard layout is desktop (True) or laptop (False)."""

        tokens = ["COMMAND MANAGER: Setting keyboard layout is_desktop to", is_desktop, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        layout_changed = self._is_desktop != is_desktop
        if layout_changed:
            self._is_desktop = is_desktop

        has_device = ax_device_manager.get_manager().is_active()

        if has_device:
            old_maps = self._get_binding_maps(self._keyboard_commands)

        if layout_changed:
            self._apply_layout_to_commands()
        self.apply_user_overrides()

        if has_device:
            self._diff_and_update_grabs(self._keyboard_commands, "keyboard layout change", old_maps)
        else:
            msg = "COMMAND MANAGER: Device not ready, skipping grab updates."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        layout = "desktop" if is_desktop else "laptop"
        tokens = ["COMMAND MANAGER: Keyboard layout set to", layout, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return True

    def load_keyboard_layout(self, *, is_desktop: bool | None = None) -> None:
        """Loads the keyboard layout from dconf or sets it explicitly."""

        if is_desktop is None:
            layout = gsettings_registry.get_registry().layered_lookup(
                self._SCHEMA,
                KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
                "",
                genum="org.gnome.Orca.KeyboardLayout",
                default="desktop",
            )
            is_desktop = layout == "desktop"
        self.set_keyboard_layout_is_desktop(is_desktop)

    @gsettings_registry.get_registry().gsetting(
        key=KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS,
        schema="keybindings",
        gtype="as",
        default=["Insert", "KP_Insert"],
        summary="Keys used as the Orca modifier for the desktop layout",
    )
    @dbus_service.getter
    def get_desktop_modifier_keys(self) -> list[str]:
        """Returns the per-layout modifier keys for the desktop layout."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS,
            "as",
            default=["Insert", "KP_Insert"],
        )

    @dbus_service.setter
    def set_desktop_modifier_keys(self, keys: list[str]) -> bool:
        """Sets the per-layout modifier keys for the desktop layout."""

        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS,
            keys,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS,
        schema="keybindings",
        gtype="as",
        default=["Caps_Lock", "Shift_Lock"],
        summary="Keys used as the Orca modifier for the laptop layout",
    )
    @dbus_service.getter
    def get_laptop_modifier_keys(self) -> list[str]:
        """Returns the per-layout modifier keys for the laptop layout."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS,
            "as",
            default=["Caps_Lock", "Shift_Lock"],
        )

    @dbus_service.setter
    def set_laptop_modifier_keys(self, keys: list[str]) -> bool:
        """Sets the per-layout modifier keys for the laptop layout."""

        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS,
            keys,
        )
        return True

    def get_modifier_keys_for_layout(self, *, is_desktop: bool, app_name: str = "") -> list[str]:
        """Returns the per-layout modifier keys for the given layout."""

        if app_name:
            key = (
                KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS
                if is_desktop
                else KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS
            )
            if (
                keys := gsettings_registry.get_registry().layered_lookup(
                    self._SCHEMA,
                    key,
                    "as",
                    app_name=app_name,
                )
            ) is not None:
                assert isinstance(keys, list)
                return keys
        if is_desktop:
            return self.get_desktop_modifier_keys()
        return self.get_laptop_modifier_keys()

    def check_keyboard_settings(self) -> None:
        """Checks if keyboard layout or modifier keys changed and updates if needed."""

        self.load_keyboard_layout()

        mod_mgr = orca_modifier_manager.get_manager()
        if not mod_mgr.needs_modifier_refresh():
            return

        tokens = ["COMMAND MANAGER: Modifier keys changing to", mod_mgr.get_orca_modifier_keys()]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        mod_mgr.refresh_orca_modifiers("Keyboard settings changed.")

    @dbus_service.command
    def toggle_keyboard_layout(
        self,
        script: default.Script | None = None,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Toggles between desktop and laptop keyboard layout."""

        tokens = [
            "COMMAND MANAGER: toggle_keyboard_layout. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        new_is_desktop = not self._is_desktop
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
            "desktop" if new_is_desktop else "laptop",
        )
        orca_modifier_manager.get_manager().set_modifiers_for_layout()
        self.set_keyboard_layout_is_desktop(new_is_desktop)

        if script is not None and notify_user:
            message = (
                messages.KEYBOARD_LAYOUT_DESKTOP
                if new_is_desktop
                else messages.KEYBOARD_LAYOUT_LAPTOP
            )
            dbus_service.get_remote_controller().present_message_internal(message)

        return True

    def set_modal_handler(self, handler: ModalInputHandler) -> bool:
        """Sets the modal handler. Returns True if the request was accepted."""

        if not self._can_replace_modal_handler(handler):
            msg = "COMMAND MANAGER: Refusing to replace active modal handler."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        self._modal_handler = handler
        msg = "COMMAND MANAGER: Modal handler is now set."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    def clear_modal_handler(self, handler: ModalInputHandler) -> bool:
        """Clears the modal handler if handler owns it."""

        if self._modal_handler is not handler:
            msg = "COMMAND MANAGER: Refusing to clear modal handler owned by another handler."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        self._modal_handler = None
        msg = "COMMAND MANAGER: Modal handler is now cleared."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        if self._is_desktop:
            self._update_numlock_grabs()
        return True

    def set_modal_braille_handler(self, handler: ModalBrailleHandler) -> bool:
        """Sets the modal braille handler. Returns True if the request was accepted."""

        if self._modal_braille_handler not in (None, handler):
            msg = "COMMAND MANAGER: Refusing to replace active modal braille handler."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        self._modal_braille_handler = handler
        msg = "COMMAND MANAGER: Modal braille handler is now set."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    def clear_modal_braille_handler(self, handler: ModalBrailleHandler) -> bool:
        """Clears the modal braille handler if handler owns it."""

        if self._modal_braille_handler is not handler:
            msg = (
                "COMMAND MANAGER: Refusing to clear modal braille handler owned by another handler."
            )
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        self._modal_braille_handler = None
        msg = "COMMAND MANAGER: Modal braille handler is now cleared."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    def _can_replace_modal_handler(self, handler: ModalInputHandler) -> bool:
        """Returns True if the requested modal handler change is allowed."""

        if self._modal_handler is None:
            return True

        if self._modal_handler is handler:
            return True

        active_handler_is_user_extension = self._is_user_extension_handler(self._modal_handler)
        new_handler_is_user_extension = self._is_user_extension_handler(handler)
        return active_handler_is_user_extension and not new_handler_is_user_extension

    def register_user_extension(self, extension: object) -> None:
        """Records extension as a user-provided extension."""

        self._user_extensions.add(extension)

    def _is_user_extension_handler(self, handler: ModalInputHandler) -> bool:
        """Returns True if handler belongs to a user extension."""

        return handler in self._user_extensions

    def can_modal_handler_handle_event(
        self,
        handler: ModalInputHandler,
        command: KeyboardCommand | None,
    ) -> bool:
        """Returns True if handler can be consulted for command."""

        return command is not None or not self._is_user_extension_handler(handler)

    def get_modal_handler(self) -> ModalInputHandler | None:
        """Returns the active modal key handler, if any."""

        return self._modal_handler

    def get_modal_braille_handler(self) -> ModalBrailleHandler | None:
        """Returns the active modal braille handler, if any."""

        return self._modal_braille_handler

    def handle_numlock_toggled(self, numlock_on: bool) -> None:
        """Handles NumLock state changes by updating grabs for keypad commands."""

        self._numlock_on = numlock_on

        if not self._is_desktop:
            return

        tokens = ["COMMAND MANAGER: NumLock toggled to", "on" if numlock_on else "off", "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if self._modal_handler is not None:
            msg = "COMMAND MANAGER: Skipping grab updates while a modal handler is active."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        self._update_numlock_grabs()

    def _update_numlock_grabs(self) -> None:
        """Updates KP_* grabs based on current NumLock state."""

        tokens = ["COMMAND MANAGER: Updating NumLock grabs. NumLock is on:", self._numlock_on, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        orca_modifiers = orca_modifier_manager.get_manager().get_orca_modifier_keys()

        def update_grabs() -> bool:
            for cmd in self._keyboard_commands.values():
                if not cmd.is_active():
                    continue
                kb = cmd.get_keybinding()
                if kb is None or not kb.keysymstring.startswith("KP_"):
                    continue

                if self._numlock_on and kb.has_grabs():
                    kb.remove_grabs()
                elif not self._numlock_on and not kb.has_grabs():
                    kb.add_grabs(orca_modifiers)
            return False

        GLib.idle_add(update_grabs)

    def set_up_commands(self) -> None:
        """Sets up commands owned by CommandManager."""

        if self._initialized:
            return
        self._initialized = True

        for command in command_manager_command_definitions.get_commands(self):
            self.add_command(command)

        msg = "COMMAND MANAGER: Commands set up."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

    def _apply_layout_to_commands(self) -> None:
        """Updates all keyboard commands' active keybindings based on current layout."""

        restored_names: list[str] = []
        for cmd in self._keyboard_commands.values():
            old_kb = cmd.get_keybinding()
            default_kb = cmd.get_default_keybinding(self._is_desktop)
            if old_kb is not default_kb:
                self._remove_from_key_index(cmd)
                cmd.set_keybinding(default_kb)
                self._resolve_user_extension_keybinding(cmd)
                if cmd.get_keybinding() is not None:
                    self._add_to_key_index(cmd)
                if old_kb is None and default_kb is not None:
                    restored_names.append(cmd.get_name())
        if restored_names:
            tokens = [
                "COMMAND MANAGER: Restored",
                len(restored_names),
                "commands to default bindings:",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            for name in restored_names:
                tokens = ["    ", name]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _add_to_key_index(self, cmd: KeyboardCommand) -> None:
        """Adds a command to the key indexes for fast lookup."""

        kb = cmd.get_keybinding()
        if kb is None:
            return

        keycode = kb.keycode
        if not keycode:
            kb.resolve_keycodes()
            keycode = kb.keycode
        keyval = kb.keyval
        if keyval not in self._commands_by_keyval:
            self._commands_by_keyval[keyval] = []
        self._commands_by_keyval[keyval].append(cmd)

        if keycode not in self._commands_by_keycode:
            self._commands_by_keycode[keycode] = []
        self._commands_by_keycode[keycode].append(cmd)

    def _remove_from_key_index(self, cmd: KeyboardCommand) -> None:
        """Removes a command from the key indexes."""

        kb = cmd.get_keybinding()
        if kb is None:
            return

        keyval, keycode = kb.keyval, kb.keycode
        if keyval in self._commands_by_keyval:
            with contextlib.suppress(ValueError):
                self._commands_by_keyval[keyval].remove(cmd)

        if keycode in self._commands_by_keycode:
            with contextlib.suppress(ValueError):
                self._commands_by_keycode[keycode].remove(cmd)

    def _is_user_extension_command(self, cmd: KeyboardCommand) -> bool:
        """Returns True if cmd belongs to a user extension."""

        return cmd.get_name() in self._user_extension_command_names

    def _find_keybinding_conflict(self, cmd: KeyboardCommand) -> KeyboardCommand | None:
        """Returns a command using the same keybinding as cmd, or None."""

        key = self._binding_key(cmd.get_keybinding())
        if key is None:
            return None

        for existing in self._keyboard_commands.values():
            if existing is cmd or existing.get_name() == cmd.get_name():
                continue
            if self._binding_key(existing.get_keybinding()) == key:
                return existing
        return None

    def _clear_user_extension_keybinding(
        self,
        cmd: KeyboardCommand,
        conflicting_command: KeyboardCommand,
    ) -> None:
        """Clears cmd's keybinding because it conflicts with another command."""

        binding = cmd.get_keybinding()
        assert binding is not None
        binding_name = binding.as_string()
        command_name = cmd.get_name()
        extension_name = self._user_extension_command_names.get(command_name, "unknown")
        conflicting_command_name = conflicting_command.get_name()
        tokens = [
            "COMMAND MANAGER: Refusing keybinding",
            binding_name,
            "for user extension",
            extension_name,
            "command",
            command_name,
            "; already used by",
            conflicting_command_name,
            ".",
        ]
        debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
        self._remove_from_key_index(cmd)
        cmd.set_keybinding(None)
        self._user_extension_binding_conflicts.setdefault(extension_name, set()).add(command_name)

    def _clear_user_extension_keybinding_conflict(self, command_name: str) -> None:
        """Clears any stored keybinding conflict for command_name."""

        extension_name = self._user_extension_command_names.get(command_name)
        if extension_name is None:
            return

        conflicts = self._user_extension_binding_conflicts.get(extension_name)
        if conflicts is None:
            return

        conflicts.discard(command_name)
        if not conflicts:
            self._user_extension_binding_conflicts.pop(extension_name, None)

    def _resolve_user_extension_keybinding(self, cmd: KeyboardCommand) -> None:
        """Clears cmd's keybinding if it conflicts with another command."""

        if not self._is_user_extension_command(cmd):
            return

        conflicting_command = self._find_keybinding_conflict(cmd)
        if conflicting_command is None:
            self._clear_user_extension_keybinding_conflict(cmd.get_name())
            return

        self._clear_user_extension_keybinding(cmd, conflicting_command)

    def _unbind_conflicting_user_extension_commands(self, cmd: KeyboardCommand) -> None:
        """Ensures user extension commands lose any keybinding conflicts."""

        if not self._user_extension_command_names:
            return

        if self._is_user_extension_command(cmd):
            self._resolve_user_extension_keybinding(cmd)
            return

        key = self._binding_key(cmd.get_keybinding())
        if key is None:
            return

        for existing in tuple(self._keyboard_commands.values()):
            if not self._is_user_extension_command(existing):
                continue
            if self._binding_key(existing.get_keybinding()) == key:
                self._clear_user_extension_keybinding(existing, cmd)

    def add_command(self, command: Command) -> None:
        """Adds a command to the registry and sets its active keybinding."""

        if isinstance(command, KeyboardCommand):
            name = command.get_name()
            old_cmd = self._keyboard_commands.get(name)
            if old_cmd is not None:
                tokens = ["COMMAND MANAGER: Unexpected re-registration of", command]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
                self._remove_from_key_index(old_cmd)
                self._commands_by_activation_group.pop(old_cmd.get_activation_group(), None)

            self._keyboard_commands[name] = command
            self._commands_by_activation_group.pop(command.get_activation_group(), None)
            command.set_keybinding(command.get_default_keybinding(self._is_desktop))
            self._unbind_conflicting_user_extension_commands(command)
            self._add_to_key_index(command)

        elif isinstance(command, BrailleCommand):
            self._braille_commands[command.get_name()] = command

    def add_user_extension_command(
        self,
        extension_name: str,
        command: Command,
    ) -> None:
        """Adds a user extension command, clearing any conflicting keybinding."""

        if isinstance(command, KeyboardCommand):
            self._user_extension_command_names[command.get_name()] = extension_name
            self.add_command(command)
            return

        self.add_command(command)

    def remove_command(self, command_name: str) -> None:
        """Removes a command from the registry and key indexes."""

        command = self._keyboard_commands.pop(command_name, None)
        if command is not None:
            self._commands_by_activation_group.pop(command.get_activation_group(), None)
            self._remove_from_key_index(command)
            self._clear_user_extension_keybinding_conflict(command_name)
            self._user_extension_command_names.pop(command_name, None)
            return

        self._braille_commands.pop(command_name, None)

    def remove_commands(self, command_names: list[str], reason: str = "") -> None:
        """Removes commands from the registry and updates grabs."""

        if not command_names:
            return

        old_maps = self._get_binding_maps(self._keyboard_commands)

        for command_name in command_names:
            self.remove_command(command_name)

        self._diff_and_update_grabs(self._keyboard_commands, reason, old_maps)

    def get_command(self, command_name: str) -> Command | None:
        """Returns the command with the specified name, or None."""

        if command_name in self._keyboard_commands:
            return self._keyboard_commands[command_name]
        return self._braille_commands.get(command_name)

    def get_keyboard_command(self, command_name: str) -> KeyboardCommand | None:
        """Returns the keyboard command with the specified name, or None."""

        return self._keyboard_commands.get(command_name)

    def get_all_keyboard_commands(self) -> tuple[KeyboardCommand, ...]:
        """Returns all registered keyboard commands."""

        return tuple(self._keyboard_commands.values())

    def get_user_visible_keyboard_commands(self) -> tuple[KeyboardCommand, ...]:
        """Returns the keyboard commands exposed to users."""

        return tuple(cmd for cmd in self._keyboard_commands.values() if cmd.is_user_visible())

    def get_all_braille_commands(self) -> tuple[BrailleCommand, ...]:
        """Returns all registered braille commands."""

        return tuple(self._braille_commands.values())

    def has_user_extension_keybinding_conflicts(self, extension_name: str) -> bool:
        """Returns True if the specified user extension has keybinding conflicts."""

        return bool(self._user_extension_binding_conflicts.get(extension_name))

    def _get_keyboard_commands_by_activation_group(
        self,
        activation_group: str,
    ) -> tuple[KeyboardCommand, ...]:
        """Returns all keyboard commands in the specified activation group."""

        if activation_group not in self._commands_by_activation_group:
            self._commands_by_activation_group[activation_group] = tuple(
                cmd
                for cmd in self._keyboard_commands.values()
                if cmd.get_activation_group() == activation_group
            )
        return self._commands_by_activation_group[activation_group]

    # pylint: disable-next=too-many-locals
    def apply_user_overrides(self) -> None:
        """Applies user-customized keybindings from settings to Commands."""

        # First, reset all keybindings to their layout defaults.
        # This ensures that app-specific unbindings from a previous app
        # don't persist when switching to a different app.
        self._apply_layout_to_commands()
        self._ignored_overrides.clear()

        keybindings_dict = self.get_keybinding_overrides()
        if keybindings_dict:
            tokens = ["COMMAND MANAGER: Applying", len(keybindings_dict), "user overrides"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        else:
            msg = "COMMAND MANAGER: No user overrides to apply"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        for command_name, binding_tuples in keybindings_dict.items():
            cmd = self.get_keyboard_command(command_name)
            if cmd is None:
                tokens = ["COMMAND MANAGER: Override for unknown command '", command_name, "'"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                continue

            if not cmd.is_user_visible():
                continue

            old_kb = cmd.get_keybinding()

            # Empty list means the user explicitly unbound this command
            if binding_tuples == []:
                if old_kb is not None:
                    tokens = ["COMMAND MANAGER: Unbinding", command_name, "(user override)"]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    self._remove_from_key_index(cmd)
                    cmd.set_keybinding(None)
                continue

            # Apply the customized binding
            for binding_tuple in binding_tuples:
                keysym, _mask, mods, clicks = binding_tuple
                if not keysym:
                    if old_kb is not None:
                        tokens = ["COMMAND MANAGER: Unbinding", command_name, "(empty keysym)"]
                        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                        self._remove_from_key_index(cmd)
                        cmd.set_keybinding(None)
                else:
                    kb = keybindings.KeyBinding(keysym, int(mods), click_count=int(clicks))
                    if not self.is_binding_allowed(cmd, int(mods)):
                        tokens = [
                            "COMMAND MANAGER: Ignoring override for '",
                            command_name,
                            "':",
                            kb,
                            "is not allowed for this command. Unbinding.",
                        ]
                        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                        self._ignored_overrides[command_name] = kb
                        # The default binding may have been given to another command.
                        if old_kb is not None:
                            self._remove_from_key_index(cmd)
                            cmd.set_keybinding(None)
                        continue

                    # Check if the binding actually changed
                    old_key = self._binding_key(old_kb) if old_kb else None
                    new_key = (keysym, int(mods), int(clicks))
                    if old_key == new_key:
                        # Binding unchanged, skip to preserve grabs
                        continue

                    tokens = [
                        "COMMAND MANAGER: Applying override for '",
                        command_name,
                        "':",
                        old_key,
                        "->",
                        new_key,
                    ]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

                    self._remove_from_key_index(cmd)
                    cmd.set_keybinding(kb)
                    self._resolve_user_extension_keybinding(cmd)
                    if cmd.get_keybinding() is not None:
                        self._add_to_key_index(cmd)

    @staticmethod
    def is_binding_allowed(command: KeyboardCommand, modifiers: int) -> bool:
        """Returns True if command can be bound to a key with these modifiers."""

        return command.allows_orca_modifier() or not modifiers & keybindings.ORCA_MODIFIER_MASK

    def get_ignored_override(self, command_name: str) -> keybindings.KeyBinding | None:
        """Returns the user's binding for command_name if it was not allowed, or None."""

        return self._ignored_overrides.get(command_name)

    def get_command_for_event(
        self,
        event: input_event.KeyboardEvent,
        *,
        active_only: bool = True,
    ) -> KeyboardCommand | None:
        """Returns the keyboard command matching the keyboard event, or None."""

        click_count = event.get_click_count()
        # Check both keyval and keycode indexes since Shift changes the keyval
        # (e.g., 'h' vs 'H') but not the keycode.
        candidates = set(self._commands_by_keyval.get(event.id, []))
        candidates.update(self._commands_by_keycode.get(event.hw_code, []))
        for cmd in candidates:
            if active_only and not cmd.is_active():
                continue
            kb = cmd.get_keybinding()
            if kb is None:
                continue
            if not kb.matches(event.id, event.hw_code, event.modifiers):
                continue
            if event.is_keypad_key_with_numlock_on() and kb.keysymstring.startswith("KP_"):
                continue
            if kb.click_count == click_count:
                return cmd
        return None

    def get_command_for_braille_event(self, braille_key: int) -> BrailleCommand | None:
        """Returns the braille command matching the braille key code, or None."""

        for cmd in self._braille_commands.values():
            if braille_key in cmd.get_braille_bindings():
                return cmd
        return None

    def has_multi_click_bindings(self, keyval: int, keycode: int, modifiers: int) -> bool:
        """Returns True if there are any bindings for this key with click_count > 1."""

        # Check both keyval and keycode indexes since Shift changes the keyval.
        candidates = set(self._commands_by_keyval.get(keyval, []))
        candidates.update(self._commands_by_keycode.get(keycode, []))
        for cmd in candidates:
            kb = cmd.get_keybinding()
            if kb is None:
                continue
            if kb.matches(keyval, keycode, modifiers) and kb.click_count > 1:
                return True
        return False

    def add_exclusive_groups(self, *group_labels: str) -> None:
        """Registers a set of groups as mutually exclusive."""

        # Groups that are mutually exclusive can share key bindings because
        # only one group in the set is active at a time. The key binding
        # preferences UI will not flag shared bindings as conflicts.
        self._exclusive_groups.append(set(group_labels))

    def are_groups_exclusive(self, group_a: str, group_b: str) -> bool:
        """Returns True if the two groups are mutually exclusive."""

        if group_a == group_b:
            return False
        return any(
            group_a in group_set and group_b in group_set for group_set in self._exclusive_groups
        )

    def is_group_enabled(self, activation_group: str) -> bool:
        """Returns the enabled state of the specified activation group."""

        stored = self._group_enabled.get(activation_group)
        if stored is not None:
            return stored
        for cmd in self._get_keyboard_commands_by_activation_group(activation_group):
            if not cmd.is_group_toggle():
                return cmd.is_enabled()
        return False

    def set_group_enabled(self, activation_group: str, *, enabled: bool) -> None:
        """Sets the enabled state for all commands in an activation group."""

        self._group_enabled[activation_group] = enabled

        orca_modifiers = None
        added_count = 0
        removed_count = 0

        for cmd in self._get_keyboard_commands_by_activation_group(activation_group):
            # Group toggle commands are skipped since they must remain active to re-enable
            # the group.
            if cmd.is_group_toggle() or cmd.is_enabled() == enabled:
                continue

            was_active = cmd.is_active()
            cmd.set_enabled(enabled)
            is_active = cmd.is_active()

            kb = cmd.get_keybinding()
            if kb is None:
                continue

            if was_active and not is_active and kb.has_grabs():
                kb.remove_grabs()
                removed_count += 1
            elif not was_active and is_active and not kb.has_grabs():
                if orca_modifiers is None:
                    orca_modifiers = orca_modifier_manager.get_manager().get_orca_modifier_keys()
                kb.add_grabs(orca_modifiers)
                added_count += 1

        if removed_count or added_count:
            tokens = [
                "COMMAND MANAGER: set_group_enabled(",
                activation_group,
                ",",
                enabled,
                "): removed",
                removed_count,
                ", added",
                added_count,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def set_group_suspended(self, activation_group: str, *, suspended: bool) -> None:
        """Sets the suspended state for all commands in an activation group."""

        orca_modifiers = None
        added_count = 0
        removed_count = 0

        for cmd in self._get_keyboard_commands_by_activation_group(activation_group):
            if cmd.is_group_toggle() or cmd.is_suspended() == suspended:
                continue

            was_active = cmd.is_active()
            cmd.set_suspended(suspended)
            is_active = cmd.is_active()

            kb = cmd.get_keybinding()
            if kb is None:
                continue

            if was_active and not is_active and kb.has_grabs():
                kb.remove_grabs()
                removed_count += 1
            elif not was_active and is_active and not kb.has_grabs():
                if orca_modifiers is None:
                    orca_modifiers = orca_modifier_manager.get_manager().get_orca_modifier_keys()
                kb.add_grabs(orca_modifiers)
                added_count += 1

        if removed_count or added_count:
            tokens = [
                "COMMAND MANAGER: set_group_suspended(",
                activation_group,
                ",",
                suspended,
                "): removed",
                removed_count,
                ", added",
                added_count,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def set_all_suspended(
        self, *, suspended: bool, exceptions: frozenset[str] | None = None
    ) -> None:
        """Sets the suspended state for all commands, optionally excluding exceptions."""

        if suspended:
            self._prior_suspended = {
                cmd.get_name() for cmd in self._keyboard_commands.values() if cmd.is_suspended()
            }

        orca_modifiers = None
        added_count = 0
        removed_count = 0

        for cmd in self._keyboard_commands.values():
            if exceptions and cmd.get_name() in exceptions:
                continue

            target_suspended = suspended or cmd.get_name() in self._prior_suspended
            was_active = cmd.is_active()
            cmd.set_suspended(target_suspended)
            is_active = cmd.is_active()

            kb = cmd.get_keybinding()
            if kb is None:
                continue

            if was_active and not is_active and kb.has_grabs():
                kb.remove_grabs()
                removed_count += 1
            elif not was_active and is_active and not kb.has_grabs():
                if orca_modifiers is None:
                    orca_modifiers = orca_modifier_manager.get_manager().get_orca_modifier_keys()
                kb.add_grabs(orca_modifiers)
                added_count += 1

        if not suspended:
            self._prior_suspended = set()

        if removed_count or added_count:
            tokens = [
                "COMMAND MANAGER: set_all_suspended(",
                suspended,
                "): removed",
                removed_count,
                ", added",
                added_count,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    @staticmethod
    def _binding_key(kb: keybindings.KeyBinding | None) -> tuple[str, int, int] | None:
        """Returns a hashable key for a keybinding, or None if no binding."""

        if kb is None or not kb.keysymstring:
            return None
        return (kb.keysymstring, kb.modifiers, kb.click_count)

    def _format_binding_key(self, key: tuple[str, int, int]) -> str:
        """Formats a binding key tuple as a readable string."""
        keysym, mods, clicks = key
        mod_str = keybindings.get_modifier_names(mods) if mods else ""
        click_str = f" x{clicks}" if clicks > 1 else ""
        return f"{mod_str}{keysym}{click_str}"

    # pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-branches,too-many-locals
    def _diff_bindings(
        self,
        old_bindings: dict[tuple[str, int, int], keybindings.KeyBinding],
        new_bindings: dict[tuple[str, int, int], keybindings.KeyBinding],
        old_key_to_cmd: dict[tuple[str, int, int], str],
        new_key_to_cmd: dict[tuple[str, int, int], str],
        *,
        reason: str = "",
    ) -> None:
        """Updates grabs based on diff between old and new binding maps."""

        orca_modifiers = orca_modifier_manager.get_manager().get_orca_modifier_keys()
        if orca_modifiers != self._orca_modifiers_used_for_grabs:
            # A grab only works with the Orca modifier keys it was made with.
            for old_kb in old_bindings.values():
                if old_kb.modifiers & keybindings.ORCA_MODIFIER_MASK:
                    old_kb.remove_grabs()
            self._orca_modifiers_used_for_grabs = list(orca_modifiers)

        removed: list[tuple[str, int, int]] = []
        added: list[tuple[str, int, int]] = []
        transferred: list[tuple[str, int, int]] = []
        start_time = time.monotonic()

        for key, old_kb in old_bindings.items():
            if key in new_bindings:
                new_kb = new_bindings[key]
                if old_kb is not new_kb and old_kb.has_grabs():
                    new_kb.set_grab_ids(old_kb.get_grab_ids())
                    old_kb.set_grab_ids([])
                    transferred.append(key)
            elif old_kb.has_grabs():
                old_kb.remove_grabs()
                removed.append(key)

        transferred_keys = set(transferred)
        for key, new_kb in new_bindings.items():
            if key not in transferred_keys and not new_kb.has_grabs():
                if self._is_desktop and self._numlock_on and key[0].startswith("KP_"):
                    continue
                new_kb.add_grabs(orca_modifiers)
                if new_kb.has_grabs():
                    added.append(key)

        tokens = [
            "\nvvvvv",
            "COMMAND MANAGER: Grab diff:",
            reason,
            "(old:",
            len(old_bindings),
            ", new:",
            len(new_bindings),
            ")",
            "vvvvv",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=False)

        if not removed and not added and not transferred:
            debug.print_message(debug.LEVEL_INFO, "  No grab changes", timestamp=True)
        else:
            if removed:
                debug.print_tokens(
                    debug.LEVEL_INFO, ["  Removed (", len(removed), "):"], timestamp=True
                )
                for key in removed:
                    binding_str = self._format_binding_key(key)
                    cmd_name = old_key_to_cmd.get(key, "unknown")
                    tokens = [
                        "    ",
                        binding_str,
                        ":",
                        cmd_name,
                    ]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            if added:
                debug.print_tokens(
                    debug.LEVEL_INFO, ["  Added (", len(added), "):"], timestamp=True
                )
                for key in added:
                    binding_str = self._format_binding_key(key)
                    cmd_name = new_key_to_cmd.get(key, "unknown")
                    tokens = ["    ", binding_str, ":", cmd_name]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            if transferred:
                debug.print_tokens(
                    debug.LEVEL_INFO, ["  Transferred (", len(transferred), "):"], timestamp=True
                )
                for key in transferred:
                    binding_str = self._format_binding_key(key)
                    cmd_name = new_key_to_cmd.get(key, "unknown")
                    tokens = ["    ", binding_str, ":", cmd_name]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        tokens = [
            "^^^^^ COMMAND MANAGER: Diff completed in",
            round(time.monotonic() - start_time, 4),
            "s. Removed",
            len(removed),
            ", added",
            len(added),
            ", transferred",
            len(transferred),
            "^^^^^\n",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=False)

    def _get_binding_maps(self, commands: dict[str, KeyboardCommand]) -> _BindingMaps:
        """Returns active bindings and all command names by binding key."""

        bindings: dict[tuple[str, int, int], keybindings.KeyBinding] = {}
        key_to_cmd: dict[tuple[str, int, int], str] = {}
        for cmd in commands.values():
            kb = cmd.get_keybinding()
            key = self._binding_key(kb)
            if key is None or kb is None:
                continue
            key_to_cmd[key] = cmd.get_name()
            if cmd.is_active():
                bindings[key] = kb
        return bindings, key_to_cmd

    def _diff_and_update_grabs(
        self,
        new_commands: dict[str, KeyboardCommand],
        reason: str = "",
        old_maps: _BindingMaps | None = None,
    ) -> None:
        """Updates grabs for the bindings that changed."""

        if old_maps is None:
            old_maps = self._get_binding_maps(self._keyboard_commands)
        old_bindings, old_key_to_cmd = old_maps
        new_bindings, new_key_to_cmd = self._get_binding_maps(new_commands)
        self._diff_bindings(
            old_bindings, new_bindings, old_key_to_cmd, new_key_to_cmd, reason=reason
        )

    def set_active_commands(self, commands: dict[str, KeyboardCommand], reason: str = "") -> None:
        """Sets the active commands."""

        tokens = ["COMMAND MANAGER: Setting active commands"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        old_maps = self._get_binding_maps(self._keyboard_commands)

        self._keyboard_commands = commands
        self._commands_by_activation_group.clear()
        self._commands_by_keyval.clear()
        self._commands_by_keycode.clear()
        for cmd in commands.values():
            self._add_to_key_index(cmd)

        self._diff_and_update_grabs(commands, reason, old_maps)

    def activate_commands(self, reason: str = "") -> None:
        """Applies user overrides and updates grabs for the active script."""

        tokens = ["COMMAND MANAGER: Activating commands"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        old_maps = self._get_binding_maps(self._keyboard_commands)
        self.apply_user_overrides()
        self._diff_and_update_grabs(self._keyboard_commands, reason, old_maps)

    def get_keyboard_commands(self) -> dict[str, KeyboardCommand]:
        """Returns the current keyboard commands dict."""

        return self._keyboard_commands

    @gsettings_registry.get_registry().gsetting(
        key=KeybindingsSettings.KEY_ENTRIES,
        schema="keybindings",
        gtype="a{saas}",
        default={},
        summary="User keybinding overrides",
    )
    def get_keybinding_overrides(self) -> dict[str, list[list[str]]]:
        """Returns the user's keybinding overrides."""

        return gsettings_registry.get_registry().layered_lookup(
            "keybindings",
            KeybindingsSettings.KEY_ENTRIES,
            "a{saas}",
            default={},
        )

    def _keybinding_in_use(self, keysym: str, modifiers: int, click_count: int = 1) -> bool:
        """Returns True if an active command is already bound to keysym+modifiers."""

        for cmd in self._keyboard_commands.values():
            binding = cmd.get_keybinding()
            if (
                binding is not None
                and binding.keysymstring == keysym
                and binding.modifiers == modifiers
                and binding.click_count == click_count
            ):
                return True
        return False

    @dbus_service.testing_command
    def get_available_keybindings_for_testing(
        self,
        token: str = "",  # pylint: disable=unused-argument
        count: int = 1,
        *,
        script: default.Script | None = None,  # pylint: disable=unused-argument
        event: input_event.InputEvent | None = None,  # pylint: disable=unused-argument
    ) -> list[tuple[str, int]]:
        """Returns up to count currently-unbound Orca-modified keybindings (test-only)."""

        # Gated by a launch secret; never call from production code. Each result is
        # (keysym, modifiers) for a combo no active command uses, so a test can bind to it
        # without colliding with a real shortcut even as default bindings change.
        modifiers = keybindings.ORCA_MODIFIER_MASK
        candidates = [chr(c) for c in range(ord("a"), ord("z") + 1)]
        candidates += [str(digit) for digit in range(10)]
        available: list[tuple[str, int]] = []
        for keysym in candidates:
            if len(available) >= count:
                break
            if not self._keybinding_in_use(keysym, modifiers):
                available.append((keysym, modifiers))
        return available

    @dbus_service.testing_command
    def bind_command_for_testing(
        self,
        token: str = "",  # pylint: disable=unused-argument
        command_name: str = "",
        keysym: str = "",
        *,
        modifiers: int = 0,
        script: default.Script | None = None,  # pylint: disable=unused-argument
        event: input_event.InputEvent | None = None,  # pylint: disable=unused-argument
    ) -> bool:
        """Writes a keybinding override for command_name (test-only)."""

        # Gated by a launch secret; never call from production code. Does not refresh grabs;
        # call refresh_keybindings_for_testing afterwards so the change takes effect.
        kb = keybindings.KeyBinding(keysym, modifiers)
        binding_data = [
            kb.keysymstring,
            str(kb.modifier_mask),
            str(kb.modifiers),
            str(kb.click_count),
        ]
        overrides = self.get_keybinding_overrides()
        overrides[command_name] = [binding_data]
        gsettings_registry.get_registry().set_runtime_value(
            "keybindings", KeybindingsSettings.KEY_ENTRIES, overrides
        )
        return True

    @dbus_service.testing_command
    def unbind_command_for_testing(
        self,
        token: str = "",  # pylint: disable=unused-argument
        command_name: str = "",
        *,
        script: default.Script | None = None,  # pylint: disable=unused-argument
        event: input_event.InputEvent | None = None,  # pylint: disable=unused-argument
    ) -> bool:
        """Removes the keybinding override for command_name (test-only)."""

        # Gated by a launch secret; never call from production code. Does not refresh grabs;
        # call refresh_keybindings_for_testing afterwards.
        overrides = self.get_keybinding_overrides()
        overrides.pop(command_name, None)
        gsettings_registry.get_registry().set_runtime_value(
            "keybindings", KeybindingsSettings.KEY_ENTRIES, overrides
        )
        return True

    @dbus_service.testing_command
    def refresh_keybindings_for_testing(
        self,
        token: str = "",  # pylint: disable=unused-argument
        script: default.Script | None = None,  # pylint: disable=unused-argument
        event: input_event.InputEvent | None = None,  # pylint: disable=unused-argument
    ) -> bool:
        """Re-applies keybinding overrides and refreshes grabs (test-only)."""

        # Gated by a launch secret; never call from production code.
        get_manager().activate_commands("test rebind")
        return True

    # pylint: disable-next=too-many-arguments, too-many-positional-arguments
    def register_command(  # orca-rules: keyword-only-parameters - Used by orca-customizations.py.
        self,
        name: str,
        function: Callable[..., bool],
        description: str = "",
        key: str = "",
        modifiers: int = 0,
        click_count: int = 1,
        group_label: str = "",
    ) -> KeyboardCommand:
        """Convenience method to create and register a command with optional key binding."""

        kb = None
        if key:
            kb = keybindings.KeyBinding(key, modifiers, click_count=click_count)

        cmd = KeyboardCommand(
            name,
            function,
            group_label,
            description,
            desktop_keybinding=kb,
            laptop_keybinding=kb,
        )
        self.add_command(cmd)
        return cmd

    def create_preferences_grid(
        self,
        script: default.Script,
        title_change_callback: Callable[[str], None] | None = None,
    ) -> KeybindingsPreferencesGrid:
        """Returns the GtkGrid containing the keybindings preferences UI."""

        return KeybindingsPreferencesGrid(self, script, title_change_callback)


_manager: CommandManager = CommandManager()


def get_manager() -> CommandManager:
    """Returns the CommandManager singleton."""
    return _manager
