# Orca
#
# Copyright 2025-2026 Igalia, S.L.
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

# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-statements
# pylint: disable=too-many-locals
# pylint: disable=too-many-lines
# pylint: disable=too-many-instance-attributes

"""Preferences grid for Orca commands and keybindings."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, GObject, Gtk  # pylint: disable=no-name-in-module

from . import (
    ax_device_manager,
    debug,
    gsettings_registry,
    guilabels,
    keybindings,
    keymap,
    keynames,
    messages,
    orca_gui_helpers,
    orca_modifier_manager,
    preferences_grid_base,
)
from .ax_object import AXObject
from .command_manager_settings import KeybindingsSettings, KeyboardLayout
from .help_metadata import (
    PreferenceCategoryDoc,
    PreferenceControlDoc,
    PreferencePanelDoc,
    PreferenceValueDoc,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from .command import KeyboardCommand
    from .command_manager import CommandManager
    from .presentables import MessageText
    from .scripts import default


class CommandListBoxRow(Gtk.ListBoxRow):
    """ListBoxRow for command keybindings with command details."""

    def __init__(self, command: KeyboardCommand, vbox: Gtk.Box, binding_label: Gtk.Label) -> None:
        super().__init__()
        self._command = command
        self._vbox = vbox
        self._binding_label = binding_label

    def get_command(self) -> KeyboardCommand:
        """Returns the command whose binding can be edited."""

        return self._command

    def get_binding_box(self) -> Gtk.Box:
        """Returns the box containing the binding label or editor."""

        return self._vbox

    def get_binding_label(self) -> Gtk.Label:
        """Returns the current binding label."""

        return self._binding_label

    def set_binding_label(self, label: Gtk.Label) -> None:
        """Sets the binding label to use the next time we edit the command."""

        self._binding_label = label


class KeybindingsPreferencesGrid(preferences_grid_base.PreferencesGridBase):
    """Grid widget for keybindings preferences."""

    # pylint: disable=no-member

    @classmethod
    def get_documentation(cls) -> PreferencePanelDoc:
        """Return documentation metadata for commands preferences."""

        return PreferencePanelDoc(
            title=guilabels.COMMANDS,
            panel_id="command_manager.commands",
            category=PreferenceCategoryDoc(
                category_id="commands",
                title="Commands",
                description=(
                    "Configure your keyboard layout, Orca Modifier keys, and shortcuts for Orca "
                    "commands."
                ),
                panels=("command_manager.commands",),
            ),
            command_groups=("keyboard-layout.commands",),
            instructions=(
                "The bindings shown here are for standard keyboards. Braille-display "
                "bindings are not configured in the Commands list.\n\n"
                "To bind or change a command shortcut, arrow to the command and press "
                "Enter. Then press the new key combination and press Enter to confirm "
                "it. Press Delete or Backspace without modifiers to unbind the command. "
                "Press Escape to cancel editing that command.\n\n"
                "Orca refuses a shortcut already used by another active command. Unbind "
                "that other command first if you want to reuse its shortcut.\n\n"
                "The commands which toggle sleep mode and bypass mode cannot use the Orca "
                "Modifier, because it is not available in those modes. Orca refuses such a "
                "shortcut for them. If one is already saved, Orca ignores it, leaves the "
                "command unbound, and shows the saved shortcut as not valid."
            ),
            schema="keybindings",
            controls=(
                PreferenceControlDoc(
                    label=guilabels.KEYBOARD_LAYOUT,
                    kind="choice",
                    summary="Selects the keyboard layout.",
                    schema="keybindings",
                    key=KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
                    values=(guilabels.KEYBOARD_LAYOUT_DESKTOP, guilabels.KEYBOARD_LAYOUT_LAPTOP),
                    value_docs=(
                        PreferenceValueDoc(
                            summary=(
                                "Uses numeric keypad keys for some commands. Num Lock must be "
                                "off to use these keypad shortcuts. The initial Orca Modifier "
                                "keys are Insert and Keypad Insert."
                            ),
                            label=guilabels.KEYBOARD_LAYOUT_DESKTOP,
                            value="desktop",
                        ),
                        PreferenceValueDoc(
                            summary=(
                                "Does not use numeric keypad keys for commands. The initial "
                                "Orca Modifier key is Caps Lock."
                            ),
                            label=guilabels.KEYBOARD_LAYOUT_LAPTOP,
                            value="laptop",
                        ),
                    ),
                ),
                PreferenceControlDoc(
                    label=guilabels.MODIFIER_KEYS,
                    kind="list",
                    summary=(
                        "Selects modifier keys for the current layout. Enable each desired key "
                        "using its switch; at least one must remain enabled. Orca takes over "
                        "the normal behavior of configured modifier keys. Press a configured "
                        "modifier twice quickly to perform its usual single-press action."
                    ),
                    controls=(
                        PreferenceControlDoc(guilabels.MODIFIER_INSERT, "switch"),
                        PreferenceControlDoc(guilabels.MODIFIER_KP_INSERT, "switch"),
                        PreferenceControlDoc(guilabels.MODIFIER_CAPS_LOCK, "switch"),
                    ),
                ),
            ),
        )

    def __init__(
        self,
        manager: CommandManager,
        script: default.Script,
        title_change_callback: Callable[[str], None] | None = None,
    ) -> None:
        """Initialize the keybindings preferences grid."""

        super().__init__(guilabels.COMMANDS)
        self._manager: CommandManager = manager
        self._script = script
        self._initializing = True
        self._title_change_callback = title_change_callback

        self._categories: dict[str, list[KeyboardCommand]] = {}
        self._current_category: str | None = None
        self._captured_key: tuple[str, int, int] = ("", 0, 0)
        self._captured_keyval_and_keycode: tuple[int, int] = (0, 0)
        self._orca_key_can_lock_caps: bool = False
        self._orca_modifier_pressed_during_capture: bool = False
        # Store modified keybindings separately so they survive apply_user_overrides()
        self._modified_keybindings: dict[str, keybindings.KeyBinding | None] = {}
        self._keybinding_being_edited: str | None = None
        self._saved_commands: dict[str, KeyboardCommand] = {}

        self._original_keyboard_layout_is_desktop: bool = (
            self._manager.get_keyboard_layout_is_desktop()
        )

        self._keyboard_layout_combo: Gtk.ComboBox | None = None
        self._modifier_switches: dict[str, Gtk.Switch] = {}
        self._settings_listbox: preferences_grid_base.PreferencesFocusManagedListBox | None = None
        self._commands_categories_listbox: Gtk.ListBox | None = None
        self._commands_detail_listbox: Gtk.ListBox | None = None

        self._build()
        self._initializing = False

    _MODIFIER_KEY_OPTIONS: ClassVar[list[tuple[str, list[str]]]] = [
        (guilabels.MODIFIER_INSERT, ["Insert"]),
        (guilabels.MODIFIER_KP_INSERT, ["KP_Insert"]),
        (guilabels.MODIFIER_CAPS_LOCK, ["Caps_Lock", "Shift_Lock"]),
    ]

    def _build(self) -> None:
        """Build the keybindings UI."""

        row = 0

        keyboard_layout_model = Gtk.ListStore(str, int)
        keyboard_layout_model.append(
            [guilabels.KEYBOARD_LAYOUT_DESKTOP, KeyboardLayout.DESKTOP.value],
        )
        keyboard_layout_model.append(
            [guilabels.KEYBOARD_LAYOUT_LAPTOP, KeyboardLayout.LAPTOP.value],
        )

        self._settings_listbox = preferences_grid_base.PreferencesFocusManagedListBox()

        layout_row, layout_combo, _label = orca_gui_helpers.create_combo_box_row(
            guilabels.KEYBOARD_LAYOUT,
            keyboard_layout_model,
            self._on_keyboard_layout_changed,
            include_top_separator=False,
        )
        self._settings_listbox.add_row_with_widget(layout_row, layout_combo)
        self._keyboard_layout_combo = layout_combo

        self.attach(self._settings_listbox, 0, row, 1, 1)
        row += 1

        modifier_listbox = preferences_grid_base.PreferencesFocusManagedListBox(
            guilabels.MODIFIER_KEYS
        )

        for label, keys in self._MODIFIER_KEY_OPTIONS:
            switch_row, switch, _label = orca_gui_helpers.create_switch_row(
                label,
                self._on_modifier_switch_toggled,
                state=False,
                include_top_separator=False,
            )
            self._modifier_switches[keys[0]] = switch
            modifier_listbox.add_row_with_widget(switch_row, switch)

        self.attach(modifier_listbox.get_container(), 0, row, 1, 1)
        row += 1

        section_box, section_content, commands_heading = orca_gui_helpers.create_section_box(
            guilabels.COMMANDS
        )
        stack, self._commands_categories_listbox, self._commands_detail_listbox = (
            self._create_list_detail_preferences_stack(
                on_category_activated=self._on_category_activated,
                on_detail_row_activated=self._on_keybinding_activated,
            )
        )
        self._commands_categories_listbox.get_accessible().set_name(guilabels.COMMANDS)
        orca_gui_helpers.add_section_content(section_box, section_content, stack)
        self.attach(section_box, 0, row, 1, 1)

        self._register_stack_disable_widgets(
            self._settings_listbox,
            modifier_listbox.get_container(),
            commands_heading,
        )

    def reload(self) -> None:
        """Reload keybindings from the script."""

        app_name = AXObject.get_name(self._script.app) if self._script.app else ""
        layout = gsettings_registry.get_registry().layered_lookup(
            "keybindings",
            KeybindingsSettings.KEY_KEYBOARD_LAYOUT,
            "",
            genum="org.gnome.Orca.KeyboardLayout",
            app_name=app_name or None,
            default="desktop",
        )
        self._manager.set_keyboard_layout_is_desktop(layout == "desktop")
        self._original_keyboard_layout_is_desktop = self._manager.get_keyboard_layout_is_desktop()
        # set_keyboard_layout_is_desktop() already applied the overrides and updated the grabs.
        self._populate_keybindings()
        if self._current_category and self._current_category in self._categories:
            self._populate_category_detail(self._current_category)
        self._modified_keybindings.clear()
        self._has_unsaved_changes = False
        self.refresh()

    def revert_changes(self) -> None:
        """Revert keyboard layout and orca modifier to their original values."""

        current_is_desktop = self._manager.get_keyboard_layout_is_desktop()
        if current_is_desktop != self._original_keyboard_layout_is_desktop:
            self._manager.load_keyboard_layout(is_desktop=self._original_keyboard_layout_is_desktop)

        orca_modifier_manager.get_manager().set_modifier_keys_override(None)

    def _populate_keybindings(self) -> None:
        """Build categories dictionary and populate the categories list."""

        if self._commands_categories_listbox is None:
            return

        self._categories.clear()
        for child in self._commands_categories_listbox.get_children():
            self._commands_categories_listbox.remove(child)

        app_name = AXObject.get_name(self._script.app) if self._script.app else ""
        if app_name:
            self._categories[app_name] = []

        all_commands = self._manager.get_user_visible_keyboard_commands()

        for cmd in all_commands:
            group_label = cmd.get_group_label()
            if group_label not in self._categories:
                self._categories[group_label] = []
            self._categories[group_label].append(cmd)

        if app_name and app_name in self._categories and not self._categories[app_name]:
            del self._categories[app_name]

        for commands in self._categories.values():
            commands.sort(key=lambda command: command.is_transient())

        orca_gui_helpers.set_listbox_separators(self._commands_categories_listbox)

        # Custom sort: For app-specific, app name first then screen-reader management.
        # Otherwise, screen-reader management first. After that, sort alphabetically.
        def sort_key(category_name: str) -> tuple[int, str]:
            if app_name and category_name == app_name:
                return (0, category_name)
            if category_name == guilabels.KB_GROUP_SCREEN_READER_MANAGEMENT:
                if app_name and app_name in self._categories:
                    return (1, category_name)
                return (0, category_name)
            return (2, category_name)

        sorted_categories = sorted(self._categories.keys(), key=sort_key)
        for category_name in sorted_categories:
            self._add_stack_category_row(
                self._commands_categories_listbox,
                category_name,
                category=category_name,
            )

        self._commands_categories_listbox.show_all()

    def _on_category_activated(self, row: Gtk.ListBoxRow) -> None:
        """Handle category selection - navigate to detail page."""

        if not isinstance(row, preferences_grid_base.CategoryListBoxRow):
            return

        category_name = row.category
        if not category_name or category_name not in self._categories:
            return

        self._current_category = category_name
        self._populate_category_detail(category_name)
        self._show_stack_detail()

    def on_becoming_visible(self) -> None:
        """Reset to the categories view when this grid becomes visible."""

        if self.has_changes():
            self._populate_keybindings()
        else:
            self.reload()
        self._show_stack_categories()
        if self._commands_categories_listbox:
            self._commands_categories_listbox.grab_focus()

    def _show_stack_categories(self) -> None:
        """Switch to categories view and update title to main page."""

        super()._show_stack_categories()
        if self._title_change_callback:
            self._title_change_callback(guilabels.COMMANDS)

    def _show_stack_detail(self) -> None:
        """Switch to detail view and update title to category name."""

        super()._show_stack_detail()
        if self._current_category:
            if self._title_change_callback:
                self._title_change_callback(self._current_category)
            if self._commands_detail_listbox:
                self._commands_detail_listbox.get_accessible().set_name(self._current_category)

    # pylint: disable=no-member

    def _populate_category_detail(self, category_name: str) -> None:
        """Populate the detail page with keybindings for the given category."""

        if self._commands_detail_listbox is None or category_name not in self._categories:
            return

        for child in self._commands_detail_listbox.get_children():
            self._commands_detail_listbox.remove(child)

        commands = self._categories[category_name]
        for i, cmd in enumerate(commands):
            outer_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

            if i > 0:
                separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
                outer_vbox.pack_start(separator, False, False, 0)

            vbox = orca_gui_helpers.create_vertical_row_box()

            description = cmd.get_description() or cmd.get_name()
            desc_label = Gtk.Label(label=description, xalign=0)
            desc_label.set_line_wrap(True)
            desc_label.set_hexpand(True)
            vbox.pack_start(desc_label, False, False, 0)

            binding_text = self._binding_label(cmd)

            binding_label = Gtk.Label(xalign=0)
            binding_label.set_markup(f"<small>{GLib.markup_escape_text(binding_text, -1)}</small>")
            binding_label.get_style_context().add_class("dim-label")
            vbox.pack_start(binding_label, False, False, 0)

            outer_vbox.pack_start(vbox, False, False, 0)

            row = CommandListBoxRow(cmd, vbox, binding_label)
            row.set_activatable(True)
            row.add(outer_vbox)
            row.show_all()
            self._commands_detail_listbox.add(row)

        self._commands_detail_listbox.show_all()

    def _on_keybinding_activated(self, _listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        """Handle keybinding row activation - start inline editing."""

        if self._keybinding_being_edited is not None:
            return

        if not isinstance(row, CommandListBoxRow):
            return

        self._start_inline_editing(row)

    def _binding_label(self, command: KeyboardCommand) -> str:
        """Returns the shortcut shown in the editor, including unsaved edits."""

        name = command.get_name()
        if name not in self._modified_keybindings:
            ignored = self._manager.get_ignored_override(name)
            if ignored is not None:
                return guilabels.KB_NOT_VALID % self._format_keybinding_text(ignored)

        binding = self._modified_keybindings.get(name, command.get_keybinding())
        return self._format_keybinding_text(binding) or ""

    def _start_inline_editing(self, row: CommandListBoxRow) -> None:
        """Start inline editing of a keybinding."""

        command = row.get_command()
        vbox = row.get_binding_box()
        binding_label = row.get_binding_label()
        binding_label.hide()

        capture_entry = Gtk.Entry()
        capture_entry.set_alignment(0.0)
        capture_entry.set_text(binding_label.get_text())
        vbox.pack_start(capture_entry, False, False, 0)
        capture_entry.show()

        def swap_widgets() -> bool:
            vbox.remove(binding_label)
            capture_entry.grab_focus()
            return False

        GLib.idle_add(swap_widgets)

        self._captured_key = ("", 0, 0)
        self._orca_modifier_pressed_during_capture = False
        gdk_keymap = Gdk.Keymap.get_default()  # pylint: disable=no-value-for-parameter
        orca_mods = orca_modifier_manager.get_manager().get_orca_modifier_keys()
        self._orca_key_can_lock_caps = not gdk_keymap.get_caps_lock_state() and (
            "Caps_Lock" in orca_mods or "Shift_Lock" in orca_mods
        )
        self._keybinding_being_edited = command.get_name()

        def on_key_release(_widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
            event_string = Gdk.keyval_name(event.keyval)
            orca_mods = orca_modifier_manager.get_manager().get_orca_modifier_keys()
            if event_string in orca_mods:
                self._orca_modifier_pressed_during_capture = False
            return False

        def on_key_press(_widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
            if event.keyval == Gdk.KEY_Escape and not self._orca_modifier_pressed_during_capture:
                self._finish_inline_editing(
                    row,
                    command,
                    vbox,
                    capture_entry,
                    canceled=True,
                )
                return True

            if event.keyval == Gdk.KEY_Return and not self._orca_modifier_pressed_during_capture:
                if self._captured_key[0] and not self._is_removal_request():
                    key_name, modifiers, click_count = self._captured_key
                    handler_name = command.get_name()
                    error: MessageText = ""
                    if not self._manager.is_binding_allowed(command, modifiers):
                        error = messages.KB_ORCA_MODIFIER_NOT_ALLOWED
                    elif description_dup := self._find_duplicate_binding(
                        key_name,
                        modifiers,
                        click_count,
                        keyval_and_keycode=self._captured_keyval_and_keycode,
                        exclude_handler=handler_name,
                        group_label=command.get_group_label(),
                    ):
                        error = messages.KB_ALREADY_BOUND % description_dup
                    if error:

                        def present_binding_error() -> bool:
                            self._present_message(error)
                            return False

                        GLib.idle_add(present_binding_error)
                        capture_entry.set_text("")
                        self._captured_key = ("", 0, 0)
                        return True

                self._finish_inline_editing(
                    row,
                    command,
                    vbox,
                    capture_entry,
                    canceled=False,
                )
                return True

            key_processed = self._process_key_captured(event)
            if not key_processed or not self._captured_key[0]:
                return True

            if self._is_removal_request():
                capture_entry.set_text("")

                def present_delete_message() -> bool:
                    self._present_message(messages.KB_DELETED)
                    return False

                GLib.idle_add(present_delete_message)
                return True

            key_name, modifiers, click_count = self._captured_key
            modifier_names = keybindings.get_modifier_names(modifiers)
            click_count_string = keynames.get_click_count_string(click_count)
            if click_count_string:
                click_count_string = f" ({click_count_string})"
            new_string = modifier_names + key_name + click_count_string
            capture_entry.set_text(new_string)

            def present_message_after_keypress() -> bool:
                self._present_message(
                    messages.KB_CAPTURED % new_string,
                )
                return False

            GLib.idle_add(present_message_after_keypress)

            return True

        def on_focus_out(_widget: Gtk.Widget, _event: Gdk.EventFocus) -> bool:
            # Commands are off during capture, so it must not outlive the entry's focus.
            if self._keybinding_being_edited is not None:
                self._finish_inline_editing(row, command, vbox, capture_entry, canceled=True)
            return False

        capture_entry.connect("key-press-event", on_key_press)
        capture_entry.connect("key-release-event", on_key_release)
        capture_entry.connect("focus-out-event", on_focus_out)
        row.capture_entry = capture_entry

        self._present_message(messages.KB_ENTER_NEW_KEY)
        self._saved_commands = self._manager.get_keyboard_commands()
        orca_modifier_manager.get_manager().remove_grabs_for_orca_modifiers()
        self._manager.set_active_commands({}, "Capturing keys")
        ax_device_manager.get_manager().unmap_all_modifiers()

    def _is_removal_request(self) -> bool:
        """Returns True if the user pressed Delete or Backspace without modifiers."""

        key_name, modifiers, _click_count = self._captured_key
        return key_name in ("Delete", "BackSpace") and not modifiers

    def _finish_inline_editing(
        self,
        row: CommandListBoxRow,
        command: KeyboardCommand,
        vbox: Gtk.Box,
        capture_entry: Gtk.Entry,
        *,
        canceled: bool,
    ) -> None:
        """Finish inline editing of a keybinding."""

        # Hiding the entry below takes the focus from it; that must not end the capture again.
        self._keybinding_being_edited = None
        restore_focus = capture_entry.is_focus()

        # Update keybinding before restoring commands so grabs match actual keybindings.
        # Otherwise a deleted binding's grab remains, consuming keystrokes without executing
        # anything (is_active() returns False when keybinding is None).
        key_name, modifiers, click_count = self._captured_key
        if not canceled and key_name:
            handler_name = command.get_name()
            if self._is_removal_request():
                command.set_keybinding(None)
                self._modified_keybindings[handler_name] = None
                self._has_unsaved_changes = True

                def present_delete_confirmation() -> bool:
                    self._present_message(
                        messages.KB_DELETED_CONFIRMATION,
                    )
                    return False

                GLib.idle_add(present_delete_confirmation)
            else:
                captured_text = capture_entry.get_text().strip()
                new_kb = keybindings.KeyBinding(key_name, modifiers, click_count)
                command.set_keybinding(new_kb)
                self._modified_keybindings[handler_name] = new_kb
                self._has_unsaved_changes = True

                def present_confirmation() -> bool:
                    msg = messages.KB_CAPTURED_CONFIRMATION % captured_text
                    self._present_message(msg)
                    return False

                GLib.idle_add(present_confirmation)

        self._manager.set_active_commands(
            self._saved_commands,
            "Done capturing keys",
        )
        orca_modifier_manager.get_manager().add_grabs_for_orca_modifiers()

        binding_text = self._binding_label(command)
        new_label = Gtk.Label(xalign=0)
        new_label.set_markup(
            f"<small>{GLib.markup_escape_text(binding_text, -1)}</small>",
        )
        new_label.get_style_context().add_class("dim-label")
        row.set_binding_label(new_label)

        capture_entry.hide()
        vbox.pack_start(new_label, False, False, 0)
        new_label.show()

        def swap_widgets() -> bool:
            vbox.remove(capture_entry)
            if restore_focus:
                row.grab_focus()
            return False

        GLib.idle_add(swap_widgets)

        self._captured_key = ("", 0, 0)

    def _find_duplicate_binding(
        self,
        key_name: str,
        modifiers: int,
        click_count: int,
        *,
        keyval_and_keycode: tuple[int, int],
        exclude_handler: str | None = None,
        group_label: str = "",
    ) -> str | None:
        """Find if a keybinding is already used and return its description."""

        keyval, keycode = keyval_and_keycode
        mgr = self._manager
        for category_label, category_commands in self._categories.items():
            if group_label and mgr.are_groups_exclusive(group_label, category_label):
                continue

            for cmd in category_commands:
                if exclude_handler and cmd.get_name() == exclude_handler:
                    continue

                binding = self._modified_keybindings.get(cmd.get_name(), cmd.get_keybinding())
                if not binding or not binding.keysymstring:
                    continue

                if binding.click_count != click_count:
                    continue

                # Besides a binding saved under the same name, another binding can match the
                # captured key press, for example by its keycode in another layout.
                if (
                    binding.keysymstring == key_name and binding.modifiers == modifiers
                ) or binding.matches(keyval, keycode, modifiers):
                    return cmd.get_description() or cmd.get_name()

        return None

    def _process_key_captured(self, event: Gdk.EventKey) -> bool:
        """Process a captured key press event."""

        event_string = keymap.get_keymap().get_key_name(event.hardware_keycode)

        orca_mods = orca_modifier_manager.get_manager().get_orca_modifier_keys()
        if event_string in orca_mods:
            self._orca_modifier_pressed_during_capture = True
            return False

        modifier_keys = [
            "Alt_L",
            "Alt_R",
            "Control_L",
            "Control_R",
            "Shift_L",
            "Shift_R",
            "Meta_L",
            "Meta_R",
            "Super_L",
            "Super_R",
            "Num_Lock",
            "Caps_Lock",
            "Shift_Lock",
            "ISO_Level3_Shift",
        ]
        if event_string in modifier_keys:
            return False

        # Return and Escape are used to confirm/cancel editing, not as captured keys
        # Return False to let GTK process them normally
        if event_string in ["Return", "Escape"] and not self._orca_modifier_pressed_during_capture:
            return False

        modifiers = event.state & keybindings.NON_LOCKING_MODIFIER_MASK
        if self._orca_modifier_pressed_during_capture:
            modifiers |= keybindings.ORCA_MODIFIER_MASK

        last_key, last_modifiers, count = self._captured_key
        if event_string != last_key or modifiers != last_modifiers or count == 3:
            count = 0
        self._captured_key = (event_string, modifiers, count + 1)
        self._captured_keyval_and_keycode = (
            self._get_captured_keyval(event),
            event.hardware_keycode,
        )
        return True

    def _get_captured_keyval(self, event: Gdk.EventKey) -> int:
        """Returns the keyval of the captured key press, as Orca gets it outside of the capture."""

        # The capture removes the grabs of the Orca modifier keys, so pressing Caps Lock as the
        # Orca key can turn Caps Lock on. Leave that out, but not a Caps Lock which was already on
        # or which the user turned on while another key is the Orca modifier.
        if not self._orca_key_can_lock_caps or not event.state & Gdk.ModifierType.LOCK_MASK:
            return event.keyval

        state = event.state & ~Gdk.ModifierType.LOCK_MASK
        gdk_keymap = Gdk.Keymap.get_default()  # pylint: disable=no-value-for-parameter
        found, keyval, *_rest = gdk_keymap.translate_keyboard_state(
            event.hardware_keycode, state, event.group
        )
        return keyval if found else event.keyval

    # pylint: enable=no-member

    def save_settings(  # pylint: disable=too-many-locals, too-many-branches
        self,
        profile: str = "",
        app_name: str = "",
    ) -> tuple[dict[str, int | list[str]], dict[str, list[list[str]]]]:
        """Save settings and return (general_settings, keybindings) tuple."""

        general: dict[str, int | list[str]] = {}
        bindings: dict[str, list[list[str]]] = {}

        layout_value = self._manager.get_keyboard_layout_value()
        if self._keyboard_layout_combo is not None:
            layout_iter = self._keyboard_layout_combo.get_active_iter()
            if layout_iter is not None:
                layout_value = self._keyboard_layout_combo.get_model().get_value(layout_iter, 1)
        general[KeybindingsSettings.KEY_KEYBOARD_LAYOUT] = layout_value

        is_desktop = layout_value == KeyboardLayout.DESKTOP.value
        if self._modifier_switches:
            modifier_keys = self._get_selected_modifier_keys()
            if modifier_keys:
                if is_desktop:
                    general[KeybindingsSettings.KEY_DESKTOP_MODIFIER_KEYS] = modifier_keys
                else:
                    general[KeybindingsSettings.KEY_LAPTOP_MODIFIER_KEYS] = modifier_keys

        parent_overrides: dict[str, list[list[str]]] = {}
        if profile and (profile != "default" or app_name):
            registry = gsettings_registry.get_registry()
            if profile != "default":
                parent_overrides |= registry.get_keybindings("default", "")
            if app_name:
                parent_overrides |= registry.get_keybindings(profile, "")

        for category_commands in self._categories.values():
            for cmd in category_commands:
                handler_name = cmd.get_name()
                if self._manager.get_keyboard_command(handler_name) is None:
                    continue
                if handler_name in self._modified_keybindings:
                    current_kb = self._modified_keybindings[handler_name]
                else:
                    # Keep an ignored binding so the user still sees it as not valid.
                    ignored_kb = self._manager.get_ignored_override(handler_name)
                    current_kb = ignored_kb or cmd.get_keybinding()

                current_text = self._format_keybinding_text(current_kb)

                if handler_name in parent_overrides:
                    parent_text = self._format_binding_data_text(parent_overrides[handler_name])
                else:
                    parent_text = self._format_keybinding_text(
                        cmd.get_default_keybinding(
                            self._manager.is_desktop_layout(),
                        ),
                    )

                if current_text != parent_text:
                    tokens = [
                        "KEYBINDINGS GRID: Saving",
                        handler_name,
                        ": '",
                        current_text,
                        "' (parent '",
                        parent_text,
                        "')",
                    ]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    if current_kb and current_kb.keysymstring:
                        binding_data = [
                            current_kb.keysymstring,
                            str(current_kb.modifier_mask),
                            str(current_kb.modifiers),
                            str(current_kb.click_count),
                        ]
                        bindings[handler_name] = [binding_data]
                    elif parent_text is not None:
                        bindings[handler_name] = []

        self._modified_keybindings.clear()
        self._has_unsaved_changes = False

        if profile:
            registry = gsettings_registry.get_registry()
            skip = not app_name and profile == "default"
            registry.save_schema(
                "keybindings", general, profile, app_name=app_name, skip_defaults=skip
            )
            kb_gs = registry.get_settings("keybindings", profile, "keybindings", app_name=app_name)
            if kb_gs is not None:
                if bindings:
                    kb_gs.set_value(
                        KeybindingsSettings.KEY_ENTRIES, GLib.Variant("a{saas}", bindings)
                    )
                elif (
                    self._categories
                    and kb_gs.get_user_value(KeybindingsSettings.KEY_ENTRIES) is not None
                ):
                    kb_gs.reset(KeybindingsSettings.KEY_ENTRIES)

        return general, bindings

    def refresh(self) -> None:
        """Refresh the keyboard layout and orca modifier displays."""

        self._initializing = True

        if self._keyboard_layout_combo is not None:
            current_layout = self._manager.get_keyboard_layout_value()
            model = self._keyboard_layout_combo.get_model()
            if model:
                for i, row in enumerate(model):
                    if row[1] == current_layout:
                        self._keyboard_layout_combo.set_active(i)
                        break

        if self._modifier_switches:
            layout_value = self._manager.get_keyboard_layout_value()
            is_desktop = layout_value == KeyboardLayout.DESKTOP.value
            app_name = AXObject.get_name(self._script.app) if self._script.app else ""
            modifier_keys = self._manager.get_modifier_keys_for_layout(
                is_desktop=is_desktop,
                app_name=app_name,
            )
            for primary_key, switch in self._modifier_switches.items():
                switch.set_active(primary_key in modifier_keys)

        self._initializing = False

    def _on_keyboard_layout_changed(self, combo: Gtk.ComboBox) -> None:
        """Handle keyboard layout changes."""

        if self._initializing:
            return

        tree_iter = combo.get_active_iter()
        if tree_iter is not None:
            model = combo.get_model()
            layout_value = model.get_value(tree_iter, 1)

            is_desktop = layout_value == KeyboardLayout.DESKTOP.value
            self._manager.load_keyboard_layout(is_desktop=is_desktop)

            if self._modifier_switches:
                self._initializing = True
                app_name = AXObject.get_name(self._script.app) if self._script.app else ""
                saved_keys = self._manager.get_modifier_keys_for_layout(
                    is_desktop=is_desktop,
                    app_name=app_name,
                )
                for primary_key, switch in self._modifier_switches.items():
                    switch.set_active(primary_key in saved_keys)
                self._initializing = False
                orca_modifier_manager.get_manager().set_modifier_keys_override(
                    self._get_selected_modifier_keys(),
                )

        # load_keyboard_layout() already applied the overrides and updated the grabs.
        self._populate_keybindings()
        self._has_unsaved_changes = True

    def _get_selected_modifier_keys(self) -> list[str]:
        """Returns the list of modifier keys from the current switch states."""

        keys: list[str] = []
        for _label, key_names in self._MODIFIER_KEY_OPTIONS:
            switch = self._modifier_switches.get(key_names[0])
            if switch is not None and switch.get_active():
                keys.extend(key_names)
        return keys

    def _on_modifier_switch_toggled(self, switch: Gtk.Switch, _pspec: GObject.ParamSpec) -> None:
        """Handle modifier key switch toggles."""

        if self._initializing:
            return

        selected = self._get_selected_modifier_keys()
        if not selected:
            switch.set_active(True)
            return

        orca_modifier_manager.get_manager().set_modifier_keys_override(selected)
        self._has_unsaved_changes = True

    def _format_keybinding_text(self, kb: keybindings.KeyBinding | None) -> str | None:
        """Format a keybinding as text for display."""

        if not kb or not kb.keysymstring:
            return None

        click_count_str = keynames.get_click_count_string(kb.click_count)
        if click_count_str:
            click_count_str = f" ({click_count_str})"

        return keybindings.get_modifier_names(kb.modifiers) + kb.keysymstring + click_count_str

    @staticmethod
    def _format_binding_data_text(binding_data: list[list[str]]) -> str | None:
        """Format raw dconf binding data as text, matching _format_keybinding_text output."""

        if not binding_data:
            return None
        entry = binding_data[0]
        if len(entry) < 4 or not entry[0]:
            return None
        click_count_str = keynames.get_click_count_string(int(entry[3]))
        if click_count_str:
            click_count_str = f" ({click_count_str})"
        return keybindings.get_modifier_names(int(entry[2])) + entry[0] + click_count_str
