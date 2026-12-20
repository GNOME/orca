# Unit tests for learn_mode_presenter.py methods.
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

# pylint: disable=import-outside-toplevel

"""Unit tests for learn_mode_presenter.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestLearnModePresenter:
    """Test LearnModePresenter class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, MagicMock]:
        """Isolate learn mode from the keyboard, command list and presentation."""

        modules = test_context.setup_shared_dependencies(
            [
                "orca.ax_device_manager",
                "orca.command_manager",
                "orca.presentation_manager",
            ]
        )
        modules["orca.keybindings"].NON_LOCKING_MODIFIER_MASK = (
            1 << 0 | 1 << 2 | 1 << 3 | 1 << 5 | 1 << 7 | 1 << 8
        )
        return modules

    @pytest.mark.parametrize("modifiers", [0, 1 << 14], ids=["plain", "numlock"])
    @pytest.mark.parametrize(
        ("key_name", "method_name"),
        [("F1", "show_help"), ("F2", "list_orca_shortcuts")],
    )
    def test_handle_event_special_keys(
        self,
        test_context: OrcaTestContext,
        key_name: str,
        method_name: str,
        modifiers: int,
    ) -> None:
        """F1 and F2 open help and the shortcut list even with Num Lock on."""

        self._setup_dependencies(test_context)
        from orca.learn_mode_presenter import LearnModePresenter

        presenter = LearnModePresenter()
        event = test_context.Mock(keyval_name=key_name, modifiers=modifiers)
        script = test_context.Mock()
        action = test_context.patch_object(presenter, method_name)
        presenter.handle_event(script, event)
        action.assert_called_once_with(script, event)

    def test_handle_event_command_no_description(self, test_context: OrcaTestContext) -> None:
        """Test LearnModePresenter.handle_event with command without description."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.learn_mode_presenter import LearnModePresenter

        presenter = LearnModePresenter()
        event = test_context.Mock()
        event.keyval_name = "a"
        command = test_context.Mock()
        command.get_description.return_value = ""
        script = test_context.Mock()
        result = presenter.handle_event(script, event, command)
        assert result is True
        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.present_message.assert_not_called()

    def test_list_orca_shortcuts_events(self, test_context: OrcaTestContext) -> None:
        """Test LearnModePresenter.list_orca_shortcuts with F2 event."""
        essential_modules = self._setup_dependencies(test_context)
        from orca.learn_mode_presenter import LearnModePresenter

        def make_command(
            description: str, group: str, keybinding: MagicMock | None = None
        ) -> MagicMock:
            command = test_context.Mock()
            command.get_description.return_value = description
            command.get_group_label.return_value = group
            command.get_keybinding.return_value = keybinding
            command.is_transient.return_value = False
            return command

        screen_reader_command = make_command(
            "Quit the screen reader application",
            "Screen Reader Management",
            test_context.Mock(),
        )
        unbound_command = make_command("Unbound command", "Test Group")
        alpha_command = make_command("Alpha command", "Test Group", test_context.Mock())

        manager = essential_modules["orca.command_manager"].get_manager()
        manager.get_user_visible_keyboard_commands.return_value = (
            unbound_command,
            screen_reader_command,
            alpha_command,
        )

        script = test_context.Mock()

        presenter = LearnModePresenter()
        event = test_context.Mock()
        event.keyval_name = "F2"
        mock_quit = test_context.patch_object(presenter, "quit")
        mock_gui = test_context.patch("orca.learn_mode_presenter.CommandListGUI")
        assert presenter.list_orca_shortcuts(script, event)
        mock_quit.assert_called_with(script, event)
        commands_by_group = mock_gui.call_args.args[-1]
        assert list(commands_by_group) == ["Screen Reader Management", "Test Group"]
        assert commands_by_group["Screen Reader Management"] == [screen_reader_command]
        assert commands_by_group["Test Group"] == [alpha_command, unbound_command]

    def test_show_help_default_page(self, test_context: OrcaTestContext) -> None:
        """Test LearnModePresenter.show_help with default page."""

        self._setup_dependencies(test_context)
        from orca.learn_mode_presenter import LearnModePresenter

        presenter = LearnModePresenter()
        script = test_context.Mock()
        event = test_context.Mock()
        mock_quit = test_context.patch_object(presenter, "quit")
        show_uri = test_context.patch("orca.learn_mode_presenter.Gtk.show_uri")
        result = presenter.show_help(script, event)
        assert result is True
        mock_quit.assert_called_with(script, event)
        assert show_uri.call_args.args[1] == "help:orca"

    @pytest.mark.parametrize(("can_execute", "flash"), [(False, True), (True, False), (True, True)])
    def test_handle_braille_event(
        self, test_context: OrcaTestContext, can_execute: bool, flash: bool
    ) -> None:
        """Only execute a permitted pan command while a flash message is displayed."""

        modules = self._setup_dependencies(test_context)
        from orca.learn_mode_presenter import LearnModePresenter

        manager = modules["orca.presentation_manager"].get_manager()
        manager.is_flash_message_displayed.return_value = flash
        script = test_context.Mock()
        event = test_context.Mock()
        command = test_context.Mock()
        command.get_description.return_value = "Pan braille left"
        command.executes_in_learn_mode.return_value = can_execute
        assert LearnModePresenter().handle_braille_event(script, event, command)
        if can_execute and flash:
            command.execute.assert_called_once_with(script, event)
            manager.present_message.assert_not_called()
        else:
            manager.present_message.assert_called_once_with("Pan braille left")
            command.execute.assert_not_called()
