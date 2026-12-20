# Unit tests for object_navigator.py methods.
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

"""Unit tests for object_navigator.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestObjectNavigator:
    """Test ObjectNavigator class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, MagicMock]:
        """Keep activation and mouse clicks inside the test."""

        modules = test_context.setup_shared_dependencies(
            [
                "orca.command_manager",
                "orca.ax_event_synthesizer",
                "orca.ax_utilities",
                "orca.presentation_manager",
            ]
        )
        modules[
            "orca.ax_event_synthesizer"
        ].AXEventSynthesizer.try_all_clickable_actions.return_value = False
        return modules

    @pytest.mark.parametrize(
        "notify_user",
        [
            pytest.param(True, id="notify_user_true"),
            pytest.param(False, id="notify_user_false"),
        ],
    )
    def test_present_respects_notify_user_parameter(
        self,
        test_context: OrcaTestContext,
        notify_user: bool,
    ) -> None:
        """Test _present respects the notify_user parameter."""

        self._setup_dependencies(test_context)
        mock_script = test_context.Mock()
        mock_script.present_object = test_context.Mock()
        from orca.object_navigator import ObjectNavigator  # pylint: disable=import-outside-toplevel

        navigator = ObjectNavigator()
        navigator._navigator_focus = test_context.Mock()
        navigator._present(mock_script, notify_user=notify_user)
        if notify_user:
            mock_script.present_object.assert_called_once()
        else:
            mock_script.present_object.assert_not_called()

    @pytest.mark.parametrize("action_succeeds", [True, False])
    def test_perform_action_calls_synthesizer(
        self,
        test_context: OrcaTestContext,
        action_succeeds: bool,
    ) -> None:
        """Test activation preserves navigator focus when the locus has not changed."""

        essential_modules: dict[str, MagicMock] = self._setup_dependencies(test_context)
        mock_script = test_context.Mock()
        mock_obj = test_context.Mock()
        ax_event_synthesizer = essential_modules["orca.ax_event_synthesizer"].AXEventSynthesizer
        ax_event_synthesizer.try_all_clickable_actions.return_value = action_succeeds
        ax_event_synthesizer.click_object = test_context.Mock(return_value=True)
        focus_manager = essential_modules["orca.focus_manager"].get_manager.return_value
        locus = test_context.Mock()
        focus_manager.get_locus_of_focus.return_value = locus
        from orca.object_navigator import ObjectNavigator  # pylint: disable=import-outside-toplevel

        navigator = ObjectNavigator()
        navigator._last_locus_of_focus = locus
        navigator._navigator_focus = mock_obj
        result = navigator.perform_action(mock_script)
        assert result is True
        ax_event_synthesizer.try_all_clickable_actions.assert_called_once_with(mock_obj)
        if action_succeeds:
            ax_event_synthesizer.click_object.assert_not_called()
        else:
            ax_event_synthesizer.click_object.assert_called_once_with(mock_obj, 1)

    @pytest.mark.parametrize("has_previous_focus", [False, True])
    @pytest.mark.parametrize("has_region", [False, True])
    def test_perform_action_updates_focus(
        self,
        test_context: OrcaTestContext,
        has_previous_focus: bool,
        has_region: bool,
    ) -> None:
        """Test activation initializes or refreshes focus from the current object of interest."""

        essential_modules = self._setup_dependencies(test_context)
        focus_manager = essential_modules["orca.focus_manager"].get_manager.return_value
        locus = test_context.Mock()
        region = test_context.Mock() if has_region else None
        focus_manager.get_locus_of_focus.return_value = locus
        focus_manager.get_active_mode_and_object_of_interest.return_value = ("default", region)
        synthesizer = essential_modules["orca.ax_event_synthesizer"].AXEventSynthesizer
        from orca.object_navigator import ObjectNavigator

        navigator = ObjectNavigator()
        if has_previous_focus:
            previous_focus = test_context.Mock()
            navigator._navigator_focus = previous_focus
            navigator._last_locus_of_focus = previous_focus

        assert navigator.perform_action(test_context.Mock()) is True
        expected_focus = region if has_region else locus
        synthesizer.try_all_clickable_actions.assert_called_once_with(expected_focus)
        synthesizer.click_object.assert_called_once_with(expected_focus, 1)

    def test_perform_action_with_null_focus_skips_activation(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test perform_action never attempts activation when no focus is available."""

        essential_modules = self._setup_dependencies(test_context)
        from orca.object_navigator import ObjectNavigator  # pylint: disable=import-outside-toplevel

        navigator = ObjectNavigator()
        navigator._navigator_focus = None
        mock_script = test_context.Mock()

        result = navigator.perform_action(mock_script)
        assert result is True
        synthesizer = essential_modules["orca.ax_event_synthesizer"].AXEventSynthesizer
        synthesizer.try_all_clickable_actions.assert_not_called()
        synthesizer.click_object.assert_not_called()
