# Unit tests for where_am_i_presenter.py methods.
#
# Copyright 2025 Igalia, S.L.
# Author: Joanmarie Diggs <jdiggs@igalia.com>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation; either version 2.1 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.

# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access

"""Unit tests for where_am_i_presenter.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


LOCATION_NOT_FOUND_MSG = "Location not found"
DEFAULT_BUTTON_NOT_FOUND_MSG = "Default button not found"


@pytest.mark.unit
class TestWhereAmIPresenter:
    """Test WhereAmIPresenter class methods."""

    def _setup_dependencies(self, test_context: OrcaTestContext):
        """Provide the window, text attributes and messages used by Where Am I."""

        modules = test_context.setup_shared_dependencies(
            [
                "orca.command_manager",
                "orca.flat_review_presenter",
                "orca.spellcheck_presenter",
                "orca.text_attribute_manager",
                "orca.text_selection_presenter",
                "orca.ax_component",
                "orca.ax_text",
                "orca.ax_utilities",
                "orca.braille_presenter",
                "orca.presentation_manager",
            ]
        )
        modules["orca.guilabels"].CHARACTER_FORMATTING_FOR = "Character Formatting for: '%s'"
        messages = modules["orca.messages"]
        messages.BOLD = "bold"
        messages.MISSPELLED = "misspelled"
        messages.CHARACTER_FORMATTING_NOT_AVAILABLE = "Character format unknown."
        messages.CHARACTER_FORMATTING_DEFAULT = "Default character format."
        messages.LOCATION_NOT_FOUND_FULL = LOCATION_NOT_FOUND_MSG
        messages.LOCATION_NOT_FOUND_BRIEF = LOCATION_NOT_FOUND_MSG
        messages.DEFAULT_BUTTON_NOT_FOUND = DEFAULT_BUTTON_NOT_FOUND_MSG
        messages.DEFAULT_BUTTON_IS_GRAYED = "Default button %s is grayed"
        messages.DEFAULT_BUTTON_IS = "Default button is %s"
        messages.NOT_ON_A_LINK = "Not on a link"
        messages.selected_items_count.return_value = "2 of 5 items selected"
        modules[
            "orca.flat_review_presenter"
        ].get_presenter.return_value.is_active.return_value = False
        text = modules["orca.ax_text"].AXText
        text.get_text_attributes_at_offset.return_value = ({"weight": "bold"}, 0, 5)
        text.get_character_at_offset.return_value = ("a", 0, 1)
        return modules

    @pytest.mark.parametrize(
        "attribute, value, expected",
        [
            pytest.param("weight", None, "", id="none_value"),
            pytest.param("weight", "bold", "bold", id="bold_weight"),
            pytest.param("weight", "700", "bold", id="numeric_weight"),
            pytest.param("spelling", "spelling", "misspelled", id="spelling"),
        ],
    )
    def test_localize_text_attribute_scenarios(
        self,
        test_context: OrcaTestContext,
        attribute: str,
        value: str | None,
        expected: str,
    ) -> None:
        """Test WhereAmIPresenter._localize_text_attribute with various attribute scenarios."""

        self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        presenter = WhereAmIPresenter()
        result = presenter._localize_text_attribute(attribute, value)
        assert result == expected

    def test_present_character_attributes_default_formatting(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test WhereAmIPresenter.present_character_attributes with default formatting."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        attr = test_context.Mock()
        attr.get_attribute_name.return_value = "weight"
        attr.get_value_from_attrs.return_value = None
        attr.value_is_default.return_value = True
        deps[
            "orca.text_attribute_manager"
        ].get_manager.return_value.get_resolved_attributes_to_speak.return_value = [attr]

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = WhereAmIPresenter()
        result = presenter.present_character_attributes(mock_script)
        assert result is True
        pres_manager.present_message.assert_called_once_with(
            "Default character format.",
        )

    def test_present_character_attributes_no_formatting_information(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test WhereAmIPresenter.present_character_attributes with no formatting info."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        deps["orca.ax_text"].AXText.get_text_attributes_at_offset.return_value = (
            {},
            0,
            5,
        )

        attr = test_context.Mock()
        attr.get_attribute_name.return_value = "weight"
        attr.get_value_from_attrs.return_value = None
        attr.value_is_default.return_value = True
        deps[
            "orca.text_attribute_manager"
        ].get_manager.return_value.get_resolved_attributes_to_speak.return_value = [attr]

        pres_manager = deps["orca.presentation_manager"].get_manager()
        mock_script = test_context.Mock()
        presenter = WhereAmIPresenter()
        result = presenter.present_character_attributes(mock_script)
        assert result is True
        pres_manager.present_message.assert_called_once_with(
            "Character format unknown.",
        )

    def test_show_character_attributes(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test WhereAmIPresenter.show_character_attributes."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        deps["orca.ax_text"].AXText.get_text_attributes_at_offset.return_value = (
            {
                "weight": "bold",
                "style": "normal",
                "family-name": "Sans",
            },
            0,
            5,
        )

        def _attr(name: str, localized_name: str):
            attr = test_context.Mock()
            attr.get_attribute_name.return_value = name
            attr.get_localized_name.return_value = localized_name
            attr.get_localized_value.side_effect = lambda value, _use_color_names: value
            return attr

        attr_map = {
            "weight": _attr("weight", "Weight"),
            "style": _attr("style", "Style"),
            "family-name": _attr("family-name", "Family Name"),
        }
        deps["orca.ax_text"].AXTextAttribute.from_string.side_effect = attr_map.get

        presenter = WhereAmIPresenter()
        mock_gui = test_context.patch("orca.where_am_i_presenter.CharacterAttributesGUI")
        result = presenter.show_character_attributes(test_context.Mock())
        assert result is True
        mock_gui.assert_called_once_with(
            "Character Formatting for: 'a'",
            "Family Name: Sans\nStyle: normal\nWeight: bold",
        )
        mock_gui.return_value.show_gui.assert_called_once()

    def test_show_character_attributes_no_font_information(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test WhereAmIPresenter.show_character_attributes with no font info."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        deps["orca.ax_text"].AXText.get_text_attributes_at_offset.return_value = (
            {},
            0,
            5,
        )

        presenter = WhereAmIPresenter()
        mock_gui = test_context.patch("orca.where_am_i_presenter.CharacterAttributesGUI")
        pres_manager = deps["orca.presentation_manager"].get_manager()
        result = presenter.show_character_attributes(test_context.Mock())
        assert result is True
        mock_gui.assert_not_called()
        pres_manager.present_message.assert_called_once_with(
            "Character format unknown.",
        )

    def test_present_size_and_position_empty_rect(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_size_and_position with empty rectangle."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        mock_script = test_context.Mock()

        focus_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = focus_obj

        deps["orca.ax_utilities"].AXUtilities.is_empty_rect.return_value = True
        pres_manager = deps["orca.presentation_manager"].get_manager()
        presenter = WhereAmIPresenter()
        result = presenter.present_size_and_position(mock_script)
        assert result is True
        pres_manager.present_message.assert_called_with(
            LOCATION_NOT_FOUND_MSG,
            LOCATION_NOT_FOUND_MSG,
        )

    def test_present_title_dead_focus(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_title with dead focus object."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        dead_obj = test_context.Mock()
        active_window = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = dead_obj
        deps["focus_manager_instance"].get_active_window.return_value = active_window

        deps["orca.ax_object"].AXObject.is_dead.side_effect = [True, False]

        mock_script = test_context.Mock()
        pres_manager = deps["orca.presentation_manager"].get_manager()
        presenter = WhereAmIPresenter()
        result = presenter.present_title(mock_script)
        assert result is True
        pres_manager.present_window_title.assert_called_once_with(mock_script, active_window)

    @pytest.mark.parametrize(
        ("sensitive", "expected_message"),
        [
            (True, "Default button is OK"),
            (False, "Default button OK is grayed"),
            (None, DEFAULT_BUTTON_NOT_FOUND_MSG),
        ],
    )
    def test_present_default_button_scenarios(
        self,
        test_context: OrcaTestContext,
        sensitive: bool | None,
        expected_message: str,
    ) -> None:
        """Orca reports whether the dialog's default button is available, grayed or missing."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        script = test_context.Mock()
        script.utilities.frame_and_dialog.return_value = (None, test_context.Mock())
        utilities = deps["orca.ax_utilities"].AXUtilities
        if sensitive is None:
            utilities.get_default_button.return_value = None
        else:
            utilities.is_sensitive.return_value = sensitive
            deps["orca.ax_object"].AXObject.get_name.return_value = "OK"

        WhereAmIPresenter().present_default_button(script)
        manager = deps["orca.presentation_manager"].get_manager()
        manager.present_message.assert_called_once_with(expected_message)

    def test_present_status_bar_with_info(self, test_context: OrcaTestContext) -> None:
        """Orca presents the status bar before the visible info bar."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        script = test_context.Mock()
        script.utilities.frame_and_dialog.return_value = (test_context.Mock(), None)
        utilities = deps["orca.ax_utilities"].AXUtilities
        statusbar = test_context.Mock()
        infobar = test_context.Mock()
        utilities.get_status_bar.return_value = statusbar
        utilities.get_info_bar.return_value = infobar
        utilities.is_showing_and_visible.return_value = True
        WhereAmIPresenter().present_status_bar(script)
        assert [call.args[0] for call in script.present_object.call_args_list] == [
            statusbar,
            infobar,
        ]

    def test_present_link_valid_link(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_link with valid link."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        link_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = link_obj
        mock_script = test_context.Mock()
        mock_script.utilities.is_link.return_value = True
        presenter = WhereAmIPresenter()
        mock_do_where_am_i = test_context.patch_object(
            presenter,
            "_do_where_am_i",
            return_value=True,
        )
        result = presenter.present_link(mock_script)
        assert result is True
        mock_do_where_am_i.assert_called_with(mock_script, True, link_obj)

    def test_present_link_not_link(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_link with non-link object."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        non_link_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = non_link_obj
        mock_script = test_context.Mock()
        mock_script.utilities.is_link.return_value = False
        pres_manager = deps["orca.presentation_manager"].get_manager()
        presenter = WhereAmIPresenter()
        result = presenter.present_link(mock_script)
        assert result is True
        pres_manager.present_message.assert_called_with("Not on a link")

    def test_present_selection_spreadsheet_handling(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_selection with spreadsheet cell range."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        focus_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = focus_obj

        spreadsheet = test_context.Mock()
        deps["orca.ax_utilities"].AXUtilities.find_ancestor.return_value = spreadsheet
        mock_script = test_context.Mock()
        mock_script.utilities.speak_selected_cell_range.return_value = True
        presenter = WhereAmIPresenter()
        result = presenter.present_selection(mock_script)
        assert result is True
        mock_script.utilities.speak_selected_cell_range.assert_called_with(spreadsheet)

    def test_present_selection_container_selection(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter.present_selection with selection container."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        focus_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = focus_obj

        deps["orca.ax_utilities"].AXUtilities.find_ancestor.return_value = None
        deps["orca.ax_object"].AXObject.get_name.side_effect = ["Item 1", "Item 2"]

        container = test_context.Mock()
        selected_items = [test_context.Mock(), test_context.Mock()]
        mock_script = test_context.Mock()
        deps["orca.ax_utilities"].AXUtilities.get_selection_container.return_value = container
        deps["orca.ax_utilities"].AXUtilities.is_table_row.return_value = False
        deps["orca.ax_utilities"].AXUtilities.selected_child_count.return_value = 2
        deps["orca.ax_utilities"].AXUtilities.selectable_child_count.return_value = 5
        deps["orca.ax_utilities"].AXUtilities.selected_children.return_value = selected_items
        pres_manager = deps["orca.presentation_manager"].get_manager()
        presenter = WhereAmIPresenter()
        result = presenter.present_selection(mock_script)
        assert result is True
        pres_manager.present_message.assert_called_with("2 of 5 items selected")
        pres_manager.speak_message.assert_called_with("Item 1,Item 2")

    def test_do_where_am_i_with_spellcheck(self, test_context: OrcaTestContext) -> None:
        """Test WhereAmIPresenter._do_where_am_i with active spellcheck."""

        deps = self._setup_dependencies(test_context)
        from orca.where_am_i_presenter import WhereAmIPresenter

        focus_obj = test_context.Mock()
        deps["focus_manager_instance"].get_locus_of_focus.return_value = focus_obj

        deps["orca.ax_object"].AXObject.is_dead.return_value = False

        deps["orca.ax_utilities"].AXUtilities.is_focused.return_value = True

        spellcheck_mock = test_context.Mock()
        spellcheck_mock.is_active.return_value = True
        spellcheck_mock.present_error_details = test_context.Mock()
        deps["orca.spellcheck_presenter"].get_presenter.return_value = spellcheck_mock

        mock_script = test_context.Mock()
        mock_script.present_object = test_context.Mock()
        presenter = WhereAmIPresenter()
        result = presenter._do_where_am_i(mock_script, basic_only=False)
        assert result is True
        spellcheck_mock.present_error_details.assert_called_with(True, mock_script)
