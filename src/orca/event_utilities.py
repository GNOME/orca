# Orca
#
# Copyright 2024 Igalia, S.L.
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

# pylint: disable=too-many-lines
# pylint: disable=too-many-return-statements
# pylint: disable=too-many-branches
# pylint: disable=too-many-statements

"""Utilities for accessible events."""

from __future__ import annotations

import enum
import re
import time
import weakref
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, ClassVar, NamedTuple

from . import (
    ax_cache_manager,
    debug,
    focus_manager,
    input_event_manager,
    text_selection_manager,
    typing_echo_presenter,
)
from .ax_object import AXObject
from .ax_selection import AXSelection
from .ax_text import AXText
from .ax_utilities import AXUtilities
from .ax_utilities_component import AXUtilitiesComponent
from .ax_utilities_object import AXUtilitiesObject
from .ax_utilities_relation import AXUtilitiesRelation
from .ax_utilities_role import AXUtilitiesRole
from .ax_utilities_selection import AXUtilitiesSelection
from .ax_utilities_state import AXUtilitiesState
from .ax_utilities_text import AXUtilitiesText
from .ax_value import AXValue
from .enums import ActivePresentationMode, CaretSetReason, TextEventReason, TextUnit

if TYPE_CHECKING:
    from collections.abc import Hashable

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from .input_event import InputEvent


class TerminalDeletionRecord(NamedTuple):
    """The text a terminal deleted during line navigation, and when."""

    obj_key: Hashable
    timestamp: float
    text: str


class TerminalRepaintRecord(NamedTuple):
    """The line presented when a terminal repainted during line navigation."""

    obj_key: Hashable
    input_event: InputEvent | None
    line: str


class CheckedState(enum.Enum):
    """The tri-state checked value of a check box."""

    UNCHECKED = enum.auto()
    CHECKED = enum.auto()
    MIXED = enum.auto()


class _EventUtilitiesCache:
    """Provides event-specific access to manager-backed cached values."""

    LAST_KNOWN_DESCRIPTION = "EventUtilities.last-known-description"
    LAST_KNOWN_NAME = "EventUtilities.last-known-name"
    LAST_KNOWN_CHECKED = "EventUtilities.last-known-checked"
    LAST_KNOWN_CHECKED_STATE = "EventUtilities.last-known-checked-state"
    LAST_KNOWN_EXPANDED = "EventUtilities.last-known-expanded"
    LAST_KNOWN_INDETERMINATE = "EventUtilities.last-known-indeterminate"
    LAST_KNOWN_PRESSED = "EventUtilities.last-known-pressed"
    LAST_KNOWN_SELECTED = "EventUtilities.last-known-selected"
    LAST_KNOWN_VALUE = "EventUtilities.last-known-value"
    LAST_KNOWN_VALUE_TEXT = "EventUtilities.last-known-value-text"
    IGNORE_NAME_CHANGES_FOR = "EventUtilities.ignore-name-changes-for"
    TEXT_EVENT_REASON = "EventUtilities.text-event-reason"

    _NAMESPACES = (
        LAST_KNOWN_DESCRIPTION,
        LAST_KNOWN_NAME,
        LAST_KNOWN_CHECKED,
        LAST_KNOWN_CHECKED_STATE,
        LAST_KNOWN_EXPANDED,
        LAST_KNOWN_INDETERMINATE,
        LAST_KNOWN_PRESSED,
        LAST_KNOWN_SELECTED,
        LAST_KNOWN_VALUE,
        LAST_KNOWN_VALUE_TEXT,
        IGNORE_NAME_CHANGES_FOR,
        TEXT_EVENT_REASON,
    )

    def __init__(self) -> None:
        self._manager = ax_cache_manager.get_manager()
        for namespace in self._NAMESPACES:
            self._manager.register_cache(
                self,
                namespace,
                lifetime=ax_cache_manager.Lifetime.PROCESS,
            )
        self._caches = {
            namespace: self._manager.get_cache(self, namespace) for namespace in self._NAMESPACES
        }

    def get_description(self, obj: Atspi.Accessible) -> str | None:
        """Returns the cached description for obj."""

        cache = self._caches.get(self.LAST_KNOWN_DESCRIPTION)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_description(self, obj: Atspi.Accessible, description: str) -> None:
        """Stores the description for obj."""

        cache = self._caches.get(self.LAST_KNOWN_DESCRIPTION)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), description)

    def get_name(self, obj: Atspi.Accessible) -> str | None:
        """Returns the cached name for obj."""

        cache = self._caches.get(self.LAST_KNOWN_NAME)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_name(self, obj: Atspi.Accessible, name: str) -> None:
        """Stores the name for obj."""

        cache = self._caches.get(self.LAST_KNOWN_NAME)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), name)

    def get_state(self, namespace: str, obj: Atspi.Accessible) -> bool | None:
        """Returns the cached state for obj."""

        cache = self._caches.get(namespace)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_state(self, namespace: str, obj: Atspi.Accessible, *, state: bool) -> None:
        """Stores the state for obj."""

        cache = self._caches.get(namespace)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), state)

    def get_checked_state(self, obj: Atspi.Accessible) -> CheckedState | None:
        """Returns the cached tri-state checked value for obj."""

        cache = self._caches.get(self.LAST_KNOWN_CHECKED_STATE)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_checked_state(self, obj: Atspi.Accessible, state: CheckedState) -> None:
        """Stores the tri-state checked value for obj."""

        cache = self._caches.get(self.LAST_KNOWN_CHECKED_STATE)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), state)

    def get_value(self, obj: Atspi.Accessible) -> float | None:
        """Returns the cached value for obj."""

        cache = self._caches.get(self.LAST_KNOWN_VALUE)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_value(self, obj: Atspi.Accessible, value: float) -> None:
        """Stores the value for obj."""

        cache = self._caches.get(self.LAST_KNOWN_VALUE)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), value)

    def get_value_text(self, obj: Atspi.Accessible) -> str | None:
        """Returns the cached value text for obj."""

        cache = self._caches.get(self.LAST_KNOWN_VALUE_TEXT)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_value_text(self, obj: Atspi.Accessible, value_text: str) -> None:
        """Stores the value text for obj."""

        cache = self._caches.get(self.LAST_KNOWN_VALUE_TEXT)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), value_text)

    def get_text_event_reason(self, event: Atspi.Event) -> TextEventReason | None:
        """Returns the cached reason for event."""

        cache = self._caches.get(self.TEXT_EVENT_REASON)
        if cache is None:
            return None

        return cache.get(event, None)

    def set_text_event_reason(self, event: Atspi.Event, reason: TextEventReason) -> None:
        """Stores the reason for event."""

        cache = self._caches.get(self.TEXT_EVENT_REASON)
        if cache is not None:
            cache.put(event, reason)

    def is_ignoring_name_changes_for(self, obj: Atspi.Accessible) -> bool:
        """Returns True if name changes should be ignored for obj."""

        cache = self._caches.get(self.IGNORE_NAME_CHANGES_FOR)
        if cache is None:
            return False

        return cache.get(ax_cache_manager.get_object_key(obj), False)

    def ignore_name_changes_for(self, obj: Atspi.Accessible) -> None:
        """Stores that name changes should be ignored for obj."""

        cache = self._caches.get(self.IGNORE_NAME_CHANGES_FOR)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), True)


class EventUtilities:
    """Utilities for accessible events."""

    # How recent a caret set must be for its resulting event to be attributed to it.
    CARET_SET_EVENT_WINDOW_SECONDS = 1.0
    TERMINAL_REPAINT_EVENT_WINDOW_SECONDS = 1.0

    _TEXT_EVENT_REASONS: ClassVar[dict[CaretSetReason, TextEventReason]] = {
        CaretSetReason.BRAILLE_PANNING: TextEventReason.BRAILLE_PANNING,
        CaretSetReason.TEXT_SELECTION_BY_CHARACTER: TextEventReason.SELECTION_BY_CHARACTER,
        CaretSetReason.TEXT_SELECTION_BY_LINE: TextEventReason.SELECTION_BY_LINE,
        CaretSetReason.TEXT_SELECTION_BY_WORD: TextEventReason.SELECTION_BY_WORD,
        CaretSetReason.TEXT_SELECTION_TO_FILE_BOUNDARY: (
            TextEventReason.SELECTION_TO_FILE_BOUNDARY
        ),
        CaretSetReason.TEXT_SELECTION_TO_LINE_BOUNDARY: (
            TextEventReason.SELECTION_TO_LINE_BOUNDARY
        ),
    }

    _CACHE = _EventUtilitiesCache()
    _LAST_FOCUS_NAME: str | None = None
    _LAST_FOCUS_ERROR: str | None = None
    _LAST_TERMINAL_LINE_NAVIGATION_DELETION: TerminalDeletionRecord | None = None
    _LAST_TERMINAL_LINE_NAVIGATION_REPAINT_LINE: TerminalRepaintRecord | None = None

    _LAST_SPIN_BUTTON_DELETE: tuple[Hashable, weakref.ReferenceType[InputEvent]] | None = None

    @staticmethod
    def save_spin_button_value_change(event: Atspi.Event) -> None:
        """Remembers when Delete caused us to present a spin button's value."""

        manager = input_event_manager.get_manager()
        if manager.last_event_was_delete() and (key := manager.get_last_input_event()):
            EventUtilities._LAST_SPIN_BUTTON_DELETE = (
                ax_cache_manager.get_object_key(event.source),
                weakref.ref(key),
            )

    @staticmethod
    def presented_spin_button_value(event: Atspi.Event) -> bool:
        """Returns True if we already presented the value for this deletion."""

        if EventUtilities._LAST_SPIN_BUTTON_DELETE is None:
            return False

        source, key_ref = EventUtilities._LAST_SPIN_BUTTON_DELETE
        EventUtilities._LAST_SPIN_BUTTON_DELETE = None
        key = key_ref()
        if key is None or source != ax_cache_manager.get_object_key(event.source):
            return False

        return input_event_manager.get_manager().last_event_equals_or_is_release_for_event(key)

    @staticmethod
    def _save_terminal_line_navigation_deletion(event: Atspi.Event) -> None:
        EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_DELETION = TerminalDeletionRecord(
            ax_cache_manager.get_object_key(event.source),
            time.monotonic(),
            event.any_data,
        )
        EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_REPAINT_LINE = None

    @staticmethod
    def save_terminal_line_navigation_repaint_line(event: Atspi.Event) -> None:
        """Saves the line just presented for event so that a repeat of it can be recognized."""

        unit, line = AXUtilitiesText.get_last_text_unit_spoken()
        if unit != TextUnit.LINE or line is None:
            EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_REPAINT_LINE = None
            return

        EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_REPAINT_LINE = TerminalRepaintRecord(
            ax_cache_manager.get_object_key(event.source),
            input_event_manager.get_manager().get_last_input_event(),
            line,
        )

    @staticmethod
    def _get_terminal_line_navigation_repaint_line(obj: Atspi.Accessible) -> str | None:
        """Returns the line this keypress's repaint of obj presented, if there was one."""

        prior = EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_REPAINT_LINE
        if prior is None:
            return None

        if prior.obj_key != ax_cache_manager.get_object_key(obj):
            return None

        mgr = input_event_manager.get_manager()
        if not mgr.last_event_equals_or_is_release_for_event(prior.input_event):
            return None

        return prior.line

    @staticmethod
    def _repeats_terminal_line_navigation_repaint_line(event: Atspi.Event) -> bool:
        line = EventUtilities._get_terminal_line_navigation_repaint_line(event.source)
        if line is None or not line.strip():
            return False

        return event.any_data.strip() == line.strip()

    @staticmethod
    def _insertion_is_within_caret_line(event: Atspi.Event) -> bool:
        """Returns True if the inserted text falls entirely within the line the caret is on."""

        _line, start, end = AXText.get_line_at_offset(event.source)
        return start <= event.detail1 and event.detail1 + event.detail2 <= end

    @staticmethod
    def _terminal_caret_line_is_redundant(
        obj: Atspi.Accessible, line: str, start: int, end: int
    ) -> bool:
        """Returns True if a repaint presented the line or the cursor stayed on it."""

        if EventUtilities._get_terminal_line_navigation_repaint_line(obj) == line:
            return True

        last_obj, last_offset = focus_manager.get_manager().get_last_cursor_position()
        if obj != last_obj:
            return True
        if not line or last_offset < start:
            return False
        # If the status line shrank, the old offset can be past the end of the terminal.
        return last_offset < end or end == AXText.get_character_count(obj)

    @staticmethod
    def _is_terminal_scrolling_repaint(event: Atspi.Event) -> bool:
        prior = EventUtilities._LAST_TERMINAL_LINE_NAVIGATION_DELETION
        if prior is None:
            return False

        if prior.obj_key != ax_cache_manager.get_object_key(event.source):
            return False

        elapsed = time.monotonic() - prior.timestamp
        if elapsed > EventUtilities.TERMINAL_REPAINT_EVENT_WINDOW_SECONDS:
            return False

        deleted_lines = prior.text.split("\n")
        inserted_lines = event.any_data.split("\n")
        if min(len(deleted_lines), len(inserted_lines)) < 4:
            return False

        # Scrolling repaint text can have clipped edge lines. Compare the deleted
        # lines without their edges with the inserted lines shifted one row in either
        # direction. In tiny terminals, an expiring TUI status line can be another
        # edge row, leaving only the inner two shifted rows to compare.
        return (
            deleted_lines[1:-1] == inserted_lines[2:]
            or deleted_lines[2:] == inserted_lines[1:-1]
            or (
                min(len(deleted_lines), len(inserted_lines)) >= 5
                and (
                    deleted_lines[1:-2] == inserted_lines[2:-1]
                    or deleted_lines[2:-1] == inserted_lines[1:-2]
                )
            )
        )

    @staticmethod
    def _strings_are_redundant(str1: str | None, str2: str | None, threshold: float = 0.85) -> bool:
        """Returns True if str2 is redundant to str1 based on the similarity threshold."""

        if not (str1 and str2):
            return False

        similarity = round(SequenceMatcher(None, str1.lower(), str2.lower()).ratio(), 2)
        tokens = [
            "EVENT UTILITIES: Similarity between '",
            str1,
            "', '",
            str2,
            "':",
            similarity,
            "(threshold:",
            threshold,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return similarity >= threshold

    @staticmethod
    def save_object_info_for_events(obj: Atspi.Accessible) -> None:
        """Saves properties, states, etc. of obj for later use in event processing."""

        if obj is None:
            return

        state_set = AXObject.get_state_set(obj)
        EventUtilities._CACHE.set_description(obj, AXObject.get_description(obj))
        name = AXObject.get_name(obj)
        EventUtilities._LAST_FOCUS_NAME = name
        EventUtilities._CACHE.set_name(obj, name)
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_CHECKED,
            obj,
            state=AXUtilitiesState.is_checked(obj, state_set),
        )
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_EXPANDED,
            obj,
            state=AXUtilitiesState.is_expanded(obj, state_set),
        )
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_INDETERMINATE,
            obj,
            state=AXUtilitiesState.is_indeterminate(obj, state_set),
        )
        invalid = AXUtilitiesState.is_invalid_entry(obj, state_set)
        EventUtilities._LAST_FOCUS_ERROR = EventUtilities._get_error_text(obj) if invalid else None
        if AXUtilitiesRole.is_check_box(obj):
            EventUtilities._CACHE.set_checked_state(obj, EventUtilities._get_checked_state(obj))
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_PRESSED,
            obj,
            state=AXUtilitiesState.is_pressed(obj, state_set),
        )
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_SELECTED,
            obj,
            state=AXUtilitiesState.is_selected(obj, state_set),
        )

        window = focus_manager.get_manager().get_active_window()
        EventUtilities._CACHE.set_name(window, AXObject.get_name(window))
        EventUtilities._CACHE.set_description(window, AXObject.get_description(window))

    @staticmethod
    def get_text_event_reason(event: Atspi.Event) -> TextEventReason:
        """Returns the TextEventReason for the given event."""

        reason = EventUtilities._CACHE.get_text_event_reason(event)
        if reason is not None:
            tokens = ["EVENT UTILITIES: Cached reason for", event, ":", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return reason

        reason = TextEventReason.UNKNOWN
        event_type = event.type
        if event_type.startswith("object:text-changed:insert"):
            reason = EventUtilities._get_text_insertion_event_reason(event)
        elif event_type.startswith("object:text-caret-moved"):
            reason = EventUtilities._get_caret_moved_event_reason(event)
        elif event_type.startswith("object:text-changed:delete"):
            reason = EventUtilities._get_text_deletion_event_reason(event)
        elif event_type.startswith("object:text-selection-changed"):
            reason = EventUtilities._get_text_selection_changed_event_reason(event)
        else:
            raise ValueError(f"Unexpected event type: {event_type}")

        EventUtilities._CACHE.set_text_event_reason(event, reason)
        tokens = ["EVENT UTILITIES: Reason for", event, ":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return reason

    @staticmethod
    def _is_terminal_being_flat_reviewed(obj: Atspi.Accessible) -> bool:
        """Returns True if obj is a terminal currently being flat-reviewed."""

        if not AXUtilitiesRole.is_terminal(obj):
            return False
        mode, acc = focus_manager.get_manager().get_active_mode_and_object_of_interest()
        return mode == ActivePresentationMode.FLAT_REVIEW and obj == acc

    @staticmethod
    def _is_terminal_escape_sequence(string: str) -> bool:
        """Returns True if string is an escape sequence the terminal displayed as literal text."""

        return bool(re.fullmatch(r"\s*ESC\[[\d;]*[A-Za-z~]?\s*|\^\[O[A-D]\s*", string))

    @staticmethod
    def _is_spin_button_descendant(obj: Atspi.Accessible) -> bool:
        """Returns True if obj is a spin button or descends from one."""

        if AXUtilitiesRole.is_spin_button(obj):
            return True
        return (
            AXUtilitiesObject.find_ancestor_by_role(obj, AXUtilitiesRole.is_spin_button) is not None
        )

    @staticmethod
    def _is_autocomplete_suggestion_change(obj: Atspi.Accessible) -> bool:
        """Returns True if obj changed because the user arrowed to one of its suggestions."""

        if not input_event_manager.get_manager().last_event_was_up_or_down():
            return False

        state_set = AXObject.get_state_set(obj)
        if not (
            AXUtilitiesState.supports_autocompletion(obj, state_set)
            and AXUtilitiesState.is_single_line(obj, state_set)
            and AXUtilitiesState.is_editable(obj, state_set)
        ):
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if not AXUtilitiesState.is_selectable(focus):
            return False

        return AXUtilitiesRole.is_menu_item_of_any_kind(focus) or AXUtilitiesRole.is_list_item(
            focus
        )

    @staticmethod
    def _get_obj_type_reason_or_none(event: Atspi.Event) -> TextEventReason | None:
        """Returns the reason if obj-type or event-type dictates one, else None to continue."""

        obj = event.source
        if AXUtilitiesRole.is_live_region(obj):
            return TextEventReason.LIVE_REGION_UPDATE
        if AXObject.get_role(obj) in AXUtilitiesRole.TEXT_UI_ROLES:
            return TextEventReason.UI_UPDATE
        if event.type.endswith("system"):
            return TextEventReason.SYSTEM_UPDATE
        if input_event_manager.get_manager().last_event_was_page_switch():
            return TextEventReason.PAGE_SWITCH
        return None

    @staticmethod
    def _is_children_change(event: Atspi.Event) -> bool:
        """Returns True if the event's text is nothing but embedded object characters."""

        return bool(event.any_data) and not event.any_data.replace("\ufffc", "")

    @staticmethod
    def _get_non_editable_reason() -> TextEventReason:
        """Returns the reason for an insert/delete in a non-editable, non-terminal object."""

        if input_event_manager.get_manager().last_event_was_command():
            return TextEventReason.UNSPECIFIED_COMMAND
        return TextEventReason.UNKNOWN

    @staticmethod
    def _get_selection_navigation_reason() -> TextEventReason:
        """Returns the selection-granularity reason based on the last input event."""

        mgr = input_event_manager.get_manager()
        if mgr.last_event_was_line_navigation():
            reason = TextEventReason.SELECTION_BY_LINE
        elif mgr.last_event_was_word_navigation():
            reason = TextEventReason.SELECTION_BY_WORD
        elif mgr.last_event_was_character_navigation():
            reason = TextEventReason.SELECTION_BY_CHARACTER
        elif mgr.last_event_was_page_navigation():
            reason = TextEventReason.SELECTION_BY_PAGE
        elif mgr.last_event_was_line_boundary_navigation():
            reason = TextEventReason.SELECTION_TO_LINE_BOUNDARY
        elif mgr.last_event_was_file_boundary_navigation():
            reason = TextEventReason.SELECTION_TO_FILE_BOUNDARY
        else:
            reason = TextEventReason.UNSPECIFIED_SELECTION
        return reason

    @staticmethod
    def _get_text_event_reason_for_caret_set_reason(
        reason: CaretSetReason,
    ) -> TextEventReason | None:
        """Returns the text-event reason corresponding to why Orca set the caret."""

        return EventUtilities._TEXT_EVENT_REASONS.get(reason)

    @staticmethod
    def _get_caret_navigation_reason() -> TextEventReason:
        """Returns the caret-navigation-granularity reason based on the last input event."""

        mgr = input_event_manager.get_manager()
        if mgr.last_event_was_line_navigation():
            reason = TextEventReason.NAVIGATION_BY_LINE
        elif mgr.last_event_was_word_navigation():
            reason = TextEventReason.NAVIGATION_BY_WORD
        elif mgr.last_event_was_character_navigation():
            reason = TextEventReason.NAVIGATION_BY_CHARACTER
        elif mgr.last_event_was_page_navigation():
            reason = TextEventReason.NAVIGATION_BY_PAGE
        elif mgr.last_event_was_line_boundary_navigation():
            reason = TextEventReason.NAVIGATION_TO_LINE_BOUNDARY
        elif mgr.last_event_was_file_boundary_navigation():
            reason = TextEventReason.NAVIGATION_TO_FILE_BOUNDARY
        else:
            reason = TextEventReason.UNSPECIFIED_NAVIGATION
        return reason

    @staticmethod
    def _get_editing_reason() -> TextEventReason:
        """Returns the editing-operation reason based on the last input event."""

        mgr = input_event_manager.get_manager()
        if mgr.last_event_was_backspace():
            reason = TextEventReason.BACKSPACE
        elif mgr.last_event_was_delete():
            reason = TextEventReason.DELETE
        elif mgr.last_event_was_cut():
            reason = TextEventReason.CUT
        elif mgr.last_event_was_paste():
            reason = TextEventReason.PASTE
        elif mgr.last_event_was_undo():
            reason = TextEventReason.UNDO
        elif mgr.last_event_was_redo():
            reason = TextEventReason.REDO
        else:
            reason = TextEventReason.UNKNOWN
        return reason

    @staticmethod
    def _get_caret_moved_event_reason(event: Atspi.Event) -> TextEventReason:
        """Returns the TextEventReason for the given event."""

        mgr = input_event_manager.get_manager()
        obj = event.source
        last_caret_set = AXUtilitiesText.get_last_caret_set()
        # Some toolkits report the resulting event's offset as -1 rather than what we set.
        if (
            last_caret_set is not None
            and obj == last_caret_set.obj
            and event.detail1 in (last_caret_set.offset, -1)
            and time.monotonic() - last_caret_set.time
            < EventUtilities.CARET_SET_EVENT_WINDOW_SECONDS
        ):
            reason = EventUtilities._get_text_event_reason_for_caret_set_reason(
                last_caret_set.reason
            )
            if reason is not None:
                return reason

        mode, focus = focus_manager.get_manager().get_active_mode_and_object_of_interest()
        if mode == ActivePresentationMode.SAY_ALL:
            return TextEventReason.SAY_ALL
        if focus != obj and AXUtilitiesRole.is_text_input_search(focus):
            if mgr.last_event_was_backspace() or mgr.last_event_was_delete():
                return TextEventReason.SEARCH_UNPRESENTABLE
            return TextEventReason.SEARCH_PRESENTABLE
        is_terminal = AXUtilitiesRole.is_terminal(obj)
        if is_terminal:
            line, start, end = AXText.get_line_at_offset(obj)
            if EventUtilities._is_terminal_escape_sequence(line):
                return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
        if (
            mgr.last_event_was_up_or_down() or mgr.last_event_was_page_up_or_page_down()
        ) and EventUtilities._is_spin_button_descendant(obj):
            return TextEventReason.SPIN_BUTTON_VALUE_CHANGE
        if EventUtilities._is_autocomplete_suggestion_change(obj):
            return TextEventReason.AUTOCOMPLETE_SUGGESTION_CHANGE
        if mgr.last_event_was_caret_selection():
            return EventUtilities._get_selection_navigation_reason()
        if mgr.last_event_was_caret_navigation():
            result = EventUtilities._get_caret_navigation_reason()
            # For performance purposes, the input event manager does very little sanity checking
            # when determining whether an input event was line navigation. A terminal presents new
            # content via the insertion event, so a caret move that is a side effect of its redraw
            # should not be treated as navigation: paging (Less and Vim park the cursor on the
            # status line, whose transient content would otherwise be read), or auto-inserted text
            # at the prompt that looks like line navigation (e.g. pressing Up at the prompt).
            if is_terminal and (
                result == TextEventReason.NAVIGATION_BY_PAGE
                or (
                    result == TextEventReason.NAVIGATION_BY_LINE
                    and EventUtilities._terminal_caret_line_is_redundant(obj, line, start, end)
                )
            ):
                result = TextEventReason.AUTO_INSERTION_UNPRESENTABLE
            return result
        if mgr.last_event_was_select_all():
            return TextEventReason.SELECT_ALL
        if mgr.last_event_was_primary_click_or_release():
            return TextEventReason.MOUSE_PRIMARY_BUTTON
        if AXUtilitiesState.is_editable(obj) or is_terminal:
            reason = EventUtilities._get_editing_reason()
            if reason != TextEventReason.UNKNOWN:
                return reason
            if mgr.last_event_was_page_switch():
                return TextEventReason.PAGE_SWITCH
            if mgr.last_event_was_command() or mgr.last_event_was_escape():
                if focus != obj and AXUtilitiesState.is_focused(obj):
                    return TextEventReason.FOCUS_CHANGE
                return TextEventReason.UNSPECIFIED_COMMAND
            if mgr.last_event_was_printable_key(unmodified=True):
                return TextEventReason.TYPING
            if EventUtilities._is_terminal_being_flat_reviewed(obj):
                return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
            return TextEventReason.UNKNOWN
        if mgr.last_event_was_tab_navigation() and AXUtilitiesState.is_focused(obj):
            return TextEventReason.FOCUS_CHANGE
        if AXUtilitiesObject.find_ancestor(obj, AXUtilitiesRole.children_are_presentational):
            return TextEventReason.UI_UPDATE
        return TextEventReason.UNKNOWN

    @staticmethod
    def _get_text_deletion_event_reason(event: Atspi.Event) -> TextEventReason:
        """Returns the TextEventReason for the given event."""

        mgr = input_event_manager.get_manager()
        reason = EventUtilities._get_obj_type_reason_or_none(event)
        if reason is not None:
            return reason

        if EventUtilities._is_children_change(event):
            return TextEventReason.CHILDREN_CHANGE

        obj = event.source
        if not (AXUtilitiesState.is_editable(obj) or AXUtilitiesRole.is_terminal(obj)):
            return EventUtilities._get_non_editable_reason()

        if EventUtilities._is_autocomplete_suggestion_change(obj):
            return TextEventReason.AUTOCOMPLETE_SUGGESTION_CHANGE

        reason = EventUtilities._get_editing_reason()
        if reason == TextEventReason.BACKSPACE:
            selected_text, _start, _end = AXUtilitiesText.get_cached_selected_text(obj)
            if event.any_data != selected_text and len(event.any_data.splitlines()) > 1:
                msg = (
                    "ERROR: Cannot speak what BackSpace deleted: any_data should contain "
                    "only the deleted text."
                )
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return TextEventReason.AUTO_DELETION_UNPRESENTABLE
        if reason != TextEventReason.UNKNOWN:
            return reason
        # Neither caret navigation nor Ctrl+Tab deletes lines. An editor which exposes only
        # part of its document is replacing what it exposes.
        if not AXUtilitiesRole.is_terminal(obj) and "\n" in event.any_data:
            if mgr.last_event_was_caret_navigation():
                return TextEventReason.AUTO_DELETION_UNPRESENTABLE
            if mgr.last_event_was_ctrl_tab():
                return TextEventReason.AUTO_DELETION_UNPRESENTABLE
            if mgr.last_event_was_not_in_current_object(within=1.0):
                return TextEventReason.AUTO_DELETION_UNPRESENTABLE
        if mgr.last_event_was_command():
            return TextEventReason.UNSPECIFIED_COMMAND
        if mgr.last_event_was_printable_key(unmodified=True):
            return TextEventReason.TYPING
        if mgr.last_event_was_up_or_down() or mgr.last_event_was_page_up_or_page_down():
            if EventUtilities._is_spin_button_descendant(obj):
                return TextEventReason.SPIN_BUTTON_VALUE_CHANGE
            if (
                AXUtilitiesRole.is_terminal(obj)
                and mgr.last_event_was_up_or_down()
                and mgr.last_event_was_line_navigation()
                and len(event.any_data.split("\n")) >= 4
            ):
                EventUtilities._save_terminal_line_navigation_deletion(event)
            return TextEventReason.AUTO_DELETION_UNPRESENTABLE

        selected_text, _start, _end = AXUtilitiesText.get_cached_selected_text(obj)
        if selected_text and event.any_data.strip() == selected_text.strip():
            return TextEventReason.SELECTED_TEXT_DELETION
        if EventUtilities._is_terminal_being_flat_reviewed(obj):
            return TextEventReason.AUTO_DELETION_UNPRESENTABLE
        return TextEventReason.UNKNOWN

    @staticmethod
    def _insertion_matches_selection(event: Atspi.Event) -> bool:
        """Returns True if the inserted text is currently selected."""

        selected_text, _start, _end = AXUtilitiesText.get_selected_text(event.source)
        return bool(selected_text and event.any_data == selected_text)

    @staticmethod
    def _get_text_insertion_event_reason(event: Atspi.Event) -> TextEventReason:
        """Returns the TextEventReason for the given event."""

        mgr = input_event_manager.get_manager()
        reason = EventUtilities._get_obj_type_reason_or_none(event)
        if reason is not None:
            return reason

        if EventUtilities._is_children_change(event):
            return TextEventReason.CHILDREN_CHANGE

        obj = event.source
        source_role = AXObject.get_role(obj)
        is_terminal = AXUtilitiesRole.is_terminal(obj, source_role)
        source_states = AXObject.get_state_set(obj)
        if not (AXUtilitiesState.is_editable(obj, source_states) or is_terminal):
            return EventUtilities._get_non_editable_reason()

        if is_terminal and EventUtilities._is_terminal_escape_sequence(event.any_data):
            return TextEventReason.AUTO_INSERTION_UNPRESENTABLE

        if EventUtilities._is_autocomplete_suggestion_change(obj):
            return TextEventReason.AUTOCOMPLETE_SUGGESTION_CHANGE

        reason = EventUtilities._get_editing_reason()
        if reason in (TextEventReason.UNDO, TextEventReason.REDO):
            if EventUtilities._insertion_matches_selection(event):
                return TextEventReason.SELECTED_TEXT_RESTORATION
        if reason != TextEventReason.UNKNOWN:
            return reason

        # Caret navigation does not insert text. An editor which exposes only part of its
        # document is replacing what it exposes. We present the new location in response to
        # the caret-moved event. Single-line objects are excluded because arrowing through
        # an autocompletion list does insert text which should be presented. Spin buttons
        # are excluded because Home, End, and Page Up/Down change their value.
        if (
            not is_terminal
            and not AXUtilitiesState.is_single_line(obj, source_states)
            and (
                mgr.last_event_was_caret_navigation()
                or mgr.last_event_was_not_in_current_object(within=1.0)
            )
            and not EventUtilities._is_spin_button_descendant(obj)
        ):
            return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
        if not is_terminal and "\n" in event.any_data and mgr.last_event_was_ctrl_tab():
            return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
        if mgr.last_event_was_command():
            return TextEventReason.UNSPECIFIED_COMMAND
        was_space = mgr.last_event_was_space()
        if was_space and not AXUtilitiesRole.is_password_text(obj, source_role):
            if event.any_data == "\n":
                return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
            return TextEventReason.TYPING
        was_tab = mgr.last_event_was_tab()
        if was_tab or mgr.last_event_was_return():
            if not event.any_data.strip():
                return TextEventReason.TYPING
            if was_tab:
                return TextEventReason.AUTO_INSERTION_PRESENTABLE
            if AXUtilitiesState.is_single_line(obj, source_states):
                return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
            # Text which Return inserts, be it a newline or an accepted completion, leaves the
            # caret at the end of that text. A terminal is excluded: there Return runs a command
            # rather than accepting a completion, so this caret check does not apply.
            if not is_terminal and AXText.get_caret_offset(obj) != event.detail1 + event.detail2:
                return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
            return TextEventReason.AUTO_INSERTION_PRESENTABLE
        if mgr.last_event_was_printable_key(unmodified=True) or was_space:
            if EventUtilities._insertion_matches_selection(event):
                return TextEventReason.AUTO_INSERTION_PRESENTABLE
            presenter = typing_echo_presenter.get_presenter()
            if AXUtilitiesRole.is_password_text(obj, source_role):
                echo = presenter.get_key_echo_enabled()
            else:
                echo = presenter.get_character_echo_enabled()
            return TextEventReason.TYPING_ECHOABLE if echo else TextEventReason.TYPING
        if mgr.last_event_was_middle_click() or mgr.last_event_was_middle_release():
            return TextEventReason.MOUSE_MIDDLE_BUTTON
        if mgr.last_event_was_up_or_down() or mgr.last_event_was_page_up_or_page_down():
            if EventUtilities._is_spin_button_descendant(obj):
                return TextEventReason.SPIN_BUTTON_VALUE_CHANGE
            if (
                is_terminal
                and mgr.last_event_was_up_or_down()
                and mgr.last_event_was_line_navigation()
            ):
                if EventUtilities._is_terminal_scrolling_repaint(event):
                    return TextEventReason.TERMINAL_SCROLLING_REPAINT
                # VTE can draw the row scrolled into view as a separate insertion after the
                # repaint. If the repaint handling already presented exactly that line, saying
                # it again is noise.
                if EventUtilities._repeats_terminal_line_navigation_repaint_line(event):
                    return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
                # Only an insertion confined to the caret's line is content, such as a recalled
                # shell command. Anything wider drags in the ruler and status line, and scrolling
                # can leave the caret's offset unchanged, so present the caret's line instead.
                if not EventUtilities._insertion_is_within_caret_line(event):
                    if "\n" not in event.any_data:
                        return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
                    return TextEventReason.TERMINAL_LINE_NAVIGATION_REPAINT
            return TextEventReason.AUTO_INSERTION_PRESENTABLE
        if EventUtilities._insertion_matches_selection(event):
            return TextEventReason.SELECTED_TEXT_INSERTION
        if EventUtilities._is_terminal_being_flat_reviewed(obj):
            return TextEventReason.AUTO_INSERTION_UNPRESENTABLE
        if (
            event.detail1 == 0
            and not AXUtilitiesState.is_multi_line(obj, source_states)
            and AXUtilitiesState.is_showing_and_visible(obj, source_states)
        ):
            focus = focus_manager.get_manager().get_locus_of_focus()
            if (
                obj == focus
                and AXUtilitiesRole.is_combo_box(obj, source_role)
                and AXText.get_character_count(obj) == event.detail2
            ):
                return TextEventReason.AUTO_INSERTION_PRESENTABLE
            parent = AXObject.get_parent(obj)
            if (
                focus in (obj, parent)
                and AXUtilitiesRole.is_combo_box(parent)
                and AXText.get_character_count(obj) == event.detail2
            ):
                # Selecting a combo box item can replace its entry without an editing command.
                selected = AXSelection.get_selected_child(parent, 0)
                if selected is None:
                    selected = AXSelection.get_selected_child(AXObject.get_child(parent, 0), 0)
                if selected is not None and AXObject.get_name(selected) == event.any_data:
                    return TextEventReason.AUTO_INSERTION_PRESENTABLE
        return TextEventReason.UNKNOWN

    @staticmethod
    def _get_text_selection_changed_event_reason(event: Atspi.Event) -> TextEventReason:
        """Returns the TextEventReason for the given event."""

        mgr = input_event_manager.get_manager()
        selection_manager = text_selection_manager.get_manager()
        obj = event.source
        focus = focus_manager.get_manager().get_locus_of_focus()

        selection_command = selection_manager.get_current_selection_command(obj)
        if selection_command is not None and not selection_command.should_notify_user():
            return TextEventReason.SELECTION_UNPRESENTABLE
        if selection_command is not None:
            last_caret_set = AXUtilitiesText.get_last_caret_set()
            if last_caret_set is not None:
                reason = EventUtilities._get_text_event_reason_for_caret_set_reason(
                    last_caret_set.reason
                )
                if reason is not None:
                    return reason
        if focus != obj and AXUtilitiesRole.is_text_input_search(focus):
            if mgr.last_event_was_backspace() or mgr.last_event_was_delete():
                return TextEventReason.SEARCH_UNPRESENTABLE
            return TextEventReason.SEARCH_PRESENTABLE
        if mgr.last_event_was_caret_selection():
            return EventUtilities._get_selection_navigation_reason()
        if selection_command is not None:
            return TextEventReason.UNSPECIFIED_SELECTION
        if mgr.last_event_was_caret_navigation():
            return EventUtilities._get_caret_navigation_reason()
        if mgr.last_event_was_select_all():
            return TextEventReason.SELECT_ALL
        if mgr.last_event_was_primary_click_or_release():
            return TextEventReason.MOUSE_PRIMARY_BUTTON
        if not (AXUtilitiesState.is_editable(obj) or AXUtilitiesRole.is_terminal(obj)):
            return TextEventReason.UNKNOWN

        reason = EventUtilities._get_editing_reason()
        if reason != TextEventReason.UNKNOWN:
            return reason
        if mgr.last_event_was_page_switch():
            return TextEventReason.PAGE_SWITCH
        if mgr.last_event_was_command():
            return TextEventReason.UNSPECIFIED_COMMAND
        if mgr.last_event_was_printable_key(unmodified=True):
            cached_text, old_start, old_end = AXUtilitiesText.get_cached_selected_text(obj)
            if not cached_text:
                _current, new_start, new_end = AXUtilitiesText.get_selected_text(obj)
                if new_start < new_end:
                    return TextEventReason.AUTO_SELECTION
            else:
                _current, new_start, new_end = AXUtilitiesText.get_selected_text(obj)
                if new_start == old_start + 1 and new_end == old_end:
                    return TextEventReason.AUTO_UNSELECTION
            return TextEventReason.TYPING
        if mgr.last_event_was_up_or_down() or mgr.last_event_was_page_up_or_page_down():
            if EventUtilities._is_spin_button_descendant(obj):
                return TextEventReason.SPIN_BUTTON_VALUE_CHANGE
        return TextEventReason.UNKNOWN

    @staticmethod
    def is_presentable_active_descendant_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as an active-descendant change."""

        if not EventUtilities.has_focused_source_or_child(event):
            return False
        return not EventUtilities.is_from_other_tree(event)

    @staticmethod
    def has_focused_source_or_child(event: Atspi.Event) -> bool:
        """Returns True if the source or its reported active descendant has focus."""

        if not event.any_data:
            msg = "EVENT UTILITIES: No any_data."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not (
            AXUtilitiesState.is_focused(event.source) or AXUtilitiesState.is_focused(event.any_data)
        ):
            msg = "EVENT UTILITIES: Neither source nor child have focused state."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        return True

    @staticmethod
    def is_from_other_tree(event: Atspi.Event) -> bool:
        """Returns True if the focused cell is in a different tree."""

        focus = focus_manager.get_manager().get_locus_of_focus()
        if not AXUtilitiesRole.is_table_cell(focus):
            return False

        table = AXUtilitiesObject.find_ancestor_by_role(
            focus, AXUtilitiesRole.is_tree_or_tree_table
        )
        if table is None or table == event.source:
            return False

        msg = "EVENT UTILITIES: Event is from a different tree or tree table."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_checked_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a checked-state change."""

        if not EventUtilities._checked_state_changed(event):
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if event.source != focus:
            if not AXUtilitiesObject.is_ancestor(event.source, focus):
                msg = "EVENT UTILITIES: The source is not the locus of focus or its descendant."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            if not (
                AXUtilitiesRole.is_list_item(focus)
                or AXUtilitiesRole.is_tree_item(focus)
                or AXUtilities.is_gtk3_toggle_cell(event.source)
            ):
                msg = "EVENT UTILITIES: The source descends from non-interactive-item focus."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        role = AXObject.get_role(event.source)
        if AXUtilitiesRole.is_toggle_button(event.source, role) and AXUtilitiesState.is_expandable(
            event.source
        ):
            msg = "EVENT UTILITIES: Checked change from an expandable toggle button."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        mgr = input_event_manager.get_manager()

        # Radio buttons normally change their state when you arrow to them, so we handle the
        # announcement of their state changes in the focus handling code.
        if AXUtilitiesRole.is_radio_button(event.source, role) and not mgr.last_event_was_space():
            msg = "EVENT UTILITIES: Only presentable for this role if toggled by user."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def _get_checked_state(obj: Atspi.Accessible) -> CheckedState:
        """Returns obj's current tri-state checked value."""

        if AXUtilitiesState.is_indeterminate(obj):
            return CheckedState.MIXED
        if AXUtilitiesState.is_checked(obj):
            return CheckedState.CHECKED
        return CheckedState.UNCHECKED

    @staticmethod
    def _checked_state_changed(event: Atspi.Event) -> bool:
        """Returns True if the source's checked state differs from the last known state."""

        matches_msg = "EVENT UTILITIES: The new state matches the old state."
        if AXUtilitiesRole.is_check_box(event.source):
            old_value = EventUtilities._CACHE.get_checked_state(event.source)
            AXObject.clear_cache(
                event.source, recursive=False, reason="Deriving the tri-state checked value."
            )
            new_value = EventUtilities._get_checked_state(event.source)
            EventUtilities._CACHE.set_checked_state(event.source, new_value)
            if old_value == new_value:
                debug.print_message(debug.LEVEL_INFO, matches_msg, timestamp=True)
                return False
            return True

        old_state = EventUtilities._CACHE.get_state(
            EventUtilities._CACHE.LAST_KNOWN_CHECKED,
            event.source,
        )
        new_state = AXUtilitiesState.is_checked(event.source)
        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_CHECKED,
            event.source,
            state=new_state,
        )
        if old_state == new_state:
            debug.print_message(debug.LEVEL_INFO, matches_msg, timestamp=True)
            return False

        return True

    @staticmethod
    def _is_changed_description_to_present(event: Atspi.Event) -> bool:
        """Returns True if the description data warrants further presentability checks."""

        if not isinstance(event.any_data, str):
            msg = "EVENT UTILITIES: The any_data is not a string."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        old_description = EventUtilities._CACHE.get_description(event.source)
        new_description = event.any_data
        if old_description == new_description:
            msg = "EVENT UTILITIES: The new description matches the old description."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if EventUtilities._strings_are_redundant(old_description, new_description):
            tokens = [
                "EVENT UTILITIES: The new description ('",
                new_description,
                "') is too similar to the old description ('",
                old_description,
                "').",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        EventUtilities._CACHE.set_description(event.source, new_description)
        if not new_description:
            msg = "EVENT UTILITIES: The description is empty."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        return True

    @staticmethod
    def is_presentable_description_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a description change."""

        if not EventUtilities._is_changed_description_to_present(event):
            return False

        if not AXUtilitiesState.is_showing(event.source):
            msg = "EVENT UTILITIES: The event source is not showing."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        manager = focus_manager.get_manager()
        focus = manager.get_locus_of_focus()
        if event.source != focus and not AXUtilitiesObject.is_ancestor(focus, event.source):
            msg = "EVENT UTILITIES: The event is not from the locus of focus or ancestor."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        window = manager.get_active_window()
        if event.source != window and event.any_data == AXObject.get_name(window):
            msg = "EVENT UTILITIES: The new description matches the active window's name."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_expanded_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as an expanded-state change."""

        old_state = EventUtilities._CACHE.get_state(
            EventUtilities._CACHE.LAST_KNOWN_EXPANDED,
            event.source,
        )
        states = AXObject.get_state_set(event.source)
        new_state = AXUtilitiesState.is_expanded(event.source, states)
        if old_state == new_state:
            msg = "EVENT UTILITIES: The new state matches the old state."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_EXPANDED,
            event.source,
            state=new_state,
        )
        focus = focus_manager.get_manager().get_locus_of_focus()
        if event.source == focus:
            msg = "EVENT UTILITIES: Event is presentable, from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        if not event.detail1 and not AXUtilitiesObject.is_ancestor(focus, event.source):
            msg = "EVENT UTILITIES: Event is not from the locus of focus or ancestor."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        role = AXObject.get_role(event.source)
        if not AXUtilitiesState.is_showing(event.source, states):
            if not AXUtilitiesState.is_visible(event.source, states):
                msg = "EVENT UTILITIES: The event source is hidden."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            if AXUtilitiesRole.is_table_cell(event.source, role):
                parent = AXObject.get_parent(event.source)
                if AXUtilitiesRole.is_tree_or_tree_table(
                    parent
                ) and not AXUtilitiesState.is_showing_or_visible(parent):
                    msg = "EVENT UTILITIES: The tree is hidden."
                    debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                    return False

        if AXUtilitiesRole.is_table_row(event.source, role) or AXUtilitiesRole.is_list_box(
            event.source, role
        ):
            msg = "EVENT UTILITIES: Event is presentable based on role."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        is_button = AXUtilitiesRole.is_button(event.source, role)
        if (
            is_button
            or AXUtilitiesRole.is_menu(event.source, role)
            or AXUtilitiesRole.is_menu_item_of_any_kind(event.source, role)
        ) and AXUtilitiesRole.is_menu_related(focus):
            msg = "EVENT UTILITIES: Ignoring expansion after focus moved into a menu."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if is_button or AXUtilitiesRole.is_combo_box(event.source, role):
            if not AXUtilitiesState.is_focused(event.source, states):
                msg = "EVENT UTILITIES: Only presentable for this role if focused."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_indeterminate_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as an indeterminate-state change."""

        if AXUtilitiesRole.is_check_box(event.source):
            return (
                EventUtilities._checked_state_changed(event)
                and event.source == focus_manager.get_manager().get_locus_of_focus()
            )

        old_state = EventUtilities._CACHE.get_state(
            EventUtilities._CACHE.LAST_KNOWN_INDETERMINATE,
            event.source,
        )
        new_state = AXUtilitiesState.is_indeterminate(event.source)
        if old_state == new_state:
            msg = "EVENT UTILITIES: The new state matches the old state."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_INDETERMINATE,
            event.source,
            state=new_state,
        )

        # If this state is cleared, the new state will become checked or unchecked
        # and we should get object:state-changed:checked events for those cases.
        if not new_state:
            msg = "EVENT UTILITIES: The new state should be presented as a checked-change."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if event.source != focus_manager.get_manager().get_locus_of_focus():
            msg = "EVENT UTILITIES: The event is not from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def _get_error_text(obj: Atspi.Accessible) -> str:
        """Returns the text of the entry's error messages."""

        return "\n".join(map(AXUtilities.expand_eocs, AXUtilitiesRelation.get_error_message(obj)))

    @staticmethod
    def is_presentable_invalid_entry_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as an invalid-entry-state change."""

        if event.source != focus_manager.get_manager().get_locus_of_focus():
            msg = "EVENT UTILITIES: The event is not from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        invalid = AXUtilitiesState.is_invalid_entry(event.source)
        if invalid != bool(event.detail1):
            msg = "EVENT UTILITIES: The invalid-entry event is obsolete."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        # An invalid entry can have a different error or no error message at all.
        error = EventUtilities._get_error_text(event.source) if invalid else None
        if error == EventUtilities._LAST_FOCUS_ERROR:
            msg = "EVENT UTILITIES: The invalid state and error message are unchanged."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        EventUtilities._LAST_FOCUS_ERROR = error
        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def _is_presentable_frame_name_change(event: Atspi.Event) -> bool:
        """Returns True if a frame's name-change event should be presented."""

        if event.source != focus_manager.get_manager().get_active_window():
            msg = "EVENT UTILITIES: Event is for frame other than the active window."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        # Example: Typing the subject in an email client causing the window name to change.
        focus = focus_manager.get_manager().get_locus_of_focus()
        if (
            AXUtilitiesState.is_editable(focus)
            and AXText.get_character_count(focus)
            and AXText.get_all_text(focus) in event.any_data
        ):
            msg = "EVENT UTILITIES: Event is redundant notification for the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if AXUtilitiesRole.is_terminal(focus):
            text = AXText.get_line_at_offset(focus)[0].strip()
            if EventUtilities._strings_are_redundant(text, event.any_data):
                tokens = [
                    "EVENT UTILITIES: The new name ('",
                    event.any_data,
                    "') is too similar to the text at offset ('",
                    text,
                    "').",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def _is_changed_name_to_present(event: Atspi.Event) -> bool:
        """Returns True if the name data warrants further presentability checks."""

        if EventUtilities._CACHE.is_ignoring_name_changes_for(event.source):
            msg = "EVENT UTILITIES: Ignoring name change for this source."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not isinstance(event.any_data, str):
            msg = "EVENT UTILITIES: The any_data is not a string."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        old_name = EventUtilities._CACHE.get_name(event.source)
        # A children-changed event can clear the cache before we get the new name.
        if old_name is None and event.source == focus_manager.get_manager().get_locus_of_focus():
            old_name = EventUtilities._LAST_FOCUS_NAME
        new_name = event.any_data
        if old_name == new_name:
            msg = "EVENT UTILITIES: The new name matches the old name."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        role = AXObject.get_role(event.source)
        if AXUtilitiesRole.is_combo_box(event.source, role):
            msg = "EVENT UTILITIES: The source is a combo box."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif (
            AXUtilitiesRole.is_list_item(event.source, role)
            and input_event_manager.get_manager().last_event_was_delete()
        ):
            msg = "EVENT UTILITIES: The list item may have been reused after deletion."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif (
            event.source == focus_manager.get_manager().get_locus_of_focus()
            and AXUtilitiesRole.is_widget(event.source, role)
            and AXUtilitiesState.is_focused(event.source)
            and re.sub(r"[\W\d_]", "", old_name or "") != re.sub(r"[\W\d_]", "", new_name)
        ):
            msg = "EVENT UTILITIES: The words in the name of the focused widget changed."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif EventUtilities._strings_are_redundant(old_name, new_name):
            tokens = [
                "EVENT UTILITIES: The new name ('",
                new_name,
                "') is too similar to the old name ('",
                old_name,
                "').",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        EventUtilities._CACHE.set_name(event.source, new_name)
        if not new_name:
            msg = "EVENT UTILITIES: The name is empty."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        return True

    @staticmethod
    def is_presentable_name_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a name change."""

        if not EventUtilities._is_changed_name_to_present(event):
            return False

        if not AXUtilitiesState.is_showing(event.source):
            msg = "EVENT UTILITIES: The event source is not showing."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            if event.source != focus_manager.get_manager().get_locus_of_focus():
                return False

        if AXUtilitiesRole.is_frame(event.source):
            return EventUtilities._is_presentable_frame_name_change(event)

        if event.source != focus_manager.get_manager().get_locus_of_focus():
            msg = "EVENT UTILITIES: The event is not from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if AXUtilitiesRole.is_list_item(event.source):
            # Inspired by Firefox's downloads list in which the list item's name changes to show
            # download progress. It's super chatty and stomps on the progress bar announcements.
            if AXUtilities.get_progress_bar(event.source) is not None:
                msg = "EVENT UTILITIES: The list item contains a progress bar."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                EventUtilities._CACHE.ignore_name_changes_for(event.source)
                return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_pressed_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a pressed-state change."""

        old_state = EventUtilities._CACHE.get_state(
            EventUtilities._CACHE.LAST_KNOWN_PRESSED,
            event.source,
        )
        new_state = AXUtilitiesState.is_pressed(event.source)
        if old_state == new_state:
            msg = "EVENT UTILITIES: The new state matches the old state."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_PRESSED,
            event.source,
            state=new_state,
        )
        if event.source != focus_manager.get_manager().get_locus_of_focus():
            msg = "EVENT UTILITIES: The event is not from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_selected_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a selected-state change."""

        old_state = EventUtilities._CACHE.get_state(
            EventUtilities._CACHE.LAST_KNOWN_SELECTED,
            event.source,
        )
        new_state = AXUtilitiesState.is_selected(event.source)
        if old_state == new_state:
            msg = "EVENT UTILITIES: The new state matches the old state."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        EventUtilities._CACHE.set_state(
            EventUtilities._CACHE.LAST_KNOWN_SELECTED,
            event.source,
            state=new_state,
        )
        if event.source != focus_manager.get_manager().get_locus_of_focus():
            msg = "EVENT UTILITIES: The event is not from the locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_selection_change(event: Atspi.Event) -> bool:
        """Returns True if this object:selection-changed event should be presented."""

        mgr = input_event_manager.get_manager()
        focus = focus_manager.get_manager().get_locus_of_focus()
        is_space = mgr.last_event_was_space()
        if is_space:
            # An ignored selection change can invalidate the previous Select All result.
            AXUtilitiesSelection.set_all_items_selected_state(event.source, selected=False)
            if event.source != focus:
                msg = "EVENT UTILITIES: Selection toggled via space; handled elsewhere."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        source_states = AXObject.get_state_set(event.source)
        if (
            AXUtilitiesState.manages_descendants(event.source, source_states)
            and not mgr.last_event_was_select_all()
            and not (is_space and event.source == focus)
        ):
            AXUtilitiesSelection.set_all_items_selected_state(event.source, selected=False)
            if not AXUtilitiesState.is_focused(event.source, source_states) or (
                focus is not None and not AXObject.is_dead(focus)
            ):
                msg = "EVENT UTILITIES: Source manages descendants; handled elsewhere."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        if AXUtilitiesRole.is_menu(event.source):
            if AXUtilitiesState.is_showing_and_visible(event.source, source_states):
                msg = "EVENT UTILITIES: Event is presentable: Source is a menu."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            parent = AXObject.get_parent(event.source)
            if AXUtilitiesRole.is_combo_box(parent):
                parent_states = AXObject.get_state_set(parent)
                if not AXUtilitiesState.is_showing_and_visible(parent, parent_states):
                    return False
                if not (
                    parent == focus
                    or AXUtilitiesState.is_focused(parent, parent_states)
                    or event.source == AXObject.get_parent(focus)
                ):
                    return False

                if AXUtilitiesState.is_expanded(parent, parent_states):
                    AXObject.clear_cache(parent, reason="Menu hidden but combo box still expanded.")
                    parent_states = AXObject.get_state_set(parent)
                    if AXUtilitiesState.is_expanded(parent, parent_states):
                        return False
                    if not AXUtilitiesState.is_showing_and_visible(parent, parent_states):
                        return False

                msg = "EVENT UTILITIES: Selection changed in a focused, collapsed combo box."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            # This is a sad workaround for GTK2 menu items with submenus losing their showing state
            # when submenu children become selected.
            child = AXSelection.get_selected_child(event.source, 0)
            if child is not None and AXUtilitiesState.is_showing_and_visible(child):
                tokens = [
                    "EVENT UTILITIES: Event is presentable: Selected child",
                    child,
                    "is showing and visible",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

            tokens = ["EVENT UTILITIES: Menu lacks showing + visible:", event.source]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        if AXUtilitiesRole.is_combo_box(event.source) and not AXUtilitiesState.is_expanded(
            event.source, source_states
        ):
            if not (
                event.source == focus
                or AXUtilitiesState.is_focused(event.source, source_states)
                or AXUtilitiesObject.is_ancestor(focus, event.source)
            ):
                msg = (
                    "EVENT UTILITIES: Collapsed combo box is unfocused "
                    "and unrelated to the locus of focus."
                )
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            text_input = AXUtilities.get_text_input(event.source)
            if text_input is not None and AXUtilitiesState.is_focused(text_input):
                msg = "EVENT UTILITIES: Combo box text input is focused; not a user selection."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            if event.source == focus and mgr.last_event_was_return():
                msg = "EVENT UTILITIES: Selection change after collapsing combo box."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        if (
            AXUtilitiesState.supports_autocompletion(focus)
            and not mgr.last_event_was_up_or_down()
            and not mgr.last_event_was_page_up_or_page_down()
        ):
            if AXUtilitiesRelation.object_is_controlled_by(event.source, focus):
                msg = "EVENT UTILITIES: Source is autocomplete for focused widget; not presenting."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
        if event.source != focus and not AXUtilitiesState.is_showing_and_visible(
            event.source, source_states
        ):
            combobox = AXUtilitiesObject.find_ancestor(event.source, AXUtilitiesRole.is_combo_box)
            if combobox != focus and event.source != AXObject.get_parent(focus):
                tokens = ["EVENT UTILITIES: Source lacks showing + visible:", event.source]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        active_window = focus_manager.get_manager().get_active_window()
        if active_window and not AXUtilitiesObject.is_ancestor(event.source, active_window):
            tokens = ["EVENT UTILITIES:", event.source, "is not inside", active_window]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        msg = "EVENT UTILITIES: Event is presentable: Not ruled out by any checks."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_value_change(event: Atspi.Event) -> bool:
        """Returns True if this event should be presented as a value change."""

        role = AXObject.get_role(event.source)
        if (
            AXUtilitiesRole.is_combo_box(event.source, role)
            and AXObject.get_attribute(event.source, "tag") == "select"
            and not AXUtilitiesState.is_expanded(event.source)
            and AXUtilitiesRole.is_menu(AXObject.get_child(event.source, 0))
        ):
            msg = "EVENT UTILITIES: The menu's selection change presents the combo box value."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        old_value = EventUtilities._CACHE.get_value(event.source)
        new_value = AXValue.get_current_value(event.source)
        EventUtilities._CACHE.set_value(event.source, new_value)

        old_value_text = EventUtilities._CACHE.get_value_text(event.source)
        new_value_text = AXValue.get_current_value_text(event.source)
        EventUtilities._CACHE.set_value_text(event.source, new_value_text)

        if old_value == new_value and old_value_text == new_value_text:
            msg = "EVENT UTILITIES: The new value matches the old value."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if AXUtilitiesRole.is_progress_bar(event.source, role):
            if (
                not AXUtilitiesState.is_showing_or_visible(event.source)
                and event.source != focus_manager.get_manager().get_locus_of_focus()
            ):
                msg = "EVENT UTILITIES: The progress bar is hidden."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            if AXUtilitiesComponent.has_no_size(event.source):
                tokens = ["EVENT UTILITIES:", event.source, "has no size."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False
            if AXUtilitiesObject.find_ancestor(event.source, AXUtilitiesRole.is_status_bar):
                tokens = ["EVENT UTILITIES:", event.source, "is in a status bar."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def _is_presentable_text_event(event: Atspi.Event) -> bool:
        """Returns True if this text event should be presented."""

        source = event.source
        source_states = AXObject.get_state_set(source)
        if not (
            AXUtilitiesState.is_editable(source, source_states)
            or AXUtilitiesRole.is_terminal(source)
        ):
            msg = "EVENT UTILITIES: The source is neither editable nor a terminal."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if focus != source and not AXUtilitiesState.is_focused(source, source_states):
            msg = "EVENT UTILITIES: The source is neither focused, nor the locus of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

            # This can happen in web content where the focus is a contenteditable element and a
            # new child element is created for new or changed text.
            if AXUtilitiesObject.is_ancestor(source, focus):
                msg = "EVENT UTILITIES: The locus of focus is an ancestor of the source."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            if AXUtilities.is_item_for_editable_combo_box(focus, source):
                msg = "EVENT UTILITIES: The locus of focus is an item of the source."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

            return False

        msg = "EVENT UTILITIES: Event is presentable."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    @staticmethod
    def is_presentable_text_attributes_change(event: Atspi.Event) -> bool:
        """Returns True if this text-attributes-change event should be presented."""

        return EventUtilities._is_presentable_text_event(event)

    @staticmethod
    def is_presentable_text_deletion(event: Atspi.Event) -> bool:
        """Returns True if this text-deletion event should be presented."""

        return EventUtilities._is_presentable_text_event(event)

    @staticmethod
    def is_presentable_text_insertion(event: Atspi.Event) -> bool:
        """Returns True if this text-insertion event should be presented."""

        return EventUtilities._is_presentable_text_event(event)
