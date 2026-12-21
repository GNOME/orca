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

"""Utilities for accessible component positions."""

from __future__ import annotations

import functools

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from . import debug
from .ax_component import AXComponent
from .ax_object import AXObject
from .ax_utilities_role import AXUtilitiesRole


class AXUtilitiesComponent:
    """Utilities for accessible component positions."""

    EMPTY_RECT: Atspi.Rect = Atspi.Rect()

    @staticmethod
    def get_center_point(obj: Atspi.Accessible) -> tuple[float, float]:
        """Returns the center point of obj with respect to its window."""

        rect = AXComponent.get_rect(obj)
        return rect.x + rect.width / 2, rect.y + rect.height / 2

    @staticmethod
    def get_rect_intersection(rect1: Atspi.Rect, rect2: Atspi.Rect) -> Atspi.Rect:
        """Returns a rect representing the intersection of rect1 and rect2."""

        result = Atspi.Rect()

        dest_x = max(rect1.x, rect2.x)
        dest_y = max(rect1.y, rect2.y)
        dest_x2 = min(rect1.x + rect1.width, rect2.x + rect2.width)
        dest_y2 = min(rect1.y + rect1.height, rect2.y + rect2.height)

        if dest_x2 >= dest_x and dest_y2 >= dest_y:
            result.x = dest_x
            result.y = dest_y
            result.width = dest_x2 - dest_x
            result.height = dest_y2 - dest_y

        tokens = ["AXComponent: The intersection of", rect1, "and", rect2, "is:", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def has_no_size(obj: Atspi.Accessible) -> bool:
        """Returns True if obj has a width and height of 0."""

        rect = AXComponent.get_rect(obj)
        return not (rect.width or rect.height)

    @staticmethod
    def get_valid_rect(obj: Atspi.Accessible) -> Atspi.Rect | None:
        """Returns the object's rect, or None if it has no size or is invalid."""

        rect = AXComponent.get_rect(obj)
        if not (rect.width or rect.height):
            return None

        if rect.x == rect.y == rect.width == rect.height == -1:
            return None

        if rect.width < -1 or rect.height < -1:
            tokens = ["WARNING: ", obj, "has a broken rect:", rect]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            AXObject.clear_cache(obj)
            rect = AXComponent.get_rect(obj)
            if rect.width < -1 or rect.height < -1:
                msg = "AXComponent: Clearing cache did not fix the rect"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return None

        return rect

    @staticmethod
    def is_empty_rect(rect: Atspi.Rect) -> bool:
        """Returns True if rect's x, y, width, and height are all 0."""

        return rect.x == 0 and rect.y == 0 and rect.width == 0 and rect.height == 0

    @staticmethod
    def is_same_rect(rect1: Atspi.Rect, rect2: Atspi.Rect) -> bool:
        """Returns True if rect1 and rect2 represent the same bounding box."""

        return (
            rect1.x == rect2.x
            and rect1.y == rect2.y
            and rect1.width == rect2.width
            and rect1.height == rect2.height
        )

    @staticmethod
    def rects_are_on_same_line(
        rect1: Atspi.Rect,
        rect2: Atspi.Rect,
        pixel_delta: int = 5,
        *,
        inline_flow: bool = False,
    ) -> bool:
        """Returns True if rect1 and rect2 are on the same horizontal line."""

        if AXUtilitiesComponent.is_same_rect(rect1, rect2):
            return True

        if rect1.width == 0 and rect1.height == 0:
            return rect2.y <= rect1.y <= rect2.y + rect2.height
        if rect2.width == 0 and rect2.height == 0:
            return rect1.y <= rect2.y <= rect1.y + rect1.height

        highest_bottom = min(rect1.y + rect1.height, rect2.y + rect2.height)
        lowest_top = max(rect1.y, rect2.y)
        if lowest_top >= highest_bottom:
            return False

        # Inline siblings share a baseline, not a midpoint, so allow a height difference.
        if inline_flow:
            shorter_height = min(rect1.height, rect2.height)
            if shorter_height and (highest_bottom - lowest_top) >= shorter_height / 2:
                return True

        rect1_middle = rect1.y + rect1.height / 2
        rect2_middle = rect2.y + rect2.height / 2
        return abs(rect1_middle - rect2_middle) <= pixel_delta

    @staticmethod
    def object_intersects_rect(
        obj: Atspi.Accessible, rect: Atspi.Rect, obj_rect: Atspi.Rect | None = None
    ) -> bool:
        """Returns True if the Atspi.Rect associated with obj intersects rect."""

        if obj_rect is None:
            obj_rect = AXComponent.get_rect(obj)
        intersection = AXUtilitiesComponent.get_rect_intersection(obj_rect, rect)
        return not AXUtilitiesComponent.is_empty_rect(intersection)

    @staticmethod
    def object_is_outside_parent(obj: Atspi.Accessible) -> bool:
        """Returns True if obj's rect does not intersect its parent's rect."""

        parent = AXObject.get_parent(obj)
        if parent is None:
            return False
        return not AXUtilitiesComponent.object_intersects_rect(obj, AXComponent.get_rect(parent))

    @staticmethod
    def object_is_off_screen(obj: Atspi.Accessible, rect: Atspi.Rect | None = None) -> bool:
        """Returns True if the rect associated with obj is off-screen"""

        if rect is None:
            rect = AXComponent.get_rect(obj)
        if abs(rect.x) > 10000 or abs(rect.y) > 10000:
            tokens = ["AXComponent: Treating", obj, "as offscreen due to position"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if rect.width == 0 or rect.height == 0:
            if not AXObject.get_child_count(obj):
                tokens = ["AXComponent: Treating", obj, "as offscreen due to size and no children"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            if AXUtilitiesRole.is_menu(obj):
                tokens = ["AXComponent: Treating", obj, "as offscreen due to size and role"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            tokens = ["AXComponent: Treating sizeless", obj, "as onscreen"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        result = rect.x + rect.width < 0 and rect.y + rect.height < 0
        tokens = ["AXComponent:", obj, "is off-screen:", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def objects_have_same_rect(obj1: Atspi.Accessible, obj2: Atspi.Accessible) -> bool:
        """Returns True if obj1 and obj2 have the same rect."""

        return AXUtilitiesComponent.is_same_rect(
            AXComponent.get_rect(obj1), AXComponent.get_rect(obj2)
        )

    @staticmethod
    def objects_overlap(obj1: Atspi.Accessible, obj2: Atspi.Accessible) -> bool:
        """Returns True if the rects associated with obj1 and obj2 overlap."""

        intersection = AXUtilitiesComponent.get_rect_intersection(
            AXComponent.get_rect(obj1),
            AXComponent.get_rect(obj2),
        )
        return not AXUtilitiesComponent.is_empty_rect(intersection)

    @staticmethod
    def on_same_line(obj1: Atspi.Accessible, obj2: Atspi.Accessible, delta: int = 0) -> bool:
        """Returns True if obj1 and obj2 are on the same line."""

        rect1 = AXComponent.get_rect(obj1)
        rect2 = AXComponent.get_rect(obj2)
        y1_center = rect1.y + rect1.height / 2
        y2_center = rect2.y + rect2.height / 2

        # If the center points differ by more than delta, they are not on the same line.
        if abs(y1_center - y2_center) > delta:
            return False

        # If there's a significant difference in height, they are not on the same line.
        min_height = min(rect1.height, rect2.height)
        max_height = max(rect1.height, rect2.height)
        return not (min_height > 0 and max_height / min_height > 2.0)

    @staticmethod
    def _object_bounds_includes_children(obj: Atspi.Accessible) -> bool:
        """Returns True if obj's rect is expected to include the rects of its children."""

        if AXUtilitiesRole.is_menu(obj) or AXUtilitiesRole.is_page_tab(obj):
            return False

        rect = AXComponent.get_rect(obj)
        return rect.width > 0 and rect.height > 0

    @staticmethod
    def _find_descendant_at_point(obj: Atspi.Accessible, x: int, y: int) -> Atspi.Accessible | None:
        """Checks each child to see if it has a descendant at the specified point."""

        for child in AXObject.iter_children(obj):
            if AXUtilitiesComponent._object_bounds_includes_children(child):
                continue
            for descendant in AXObject.iter_children(child):
                if AXComponent.object_contains_point(descendant, x, y):
                    return descendant
        return None

    @staticmethod
    def _get_descendant_at_point(obj: Atspi.Accessible, x: int, y: int) -> Atspi.Accessible | None:
        """Returns the deepest descendant of obj at the specified point."""

        child = AXComponent.get_object_at_point(obj, x, y)
        if child is None and AXComponent.object_contains_point(obj, x, y):
            descendant = AXUtilitiesComponent._find_descendant_at_point(obj, x, y)
            if descendant is None:
                return obj
            child = descendant

        if child == obj or not AXObject.get_child_count(child):
            return child

        result = AXUtilitiesComponent._get_descendant_at_point(child, x, y)
        if result and not AXObject.is_dead(result):
            return result
        return child

    @staticmethod
    def get_descendant_at_point(obj: Atspi.Accessible, x: int, y: int) -> Atspi.Accessible | None:
        """Returns the deepest descendant of obj at the specified point."""

        result = AXUtilitiesComponent._get_descendant_at_point(obj, x, y)
        tokens = ["AXComponent: Descendant of", obj, "at", x, ",", y, "is", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def sort_objects_by_size(objects: list[Atspi.Accessible]) -> list[Atspi.Accessible]:
        """Returns objects sorted from smallest to largest."""

        def _size_comparison(obj1: Atspi.Accessible, obj2: Atspi.Accessible) -> int:
            rect1 = AXComponent.get_rect(obj1)
            rect2 = AXComponent.get_rect(obj2)
            return (rect1.width * rect1.height) - (rect2.width * rect2.height)

        return sorted(objects, key=functools.cmp_to_key(_size_comparison))

    @staticmethod
    def sort_objects_by_position(objects: list[Atspi.Accessible]) -> list[Atspi.Accessible]:
        """Returns objects sorted from top-left to bottom-right."""

        def _spatial_comparison(obj1: Atspi.Accessible, obj2: Atspi.Accessible) -> int:
            rect1 = AXComponent.get_rect(obj1)
            rect2 = AXComponent.get_rect(obj2)
            rv = rect1.y - rect2.y or rect1.x - rect2.x

            # If the objects claim to have the same coordinates and the same parent,
            # we probably have bogus coordinates from the implementation.
            if not rv and AXObject.get_parent(obj1) == AXObject.get_parent(obj2):
                rv = AXObject.get_index_in_parent(obj1) - AXObject.get_index_in_parent(obj2)

            rv = max(rv, -1)
            rv = min(rv, 1)
            return rv

        return sorted(objects, key=functools.cmp_to_key(_spatial_comparison))
