# Unit tests for sleep_mode_manager.py methods.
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
# pylint: disable=too-many-locals

"""Unit tests for sleep_mode_manager.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestSleepModeManager:
    """Test SleepModeManager class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, MagicMock]:
        """Isolate application lookup and script changes."""

        modules = test_context.setup_shared_dependencies(
            ["orca.ax_utilities", "orca.braille_presenter", "orca.presentation_manager"]
        )
        modules["orca.ax_object"].AXObject.get_name.return_value = "TestApp"
        modules["orca.ax_utilities"].AXUtilities.get_all_applications.return_value = []
        modules["orca.ax_utilities"].AXUtilities.get_process_id.return_value = 0
        modules["orca.messages"].SLEEP_MODE_ENABLED_FOR = "Sleep mode enabled for %s."
        modules["orca.messages"].SLEEP_MODE_DISABLED_FOR = "Sleep mode disabled for %s."
        return modules

    def test_is_active_for_app_with_persistent_list(self, test_context: OrcaTestContext) -> None:
        """Test is_active_for_app returns True for app on persistent sleep list."""

        self._setup_dependencies(test_context)
        from orca.sleep_mode_manager import SleepModeManager

        manager = SleepModeManager()
        mock_app = test_context.Mock(spec=Atspi.Accessible)

        # AXObject.get_name returns "TestApp" by default in our mock setup
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", ["TestApp"])

        result = manager.is_active_for_app(mock_app)
        assert result is True

        # Clean up
        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", [])

    def test_is_active_for_app_with_runtime_exception(self, test_context: OrcaTestContext) -> None:
        """Test is_active_for_app returns False when app has a runtime exception."""

        self._setup_dependencies(test_context)
        from orca import gsettings_registry
        from orca.sleep_mode_manager import SleepModeManager

        manager = SleepModeManager()
        mock_app = test_context.Mock(spec=Atspi.Accessible)

        # App is on persistent list but has a runtime exception
        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", ["TestApp"])
        manager._runtime_exceptions.add("TestApp")

        result = manager.is_active_for_app(mock_app)
        assert result is False

        # Clean up
        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", [])

    def test_on_app_deactivated_clears_exception(self, test_context: OrcaTestContext) -> None:
        """Test on_app_deactivated clears runtime exceptions."""

        self._setup_dependencies(test_context)
        from orca.sleep_mode_manager import SleepModeManager

        manager = SleepModeManager()
        mock_app = test_context.Mock(spec=Atspi.Accessible)
        manager._runtime_exceptions.add("TestApp")

        manager.on_app_deactivated(mock_app)
        assert "TestApp" not in manager._runtime_exceptions

    @pytest.mark.parametrize(
        "initially_active,notify_user,expected_message_contains",
        [
            pytest.param(False, True, "Sleep mode enabled for", id="enable_with_notification"),
            pytest.param(False, False, None, id="enable_without_notification"),
            pytest.param(True, True, "Sleep mode disabled for", id="disable_with_notification"),
            pytest.param(True, False, None, id="disable_without_notification"),
        ],
    )
    def test_toggle_sleep_mode_with_script_and_app(  # pylint: disable=too-many-branches
        self,
        test_context: OrcaTestContext,
        initially_active: bool,
        notify_user: bool,
        expected_message_contains: str | None,
    ) -> None:
        """Test SleepModeManager.toggle_sleep_mode with various scenarios."""

        essential_modules: dict[str, MagicMock] = self._setup_dependencies(test_context)
        from orca.sleep_mode_manager import SleepModeManager

        manager = SleepModeManager()
        mock_script = test_context.Mock()
        mock_app = test_context.Mock()
        mock_script.app = mock_app
        mock_event = test_context.Mock()
        app_hash = hash(mock_app)

        if initially_active:
            manager._apps.append(app_hash)

        script_manager_instance = essential_modules["orca.script_manager"].get_manager()

        if initially_active:
            new_script = test_context.Mock()
            script_manager_instance.get_script = test_context.Mock(return_value=new_script)
        else:
            sleep_script = test_context.Mock()
            script_manager_instance.get_or_create_sleep_mode_script = test_context.Mock(
                return_value=sleep_script,
            )

        test_context.patch(
            "orca.sleep_mode_manager.script_manager.get_manager",
            return_value=script_manager_instance,
        )

        pres_manager = essential_modules["orca.presentation_manager"].get_manager()
        pres_manager.present_message.reset_mock()
        result = manager.toggle_sleep_mode(mock_script, mock_event, notify_user=notify_user)
        assert result is True

        if initially_active:
            assert app_hash not in manager._apps
        else:
            assert app_hash in manager._apps

        if notify_user and expected_message_contains:
            if initially_active:
                pres_manager.present_message.assert_called_once()
                call_args = pres_manager.present_message.call_args[0][0]
                assert expected_message_contains in call_args
            else:
                pres_manager.speak_message.assert_called_once()
                call_args = pres_manager.speak_message.call_args[0][0]
                assert expected_message_contains in call_args
        elif not notify_user:
            pres_manager.present_message.assert_not_called()
            pres_manager.speak_message.assert_not_called()

        if initially_active:
            script_manager_instance.get_script.assert_called_with(mock_app)
            script_manager_instance.set_active_script.assert_called_with(
                new_script,
                "Sleep mode toggled off",
            )
        else:
            script_manager_instance.get_or_create_sleep_mode_script.assert_called_with(mock_app)
            script_manager_instance.set_active_script.assert_called_with(
                sleep_script,
                "Sleep mode toggled on",
            )

    def test_toggle_off_persistent_app_adds_exception(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test that toggling off a persistently-sleeping app adds a runtime exception."""

        essential_modules = self._setup_dependencies(test_context)
        from orca import gsettings_registry
        from orca.sleep_mode_manager import SleepModeManager

        manager = SleepModeManager()
        mock_script = test_context.Mock()
        mock_app = test_context.Mock()
        mock_script.app = mock_app

        # Put app on persistent list and in runtime list
        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", ["TestApp"])
        manager._apps.append(hash(mock_app))

        script_manager_instance = essential_modules["orca.script_manager"].get_manager()
        new_script = test_context.Mock()
        script_manager_instance.get_script = test_context.Mock(return_value=new_script)
        test_context.patch(
            "orca.sleep_mode_manager.script_manager.get_manager",
            return_value=script_manager_instance,
        )

        manager.toggle_sleep_mode(mock_script, notify_user=False)

        assert "TestApp" in manager._runtime_exceptions
        assert hash(mock_app) not in manager._apps

        # Clean up
        gsettings_registry.get_registry().set_runtime_value("sleep-mode", "apps", [])
