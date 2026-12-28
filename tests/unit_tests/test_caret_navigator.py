# Unit tests for caret_navigator.py methods.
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

# pylint: disable=wrong-import-position
# pylint: disable=import-outside-toplevel
# pylint: disable=too-many-public-methods
# pylint: disable=too-many-statements
# pylint: disable=protected-access
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-locals

"""Unit tests for caret_navigator.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import call

import pytest

from orca.enums import ActivePresentationMode

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestCaretNavigator:
    """Test CaretNavigator class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, Any]:
        """Set up mocks for caret_navigator dependencies."""

        additional_modules = [
            "orca.command_manager",
            "orca.input_event_manager",
            "orca.ax_text",
            "orca.object_properties",
            "orca.braille_presenter",
            "orca.presentation_manager",
        ]
        essential_modules = test_context.setup_shared_dependencies(additional_modules)

        essential_modules["orca.ax_text"].AXText.get_character_at_offset = test_context.Mock(
            return_value=("", 0, 0)
        )
        test_context.patch(
            "orca.ax_utilities.AXUtilities.set_document_text_selection_endpoints",
            return_value=False,
        )
        test_context.patch(
            "orca.ax_utilities.AXUtilities.has_selected_text",
            return_value=False,
        )
        test_context.patch(
            "orca.ax_utilities.AXUtilities.get_document_text_selection_endpoints",
            return_value=((None, -1), (None, -1)),
        )
        test_context.patch(
            "orca.ax_utilities.AXUtilities.update_cached_selected_text",
        )
        guilabels = essential_modules["orca.guilabels"]
        guilabels.KB_GROUP_CARET_NAVIGATION = "Caret navigation"

        essential_modules["orca.orca_i18n"]._ = lambda x: x
        essential_modules["orca.debug"].LEVEL_INFO = 800

        dbus_service_mock = essential_modules["orca.dbus_service"]
        dbus_service_mock.testing_command.side_effect = lambda func: func
        dbus_service_mock.testing_user_command.side_effect = lambda func: func
        controller_mock = test_context.Mock()
        controller_mock.register_decorated_module.return_value = None
        dbus_service_mock.get_remote_controller.return_value = controller_mock

        return essential_modules

    def test_select_next_character_includes_final_character_before_next_object(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test forward selection reaches the text object's end before leaving it."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import AXObject, AXText, CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        text_obj = test_context.Mock()
        next_obj = test_context.Mock()
        manager.resolve_caret_position.return_value = (None, text_obj, 8)
        mock_script.utilities.next_context.return_value = (next_obj, 1)
        test_context.patch_object(AXObject, "supports_text", return_value=True)
        get_character = test_context.patch_object(
            AXText,
            "get_character_at_offset",
            return_value=("a", 8, 9),
        )
        test_context.patch_object(AXText, "get_character_count", return_value=9)

        result = navigator._get_text_selection_character_navigation_context(
            mock_script,
            forward=True,
        )

        assert result == (text_obj, 9)
        mock_script.utilities.next_context.assert_called_once_with(text_obj, 8)
        get_character.assert_called_once_with(
            text_obj,
            8,
            ensure_whole_characters=True,
        )

    def test_select_next_character_includes_current_text_before_embedded_child(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test forward selection does not skip text before an embedded child."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import AXObject, AXText, CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        text_obj = test_context.Mock()
        child = test_context.Mock()
        manager.resolve_caret_position.return_value = (None, text_obj, 10)
        mock_script.utilities.next_context.return_value = (child, 0)
        test_context.patch_object(AXObject, "supports_text", return_value=True)
        get_character = test_context.patch_object(
            AXText,
            "get_character_at_offset",
            return_value=(" ", 10, 11),
        )
        test_context.patch_object(AXText, "get_character_count", return_value=12)

        result = navigator._get_text_selection_character_navigation_context(
            mock_script,
            forward=True,
        )

        assert result == (text_obj, 11)
        get_character.assert_called_once_with(
            text_obj,
            10,
            ensure_whole_characters=True,
        )

    @pytest.mark.parametrize(
        "test_method,expected_result",
        [
            pytest.param("suspend_commands", True, id="suspend_commands"),
            pytest.param("toggle_enabled", True, id="toggle_enabled"),
        ],
    )
    def test_navigator_control_methods(
        self,
        test_context: OrcaTestContext,
        test_method: str,
        expected_result: bool,
    ) -> None:
        """Test CaretNavigator control methods."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()

        if test_method == "suspend_commands":
            mock_cmd_mgr = test_context.Mock()
            essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
            test_context.patch_object(navigator, "_is_active_script", return_value=True)
            navigator._suspended = False
            navigator.suspend_commands(mock_script, suspended=True, reason="test reason")
            assert navigator._suspended == expected_result
            assert mock_cmd_mgr.set_group_suspended.call_args_list == [
                call("Caret navigation", suspended=True),
                call("caret-selection", suspended=True),
            ]

        elif test_method == "toggle_enabled":
            mock_cmd_mgr = test_context.Mock()
            essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr

            guilabels_mock = essential_modules["orca.guilabels"]
            guilabels_mock.CARET_NAVIGATION_ENABLED = "Caret navigation enabled"
            guilabels_mock.CARET_NAVIGATION_DISABLED = "Caret navigation disabled"

            result = navigator.toggle_enabled(mock_script, mock_event)
            assert result == expected_result
            assert mock_cmd_mgr.set_group_enabled.call_args_list == [
                call("Caret navigation", enabled=False),
                call("caret-selection", enabled=False),
            ]

    @pytest.mark.parametrize("selection_enabled", [False, True])
    @pytest.mark.parametrize(
        "caret_enabled,suspended",
        [(False, False), (True, False), (True, True)],
    )
    def test_selection_commands_have_shifted_bindings_and_follow_setting(
        self,
        test_context: OrcaTestContext,
        selection_enabled: bool,
        caret_enabled: bool,
        suspended: bool,
    ) -> None:
        """Selection shortcuts activate when text selection and caret navigation are enabled."""

        essential_modules = self._setup_dependencies(test_context)
        keybindings = essential_modules["orca.keybindings"]
        keybindings.SHIFT_MODIFIER_MASK = 1
        keybindings.CTRL_SHIFT_MODIFIER_MASK = 3
        keybindings.KeyBinding.side_effect = lambda key, modifiers: (key, modifiers)
        from orca import gsettings_registry
        from orca.caret_navigator import CaretNavigator
        from orca.caret_navigator_settings import CaretNavigationSettings

        navigator = CaretNavigator()
        gsettings_registry.get_registry().set_runtime_value(
            "caret-navigation", CaretNavigationSettings.KEY_SELECTION_ENABLED, selection_enabled
        )
        test_context.patch_object(navigator, "get_is_enabled", return_value=caret_enabled)
        navigator._suspended = suspended
        commands = {
            command.get_name(): command
            for command in navigator._get_commands()
            if command.get_name().startswith("select_")
        }
        expected_bindings = {
            "select_next_character": ("Right", 1),
            "select_previous_character": ("Left", 1),
            "select_next_word": ("Right", 3),
            "select_previous_word": ("Left", 3),
            "select_next_line": ("Down", 1),
            "select_previous_line": ("Up", 1),
            "select_start_of_file": ("Home", 3),
            "select_end_of_file": ("End", 3),
            "select_start_of_line": ("Home", 1),
            "select_end_of_line": ("End", 1),
        }

        assert set(commands) == set(expected_bindings)
        for name, binding in expected_bindings.items():
            assert commands[name].get_default_keybinding(True) == binding
            assert commands[name].get_group_label() == "Caret navigation"
            assert commands[name].get_activation_group() == "caret-selection"
            assert commands[name].is_enabled() is (
                selection_enabled and caret_enabled and not suspended
            )

    def test_get_end_of_file_keeps_native_text_object(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test native text is not replaced by its container at the end of the file."""

        self._setup_dependencies(test_context)
        from orca.caret_navigator import AXObject, AXText, AXUtilities, CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_script.utilities.in_document_content.return_value = False
        test_context.patch_object(
            AXUtilities, "get_embedded_document_frame_for_object", return_value=None
        )
        test_context.patch_object(navigator, "_get_root_object", return_value="text")
        test_context.patch_object(AXObject, "supports_text", return_value=True)
        find_deepest = test_context.patch_object(
            AXUtilities,
            "find_deepest_descendant",
            return_value="panel",
        )
        test_context.patch_object(
            AXUtilities,
            "is_ancestor",
            side_effect=lambda obj, root, _same: obj == root,
        )
        test_context.patch_object(AXUtilities, "is_web_element", return_value=False)
        get_parent = test_context.patch_object(AXObject, "get_parent", return_value="scroll pane")
        test_context.patch_object(AXText, "get_character_count", return_value=34)

        assert navigator._get_end_of_file(mock_script, "text") == ("text", 34)
        find_deepest.assert_not_called()
        mock_script.utilities.in_document_content.assert_called_once_with("text")
        get_parent.assert_not_called()

    def test_next_line_rejects_invalid_destination(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test a malformed next-line result cannot invalidate the reading position."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.caret_navigator import AXObject, CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        current_obj = test_context.Mock()
        current_line = [(current_obj, 0, 10, "Last line.")]
        manager = essential_modules["focus_manager_instance"]
        manager.resolve_caret_position.return_value = (None, current_obj, 10)
        mock_script.utilities.get_line_contents_at_offset.return_value = current_line
        mock_script.utilities.get_next_line_contents.return_value = [(None, 0, 0, "")]
        test_context.patch_object(
            AXObject,
            "supports_text",
            side_effect=lambda obj: obj is current_obj,
        )
        test_context.patch_object(navigator, "_get_root_object", return_value=None)

        assert navigator.next_line(mock_script, mock_event) is False
        mock_script.utilities.set_caret_position.assert_not_called()
        presenter = essential_modules["orca.presentation_manager"].get_manager()
        presenter.interrupt_presentation.assert_not_called()
        presenter.present_contents.assert_not_called()

    def test_next_line_does_not_move_to_ui_control(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test next-line navigation does not move into a neighboring UI control."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.caret_navigator import CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        manager = essential_modules["focus_manager_instance"]
        manager.resolve_caret_position.return_value = (None, "text", 26)
        mock_script.utilities.get_line_contents_at_offset.return_value = [
            ("text", 26, 34, "The end."),
        ]
        mock_script.utilities.get_next_line_contents.return_value = [
            ("scrollbar", 0, 0, ""),
        ]
        is_navigable = test_context.patch_object(
            navigator,
            "_is_navigable_object",
            return_value=False,
        )
        test_context.patch_object(
            navigator,
            "_get_end_of_file",
            return_value=("other text", 34),
        )
        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.interrupt_presentation.reset_mock()

        assert navigator.next_line(mock_script, mock_event) is False
        is_navigable.assert_called_once_with(mock_script, "scrollbar")
        mock_script.utilities.set_caret_position.assert_not_called()
        pres_manager.interrupt_presentation.assert_not_called()
        assert navigator._last_input_event is None

    def test_select_next_line_moves_to_end_when_next_contents_are_outside_document(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test line selection includes the final line before an adjacent UI control."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import CaretNavigator
        from orca.enums import CaretSetReason

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        current_line = [("text", 26, 34, "The end.")]
        manager.resolve_caret_position.return_value = (None, "text", 26)
        mock_script.utilities.get_line_contents_at_offset.return_value = current_line
        mock_script.utilities.get_next_line_contents.return_value = [("scrollbar", 0, 0, "")]
        test_context.patch_object(
            navigator,
            "_is_navigable_object",
            side_effect=lambda _script, obj: obj == "text",
        )
        test_context.patch_object(
            navigator,
            "_get_end_of_file",
            return_value=("text", 34),
        )

        assert navigator._move_to_next_line(
            mock_script,
            mock_event,
            notify_user=False,
            caret_set_reason=CaretSetReason.TEXT_SELECTION_BY_LINE,
        )
        mock_script.utilities.set_caret_position.assert_called_once_with(
            "text",
            34,
            root=None,
            reason=CaretSetReason.TEXT_SELECTION_BY_LINE,
        )

    def test_end_of_file_retries_invalid_line_range(self, test_context: OrcaTestContext) -> None:
        """Test end-of-file retries at the preceding offset after an invalid line range."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.ax_text import AXText
        from orca.caret_navigator import CaretNavigator
        from orca.enums import CaretSetReason

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        manager.resolve_caret_position.return_value = test_context.Mock(obj="source", offset=12)
        mock_script.utilities.get_line_contents_at_offset.side_effect = [
            [("destination", -2, -1, "")],
            [("destination", 26, 34, "The end.")],
        ]
        test_context.patch_object(navigator, "_get_end_of_file", return_value=("destination", 34))
        test_context.patch_object(AXText, "get_character_count", return_value=34)
        set_caret_position = test_context.patch_object(navigator, "_set_caret_position")

        assert navigator.end_of_file(mock_script, mock_event, notify_user=False) is True
        assert mock_script.utilities.get_line_contents_at_offset.call_args_list == [
            call("destination", 34),
            call("destination", 33),
        ]
        set_caret_position.assert_called_once_with(
            mock_script,
            "destination",
            34,
            reason=CaretSetReason.CARET_NAVIGATION,
        )

    @pytest.mark.parametrize(
        "script_is_active,expected_result",
        [
            pytest.param(True, True, id="script_is_active"),
            pytest.param(False, False, id="script_is_not_active"),
        ],
    )
    def test_is_active_script(
        self,
        test_context: OrcaTestContext,
        script_is_active: bool,
        expected_result: bool,
    ) -> None:
        """Test _is_active_script method with active and non-active scripts."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_active_script = test_context.Mock()

        script_manager_mock = essential_modules["orca.script_manager"]
        manager_instance = test_context.Mock()
        script_manager_mock.get_manager.return_value = manager_instance

        if script_is_active:
            manager_instance.get_active_script.return_value = mock_script
        else:
            manager_instance.get_active_script.return_value = mock_active_script

        result = navigator._is_active_script(mock_script)
        assert result == expected_result

    def test_set_is_enabled_no_change(self, test_context: OrcaTestContext) -> None:
        """Test set_is_enabled still calls set_group_enabled even if value unchanged."""

        essential_modules = self._setup_dependencies(test_context)
        mock_cmd_mgr = test_context.Mock()
        essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()
        result = navigator.set_is_enabled(True)
        assert result is True
        assert mock_cmd_mgr.set_group_enabled.call_args_list == [
            call("Caret navigation", enabled=True),
            call("caret-selection", enabled=False),
        ]

    def test_set_is_enabled_no_active_script(self, test_context: OrcaTestContext) -> None:
        """Test set_is_enabled updates state even with no active script."""

        essential_modules = self._setup_dependencies(test_context)
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_runtime_value("caret-navigation", "enabled", False)
        essential_modules[
            "orca.script_manager"
        ].get_manager.return_value.get_active_script.return_value = None
        mock_cmd_mgr = test_context.Mock()
        essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()

        result = navigator.set_is_enabled(True)
        assert result is True
        assert mock_cmd_mgr.set_group_enabled.call_args_list == [
            call("Caret navigation", enabled=True),
            call("caret-selection", enabled=False),
        ]

    def test_set_selection_enabled_updates_setting_and_command_group(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test enabling text selection enables its commands when caret navigation is active."""

        essential_modules = self._setup_dependencies(test_context)
        mock_cmd_mgr = test_context.Mock()
        mock_cmd_mgr.is_group_enabled.return_value = True
        essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
        from orca.caret_navigator import CaretNavigator

        navigator = CaretNavigator()
        assert navigator.set_selection_enabled(True) is True
        assert navigator.get_selection_enabled() is True
        mock_cmd_mgr.set_group_enabled.assert_called_once_with("caret-selection", enabled=True)
        assert navigator.set_selection_enabled(False) is True
        assert navigator.get_selection_enabled() is False
        mock_cmd_mgr.set_group_enabled.assert_called_with("caret-selection", enabled=False)

    def test_set_enabled_for_script(self, test_context: OrcaTestContext) -> None:
        """A disabled caret navigation preference keeps both command groups disabled."""

        essential_modules = self._setup_dependencies(test_context)
        mock_script = test_context.Mock()
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_runtime_value("caret-navigation", "enabled", False)
        essential_modules[
            "orca.script_manager"
        ].get_manager.return_value.get_active_script.return_value = mock_script
        mock_cmd_mgr = test_context.Mock()
        essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()
        test_context.patch_object(navigator, "_is_active_script", return_value=True)

        navigator.set_enabled_for_script(mock_script, enabled=True)
        assert mock_cmd_mgr.set_group_enabled.call_args_list == [
            call("Caret navigation", enabled=False),
            call("caret-selection", enabled=False),
        ]

    def test_set_enabled_for_script_inactive_script(self, test_context: OrcaTestContext) -> None:
        """Test set_enabled_for_script doesn't call set_group_enabled for inactive script."""

        essential_modules = self._setup_dependencies(test_context)
        mock_script = test_context.Mock()
        mock_cmd_mgr = test_context.Mock()
        essential_modules["orca.command_manager"].get_manager.return_value = mock_cmd_mgr
        from orca.caret_navigator import CaretNavigator  # pylint: disable=import-outside-toplevel

        navigator = CaretNavigator()
        test_context.patch_object(navigator, "_is_active_script", return_value=False)

        navigator.set_enabled_for_script(mock_script, enabled=True)
        mock_cmd_mgr.set_group_enabled.assert_not_called()

    def test_selection_through_embedded_object_ends_after_its_character(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test forward selection through an image ends after its character in the parent."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import AXUtilities, CaretNavigator, text_selection_manager

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        heading = test_context.Mock()
        image = test_context.Mock()
        link = test_context.Mock()
        document = test_context.Mock()
        selection_manager = text_selection_manager.get_manager()
        manager.resolve_caret_position.side_effect = [
            (None, heading, 29),
            (None, image, 0),
        ]
        mock_script.utilities.active_document.return_value = document
        get_selection_point = test_context.patch_object(
            AXUtilities,
            "get_text_selection_endpoint_for_reading_position",
            side_effect=[(heading, 29), (link, 1)],
        )
        test_context.patch_object(
            AXUtilities,
            "get_selected_text",
            return_value=("selected heading", 0, 29),
        )
        test_context.patch_object(
            AXUtilities,
            "get_document_text_selection_endpoints",
            return_value=((heading, 0), (heading, 29)),
        )
        set_document_selection = test_context.patch_object(
            AXUtilities,
            "set_document_text_selection_endpoints",
            return_value=True,
        )
        move = test_context.Mock(return_value=True)

        assert (
            navigator._select_with_command(
                mock_script,
                mock_event,
                notify_user=False,
                command=move,
                selection_forward=True,
            )
            is True
        )

        set_document_selection.assert_called_once_with(
            document,
            heading,
            0,
            link,
            1,
        )
        assert get_selection_point.call_args_list == [
            call(heading, 29, after_embedded_object=False),
            call(image, 0, after_embedded_object=True),
        ]
        command = selection_manager.get_current_selection_command()
        assert command is not None
        assert command.get_objects() == (image,)
        assert not command.should_notify_user()

    def test_selection_continues_from_embedded_object(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test selection can continue when the Orca caret is on a non-text object."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import AXUtilities, CaretNavigator, text_selection_manager

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        heading = test_context.Mock()
        image = test_context.Mock()
        link = test_context.Mock()
        paragraph = test_context.Mock()
        document = test_context.Mock()
        selection_manager = text_selection_manager.get_manager()
        manager.resolve_caret_position.side_effect = [
            (None, image, 0),
            (None, paragraph, 12),
        ]
        mock_script.utilities.active_document.return_value = document
        get_selection_point = test_context.patch_object(
            AXUtilities,
            "get_text_selection_endpoint_for_reading_position",
            side_effect=[(link, 0), (paragraph, 12)],
        )
        test_context.patch_object(
            AXUtilities,
            "get_selected_text",
            return_value=("embedded object", 0, 1),
        )
        test_context.patch_object(
            AXUtilities,
            "get_document_text_selection_endpoints",
            return_value=((heading, 0), (link, 0)),
        )
        test_context.patch_object(
            AXUtilities,
            "get_selection_anchor_offset",
            return_value=1,
        )
        test_context.patch_object(
            AXUtilities,
            "text_selection_positions_are_equivalent",
            side_effect=[False, True],
        )
        set_document_selection = test_context.patch_object(
            AXUtilities,
            "set_document_text_selection_endpoints",
            return_value=True,
        )
        move = test_context.Mock(return_value=True)

        assert (
            navigator._select_with_command(
                mock_script,
                mock_event,
                notify_user=False,
                command=move,
                selection_forward=True,
            )
            is True
        )

        move.assert_called_once_with(mock_script, mock_event, notify_user=False)
        set_document_selection.assert_called_once_with(
            document,
            heading,
            0,
            paragraph,
            12,
        )
        assert get_selection_point.call_args_list == [
            call(image, 0, after_embedded_object=False),
            call(paragraph, 12, after_embedded_object=True),
        ]
        command = selection_manager.get_current_selection_command()
        assert command is not None
        assert command.get_objects() == (paragraph,)
        assert not command.should_notify_user()

    def test_selection_preserves_anchor_when_reported_range_omits_newline(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test a newline omitted from the reported range does not replace the anchor."""

        manager = self._setup_dependencies(test_context)["focus_manager_instance"]
        from orca.caret_navigator import AXObject, AXUtilities, CaretNavigator

        navigator = CaretNavigator()
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        mock_obj = test_context.Mock()
        manager.resolve_caret_position.side_effect = [
            (None, mock_obj, 13),
            (None, mock_obj, 26),
        ]
        test_context.patch_object(AXObject, "supports_text", return_value=True)
        mock_script.utilities.in_document_content.return_value = False
        test_context.patch_object(
            AXUtilities,
            "get_selected_text",
            return_value=("Hello world.", 0, 12),
        )
        test_context.patch_object(
            AXUtilities,
            "get_selection_anchor_offset",
            return_value=0,
        )
        set_selected_text = test_context.patch_object(AXUtilities, "set_selected_text")
        move = test_context.Mock(return_value=True)

        assert (
            navigator._select_with_command(
                mock_script,
                mock_event,
                notify_user=False,
                command=move,
                selection_forward=True,
            )
            is True
        )
        move.assert_called_once_with(mock_script, mock_event, notify_user=False)
        set_selected_text.assert_called_once_with(mock_obj, 0, 26)

    def test_successful_navigation_emits_region_changed(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test successful caret navigation emits region_changed with CARET_NAVIGATOR mode."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.caret_navigator import AXUtilities, CaretNavigator

        ax_object_mock = essential_modules["orca.ax_object"]
        ax_object_mock.AXObject.supports_text.side_effect = lambda obj: obj is not None
        ax_object_mock.AXObject.is_valid.side_effect = lambda obj: obj is not None
        ax_object_mock.AXObject.is_ancestor.side_effect = lambda obj, root, same: (
            obj is not None and root is not None
        )

        focus_manager_mock = essential_modules["orca.focus_manager"]
        manager_instance = test_context.Mock()
        focus_manager_mock.get_manager.return_value = manager_instance

        navigator = CaretNavigator()
        get_root = test_context.patch_object(navigator, "_get_root_object", return_value=None)
        mock_script = test_context.Mock()
        mock_event = test_context.Mock()
        mock_obj = test_context.Mock()

        manager_instance.resolve_caret_position.return_value = (None, mock_obj, 9)
        mock_script.utilities.next_context.return_value = (mock_obj, 10)
        test_context.patch_object(AXUtilities, "get_selected_text", return_value=("", 0, 0))

        result = navigator.next_character(mock_script, mock_event)

        assert result is True
        get_root.assert_called_once_with(mock_script)
        manager_instance.emit_region_changed.assert_called()
        call_kwargs = manager_instance.emit_region_changed.call_args
        assert call_kwargs.kwargs.get("mode") == ActivePresentationMode.CARET_NAVIGATOR
