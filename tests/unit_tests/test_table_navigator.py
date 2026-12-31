# Unit tests for table_navigator.py methods.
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

# pylint: disable=no-member
"""Unit tests for table navigation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestTableNavigator:
    """Tests table navigation behavior that speech and braille tests cannot isolate."""

    @pytest.fixture(autouse=True)
    def _setup_dependencies(self, test_context: OrcaTestContext) -> None:
        """Isolate the navigator from the running screen reader."""

        test_context.setup_shared_dependencies(
            ["orca.command_manager", "orca.input_event_manager", "orca.presentation_manager"]
        )

    def test_toggle_enabled_no_notify(self, test_context: OrcaTestContext) -> None:
        """Toggling navigation silently does not announce a change."""

        from orca import command_manager, presentation_manager, table_navigator

        command_manager.get_manager().is_group_enabled.return_value = False
        navigator = table_navigator.get_navigator()
        navigator.toggle_enabled(test_context.Mock(), notify_user=False)
        presentation_manager.get_manager().present_message.assert_not_called()

    @pytest.mark.parametrize(
        "focusable, name, whitespace, blank",
        [
            (True, "", True, False),
            (False, "Name", True, False),
            (False, "", False, False),
            (False, "", True, True),
        ],
    )
    def test_is_blank(
        self,
        test_context: OrcaTestContext,
        focusable: bool,
        name: str,
        whitespace: bool,
        blank: bool,
    ) -> None:
        """Skip a cell only if its contents are blank and cannot receive focus."""

        from orca import table_navigator
        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities

        cell = test_context.Mock()
        child = test_context.Mock()
        test_context.patch_object(
            AXObject, "get_name", side_effect=lambda obj: name if obj == child else ""
        )
        test_context.patch_object(
            AXObject, "get_child_count", side_effect=lambda obj: int(obj == cell)
        )
        test_context.patch_object(AXObject, "iter_children", return_value=[child])
        test_context.patch_object(
            AXUtilities, "is_focusable", side_effect=lambda obj: obj == child and focusable
        )
        test_context.patch_object(AXUtilities, "is_whitespace_or_empty", return_value=whitespace)
        assert table_navigator.get_navigator()._is_blank(cell) is blank

    def test_get_current_cell_nested(self, test_context: OrcaTestContext) -> None:
        """When GTK nests one cell inside another, navigate from the outer cell."""

        from orca import focus_manager, table_navigator
        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities

        inner = test_context.Mock()
        outer = test_context.Mock()
        focus_manager.get_manager().get_locus_of_focus.return_value = inner
        test_context.patch_object(AXObject, "get_parent", return_value=outer)
        test_context.patch_object(
            AXUtilities, "is_table_cell_or_header", side_effect=lambda obj: obj in (inner, outer)
        )
        assert table_navigator.get_navigator()._get_current_cell() == outer

    @pytest.mark.parametrize("same_cell", [True, False])
    def test_get_cell_coordinates_with_previous(
        self, test_context: OrcaTestContext, same_cell: bool
    ) -> None:
        """Keep the previous position only when it falls within the current merged cell."""

        from orca import table_navigator
        from orca.ax_table import AXTable
        from orca.ax_utilities import AXUtilities

        cell = test_context.Mock()
        previous = cell if same_cell else test_context.Mock()
        test_context.patch_object(AXTable, "get_cell_coordinates", return_value=(1, 2))
        test_context.patch_object(AXUtilities, "get_table", return_value=test_context.Mock())
        test_context.patch_object(
            AXTable,
            "get_cell_at",
            side_effect=lambda _table, row, col: previous if (row, col) == (2, 3) else None,
        )
        navigator = table_navigator.get_navigator()
        navigator._previous_reported_row = 2
        navigator._previous_reported_col = 3
        assert navigator._get_cell_coordinates(cell) == ((2, 3) if same_cell else (1, 2))

    @pytest.mark.parametrize(
        "coordinates, row_span, row_count, descending",
        [
            ((0, 0), 1, -1, True),
            ((1, 0), 3, 3, True),
            ((1, 0), 0, 3, True),
            ((1, 0), -1, 3, True),
            ((-1, 0), 1, 3, False),
            ((1, -1), 1, 3, False),
        ],
    )
    def test_invalid_vertical_search(
        self,
        test_context: OrcaTestContext,
        coordinates: tuple[int, int],
        row_span: int,
        row_count: int,
        descending: bool,
    ) -> None:
        """Stop searching for a cell when the table reports invalid bounds."""

        from orca import table_navigator
        from orca.ax_table import AXTable
        from orca.ax_utilities import AXUtilities

        test_context.patch_object(AXUtilities, "get_table", return_value=test_context.Mock())
        test_context.patch_object(AXTable, "get_cell_coordinates", return_value=coordinates)
        test_context.patch_object(AXTable, "get_cell_spans", return_value=(row_span, 1))
        test_context.patch_object(AXTable, "get_row_count", return_value=row_count)
        test_context.patch_object(
            AXTable, "get_cell_at", side_effect=AssertionError("Invalid lookup")
        )
        navigator = table_navigator.get_navigator()
        cell = test_context.Mock()
        assert navigator._vertical_cell_skipping_holes(cell, descending=descending) is None
