# Orca
#
# Copyright 2005-2009 Sun Microsystems Inc.
# Copyright 2010 Orca Team.
# Copyright 2014-2025 Igalia, S.L.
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

# pylint: disable=too-many-boolean-expressions
# pylint: disable=too-many-branches
# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-lines
# pylint: disable=too-many-locals
# pylint: disable=too-many-return-statements
# pylint: disable=too-many-statements

"""Provides support for accessing user-agent-agnostic web-content."""

from __future__ import annotations

from typing import TYPE_CHECKING

from gi.repository import GLib

from orca import (
    ax_cache_manager,
    braille_presenter,
    caret_navigator,
    debug,
    document_presenter,
    focus_manager,
    input_event_manager,
    live_region_presenter,
    messages,
    presentation_manager,
    say_all_presenter,
    speech_manager,
    speech_presenter,
    structural_navigator,
    table_navigator,
    text_selection_manager,
    text_selection_presenter,
)
from orca.ax_event_synthesizer import AXEventSynthesizer
from orca.ax_object import AXObject
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities
from orca.enums import (
    ActivePresentationMode,
    BraillePanDirection,
    CaretSetReason,
    PresentationReason,
    StructuralNavigationMode,
    TextEventReason,
    TextUnit,
)
from orca.event_utilities import EventUtilities
from orca.label_inference import LabelInference
from orca.scripts import default

from .braille_generator import BrailleGenerator
from .script_utilities import Utilities
from .speech_generator import SpeechGenerator

if TYPE_CHECKING:
    from gi.repository import Atspi


class Script(default.Script):
    """Provides support for accessing user-agent-agnostic web-content."""

    _FIND_ENTRY_NAVIGATION_REASONS = (
        TextEventReason.NAVIGATION_BY_CHARACTER,
        TextEventReason.NAVIGATION_BY_WORD,
        TextEventReason.NAVIGATION_TO_LINE_BOUNDARY,
    )
    _EDITING_REASONS = (
        TextEventReason.TYPING,
        TextEventReason.TYPING_ECHOABLE,
        TextEventReason.DELETE,
        TextEventReason.BACKSPACE,
    )

    # Type annotations to override the base class types
    utilities: Utilities
    caret_navigator: caret_navigator.CaretNavigator

    def __init__(self, app: Atspi.Accessible) -> None:
        self._selection_braille_id = 0
        self._label_inference = LabelInference(self)
        super().__init__(app)

        self._present_if_inactive = False
        self._default_sn_mode = StructuralNavigationMode.DOCUMENT
        self._default_caret_navigation_enabled: bool = True

        self._loading_content = False
        self._last_mouse_button_position = None, -1

    def deactivate(self) -> None:
        """Called when this script is deactivated."""

        self._cancel_selection_braille_update()
        self._loading_content = False
        document_presenter.get_presenter().reset_find_announcement_state()
        self._last_mouse_button_position = None, -1
        self.utilities.clear_cached_objects()
        super().deactivate()

    def _create_braille_generator(self) -> BrailleGenerator:
        """Creates and returns the braille generator for this script."""

        return BrailleGenerator(self)

    def get_label_inference(self) -> LabelInference:
        """Returns the label inference functionality for this script."""

        return self._label_inference

    def _create_speech_generator(self) -> SpeechGenerator:
        """Creates and returns the speech generator for this script."""

        return SpeechGenerator(self)

    def get_utilities(self) -> Utilities:
        """Returns the utilities for this script."""

        return Utilities(self)

    def is_loading_content(self) -> bool:
        """Returns True if we're currently loading content."""

        return self._loading_content

    def say_character(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        emit_region_changed: bool = True,
    ) -> None:
        """Speaks the character at the specified offset."""

        tokens = ["WEB: Say character for", obj, "offset", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if not self.utilities.in_document_content(obj):
            msg = "WEB: Object is not in document content."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            super().say_character(obj, offset, emit_region_changed=emit_region_changed)
            return

        contents: list[tuple[Atspi.Accessible, int, int, str]] | None = None
        if self.utilities.treat_as_end_of_line(obj, offset) and AXObject.supports_text(obj):
            char = AXText.get_character_at_offset(obj, offset, ensure_whole_characters=True)[0]
            if char == "\ufffc":
                char = ""
            contents = [(obj, offset, offset + 1, char)]
        else:
            contents = self.utilities.get_character_contents_at_offset(obj, offset)

        if not contents:
            return

        obj, start, end, string = contents[0]
        if emit_region_changed:
            focus_manager.get_manager().emit_region_changed(
                obj,
                start,
                end,
                mode=ActivePresentationMode.CARET_TRACKING,
            )

        speech_pres = speech_presenter.get_presenter()
        if start > 0 and string == "\n":
            if speech_pres.get_speak_blank_lines():
                presentation_manager.get_manager().speak_message(messages.BLANK)
                return

        presenter = presentation_manager.get_manager()
        if string:
            run = speech_pres.present_text_attribute_state(obj, start, string)
            if run and run[1] <= start < run[2]:
                language, _, dialect = run[0].get("language", "").partition("-")
            else:
                language, dialect = self.utilities.get_language_and_dialect_for_substring(
                    obj, start, start + 1
                )
            presenter.speak_character(string, obj=obj, language=language, dialect=dialect)
        else:
            presenter.speak_contents(contents, prior_obj=obj)

        AXUtilities.set_last_text_unit_spoken(TextUnit.CHAR)

    def say_word(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        emit_region_changed: bool = True,
    ) -> None:
        """Speaks the word at the specified offset."""

        tokens = ["WEB: Say word for", obj, "offset", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if not self.utilities.in_document_content(obj):
            msg = "WEB: Object is not in document content."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            super().say_word(obj, offset, emit_region_changed=emit_region_changed)
            return

        if input_event_manager.get_manager().last_event_was_right():
            offset -= 1

        word_contents = self.utilities.get_word_contents_at_offset(obj, offset, use_cache=True)
        text_obj, start_offset, end_offset, _word = word_contents[0]
        if emit_region_changed:
            focus_manager.get_manager().emit_region_changed(
                text_obj,
                start_offset,
                end_offset,
                mode=ActivePresentationMode.CARET_TRACKING,
            )

        speech_pres = speech_presenter.get_presenter()
        speech_pres.present_text_attribute_state(text_obj, start_offset)
        speech_pres.speak_word(self, obj, offset)
        AXUtilities.set_last_text_unit_spoken(TextUnit.WORD)

    def present_object(
        self,
        obj: Atspi.Accessible,
        offset: int | None = None,
        prior_obj: Atspi.Accessible | None = None,
        *,
        generate_speech: bool = True,
        generate_braille: bool = True,
        reason: PresentationReason | None = None,
    ) -> None:
        if obj is None:
            return

        if not self.utilities.in_document_content(obj) or AXUtilities.is_document(obj):
            super().present_object(
                obj,
                offset=offset,
                prior_obj=prior_obj,
                generate_speech=generate_speech,
                generate_braille=generate_braille,
                reason=reason,
            )
            return

        mode, _obj = focus_manager.get_manager().get_active_mode_and_object_of_interest()
        if mode in [ActivePresentationMode.OBJECT_NAVIGATOR, ActivePresentationMode.MOUSE_REVIEW]:
            super().present_object(
                obj,
                offset=offset,
                prior_obj=prior_obj,
                generate_speech=generate_speech,
                generate_braille=generate_braille,
                reason=reason,
            )
            return

        is_where_am_i = reason in (
            PresentationReason.WHERE_AM_I_BASIC,
            PresentationReason.WHERE_AM_I_DETAILED,
        )

        if AXUtilities.is_status_bar(obj) or AXUtilities.is_alert(obj):
            if not is_where_am_i and not document_presenter.get_presenter().in_focus_mode(self.app):
                self.utilities.move_caret(obj, 0, reason=CaretSetReason.OBJECT_PRESENTATION)
            super().present_object(
                obj,
                offset=offset,
                prior_obj=prior_obj,
                generate_speech=generate_speech,
                generate_braille=generate_braille,
                reason=reason,
            )
            return

        prior_reason = None
        if is_where_am_i:
            prior_obj = prior_obj or obj
        elif caret_navigator.get_navigator().last_input_event_was_navigation_command():
            prior_reason = "caret navigation command"
        elif structural_navigator.get_navigator().last_input_event_was_navigation_command():
            prior_reason = "structural navigation command"
        elif table_navigator.get_navigator().last_input_event_was_navigation_command():
            prior_reason = "table navigation command"
        elif AXUtilities.get_table(obj):
            prior_reason = "object in table"

        if prior_obj is None and prior_reason:
            document = self.utilities.active_document()
            position = focus_manager.get_manager().get_reading_position(self, document, prior=True)
            prior_obj = position.obj if position else None
            tokens = [
                "WEB: Using prior position for presentation:",
                prior_reason,
                ". Object:",
                prior_obj,
                "offset:",
                position.offset if position else -1,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            if prior_obj is None:
                _root, prior_obj, prior_offset = (
                    focus_manager.get_manager().resolve_reading_position(
                        self,
                        document,
                        search_if_needed=False,
                    )
                )
                tokens = ["WEB: Using:", prior_obj, prior_offset, "as the prior reading position."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        document = self.utilities.get_document_for_object(obj)
        obj = AXEventSynthesizer.scroll_to_center(obj, start_offset=0, root=document)
        if obj is None:
            msg = "WEB: Scroll target was destroyed and could not be relocated. Skipping."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        # Editors like VSCode use the entry role for the code editor.
        if AXUtilities.is_entry(obj):
            if not is_where_am_i and not document_presenter.get_presenter().in_focus_mode(self.app):
                self.utilities.move_caret(obj, 0, reason=CaretSetReason.OBJECT_PRESENTATION)
            super().present_object(
                obj,
                offset=offset,
                prior_obj=prior_obj,
                generate_speech=generate_speech,
                generate_braille=generate_braille,
                reason=reason,
            )
            return

        tokens = ["WEB: Presenting object", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        # We shouldn't use cache in this method, because if the last thing we presented
        # included this object and offset (e.g. a Say All or Mouse Review), we're in
        # danger of presented irrelevant context.
        effective_offset = offset if offset is not None else 0
        contents = self.utilities.get_object_contents_at_offset(
            obj, effective_offset, use_cache=False
        )
        if (
            not is_where_am_i
            and contents
            and contents[0]
            and not document_presenter.get_presenter().in_focus_mode(self.app)
        ):
            self.utilities.move_caret(
                contents[0][0], contents[0][1], reason=CaretSetReason.OBJECT_PRESENTATION
            )
            if text_selection_manager.get_manager().has_known_selection(contents[0][0]):
                text_selection_presenter.get_presenter().present_text_selection_change(
                    self,
                    contents[0][0],
                )
        presenter = presentation_manager.get_manager()
        if generate_braille:
            if reason is not None and reason.is_state_change():
                braille_presenter.get_presenter().present_generated_braille(
                    self, obj, prior_obj=prior_obj, reason=reason
                )
            else:
                presenter.display_contents(contents)
        if generate_speech:
            presenter.speak_contents(
                contents,
                prior_obj=prior_obj,
                reason=reason,
            )

    def _cancel_selection_braille_update(self) -> None:
        """Cancels a pending braille update for a selection."""

        if self._selection_braille_id:
            GLib.source_remove(self._selection_braille_id)
            self._selection_braille_id = 0

    def _flush_selection_braille(
        self, obj: Atspi.Accessible, focus: Atspi.Accessible | None
    ) -> bool:
        """Refreshes braille if the queued caret event was ignored."""

        self._selection_braille_id = 0
        if focus == focus_manager.get_manager().get_locus_of_focus():
            self.update_braille(obj)
        return GLib.SOURCE_REMOVE

    def _update_braille_caret_position(self, obj: Atspi.Accessible) -> None:
        """Try to reposition the cursor without having to do a full update."""

        self._update_braille(obj, None, reposition_cursor=True)

    def update_braille(
        self,
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> None:
        """Updates the braille display to show the given object."""

        self._update_braille(obj, offset, reposition_cursor=False)

    def _update_braille(
        self, obj: Atspi.Accessible, offset: int | None, *, reposition_cursor: bool
    ) -> None:
        """Updates braille, reusing the current line when possible after a caret move."""

        presenter = braille_presenter.get_presenter()
        if not presenter.use_braille():
            return

        if self._selection_braille_id:
            self._cancel_selection_braille_update()
            # Refresh the selection indicators along with the cursor.
            reposition_cursor = False

        tokens = ["WEB: updating braille for", obj, "offset:", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True, stack=True)

        focus_mode = document_presenter.get_presenter().in_focus_mode(self.app)
        simple_text = (reposition_cursor or focus_mode) and "\ufffc" not in AXText.get_all_text(obj)
        if simple_text and reposition_cursor and presenter.try_reposition_cursor(obj):
            return

        is_inline_editable = AXUtilities.is_editable(
            AXObject.get_parent(obj)
        ) and AXUtilities.is_inline_element(obj)
        if simple_text and focus_mode and not is_inline_editable:
            tokens = ["WEB: updating braille in focus mode", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            super().update_braille(obj, offset=offset)
            return

        document = self.utilities.get_top_level_document_for_object(obj)
        if not document:
            tokens = ["WEB: updating braille for non-document object", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            super().update_braille(obj, offset=offset)
            return

        is_content_editable = self.utilities.is_content_editable_with_embedded_objects(obj)

        handled_reason = None
        if caret_navigator.get_navigator().last_input_event_was_navigation_command():
            handled_reason = "caret navigation command"
        elif structural_navigator.get_navigator().last_input_event_was_navigation_command():
            handled_reason = "structural navigation command"
        elif table_navigator.get_navigator().last_input_event_was_navigation_command():
            handled_reason = "table navigation command"
        elif is_content_editable or is_inline_editable:
            handled_reason = "content editable"
        elif AXUtilities.is_plain_text(document):
            handled_reason = "plain text document"
        elif input_event_manager.get_manager().last_event_was_caret_selection():
            handled_reason = "caret selection"
            if (
                offset is None
                and not reposition_cursor
                and not focus_mode
                and (caret := self.get_queued_event("object:text-caret-moved"))
                and (
                    caret.source == obj
                    or self.utilities.get_top_level_document_for_object(caret.source) == document
                )
            ):
                focus = focus_manager.get_manager().get_locus_of_focus()
                self._selection_braille_id = GLib.idle_add(
                    self._flush_selection_braille, obj, focus, priority=GLib.PRIORITY_LOW
                )
                return
        elif (
            last_caret_set := AXUtilities.get_last_caret_set()
        ) is not None and last_caret_set.reason == CaretSetReason.BRAILLE_PANNING:
            handled_reason = "braille panning"
        elif (
            not focus_mode
            and (obj == document or not AXUtilities.is_focusable(obj))
            and "\ufffc" in AXText.get_all_text(obj)
        ):
            handled_reason = "embedded objects"

        if not handled_reason:
            tokens = ["WEB: updating braille for unhandled navigation type", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            super().update_braille(obj, offset=offset)
            return

        tokens = ["WEB: updating braille via line contents:", handled_reason, obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        use_caret = False
        if offset is None:
            focus = focus_manager.get_manager()
            if (
                focus_mode
                and not reposition_cursor
                and (is_content_editable or is_inline_editable)
                and obj == focus.get_locus_of_focus()
            ):
                # An edit can update braille before we process the caret move.
                caret = self.get_queued_event("object:text-caret-moved")
                if caret and caret.source == obj and caret.detail1 >= 0:
                    offset = caret.detail1
                else:
                    offset = AXText.get_caret_offset(obj)
                use_caret = offset >= 0
            if offset is None or offset < 0:
                _root, obj, offset = focus.resolve_reading_position(self, document)
        if offset > 0 and is_content_editable and self.utilities.treat_as_text_object(obj):
            offset = min(offset, AXText.get_character_count(obj))

        position = focus_manager.ReadingPosition(document, obj, offset) if use_caret else None
        manager = presentation_manager.get_manager()
        with manager.stable_tree_scope_for(obj):
            contents = self.utilities.get_line_contents_at_offset(obj, offset)
            manager.display_contents(contents, position=position)

    def handle_braille_pan_at_edge(
        self,
        direction: BraillePanDirection,
    ) -> bool | None:
        """Handles braille panning when the presenter reaches the edge of a line."""

        if not self.utilities.in_document_content():
            return super().handle_braille_pan_at_edge(direction)

        root, obj, offset = focus_manager.get_manager().resolve_reading_position(self)
        if direction == BraillePanDirection.LEFT:
            contents = self.utilities.get_previous_line_contents(obj, offset)
        else:
            contents = self.utilities.get_next_line_contents(obj, offset)
        if not contents:
            return False

        obj, start, _end, _string = contents[0]
        self.utilities.move_caret(obj, start, root=root, reason=CaretSetReason.BRAILLE_PANNING)
        self.update_braille(obj, offset=start)
        presenter = braille_presenter.get_presenter()
        if direction == BraillePanDirection.LEFT:
            presenter.pan_to_end()
        else:
            presenter.pan_to_beginning()
        return True

    def locus_of_focus_changed(
        self,
        event: Atspi.Event | None,
        old_focus: Atspi.Accessible | None,
        new_focus: Atspi.Accessible | None,
        *,
        caret_offset: int | None = None,
    ) -> bool:
        """Handles changes of focus of interest. Returns True if this script did all needed work."""

        tokens = ["WEB: Focus changing from", old_focus, "to", new_focus]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if new_focus and not AXObject.is_valid(new_focus):
            return True

        if new_focus and AXObject.is_dead(new_focus):
            return True

        document = self.utilities.get_top_level_document_for_object(new_focus)
        if not document and self.utilities.is_document(new_focus):
            document = new_focus

        sn_navigator = structural_navigator.get_navigator()
        last_command_was_struct_nav = sn_navigator.last_input_event_was_navigation_command()

        if not document:
            msg = "WEB: Locus of focus changed to non-document obj"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            document_presenter.get_presenter().reset_find_announcement_state()

            old_document = self.utilities.get_top_level_document_for_object(old_focus)
            if not document and self.utilities.is_document(old_focus):
                old_document = old_focus

            if old_focus and not old_document:
                msg = "WEB: Not refreshing grabs because we weren't in a document before"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

            if (
                last_command_was_struct_nav
                and sn_navigator.get_mode(self) == StructuralNavigationMode.GUI
            ):
                msg = "WEB: Not refreshing grabs: Last command was GUI structural navigation"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

            reason = "locus of focus no longer in document"
            document_presenter.get_presenter().suspend_navigators(
                self, suspended=True, reason=reason
            )
            return False

        supplied_offset = caret_offset
        if caret_offset is None:
            caret_offset = 0
            if self.utilities.in_find_container(old_focus) or (
                self.utilities.is_document(new_focus)
                and old_focus == focus_manager.get_manager().get_active_window()
            ):
                _root, position_obj, position_offset = (
                    focus_manager.get_manager().resolve_reading_position(self, document)
                )
                if position_obj and AXObject.is_valid(position_obj):
                    new_focus, caret_offset = position_obj, position_offset

            if AXUtilities.is_unknown_or_redundant(new_focus):
                msg = "WEB: Event source has bogus role. Likely browser bug."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                new_focus, _offset = self.utilities.get_first_reading_position(new_focus, 0)

            if self.utilities.treat_as_text_object(new_focus):
                text_offset = AXText.get_caret_offset(new_focus)
                if 0 <= text_offset <= AXText.get_character_count(new_focus):
                    caret_offset = text_offset

            focus_manager.get_manager().set_reading_position(
                self, new_focus, caret_offset, root=document
            )
        self.update_braille(new_focus, offset=supplied_offset)

        contents = None
        last_command_was_caret_nav = (
            caret_navigator.get_navigator().last_input_event_was_navigation_command()
        )
        last_command_was_struct_nav = (
            last_command_was_struct_nav
            or table_navigator.get_navigator().last_input_event_was_navigation_command()
        )
        manager = input_event_manager.get_manager()
        last_command_was_line_nav = (
            manager.last_event_was_line_navigation() and not last_command_was_caret_nav
        )

        if (
            manager.last_event_was_mouse_button()
            and event
            and event.type.startswith("object:text-caret-moved")
        ):
            msg = "WEB: Last input event was mouse button. Generating line."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        elif (
            self.utilities.is_content_editable_with_embedded_objects(new_focus)
            and not (AXUtilities.is_table_cell(new_focus) and AXObject.get_name(new_focus))
            and (
                last_command_was_caret_nav
                or last_command_was_struct_nav
                or last_command_was_line_nav
                or self.utilities.focus_entered_content_editable(old_focus, new_focus)
            )
        ):
            tokens = ["WEB: New focus", new_focus, "content editable. Generating line."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        elif AXUtilities.is_anchor(new_focus):
            tokens = ["WEB: New focus", new_focus, "is anchor. Generating line."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, 0)
        elif (
            input_event_manager.get_manager().last_event_was_page_navigation()
            and not AXUtilities.get_table(new_focus)
            and not AXUtilities.is_feed_article(new_focus)
        ):
            tokens = ["WEB: New focus", new_focus, "was scrolled to. Generating line."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        elif AXUtilities.is_heading_or_caption(new_focus):
            tokens = ["WEB: New focus", new_focus, "is heading or caption. Generating object."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.utilities.get_object_contents_at_offset(new_focus, 0)
        elif self.utilities.caret_moved_to_same_page_fragment(event, old_focus):
            assert event is not None
            tokens = ["WEB: Source", event.source, "is same page fragment. Generating line."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        elif (
            event
            and event.type.startswith("object:children-changed:remove")
            and document_presenter.get_presenter().is_focus_mode_widget(self, new_focus)
        ):
            tokens = [
                "WEB: New focus",
                new_focus,
                "is recovery from removed child. Generating speech.",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        elif last_command_was_line_nav and not AXObject.is_valid(old_focus):
            msg = "WEB: Last input event was line nav; old_focus is invalid. Generating line."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        elif (
            last_command_was_line_nav and event and event.type.startswith("object:children-changed")
        ):
            msg = "WEB: Last input event was line nav and children changed. Generating line."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            contents = self.utilities.get_line_contents_at_offset(new_focus, caret_offset)
        else:
            tokens = ["WEB: New focus", new_focus, "is not a special case. Generating speech."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if new_focus and AXObject.is_dead(new_focus):
            msg = "WEB: New focus has since died"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            if self._get_queued_event("object:state-changed:focused", detail1=True):
                msg = "WEB: Have matching focused event. Not speaking contents"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

        presentation_manager.get_manager().interrupt_if_needed_for_focus_change(
            old_focus, new_focus, event
        )

        if contents:
            presentation_manager.get_manager().speak_contents(contents, prior_obj=old_focus)
        else:
            presentation_manager.get_manager().present_object(
                self,
                new_focus,
                generate_braille=False,
                prior_obj=old_focus,
            )

        document_presenter.get_presenter().update_mode_if_needed(
            self, old_focus, new_focus, event=event
        )
        return True

    def _on_active_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:active accessibility events."""

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not event.detail1:
            msg = "WEB: Ignoring because event source is now inactive"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_dialog_or_alert(event.source):
            msg = "WEB: Event handled: Setting locusOfFocus to event source"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, event.source)
            return True

        if event.source == focus_manager.get_manager().get_locus_of_focus():
            with ax_cache_manager.stable_tree_scope():
                status = AXUtilities.get_current_item_status_string(event.source)
                if status:
                    self.update_braille(event.source)
                    if not speech_presenter.get_presenter().get_only_speak_displayed_text():
                        presentation_manager.get_manager().speak_message(status)
                    return True

        return False

    def _on_busy_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:busy accessibility events."""

        live_region_presenter.get_presenter().handle_busy_changed(self, event)

        if AXUtilities.has_no_size(event.source):
            msg = "WEB: Ignoring event from page with no size."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not AXUtilities.get_uri(event.source):
            msg = "WEB: Ignoring event from page with no URI."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        AXUtilities.clear_all_cache_now(event.source, "busy-changed event.")

        if event.detail1 and self._loading_content:
            msg = "WEB: Ignoring: Already loading document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        active_document = self.utilities.active_document()
        if active_document and active_document != event.source:
            msg = "WEB: Ignoring: Event source is not active document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        focus = focus_manager.get_manager().get_locus_of_focus()
        if not AXUtilities.is_document_web(event.source) and not AXUtilities.is_ancestor(
            focus,
            event.source,
            inclusive=True,
        ):
            msg = "WEB: Ignoring: Not document and not something we're in"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.get_document_for_object(AXObject.get_parent(event.source)):
            msg = "WEB: Ignoring: Event source is nested document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        _root, obj, offset = focus_manager.get_manager().resolve_reading_position(
            self, active_document
        )
        if not AXObject.is_valid(obj):
            self.utilities.clear_content_cache()
            if active_document is not None:
                focus_manager.get_manager().clear_reading_position(self, active_document)

        should_present = True
        mgr = speech_presenter.get_presenter()
        if mgr.get_only_speak_displayed_text():
            should_present = False
            msg = "WEB: Not presenting due to settings"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif not AXUtilities.is_showing_or_visible(event.source):
            should_present = False
            msg = "WEB: Not presenting because source is not showing or visible"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif not AXUtilities.get_uri(event.source):
            should_present = False
            msg = "WEB: Not presenting because source lacks URI"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif (
            not event.detail1
            and document_presenter.get_presenter().in_focus_mode(self.app)
            and AXObject.is_valid(obj)
        ):
            should_present = False
            tokens = ["WEB: Not presenting due to focus mode for", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        elif not mgr.use_verbose_speech():
            should_present = not event.detail1
            tokens = ["WEB: Brief verbosity set. Should present", obj, ":", should_present]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if event.detail1 and AXUtilities.is_ancestor(focus, event.source, inclusive=True):
            presentation_manager.get_manager().interrupt_presentation()

        if should_present and AXUtilities.get_uri(event.source).startswith("http"):
            if event.detail1:
                presentation_manager.get_manager().present_message(messages.PAGE_LOADING_START)
            elif AXObject.get_name(event.source):
                text = (
                    messages.PAGE_LOADING_END_NAMED % AXObject.get_name(event.source)
                    if mgr.use_verbose_speech()
                    else AXObject.get_name(event.source)
                )
                presentation_manager.get_manager().present_message(text)
            else:
                presentation_manager.get_manager().present_message(messages.PAGE_LOADING_END)

        self._loading_content = event.detail1
        if event.detail1:
            return True

        self.utilities.clear_cached_objects()
        if AXObject.is_dead(obj):
            obj = None

        if (
            not focus_manager.get_manager().focus_is_dead()
            and not self.utilities.in_document_content(focus)
            and AXUtilities.is_focused(focus)
        ):
            msg = "WEB: Not presenting content, focus is outside of document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if document_presenter.get_presenter().get_page_summary_on_load() and should_present:
            tokens = ["WEB: Getting page summary for", event.source]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            summary = AXUtilities.get_document_summary(event.source)
            if summary:
                presentation_manager.get_manager().present_message(summary)

        _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self)
        if not AXUtilities.is_busy(event.source):
            document_presenter.get_presenter().update_mode_if_needed(self, focus, obj)

        if not obj:
            msg = "WEB: Could not resolve reading position"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if document_presenter.get_presenter().is_focus_mode_widget(self, obj):
            tokens = ["WEB: Setting locus of focus to focusModeWidget", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, obj)
            return True

        if self.utilities.is_link(obj) and AXUtilities.is_focused(obj):
            tokens = ["WEB: Setting locus of focus to focused link", obj, ". No SayAll."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, obj)
            return True

        if offset > 0:
            tokens = ["WEB: Setting locus of focus to", obj, ". No SayAll"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, obj)
            return True

        if not AXUtilities.is_focused(focus_manager.get_manager().get_locus_of_focus()):
            tokens = ["WEB: Setting locus of focus to", obj, "(no notification)"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            focus_manager.get_manager().set_locus_of_focus(event, obj, notify_script=False)

        fragment = AXUtilities.get_document_uri_fragment(event.source)
        should_say_all = (
            document_presenter.get_presenter().get_say_all_on_load()
            and speech_manager.get_manager().get_speech_is_enabled_and_not_muted()
        )
        if not fragment and not should_say_all:
            msg = "WEB: Not doing SayAll due to sayAllOnLoad being False or speech being off"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            manager = presentation_manager.get_manager()
            if obj == event.source:
                first, start = self.utilities.get_first_reading_position(obj, offset)
                with manager.stable_tree_scope_for(first):
                    contents = self.utilities.get_line_contents_at_offset(first, start)
                    # Speech needs the previous position. Braille needs the new one for the cursor.
                    manager.speak_contents(contents)
                    if first != obj or start != offset:
                        focus_manager.get_manager().set_reading_position(
                            self, first, start, root=obj
                        )
                    manager.display_contents(contents)
            else:
                self.update_braille(obj)
                manager.speak_contents(self.utilities.get_line_contents_at_offset(obj, offset))
            return True

        self.update_braille(obj)
        if fragment:
            msg = "WEB: Not doing SayAll due to page fragment"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        else:
            msg = "WEB: Doing SayAll"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            say_all_presenter.get_presenter().say_all(self, obj=obj, offset=offset, interrupt=False)

        return True

    def _on_caret_moved(self, event: Atspi.Event) -> bool:
        """Callback for object:text-caret-moved accessibility events."""

        reason = EventUtilities.get_text_event_reason(event)
        if reason == TextEventReason.BRAILLE_PANNING:
            msg = "WEB: Ignoring caret-moved event that is a side effect of braille panning"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        source = event.source
        document = self.utilities.get_top_level_document_for_object(source)
        if not document:
            if (
                self.utilities.in_find_container()
                and reason not in self._FIND_ENTRY_NAVIGATION_REASONS
            ):
                msg = "WEB: Event handled: Presenting find results"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                document_presenter.get_presenter().present_find_results(source, event.detail1)
                return True

            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        parent = AXObject.get_parent(source)
        if AXUtilities.is_entry(parent) and AXObject.get_index_in_parent(source) < 0:
            msg = "WEB: Ignoring caret event from excluded entry child"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if (
            reason in self._SELECTION_REASONS
            and (
                command := text_selection_manager.get_manager().get_current_selection_command(
                    document
                )
            )
            is not None
        ):
            # Clearing a selection can produce only a caret event.
            if (
                command.get_selection_anchor() is None
                and AXUtilities.get_cached_selected_text(source)[0]
            ):
                if command.should_notify_user():
                    text_selection_presenter.get_presenter().present_text_selection_change(
                        self, source
                    )
                else:
                    text_selection_manager.get_manager().update_state_for_unpresentable_selection_change(
                        source
                    )
                self.update_braille(source)
                return True
            msg = "WEB: Ignoring caret-moved event caused by Orca's text selection"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        # TODO - JD: Make this a TextEventReason.
        if caret_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Event ignored: Last command was caret nav"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        # TODO - JD: Make this a TextEventReason.
        if structural_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Event ignored: Last command was struct nav"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        # TODO - JD: Make this a TextEventReason.
        if table_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Event ignored: Last command was table nav"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.SAY_ALL:
            msg = "WEB: Event handled: SayAll triggered"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.MOUSE_PRIMARY_BUTTON:
            position = focus_manager.get_manager().get_reading_position(self, document)
            obj = position.obj if position else None
            if position and source == obj and event.detail1 == position.offset:
                msg = "WEB: Event is for the current reading position."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            if (source, event.detail1) == self._last_mouse_button_position:
                msg = "WEB: Event is for the last mouse button position."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            self._last_mouse_button_position = source, event.detail1

            msg = "WEB: Event handled: Last command was mouse button"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            notify = not AXUtilities.is_entry_descendant(obj, inclusive=True)
            focus_manager.get_manager().set_locus_of_focus(
                event,
                source,
                notify_script=notify,
                force=True,
                caret_offset=event.detail1,
                root=document,
            )
            return True

        if reason == TextEventReason.FOCUS_CHANGE:
            msg = "WEB: Event ignored: Caret moved due to focus change."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.event_is_from_locus_of_focus_document(event):
            msg = "WEB: Event ignored: Not from locus of focus document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.UI_UPDATE:
            msg = "WEB: Event ignored: Caret moved due to UI update."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        focus = focus_manager.get_manager().get_locus_of_focus()
        if reason in self._EDITING_REASONS:
            debug.print_tokens(
                debug.LEVEL_INFO, ["WEB: Updating reading position due to", reason], timestamp=True
            )
            if (
                source == focus
                and event.detail1 >= 0
                and document_presenter.get_presenter().in_focus_mode(self.app)
                and focus_manager.get_manager().get_reading_position(self, document)
                != (document, source, event.detail1)
            ):
                focus_manager.get_manager().set_reading_position(
                    self, source, event.detail1, root=document, update_cursor_history=True
                )
            else:
                focus_manager.get_manager().set_last_cursor_position(
                    source, event.detail1, root=document
                )
            return True

        i_e_manager = input_event_manager.get_manager()
        if (
            AXUtilities.is_item_for_editable_combo_box(focus, source)
            and not i_e_manager.last_event_was_character_navigation()
            and not i_e_manager.last_event_was_line_boundary_navigation()
        ):
            msg = "WEB: Event ignored: Editable combobox noise"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        textless = not (
            self.utilities.treat_as_text_object(source) or AXUtilities.is_editable(source)
        )
        is_fragment = (
            reason != TextEventReason.NAVIGATION_BY_PAGE
            and not (textless and source == focus)
            and self.utilities.caret_moved_to_same_page_fragment(event)
        )
        if textless and not is_fragment:
            if reason in self._SELECTION_REASONS:
                text_selection_presenter.get_presenter().present_text_selection_change(self, source)
                self.update_braille(source)
                return True
            msg = "WEB: Event ignored: Was for non-editable object we're treating as textless"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        notify = force = handled = False

        in_focus_mode = document_presenter.get_presenter().in_focus_mode(self.app)
        if in_focus_mode:
            obj, offset = source, event.detail1
        else:
            obj, offset = self.utilities.get_first_reading_position(source, event.detail1)

        if reason == TextEventReason.NAVIGATION_BY_PAGE:
            msg = "WEB: Caret moved due to scrolling."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            notify = force = handled = True

        elif is_fragment:
            msg = "WEB: Caret moved to fragment."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            notify = force = handled = True
            if not self.utilities.get_caret_policy().can_contain_reading_position(obj):
                next_obj, next_offset = self.utilities.get_next_reading_position(obj, offset)
                if next_obj is not None:
                    obj, offset = next_obj, next_offset

        elif reason == TextEventReason.UNKNOWN and source != focus:
            msg = "WEB: Event ignored: Reason is unknown and source is not the locus of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        elif reason in (
            TextEventReason.NAVIGATION_BY_CHARACTER,
            TextEventReason.NAVIGATION_BY_WORD,
        ):
            debug.print_tokens(
                debug.LEVEL_INFO, ["WEB: Caret moved due to", reason], timestamp=True
            )
            if (
                in_focus_mode
                and not AXUtilities.is_editable(source)
                and (obj, offset) == focus_manager.get_manager().get_last_cursor_position()
            ):
                msg = "WEB: Event ignored. In focus mode and caret hasn't moved."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                handled = True

        tokens = [
            "WEB: Setting reading position and focus to: ",
            obj,
            ", ",
            offset,
            ", notify:",
            notify,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        focus_manager.get_manager().set_locus_of_focus(
            event, obj, notify_script=notify, force=force, caret_offset=offset, root=document
        )
        # Moving focus saves the caret position, so the default script will
        # ignore this event even if it is the only one clearing a selection.
        if reason in self._SELECTION_REASONS and not in_focus_mode and obj != focus:
            if (
                text_selection_manager.get_manager().has_cached_selection(document)
                and not AXUtilities.get_cached_selected_text(obj)[0]
            ):
                text_selection_presenter.get_presenter().present_text_selection_change(self, obj)
            self._update_braille_caret_position(obj)
            return True
        return handled

    def _on_checked_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:checked accessibility events."""

        msg = "WEB: This event is is handled by the toolkit or default script."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return False

    def _on_children_added(self, event: Atspi.Event) -> bool:
        """Callback for object:children-changed:add accessibility events."""

        AXUtilities.clear_all_cache_now(event.source, "children-changed event.")

        document = self.utilities.get_top_level_document_for_object(event.source)
        if not document:
            msg = "WEB: Could not get document for event source"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if AXUtilities.is_live_region(event.source):
            msg = "WEB: Ignoring event from live region."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        focus = focus_manager.get_manager().get_locus_of_focus()
        if event.source == focus:
            msg = "WEB: Dumping cache: source is focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.utilities.dump_cache(document, preserve_position=True)
        elif focus_manager.get_manager().focus_is_dead():
            msg = "WEB: Dumping cache: dead focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.utilities.dump_cache(document, preserve_position=True)
        elif AXUtilities.find_ancestor(focus, lambda x: x == event.source):
            msg = "WEB: Dumping cache: source is ancestor of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.utilities.dump_cache(document, preserve_position=True)
        else:
            msg = "WEB: Not dumping full cache"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.utilities.clear_cached_objects()

        if self._loading_content:
            msg = "WEB: Ignoring because document content is being loaded."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not AXObject.is_valid(document):
            tokens = ["WEB: Ignoring because", document, "is not valid."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if AXUtilities.is_busy(document):
            tokens = ["WEB: Ignoring because", document, "is busy."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if AXUtilities.is_alert(event.any_data):
            msg = "WEB: Presenting event.any_data"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            presentation_manager.get_manager().interrupt_if_needed_for_object_presentation()
            self.present_object(event.any_data)

            focused = AXUtilities.get_focused_object(event.any_data)
            if focused:
                notify = not self.utilities.treat_as_text_object(focused)
                tokens = ["WEB: Setting locus of focus and reading position to", focused]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                focus_manager.get_manager().set_locus_of_focus(
                    event, focused, notify_script=notify, caret_offset=0, root=document
                )
            return True

        return False

    def _on_children_removed(self, event: Atspi.Event) -> bool:
        """Callback for object:children-changed:removed accessibility events."""

        AXUtilities.clear_all_cache_now(event.source, "children-changed event.")

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if self._loading_content:
            msg = "WEB: Ignoring because document content is being loaded."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_live_region(event.source):
            if self.utilities.handle_event_for_removed_child(event):
                msg = "WEB: Event handled for removed live-region child."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            else:
                msg = "WEB: Ignoring removal from live region."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        document = self.utilities.get_top_level_document_for_object(event.source)
        if document:
            focus = focus_manager.get_manager().get_locus_of_focus()
            if event.source == focus:
                msg = "WEB: Dumping cache: source is focus"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.utilities.dump_cache(document, preserve_position=True)
            elif focus_manager.get_manager().focus_is_dead():
                msg = "WEB: Dumping cache: dead focus"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.utilities.dump_cache(document, preserve_position=True)
            elif AXUtilities.find_ancestor(focus, lambda x: x == event.source):
                msg = "WEB: Dumping cache: source is ancestor of focus"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.utilities.dump_cache(document, preserve_position=True)
            else:
                msg = "WEB: Not dumping full cache"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.utilities.clear_cached_objects()

        if focus_manager.get_manager().in_say_all():
            msg = "WEB: Not updating focus for removed child during say all"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.handle_event_for_removed_child(event):
            msg = "WEB: Event handled for removed child."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_column_reordered(self, event: Atspi.Event) -> bool:
        """Callback for object:column-reordered accessibility events."""

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if event.source != AXUtilities.get_table(focus):
            msg = "WEB: focus is not in this table"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        presentation_manager.get_manager().present_message(messages.TABLE_REORDERED_COLUMNS)
        header = AXUtilities.find_ancestor_inclusive(focus, AXUtilities.is_table_header)
        order = AXUtilities.get_presentable_sort_order_from_header(header, include_name=True)
        if order:
            presentation_manager.get_manager().present_message(order)
        return True

    def _on_document_load_complete(self, event: Atspi.Event) -> bool:
        """Callback for document:load-complete accessibility events."""

        if AXUtilities.has_no_size(event.source):
            msg = "WEB: Ignoring event from page with no size."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        uri = AXUtilities.get_uri(event.source)
        if not uri:
            msg = "WEB: Ignoring event from page with no URI."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if uri.startswith("moz-extension"):
            tokens = ["WEB: Ignoring event from page with URI:", uri]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        AXUtilities.clear_all_cache_now(event.source, "load-complete event.")
        if self.utilities.get_document_for_object(AXObject.get_parent(event.source)):
            msg = "WEB: Ignoring: Event source is nested document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "WEB: Updating loading state and resetting live regions"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._loading_content = False
        live_region_presenter.get_presenter().reset()
        return True

    def _on_document_load_stopped(self, event: Atspi.Event) -> bool:
        """Callback for document:load-stopped accessibility events."""

        if not AXUtilities.get_uri(event.source):
            msg = "WEB: Ignoring event from page with no URI."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.get_document_for_object(AXObject.get_parent(event.source)):
            msg = "WEB: Ignoring: Event source is nested document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "WEB: Updating loading state"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._loading_content = False
        return True

    def _on_document_reload(self, event: Atspi.Event) -> bool:
        """Callback for document:reload accessibility events."""

        if not AXUtilities.get_uri(event.source):
            msg = "WEB: Ignoring event from page with no URI."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.get_document_for_object(AXObject.get_parent(event.source)):
            msg = "WEB: Ignoring: Event source is nested document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "WEB: Updating loading state"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._loading_content = True
        return True

    def _on_expanded_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:expanded accessibility events."""

        return False

    def _on_focused_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:focused accessibility events."""

        if not event.detail1:
            msg = "WEB: Ignoring because event source lost focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        source = event.source
        document = self.utilities.get_top_level_document_for_object(source)
        if not document:
            msg = "WEB: Could not get document for event source"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if focus_manager.get_manager().in_say_all():
            msg = "WEB: Ignoring focus change during say all"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        focus = focus_manager.get_manager().get_locus_of_focus()
        prev_document = self.utilities.get_top_level_document_for_object(focus)
        if prev_document != document:
            tokens = ["WEB: document changed from", prev_document, "to", document]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        elif document == source:
            msg = "WEB: Ignoring focus change to document ancestor of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_link(source) and AXUtilities.is_ancestor(focus, source):
            msg = "WEB: Ignoring focus change on link ancestor of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        last_was_navigation = (
            caret_navigator.get_navigator().last_input_event_was_navigation_command()
            or structural_navigator.get_navigator().last_input_event_was_navigation_command()
            or table_navigator.get_navigator().last_input_event_was_navigation_command()
        )
        if (
            last_was_navigation
            and prev_document == document
            and not self._get_queued_event("object:children-changed:remove", any_data=focus)
            and not AXObject.is_dead(focus)
        ):
            msg = "WEB: Event ignored: Last command was navigation"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if (
            prev_document == document
            and document_presenter.get_presenter().browse_mode_is_sticky(self.app)
            and not input_event_manager.get_manager().last_event_was_tab_navigation()
        ):
            msg = "WEB: Element claimed focus, but browse mode is sticky"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_embedded_descendant(source):
            if AXUtilities.is_tool_tip(source) and AXUtilities.is_ancestor(focus, source):
                msg = "WEB: Event believed to be side effect of tooltip navigation."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            msg = "WEB: Event handled: Setting locusOfFocus to embedded descendant"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            presentation_manager.get_manager().interrupt_if_needed_for_focus_change(
                focus, source, event
            )

            focus_manager.get_manager().set_locus_of_focus(event, source)
            return True

        if AXUtilities.is_editable(source):
            msg = "WEB: Event source is editable"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if AXUtilities.is_dialog_or_alert(source):
            if AXUtilities.is_ancestor(focus, source, inclusive=True):
                msg = "WEB: Ignoring event from ancestor of focus"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            else:
                msg = "WEB: Event handled: Setting locusOfFocus to event source"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                focus_manager.get_manager().set_locus_of_focus(event, source)
            return True

        manager = focus_manager.get_manager()
        position = manager.resolve_reading_position(
            self, document, search_if_needed=prev_document == document
        )
        _root, obj, offset = position
        tokens = ["WEB: Reading position is", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        valid = AXObject.is_valid(obj)
        recover_position = not valid or prev_document != document
        if recover_position:
            tokens = [
                "WEB: Clearing reading position - object",
                obj,
                "is not valid or document changed",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self.utilities.clear_content_cache()
            # Presenting the replacement needs the reading position from before the focus change.
            if not last_was_navigation or AXUtilities.is_document(source):
                manager.clear_reading_position(self, document)

            obj, offset = AXUtilities.find_reading_position(
                source, self.utilities.get_caret_policy(), self.utilities.is_document
            )
            # The document can regain focus before the browser exposes the caret at the match.
            if (
                obj == document
                and valid
                and position.obj != document
                and prev_document is None
                and focus is not None
                and self.utilities.in_find_container(focus)
            ):
                manager.set_locus_of_focus(
                    event, position.obj, caret_offset=position.offset, root=document
                )
                return True

            if obj:
                tokens = ["WEB: Updating focus and reading position to", obj, ", ", offset]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                manager.set_locus_of_focus(event, obj, caret_offset=offset, root=document)
            else:
                msg = "WEB: Search for reading position failed"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        if not (AXUtilities.is_focusable(source) and AXUtilities.is_focused(source)):
            msg = "WEB: Event ignored: Source is not focusable or focused"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not AXUtilities.is_document(source):
            msg = "WEB: Deferring to other scripts for handling non-document source"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not obj:
            msg = "WEB: Unable to find a valid reading position"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if input_event_manager.get_manager().last_event_was_page_navigation():
            cause = "Focus changed due to scrolling"
        elif AXUtilities.is_anchor(obj):
            cause = "Reading position is on an anchor"
        elif not (self.utilities.is_link(obj) and not AXUtilities.is_focused(obj)):
            cause = "Reading position is on a focused link or a non-link"
        elif self.utilities.is_child_of_current_fragment(obj):
            cause = "Reading position is in the current fragment"
        elif document == source and AXUtilities.get_document_uri_fragment(source):
            cause = "Document URI is fragment"
        else:
            return False

        if not recover_position:
            tokens = ["WEB: Setting locus of focus to", obj, "(", cause, ")"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            manager.set_locus_of_focus(event, obj, caret_offset=offset, root=document)
        return True

    def _on_mouse_button(self, event: Atspi.Event) -> bool:
        """Callback for mouse:button accessibility events."""

        return False

    def _on_name_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:property-change:accessible-name events."""

        if AXUtilities.is_frame(event.source):
            msg = "WEB: Ignoring name change for the browser window"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_row_reordered(self, event: Atspi.Event) -> bool:
        """Callback for object:row-reordered accessibility events."""

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if event.source != AXUtilities.get_table(focus):
            msg = "WEB: focus is not in this table"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        presentation_manager.get_manager().present_message(messages.TABLE_REORDERED_ROWS)
        header = AXUtilities.find_ancestor_inclusive(focus, AXUtilities.is_table_header)
        order = AXUtilities.get_presentable_sort_order_from_header(header, include_name=True)
        if order:
            presentation_manager.get_manager().present_message(order)
        return True

    def _on_selected_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:selected accessibility events."""

        focus = focus_manager.get_manager().get_locus_of_focus()
        if self.utilities.event_is_browser_ui_page_switch(event):
            msg = "WEB: Event believed to be browser UI page switch"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            if event.detail1:
                # https://bugzilla.mozilla.org/show_bug.cgi?id=1867044
                AXObject.clear_cache(event.source, recursive=False, reason="Work around Gecko bug.")
                AXUtilities.clear_all_cache_now(reason=msg)
                presentation_manager.get_manager().interrupt_if_needed_for_object_presentation()
                self.present_object(event.source, prior_obj=focus)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if focus != event.source:
            msg = "WEB: Ignoring because event source is not locusOfFocus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_selection_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:selection-changed accessibility events."""

        if self.utilities.event_is_browser_ui_page_switch(event):
            msg = "WEB: Ignoring event believed to be browser UI page switch"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if caret_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Event ignored: Last command was caret nav"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if structural_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Event ignored: Last command was struct nav"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.in_document_content(focus_manager.get_manager().get_locus_of_focus()):
            msg = "WEB: Event ignored: locusOfFocus is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.event_is_from_locus_of_focus_document(event):
            msg = "WEB: Event ignored: Not from locus of focus document"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if AXUtilities.is_embedded_descendant(event.source):
            if document_presenter.get_presenter().in_focus_mode(self.app):
                # Because we cannot count on the app firing the right state-changed events
                # for descendants.
                AXObject.clear_cache(
                    event.source,
                    recursive=True,
                    reason="Workaround for missing events on descendants.",
                )
                msg = "WEB: Event source is embedded descendant and we're in focus mode"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

            msg = "WEB: Event source is embedded descendant and we're in browse mode"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.event_is_irrelevant_selection_changed_event(event):
            msg = "WEB: Event ignored: Irrelevant"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        obj = focus_manager.get_manager().resolve_reading_position(self).obj
        ancestor = AXUtilities.get_common_ancestor(obj, event.source)
        if ancestor and self.utilities.is_text_block_element(ancestor):
            msg = "WEB: Ignoring: Reading position and event source share a text block"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_showing_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:showing accessibility events."""

        if event.detail1 and self.utilities.is_browser_ui_alert(event.source):
            msg = "WEB: Event handled: Presenting event source"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            presentation_manager.get_manager().interrupt_if_needed_for_object_presentation()
            self.present_object(event.source)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        return True

    def _on_text_attributes_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:text-attributes-changed accessibility events."""

        msg = "WEB: This event is is handled by the toolkit or default script."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return False

    def _on_text_deleted(self, event: Atspi.Event) -> bool:
        """Callback for object:text-changed:delete accessibility events."""

        reason = EventUtilities.get_text_event_reason(event)
        if reason == TextEventReason.PAGE_SWITCH:
            msg = "WEB: Deletion is believed to be due to page switch"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.LIVE_REGION_UPDATE:
            msg = "WEB: Ignoring deletion from live region"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

            if reason == TextEventReason.UI_UPDATE:
                msg = "WEB: Ignoring event believed to be browser UI update"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            return False

        if reason == TextEventReason.SPIN_BUTTON_VALUE_CHANGE:
            msg = "WEB: Ignoring: Event believed to be spin button value change"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.AUTO_DELETION_UNPRESENTABLE:
            msg = "WEB: Ignoring event believed to be irrelevant auto deletion"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "WEB: Clearing content cache due to text deletion"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self.utilities.clear_content_cache()

        if reason in (TextEventReason.DELETE, TextEventReason.BACKSPACE):
            msg = "WEB: Event believed to be due to editable text deletion"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if reason in [TextEventReason.TYPING, TextEventReason.TYPING_ECHOABLE]:
            msg = "WEB: Ignoring event believed to be due to text insertion"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        obj = focus_manager.get_manager().resolve_reading_position(self).obj
        if (
            obj
            and obj != event.source
            and not AXUtilities.find_ancestor(obj, lambda x: x == event.source)
        ):
            tokens = ["WEB: Ignoring event because it isn't", obj, "or its ancestor"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if not AXObject.is_valid(obj):
            if self.utilities.is_link(obj):
                msg = "WEB: Focused link deleted. Taking no further action."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            obj = focus_manager.get_manager().resolve_reading_position(self).obj
            if obj:
                focus_manager.get_manager().set_locus_of_focus(event, obj, notify_script=False)

        if not AXObject.is_valid(obj):
            msg = "WEB: Unable to find a valid reading position"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        if not AXUtilities.is_editable(
            event.source,
        ) and not self.utilities.is_content_editable_with_embedded_objects(event.source):
            focus = focus_manager.get_manager().get_locus_of_focus()
            if focus == event.source or focus == AXObject.get_parent(event.source):
                msg = "WEB: Non-editable source is locus of focus. Updating braille."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.update_braille(event.source)
            else:
                msg = "WEB: Done processing non-editable source"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_text_inserted(self, event: Atspi.Event) -> bool:
        """Callback for object:text-changed:insert accessibility events."""

        reason = EventUtilities.get_text_event_reason(event)
        if reason == TextEventReason.PAGE_SWITCH:
            msg = "WEB: Insertion is believed to be due to page switch"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.LIVE_REGION_UPDATE:
            msg = "WEB: Event is from live region"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            live_region_presenter.get_presenter().handle_event(self, event)
            return True

        if reason == TextEventReason.CHILDREN_CHANGE:
            msg = "WEB: Ignoring: Event believed to be due to children change"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

            if reason == TextEventReason.UI_UPDATE:
                msg = "WEB: Ignoring event believed to be browser UI update"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            return False

        if reason == TextEventReason.SPIN_BUTTON_VALUE_CHANGE:
            msg = "WEB: Ignoring: Event believed to be spin button value change"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if reason == TextEventReason.AUTO_INSERTION_PRESENTABLE:
            msg = "WEB: Ignoring: Event believed to be auto insertion"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "WEB: Clearing content cache due to text insertion"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self.utilities.clear_content_cache()

        if focus_manager.get_manager().focus_is_dead():
            document = self.utilities.get_top_level_document_for_object(event.source)
            msg = "WEB: Dumping cache: dead focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.utilities.dump_cache(document, preserve_position=True)

            if AXUtilities.is_focused(event.source):
                msg = "WEB: Event handled: Setting locusOfFocus to event source"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                focus_manager.get_manager().set_locus_of_focus(None, event.source, force=True)
                return True

        if not self.utilities.treat_as_text_object(event.source):
            msg = "WEB: Ignoring: Event source is not a text object"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        source_is_focus = event.source == focus_manager.get_manager().get_locus_of_focus()
        if not AXUtilities.is_editable(event.source):
            if not source_is_focus:
                msg = "WEB: Done processing non-editable, non-locusOfFocus source"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            if self.utilities.is_clickable_element(event.source):
                msg = "WEB: Event handled: Re-setting locusOfFocus to changed clickable"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                focus_manager.get_manager().set_locus_of_focus(None, event.source, force=True)
                return True

            msg = "WEB: Non-editable source is locus of focus. Updating braille."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.update_braille(event.source)
            return True

        if (
            not source_is_focus
            and AXUtilities.is_text_input(event.source)
            and AXUtilities.is_focused(event.source)
        ):
            msg = "WEB: Focused entry is not the locus of focus. Waiting for focus event."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_text_selection_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:text-selection-changed accessibility events."""

        _reason = EventUtilities.get_text_event_reason(event)
        if self.utilities.in_find_container():
            msg = "WEB: Event handled: Presenting find results"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            document_presenter.get_presenter().present_find_results(event.source, 0)
            return True

        if not self.utilities.in_document_content(event.source):
            msg = "WEB: Event source is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if not self.utilities.in_document_content(focus):
            msg = "WEB: Locus of focus is not in document content"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if (
            event.source != focus
            and AXUtilities.is_text_input(event.source)
            and AXUtilities.is_focused(event.source)
        ):
            msg = "WEB: Focused entry is not the locus of focus. Waiting for focus event."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if self.utilities.is_content_editable_with_embedded_objects(event.source):
            msg = "WEB: In content editable with embedded objects"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if structural_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Deferring selection change caused by structural navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if table_navigator.get_navigator().last_input_event_was_navigation_command():
            msg = "WEB: Deferring selection change caused by table navigation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        char = AXText.get_character_at_offset(event.source)[0]
        manager = input_event_manager.get_manager()
        event_is_for_managed_selection = (
            text_selection_manager.get_manager().get_current_selection_command(event.source)
            is not None
        )
        if (
            char == "\ufffc"
            and not manager.last_event_was_caret_selection()
            and not manager.last_event_was_command()
            and not event_is_for_managed_selection
        ):
            msg = "WEB: Ignoring: Not selecting and event offset is at embedded object"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        return False

    def _on_window_activated(self, event: Atspi.Event) -> bool:
        """Callback for window:activate accessibility events."""

        msg = "WEB: Deferring to app/toolkit script"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return False

    def _on_window_deactivated(self, event: Atspi.Event) -> bool:
        """Callback for window:deactivate accessibility events."""

        msg = "WEB: Clearing command state"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        self._last_mouse_button_position = None, -1
        return False
