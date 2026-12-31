# Orca
#
# Copyright 2005-2009 Sun Microsystems Inc.
# Copyright 2010-2011 Orca Team
# Copyright 2011-2015 Igalia, S.L.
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

# pylint: disable=too-many-return-statements
# pylint: disable=too-many-locals
# pylint: disable=too-many-branches
# pylint: disable=too-many-statements
# pylint: disable=too-many-boolean-expressions
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments

"""Produces speech presentation for accessible objects."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from orca import (
    caret_navigator,
    debug,
    focus_manager,
    input_event_manager,
    messages,
    object_properties,
    presentables,
    speech_generator,
)
from orca.ax_object import AXObject
from orca.ax_table import AXTable
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities
from orca.enums import ActivePresentationMode, PresentationReason, VoiceType
from orca.generator_context import ContentItem, ContentPosition

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from typing import ParamSpec, TypeVar

    from orca.acss import ACSS
    from orca.generator_context import SpeechGeneratorContext
    from orca.speech_generator import SpeechItem

    from . import script

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


class SpeechGenerator(speech_generator.SpeechGenerator):
    """Produces speech presentation for accessible objects."""

    _LIST_ITEM_CONTENT_ROLES = frozenset(
        (
            Atspi.Role.LINK,
            Atspi.Role.LABEL,
            Atspi.Role.PARAGRAPH,
        )
    )
    _ANCESTOR_STOP_ROLES = (
        Atspi.Role.DOCUMENT_WEB,
        Atspi.Role.EMBEDDED,
        Atspi.Role.FRAME,
        Atspi.Role.INTERNAL_FRAME,
        Atspi.Role.MATH,
        Atspi.Role.MENU_BAR,
    )
    _ANCESTOR_SKIP_ROLES = (
        Atspi.Role.PARAGRAPH,
        Atspi.Role.CAPTION,
        Atspi.Role.HEADING,
        Atspi.Role.LABEL,
        Atspi.Role.LINK,
        Atspi.Role.LIST_ITEM,
        Atspi.Role.TEXT,
    )

    _ANCESTOR_SKIP_ROLES_IN_COMBO_BOX = (*_ANCESTOR_SKIP_ROLES, Atspi.Role.COMBO_BOX)
    _ANCESTOR_STOP_AFTER_ROLES = (Atspi.Role.TOOL_BAR,)

    # Type annotation to override the base class script type
    _script: script.Script

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["WEB SPEECH GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return result

        return wrapper

    @log_generator_output
    def _generate_old_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._get_content_position(obj).index > 0:
            return []

        prior_obj = self._get_prior_obj()
        if prior_obj is None or prior_obj == obj:
            return []

        utilities = self._script.utilities
        document = utilities.get_document_for_object(obj)
        if document is not None and document != utilities.get_document_for_object(prior_obj):
            top_level = utilities.get_top_level_document_for_object(obj)
            if top_level != utilities.get_top_level_document_for_object(prior_obj):
                return []

        return super()._generate_old_ancestors(obj)

    @log_generator_output
    def _generate_new_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if (
            self._get_content_position(obj).index > 0
            and AXUtilities.find_ancestor(obj, AXUtilities.is_list) is None
        ):
            return []

        return super()._generate_new_ancestors(obj)

    def _generate_ancestors(
        self,
        obj: Atspi.Accessible,
        *,
        include_only: list[Atspi.Role | str] | None = None,
        skip_roles: Sequence[Atspi.Role | str] | None = None,
        stop_at_roles: Sequence[Atspi.Role | str] | None = None,
        stop_after_roles: Sequence[Atspi.Role | str] | None = None,
    ) -> list[SpeechItem]:
        prior_obj = self._get_prior_obj()
        if (
            self._context.active_mode == ActivePresentationMode.FLAT_REVIEW
            or not self._script.utilities.in_document_content(obj)
            or (prior_obj and AXObject.get_parent(prior_obj) == AXObject.get_parent(obj))
        ):
            return super()._generate_ancestors(
                obj,
                include_only=include_only,
                skip_roles=skip_roles,
                stop_at_roles=stop_at_roles,
                stop_after_roles=stop_after_roles,
            )

        result: list[SpeechItem] = []
        if prior_obj and self._script.utilities.in_document_content(prior_obj):
            prior_doc = self._script.utilities.get_document_for_object(prior_obj)
            doc = self._script.utilities.get_document_for_object(obj)
            if prior_doc != doc and not self._script.utilities.get_document_for_object(doc):
                result = [super()._generate_accessible_name(doc)]

        role = AXObject.get_role(obj)
        if (
            AXUtilities.is_landmark(obj, role)
            or AXUtilities.is_tool_tip(obj, role)
            or AXUtilities.is_status_bar(obj, role)
            or AXUtilities.is_math_related(obj, role)
        ) and not AXUtilities.get_table(obj):
            return result

        if AXUtilities.is_item_for_editable_combo_box(obj, prior_obj):
            return result

        skip_roles = self._ANCESTOR_SKIP_ROLES
        if AXUtilities.find_ancestor(obj, AXUtilities.is_editable_combo_box):
            skip_roles = self._ANCESTOR_SKIP_ROLES_IN_COMBO_BOX

        result.extend(
            super()._generate_ancestors(
                obj,
                include_only=include_only,
                stop_at_roles=self._ANCESTOR_STOP_ROLES,
                skip_roles=skip_roles,
                stop_after_roles=self._ANCESTOR_STOP_AFTER_ROLES,
            ),
        )

        return result

    @log_generator_output
    def _generate_state_read_only(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXObject.get_role(obj) in self._script.utilities.ROLES_WITH_REDUNDANT_READ_ONLY_STATE:
            return []
        return super()._generate_state_read_only(obj)

    @log_generator_output
    def _generate_state_has_popup(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        # TODO - JD: Can this be merged into the default's
        if self._only_speak_displayed_text():
            return []

        result: list[SpeechItem] = []
        attrs = AXObject.get_attributes_dict(obj)
        popup_type = attrs.get("haspopup", "false").lower()
        if popup_type == "dialog":
            result = [self._render(messages.HAS_POPUP_DIALOG)]
        elif popup_type == "grid":
            result = [self._render(messages.HAS_POPUP_GRID)]
        elif popup_type == "listbox":
            result = [self._render(messages.HAS_POPUP_LISTBOX)]
        elif popup_type in ("menu", "true"):
            result = [self._render(messages.HAS_POPUP_MENU)]
        elif popup_type == "tree":
            result = [self._render(messages.HAS_POPUP_TREE)]

        if result:
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            return result

        return super()._generate_state_has_popup(obj)

    @log_generator_output
    def _generate_has_click_action(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._script.utilities.in_document_content(obj):
            return []

        if AXUtilities.is_feed_article(obj):
            return []

        if not self._script.utilities.is_clickable_element(obj):
            return []

        result: list[SpeechItem] = [self._render(object_properties.STATE_CLICKABLE)]
        result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_accessible_description(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_description(obj)

        if not AXObject.is_valid(obj):
            return []

        # TODO - JD: Can this logic be moved into the default speech generator?
        if self._prefer_description_over_name(obj):
            return []

        role = self._get_resolved_role()
        if obj != self._context.focus:
            if AXUtilities.is_dialog_or_alert(obj, role):
                return super()._generate_accessible_description(obj)
            if self._context.active_mode != ActivePresentationMode.MOUSE_REVIEW:
                return []

        if AXUtilities.is_text(obj, role) and (
            self._get_reason() != PresentationReason.WHERE_AM_I_BASIC
        ):
            return []

        if (
            AXUtilities.is_link(obj, role)
            and caret_navigator.get_navigator().last_input_event_was_navigation_command()
        ):
            return []

        return super()._generate_accessible_description(obj)

    @log_generator_output
    def _generate_has_details(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._script.utilities.in_document_content(obj):
            return super()._generate_has_details(obj)

        objs = AXUtilities.get_details(obj)
        if not objs:
            return []

        def obj_string(x: Atspi.Accessible) -> str:
            return str.strip(f"{AXObject.get_name(x)} {self.get_localized_role_name(x)}")

        to_present = ", ".join(set(map(obj_string, objs)))
        result: list[SpeechItem] = [
            self._render(object_properties.RELATION_HAS_DETAILS, to_present)
        ]
        result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_details_for(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._script.utilities.in_document_content(obj):
            return super()._generate_details_for(obj)

        if self._is_leaving():
            return []
        if self._is_say_all():
            return []

        objs = AXUtilities.get_is_details_for(obj)
        if not objs:
            return []

        manager = input_event_manager.get_manager()
        if manager.last_event_was_forward_caret_navigation() and self._get_start_offset(obj):
            return []
        if (
            manager.last_event_was_backward_caret_navigation()
            and self._script.utilities.treat_as_text_object(obj)
            and (end := self._get_end_offset(obj)) is not None
            and end != AXText.get_character_count(obj)
        ):
            return []

        result: list[SpeechItem] = []
        for o in objs:
            string = (
                AXUtilities.expand_eocs(o)
                or AXObject.get_name(o)
                or self.get_localized_role_name(o)
            )
            words = string.split()
            if len(words) > 5:
                words = [*words[0:5], "..."]

            result.append(self._render(object_properties.RELATION_DETAILS_FOR, " ".join(words)))
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            result.extend(self._generate_pause(o))

        return result

    @log_generator_output
    def _generate_accessible_label_and_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_label_and_name(obj)

        if (
            self._script.utilities.is_text_block_element(obj)
            and AXUtilities.has_presentable_text(obj)
            and not AXUtilities.is_landmark(obj, self._get_resolved_role())
            and not self._script.utilities.is_document(obj)
            and not AXUtilities.is_dpub(obj, self._get_resolved_role())
            and not AXUtilities.is_suggestion(obj, self._get_resolved_role())
        ):
            return []

        if obj == self._get_prior_obj() and AXUtilities.is_editable(obj):
            if self._context.presented_names is not None:
                self._context.presented_names.add(obj)
            return []

        if AXUtilities.is_label(obj, self._get_resolved_role()) and AXObject.supports_text(obj):
            return []

        return super()._generate_accessible_label_and_name(obj)

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_name(obj)

        role = self._get_resolved_role()
        if (
            self._script.utilities.is_text_block_element(obj)
            and AXUtilities.has_presentable_text(obj)
            and not AXUtilities.is_landmark(obj, role)
            and not AXUtilities.is_dpub(obj, role)
            and not self._in_flat_review
        ):
            return []

        if AXUtilities.is_link(obj, role) and self._get_content_string(obj):
            return []

        if AXUtilities.has_visible_caption(obj) and not (
            (ancestor_of := self._get_ancestor_of())
            and AXUtilities.is_table_cell_or_header(ancestor_of)
            and self._context.active_mode == ActivePresentationMode.STRUCTURAL_NAVIGATOR
        ):
            return []

        if AXUtilities.is_figure(obj, role) and self._get_ancestor_of():
            caption = self._get_ancestor_of()
            if not AXUtilities.is_caption(caption):
                caption = AXUtilities.find_ancestor(caption, AXUtilities.is_caption)
            if caption and obj in AXUtilities.get_is_label_for(caption):
                return []

        # TODO - JD: Can this logic be moved to the default speech generator?
        name = AXObject.get_name(obj)
        if name:
            if self._prefer_description_over_name(obj):
                result: list[SpeechItem] = [AXObject.get_description(obj)]
            else:
                if not AXUtilities.has_explicit_name(obj):
                    name = name.strip()
                result = [name]

            result.extend(self.voice(speech_generator.DEFAULT, obj=obj))
            return result

        return super()._generate_accessible_name(obj)

    @log_generator_output
    def _generate_accessible_label(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_label(obj)

        label, _objects = self._script.utilities.infer_label_for(obj)
        if label:
            result: list[SpeechItem] = [label]
            result.extend(self.voice(speech_generator.DEFAULT, obj=obj))
            return result

        return []

    @log_generator_output
    def _generate_text_substring(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._script.utilities.treat_as_text_object(obj):
            return []

        return super()._generate_text_substring(obj)

    @log_generator_output
    def _generate_text_content(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        targets = AXUtilities.get_is_label_for(obj)
        labelled_ancestor = (
            AXUtilities.find_ancestor(obj, lambda x: x in targets)
            if targets and AXUtilities.is_label(obj, self._get_resolved_role())
            else None
        )
        if labelled_ancestor is not None:
            prior_obj = self._get_prior_obj()
            entering = (
                prior_obj is None
                or AXUtilities.find_ancestor(prior_obj, lambda x: x == labelled_ancestor) is None
            )
            # Entering the group already announces it; only then is the legend's text redundant.
            if entering:
                return []
        return super()._generate_text_content(obj)

    @log_generator_output
    def _generate_leaving(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._is_leaving():
            return []

        if self._script.utilities.in_document_content(
            obj,
        ) and not self._script.utilities.in_document_content(
            self._context.focus,
        ):
            result: list[SpeechItem] = [""]
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            return result

        return super()._generate_leaving(obj)

    @log_generator_output
    def _generate_new_radio_button_group(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        # TODO - JD: The default speech generator"s method determines group membership
        # via the member-of relation. We cannot count on that here. Plus, radio buttons
        # on the web typically live in a group which is labelled. Thus the new-ancestor
        # presentation accomplishes the same thing. Unless this can be further sorted out,
        # try to filter out some of the noise....
        return []

    @log_generator_output
    def _generate_number_of_children(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []
        if not self._context.verbose:
            return []

        # We handle things even for non-document content due to issues in
        # other toolkits (e.g. exposing list items to us that are not
        # exposed to sighted users)
        roles = [Atspi.Role.DESCRIPTION_LIST, Atspi.Role.LIST, Atspi.Role.LIST_BOX, "ROLE_FEED"]
        role = self._get_resolved_role(obj)
        if role not in roles:
            return super()._generate_number_of_children(obj)

        set_size = AXUtilities.get_set_size(AXObject.get_child(obj, 0))
        if set_size is None:
            if AXUtilities.is_description_list(obj, role):
                set_size = len(AXUtilities.get_description_list_terms(obj))
            elif AXUtilities.is_list_box(obj, role) or AXUtilities.is_list(obj, role):
                set_size = len(list(AXObject.iter_children(obj, AXUtilities.is_list_item)))

        if not set_size:
            return []

        if AXUtilities.is_description_list(obj):
            result: list[SpeechItem] = [
                self._render(messages.DESCRIPTION_LIST_TERM_COUNT, set_size)
            ]
        elif set_size == -1:
            message = (
                messages.FEED_SIZE_UNKNOWN if role == "ROLE_FEED" else messages.LIST_SIZE_UNKNOWN
            )
            result = [self._render(message)]
        elif role == "ROLE_FEED":
            result = [self._render(messages.FEED_ARTICLE_COUNT, set_size)]
        else:
            result = [self._render(messages.LIST_ITEM_COUNT, set_size)]
        result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
        return result

    def _get_presentable_role(
        self, obj: Atspi.Accessible, *, role: Atspi.Role | str | None = None
    ) -> str | presentables.Role:
        if not self._script.utilities.in_document_content(obj):
            return super()._get_presentable_role(obj, role=role)

        role_description = AXObject.get_role_description(obj)
        if role_description:
            return role_description

        return super()._get_presentable_role(obj, role=role)

    @log_generator_output
    def _generate_real_active_descendant_displayed_text(
        self,
        obj: Atspi.Accessible,
    ) -> list[SpeechItem]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_real_active_descendant_displayed_text(obj)

        rad = AXUtilities.active_descendant(obj)
        return self._generate_text_content(rad)

    @log_generator_output
    def _generate_accessible_role(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_role(obj)

        role_subject = next_obj = None
        if self._context is not None:
            role_subject = self._context.role_subject
            next_obj = self._context.next_content_subject

        if (
            self._context is not None
            and self._context.announce_inline_code
            and obj != role_subject
            and AXUtilities.is_code(obj)
        ):
            return self._generate_end_of_code(obj)

        mgr = input_event_manager.get_manager()
        navigating_by_character_or_word = (
            mgr.last_event_was_character_navigation() or mgr.last_event_was_word_navigation()
        )
        speak_whole_object_role = (
            navigating_by_character_or_word
            and caret_navigator.get_navigator().last_input_event_was_navigation_command()
            and not self._script.utilities.treat_as_text_object(obj)
            and not self._is_ancestor()
        )

        if roledescription := AXObject.get_role_description(obj):
            if (
                obj == self._get_prior_obj() == role_subject
                and not self._is_where_am_i()
                and not speak_whole_object_role
            ):
                return []

            result: list[SpeechItem] = [self.get_spoken_role(obj, name=roledescription)]
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            return result

        if not self._should_speak_role(obj) and not speak_whole_object_role:
            if self._is_ancestor():
                return []
            if navigating_by_character_or_word:
                return []
            ancestor = self._get_ancestor_with_usable_role(obj)
            if ancestor in (None, next_obj):
                return []
            return self._generate_accessible_role(ancestor)

        role = self._get_resolved_role(obj)
        if role == Atspi.Role.CAPTION and mgr.last_event_was_line_navigation():
            prior = self._get_prior_obj()
            # After the first item, prior_obj refers to another item on this line.
            if self._context.content_position and self._context.content_position.index:
                prior = self._get_prior_object_in_document(obj)
            if prior and AXUtilities.is_ancestor(prior, obj, inclusive=True):
                return []

        result = []
        is_editable = AXUtilities.is_editable(obj)
        if is_editable and not self._script.utilities.is_content_editable_with_embedded_objects(
            obj,
        ):
            start = self._get_start_offset(obj)
            if self._is_say_all() and start:
                return []
            if mgr.last_event_was_forward_caret_navigation() and start:
                return []
            if (
                mgr.last_event_was_backward_caret_navigation()
                and self._script.utilities.treat_as_text_object(obj)
                and (end := self._get_end_offset(obj)) is not None
                and end != AXText.get_character_count(obj)
            ):
                return []
            result.append(self.get_spoken_role(obj))
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        elif is_editable and self._script.utilities.is_document(obj):
            parent = AXObject.get_parent(obj)
            if (
                parent
                and not AXUtilities.is_editable(parent)
                and not mgr.last_event_was_caret_navigation()
            ):
                result.append(
                    self.get_spoken_role(obj, name=object_properties.ROLE_EDITABLE_CONTENT)
                )
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        elif role == Atspi.Role.HEADING:
            if self._get_content_position(obj).last_for_object:
                level = AXUtilities.get_heading_level(obj)
                result.append(self.get_spoken_role(obj, heading_level=level or None))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        elif self._script.utilities.is_link(obj):
            if AXUtilities.is_image(AXObject.get_parent(obj)):
                result.append(self.get_spoken_role(obj, name=messages.IMAGE_MAP_LINK))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            else:
                if self._script.utilities.has_useless_canvas_descendant(obj):
                    result.append(self.get_spoken_role(obj, role=Atspi.Role.IMAGE))
                    result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
                result.append(self.get_spoken_role(obj))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        else:
            result.append(self.get_spoken_role(obj))
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        if ancestor := self._get_ancestor_with_usable_role(obj):
            result[1:1] = self._generate_accessible_role(ancestor)

        return result

    def _generate_containing_list_item_position(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Presents the list item's position after the last part of its contents."""

        focus = self._context.focus
        if focus is None:
            return []
        if self._get_reason() != PresentationReason.FOCUS_CHANGE:
            return []
        if self._only_speak_displayed_text():
            return []
        if self._is_ancestor():
            return []
        if obj == self._get_prior_obj():
            return []

        position = self._get_content_position(obj)
        if position.index + 1 < position.total:
            return []

        if AXUtilities.is_list_item(obj):
            if obj == focus:
                return []
            item = obj
        else:
            item = AXObject.get_parent(obj)
            role = AXObject.get_role(item)
            if role in self._LIST_ITEM_CONTENT_ROLES:
                item = AXObject.get_parent(item)
                role = AXObject.get_role(item)
            if role != Atspi.Role.LIST_ITEM:
                return []

        if focus not in (obj, item) and AXObject.get_parent(focus) != item:
            return []

        mgr = input_event_manager.get_manager()
        if mgr.last_event_was_character_navigation():
            return []
        if mgr.last_event_was_word_navigation():
            return []

        speech = self._generate_position_in_set(item)
        return [*self._generate_pause(obj), *speech] if speech else []

    @log_generator_output
    def _generate_position_in_list(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if AXUtilities.is_list_item(obj):
            position = self._get_content_position(obj)
            if position.index + 1 < position.total:
                return []

        if not self._is_where_am_i():
            if self._get_prior_obj() == obj:
                return []

        return super()._generate_position_in_list(obj)

    @log_generator_output
    def _generate_state_unselected(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if not self._context.in_focus_mode and not AXUtilities.is_table_cell_or_header(
            obj, self._get_resolved_role()
        ):
            return []

        return super()._generate_state_unselected(obj)

    @log_generator_output
    def _generate_table_cell_contents(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates the speech presentation for a single table cell."""

        result = super()._generate_table_cell_contents(obj)
        if not self._context.in_focus_mode:
            return result

        if self._context.announce_cell_coordinates:
            label = AXUtilities.get_label_for_cell_coordinates(obj)
            if label:
                result.append(label)
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
                return result

            row, col = AXTable.get_cell_coordinates(obj)
            if AXUtilities.cell_row_changed(obj):
                result.append(self._render(messages.TABLE_ROW, row + 1))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            if AXUtilities.cell_column_changed(obj):
                result.append(self._render(messages.TABLE_COLUMN, col + 1))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        return result

    def _get_prior_object_in_document(self, obj: Atspi.Accessible) -> Atspi.Accessible | None:
        """Returns the object at the previous reading position in obj's document."""

        document = self._script.utilities.get_top_level_document_for_object(obj)
        if not AXObject.is_valid(document):
            document = self._script.utilities.active_document()
        position = focus_manager.get_manager().get_reading_position(
            self._script, document, prior=True
        )
        return position.obj if position else None

    def generate_speech(
        self,
        obj: Atspi.Accessible,
        context: SpeechGeneratorContext,
        *,
        role: Atspi.Role | str | None = None,
        include_context: bool = True,
    ) -> list[SpeechItem]:
        if not self._script.utilities.in_document_content(obj):
            tokens = ["WEB:", obj, "is not in document content. Calling default speech generator."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return super().generate_speech(obj, context, role=role, include_context=include_context)

        tokens = ["WEB: Generating speech for document object", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        result: list[SpeechItem] = []
        if self._script.utilities.is_link(obj):
            role = Atspi.Role.LINK
        elif AXUtilities.is_custom_image(obj):
            role = Atspi.Role.IMAGE
        elif self._script.utilities.treat_as_div(obj, offset=self._get_start_offset(obj)):
            role = Atspi.Role.SECTION

        if context.prior_obj is None:
            if (prior_obj := self._get_prior_object_in_document(obj)) is not None:
                context = replace(context, prior_obj=prior_obj)

        if context.auto_language_switching_content or context.auto_language_switching_ui:
            item = self._get_content_item(obj)
            start = item.start_offset if item is not None else 0
            # Without a text range we use the language at the start of the object.
            end = item.end_offset if item is not None else min(1, AXText.get_character_count(obj))
            language, dialect = self._script.utilities.get_language_and_dialect_for_substring(
                obj, start, end
            )
            context = replace(context, language=language, dialect=dialect)

        if not result:
            result = list(
                filter(
                    lambda x: x,
                    super().generate_speech(
                        obj,
                        context,
                        role=role,
                        include_context=include_context,
                    ),
                ),
            )

        if result and context.speak_position_in_set:
            result.extend(self._generate_containing_list_item_position(obj))

        tokens = ["WEB: Speech generation for document object", obj, "complete."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    def generate_contents(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        self._context = context
        if context.presented_names is None:
            self._context = replace(context, presented_names=set())
        try:
            return self._generate_web_contents(contents)
        finally:
            self._context = context

    @staticmethod
    def _cell_named_by(obj: Atspi.Accessible) -> Atspi.Accessible | None:
        """Returns the table cell or header which obj exists only to name."""

        if not AXUtilities.is_text_block(obj, exclude_editable=True, exclude_focusable=True):
            return None

        parent = AXObject.get_parent(obj)
        if not AXUtilities.is_table_cell_or_header(parent):
            return None

        if AXObject.get_child_count(parent) != 1:
            return None

        if not AXUtilities.name_is_from_descendant(parent, obj):
            return None

        return parent

    def _generate_web_contents(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
    ) -> list[SpeechItem]:
        if not contents:
            return []

        result: list[SpeechItem] = []
        contents = self._script.utilities.filter_contents_for_presentation(
            contents, infer_labels=True
        )
        # Preserve blank lines in content.
        non_blank = [content for content in contents if not content[3] or content[3].strip()]
        contents = non_blank or contents
        tokens = ["WEB: Generating speech contents (length:", len(contents), ")"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        announce_attrs = len(contents) > 1 and self._should_announce_attribute_changes(
            contents[0][0],
        )
        prev_attrs: dict[str, str] = {}
        system_voice = self.voice(VoiceType.SYSTEM) if announce_attrs else []

        original_context = self._context
        base_position = original_context.content_position
        for i, content in enumerate(contents):
            obj, start, end, string = content
            tokens = ["ITEM", i, ":", obj, "start:", start, ", end:", end, "'", string, "'"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            if announce_attrs and i > 0:
                curr_attrs, run_start, run_end = AXText.get_text_attributes_at_offset(obj, start)
                result.extend(
                    [desc, *system_voice]
                    for desc in self._get_attribute_change_descriptions(
                        obj, run_start, run_end, prev_attrs, curr_attrs
                    )
                )
                prev_attrs = curr_attrs
            elif announce_attrs:
                prev_attrs = AXText.get_text_attributes_at_offset(obj, start)[0]

            last_for_object = all(other[0] != obj for other in contents[i + 1 :])
            if base_position is not None:
                position = ContentPosition(
                    index=base_position.index + i,
                    total=base_position.total,
                    last_for_object=last_for_object,
                )
            else:
                position = ContentPosition(
                    index=i, total=len(contents), last_for_object=last_for_object
                )
            subject = self._cell_named_by(obj) or obj
            if subject is not obj:
                # A cell subject's text comes from the ContentItem string rather than from
                # _generate_text_line, which is what would otherwise drop a trailing break.
                string = string.rstrip("\n")
            self._context = replace(
                self._context,
                content_item=ContentItem(
                    start_offset=start,
                    end_offset=end,
                    string=string,
                    from_descendant=subject is not obj,
                ),
                content_position=position,
                content_subject=subject,
                next_content_subject=(
                    contents[i + 1][0]
                    if i + 1 < len(contents)
                    else original_context.next_content_subject
                ),
            )
            utterance = self.generate_speech(subject, self._context)
            if isinstance(utterance, list):

                def is_not_empty_list(x: SpeechItem) -> bool:
                    return not (isinstance(x, list) and not x)

                utterance = list(filter(is_not_empty_list, utterance))
            if utterance and utterance[0]:
                result.append(utterance)
                self._context = replace(self._context, prior_obj=subject)
        self._context = original_context

        if result:
            cell = contents[0][0]
            if coordinates := self._generate_table_cell_coordinates(cell):
                result.append(coordinates)
            if span := self._generate_table_cell_span(cell):
                result.append(span)

        if not result:
            if (
                self._is_say_all()
                or not self._context.speak_blank_lines
                or self._is_ancestor()
                or self._get_reason().is_state_change()
            ):
                string = ""
            else:
                string = self._render(messages.BLANK)
            # TODO - Why not [[string, *self.voice(speech_generator.DEFAULT)]] ?
            result = [string, *self.voice(speech_generator.DEFAULT)]

        return result

    def generate_line(
        self,
        obj: Atspi.Accessible,
        start_offset: int,
        end_offset: int,
        line: str,
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a web document line via DOM-walking contents."""

        if context.active_mode == ActivePresentationMode.FLAT_REVIEW:
            return super().generate_line(obj, start_offset, end_offset, line, context)

        if not self._script.utilities.in_document_content(obj):
            return super().generate_line(obj, start_offset, end_offset, line, context)

        if (
            AXUtilities.is_editable(obj)
            and "\ufffc" not in line
            and not (
                AXUtilities.is_editable(AXObject.get_parent(obj))
                and AXUtilities.is_inline_element(obj)
            )
        ):
            return super().generate_line(obj, start_offset, end_offset, line, context)

        prior_obj = self._get_prior_object_in_document(obj)

        contents = self._script.utilities.get_line_contents_at_offset(
            obj,
            start_offset,
            use_cache=True,
        )
        return self.generate_contents(contents, replace(context, prior_obj=prior_obj))

    def generate_word(
        self,
        obj: Atspi.Accessible,
        offset: int,
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a web document word via DOM-walking contents."""

        word_contents = self._script.utilities.get_word_contents_at_offset(
            obj,
            offset,
            use_cache=True,
        )
        if not word_contents:
            return []

        text_obj, start_offset, end_offset, word = word_contents[0]
        if "\ufffc" not in word and (
            AXUtilities.is_editable(text_obj) or AXUtilities.is_table_cell_or_header(text_obj)
        ):
            return self.generate_phrase(text_obj, start_offset, end_offset, word, context)

        return self.generate_contents(
            word_contents,
            replace(context, prior_obj=obj),
        )
