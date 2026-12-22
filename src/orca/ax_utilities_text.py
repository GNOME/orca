# Orca
#
# Copyright 2024-2026 Igalia, S.L.
# Copyright 2024 GNOME Foundation Inc.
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

# pylint: disable=too-many-public-methods
# pylint: disable=too-many-lines
# pylint: disable=too-many-locals
# pylint: disable=too-many-branches

"""Utilities for accessible text."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import ax_cache_manager, debug
from .ax_component import AXComponent
from .ax_hypertext import AXHypertext
from .ax_object import AXObject
from .ax_text import AXText, AXTextAttribute
from .ax_utilities_application import AXUtilitiesApplication
from .ax_utilities_hypertext import AXUtilitiesHypertext
from .ax_utilities_object import AXUtilitiesObject
from .ax_utilities_role import AXUtilitiesRole

if TYPE_CHECKING:
    from collections.abc import Collection, Generator
    from typing import ClassVar

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from .enums import CaretSetReason, TextUnit


@dataclass(frozen=True)
class LastCaretSet:
    """Records the most recent caret offset Orca set, and why."""

    obj: Atspi.Accessible
    offset: int
    time: float
    reason: CaretSetReason


class _AXUtilitiesTextCache:
    """Provides text-specific access to manager-backed cached values."""

    TEXT_ATTRIBUTES = "AXUtilitiesText.text-attributes"
    SELECTED_TEXT = "AXUtilitiesText.selected-text"
    LAST_TEXT_UNIT_SPOKEN = "AXUtilitiesText.last-text-unit-spoken"

    _TEXT_ATTRIBUTES_KEY = "text-attributes"
    _LAST_TEXT_UNIT_SPOKEN_KEY = "last-text-unit-spoken"

    def __init__(self) -> None:
        self._manager = ax_cache_manager.get_manager()
        for namespace in (
            self.TEXT_ATTRIBUTES,
            self.SELECTED_TEXT,
            self.LAST_TEXT_UNIT_SPOKEN,
        ):
            self._manager.register_cache(
                self,
                namespace,
                lifetime=ax_cache_manager.Lifetime.PROCESS,
                clear_on_demand=ax_cache_manager.ClearPolicy.PRESERVE,
                clear_interval_seconds=None,
            )
        self._text_attributes_cache = self._manager.get_cache(self, self.TEXT_ATTRIBUTES)
        self._selected_text_cache = self._manager.get_cache(self, self.SELECTED_TEXT)
        self._last_text_unit_spoken_cache = self._manager.get_cache(
            self, self.LAST_TEXT_UNIT_SPOKEN
        )

    def get_last_text_unit_spoken(self) -> tuple[TextUnit | None, str | None]:
        """Returns the cached last text unit spoken and its optional text."""

        if self._last_text_unit_spoken_cache is None:
            return None, None

        return self._last_text_unit_spoken_cache.get(self._LAST_TEXT_UNIT_SPOKEN_KEY, (None, None))

    def set_last_text_unit_spoken(self, unit: TextUnit, text: str | None = None) -> None:
        """Stores the last text unit spoken and its optional text."""

        if self._last_text_unit_spoken_cache is not None:
            self._last_text_unit_spoken_cache.put(self._LAST_TEXT_UNIT_SPOKEN_KEY, (unit, text))

    def get_text_attributes(self) -> dict[str, str]:
        """Returns the cached text attributes."""

        if self._text_attributes_cache is None:
            return {}

        return self._text_attributes_cache.get(self._TEXT_ATTRIBUTES_KEY, {})

    def set_text_attributes(self, attributes: dict[str, str]) -> None:
        """Stores the current text attributes."""

        if self._text_attributes_cache is not None:
            self._text_attributes_cache.put(self._TEXT_ATTRIBUTES_KEY, attributes)

    def get_selected_text(self, obj: Atspi.Accessible) -> tuple[str, int, int]:
        """Returns the cached selected string, start, and end for obj."""

        if self._selected_text_cache is None:
            return "", 0, 0

        return self._selected_text_cache.get(ax_cache_manager.get_object_key(obj), ("", 0, 0))

    def set_selected_text(self, obj: Atspi.Accessible, selection: tuple[str, int, int]) -> None:
        """Stores the selected string, start, and end for obj."""

        if self._selected_text_cache is not None:
            self._selected_text_cache.put(ax_cache_manager.get_object_key(obj), selection)


class AXUtilitiesText:
    """Utilities for accessible text."""

    @staticmethod
    def text_selection_positions_are_equivalent(
        obj1: Atspi.Accessible,
        offset1: int,
        obj2: Atspi.Accessible,
        offset2: int,
    ) -> bool:
        """Returns True if both positions represent the same selection boundary."""

        comparison = AXUtilitiesHypertext.compare_text_positions(obj1, offset1, obj2, offset2)
        if comparison == 0:
            return True
        if obj1 == obj2:
            start, end = sorted((offset1, offset2))
            return AXText.get_substring(obj1, start, end) == "\n"

        if comparison < 0:
            before_obj, before_offset = obj1, offset1
            after_obj, after_offset = obj2, offset2
        else:
            before_obj, before_offset = obj2, offset2
            after_obj, after_offset = obj1, offset1
        if before_offset != AXText.get_character_count(before_obj) or after_offset != 0:
            return False
        if AXUtilitiesObject.get_common_ancestor(before_obj, after_obj) is None:
            return False

        between = AXUtilitiesHypertext.expand_eocs_in_range(
            before_obj,
            before_offset,
            after_obj,
            after_offset,
            include_start=False,
            include_end=False,
        )
        return not between

    @staticmethod
    def get_selection_anchor_offset(
        obj: Atspi.Accessible,
        focus_offset: int,
        selection_start: int,
        selection_end: int,
    ) -> int:
        """Returns the fixed endpoint opposite focus_offset in obj's selection."""

        if selection_start == selection_end:
            return focus_offset
        if AXUtilitiesText.text_selection_positions_are_equivalent(
            obj, focus_offset, obj, selection_start
        ):
            return selection_end
        if AXUtilitiesText.text_selection_positions_are_equivalent(
            obj, focus_offset, obj, selection_end
        ):
            return selection_start
        return focus_offset

    @staticmethod
    def get_text_selection_container(obj: Atspi.Accessible) -> Atspi.Accessible:
        """Returns the container for the text selection at obj."""

        result = obj
        found_selection = False
        ancestor = obj
        while ancestor is not None:
            ranges = AXText.get_selected_ranges(ancestor)
            if not ranges:
                if found_selection:
                    break
                ancestor = AXObject.get_parent(ancestor)
                continue

            result = ancestor
            found_selection = True
            start = ranges[0][0]
            end = ranges[-1][1]
            if start > 0 or end < AXText.get_character_count(ancestor):
                break
            ancestor = AXObject.get_parent(ancestor)

        tokens = ["AXUtilitiesText: Text selection container for", obj, "is", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def _find_text_selection_endpoint(
        root: Atspi.Accessible,
        *,
        find_start: bool,
        ranges: list[tuple[int, int]] | None = None,
        selected_text: str | None = None,
    ) -> tuple[Atspi.Accessible, int] | None:
        if ranges is None:
            ranges = AXText.get_selected_ranges(root)
        if ranges:
            start, end = ranges[0] if find_start else ranges[-1]
            string = selected_text
            if string is None:
                string = AXText.get_substring(root, start, end)
            if find_start and not string.startswith("\ufffc"):
                return root, start
            if not find_start and not string.endswith("\ufffc"):
                return root, max(start, end - 1)

            searched_children: set[Atspi.Accessible] = set()
            offsets = range(start, end) if find_start else range(end - 1, start - 1, -1)
            for offset in offsets:
                if string[offset - start] != "\ufffc":
                    return root, offset
                child = AXHypertext.get_child_at_offset(root, offset)
                if child is None or child in searched_children:
                    continue
                searched_children.add(child)
                result = AXUtilitiesText._find_text_selection_endpoint(child, find_start=find_start)
                if result is not None:
                    return result
                if AXUtilitiesRole.is_image_or_canvas(child):
                    return child, 0

        child_count = AXObject.get_child_count(root)
        indices = range(child_count) if find_start else range(child_count - 1, -1, -1)
        for i in indices:
            child = AXObject.get_child(root, i, child_count)
            if ranges and child in searched_children:
                continue
            result = AXUtilitiesText._find_text_selection_endpoint(
                child,
                find_start=find_start,
            )
            if result is not None:
                return result
        return None

    @staticmethod
    def get_text_selection_endpoints(
        root: Atspi.Accessible,
        ranges: list[tuple[int, int]] | None = None,
    ) -> tuple[
        tuple[Atspi.Accessible | None, int],
        tuple[Atspi.Accessible | None, int],
    ]:
        """Returns the first and last selected text positions under root."""

        if ranges is None:
            ranges = AXText.get_selected_ranges(root)
        start: tuple[Atspi.Accessible | None, int] = (None, -1)
        end: tuple[Atspi.Accessible | None, int] = (None, -1)
        text = AXText.get_substring(root, *ranges[0]) if len(ranges) == 1 else None
        if found_start := AXUtilitiesText._find_text_selection_endpoint(
            root, find_start=True, ranges=ranges, selected_text=text
        ):
            start = found_start
            end = (
                AXUtilitiesText._find_text_selection_endpoint(
                    root, find_start=False, ranges=ranges, selected_text=text
                )
                or end
            )
        tokens = [
            "AXUtilitiesText: Text selection endpoints under",
            root,
            "are",
            start,
            end,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return start, end

    @staticmethod
    def get_text_selection_elements(
        start_obj: Atspi.Accessible | None,
        end_obj: Atspi.Accessible | None,
    ) -> list[Atspi.Accessible]:
        """Returns the selected elements from start_obj through end_obj."""

        if not (start_obj and end_obj):
            return []
        if AXObject.is_dead(start_obj):
            msg = "AXUtilitiesText: Cannot get selection elements: Start object is dead."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return []

        def _is_selection_element(x: Atspi.Accessible) -> bool:
            return AXUtilitiesRole.is_web_element(x) or AXObject.supports_text(x)

        def _include(x: Atspi.Accessible) -> bool:
            return x is not None and _is_selection_element(x)

        def _exclude(x: Atspi.Accessible) -> bool:
            if not AXUtilitiesRole.is_static(x) or AXUtilitiesRole.is_web_element(x):
                return False
            return AXUtilitiesObject.find_ancestor(x, AXUtilitiesRole.is_web_element) is not None

        elements = []
        start_parent = AXObject.get_parent(start_obj)
        for i in range(
            AXObject.get_index_in_parent(start_obj), AXObject.get_child_count(start_parent)
        ):
            child = AXObject.get_child(start_parent, i)
            if not _is_selection_element(child):
                continue
            elements.append(child)
            descendants = []
            if not AXUtilitiesRole.is_code(child):
                descendants = AXUtilitiesObject.find_all_descendants(child, _include, _exclude)
                elements.extend(descendants)
            if end_obj == child or end_obj in descendants:
                break

        if end_obj == start_obj:
            return elements
        if end_obj not in elements:
            elements.append(end_obj)
            if not AXUtilitiesRole.is_code(end_obj):
                elements.extend(AXUtilitiesObject.find_all_descendants(end_obj, _include, _exclude))

        end_parent = AXObject.get_parent(end_obj)
        end_index = AXObject.get_index_in_parent(end_obj)
        last_obj = AXObject.get_child(end_parent, end_index + 1) or end_obj
        try:
            elements_end = elements.index(last_obj)
        except ValueError:
            pass
        else:
            if last_obj == end_obj:
                elements_end += 1
            elements = elements[:elements_end]
        return elements

    @staticmethod
    def get_text_selection_endpoint_for_reading_position(
        obj: Atspi.Accessible,
        offset: int,
        *,
        after_embedded_object: bool,
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the text-selection endpoint for the reading position."""

        if AXObject.supports_text(obj):
            if offset > 0 and AXText.get_substring(obj, offset - 1, offset) == "\ufffc":
                child = AXHypertext.get_child_at_offset(obj, offset - 1)
                if child is not None and child != obj and AXObject.supports_text(child):
                    child_offset = AXText.get_character_count(child)
                    tokens = [
                        "AXUtilitiesText: Using the end of embedded text child",
                        child,
                        "at offset",
                        child_offset,
                        "for position",
                        offset,
                        "in",
                        obj,
                    ]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    return AXUtilitiesText.get_text_selection_endpoint_for_reading_position(
                        child,
                        child_offset,
                        after_embedded_object=after_embedded_object,
                    )
            return obj, offset

        child = obj
        parent = AXObject.get_parent(child)
        while parent is not None:
            if AXObject.supports_text(parent):
                child_offset = AXHypertext.get_character_offset_in_parent(child)
                if child_offset >= 0:
                    result = child_offset + int(after_embedded_object)
                    tokens = [
                        "AXUtilitiesText: Using embedded object character in",
                        parent,
                        "at offset",
                        result,
                        "for",
                        obj,
                    ]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    return parent, result
            child = parent
            parent = AXObject.get_parent(child)

        return None, -1

    @staticmethod
    def get_reading_position_for_text_selection_endpoint(
        obj: Atspi.Accessible,
        offset: int,
        *,
        endpoint_is_start: bool,
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the reading position represented by a text-selection endpoint."""

        embedded_offset = offset if endpoint_is_start else offset - 1
        if embedded_offset < 0:
            return obj, offset
        if AXText.get_substring(obj, embedded_offset, embedded_offset + 1) != "\ufffc":
            return obj, offset

        child = AXHypertext.get_child_at_offset(obj, embedded_offset)
        if child is None or child == obj or not AXObject.supports_text(child):
            return obj, offset

        child_offset = 0 if endpoint_is_start else AXText.get_character_count(child)
        tokens = [
            "AXUtilitiesText: Using embedded text child",
            child,
            "at offset",
            child_offset,
            "for selection endpoint",
            offset,
            "in",
            obj,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return AXUtilitiesText.get_reading_position_for_text_selection_endpoint(
            child,
            child_offset,
            endpoint_is_start=endpoint_is_start,
        )

    LAST_CARET_SET: ClassVar[LastCaretSet | None] = None
    _CACHE = _AXUtilitiesTextCache()
    LINK_STYLING_ATTRIBUTES: ClassVar[frozenset[AXTextAttribute]] = frozenset(
        {
            AXTextAttribute.FG_COLOR,
            AXTextAttribute.UNDERLINE,
        }
    )

    @staticmethod
    def get_last_text_unit_spoken() -> tuple[TextUnit | None, str | None]:
        """Returns the last text unit spoken and its optional text."""

        return AXUtilitiesText._CACHE.get_last_text_unit_spoken()

    @staticmethod
    def set_last_text_unit_spoken(unit: TextUnit, text: str | None = None) -> None:
        """Sets the last text unit spoken and its optional text."""

        AXUtilitiesText._CACHE.set_last_text_unit_spoken(unit, text)

    @staticmethod
    def get_cached_text_attributes() -> dict[str, str]:
        """Returns the cached text attributes dict."""

        return AXUtilitiesText._CACHE.get_text_attributes()

    @staticmethod
    def update_cached_text_attributes(obj: Atspi.Accessible, offset: int | None = None) -> None:
        """Updates the cached text attributes for the current position."""

        AXUtilitiesText._CACHE.set_text_attributes(
            AXText.get_text_attributes_at_offset(obj, offset)[0]
        )

    @staticmethod
    def is_at_link_boundary(
        obj: Atspi.Accessible,
        run_start: int,
        run_end: int,
    ) -> bool:
        """Returns True if any hyperlink boundary coincides with a boundary of the text run."""

        for link in AXUtilitiesHypertext.get_all_links(obj):
            if AXHypertext.get_link_start_offset(link) in (run_start, run_end):
                return True
            if AXHypertext.get_link_end_offset(link) in (run_start, run_end):
                return True
        return False

    @staticmethod
    def get_redundant_text_attributes(
        obj: Atspi.Accessible,
        run_start: int,
        run_end: int,
        *,
        changed: Collection[AXTextAttribute] | None = None,
    ) -> frozenset[AXTextAttribute]:
        """Returns text attributes that are redundant at this position."""

        if changed is not None and AXUtilitiesText.LINK_STYLING_ATTRIBUTES.isdisjoint(changed):
            return frozenset()

        if AXUtilitiesText.is_at_link_boundary(obj, run_start, run_end):
            return AXUtilitiesText.LINK_STYLING_ATTRIBUTES
        return frozenset()

    @staticmethod
    def _get_raw_attribute_changes(
        cached_attrs: dict[str, str],
        current_attrs: dict[str, str],
    ) -> dict[str, tuple[str | None, str | None]]:
        """Returns raw attribute changes between cached and current, filtering spurious spelling."""

        raw_changes: dict[str, tuple[str | None, str | None]] = {}
        for key in set(cached_attrs) | set(current_attrs):
            old_value = cached_attrs.get(key)
            new_value = current_attrs.get(key)
            if old_value != new_value:
                raw_changes[key] = (old_value, new_value)

        # Spelling/grammar keys fluctuate between absent and present without a real
        # status change. Only treat them as changed if the error status truly differs.
        spelling_keys = ("invalid", "text-spelling")
        error_values = {"spelling", "misspelled", "grammar"}
        old_errors = {cached_attrs.get(k) for k in spelling_keys} & error_values
        new_errors = {current_attrs.get(k) for k in spelling_keys} & error_values
        if old_errors == new_errors:
            for key in spelling_keys:
                raw_changes.pop(key, None)

        return raw_changes

    @staticmethod
    def get_text_attribute_changes(
        obj: Atspi.Accessible,
        offset: int | None = None,
        run: tuple[dict[str, str], int, int] | None = None,
    ) -> list[tuple[AXTextAttribute, str | None, str | None]]:
        """Returns a list of (attribute, old_value, new_value) for attributes that changed."""

        if run is None:
            run = AXText.get_text_attributes_at_offset(obj, offset)
        current_attrs, run_start, run_end = run
        cached_attrs = AXUtilitiesText._CACHE.get_text_attributes()

        # An empty cache means focus moved to a non-text object (e.g. the frame),
        # so there is no baseline to diff against. Use the caret position's attributes
        # as the baseline so the selection walk below can find the actual change.
        if not cached_attrs:
            cached_attrs = current_attrs

        all_raw_changes: dict[str, tuple[str | None, str | None]] = {}

        # When text is selected, the formatting change is in the selection, not at the
        # caret. Walk the selection first and cache the run attrs so subsequent changes
        # (e.g. italic after bold) are detected against the selected text's state.
        ranges = AXText.get_selected_ranges(obj)
        if ranges:
            sel_start, sel_end = ranges[0][0], ranges[-1][1]
            for _start, _end, run_attrs in AXUtilitiesText.get_all_text_attributes(
                obj, sel_start, sel_end
            ):
                all_raw_changes = AXUtilitiesText._get_raw_attribute_changes(
                    cached_attrs, run_attrs
                )
                if all_raw_changes:
                    current_attrs = run_attrs
                    break

        # Fall back to checking the caret position when there is no selection.
        if not all_raw_changes:
            all_raw_changes = AXUtilitiesText._get_raw_attribute_changes(
                cached_attrs, current_attrs
            )

        if all_raw_changes:
            tokens = ["AXText: All attribute changes for", obj, ":", all_raw_changes]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        changes: list[tuple[AXTextAttribute, str | None, str | None]] = []
        changed_attrs: set[AXTextAttribute] = set()
        for attr in AXTextAttribute:
            key = attr.get_attribute_name()
            if key in all_raw_changes:
                old_value, new_value = all_raw_changes[key]
                changes.append((attr, old_value, new_value))
                changed_attrs.add(attr)

        # A paragraph style change subsumes individual formatting changes.
        if AXTextAttribute.PARAGRAPH_STYLE in changed_attrs:
            changes = [
                (attr, old, new)
                for attr, old, new in changes
                if attr == AXTextAttribute.PARAGRAPH_STYLE
            ]
        # Many simultaneous changes indicate a bulk operation (e.g. style re-application).
        # Announce the current paragraph style so the user knows what was applied.
        elif len(changes) > 3:
            style = current_attrs.get("paragraph-style", "")
            if style:
                changes = [(AXTextAttribute.PARAGRAPH_STYLE, None, style)]
            else:
                changes = []
        # TEXT_DECORATION is redundant when UNDERLINE or STRIKETHROUGH also changed.
        elif AXTextAttribute.TEXT_DECORATION in changed_attrs and changed_attrs & {
            AXTextAttribute.UNDERLINE,
            AXTextAttribute.STRIKETHROUGH,
        }:
            changes = [
                (attr, old, new)
                for attr, old, new in changes
                if attr != AXTextAttribute.TEXT_DECORATION
            ]

        # Link styling attributes (underline, fg-color) are redundant when the change
        # is at a hyperlink boundary because the link role is already announced.
        if changed_attrs & AXUtilitiesText.LINK_STYLING_ATTRIBUTES and offset is not None:
            if AXUtilitiesText.is_at_link_boundary(obj, run_start, run_end):
                changes = [
                    (attr, old, new)
                    for attr, old, new in changes
                    if attr not in AXUtilitiesText.LINK_STYLING_ATTRIBUTES
                ]

        AXUtilitiesText._CACHE.set_text_attributes(current_attrs)
        return changes

    @staticmethod
    def get_character_at_point(obj: Atspi.Accessible, x: int, y: int) -> tuple[str, int, int]:
        """Returns the (character, start, end) at the specified point."""

        offset = AXText.get_offset_at_point(obj, x, y)
        if not 0 <= offset < AXText.get_character_count(obj):
            return "", 0, 0

        return AXText.get_character_at_offset(obj, offset)

    @staticmethod
    def get_character_overflow_count(obj: Atspi.Accessible) -> int:
        """Returns the number of characters in obj that extend beyond its rect."""

        extents = AXComponent.get_rect(obj)
        count = 0
        length = AXText.get_character_count(obj)
        for i in range(length):
            rect = AXText.get_character_rect(obj, i)
            if rect.x < extents.x:
                count += 1
            elif rect.x + rect.width > extents.x + extents.width:
                count += length - i
                break
        return count

    @staticmethod
    def get_next_character(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> tuple[str, int, int]:
        """Returns the next (character, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_character, start, end = AXText.get_character_at_offset(obj, offset)
        if not current_character:
            return "", 0, 0

        length = AXText.get_character_count(obj)
        next_offset = max(end, offset + 1)

        while next_offset < length:
            next_character, next_start, next_end = AXText.get_character_at_offset(obj, next_offset)
            if (next_character, next_start, next_end) != (current_character, start, end):
                return next_character, next_start, next_end
            next_offset += 1

        return "", 0, 0

    @staticmethod
    def get_previous_character(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> tuple[str, int, int]:
        """Returns the previous (character, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_character, start, end = AXText.get_character_at_offset(obj, offset)
        if not current_character:
            return "", 0, 0

        if start <= 0:
            return "", 0, 0

        prev_offset = start - 1

        while prev_offset >= 0:
            prev_character, prev_start, prev_end = AXText.get_character_at_offset(obj, prev_offset)
            if (prev_character, prev_start, prev_end) != (current_character, start, end):
                return prev_character, prev_start, prev_end
            prev_offset -= 1

        return "", 0, 0

    @staticmethod
    def iter_character(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> Generator[tuple[str, int, int], None, None]:
        """Generator to iterate by character in obj starting with the character at offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        last_result = None
        length = AXText.get_character_count(obj)
        while offset < length:
            character, start, end = AXText.get_character_at_offset(obj, offset)
            if last_result is None and not character:
                return
            if character and (character, start, end) != last_result:
                yield character, start, end
            offset = max(end, offset + 1)
            last_result = character, start, end

    @staticmethod
    def get_word_at_point(obj: Atspi.Accessible, x: int, y: int) -> tuple[str, int, int]:
        """Returns the (word, start, end) at the specified point."""

        offset = AXText.get_offset_at_point(obj, x, y)
        if not 0 <= offset < AXText.get_character_count(obj):
            return "", 0, 0

        return AXText.get_word_at_offset(obj, offset)

    @staticmethod
    def get_next_word(obj: Atspi.Accessible, offset: int | None = None) -> tuple[str, int, int]:
        """Returns the next (word, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_word, start, end = AXText.get_word_at_offset(obj, offset)
        if not current_word:
            return "", 0, 0

        length = AXText.get_character_count(obj)
        next_offset = max(end, offset + 1)

        while next_offset < length:
            next_word, next_start, next_end = AXText.get_word_at_offset(obj, next_offset)
            if (next_word, next_start, next_end) != (current_word, start, end):
                return next_word, next_start, next_end
            next_offset += 1

        return "", 0, 0

    @staticmethod
    def get_previous_word(obj: Atspi.Accessible, offset: int | None = None) -> tuple[str, int, int]:
        """Returns the previous (word, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_word, start, end = AXText.get_word_at_offset(obj, offset)
        if not current_word:
            return "", 0, 0

        if start <= 0:
            return "", 0, 0

        prev_offset = start - 1

        while prev_offset >= 0:
            prev_word, prev_start, prev_end = AXText.get_word_at_offset(obj, prev_offset)
            if (prev_word, prev_start, prev_end) != (current_word, start, end):
                return prev_word, prev_start, prev_end
            prev_offset -= 1

        return "", 0, 0

    @staticmethod
    def iter_word(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> Generator[tuple[str, int, int], None, None]:
        """Generator to iterate by word in obj starting with the word at offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        last_result = None
        length = AXText.get_character_count(obj)
        while offset < length:
            word, start, end = AXText.get_word_at_offset(obj, offset)
            if last_result is None and not word:
                return
            if word and (word, start, end) != last_result:
                yield word, start, end
            offset = max(end, offset + 1)
            last_result = word, start, end

    @staticmethod
    def get_line_at_point(obj: Atspi.Accessible, x: int, y: int) -> tuple[str, int, int]:
        """Returns the (line, start, end) at the specified point."""

        offset = AXText.get_offset_at_point(obj, x, y)
        if not 0 <= offset < AXText.get_character_count(obj):
            return "", 0, 0

        return AXText.get_line_at_offset(obj, offset)

    @staticmethod
    def get_next_line(obj: Atspi.Accessible, offset: int | None = None) -> tuple[str, int, int]:
        """Returns the next (line, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        line = AXText.get_line_at_offset(obj, offset)
        return AXUtilitiesText._get_next_line(obj, offset, line)

    @staticmethod
    def _get_next_line(
        obj: Atspi.Accessible, offset: int, line: tuple[str, int, int]
    ) -> tuple[str, int, int]:
        """Returns the (string, start, end) after line."""

        if not line[0]:
            return "", 0, 0

        length = AXText.get_character_count(obj)
        next_offset = max(line[2], offset + 1)

        while next_offset < length:
            next_line = AXText.get_line_at_offset(obj, next_offset)
            if next_line != line:
                return next_line
            next_offset += 1

        return "", 0, 0

    @staticmethod
    def get_previous_line(obj: Atspi.Accessible, offset: int | None = None) -> tuple[str, int, int]:
        """Returns the previous (line, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_line, start, end = AXText.get_line_at_offset(obj, offset)
        if not current_line and offset == AXText.get_character_count(obj):
            current_line, start, end = AXText.get_line_at_offset(obj, offset - 1)
            if current_line.endswith("\n"):
                start = offset - 1

        if not current_line or start <= 0:
            return "", 0, 0

        prev_offset = start - 1

        while prev_offset >= 0:
            prev_line, prev_start, prev_end = AXText.get_line_at_offset(obj, prev_offset)
            if (prev_line, prev_start, prev_end) != (current_line, start, end):
                return prev_line, prev_start, prev_end
            prev_offset -= 1

        return "", 0, 0

    @staticmethod
    def iter_line(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> Generator[tuple[str, int, int], None, None]:
        """Generator to iterate by line in obj starting with the line at offset."""

        if offset is not None and offset >= AXText.get_character_count(obj):
            return

        line = AXText.get_line_at_offset(obj, offset)
        if not line[0]:
            return

        # If the caller provides an offset positioned at the end boundary of the
        # current line (e.g. start iteration from the previous line's end), some
        # implementations of Atspi return the same line again for that offset.
        # To avoid yielding duplicates (e.g. in get_visible_lines()), only yield
        # the current line when the offset points inside it; otherwise start with
        # the next distinct line.
        if offset is None or offset < line[2]:
            yield line

        while True:
            next_line = AXUtilitiesText._get_next_line(obj, line[1], line)
            if not next_line[0] or next_line[1] <= line[1]:
                break
            yield next_line
            line = next_line

    @staticmethod
    def offsets_are_on_same_line(
        obj: Atspi.Accessible,
        offset1: int,
        offset2: int,
    ) -> bool:
        """Returns True if offset1 and offset2 are on the same line in obj."""

        line1, start1, end1 = AXText.get_line_at_offset(obj, offset1)
        if not line1:
            return False

        line2, start2, end2 = AXText.get_line_at_offset(obj, offset2)
        return (line2, start2, end2) == (line1, start1, end1)

    @staticmethod
    def offset_is_on_current_line(obj: Atspi.Accessible, offset: int) -> bool:
        """Returns True if offset is on the same line as the caret in obj."""

        return AXUtilitiesText.offsets_are_on_same_line(obj, AXText.get_caret_offset(obj), offset)

    @staticmethod
    def is_whitespace_at_end_of_line(obj: Atspi.Accessible, offset: int) -> bool:
        """Returns True if the character at offset is whitespace at the end of its line."""

        if not AXText.get_character_at_offset(obj, offset)[0].isspace():
            return False

        _line, _start, end = AXText.get_line_at_offset(obj, offset)
        return offset == end - 1

    @staticmethod
    def has_sentence_ending(text: str) -> bool:
        """Check if text contains a sentence ending."""

        return bool(text and re.search(r"\S[.!?]+(\s|\ufffc|$)", text))

    @staticmethod
    def get_sentence_at_point(obj: Atspi.Accessible, x: int, y: int) -> tuple[str, int, int]:
        """Returns the (sentence, start, end) at the specified point."""

        offset = AXText.get_offset_at_point(obj, x, y)
        if not 0 <= offset < AXText.get_character_count(obj):
            return "", 0, 0

        return AXText.get_sentence_at_offset(obj, offset)

    @staticmethod
    def get_next_sentence(obj: Atspi.Accessible, offset: int | None = None) -> tuple[str, int, int]:
        """Returns the next (sentence, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_sentence, start, end = AXText.get_sentence_at_offset(obj, offset)
        if not current_sentence:
            return "", 0, 0

        length = AXText.get_character_count(obj)
        next_offset = max(end, offset + 1)

        while next_offset < length:
            next_sentence, next_start, next_end = AXText.get_sentence_at_offset(obj, next_offset)
            if (next_sentence, next_start, next_end) != (current_sentence, start, end):
                return next_sentence, next_start, next_end
            next_offset += 1

        return "", 0, 0

    @staticmethod
    def get_previous_sentence(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> tuple[str, int, int]:
        """Returns the previous (sentence, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_sentence, start, end = AXText.get_sentence_at_offset(obj, offset)
        if not current_sentence:
            return "", 0, 0

        if start <= 0:
            return "", 0, 0

        prev_offset = start - 1

        while prev_offset >= 0:
            prev_sentence, prev_start, prev_end = AXText.get_sentence_at_offset(obj, prev_offset)
            if (prev_sentence, prev_start, prev_end) != (current_sentence, start, end):
                return prev_sentence, prev_start, prev_end
            prev_offset -= 1

        return "", 0, 0

    @staticmethod
    def iter_sentence(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> Generator[tuple[str, int, int], None, None]:
        """Generator to iterate by sentence in obj starting with the sentence at offset."""

        sentence, start, end = AXText.get_sentence_at_offset(obj, offset)
        if not sentence:
            return

        # Avoid yielding a duplicate when the starting offset is exactly at the
        # end boundary of the current sentence. Some implementations can return
        # the same (sentence, start, end) again for that offset.
        if offset is None or offset < end:
            yield sentence, start, end
        current_start = start

        while True:
            next_sentence, next_start, next_end = AXUtilitiesText.get_next_sentence(
                obj,
                current_start,
            )
            if not next_sentence or next_start <= current_start:
                break
            yield next_sentence, next_start, next_end
            current_start = next_start

    @staticmethod
    def get_paragraph_at_point(obj: Atspi.Accessible, x: int, y: int) -> tuple[str, int, int]:
        """Returns the (paragraph, start, end) at the specified point."""

        offset = AXText.get_offset_at_point(obj, x, y)
        if not 0 <= offset < AXText.get_character_count(obj):
            return "", 0, 0

        return AXText.get_paragraph_at_offset(obj, offset)

    @staticmethod
    def get_next_paragraph(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> tuple[str, int, int]:
        """Returns the next (paragraph, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_paragraph, start, end = AXText.get_paragraph_at_offset(obj, offset)
        if not current_paragraph:
            return "", 0, 0

        length = AXText.get_character_count(obj)
        next_offset = max(end, offset + 1)

        while next_offset < length:
            next_paragraph, next_start, next_end = AXText.get_paragraph_at_offset(obj, next_offset)
            if (next_paragraph, next_start, next_end) != (current_paragraph, start, end):
                return next_paragraph, next_start, next_end
            next_offset += 1

        return "", 0, 0

    @staticmethod
    def get_previous_paragraph(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> tuple[str, int, int]:
        """Returns the previous (paragraph, start, end) for the current or specified offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        current_paragraph, start, end = AXText.get_paragraph_at_offset(obj, offset)
        if not current_paragraph:
            return "", 0, 0

        if start <= 0:
            return "", 0, 0

        prev_offset = start - 1

        while prev_offset >= 0:
            prev_paragraph, prev_start, prev_end = AXText.get_paragraph_at_offset(
                obj,
                prev_offset,
            )
            if (prev_paragraph, prev_start, prev_end) != (current_paragraph, start, end):
                return prev_paragraph, prev_start, prev_end
            prev_offset -= 1

        return "", 0, 0

    @staticmethod
    def iter_paragraph(
        obj: Atspi.Accessible,
        offset: int | None = None,
    ) -> Generator[tuple[str, int, int], None, None]:
        """Generator to iterate by paragraph in obj starting with the paragraph at offset."""

        if offset is None:
            offset = AXText.get_caret_offset(obj)

        last_result = None
        length = AXText.get_character_count(obj)
        while offset < length:
            paragraph, start, end = AXText.get_paragraph_at_offset(obj, offset)
            if last_result is None and not paragraph:
                return
            if paragraph and (paragraph, start, end) != last_result:
                yield paragraph, start, end
            offset = max(end, offset + 1)
            last_result = paragraph, start, end

    @staticmethod
    def supports_paragraph_iteration(obj: Atspi.Accessible) -> bool:
        """Returns True if paragraph iteration is supported on obj."""

        if not AXObject.supports_text(obj):
            return False

        string, start, end = AXText.get_paragraph_at_offset(obj, 0)
        result = string and 0 <= start < end
        tokens = ["AXText: Paragraph iteration supported on", obj, ":", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return bool(result)

    @staticmethod
    def get_last_caret_set() -> LastCaretSet | None:
        """Returns info about the most recent caret offset Orca set, or None."""

        return AXUtilitiesText.LAST_CARET_SET

    @staticmethod
    def set_caret_offset_with_reason(
        obj: Atspi.Accessible, offset: int, reason: CaretSetReason
    ) -> bool:
        """Records the requested caret offset, deferring selection commands to their setter."""

        # Selection commands move the caret by setting the selection. Setting it here
        # would first collapse the existing selection.
        result = reason.is_text_selection() or AXText.set_caret_offset(obj, offset)
        AXUtilitiesText.LAST_CARET_SET = LastCaretSet(obj, offset, time.monotonic(), reason)
        tokens = ["AXUtilitiesText: Caret target", offset, "in", obj, "reason:", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def set_caret_offset_to_start(obj: Atspi.Accessible, reason: CaretSetReason) -> bool:
        """Returns False if we definitely failed to set the offset. True cannot be trusted."""

        return AXUtilitiesText.set_caret_offset_with_reason(obj, 0, reason)

    @staticmethod
    def set_caret_offset_to_end(obj: Atspi.Accessible, reason: CaretSetReason) -> bool:
        """Returns False if we definitely failed to set the offset. True cannot be trusted."""

        count = AXText.get_character_count(obj)
        return AXUtilitiesText.set_caret_offset_with_reason(obj, count, reason)

    @staticmethod
    def has_selected_text(obj: Atspi.Accessible) -> bool:
        """Returns True if obj has selected text."""

        return bool(AXText.get_selected_ranges(obj))

    @staticmethod
    def is_all_text_selected(obj: Atspi.Accessible) -> bool:
        """Returns True of all the text in obj is selected."""

        length = AXText.get_character_count(obj)
        if not length:
            return False

        ranges = AXText.get_selected_ranges(obj)
        if not ranges:
            return False

        return ranges[0][0] == 0 and ranges[-1][1] == length

    @staticmethod
    def clear_all_selected_text(obj: Atspi.Accessible) -> None:
        """Attempts to clear the selected text."""

        # Remove from the end so earlier selection indices remain valid.
        for i in reversed(range(AXText.get_n_selections(obj))):
            AXText.remove_selection(obj, i)

    @staticmethod
    def get_selection_start_offset(obj: Atspi.Accessible) -> int:
        """Returns the leftmost offset of the selected text."""

        ranges = AXText.get_selected_ranges(obj)
        if ranges:
            return ranges[0][0]

        return -1

    @staticmethod
    def get_selection_end_offset(obj: Atspi.Accessible) -> int:
        """Returns the rightmost offset of the selected text."""

        ranges = AXText.get_selected_ranges(obj)
        if ranges:
            return ranges[-1][1]

        return -1

    @staticmethod
    def matches_cached_selection(obj: Atspi.Accessible, start: int, end: int) -> bool:
        """Returns whether the selected range matches the cached offsets."""

        _, cached_start, cached_end = AXUtilitiesText._CACHE.get_selected_text(obj)
        return start == cached_start and end == cached_end

    @staticmethod
    def get_cached_selected_text(obj: Atspi.Accessible) -> tuple[str, int, int]:
        """Returns the last known selected string, start, and end for obj."""

        string, start, end = AXUtilitiesText._CACHE.get_selected_text(obj)
        debug_string = string.replace("\n", "\\n")
        tokens = [
            "AXText: Cached selection for",
            obj,
            "is '",
            debug_string,
            "' (",
            start,
            ",",
            end,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return string, start, end

    @staticmethod
    def update_cached_selected_text(
        obj: Atspi.Accessible, *, selection: tuple[str, int, int] | None = None
    ) -> None:
        """Caches the supplied selection, querying obj when none is supplied."""

        if selection is None:
            selection = AXUtilitiesText.get_selected_text(obj)
        AXUtilitiesText._CACHE.set_selected_text(obj, selection)

    @staticmethod
    def get_selected_text(obj: Atspi.Accessible) -> tuple[str, int, int]:
        """Returns the selected string, start, and end for obj."""

        selections = AXText.get_selected_ranges(obj)
        if not selections:
            return "", 0, 0

        strings = []
        start_offset = -1
        end_offset = -1
        for selection in sorted(set(selections)):
            strings.append(AXText.get_substring(obj, *selection))
            end_offset = selection[1]
            if start_offset == -1:
                start_offset = selection[0]

        text = " ".join(strings)
        if debug.debugLevel <= debug.LEVEL_INFO:
            words = text.split()
            if len(words) > 20:
                debug_string = f"{' '.join(words[:5])} ... {' '.join(words[-5:])}"
            else:
                debug_string = text

            tokens = [
                "AXText: Selected text of",
                obj,
                "'",
                debug_string,
                "' (",
                start_offset,
                "-",
                end_offset,
                ")",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return text, start_offset, end_offset

    @staticmethod
    def set_selected_text(obj: Atspi.Accessible, start_offset: int, end_offset: int) -> bool:
        """Returns False if we definitely failed to set the selection. True cannot be trusted."""

        # TODO - JD: For now we always assume and operate on the first selection.
        # This preserves the original functionality prior to the refactor. But whether
        # that functionality is what it should be needs investigation.
        if AXText.get_n_selections(obj) > 0:
            result = AXText.update_existing_selection(obj, start_offset, end_offset)
        else:
            result = AXText.add_new_selection(obj, start_offset, end_offset)

        if result and debug.debugLevel <= debug.LEVEL_INFO:
            substring = AXText.get_substring(obj, start_offset, end_offset)
            selection = AXUtilitiesText.get_selected_text(obj)[0]
            if substring != selection:
                msg = "AXText: Substring and selected text do not match."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        return result

    @staticmethod
    def _build_text_maps(text: str) -> tuple[dict[int, int], list[int]]:
        """Returns (byte_to_char, char_to_byte) UTF-8 offset maps for text.

        byte_to_char[b] is the index of the character at byte offset b.
        char_to_byte[i] is the starting byte offset of character i;
        """

        byte_to_char: dict[int, int] = {}
        char_to_byte: list[int] = [0]
        byte = 0
        for i, ch in enumerate(text):
            for _ in range(len(ch.encode("utf-8"))):
                byte_to_char[byte] = i
                byte += 1
            char_to_byte.append(byte)
        byte_to_char[byte] = len(text)
        return byte_to_char, char_to_byte

    @staticmethod
    def get_all_text_attributes(
        obj: Atspi.Accessible,
        start_offset: int = 0,
        end_offset: int = -1,
        *,
        need_paragraph_attributes: bool = True,
    ) -> list[tuple[int, int, dict[str, str]]]:
        """Returns a list of (start, end, attrs dict) tuples for obj."""

        if not AXObject.supports_text(obj):
            return []

        if end_offset == -1:
            end_offset = AXText.get_character_count(obj)

        tokens = ["AXText: Getting attributes for", obj, "chars:", start_offset, "-", end_offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        # VTE (at least in GTK3 terminals) reports attribute run boundaries in UTF-8 byte offsets
        # rather than character offsets. If the text has non-ASCII, convert start/end to byte
        # offsets for the walk and translate the resulting runs back to characters.
        byte_to_char: dict[int, int] | None = None
        total_chars = 0
        is_gtk3_terminal = (
            AXUtilitiesRole.is_terminal(obj)
            and AXUtilitiesApplication.get_application_toolkit_name(obj).lower() == "gtk"
            and AXUtilitiesApplication.get_application_toolkit_version(obj).startswith("3.")
        )
        if is_gtk3_terminal:
            all_text = AXText.get_all_text(obj)
            if any(ord(ch) > 127 for ch in all_text):
                total_chars = len(all_text)
                byte_to_char, char_to_byte = AXUtilitiesText._build_text_maps(all_text)
                if 0 <= start_offset <= total_chars:
                    start_offset = char_to_byte[start_offset]
                if 0 <= end_offset <= total_chars:
                    end_offset = char_to_byte[end_offset]

        rv = []
        offset = start_offset
        while offset < end_offset:
            attrs, start, end = AXText.get_text_attributes_at_offset(
                obj, offset, need_paragraph_attributes=need_paragraph_attributes
            )
            clamped_start = max(start, offset)
            clamped_end = min(end, end_offset)
            if clamped_start < clamped_end:
                rv.append((clamped_start, clamped_end, attrs))
            elif rv and clamped_start == clamped_end:
                # Zero-length run after clamping. The character at this offset is not
                # covered by any run. Extend the previous run to include it.
                prev_start, _prev_end, prev_attrs = rv[-1]
                rv[-1] = (prev_start, min(offset + 1, end_offset), prev_attrs)
            else:
                # TODO - JD: We're sometimes seeing this from WebKit, e.g. in Evo gitlab messages.
                tokens = ["AXText: Start offset", start, "> end offset", end]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            offset = max(end, offset + 1)

        if byte_to_char is not None:
            rv = [
                (
                    byte_to_char.get(s, total_chars),
                    byte_to_char.get(e, total_chars),
                    attrs,
                )
                for s, e, attrs in rv
            ]

        tokens = ["AXText:", len(rv), "attribute ranges found."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return rv

    @staticmethod
    def _rect_is_fully_contained_in(rect1: Atspi.Rect, rect2: Atspi.Rect) -> bool:
        """Returns true if rect1 is fully contained in rect2"""

        return (
            rect2.x <= rect1.x
            and rect2.y <= rect1.y
            and rect2.x + rect2.width >= rect1.x + rect1.width
            and rect2.y + rect2.height >= rect1.y + rect1.height
        )

    @staticmethod
    def _line_comparison(line_rect: Atspi.Rect, clip_rect: Atspi.Rect) -> int:
        """Returns -1 (line above), 1 (line below), or 0 (line inside) clip_rect."""

        # https://gitlab.gnome.org/GNOME/gtk/-/issues/6419
        clip_rect.y = max(0, clip_rect.y)

        if line_rect.y + line_rect.height / 2 < clip_rect.y:
            return -1

        if line_rect.y + line_rect.height / 2 > clip_rect.y + clip_rect.height:
            return 1

        return 0

    @staticmethod
    def get_visible_lines(
        obj: Atspi.Accessible,
        clip_rect: Atspi.Rect,
    ) -> list[tuple[str, int, int, Atspi.Rect | None]]:
        """Returns a list of (string, start, end, rect) for lines of obj inside clip_rect."""

        tokens = ["AXText: Getting visible lines for", obj, "inside", clip_rect]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        line, start, end = AXUtilitiesText.find_first_visible_line(obj, clip_rect)
        debug_string = line.replace("\n", "\\n")
        tokens = [
            "AXText: First visible line in",
            obj,
            "is: '",
            debug_string,
            "' (",
            start,
            "-",
            end,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        result: list[tuple[str, int, int, Atspi.Rect | None]] = [(line, start, end, None)]
        offset = end
        for line, start, end in AXUtilitiesText.iter_line(obj, offset):
            line_rect = AXText.get_range_rect(obj, start, end)
            if AXUtilitiesText._line_comparison(line_rect, clip_rect) > 0:
                break
            result.append((line, start, end, line_rect))

        line, start, end, _ = result[-1]
        debug_string = line.replace("\n", "\\n")
        tokens = [
            "AXText: Last visible line in",
            obj,
            "is: '",
            debug_string,
            "' (",
            start,
            "-",
            end,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def find_first_visible_line(
        obj: Atspi.Accessible,
        clip_rect: Atspi.Rect,
    ) -> tuple[str, int, int]:
        """Returns the first (string, start, end) visible line of obj inside clip_rect."""

        result = "", 0, 0
        low, high = 0, AXText.get_character_count(obj)
        while low < high:
            mid = (low + high) // 2
            line, start, end = AXText.get_line_at_offset(obj, mid)
            if start == 0:
                return line, start, end

            if start < 0:
                tokens = ["AXText: Treating invalid offset as above", clip_rect]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                low = mid + 1
                continue

            result = line, start, end
            prev_result = AXText.get_line_at_offset(obj, start - 1)
            if prev_result[1] <= 0 and prev_result[2] <= 0:
                return result

            text_rect = AXText.get_range_rect(obj, start, end)
            if AXUtilitiesText._line_comparison(text_rect, clip_rect) < 0:
                low = mid + 1
                continue

            if AXUtilitiesText._line_comparison(text_rect, clip_rect) > 0:
                high = mid
                continue

            previous_rect = AXText.get_range_rect(obj, prev_result[1], prev_result[2])
            if AXUtilitiesText._line_comparison(previous_rect, clip_rect) != 0:
                return result

            result = prev_result
            high = mid

        return result

    @staticmethod
    def find_last_visible_line(
        obj: Atspi.Accessible,
        clip_rect: Atspi.Rect,
    ) -> tuple[str, int, int]:
        """Returns the last (string, start, end) visible line of obj inside clip_rect."""

        result = "", 0, 0
        length = AXText.get_character_count(obj)
        low, high = 0, length
        while low < high:
            mid = (low + high) // 2
            line, start, end = AXText.get_line_at_offset(obj, mid)
            if end >= length:
                return line, start, end

            if end <= 0:
                tokens = ["AXText: Treating invalid offset as below", clip_rect]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                high = mid
                continue

            result = line, start, end
            next_result = AXText.get_line_at_offset(obj, end)
            if next_result[1] <= 0 and next_result[2] <= 0:
                return result

            text_rect = AXText.get_range_rect(obj, start, end)
            if AXUtilitiesText._line_comparison(text_rect, clip_rect) < 0:
                low = mid + 1
                continue

            if AXUtilitiesText._line_comparison(text_rect, clip_rect) > 0:
                high = mid
                continue

            next_rect = AXText.get_range_rect(obj, next_result[1], next_result[2])
            if AXUtilitiesText._line_comparison(next_rect, clip_rect) != 0:
                return result

            result = next_result
            low = mid + 1

        return result

    @staticmethod
    def attributes_indicate_spelling_error(attributes: dict[str, str]) -> bool:
        """Returns True if the given text attributes indicate a spelling error."""

        if attributes.get("invalid") == "spelling":
            return True
        if attributes.get("invalid") == "grammar":
            return False
        if attributes.get("text-spelling") == "misspelled":
            return True
        return attributes.get("underline") in ["error", "spelling"]

    @staticmethod
    def attributes_indicate_grammar_error(attributes: dict[str, str]) -> bool:
        """Returns True if the given text attributes indicate a grammar error."""

        if attributes.get("invalid") == "grammar":
            return True
        return attributes.get("underline") == "grammar"

    @staticmethod
    def string_has_spelling_error(obj: Atspi.Accessible, offset: int | None = None) -> bool:
        """Returns True if the text attributes indicate a spelling error."""

        attributes = AXText.get_text_attributes_at_offset(obj, offset)[0]
        return AXUtilitiesText.attributes_indicate_spelling_error(attributes)

    @staticmethod
    def string_has_grammar_error(obj: Atspi.Accessible, offset: int | None = None) -> bool:
        """Returns True if the text attributes indicate a grammar error."""

        attributes = AXText.get_text_attributes_at_offset(obj, offset)[0]
        return AXUtilitiesText.attributes_indicate_grammar_error(attributes)

    @staticmethod
    def is_eoc(character: str) -> bool:
        """Returns True if character is an embedded object character (\\ufffc)."""

        return character == "\ufffc"

    @staticmethod
    def character_at_offset_is_eoc(obj: Atspi.Accessible, offset: int) -> bool:
        """Returns True if character in obj is an embedded object character (\\ufffc)."""

        character, _start, _end = AXText.get_character_at_offset(obj, offset)
        return AXUtilitiesText.is_eoc(character)

    @staticmethod
    def is_whitespace_or_empty(obj: Atspi.Accessible) -> bool:
        """Returns True if obj lacks text, or contains only whitespace."""

        if not AXObject.supports_text(obj):
            return True

        return not AXText.get_all_text(obj).strip()

    @staticmethod
    def has_presentable_text(
        obj: Atspi.Accessible, *, include_punctuation_and_symbols: bool = False
    ) -> bool:
        """Returns True if obj has presentable text, optionally counting punctuation and symbols."""

        if not AXObject.supports_text(obj):
            return False

        text = AXText.get_all_text(obj).strip()
        if not text:
            return AXUtilitiesRole.is_paragraph(obj)

        pattern = r"[^\s\ufffc]" if include_punctuation_and_symbols else r"\w+"
        return bool(re.search(pattern, text))
