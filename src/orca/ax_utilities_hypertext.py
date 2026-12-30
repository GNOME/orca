# Orca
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

"""Hypertext and hyperlink utilities."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Protocol
from urllib.parse import urlparse

from . import debug
from .ax_hypertext import AXHypertext
from .ax_object import AXObject
from .ax_text import AXText
from .ax_utilities_object import AXUtilitiesObject
from .ax_utilities_role import AXUtilitiesRole

if TYPE_CHECKING:
    from collections.abc import Callable

    from gi.repository import Atspi

OBJECT_REPLACEMENT_CHARACTER = "\ufffc"
ZERO_WIDTH_NO_BREAK_SPACE = "\ufeff"


@dataclass(frozen=True)
class FirstPositionPolicy:
    """Decisions about where to start reading text with embedded objects."""

    get_initial_child: Callable[[Atspi.Accessible, int], Atspi.Accessible | None]
    get_embedded_child: Callable[[Atspi.Accessible, int], tuple[Atspi.Accessible | None, int]]
    keep_embedded_object_offset: Callable[[Atspi.Accessible], bool]
    advance_past_child: Callable[[Atspi.Accessible], bool]
    at_text_end: Callable[[Atspi.Accessible, int, int], tuple[Atspi.Accessible, int]]


@dataclass(frozen=True)
class CaretPolicy:
    """The per-script decisions the caret-order walker delegates to."""

    can_contain_reading_position: Callable[[Atspi.Accessible], bool]
    treat_as_text_object: Callable[[Atspi.Accessible], bool]
    treat_as_whole: Callable[[Atspi.Accessible, int | None], bool]
    in_document_content: Callable[[Atspi.Accessible], bool]
    is_boundary: Callable[[Atspi.Accessible], bool]
    is_text_block_element: Callable[[Atspi.Accessible], bool]
    first_position: FirstPositionPolicy


class MathTextProvider(Protocol):
    """Something that can provide the text for embedded math objects, e.g. the math presenter."""

    def expand_embedded_math(self, obj: Atspi.Accessible) -> str:
        """Returns the expanded text for an embedded math object."""


class AXUtilitiesHypertext:
    """Hypertext and hyperlink utilities."""

    _math_text_provider: ClassVar[MathTextProvider | None] = None

    @staticmethod
    def set_math_text_provider(provider: MathTextProvider) -> bool:
        """Sets the math text provider. Returns True if the request was accepted."""

        if AXUtilitiesHypertext._math_text_provider not in (None, provider):
            msg = "AXUtilitiesHypertext: Refusing to replace active math text provider."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        AXUtilitiesHypertext._math_text_provider = provider
        msg = "AXUtilitiesHypertext: Math text provider is now set."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def clear_math_text_provider(provider: MathTextProvider) -> bool:
        """Clears the math text provider if provider owns it."""

        if AXUtilitiesHypertext._math_text_provider is not provider:
            msg = "AXUtilitiesHypertext: Refusing to clear math text provider owned by another."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return False

        AXUtilitiesHypertext._math_text_provider = None
        msg = "AXUtilitiesHypertext: Math text provider is now cleared."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def get_math_text_provider() -> MathTextProvider | None:
        """Returns the math text provider, if any."""

        return AXUtilitiesHypertext._math_text_provider

    @staticmethod
    def _is_separate_text_element(obj: Atspi.Accessible) -> bool:
        role = AXObject.get_role(obj)
        return (
            AXUtilitiesRole.is_block_quote(obj, role)
            or AXUtilitiesRole.is_combo_box(obj, role)
            or AXUtilitiesRole.is_heading(obj, role)
            or AXUtilitiesRole.is_list(obj, role)
            or AXUtilitiesRole.is_list_box(obj, role)
            or AXUtilitiesRole.is_list_item(obj, role)
            or AXUtilitiesRole.is_menu_item_of_any_kind(obj, role)
            or AXUtilitiesRole.is_paragraph(obj, role)
            or AXUtilitiesRole.is_section(obj, role)
            or AXUtilitiesRole.is_table(obj, role)
            or AXUtilitiesRole.is_table_cell(obj, role)
            or AXUtilitiesRole.is_table_row(obj, role)
        )

    @staticmethod
    def _join_expanded_parts(parts: list[tuple[str, bool]]) -> str:
        result: list[str] = []
        previous_requires_separator = False
        for string, requires_separator in parts:
            if not string:
                continue
            part = string
            stripped = part.lstrip()
            if (
                result
                and (previous_requires_separator or requires_separator)
                and stripped
                and stripped[0].isalnum()
            ):
                result[-1] = result[-1].rstrip()
                part = stripped
                result.append(" ")
            result.append(part)
            previous_requires_separator = requires_separator
        return "".join(result)

    @staticmethod
    def _expand_eocs_in_subtree(
        root: Atspi.Accessible,
        start: tuple[Atspi.Accessible, int] | None,
        end: tuple[Atspi.Accessible, int] | None,
        *,
        include_start: bool,
        include_end: bool,
        unexpanded_objects: list[Atspi.Accessible] | None = None,
    ) -> str:
        """Expands a subtree, trimming it at optional text boundaries."""

        start_obj = start[0] if start is not None else None
        end_obj = end[0] if end is not None else None
        start_child = (
            AXUtilitiesHypertext._direct_descendant(start_obj, root)
            if start_obj is not None and start_obj != root
            else None
        )
        end_child = (
            AXUtilitiesHypertext._direct_descendant(end_obj, root)
            if end_obj is not None and end_obj != root
            else None
        )

        if not AXObject.supports_text(root):
            child_count = AXObject.get_child_count(root)
            if not child_count:
                if (
                    unexpanded_objects is not None
                    and (start is None or (start[1] == 0 and include_start))
                    and (end is None or end[1] > 0 or include_end)
                ):
                    unexpanded_objects.append(root)
                return ""
            first = AXObject.get_index_in_parent(start_child) if start_child is not None else 0
            last = (
                AXObject.get_index_in_parent(end_child)
                if end_child is not None
                else child_count - 1
            )
            return AXUtilitiesHypertext._join_expanded_parts(
                [
                    (
                        AXUtilitiesHypertext._expand_eocs_in_subtree(
                            child,
                            start if child == start_child else None,
                            end if child == end_child else None,
                            include_start=include_start if child == start_child else True,
                            include_end=include_end if child == end_child else True,
                            unexpanded_objects=unexpanded_objects,
                        ),
                        True,
                    )
                    for index in range(first, last + 1)
                    if (child := AXObject.get_child(root, index, child_count)) is not None
                ]
            )

        count = AXText.get_character_count(root)
        lower = start[1] + int(not include_start) if start is not None and start_obj == root else 0
        upper = end[1] + int(include_end) if end is not None and end_obj == root else count
        if start_child is not None:
            lower = AXHypertext.get_character_offset_in_parent(start_child)
        if end_child is not None:
            upper = AXHypertext.get_character_offset_in_parent(end_child) + 1
        lower = max(0, min(lower, count))
        upper = max(0, min(upper, count))

        # Explicit text offsets can select inside an object we normally treat as a whole.
        if root in (start_obj, end_obj):
            text = AXText.get_substring(root, lower, upper)
            if OBJECT_REPLACEMENT_CHARACTER not in text:
                return text

        boundaries = [child for child in (start_child, end_child) if child is not None]
        if len(boundaries) == 2 and boundaries[0] == boundaries[1]:
            boundaries.pop()
        parts = []
        cursor = lower
        for child in sorted(boundaries, key=AXHypertext.get_character_offset_in_parent):
            offset = AXHypertext.get_character_offset_in_parent(child)
            if not lower <= offset < upper:
                continue
            if cursor < offset:
                parts.append(
                    (
                        AXUtilitiesHypertext.expand_eocs(
                            root,
                            cursor,
                            offset,
                            unexpanded_objects=unexpanded_objects,
                            include_whole_objects=True,
                        ),
                        False,
                    )
                )
            parts.append(
                (
                    AXUtilitiesHypertext._expand_eocs_in_subtree(
                        child,
                        start if child == start_child else None,
                        end if child == end_child else None,
                        include_start=include_start if child == start_child else True,
                        include_end=include_end if child == end_child else True,
                        unexpanded_objects=unexpanded_objects,
                    ),
                    AXUtilitiesHypertext._is_separate_text_element(child),
                )
            )
            cursor = offset + 1
        if cursor < upper:
            parts.append(
                (
                    AXUtilitiesHypertext.expand_eocs(
                        root,
                        cursor,
                        upper,
                        unexpanded_objects=unexpanded_objects,
                        include_whole_objects=True,
                    ),
                    False,
                )
            )
        return AXUtilitiesHypertext._join_expanded_parts(parts)

    @staticmethod
    def expand_eocs_in_range(
        start_obj: Atspi.Accessible,
        start_offset: int,
        end_obj: Atspi.Accessible | None,
        end_offset: int,
        *,
        include_start: bool = True,
        include_end: bool = True,
        unexpanded_objects: list[Atspi.Accessible] | None = None,
    ) -> str:
        """Expands a text range, optionally collecting objects without expanded text."""

        end_obj = end_obj or start_obj
        if end_offset < 0:
            end_offset = AXText.get_character_count(end_obj) - 1
        if end_offset < 0:
            return ""

        comparison = AXUtilitiesHypertext.compare_text_positions(
            start_obj,
            start_offset,
            end_obj,
            end_offset,
        )
        if comparison > 0:
            start_obj, end_obj = end_obj, start_obj
            start_offset, end_offset = end_offset, start_offset
            include_start, include_end = include_end, include_start

        root = AXUtilitiesObject.get_common_ancestor(start_obj, end_obj)
        if root is None:
            tokens = [
                "AXUtilitiesHypertext: No common ancestor for text endpoints",
                start_obj,
                start_offset,
                end_obj,
                end_offset,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return ""

        result = AXUtilitiesHypertext._expand_eocs_in_subtree(
            root,
            (start_obj, start_offset),
            (end_obj, end_offset),
            include_start=include_start,
            include_end=include_end,
            unexpanded_objects=unexpanded_objects,
        )
        tokens = [
            "AXUtilitiesHypertext: Expanded EOCs between",
            start_obj,
            start_offset,
            "and",
            end_obj,
            end_offset,
            "with endpoint inclusion",
            include_start,
            ",",
            include_end,
            ": '",
            result,
            "'",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def expand_eocs(
        obj: Atspi.Accessible,
        start_offset: int = 0,
        end_offset: int = -1,
        *,
        unexpanded_objects: list[Atspi.Accessible] | None = None,
        include_whole_objects: bool = False,
    ) -> str:
        """Replaces embedded object characters in a text range with their text."""

        if AXUtilitiesRole.is_math(obj):
            if not AXObject.get_child_count(obj):
                return ""
            if (provider := AXUtilitiesHypertext._math_text_provider) is None:
                return ""
            return provider.expand_embedded_math(obj)

        if AXUtilitiesRole.is_grid(obj):
            if unexpanded_objects is not None:
                unexpanded_objects.append(obj)
            tokens = ["AXUtilitiesHypertext: Not expanding EOCs in grid", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return ""

        if not AXUtilitiesHypertext.can_expand_embedded_object_as_text(
            obj, include_whole_objects=include_whole_objects
        ):
            if unexpanded_objects is not None:
                unexpanded_objects.append(obj)
            return ""

        text = AXText.get_substring(obj, start_offset, end_offset)
        if OBJECT_REPLACEMENT_CHARACTER not in text:
            return text

        link_index = 0
        if start_offset > 0:
            link_index = AXText.get_substring(obj, 0, start_offset).count(
                OBJECT_REPLACEMENT_CHARACTER
            )

        to_build = [(char, False) for char in text]
        for index, char in enumerate(text):
            if char != OBJECT_REPLACEMENT_CHARACTER:
                continue
            child = AXUtilitiesHypertext.find_child_at_offset(
                obj, index + start_offset, link_index=link_index
            )
            link_index += 1
            result = (
                AXUtilitiesHypertext.expand_eocs(
                    child,
                    unexpanded_objects=unexpanded_objects,
                    include_whole_objects=include_whole_objects,
                )
                if child is not None
                else ""
            )
            to_build[index] = (
                result,
                child is not None and AXUtilitiesHypertext._is_separate_text_element(child),
            )

        result = AXUtilitiesHypertext._join_expanded_parts(to_build)
        tokens = [
            "AXUtilitiesHypertext: Expanded EOCs for",
            obj,
            "range",
            start_offset,
            ":",
            end_offset,
            ": '",
            result,
            "'",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if OBJECT_REPLACEMENT_CHARACTER in result:
            msg = "AXUtilitiesHypertext: Unable to expand EOCs"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return ""
        return result

    @staticmethod
    def can_expand_embedded_object_as_text(
        obj: Atspi.Accessible | None, *, include_whole_objects: bool = False
    ) -> bool:
        """Returns True if an embedded object can contribute text to its parent."""

        if not AXObject.supports_text(obj) or not AXText.get_character_count(obj):
            return False
        if include_whole_objects:
            return True

        role = AXObject.get_role(obj)
        return not (
            AXUtilitiesRole.is_button(obj, role)
            or AXUtilitiesRole.is_embedded(obj, role)
            or AXUtilitiesRole.is_list_box(obj, role)
            or AXUtilitiesRole.is_table(obj, role)
            or AXUtilitiesRole.is_table_row(obj, role)
        )

    @staticmethod
    def _direct_descendant(
        descendant: Atspi.Accessible,
        ancestor: Atspi.Accessible,
    ) -> Atspi.Accessible | None:
        """Returns the child of ancestor which contains descendant."""

        child = descendant
        parent = AXObject.get_parent(child)
        while parent is not None and parent != ancestor:
            child = parent
            parent = AXObject.get_parent(child)
        return child if parent == ancestor else None

    @staticmethod
    def compare_text_positions(
        obj1: Atspi.Accessible,
        offset1: int,
        obj2: Atspi.Accessible,
        offset2: int,
    ) -> int:
        """Returns the relative document order of two accessible text positions."""

        if obj1 == obj2:
            return (offset1 > offset2) - (offset1 < offset2)

        if AXUtilitiesObject.is_ancestor(obj2, obj1):
            child = AXUtilitiesHypertext._direct_descendant(obj2, obj1)
            if child is not None:
                child_offset = AXHypertext.get_character_offset_in_parent(child)
                if child_offset >= 0:
                    if offset1 != child_offset:
                        return (offset1 > child_offset) - (offset1 < child_offset)
                    return 0 if offset2 == 0 else -1

        if AXUtilitiesObject.is_ancestor(obj1, obj2):
            return -AXUtilitiesHypertext.compare_text_positions(obj2, offset2, obj1, offset1)

        return AXUtilitiesObject.path_comparison(
            AXObject.get_path(obj1),
            AXObject.get_path(obj2),
        )

    @staticmethod
    def find_child_at_offset(
        obj: Atspi.Accessible, offset: int, *, link_index: int | None = None
    ) -> Atspi.Accessible | None:
        """Returns the embedded child at offset, using its link index if known."""

        if link_index is None:
            text = AXText.get_all_text(obj)
            if not (0 <= offset < len(text)) or text[offset] != OBJECT_REPLACEMENT_CHARACTER:
                return None
            link_index = text.count(OBJECT_REPLACEMENT_CHARACTER, 0, offset)

        child = AXHypertext.get_child_at_link_index(obj, link_index)
        if child is not None and AXHypertext.get_character_offset_in_parent(child) == offset:
            return child

        tokens = [
            "AXUtilitiesHypertext: object-replacement count",
            link_index,
            "for offset",
            offset,
            "did not yield a child in",
            obj,
            "; got",
            child,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return None

    @staticmethod
    def is_valid_text_position(obj: Atspi.Accessible, offset: int, length: int) -> bool:
        """Returns True if the caret can rest at offset in the text of obj."""

        # Except in entries, an embedded object character means we should descend into the child.
        text = AXText.get_all_text(obj, length)
        if 0 <= offset < len(text) and text[offset] != OBJECT_REPLACEMENT_CHARACTER:
            return True
        return AXUtilitiesRole.is_entry(obj)

    @staticmethod
    def get_inline_link_ranges(
        obj: Atspi.Accessible,
        start_offset: int,
        end_offset: int,
    ) -> list[tuple[int, int]]:
        """Returns the ranges of inline links. Web links are separate objects."""

        if AXUtilitiesRole.is_web_element(obj):
            return []

        ranges = []
        for i in range(AXHypertext.get_link_count(obj)):
            link = AXHypertext.get_link_at_index(obj, i)
            if link is None:
                continue
            if (link_end := AXHypertext.get_link_end_offset(link)) <= start_offset:
                continue
            link_start = AXHypertext.get_link_start_offset(link)
            if 0 <= link_start < min(link_end, end_offset):
                ranges.append((link_start, link_end))

        tokens = [
            "AXUtilitiesHypertext:",
            len(ranges),
            "hyperlinks found in",
            obj,
            "between start:",
            start_offset,
            "and end:",
            end_offset,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return ranges

    @staticmethod
    def get_all_links(obj: Atspi.Accessible) -> list[Atspi.Hyperlink]:
        """Returns a list of all the hyperlinks in obj."""

        links = []
        for i in range(AXHypertext.get_link_count(obj)):
            link = AXHypertext.get_link_at_index(obj, i)
            if link is not None:
                links.append(link)

        tokens = ["AXUtilitiesHypertext:", len(links), "hyperlinks found in", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return links

    @staticmethod
    def get_link_basename(
        obj: Atspi.Accessible,
        index: int = 0,
        *,
        remove_extension: bool = False,
    ) -> str:
        """Strip directory and suffix off of the URL associated with obj."""

        uri = AXHypertext.get_link_uri(obj, index)
        if not uri:
            return ""

        parsed_uri = urlparse(uri)
        basename = os.path.basename(parsed_uri.path)
        if remove_extension:
            basename = os.path.splitext(basename)[0]
            basename = re.sub(r"[-_]", " ", basename)

        tokens = ["AXUtilitiesHypertext: Basename for link", obj, "is '", basename, "'"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return basename

    @staticmethod
    def find_first_reading_position(
        obj: Atspi.Accessible,
        offset: int,
        policy: CaretPolicy,
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the first reading position at or after offset, entering embedded objects."""

        first = policy.first_position
        seen: set[Atspi.Accessible] | None = None
        while True:
            child = first.get_initial_child(obj, offset)
            if child is None:
                position = AXUtilitiesHypertext._first_position_before_descending(
                    obj, offset, policy
                )
                if position is not None:
                    obj, offset = position
                    break

                child, offset = first.get_embedded_child(obj, max(0, offset))
                if child is None:
                    break
                if first.advance_past_child(child):
                    next_obj, next_offset = AXUtilitiesHypertext.find_next_reading_position(
                        obj, offset, policy
                    )
                    if next_obj is not None:
                        obj, offset = next_obj, next_offset
                        break
                if not policy.can_contain_reading_position(child):
                    break
            if seen is None:
                seen = {obj}
            if child in seen:
                msg = "AXUtilitiesHypertext: Cycle while looking for first reading position."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                break
            seen.add(child)
            obj, offset = child, 0

        tokens = ["AXUtilitiesHypertext: First reading position is", obj, offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return obj, offset

    @staticmethod
    def _first_position_before_descending(
        obj: Atspi.Accessible, offset: int, policy: CaretPolicy
    ) -> tuple[Atspi.Accessible, int] | None:
        """Returns a reading position, or None to look for an embedded child."""

        if not policy.treat_as_text_object(obj):
            return (obj, 0) if policy.can_contain_reading_position(obj) else None

        length = AXText.get_character_count(obj)
        if offset >= length:
            return policy.first_position.at_text_end(obj, offset, length)

        offset = max(0, offset)
        if AXUtilitiesHypertext.is_valid_text_position(obj, offset, length):
            return obj, offset
        if policy.first_position.keep_embedded_object_offset(obj):
            return obj, offset
        return None

    @staticmethod
    def find_last_reading_position(
        root: Atspi.Accessible, policy: CaretPolicy
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the last reading position within root."""

        offset = AXText.get_character_count(root) - 1 if policy.treat_as_text_object(root) else 0
        obj = root
        while True:
            next_obj, next_offset = AXUtilitiesHypertext.find_next_reading_position(
                obj, offset, policy
            )
            if next_obj is None:
                break
            if next_obj != obj:
                if AXUtilitiesObject.find_ancestor_inclusive(next_obj, lambda x: x == root) is None:
                    break
            obj, offset = next_obj, next_offset

        return obj, offset

    @staticmethod
    def find_next_reading_position(
        obj: Atspi.Accessible | None,
        offset: int,
        policy: CaretPolicy,
        *,
        skip_space: bool = False,
        include_current: bool = False,
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the next reading position in document order from obj at offset."""

        if include_current and obj is not None and offset >= 0 and policy.treat_as_text_object(obj):
            text = AXText.get_all_text(obj)
            if offset < len(text) and not (skip_space and text[offset].isspace()):
                offset -= 1

        rv = AXUtilitiesHypertext._find_adjacent_position(obj, offset, policy, previous=False)
        if skip_space:
            rv = AXUtilitiesHypertext._skip_whitespace(rv, policy, previous=False)
        tokens = ["AXUtilitiesHypertext: Next reading position for", obj, offset, ":", rv[0], rv[1]]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return rv

    @staticmethod
    def find_previous_reading_position(
        obj: Atspi.Accessible | None,
        offset: int,
        policy: CaretPolicy,
        *,
        skip_space: bool = False,
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the previous reading position in document order from obj at offset."""

        rv = AXUtilitiesHypertext._find_adjacent_position(obj, offset, policy, previous=True)
        if skip_space:
            rv = AXUtilitiesHypertext._skip_whitespace(rv, policy, previous=True)
        tokens = [
            "AXUtilitiesHypertext: Previous reading position for",
            obj,
            offset,
            ":",
            rv[0],
            rv[1],
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return rv

    @staticmethod
    def _skip_whitespace(
        position: tuple[Atspi.Accessible | None, int], policy: CaretPolicy, *, previous: bool
    ) -> tuple[Atspi.Accessible | None, int]:
        """Skips whitespace in document order without skipping embedded controls."""

        seen = {position}
        while position[0] is not None and policy.treat_as_text_object(position[0]):
            obj, offset = position
            if not AXText.get_character_at_offset(obj, offset)[0].isspace():
                break
            position = AXUtilitiesHypertext._find_adjacent_position(
                obj, offset, policy, previous=previous
            )
            if position in seen:
                msg = "AXUtilitiesHypertext: Cycle detected while skipping whitespace."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                break
            seen.add(position)
        return position

    @staticmethod
    def find_reading_position(
        obj: Atspi.Accessible,
        policy: CaretPolicy,
        is_document: Callable[[Atspi.Accessible], bool],
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the reading position found by following the caret through embedded objects."""

        tokens = ["AXUtilitiesHypertext: Searching for reading position in", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        container = obj
        caret_obj, caret_offset = None, -1
        while obj:
            offset = AXText.get_caret_offset(obj)
            if offset < 0:
                break
            caret_obj, caret_offset = obj, offset
            if AXUtilitiesRole.is_math(obj):
                break
            child = AXUtilitiesHypertext.find_child_at_offset(obj, offset)
            if not child:
                break
            obj = child

        if caret_obj:
            return AXUtilitiesHypertext.find_next_reading_position(
                caret_obj, max(-1, caret_offset - 1), policy
            )

        if is_document(container):
            return container, 0

        return None, -1

    @staticmethod
    def _find_adjacent_position(
        obj: Atspi.Accessible | None, offset: int, policy: CaretPolicy, *, previous: bool
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the next or previous reading position in document order from obj at offset."""

        if not obj or not policy.in_document_content(obj):
            return None, -1

        within = AXUtilitiesHypertext._position_within_object(
            obj, offset, policy, previous=previous
        )
        if within is not None:
            return within

        if policy.is_boundary(obj):
            return None, -1

        return AXUtilitiesHypertext._position_in_ancestors(obj, policy, previous=previous)

    @staticmethod
    def _position_within_object(
        obj: Atspi.Accessible, offset: int, policy: CaretPolicy, *, previous: bool
    ) -> tuple[Atspi.Accessible | None, int] | None:
        """Returns a reading position contained in obj, or None to walk up the tree instead."""

        if not policy.can_contain_reading_position(obj):
            return None

        all_text = AXText.get_all_text(obj) if policy.treat_as_text_object(obj) else ""
        if all_text:
            for i in AXUtilitiesHypertext._scan_indices(offset, len(all_text), previous=previous):
                stop = AXUtilitiesHypertext._position_at_offset(
                    obj, i, all_text, policy, previous=previous
                )
                if stop is not None:
                    return stop
            return None

        if (count := AXObject.get_child_count(obj)) and not policy.treat_as_whole(obj, offset):
            return AXUtilitiesHypertext._find_adjacent_position(
                AXObject.get_child(obj, count - 1 if previous else 0, count),
                -1,
                policy,
                previous=previous,
            )
        if offset < 0 and not policy.is_text_block_element(obj):
            return obj, 0
        return None

    @staticmethod
    def _scan_indices(offset: int, length: int, *, previous: bool) -> range:
        """Returns the offsets to scan within a text object of the given length."""

        if previous:
            if offset == -1 or offset > length:
                offset = length
            return range(offset - 1, -1, -1)
        return range(offset + 1, length)

    @staticmethod
    def _position_at_offset(
        obj: Atspi.Accessible, offset: int, text: str, policy: CaretPolicy, *, previous: bool
    ) -> tuple[Atspi.Accessible | None, int] | None:
        """Returns the caret stop at the given offset within obj, or None to keep scanning."""

        char = text[offset]
        if char == ZERO_WIDTH_NO_BREAK_SPACE:
            return None
        if char != OBJECT_REPLACEMENT_CHARACTER:
            return obj, offset

        link_index = text.count(OBJECT_REPLACEMENT_CHARACTER, 0, offset)
        child = AXUtilitiesHypertext.find_child_at_offset(obj, offset, link_index=link_index)
        if child is None or not policy.can_contain_reading_position(child):
            return None
        if policy.treat_as_whole(child, -1):
            return child, 0
        return AXUtilitiesHypertext._find_adjacent_position(child, -1, policy, previous=previous)

    @staticmethod
    def _position_in_ancestors(
        obj: Atspi.Accessible, policy: CaretPolicy, *, previous: bool
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the next or previous reading position found by walking up from obj."""

        while obj and (parent := AXObject.get_parent(obj)):
            if not AXObject.is_valid(parent):
                debug.print_message(
                    debug.LEVEL_INFO, "AXUtilitiesHypertext: Parent is not valid.", timestamp=True
                )
                break

            if policy.treat_as_text_object(parent):
                start = AXHypertext.get_link_start_offset(obj)
                end = AXHypertext.get_link_end_offset(obj)
                if start + 1 == end and 0 <= start < end <= AXText.get_character_count(parent):
                    return AXUtilitiesHypertext._find_adjacent_position(
                        parent, start, policy, previous=previous
                    )

            sibling = (
                AXObject.get_previous_sibling(obj) if previous else AXObject.get_next_sibling(obj)
            )
            if sibling:
                return AXUtilitiesHypertext._find_adjacent_position(
                    sibling, -1, policy, previous=previous
                )
            obj = parent

        return None, -1
