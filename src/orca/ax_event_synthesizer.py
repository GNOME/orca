# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2018-2026 Igalia, S.L.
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

"""Provides support for synthesizing accessible input events."""

from __future__ import annotations

import time
from typing import NamedTuple

import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Atspi

from . import ax_device_manager, debug
from .ax_component import AXComponent
from .ax_object import AXObject
from .ax_text import AXText
from .ax_utilities import AXUtilities
from .ax_utilities_action import AXUtilitiesAction
from .ax_utilities_collection import AXUtilitiesCollection
from .ax_utilities_component import AXUtilitiesComponent
from .ax_utilities_debugging import AXUtilitiesDebugging
from .ax_utilities_role import AXUtilitiesRole
from .enums import CaretSetReason


class _Snapshot(NamedTuple):
    """Identifying info captured before a scroll so obj can be recovered if destroyed."""

    name: str
    text: str
    child_name: str
    role: Atspi.Role
    parent_name: str
    parent_text: str
    parent_role: Atspi.Role

    @classmethod
    def from_object(cls, obj: Atspi.Accessible) -> _Snapshot:
        """Returns a snapshot describing obj and its parent."""

        parent = AXObject.get_parent(obj)
        name = AXObject.get_name(obj)
        text = AXText.get_all_text(obj)
        child_name = ""
        if not name and text == "\ufffc":
            child_name = AXObject.get_name(AXObject.get_child(obj, 0))
        return cls(
            name=name,
            text=text,
            child_name=child_name,
            role=AXObject.get_role(obj),
            parent_name=AXObject.get_name(parent),
            parent_text=AXText.get_all_text(parent),
            parent_role=AXObject.get_role(parent),
        )


class AXEventSynthesizer:
    """Provides support for synthesizing accessible input events."""

    @staticmethod
    def _highest_ancestor(obj: Atspi.Accessible) -> bool:
        """Returns True if the parent of obj is the application or None."""

        parent = AXObject.get_parent(obj)
        return parent is None or AXUtilitiesRole.is_application(parent)

    @staticmethod
    def _is_scrolled_off_screen(
        obj: Atspi.Accessible,
        offset: int | None = None,
        ancestor: Atspi.Accessible | None = None,
    ) -> bool:
        """Returns true if obj, or the caret offset therein, is scrolled off-screen."""

        tokens = ["AXEventSynthesizer: Checking if", obj, "is scrolled offscreen"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        ancestor = ancestor or AXUtilities.find_ancestor(obj, AXEventSynthesizer._highest_ancestor)
        if ancestor is None:
            tokens = ["AXEventSynthesizer: Could not get ancestor of", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        rect = AXComponent.get_rect(obj)
        ancestor_rect = AXComponent.get_rect(ancestor)
        intersection = AXUtilitiesComponent.get_rect_intersection(ancestor_rect, rect)
        if AXUtilitiesComponent.is_empty_rect(intersection):
            tokens = ["AXEventSynthesizer:", obj, "is outside of", ancestor, ancestor_rect]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if offset is None:
            tokens = ["AXEventSynthesizer:", obj, "is not scrolled offscreen"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        extents = AXText.get_character_rect(obj, offset)
        if AXUtilitiesComponent.is_empty_rect(extents):
            tokens = ["AXEventSynthesizer: Could not get character rect of", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        intersection = AXUtilitiesComponent.get_rect_intersection(extents, rect)
        if AXUtilitiesComponent.is_empty_rect(intersection):
            tokens = ["AXEventSynthesizer:", obj, "'s caret", extents, "not in obj", rect]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        return False

    @staticmethod
    def _generate_mouse_event(
        obj: Atspi.Accessible,
        relative_x: int,
        relative_y: int,
        event: str,
    ) -> bool:
        tokens = [
            "AXEventSynthesizer: Attempting to generate mouse event on",
            obj,
            "at relative coordinates",
            relative_x,
            ",",
            relative_y,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        return ax_device_manager.get_manager().generate_mouse_event(
            obj,
            relative_x,
            relative_y,
            event,
        )

    @staticmethod
    def _mouse_event_on_character(obj: Atspi.Accessible, offset: int | None, event: str) -> bool:
        """Performs the specified mouse event on the current character in obj."""

        if offset is None:
            offset = max(AXText.get_caret_offset(obj), 0)

        if AXEventSynthesizer._is_scrolled_off_screen(obj, offset):
            AXEventSynthesizer.scroll_into_view(obj, offset)
            if AXEventSynthesizer._is_scrolled_off_screen(obj, offset):
                tokens = ["AXEventSynthesizer:", obj, "is still offscreen. Setting caret."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                AXUtilities.set_caret_offset_with_reason(
                    obj, offset, CaretSetReason.SCROLL_INTO_VIEW
                )

        extents = AXText.get_character_rect(obj, offset)
        if AXUtilitiesComponent.is_empty_rect(extents):
            return False

        rect = AXComponent.get_rect(obj)
        intersection = AXUtilitiesComponent.get_rect_intersection(extents, rect)
        if AXUtilitiesComponent.is_empty_rect(intersection):
            tokens = ["AXEventSynthesizer:", obj, "'s caret", extents, "not in obj", rect]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        relative_x = (extents.x - rect.x) + extents.width / 2
        relative_y = (extents.y - rect.y) + extents.height / 2
        return AXEventSynthesizer._generate_mouse_event(obj, relative_x, relative_y, event)

    @staticmethod
    def _mouse_event_on_object(obj: Atspi.Accessible, event: str) -> bool:
        """Performs the specified mouse event on obj."""

        if AXEventSynthesizer._is_scrolled_off_screen(obj):
            AXEventSynthesizer.scroll_into_view(obj)
            if AXEventSynthesizer._is_scrolled_off_screen(obj):
                tokens = ["AXEventSynthesizer:", obj, "is still offscreen. Grabbing focus."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                AXObject.grab_focus(obj)

        rect = AXComponent.get_rect(obj)
        relative_x = rect.width / 2
        relative_y = rect.height / 2
        return AXEventSynthesizer._generate_mouse_event(obj, relative_x, relative_y, event)

    @staticmethod
    def route_to_character(obj: Atspi.Accessible, offset: int | None = None) -> bool:
        """Routes the pointer to the current character in obj."""

        tokens = ["AXEventSynthesizer: Attempting to route to offset", offset, "in", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return AXEventSynthesizer._mouse_event_on_character(obj, offset, "abs")

    @staticmethod
    def route_to_object(obj: Atspi.Accessible) -> bool:
        """Moves the mouse pointer to the center of obj."""

        tokens = ["AXEventSynthesizer: Attempting to route to", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return AXEventSynthesizer._mouse_event_on_object(obj, "abs")

    @staticmethod
    def click_character(obj: Atspi.Accessible, offset: int | None = None, button: int = 1) -> bool:
        """Single click on the current character in obj using the specified button."""

        tokens = ["AXEventSynthesizer: Attempting to click at offset", offset, "in", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return AXEventSynthesizer._mouse_event_on_character(obj, offset, f"b{button}c")

    @staticmethod
    def click_object(obj: Atspi.Accessible, button: int = 1) -> bool:
        """Single click on obj using the specified button."""

        return AXEventSynthesizer._mouse_event_on_object(obj, f"b{button}c")

    @staticmethod
    def _scroll_to_location(
        obj: Atspi.Accessible,
        location: Atspi.ScrollType,
        *,
        start_offset: int | None = None,
        end_offset: int | None = None,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll to the specified location; returns the scrolled accessible."""

        snapshot = _Snapshot.from_object(obj) if root is not None else None

        before = AXComponent.get_position(obj)
        AXText.scroll_substring_to_location(
            obj, location, start_offset=start_offset, end_offset=end_offset
        )
        after = AXComponent.get_position(obj)
        tokens = ["AXEventSynthesizer: Text scroll, before:", before, "after:", after]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if before == after:
            AXComponent.scroll_object_to_location(obj, location)
            if debug.debugLevel <= debug.LEVEL_INFO:
                after = AXComponent.get_position(obj)
                tokens = ["AXEventSynthesizer: Object scroll, before:", before, "after:", after]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if root is None or snapshot is None:
            return obj
        return AXEventSynthesizer._object_after_scroll(obj, root, snapshot)

    @staticmethod
    def _scroll_to_point(  # pylint: disable=too-many-arguments, too-many-positional-arguments
        obj: Atspi.Accessible,
        x_coord: int,
        y_coord: int,
        *,
        start_offset: int | None = None,
        end_offset: int | None = None,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the specified point; returns the scrolled accessible."""

        snapshot = _Snapshot.from_object(obj) if root is not None else None

        before = AXComponent.get_position(obj)
        AXText.scroll_substring_to_point(
            obj, x_coord, y_coord, start_offset=start_offset, end_offset=end_offset
        )
        after = AXComponent.get_position(obj)
        tokens = ["AXEventSynthesizer: Text scroll, before:", before, "after:", after]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if before == after:
            AXComponent.scroll_object_to_point(obj, x_coord, y_coord)
            if debug.debugLevel <= debug.LEVEL_INFO:
                after = AXComponent.get_position(obj)
                tokens = ["AXEventSynthesizer: Object scroll, before:", before, "after:", after]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if root is None or snapshot is None:
            return obj
        return AXEventSynthesizer._object_after_scroll(obj, root, snapshot)

    @staticmethod
    def scroll_into_view(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj into view; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.ANYWHERE,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_center(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the center of its window; returns the scrolled accessible."""

        ancestor = AXUtilities.find_ancestor(obj, AXEventSynthesizer._highest_ancestor)
        if ancestor is None:
            tokens = ["AXEventSynthesizer: Could not get ancestor of", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return obj

        x_coord, y_coord = AXUtilitiesComponent.get_center_point(ancestor)
        return AXEventSynthesizer._scroll_to_point(
            obj,
            int(x_coord),
            int(y_coord),
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_top_edge(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the top edge; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.TOP_EDGE,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_top_left(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the top left; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.TOP_LEFT,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_left_edge(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the left edge; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.LEFT_EDGE,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_bottom_edge(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the bottom edge; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.BOTTOM_EDGE,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_bottom_right(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the bottom right; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.BOTTOM_RIGHT,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def scroll_to_right_edge(
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        root: Atspi.Accessible | None = None,
    ) -> Atspi.Accessible | None:
        """Attempts to scroll obj to the right edge; returns the scrolled accessible."""

        return AXEventSynthesizer._scroll_to_location(
            obj,
            Atspi.ScrollType.RIGHT_EDGE,
            start_offset=start_offset,
            end_offset=end_offset,
            root=root,
        )

    @staticmethod
    def _object_after_scroll(
        obj: Atspi.Accessible,
        root: Atspi.Accessible,
        snapshot: _Snapshot,
    ) -> Atspi.Accessible | None:
        """Returns obj or, if obj was destroyed by the scroll, a matching descendant of root."""

        def is_match(x: Atspi.Accessible) -> bool:
            if AXObject.is_dead(x):
                return False
            if AXObject.get_role(x) != snapshot.role:
                return False
            if AXObject.get_name(x) != snapshot.name:
                return False
            parent = AXObject.get_parent(x)
            if AXObject.get_role(parent) != snapshot.parent_role:
                return False
            if AXObject.get_name(parent) != snapshot.parent_name:
                return False
            if AXText.get_all_text(x) != snapshot.text:
                return False
            if snapshot.child_name and x != obj:
                if AXObject.get_name(AXObject.get_child(x, 0)) != snapshot.child_name:
                    return False
            return AXText.get_all_text(parent) == snapshot.parent_text

        candidates: list[Atspi.Accessible] | None = None
        match = None
        AXObject.clear_cache(
            obj, recursive=False, reason="To check if the scroll target still exists."
        )
        for _attempt in range(3):
            time.sleep(0.05)
            if is_match(obj):
                return obj
            if candidates is None and AXObject.supports_collection(root):
                candidates = AXUtilitiesCollection.find_all_with_role(root, [snapshot.role])
                tokens = [
                    "AXEventSynthesizer:",
                    len(candidates),
                    "role-matched candidates for replacement search.",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            if candidates is not None:
                match = next((c for c in candidates if is_match(c)), None)
            else:
                match = AXUtilities.find_descendant(root, is_match)
            if match is not None:
                break

        tokens = [
            "AXEventSynthesizer: object was destroyed during scroll; ",
            "matching descendant for",
            snapshot,
            "in",
            root,
            ":",
            match,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if match is not None:
            return match
        return obj if not AXObject.is_dead(obj) else None

    @staticmethod
    def try_all_clickable_actions(obj: Atspi.Accessible) -> bool:
        """Attempts to perform a click-like action if one is available."""

        actions = ["click", "press", "jump", "open", "activate", "click-ancestor"]
        for action in actions:
            if AXUtilitiesAction.do_named_action(obj, action):
                tokens = ["AXEventSynthesizer: '", action, "' on", obj, "performed successfully"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

        if debug.debugLevel > debug.LEVEL_INFO:
            return False

        tokens = [
            "AXEventSynthesizer: Actions on",
            obj,
            ":",
            AXUtilitiesDebugging.actions_as_string(obj),
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return False

    @staticmethod
    def try_all_right_click_actions(obj: Atspi.Accessible) -> bool:
        """Attempts to perform a right-click-like action if one is available."""

        actions = ["show-context-menu", "menu"]
        for action in actions:
            if AXUtilitiesAction.do_named_action(obj, action):
                tokens = ["AXEventSynthesizer: '", action, "' on", obj, "performed successfully"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

        if debug.debugLevel > debug.LEVEL_INFO:
            return False

        tokens = [
            "AXEventSynthesizer: Actions on",
            obj,
            ":",
            AXUtilitiesDebugging.actions_as_string(obj),
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return False


_synthesizer = AXEventSynthesizer()


def get_synthesizer() -> AXEventSynthesizer:
    """Returns the Event Synthesizer."""

    return _synthesizer
