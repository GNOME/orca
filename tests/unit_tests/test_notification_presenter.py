# Unit tests for notification_presenter.py methods.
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
# pylint: disable=too-many-lines

"""Unit tests for notification_presenter.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestNotificationPresenter:
    """Test NotificationPresenter class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, MagicMock]:
        """Returns all dependencies needed for NotificationPresenter testing."""

        additional_modules = [
            "gi",
            "gi.repository",
            "gi.repository.Atspi",
            "gi.repository.GObject",
            "gi.repository.Gtk",
            "orca.braille_presenter",
            "orca.presentation_manager",
        ]
        essential_modules = test_context.setup_shared_dependencies(additional_modules)

        gi_mock = essential_modules["gi"]
        gi_mock.require_version = test_context.Mock()

        gobject_mock = essential_modules["gi.repository.GObject"]
        gobject_mock.TYPE_STRING = str

        gtk_mock = essential_modules["gi.repository.Gtk"]

        gtk_mock.DialogFlags = test_context.Mock()
        gtk_mock.DialogFlags.MODAL = 1
        gtk_mock.ResponseType = test_context.Mock()
        gtk_mock.ResponseType.APPLY = -10
        gtk_mock.ResponseType.CLOSE = -7
        gtk_mock.STOCK_CLEAR = "gtk-clear"
        gtk_mock.STOCK_CLOSE = "gtk-close"

        dialog_mock = test_context.Mock()
        dialog_mock.set_default_size = test_context.Mock()
        dialog_mock.get_content_area = test_context.Mock()
        dialog_mock.connect = test_context.Mock()
        dialog_mock.show_all = test_context.Mock()
        dialog_mock.present_with_time = test_context.Mock()
        dialog_mock.destroy = test_context.Mock()

        content_area_mock = test_context.Mock()
        content_area_mock.add = test_context.Mock()
        dialog_mock.get_content_area.return_value = content_area_mock

        grid_mock = test_context.Mock()
        scrolled_window_mock = test_context.Mock()
        scrolled_window_mock.add = test_context.Mock()

        tree_view_mock = test_context.Mock()
        tree_view_mock.set_hexpand = test_context.Mock()
        tree_view_mock.set_vexpand = test_context.Mock()
        tree_view_mock.append_column = test_context.Mock()
        tree_view_mock.set_model = test_context.Mock()

        cell_renderer_mock = test_context.Mock()
        tree_column_mock = test_context.Mock()
        tree_column_mock.set_sort_column_id = test_context.Mock()

        list_store_mock = test_context.Mock()
        list_store_mock.append = test_context.Mock(return_value="mock_iter")
        list_store_mock.set_value = test_context.Mock()
        list_store_mock.clear = test_context.Mock()

        gtk_mock.Dialog = test_context.Mock(return_value=dialog_mock)
        gtk_mock.Grid = test_context.Mock(return_value=grid_mock)
        gtk_mock.ScrolledWindow = test_context.Mock(return_value=scrolled_window_mock)
        gtk_mock.TreeView = test_context.Mock(return_value=tree_view_mock)
        gtk_mock.CellRendererText = test_context.Mock(return_value=cell_renderer_mock)
        gtk_mock.TreeViewColumn = test_context.Mock(return_value=tree_column_mock)
        gtk_mock.ListStore = test_context.Mock(return_value=list_store_mock)

        cmdnames_mock = essential_modules["orca.cmdnames"]
        cmdnames_mock.NOTIFICATION_MESSAGES_LAST = "presentLastNotification"
        cmdnames_mock.NOTIFICATION_MESSAGES_NEXT = "presentNextNotification"
        cmdnames_mock.NOTIFICATION_MESSAGES_PREVIOUS = "presentPreviousNotification"
        cmdnames_mock.NOTIFICATION_MESSAGES_LIST = "showNotificationsList"

        dbus_service_mock = essential_modules["orca.dbus_service"]
        controller_mock = test_context.Mock()
        controller_mock.register_decorated_module = test_context.Mock()
        dbus_service_mock.get_remote_controller = test_context.Mock(return_value=controller_mock)
        dbus_service_mock.command = lambda func: func

        debug_mock = essential_modules["orca.debug"]
        debug_mock.LEVEL_INFO = 800

        guilabels_mock = essential_modules["orca.guilabels"]
        guilabels_mock.notifications_count = test_context.Mock(return_value="Notifications (2)")
        guilabels_mock.NOTIFICATIONS_COLUMN_HEADER = "Message"
        guilabels_mock.NOTIFICATIONS_RECEIVED_TIME = "Time"

        input_event_mock = essential_modules["orca.input_event"]
        input_event_handler_class = test_context.Mock()
        input_event_handler_instance = test_context.Mock()
        input_event_handler_class.return_value = input_event_handler_instance
        input_event_mock.InputEventHandler = input_event_handler_class
        input_event_mock.InputEvent = test_context.mocker.MagicMock

        keybindings_mock = essential_modules["orca.keybindings"]

        def create_keybindings_instance():
            instance = test_context.Mock()
            instance.is_empty = test_context.Mock(return_value=True)
            instance.remove_key_grabs = test_context.Mock()
            instance.add = test_context.Mock()
            return instance

        keybindings_mock.KeyBindings = test_context.Mock(side_effect=create_keybindings_instance)
        keybinding_instance = test_context.Mock()
        keybindings_mock.KeyBinding = test_context.Mock(return_value=keybinding_instance)
        keybindings_mock.DEFAULT_MODIFIER_MASK = 1
        keybindings_mock.NO_MODIFIER_MASK = 0

        messages_mock = essential_modules["orca.messages"]
        messages_mock.NOTIFICATION_NO_MESSAGES = "No notification messages"
        messages_mock.NOTIFICATION_LIST_TOP = "Beginning of notification list"
        messages_mock.NOTIFICATION_LIST_BOTTOM = "End of notification list"
        messages_mock.seconds_ago = lambda x: f"{x} seconds ago"
        messages_mock.minutes_ago = lambda x: f"{x} minutes ago"
        messages_mock.hours_ago = lambda x: f"{x} hours ago"
        messages_mock.days_ago = lambda x: f"{x} days ago"

        essential_modules["dialog"] = dialog_mock
        essential_modules["list_store"] = list_store_mock
        essential_modules["tree_view"] = tree_view_mock

        return essential_modules

    def test_save_notification_basic(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.save_notification."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        test_message = "Test notification message"
        test_context.patch("time.time", return_value=1234567890)
        presenter.save_notification(test_message)

        assert len(presenter._notifications) == 1
        message, timestamp = presenter._notifications[0]
        assert message == test_message
        assert timestamp == 1234567890

    def test_save_notification_max_size_limit(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.save_notification respects max size limit."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        presenter._max_size = 3

        test_context.patch("time.time", return_value=1234567890)
        presenter.save_notification("Message 1")
        presenter.save_notification("Message 2")
        presenter.save_notification("Message 3")
        presenter.save_notification("Message 4")

        assert len(presenter._notifications) == 3
        messages = [msg for msg, _ in presenter._notifications]
        assert messages == ["Message 2", "Message 3", "Message 4"]

    def test_clear_list(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.clear_list."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        presenter._notifications = [("Test 1", 123.0), ("Test 2", 456.0)]
        presenter._current_index = -2
        presenter.clear_list()

        assert presenter._notifications == []
        assert presenter._current_index == -1

    def test_setup_commands(self, test_context: OrcaTestContext) -> None:
        """Test that commands are registered with CommandManager during setup."""

        self._setup_dependencies(test_context)
        from orca import command_manager
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        presenter.set_up_commands()
        cmd_manager = command_manager.get_manager()

        expected_commands = [
            "present_last_notification",
            "present_next_notification",
            "present_previous_notification",
            "show_notification_list",
        ]
        for command_name in expected_commands:
            assert cmd_manager.get_keyboard_command(command_name) is not None

    @pytest.mark.parametrize(
        "time_diff, expected_result",
        [
            pytest.param(1.4, "1 seconds ago", id="one_second"),
            pytest.param(30, "30 seconds ago", id="thirty_seconds"),
            pytest.param(59.6, "1 minutes ago", id="almost_one_minute"),
            pytest.param(90, "2 minutes ago", id="ninety_seconds"),
            pytest.param(1800, "30 minutes ago", id="thirty_minutes"),
            pytest.param(3570, "1 hours ago", id="almost_one_hour"),
            pytest.param(7200, "2 hours ago", id="two_hours"),
            pytest.param(86100, "1 days ago", id="almost_one_day"),
            pytest.param(90000, "1 days ago", id="one_day"),
        ],
    )
    def test_timestamp_to_string(self, test_context, time_diff, expected_result) -> None:
        """Test NotificationPresenter._timestamp_to_string."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        current_time = 1234567890
        test_timestamp = current_time - time_diff
        test_context.patch("time.time", return_value=current_time)
        result = presenter._timestamp_to_string(test_timestamp)
        assert result == expected_result

    def test_present_last_notification_no_messages(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_last_notification with no messages."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        result = presenter.present_last_notification(mock_script, None, True)

        assert result is True
        pres_manager.present_message.assert_called_once_with("No notification messages")

    def test_present_last_notification_with_messages(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_last_notification with messages."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890
        test_message = "Last notification"

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification(test_message)

        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        test_context.patch("time.time", return_value=current_time)
        result = presenter.present_last_notification(mock_script, None, True)

        assert result is True
        pres_manager.present_message.assert_called_once_with(f"{test_message} 1 minutes ago")
        assert presenter._current_index == -1

    def test_present_last_notification_no_notify(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_last_notification with notify_user=False."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        result = presenter.present_last_notification(mock_script, None, False)

        assert result is True
        pres_manager.present_message.assert_not_called()

    def test_present_previous_notification_no_messages(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_previous_notification with no messages."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        result = presenter.present_previous_notification(mock_script, None, True)

        assert result is True
        pres_manager.present_message.assert_called_once_with("No notification messages")

    def test_present_previous_notification_at_top(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_previous_notification at list top."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")
        presenter.save_notification("Message 2")
        presenter._current_index = 0
        test_context.patch("time.time", return_value=current_time)
        pres_manager.present_message.reset_mock()
        result = presenter.present_previous_notification(mock_script, None, True)

        assert result is True
        assert pres_manager.present_message.call_count == 2
        pres_manager.present_message.assert_any_call("Beginning of notification list")
        pres_manager.present_message.assert_any_call("Message 1 1 minutes ago")

    def test_present_previous_notification_normal_navigation(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test NotificationPresenter.present_previous_notification normal navigation."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")
        presenter.save_notification("Message 2")
        presenter._current_index = -1
        test_context.patch("time.time", return_value=current_time)
        pres_manager.present_message.reset_mock()
        result = presenter.present_previous_notification(mock_script, None, True)

        assert result is True
        assert presenter._current_index == -2
        pres_manager.present_message.assert_called_once_with("Message 1 1 minutes ago")

    @pytest.mark.parametrize(
        "method_name,start_index",
        [
            pytest.param("present_previous_notification", -1, id="previous_index_error"),
            pytest.param("present_next_notification", 0, id="next_index_error"),
        ],
    )
    def test_navigation_index_error(
        self,
        test_context: OrcaTestContext,
        method_name,
        start_index,
    ) -> None:
        """Test notification navigation methods handle IndexError scenarios."""
        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")
        presenter._current_index = start_index

        original_notifications = presenter._notifications.copy()
        presenter._notifications = []
        test_context.patch("time.time", return_value=current_time)
        pres_manager.present_message.reset_mock()

        method = getattr(presenter, method_name)
        result = method(mock_script, None, True)

        presenter._notifications = original_notifications
        assert result is True
        pres_manager.present_message.assert_called_with("No notification messages")

    def test_present_next_notification_no_messages(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_next_notification with no messages."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        result = presenter.present_next_notification(mock_script, None, True)

        assert result is True
        pres_manager.present_message.assert_called_once_with("No notification messages")

    def test_present_next_notification_at_bottom(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_next_notification at list bottom."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")
        presenter.save_notification("Message 2")
        presenter._current_index = -1
        test_context.patch("time.time", return_value=current_time)
        pres_manager.present_message.reset_mock()
        result = presenter.present_next_notification(mock_script, None, True)

        assert result is True
        assert pres_manager.present_message.call_count == 2
        pres_manager.present_message.assert_any_call("End of notification list")
        pres_manager.present_message.assert_any_call("Message 2 1 minutes ago")

    def test_present_next_notification_normal_navigation(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test NotificationPresenter.present_next_notification normal navigation."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")
        presenter.save_notification("Message 2")
        presenter._current_index = -2
        test_context.patch("time.time", return_value=current_time)
        pres_manager.present_message.reset_mock()
        result = presenter.present_next_notification(mock_script, None, True)

        assert result is True
        assert presenter._current_index == -1
        pres_manager.present_message.assert_called_once_with("Message 2 1 minutes ago")

    def test_show_notification_list_no_messages(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.show_notification_list with no messages."""

        deps = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        pres_manager = deps["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        result = presenter.show_notification_list(mock_script, None, True)

        assert result is True
        pres_manager.present_message.assert_called_once_with("No notification messages")

    def test_show_notification_list_existing_gui(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.show_notification_list with existing GUI."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        mock_script = test_context.Mock()
        mock_script.present_message = test_context.Mock()
        presenter = NotificationPresenter()
        current_time = 1234567890

        test_context.patch("time.time", return_value=current_time - 60)
        presenter.save_notification("Message 1")

        mock_gui = test_context.Mock()
        mock_gui.show_gui = test_context.Mock()
        presenter._gui = mock_gui
        test_context.patch("time.time", return_value=current_time)
        result = presenter.show_notification_list(mock_script, None, True)

        assert result is True
        assert presenter._gui is mock_gui
        mock_gui.show_gui.assert_called_once()

    def test_on_dialog_destroyed(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.on_dialog_destroyed."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        mock_dialog = test_context.Mock()
        presenter._gui = test_context.Mock()
        presenter.on_dialog_destroyed(mock_dialog)

        assert presenter._gui is None
