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

# pylint: disable=too-many-locals

"""Produces braille presentation for accessible objects."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from orca import (
    braille,
    braille_generator,
    debug,
    focus_manager,
    messages,
    object_properties,
    presentables,
)
from orca.ax_object import AXObject
from orca.ax_utilities import AXUtilities
from orca.generator_context import ContentItem, ContentPosition

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import ParamSpec, TypeVar

    from orca.generator_context import BrailleGeneratorContext

    from . import script

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


class BrailleGenerator(braille_generator.BrailleGenerator):
    """Produces braille presentation for accessible objects."""

    _EMBEDDED_CONTENT_ROLES = frozenset(
        (
            Atspi.Role.IMAGE,
            Atspi.Role.BUTTON,
            Atspi.Role.TOGGLE_BUTTON,
            Atspi.Role.STATIC,
        )
    )
    _ROLES_NOT_DISPLAYED_IN_CONTENT = (
        Atspi.Role.FORM,
        Atspi.Role.PARAGRAPH,
        Atspi.Role.STATIC,
        Atspi.Role.REDUNDANT_OBJECT,
        Atspi.Role.UNKNOWN,
    )
    _ROLES_NOT_DISPLAYED_UNLESS_FOCUSABLE = (
        Atspi.Role.LIST,
        Atspi.Role.LIST_ITEM,
        Atspi.Role.COLUMN_HEADER,
        Atspi.Role.ROW_HEADER,
        Atspi.Role.TABLE_CELL,
        Atspi.Role.PANEL,
    )

    # Type annotation to override the base class script type
    _script: script.Script

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["WEB BRAILLE GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return result

        return wrapper

    def _get_presentable_role(
        self, obj: Atspi.Accessible, *, role: Atspi.Role | str | None = None
    ) -> str | presentables.Role:
        if not self._script.utilities.in_document_content(obj):
            return super()._get_presentable_role(obj, role=role)

        role_description = AXObject.get_role_description(obj, is_braille=True)
        if role_description:
            return role_description

        return super()._get_presentable_role(obj, role=role)

    @log_generator_output
    def _generate_accessible_role(self, obj: Atspi.Accessible) -> list[str]:
        """Prevents some roles from being displayed."""

        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_role(obj)

        role = self._get_resolved_role(obj)
        if role == Atspi.Role.CAPTION and self._content_continues_in(obj):
            return []

        role_description = AXObject.get_role_description(obj, is_braille=True)
        if role_description:
            return [role_description]

        level = AXUtilities.get_heading_level(obj)
        if level:
            result = [self._render(object_properties.ROLE_HEADING_LEVEL_BRAILLE, level)]
            result.extend(self._generate_containing_role(obj, role))
            return result

        # TODO - JD: Can this logic be moved to the default braille generator?
        do_not_display = list(self._ROLES_NOT_DISPLAYED_IN_CONTENT)

        if not AXUtilities.is_focusable(obj):
            do_not_display.extend(self._ROLES_NOT_DISPLAYED_UNLESS_FOCUSABLE)

        if self._get_start_offset(obj) is not None and self._get_end_offset(obj) is not None:
            do_not_display.append(Atspi.Role.ALERT)

        result = []
        if obj == self._context.focus and self._script.utilities.is_link(obj):
            if AXUtilities.is_image(AXObject.get_parent(obj)):
                result.append(self._render(messages.IMAGE_MAP_LINK))

        elif role not in do_not_display and (
            role != Atspi.Role.SECTION or AXUtilities.is_dpub(obj)
        ):
            label = AXUtilities.get_label_for_cell_coordinates(obj)
            if label:
                result.append(label)
            else:
                result = super()._generate_accessible_role(obj)

        result.extend(self._generate_containing_role(obj, role))
        return result

    def _generate_containing_role(
        self, obj: Atspi.Accessible, role: Atspi.Role | str | None
    ) -> list[str]:
        """Returns the heading or caption role after the last part of its contents."""

        position = self._get_content_position(obj)
        if position.index + 1 < position.total:
            return []

        if role in (Atspi.Role.HEADING, Atspi.Role.PARAGRAPH, Atspi.Role.SECTION):
            parent = AXObject.get_parent(obj)
            if parent and AXUtilities.is_caption(parent):
                return self._generate_accessible_role(parent)
            return []

        if (
            role not in self._EMBEDDED_CONTENT_ROLES
            and not self._script.utilities.treat_as_text_object(obj)
        ):
            return []

        ancestor = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_heading_or_caption)
        if ancestor is None:
            return []
        return self._generate_accessible_role(ancestor)

    def _generate_heading(self, obj: Atspi.Accessible) -> list[braille.Region]:
        """Displays the heading level only after the last part of the heading."""

        if self._content_continues_in(obj):
            return self._generate_text_object(obj)
        return super()._generate_heading(obj)

    def _generate_text_object(self, obj: Atspi.Accessible) -> list[braille.Region]:
        """Includes the role when a heading or caption ends with embedded text."""

        result = super()._generate_text_object(obj)
        role = self._get_resolved_role(obj)
        if role in (
            Atspi.Role.PARAGRAPH,
            Atspi.Role.SECTION,
            Atspi.Role.STATIC,
        ) and self._script.utilities.in_document_content(obj):
            roles = self._generate_containing_role(obj, role)
            if roles:
                result.append(braille.Region(" " + self._as_string(roles)))
        return result

    @log_generator_output
    def _generate_state_read_only(self, obj: Atspi.Accessible) -> list[str]:
        if AXObject.get_role(obj) in self._script.utilities.ROLES_WITH_REDUNDANT_READ_ONLY_STATE:
            return []
        return super()._generate_state_read_only(obj)

    @log_generator_output
    def _generate_text_substring(self, obj: Atspi.Accessible) -> list[str]:
        if not self._script.utilities.treat_as_text_object(obj):
            return []

        return super()._generate_text_substring(obj)

    @log_generator_output
    def _generate_accessible_label(self, obj: Atspi.Accessible) -> list[str]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_label(obj)

        label, _objects = self._script.utilities.infer_label_for(obj)
        if label:
            return [label]

        return super()._generate_accessible_label(obj)

    @log_generator_output
    def _generate_accessible_label_and_name(self, obj: Atspi.Accessible) -> list[str]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_label_and_name(obj)

        if self._script.utilities.is_text_block_element(
            obj
        ) and self._script.utilities.treat_as_text_object(obj):
            return []

        if AXUtilities.is_editable(obj) and AXUtilities.find_ancestor(obj, AXUtilities.is_code):
            return []

        role = self._get_resolved_role(obj)
        if role == Atspi.Role.LABEL and AXObject.supports_text(obj):
            return []

        return super()._generate_accessible_label_and_name(obj)

    @log_generator_output
    def _generate_accessible_description(self, obj: Atspi.Accessible) -> list[str]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_description(obj)

        # TODO - JD: Can this logic be moved into the default braille generator?
        if self._prefer_description_over_name(obj):
            return []

        return super()._generate_accessible_description(obj)

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[str]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_accessible_name(obj)

        braille_label = AXObject.get_attributes_dict(obj).get("braillelabel")
        if braille_label:
            return [braille_label]

        # TODO - JD: Can this logic be moved into the default braille generator?
        if self._prefer_description_over_name(obj):
            return [AXObject.get_description(obj)]

        name = AXObject.get_name(obj)
        if name and not AXUtilities.has_valid_name(obj):
            return []

        result = super()._generate_accessible_name(obj)
        if result and result[0] and not AXUtilities.has_explicit_name(obj):
            if (
                name
                and AXUtilities.is_editable(obj)
                and AXUtilities.is_text_block(obj, self._get_resolved_role(obj))
            ):
                return []
            result[0] = result[0].strip()
        elif not result and AXUtilities.is_check_box(obj):
            grid_cell = AXUtilities.find_ancestor(obj, AXUtilities.is_grid_cell)
            if grid_cell:
                return super()._generate_accessible_name(grid_cell)

        return result

    @log_generator_output
    def _generate_real_active_descendant_displayed_text(
        self,
        obj: Atspi.Accessible,
    ) -> list[str]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_real_active_descendant_displayed_text(obj)

        rad = AXUtilities.active_descendant(obj)
        return self._generate_text_content(rad)

    def generate_braille(
        self,
        obj: Atspi.Accessible,
        context: BrailleGeneratorContext,
        *,
        role: Atspi.Role | str | None = None,
        include_context: bool = True,
    ) -> tuple[list[braille.Region], braille.Region | None]:
        if not self._script.utilities.in_document_content(obj):
            tokens = ["WEB:", obj, "is not in document content. Calling default braille generator."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return super().generate_braille(
                obj, context, role=role, include_context=include_context
            )

        tokens = ["WEB: Generating braille for document object", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True, stack=True)

        # Links in document content are presented as their own braille regions, which carry
        # their underline. Don't have the text regions scan all the document's links inline.
        context = replace(context, indicate_links=False)

        include_context = not self._script.utilities.in_document_content(obj)
        if self._script.utilities.is_clickable_element(obj) or self._script.utilities.is_link(obj):
            role = Atspi.Role.LINK
        elif AXUtilities.is_custom_image(obj):
            role = Atspi.Role.IMAGE
        elif AXUtilities.is_anchor(obj):
            role = Atspi.Role.STATIC
        elif self._script.utilities.treat_as_div(obj, offset=self._get_start_offset(obj)):
            role = Atspi.Role.SECTION

        if AXUtilities.is_menu_item(obj) and not AXUtilities.is_focused(obj):
            combo_box = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_combo_box)
            if combo_box and not AXUtilities.is_expanded(combo_box):
                obj = combo_box
        return super().generate_braille(obj, context, role=role, include_context=include_context)

    def generate_contents(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        context: BrailleGeneratorContext,
    ) -> tuple[list[list[braille.Region]], braille.Region | None]:
        self._context = context
        if context.presented_names is None:
            self._context = replace(context, presented_names=set())
        try:
            return self._generate_web_braille_contents(contents)
        finally:
            self._context = context

    def _generate_web_braille_contents(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
    ) -> tuple[list[list[braille.Region]], braille.Region | None]:
        if not contents:
            return [], None

        result: list[list[braille.Region]] = []
        contents = self._script.utilities.filter_contents_for_presentation(
            contents, infer_labels=True
        )

        position = self._context.reading_position
        if position is None:
            position = focus_manager.get_manager().resolve_reading_position(self._script)
        _root, obj, offset = position
        index = self._script.utilities.find_object_in_contents(obj, offset, contents)

        last_region: braille.Region | None = None
        focused_region = None
        original_context = self._context
        if contents and AXUtilities.is_editable(contents[0][0]):
            first = contents[0][0]
            block = AXUtilities.get_nearest_block_ancestor(first)
            if block != first and AXUtilities.is_editable(block):
                self._context = replace(original_context, content_subject=block)
                label = self._as_string(self._generate_accessible_label_and_name(block))
                if label:
                    last_region = braille.Component(block, label)
                    result.append([last_region])
                self._context = original_context

        for i, content in enumerate(contents):
            acc, start, end, string = content
            item_context = replace(
                original_context,
                content_item=ContentItem(
                    start_offset=start,
                    end_offset=end,
                    string=string,
                    caret_offset=offset if i == index and acc == obj else None,
                ),
                content_position=ContentPosition(index=i, total=len(contents)),
                content_subject=acc,
                next_content_subject=contents[i + 1][0] if i + 1 < len(contents) else None,
            )
            regions, f_region = self.generate_braille(acc, item_context)
            if not regions:
                continue

            if i == index:
                focused_region = f_region

            if last_region and regions:
                last_char = next_char = ""
                if last_region.string:
                    last_char = last_region.string[-1]
                if regions[0].string:
                    next_char = regions[0].string[0]
                if self._needs_separator(last_char, next_char):
                    regions.insert(0, braille.Region(" "))

            last_region = regions[-1]
            result.append(regions)

        self._context = original_context
        return result, focused_region
