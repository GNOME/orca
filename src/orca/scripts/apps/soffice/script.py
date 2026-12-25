# Orca
#
# Copyright 2005-2009 Sun Microsystems Inc.
# Copyright 2011-2016 Igalia, S.L.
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

"""Custom script for LibreOffice."""

from __future__ import annotations

from typing import TYPE_CHECKING

from orca import (
    debug,
    focus_manager,
    input_event_manager,
    messages,
    presentation_manager,
    speech_presenter,
    structural_navigator,
    table_navigator,
    typing_echo_presenter,
)
from orca.ax_object import AXObject
from orca.ax_table import AXTable
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities
from orca.enums import BraillePanDirection, CaretSetReason, TextEventReason
from orca.event_utilities import EventUtilities
from orca.scripts import default

from .braille_generator import BrailleGenerator
from .script_utilities import Utilities
from .speech_generator import SpeechGenerator

if TYPE_CHECKING:
    from gi.repository import Atspi


class Script(default.Script):
    """Custom script for LibreOffice."""

    # Override the base class type annotations
    utilities: Utilities

    def _create_braille_generator(self) -> BrailleGenerator:
        """Creates and returns the braille generator for this script."""

        return BrailleGenerator(self)

    def _create_speech_generator(self) -> SpeechGenerator:
        """Creates and returns the speech generator for this script."""

        return SpeechGenerator(self)

    def get_utilities(self) -> Utilities:
        """Returns the utilities for this script."""

        return Utilities(self)

    def handle_braille_pan_at_edge(
        self,
        direction: BraillePanDirection,
    ) -> bool | None:
        """Handles braille panning when the presenter reaches the edge of a line."""

        focus = focus_manager.get_manager().get_locus_of_focus()
        if AXUtilities.is_spreadsheet_cell(focus) or not AXUtilities.is_paragraph(focus):
            return super().handle_braille_pan_at_edge(direction)

        if direction == BraillePanDirection.LEFT:
            start_offset = AXText.get_line_at_offset(focus)[1]
            if start_offset > 0:
                AXUtilities.set_caret_offset_with_reason(
                    focus, start_offset - 1, CaretSetReason.BRAILLE_PANNING
                )
                return True

            obj = self.utilities.find_previous_object(focus)
            if obj is not None:
                focus_manager.get_manager().set_locus_of_focus(None, obj, notify_script=False)
                AXUtilities.set_caret_offset_to_end(obj, CaretSetReason.BRAILLE_PANNING)
                return True
        else:
            end_offset = AXText.get_line_at_offset(focus)[2]
            if end_offset < AXText.get_character_count(focus):
                AXUtilities.set_caret_offset_with_reason(
                    focus, end_offset, CaretSetReason.BRAILLE_PANNING
                )
                return True

            obj = self.utilities.find_next_object(focus)
            if obj is not None:
                focus_manager.get_manager().set_locus_of_focus(None, obj, notify_script=False)
                AXUtilities.set_caret_offset_to_start(obj, CaretSetReason.BRAILLE_PANNING)
                return True

        return super().handle_braille_pan_at_edge(direction)

    def locus_of_focus_changed(
        self,
        event: Atspi.Event | None,
        old_focus: Atspi.Accessible | None,
        new_focus: Atspi.Accessible | None,
        *,
        caret_offset: int | None = None,
    ) -> bool:
        """Handles changes of focus of interest. Returns True if this script did all needed work."""

        if self._find_target:
            return super().locus_of_focus_changed(
                event, old_focus, new_focus, caret_offset=caret_offset
            )

        if (
            new_focus != old_focus
            and AXUtilities.is_paragraph(new_focus)
            and AXUtilities.is_paragraph(old_focus)
        ):
            if input_event_manager.get_manager().last_event_was_return():
                # Writer can trim trailing spaces when it splits the paragraph.
                obj, offset = focus_manager.get_manager().get_last_cursor_position()
                if obj == old_focus and offset > 0:
                    typing_echo_presenter.get_presenter().echo_previous_word_or_sentence(
                        old_focus, "\n", offset
                    )
                self.update_braille(new_focus, offset=0)
                return True

            # TODO - JD: And this hack is another one that needs to be done better.
            # But this will get us to speak the entire paragraph when navigation by
            # paragraph has occurred.
            if input_event_manager.get_manager().last_event_was_paragraph_navigation():
                string = AXText.get_all_text(new_focus)
                if string:
                    presentation_manager.get_manager().speak_accessible_text(new_focus, string)
                    self.update_braille(new_focus)
                    offset = AXText.get_caret_offset(new_focus)
                    focus_manager.get_manager().set_last_cursor_position(new_focus, offset)
                    return True

        return super().locus_of_focus_changed(
            event, old_focus, new_focus, caret_offset=caret_offset
        )

    def _on_active_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:active accessibility events."""

        if not AXObject.get_parent(event.source):
            msg = "SOFFICE: Event source lacks parent"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return super()._on_active_changed(event)

    def _on_active_descendant_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:active accessibility events."""

        manager = focus_manager.get_manager()
        focus = manager.get_locus_of_focus()
        if event.any_data == focus:
            return True

        if AXUtilities.is_paragraph(focus):
            return super()._on_active_descendant_changed(event)

        if (
            AXUtilities.is_spreadsheet_cell(event.any_data)
            and not AXUtilities.is_focused(event.any_data)
            and not AXUtilities.is_focused(event.source)
        ):
            msg = "SOFFICE: Neither source nor child have focused state. Clearing cache on table."
            AXObject.clear_cache(event.source, recursive=False, reason=msg)

        if not AXUtilities.is_focused(event.source) and not AXUtilities.is_focused(event.any_data):
            return super()._on_active_descendant_changed(event)

        if event.source != focus and not AXUtilities.find_ancestor(
            focus, lambda x: x == event.source
        ):
            msg = "SOFFICE: Working around LO bug 161444."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            # If we immediately set focus to the table, the lack of common ancestor will result in
            # the ancestry up to the frame being spoken.
            manager.set_locus_of_focus(None, AXObject.get_parent(event.source), notify_script=False)
            # Now setting focus to the table should cause us to present it. Then we can handle the
            # presentation of the actual event we're processing without too much chattiness.
            manager.set_locus_of_focus(event, event.source)

        return super()._on_active_descendant_changed(event)

    def _on_caret_moved(self, event: Atspi.Event) -> bool:
        """Callback for object:text-caret-moved accessibility events."""

        if event.detail1 == -1:
            return True

        if table_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "SOFFICE: Event ignored: Last input event was table navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if structural_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "SOFFICE: Event ignored: Last input event was structural navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        manager = focus_manager.get_manager()
        obj, offset = manager.get_last_cursor_position()
        reason = EventUtilities.get_text_event_reason(event)
        if (event.source, event.detail1) == (obj, offset) and reason in (
            TextEventReason.NAVIGATION_BY_LINE,
            TextEventReason.NAVIGATION_TO_FILE_BOUNDARY,
        ):
            msg = "SOFFICE: Event ignored: Event is for last saved cursor position."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_spreadsheet_cell(focus_manager.get_manager().get_locus_of_focus()):
            if not self.utilities.is_cell_being_edited(event.source):
                msg = "SOFFICE: Event ignored: Source is not cell being edited."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

        return super()._on_caret_moved(event)

    def _on_children_added(self, event: Atspi.Event) -> bool:
        """Callback for object:children-changed:add accessibility events."""

        if AXUtilities.is_spreadsheet_cell(event.any_data):
            focus_manager.get_manager().set_locus_of_focus(event, event.any_data)
            return True

        AXUtilities.clear_all_cache_now(event.source, "children-changed event.")

        manager = focus_manager.get_manager()
        if AXUtilities.is_last_cell(event.any_data):
            active_row, active_col = AXTable.get_last_cell_coordinates()
            if active_row < 0 or active_col < 0:
                return True

            if manager.focus_is_dead():
                manager.set_locus_of_focus(event, event.source, notify_script=False)

            presentation_manager.get_manager().present_command_announcement()
            row_count = AXTable.get_row_count(event.source)
            if active_row == row_count:
                full = messages.TABLE_ROW_DELETED_FROM_END
                brief = messages.TABLE_ROW_DELETED
            else:
                full = messages.TABLE_ROW_INSERTED_AT_END
                brief = messages.TABLE_ROW_INSERTED
            presentation_manager.get_manager().present_message(full, brief)
            return True

        return super()._on_children_added(event)

    def _handle_spreadsheet_focus(self, event: Atspi.Event, focus: Atspi.Accessible) -> bool:
        """Returns True if the spreadsheet focus event was handled."""

        if not AXUtilities.is_spreadsheet_table(event.source):
            return False

        if focus_manager.get_manager().focus_is_dead():
            msg = "SOFFICE: Event believed to be post-editing focus claim."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, event.source, notify_script=False)
            return True

        if AXUtilities.is_paragraph(focus) or AXUtilities.is_table_cell(focus):
            if AXUtilities.find_ancestor(focus, lambda x: x == event.source):
                msg = "SOFFICE: Event believed to be post-editing focus claim based on role."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                focus_manager.get_manager().set_locus_of_focus(
                    event, event.source, notify_script=False
                )
                return True

            # If we were in a cell, and a different table is claiming focus, it's likely that
            # the current sheet has just changed. There will not be a common ancestor between
            # the old cell and the table and we'll wind up re-announcing the frame. To prevent
            # that, set the focus to the parent of the sheet before the default script causes
            # the table to be presented.
            focus_manager.get_manager().set_locus_of_focus(
                None,
                AXObject.get_parent(event.source),
                notify_script=False,
            )

        return False

    def _on_focused_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:focused accessibility events."""

        manager = focus_manager.get_manager()
        if not event.detail1 or manager.in_say_all():
            return True

        # LibreOffice seems to fire focus events for root panes (in documents) and panels
        # in the spell-check dialog for ancestors of the actual focus -- for which we also
        # get events.
        focus = manager.get_locus_of_focus()
        if AXUtilities.is_ancestor(focus, event.source):
            msg = "SOFFICE: Event ignored: Source is ancestor of current focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if table_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "SOFFICE: Event ignored: Last input event was table navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if structural_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "SOFFICE: Event ignored: Last input event was structural navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_text(event.source) or AXUtilities.is_list(event.source):
            combobox = AXUtilities.find_ancestor(event.source, AXUtilities.is_combo_box)
            if combobox:
                focus_manager.get_manager().set_locus_of_focus(event, combobox, notify_script=True)
                return True

        if AXUtilities.is_paragraph(event.source) or AXUtilities.is_heading(event.source):
            input_manager = input_event_manager.get_manager()
            if input_manager.last_event_was_left() or input_manager.last_event_was_right():
                focus_manager.get_manager().set_locus_of_focus(
                    event, event.source, notify_script=False
                )
                return True

        if self._handle_spreadsheet_focus(event, focus):
            return True

        return super()._on_focused_changed(event)

    def _on_selected_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:selected accessibility events."""

        # https://bugs.documentfoundation.org/show_bug.cgi?id=163801
        if AXUtilities.is_paragraph(event.source):
            msg = "SOFFICE: Ignoring event on unsupported role."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return super()._on_selected_changed(event)

    def _present_row_and_column_selection_change(self, table: Atspi.Accessible) -> bool:
        """Announces changes to the selection of entire rows or columns."""

        if not (AXObject.supports_table(table) and AXObject.supports_selection(table)):
            return True

        changes, whole_table = AXUtilities.get_table_selection_change_messages(table)
        if not changes:
            return False

        presenter = presentation_manager.get_manager()
        if not whole_table:
            presenter.interrupt_presentation()
        for change in changes:
            presenter.speak_message(change)
        return True

    def _on_selection_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:selection-changed accessibility events."""

        # https://bugs.documentfoundation.org/show_bug.cgi?id=163801
        if AXUtilities.is_paragraph(event.source):
            msg = "SOFFICE: Ignoring event on unsupported role."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_spreadsheet_table(event.source):
            presenter = speech_presenter.get_presenter()
            if presenter.get_only_speak_displayed_text():
                return True
            if presenter.get_always_announce_selected_range_in_spreadsheet():
                self.utilities.speak_selected_cell_range(event.source)
                return True
            if self._present_row_and_column_selection_change(event.source):
                return True
            self.utilities.handle_cell_selection_change(event.source)
            return True

        return super()._on_selection_changed(event)
