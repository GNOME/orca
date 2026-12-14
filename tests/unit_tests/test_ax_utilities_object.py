# Unit tests for ax_utilities_object.py methods.
#
# Copyright 2026 Igalia, S.L.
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

"""Unit tests for ax_utilities_object.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestAXUtilitiesObject:
    """Test AXUtilitiesObject class methods."""

    @pytest.fixture(autouse=True)
    def _setup_dependencies(self, test_context: OrcaTestContext) -> None:
        """Provide the modules generated at build time."""

        test_context.patch_module("orca.orca_platform", test_context.Mock())
        i18n = test_context.Mock()
        test_context.patch_module("orca.orca_i18n", i18n)
        test_context.configure_shared_module_behaviors({"orca.orca_i18n": i18n})

    def test_find_ancestor_stops_at_application(self, test_context: OrcaTestContext) -> None:
        """Test finding an ancestor does not continue above the application."""

        from orca.ax_object import AXObject
        from orca.ax_utilities_object import AXUtilitiesObject

        obj = test_context.Mock(spec=Atspi.Accessible)
        parent = test_context.Mock(spec=Atspi.Accessible)
        application = test_context.Mock(spec=Atspi.Accessible)
        desktop = test_context.Mock(spec=Atspi.Accessible)
        parents = {obj: parent, parent: application, application: desktop, desktop: None}
        roles = {
            parent: Atspi.Role.PANEL,
            application: Atspi.Role.APPLICATION,
            desktop: Atspi.Role.DESKTOP_FRAME,
        }
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        get_parent = test_context.patch_object(AXObject, "get_parent", side_effect=parents.get)
        test_context.patch_object(AXObject, "get_role", side_effect=roles.get)

        result = AXUtilitiesObject.find_ancestor(obj, lambda candidate: candidate == desktop)

        assert result is None
        assert [call.args[0] for call in get_parent.call_args_list] == [obj, parent]

    def test_find_outermost_ancestor_inclusive_circular_tree(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test finding the outermost ancestor stops at a circular parent chain."""

        from orca.ax_object import AXObject
        from orca.ax_utilities_object import AXUtilitiesObject

        obj = test_context.Mock(spec=Atspi.Accessible)
        inner_match = test_context.Mock(spec=Atspi.Accessible)
        outer_match = test_context.Mock(spec=Atspi.Accessible)
        parents = {
            obj: inner_match,
            inner_match: outer_match,
            outer_match: inner_match,
        }
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        test_context.patch_object(AXObject, "get_parent", side_effect=parents.get)

        result = AXUtilitiesObject.find_outermost_ancestor_inclusive(
            obj,
            lambda candidate: candidate in {inner_match, outer_match},
        )

        assert result == outer_match

    def test_active_descendant_table_cell_with_own_text(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """A nameless cell with its own text takes precedence over a link inside it."""

        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities
        from orca.ax_utilities_role import AXUtilitiesRole
        from orca.ax_utilities_text import AXUtilitiesText

        mock_accessible = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(AXObject, "is_dead", return_value=False)
        test_context.patch_object(AXUtilitiesRole, "is_table_cell", return_value=True)
        test_context.patch_object(AXObject, "get_name", return_value="")
        test_context.patch_object(AXUtilitiesText, "has_presentable_text", return_value=True)
        mock_link = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(
            AXUtilities, "get_descendant_with_name_or_text", return_value=mock_link
        )
        result = AXUtilities.active_descendant(mock_accessible)
        assert result == mock_accessible

    def test_get_next_object_with_dead_flows_to_targets(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test AXUtilities._get_next_object filters out dead flows-to targets."""

        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities
        from orca.ax_utilities_relation import AXUtilitiesRelation

        mock_obj = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_target = test_context.Mock(spec=Atspi.Accessible)
        mock_live_target = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        test_context.patch_object(
            AXObject,
            "is_dead",
            side_effect=lambda obj: obj == mock_dead_target,
        )
        test_context.patch_object(
            AXUtilitiesRelation,
            "get_flows_to",
            return_value=[mock_dead_target, mock_live_target],
        )
        result = AXUtilities._get_next_object(mock_obj)
        assert result == mock_live_target

    def test_get_next_object_with_all_dead_flows_to_targets(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test AXUtilities._get_next_object falls back when all flows-to are dead."""

        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities
        from orca.ax_utilities_relation import AXUtilitiesRelation

        mock_obj = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_target1 = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_target2 = test_context.Mock(spec=Atspi.Accessible)
        mock_parent = test_context.Mock(spec=Atspi.Accessible)
        mock_next = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        test_context.patch_object(AXObject, "is_dead", return_value=True)
        test_context.patch_object(AXObject, "get_index_in_parent", return_value=0)
        test_context.patch_object(AXObject, "get_parent", return_value=mock_parent)
        test_context.patch_object(AXObject, "get_child_count", return_value=2)
        test_context.patch_object(AXObject, "get_child", return_value=mock_next)
        test_context.patch_object(
            AXUtilitiesRelation,
            "get_flows_to",
            return_value=[mock_dead_target1, mock_dead_target2],
        )
        result = AXUtilities._get_next_object(mock_obj)
        assert result == mock_next

    def test_get_previous_object_with_dead_flows_from_targets(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test AXUtilities._get_previous_object filters out dead flows-from targets."""

        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities
        from orca.ax_utilities_relation import AXUtilitiesRelation

        mock_obj = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_source = test_context.Mock(spec=Atspi.Accessible)
        mock_live_source = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        test_context.patch_object(
            AXObject,
            "is_dead",
            side_effect=lambda obj: obj == mock_dead_source,
        )
        test_context.patch_object(
            AXUtilitiesRelation,
            "get_flows_from",
            return_value=[mock_dead_source, mock_live_source],
        )
        result = AXUtilities._get_previous_object(mock_obj)
        assert result == mock_live_source

    def test_get_previous_object_with_all_dead_flows_from_targets(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test AXUtilities._get_previous_object falls back when all flows-from are dead."""

        from orca.ax_object import AXObject
        from orca.ax_utilities import AXUtilities
        from orca.ax_utilities_relation import AXUtilitiesRelation

        mock_obj = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_source1 = test_context.Mock(spec=Atspi.Accessible)
        mock_dead_source2 = test_context.Mock(spec=Atspi.Accessible)
        mock_parent = test_context.Mock(spec=Atspi.Accessible)
        mock_previous = test_context.Mock(spec=Atspi.Accessible)
        test_context.patch_object(AXObject, "is_valid", return_value=True)
        test_context.patch_object(AXObject, "is_dead", return_value=True)
        test_context.patch_object(AXObject, "get_index_in_parent", return_value=1)
        test_context.patch_object(AXObject, "get_parent", return_value=mock_parent)
        test_context.patch_object(AXObject, "get_child_count", return_value=2)
        test_context.patch_object(AXObject, "get_child", return_value=mock_previous)
        test_context.patch_object(
            AXUtilitiesRelation,
            "get_flows_from",
            return_value=[mock_dead_source1, mock_dead_source2],
        )
        result = AXUtilities._get_previous_object(mock_obj)
        assert result == mock_previous
