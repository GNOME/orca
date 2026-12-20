# Unit tests for ax_utils_state.py accessibility state utilities.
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
# pylint: disable=too-many-branches

"""Unit tests for ax_utilities_state.py accessibility state utilities."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

if TYPE_CHECKING:
    from typing import Any
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestAXUtilitiesState:
    """Test AXUtilitiesState class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext) -> dict[str, MagicMock]:
        """Set up mocks for ax_utilities_state dependencies."""

        essential_modules = test_context.setup_shared_dependencies([])

        debug_mock = essential_modules["orca.debug"]
        debug_mock.LEVEL_INFO = 800

        ax_object_class_mock = test_context.Mock()
        ax_object_class_mock.has_state = test_context.Mock(return_value=False)
        ax_object_class_mock.get_state_set = test_context.Mock()

        essential_modules["orca.ax_object"].AXObject = ax_object_class_mock

        return essential_modules

    @pytest.mark.parametrize(
        "case",
        [
            {"id": "has_checkable_state", "state_scenario": "checkable", "expected_result": True},
            {"id": "has_checked_state", "state_scenario": "checked", "expected_result": True},
            {"id": "no_relevant_state", "state_scenario": "none", "expected_result": False},
        ],
        ids=lambda case: case["id"],
    )
    def test_is_checkable(self, test_context: OrcaTestContext, case: dict[str, Any]) -> None:
        """Test AXUtilitiesState.is_checkable."""

        essential_modules: dict[str, MagicMock] = self._setup_dependencies(test_context)
        mock_ax_object_class = essential_modules["orca.ax_object"].AXObject
        from orca.ax_utilities_state import AXUtilitiesState

        mock_obj = test_context.Mock(spec=Atspi.Accessible)
        if case["state_scenario"] == "checkable":
            mock_ax_object_class.has_state = test_context.Mock(
                side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.CHECKABLE,
            )
        elif case["state_scenario"] == "checked":
            mock_ax_object_class.has_state = test_context.Mock(
                side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.CHECKED,
            )
        else:
            mock_ax_object_class.has_state = test_context.Mock(return_value=False)

        assert AXUtilitiesState.is_checkable(mock_obj) == case["expected_result"]

    @pytest.mark.parametrize(
        "case",
        [
            {
                "id": "checked_both_states",
                "method_name": "is_checked",
                "state_scenario": "both_states",
                "expected_result": True,
            },
            {
                "id": "checked_checked_only",
                "method_name": "is_checked",
                "state_scenario": "checked_only",
                "expected_result": True,
            },
            {
                "id": "checked_none",
                "method_name": "is_checked",
                "state_scenario": "none",
                "expected_result": False,
            },
            {
                "id": "expandable_expandable",
                "method_name": "is_expandable",
                "state_scenario": "expandable",
                "expected_result": True,
            },
            {
                "id": "expandable_expanded",
                "method_name": "is_expandable",
                "state_scenario": "expanded",
                "expected_result": True,
            },
            {
                "id": "expandable_none",
                "method_name": "is_expandable",
                "state_scenario": "none",
                "expected_result": False,
            },
            {
                "id": "expanded_both_states",
                "method_name": "is_expanded",
                "state_scenario": "both_states",
                "expected_result": True,
            },
            {
                "id": "expanded_expanded_only",
                "method_name": "is_expanded",
                "state_scenario": "expanded_only",
                "expected_result": True,
            },
            {
                "id": "expanded_none",
                "method_name": "is_expanded",
                "state_scenario": "none",
                "expected_result": False,
            },
            {
                "id": "focusable_focusable",
                "method_name": "is_focusable",
                "state_scenario": "focusable",
                "expected_result": True,
            },
            {
                "id": "focusable_focused",
                "method_name": "is_focusable",
                "state_scenario": "focused",
                "expected_result": True,
            },
            {
                "id": "focusable_none",
                "method_name": "is_focusable",
                "state_scenario": "none",
                "expected_result": False,
            },
            {
                "id": "focused_both_states",
                "method_name": "is_focused",
                "state_scenario": "both_states",
                "expected_result": True,
            },
            {
                "id": "focused_focused_only",
                "method_name": "is_focused",
                "state_scenario": "focused_only",
                "expected_result": True,
            },
            {
                "id": "focused_none",
                "method_name": "is_focused",
                "state_scenario": "none",
                "expected_result": False,
            },
        ],
        ids=lambda case: case["id"],
    )
    def test_state_methods(self, test_context: OrcaTestContext, case: dict[str, Any]) -> None:
        """Test AXUtilitiesState methods that check more than one state."""

        self._setup_dependencies(test_context)
        from orca.ax_object import AXObject
        from orca.ax_utilities_state import AXUtilitiesState

        mock_obj = test_context.Mock(spec=Atspi.Accessible)

        if case["method_name"] == "is_checked":
            if case["state_scenario"] == "both_states":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state in (Atspi.StateType.CHECKED, Atspi.StateType.CHECKABLE)
                    ),
                )
            elif case["state_scenario"] == "checked_only":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.CHECKED,
                )
        elif case["method_name"] == "is_expandable":
            if case["state_scenario"] == "expandable":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state == Atspi.StateType.EXPANDABLE
                    ),
                )
            elif case["state_scenario"] == "expanded":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state == Atspi.StateType.EXPANDED
                    ),
                )
        elif case["method_name"] == "is_expanded":
            if case["state_scenario"] == "both_states":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state in (Atspi.StateType.EXPANDED, Atspi.StateType.EXPANDABLE)
                    ),
                )
            elif case["state_scenario"] == "expanded_only":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state == Atspi.StateType.EXPANDED
                    ),
                )
        elif case["method_name"] == "is_focusable":
            if case["state_scenario"] == "focusable":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state == Atspi.StateType.FOCUSABLE
                    ),
                )
            elif case["state_scenario"] == "focused":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.FOCUSED,
                )
        elif case["method_name"] == "is_focused":
            if case["state_scenario"] == "both_states":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: (
                        state in (Atspi.StateType.FOCUSED, Atspi.StateType.FOCUSABLE)
                    ),
                )
            elif case["state_scenario"] == "focused_only":
                test_context.patch_object(
                    AXObject,
                    "has_state",
                    side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.FOCUSED,
                )

        if case["state_scenario"] == "none":
            test_context.patch_object(AXObject, "has_state", return_value=False)

        method = getattr(AXUtilitiesState, case["method_name"])
        assert method(mock_obj) == case["expected_result"]

    @pytest.mark.parametrize(
        "case",
        [
            {
                "id": "has_read_only_state",
                "read_only_scenario": "has_read_only_state",
                "expected_result": True,
            },
            {"id": "is_editable", "read_only_scenario": "editable", "expected_result": False},
            {
                "id": "text_role_not_editable",
                "read_only_scenario": "text_role_not_editable",
                "expected_result": True,
            },
            {
                "id": "label_role_not_editable",
                "read_only_scenario": "label_role_not_editable",
                "expected_result": False,
            },
        ],
        ids=lambda case: case["id"],
    )
    def test_is_read_only(self, test_context: OrcaTestContext, case: dict[str, Any]) -> None:
        """Test AXUtilitiesState.is_read_only."""

        self._setup_dependencies(test_context)
        from orca.ax_object import AXObject
        from orca.ax_utilities_state import AXUtilitiesState

        mock_obj = test_context.Mock(spec=Atspi.Accessible)

        if case["read_only_scenario"] == "has_read_only_state":
            test_context.patch_object(
                AXObject,
                "has_state",
                side_effect=lambda obj, state, state_set=None: state == Atspi.StateType.READ_ONLY,
            )
        elif case["read_only_scenario"] == "editable":
            test_context.patch_object(AXObject, "has_state", return_value=False)
            test_context.patch_object(AXUtilitiesState, "is_editable", return_value=True)
        elif case["read_only_scenario"] == "text_role_not_editable":
            test_context.patch_object(AXObject, "has_state", return_value=False)
            test_context.patch_object(AXUtilitiesState, "is_editable", return_value=False)
            test_context.patch_object(AXObject, "get_role", return_value=Atspi.Role.TEXT)
        elif case["read_only_scenario"] == "label_role_not_editable":
            test_context.patch_object(AXObject, "has_state", return_value=False)
            test_context.patch_object(AXUtilitiesState, "is_editable", return_value=False)
            test_context.patch_object(AXObject, "get_role", return_value=Atspi.Role.LABEL)

        assert AXUtilitiesState.is_read_only(mock_obj) == case["expected_result"]
