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

# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access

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
        """Provide predictable time units for notification ages."""

        modules = test_context.setup_shared_dependencies(
            ["orca.command_manager", "orca.presentation_manager"]
        )
        messages = modules["orca.messages"]
        messages.seconds_ago = lambda x: f"{x} seconds ago"
        messages.minutes_ago = lambda x: f"{x} minutes ago"
        messages.hours_ago = lambda x: f"{x} hours ago"
        messages.days_ago = lambda x: f"{x} days ago"
        return modules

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
    def test_timestamp_to_string(
        self, test_context: OrcaTestContext, time_diff: float, expected_result: str
    ) -> None:
        """Test NotificationPresenter._timestamp_to_string."""

        self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        presenter = NotificationPresenter()
        current_time = 1234567890
        test_timestamp = current_time - time_diff
        test_context.patch("time.time", return_value=current_time)
        result = presenter._timestamp_to_string(test_timestamp)
        assert result == expected_result

    def test_present_last_notification_no_notify(self, test_context: OrcaTestContext) -> None:
        """Test NotificationPresenter.present_last_notification with notify_user=False."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.notification_presenter import NotificationPresenter

        mock_script = test_context.Mock()
        presenter = NotificationPresenter()
        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        result = presenter.present_last_notification(mock_script, None, notify_user=False)

        assert result is True
        pres_manager.present_message.assert_not_called()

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
        result = presenter.show_notification_list(mock_script, None, notify_user=True)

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
