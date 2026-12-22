# Unit tests for script_manager.py methods.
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

"""Tests script name resolution, loading failures, and cache management."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from orca.script_manager import ScriptManager

    from .orca_test_context import OrcaTestContext


@pytest.fixture(name="manager")
def _manager(test_context: OrcaTestContext) -> ScriptManager:
    """Uses Orca's application and toolkit lists."""

    dependencies = (
        "orca.ax_object",
        "orca.ax_utilities",
        "orca.command_manager",
        "orca.document_presenter",
        "orca.focus_manager",
        "orca.gsettings_registry",
        "orca.scripts.default",
        "orca.scripts.sleepmode",
        "orca.sleep_mode_manager",
        "orca.speech_manager",
    )
    test_context.patch_modules({name: test_context.Mock() for name in dependencies})
    from orca.script_manager import ScriptManager

    return ScriptManager()


@pytest.mark.unit
class TestScriptManager:
    """Tests the script manager."""

    @pytest.mark.parametrize(
        "name, expected",
        [
            ("thunderbird", "Thunderbird"),
            ("gecko", "Gecko"),
            ("mate-notification-daemon", "notification-daemon"),
            ("test-app.py", "test-app"),
            ("soffice.bin", "soffice"),
            ("org.gnome.TestApp", "TestApp"),
            ("com.example.TestApp", "TestApp"),
        ],
    )
    def test_module_name(
        self, manager: ScriptManager, test_context: OrcaTestContext, name: str, expected: str
    ) -> None:
        """Resolves aliases, executable names, and application IDs to script names."""

        test_context.patch("orca.script_manager.AXObject.get_name", return_value=name)
        assert manager.get_module_name(test_context.Mock()) == expected

    def test_unreadable_module(self, manager: ScriptManager, test_context: OrcaTestContext) -> None:
        """An unreadable script module does not prevent fallback."""

        loader = test_context.patch("orca.script_manager.importlib")
        loader.import_module.side_effect = OSError("Permission denied")
        assert manager._new_named_script(test_context.Mock(), "test") is None

    def test_broken_constructor(
        self, manager: ScriptManager, test_context: OrcaTestContext
    ) -> None:
        """A script that fails to initialize does not prevent fallback."""

        loader = test_context.patch("orca.script_manager.importlib")
        loader.import_module.return_value.Script.side_effect = AttributeError
        assert manager._new_named_script(test_context.Mock(), "test") is None

    def test_fallback_to_default(
        self, manager: ScriptManager, test_context: OrcaTestContext
    ) -> None:
        """Reuses the default script if application script creation fails."""

        test_context.patch("orca.script_manager.AXUtilities.is_terminal", return_value=False)
        test_context.patch("orca.script_manager.AXObject.get_attribute", return_value=None)
        sleep_manager = test_context.patch("orca.script_manager.sleep_mode_manager.get_manager")
        sleep_manager.return_value.is_active_for_app.return_value = False
        test_context.patch_object(manager, "_create_script", side_effect=KeyError)
        default = test_context.Mock()
        manager._default_script = default
        assert manager.get_script(test_context.Mock()) is default

    def test_sleep_mode_script(self, manager: ScriptManager, test_context: OrcaTestContext) -> None:
        """Creates only one sleep mode script per application."""

        constructor = test_context.patch("orca.script_manager.sleepmode.Script")
        app = test_context.Mock()
        first = manager.get_or_create_sleep_mode_script(app)
        assert manager.get_or_create_sleep_mode_script(app) is first
        constructor.assert_called_once_with(app)

    def test_reclaim_scripts(self, manager: ScriptManager, test_context: OrcaTestContext) -> None:
        """Drops all scripts for closed applications and keeps those for running ones."""

        presenter = test_context.patch("orca.script_manager.document_presenter.get_presenter")
        running = test_context.Mock()
        closed = test_context.Mock()
        default_only = test_context.Mock()
        test_context.patch(
            "orca.script_manager.AXUtilities.is_application_in_desktop",
            side_effect=lambda app: app is running,
        )
        manager._app_scripts = {app: test_context.Mock() for app in (running, closed, default_only)}
        manager._toolkit_scripts[closed] = {"Qt": test_context.Mock()}
        manager._custom_scripts[closed] = {"terminal": test_context.Mock()}
        manager.get_or_create_sleep_mode_script(closed)

        manager.reclaim_scripts()

        cleared = presenter.return_value.clear_state_for_app.call_args_list
        assert {call.args[0] for call in cleared} == {closed, default_only}
        assert list(manager._app_scripts) == [running]
        assert closed not in manager._toolkit_scripts
        assert closed not in manager._custom_scripts
        assert closed not in manager._sleep_mode_scripts
