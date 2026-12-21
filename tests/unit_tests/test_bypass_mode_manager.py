# Unit tests for bypass_mode_manager.py methods.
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
# pylint: disable=no-member

"""Unit tests for bypass_mode_manager.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestBypassModeManager:
    """Test BypassModeManager class methods."""

    def test_toggle_without_event(self, test_context: OrcaTestContext) -> None:
        """Bypass silently suspends and restores commands and Orca modifiers."""

        modules = test_context.setup_shared_dependencies(
            ["orca.command_manager", "orca.orca_modifier_manager", "orca.presentation_manager"]
        )
        from orca.bypass_mode_manager import BypassModeManager

        manager = BypassModeManager()
        script = test_context.Mock()
        commands = modules["orca.command_manager"].get_manager()
        modifiers = modules["orca.orca_modifier_manager"].get_manager()

        manager.toggle_enabled(script)
        commands.set_all_suspended.assert_called_once_with(
            suspended=True, exceptions=frozenset({"bypass_mode_toggle"})
        )
        modifiers.unset_orca_modifiers.assert_called_once()

        manager.toggle_enabled(script)
        commands.set_all_suspended.assert_called_with(suspended=False)
        modifiers.refresh_orca_modifiers.assert_called_once()
        modules["orca.presentation_manager"].get_manager().present_message.assert_not_called()
