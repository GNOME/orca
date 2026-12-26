# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2016-2023 Igalia, S.L.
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

"""Module for learn mode"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GObject, Gtk

from . import (
    ax_device_manager,
    command_manager,
    debug,
    guilabels,
    input_event,
    input_event_manager,
    keybindings,
    learn_mode_presenter_command_definitions,
    messages,
    orca_gui_helpers,
    presentation_manager,
    typing_echo_presenter,
)
from .extension import Extension

if TYPE_CHECKING:
    from .command import BrailleCommand, Command, KeyboardCommand
    from .scripts import default


class LearnModePresenter(Extension):
    """Provides implementation of learn mode"""

    GROUP_LABEL = guilabels.KB_GROUP_LEARN_MODE

    def __init__(self) -> None:
        self._is_active: bool = False
        self._gui: CommandListGUI | None = None
        super().__init__()

    def _get_commands(self) -> list[Command]:
        return learn_mode_presenter_command_definitions.get_commands(self)

    def is_active(self) -> bool:
        """Returns True if we're in learn mode"""

        return self._is_active

    def start(
        self,
        _script: default.Script | None = None,
        _event: input_event.InputEvent | None = None,
    ) -> bool:
        """Starts learn mode."""

        if self._is_active:
            msg = "LEARN MODE PRESENTER: Start called when already active"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        presenter = presentation_manager.get_manager()
        presenter.present_message(messages.VERSION)
        presenter.speak_message(messages.LEARN_MODE_START_SPEECH)
        presenter.present_braille_message(messages.LEARN_MODE_START_BRAILLE)

        ax_device_manager.get_manager().grab_keyboard("Entering learn mode")
        msg = "LEARN MODE PRESENTER: Is now active"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._is_active = True
        typing_echo_presenter.get_presenter().suspend_key_echo(
            suspended=True, reason="Entering learn mode"
        )
        command_manager.get_manager().set_modal_handler(self)
        command_manager.get_manager().set_modal_braille_handler(self)
        return True

    def quit(
        self,
        _script: default.Script | None = None,
        _event: input_event.InputEvent | None = None,
    ) -> None:
        """Quits learn mode."""

        if not self._is_active:
            msg = "LEARN MODE PRESENTER: Quit called when already inactive"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        presenter = presentation_manager.get_manager()
        presenter.present_message(messages.LEARN_MODE_STOP)

        ax_device_manager.get_manager().ungrab_keyboard("Exiting learn mode")
        msg = "LEARN MODE PRESENTER: Is now inactive"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._is_active = False
        typing_echo_presenter.get_presenter().suspend_key_echo(
            suspended=False, reason="Exiting learn mode"
        )
        command_manager.get_manager().clear_modal_handler(self)
        command_manager.get_manager().clear_modal_braille_handler(self)

    def will_handle_event(  # pylint: disable=unused-argument
        self,
        script: default.Script,
        event: input_event.KeyboardEvent,
        command: KeyboardCommand | None = None,
    ) -> bool:
        """Claims every key and counts double presses of unbound printable keys."""

        if (
            command is None
            and event.is_pressed_key()
            and event.is_printable_key()
            and input_event_manager.get_manager().is_double_press(event)
        ):
            event.set_click_count(2)
        return True

    def handle_event(
        self,
        script: default.Script,
        event: input_event.KeyboardEvent,
        command: KeyboardCommand | None = None,
    ) -> bool:
        """Handles the keyboard event in learn mode."""

        presentation_manager.get_manager().present_key_event(event)

        if command is None and event.get_click_count() == 2 and event.is_printable_key():
            presentation_manager.get_manager().spell_phonetically(event.get_key_name())

        if event.keyval_name == "Escape":
            self.quit(script, event)
            return True

        if event.keyval_name == "F1" and not (
            event.modifiers & keybindings.NON_LOCKING_MODIFIER_MASK
        ):
            self.show_help(script, event)
            return True

        if event.keyval_name == "F2" and not (
            event.modifiers & keybindings.NON_LOCKING_MODIFIER_MASK
        ):
            self.list_orca_shortcuts(script, event)
            return True

        if command is not None:
            description = command.get_description()
            if description:
                presentation_manager.get_manager().present_message(description)

        return True

    def will_handle_braille_event(  # pylint: disable=unused-argument
        self,
        script: default.Script,
        event: input_event.BrailleEvent,
        command: BrailleCommand,
    ) -> bool:
        """Returns True; learn mode claims every braille event while active."""

        return True

    def handle_braille_event(
        self,
        script: default.Script,
        event: input_event.BrailleEvent,
        command: BrailleCommand,
    ) -> bool:
        """Handles the braille event in learn mode."""

        manager = presentation_manager.get_manager()
        if command.executes_in_learn_mode() and manager.is_flash_message_displayed():
            command.execute(script, event)
            return True

        description = command.get_description()
        if description:
            manager.present_message(description)

        return True

    def list_orca_shortcuts(self, script: default.Script, event: input_event.KeyboardEvent) -> bool:
        """Shows a simple gui listing Orca's keyboard commands."""

        commands_by_group: dict[str, list[KeyboardCommand]] = {}
        for cmd in command_manager.get_manager().get_user_visible_keyboard_commands():
            if not cmd.get_description():
                continue

            if cmd.get_group_label() not in commands_by_group:
                commands_by_group[cmd.get_group_label()] = []
            commands_by_group[cmd.get_group_label()].append(cmd)

        for commands in commands_by_group.values():
            commands.sort(key=lambda cmd: (cmd.is_transient(), cmd.get_description().lower()))

        def group_sort_key(group: str) -> tuple[int, str]:
            if group == guilabels.KB_GROUP_SCREEN_READER_MANAGEMENT:
                return (0, group)
            return (1, group.lower())

        commands_by_group = dict(
            sorted(commands_by_group.items(), key=lambda item: group_sort_key(item[0]))
        )
        items = sum(len(commands) for commands in commands_by_group.values())
        if not commands_by_group:
            presentation_manager.get_manager().present_message(
                messages.SHORTCUTS_FOUND_ORCA % items
            )
            return True

        self.quit(script, event)
        column_headers = [guilabels.KB_HEADER_FUNCTION, guilabels.KB_HEADER_KEY_BINDING]
        title = messages.shortcuts_found_orca(items)
        self._gui = CommandListGUI(script, title, column_headers, commands_by_group)
        self._gui.show_gui()
        return True

    def show_help(
        self,
        script: default.Script | None = None,
        event: input_event.InputEvent | None = None,
        page: str = "",
    ) -> bool:
        """Displays Orca's documentation."""

        self.quit(script, event)
        uri = "help:orca"
        if page:
            uri += f"/{page}"
        Gtk.show_uri(Gdk.Screen.get_default(), uri, time.time())  # pylint: disable=no-value-for-parameter
        return True


class CommandListGUI:
    """Shows a list of commands and their bindings."""

    def __init__(
        self,
        script: default.Script,
        title: str,
        column_headers: list[str],
        commands_dict: dict[str, list[KeyboardCommand]],
    ) -> None:
        self._script: default.Script = script
        self._model: Gtk.TreeStore | None = None
        self._gui: Gtk.Dialog = self._create_dialog(title, column_headers, commands_dict)

    def _create_dialog(  # pylint: disable=too-many-locals
        self,
        title: str,
        column_headers: list[str],
        commands_dict: dict[str, list[KeyboardCommand]],
    ) -> Gtk.Dialog:
        """Creates the commands-list dialog."""

        dialog, tree = orca_gui_helpers.create_tree_view_dialog(
            title,
            column_headers=column_headers,
            default_size=(1000, 800),
        )

        cols = len(column_headers) * [GObject.TYPE_STRING]
        self._model = Gtk.TreeStore(*cols)

        for group, commands in commands_dict.items():
            if not commands:
                continue
            group_iter = self._model.append(None, [group, ""])
            for cmd in commands:
                kb = cmd.get_keybinding()
                kb_string = kb.as_string() if kb else ""
                self._model.append(group_iter, [cmd.get_description(), kb_string])

        tree.set_model(self._model)
        tree.expand_all()
        dialog.connect("response", self.on_response)
        return dialog

    def on_response(self, _dialog: Gtk.Dialog, response: int) -> None:
        """Handler for the 'response' signal."""

        if response == Gtk.ResponseType.CLOSE:
            self._gui.destroy()

    def show_gui(self) -> None:
        """Shows the dialog."""

        self._gui.show_all()  # pylint: disable=no-member
        self._gui.present_with_time(time.time())


_presenter: LearnModePresenter = LearnModePresenter()


def get_presenter() -> LearnModePresenter:
    """Returns the Learn Mode Presenter"""

    return _presenter
