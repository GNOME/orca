# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2016-2023 Igalia, S.L.
#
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

# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-public-methods

"""Module to manage the focused object, window, etc."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

from . import braille_presenter, debug, extension_loader, input_event_manager, script_manager
from .ax_object import AXObject
from .ax_table import AXTable
from .ax_text import AXText
from .ax_utilities import AXUtilities
from .enums import ActivePresentationMode
from .event_utilities import EventUtilities

if TYPE_CHECKING:
    from collections.abc import Callable

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from .script import Script


class ReadingPosition(NamedTuple):
    """The reading root, when known, and an offset within an accessible object."""

    root: Atspi.Accessible | None
    obj: Atspi.Accessible | None
    offset: int


@dataclass
class _ScriptReadingPositions:
    latest: ReadingPosition | None = None
    documents: dict[int, ReadingPosition] = field(default_factory=dict)
    prior: dict[int, ReadingPosition] = field(default_factory=dict)


class FocusManager:
    """Manages the focused object, window, etc."""

    def __init__(self) -> None:
        self._window: Atspi.Accessible | None = None
        self._focus: Atspi.Accessible | None = None
        self._object_of_interest: Atspi.Accessible | None = None
        self._object_to_restore: Atspi.Accessible | None = None
        self._active_mode: ActivePresentationMode | None = None
        self._reading_positions: dict[Script, _ScriptReadingPositions] = {}
        self._last_cursor_position = ReadingPosition(None, None, -1)
        self._penultimate_cursor_position = self._last_cursor_position
        self._preferences_window: Atspi.Accessible | None = None
        self._preferences_window_pending: bool = False
        self._position_before_menu: ReadingPosition | None = None
        self._old_focus_was_dead: bool = False
        self._region_changed_listeners: list[
            Callable[[Atspi.Accessible, ActivePresentationMode], None]
        ] = []

    def add_region_changed_listener(
        self,
        callback: Callable[[Atspi.Accessible, ActivePresentationMode], None],
    ) -> None:
        """Registers a callback to be called when the region of interest changes."""

        self._region_changed_listeners.append(callback)

    def remove_region_changed_listener(
        self,
        callback: Callable[[Atspi.Accessible, ActivePresentationMode], None],
    ) -> None:
        """Unregisters a previously-registered region-changed callback."""

        if callback in self._region_changed_listeners:
            self._region_changed_listeners.remove(callback)

    def clear_state(self, reason: str = "") -> None:
        """Clears everything we're tracking."""

        tokens = ["FOCUS MANAGER: Clearing all state"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._focus = None
        self._window = None
        self._object_of_interest = None
        self._active_mode = None
        self._position_before_menu = None
        self._old_focus_was_dead = False

    def is_in_preferences_window(self) -> bool:
        """Returns True if the Orca preferences window is the active window."""

        if self._preferences_window is None:
            return False
        return self._window == self._preferences_window

    def set_in_preferences_window(self, in_prefs: bool) -> None:
        """Tracks the Orca preferences window accessible for active-window comparison."""

        if not in_prefs:
            self._preferences_window = None
            self._preferences_window_pending = False
            return

        # The prefs window may not be the active window yet at this point, so defer
        # capture until set_active_window sees it become active.
        self._preferences_window = None
        self._preferences_window_pending = True

    def find_focused_object(self) -> Atspi.Accessible | None:
        """Returns the focused object in the active window."""

        result = AXUtilities.get_focused_object(self._window)
        tokens = ["FOCUS MANAGER: Focused object in", self._window, "is", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    def focus_and_window_are_unknown(self) -> bool:
        """Returns True if we have no knowledge about what is focused."""

        result = self._focus is None and self._window is None
        if result:
            msg = "FOCUS MANAGER: Focus and window are unknown"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

        return result

    def focus_is_dead(self) -> bool:
        """Returns True if the locus of focus is dead."""

        if not AXObject.is_dead(self._focus):
            return False

        msg = "FOCUS MANAGER: Focus is dead"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return True

    def focus_is_active_window(self) -> bool:
        """Returns True if the locus of focus is the active window."""

        if self._focus is None:
            return False

        return self._focus == self._window

    def focus_is_in_active_window(self) -> bool:
        """Returns True if the locus of focus is inside the current window."""

        return self._focus is not None and AXUtilities.is_ancestor(self._focus, self._window)

    def emit_region_changed(
        self,
        obj: Atspi.Accessible,
        start_offset: int | None = None,
        end_offset: int | None = None,
        *,
        mode: ActivePresentationMode | None = None,
    ) -> None:
        """Notifies interested clients that the current region of interest has changed."""

        if start_offset is None:
            start_offset = 0
        if end_offset is None:
            end_offset = start_offset
        if mode is None:
            mode = ActivePresentationMode.FOCUS_TRACKING

        if obj is not None:
            obj.emit("mode-changed::" + mode, 1, "")

        if mode != self._active_mode:
            tokens: list[str | int | None] = [
                "FOCUS MANAGER: Switching mode from",
                self._active_mode,
                "to",
                mode,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self._active_mode = mode
            if mode == ActivePresentationMode.FLAT_REVIEW:
                braille_presenter.get_presenter().set_brlapi_priority(high=True)
            else:
                braille_presenter.get_presenter().set_brlapi_priority()

        tokens = [
            "FOCUS MANAGER: Region of interest:",
            obj,
            "(",
            start_offset,
            ",",
            end_offset,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if obj is not None:
            obj.emit("region-changed", start_offset, end_offset)

        if obj != self._object_of_interest:
            tokens = [
                "FOCUS MANAGER: Switching object of interest from",
                self._object_of_interest,
                "to",
                obj,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self._object_of_interest = obj

        for listener in self._region_changed_listeners:
            listener(obj, mode)

        extension_loader.get_loader().notify_region_changed(obj, start_offset, end_offset, mode)

    def in_say_all(self) -> bool:
        """Returns True if we are in say-all mode."""

        return self._active_mode == ActivePresentationMode.SAY_ALL

    def reset_active_mode(self, reason: str = "") -> None:
        """Resets the active mode."""

        tokens = ["FOCUS MANAGER: Resetting active mode"]
        if reason:
            tokens += [":", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if self._focus is not None:
            self._active_mode = ActivePresentationMode.FOCUS_TRACKING
            self._focus.emit("mode-changed::" + ActivePresentationMode.FOCUS_TRACKING, 1, reason)
        else:
            self._active_mode = None

    def get_active_mode_and_object_of_interest(
        self,
    ) -> tuple[ActivePresentationMode | None, Atspi.Accessible | None]:
        """Returns the current mode and associated object of interest"""

        tokens = [
            "FOCUS MANAGER: Active mode:",
            self._active_mode,
            "Object of interest:",
            self._object_of_interest,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return self._active_mode, self._object_of_interest

    def get_reading_position(
        self, script: Script, root: Atspi.Accessible | None = None, *, prior: bool = False
    ) -> ReadingPosition | None:
        """Returns the current or previous reading position in root."""

        positions = self._reading_positions.get(script)
        if positions is None:
            return None
        if root is not None:
            key = script.utilities.get_reading_position_key(root)
            saved = (positions.prior if prior else positions.documents).get(key)
            # Web pages which replace one another in the same tab share a key.
            if saved is not None and saved.root == root:
                return saved
        latest = positions.latest
        if not prior and latest is not None and (root is None or latest.root == root):
            return latest
        return None

    def get_reading_position_for_focus(self, script: Script) -> ReadingPosition | None:
        """Returns the saved position if focus is on its object or its document."""

        positions = self._reading_positions.get(script)
        if positions is None:
            return None
        focus = self._focus
        latest = positions.latest
        if latest is not None and focus is not None and focus in (latest.obj, latest.root):
            return latest

        positions.latest = None
        if positions.documents and focus is not None:
            document = script.utilities.get_document_for_object(focus)
            if document is not None:
                saved = self.get_reading_position(script, document)
                if saved is not None and focus in (saved.obj, document):
                    positions.latest = saved
        return positions.latest

    def resolve_reading_position(
        self, script: Script, root: Atspi.Accessible | None = None, *, search_if_needed: bool = True
    ) -> ReadingPosition:
        """Resolves the reading position using the saved position, document caret, or focus."""

        utilities = script.utilities
        policy = utilities.get_caret_policy()
        if policy is not None and not AXObject.is_valid(root):
            root = utilities.active_document()

        position = None
        if root is not None:
            position = self.get_reading_position(script, root)
        elif policy is None:
            position = self.get_reading_position_for_focus(script)

        if policy is not None and root is not None:
            if position is None or not utilities.is_top_level_document(root):
                if not search_if_needed:
                    return ReadingPosition(root, None, -1)
                obj, offset = AXUtilities.find_reading_position(root, policy, utilities.is_document)
                position = self.set_reading_position(script, obj, offset, root=root)
            elif self._focus == root and position.obj != root:
                obj = position.obj
                AXObject.clear_cache(obj, reason="Checking if position still exists")
                state_set = AXObject.get_state_set(obj)
                if not AXObject.is_valid(obj) or AXUtilities.is_defunct(obj, state_set):
                    if not search_if_needed:
                        return ReadingPosition(root, None, -1)
                    obj, offset = utilities.get_first_reading_position(root, 0)
                    position = self.set_reading_position(script, obj, offset, root=root)

        if position is not None:
            tokens = [
                "FOCUS MANAGER: Returning reading position",
                position.obj,
                position.offset,
                "in",
                position.root,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return position

        if (root is not None or policy is not None) and not search_if_needed:
            return ReadingPosition(root, None, -1)
        obj = self.get_locus_of_focus()
        if root is not None and not AXUtilities.is_ancestor(obj, root, inclusive=True):
            return ReadingPosition(root, None, -1)
        offset = (
            AXText.get_caret_offset(obj) if policy is None or AXObject.supports_text(obj) else 0
        )
        tokens = ["FOCUS MANAGER: Returning focus and caret offset", obj, offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return ReadingPosition(root, obj, offset)

    def clear_reading_position(self, script: Script, root: Atspi.Accessible | None = None) -> None:
        """Clears the position in root, or the latest position if no root was supplied."""

        positions = self._reading_positions.get(script)
        if positions is None:
            return
        latest = positions.latest
        if root is None and latest is not None:
            root = latest.root
        if root is not None:
            key = script.utilities.get_reading_position_key(root)
            saved = positions.documents.get(key)
            if saved is not None and saved.root == root:
                del positions.documents[key]
                positions.prior.pop(key, None)
        if latest is not None and latest.root == root:
            positions.latest = None

    def set_reading_position(
        self,
        script: Script,
        obj: Atspi.Accessible | None,
        offset: int,
        *,
        root: Atspi.Accessible | None = None,
        update_cursor_history: bool = False,
    ) -> ReadingPosition:
        """Saves and returns the reading position, optionally recording it in cursor history."""

        positions = self._reading_positions.get(script)
        if positions is None:
            positions = self._reading_positions[script] = _ScriptReadingPositions()

        latest = positions.latest
        if root is None:
            if latest is not None and obj == latest.obj:
                root = latest.root
            elif obj is not None and positions.documents:
                root = script.utilities.get_document_for_object(obj)
        key = script.utilities.get_reading_position_key(root) if root is not None else None
        if update_cursor_history:
            self.set_last_cursor_position(obj, offset, root=root)
        position = self._last_cursor_position
        if position.obj != obj or position.offset != offset or position.root != root:
            position = ReadingPosition(root, obj, offset)
        if key is not None:
            previous = positions.documents.get(key)
            if previous is not None and previous.root != root:
                previous = position
            elif previous is None and (latest is None or latest.root != root):
                if script.utilities.is_document(root):
                    self.prune_reading_positions(script)
                    previous = position
            if previous is not None:
                positions.prior[key] = previous
                positions.documents[key] = position
        positions.latest = position
        return position

    def prune_reading_positions(
        self, script: Script, *, clear_prior: bool = False, preserve_key: int | None = None
    ) -> None:
        """Drops invalid reading positions and optionally clears the script's position history."""

        positions = self._reading_positions.get(script)
        if positions is None:
            return
        if clear_prior:
            positions.prior.clear()
        for key, position in list(positions.documents.items()):
            if key != preserve_key and not AXObject.is_valid(position.obj):
                del positions.documents[key]
                positions.prior.pop(key, None)
                if positions.latest is position:
                    positions.latest = None

    def clear_reading_positions(self, app: Atspi.Accessible | None = None) -> None:
        """Releases reading positions for a reclaimed application or for all scripts."""

        if app is None:
            self._reading_positions.clear()
            return
        for script in [script for script in self._reading_positions if script.app == app]:
            del self._reading_positions[script]

    def get_penultimate_cursor_position(self) -> tuple[Atspi.Accessible | None, int]:
        """Returns the penultimate cursor position as a tuple of (object, offset)."""

        position = self._penultimate_cursor_position
        tokens = ["FOCUS MANAGER: Penultimate cursor position:", position.obj, position.offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return position.obj, position.offset

    def get_last_cursor_position(self) -> tuple[Atspi.Accessible | None, int]:
        """Returns the last recorded cursor position."""

        position = self._last_cursor_position
        tokens = ["FOCUS MANAGER: Last cursor position:", position.obj, position.offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return position.obj, position.offset

    def set_last_cursor_position(
        self, obj: Atspi.Accessible | None, offset: int, *, root: Atspi.Accessible | None = None
    ) -> None:
        """Records the cursor position and its root when known."""

        tokens = ["FOCUS MANAGER: Setting last cursor position to", obj, offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._penultimate_cursor_position = self._last_cursor_position
        self._last_cursor_position = ReadingPosition(root, obj, offset)

    def get_locus_of_focus(self) -> Atspi.Accessible | None:
        """Returns the current locus of focus (i.e. the object with visual focus)."""

        tokens = ["FOCUS MANAGER: Locus of focus is", self._focus]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return self._focus

    def _save_object_details(self, obj: Atspi.Accessible) -> None:
        """Saves details about the object for future reference."""

        # We save the current row and column of a newly focused or selected table cell so that on
        # subsequent cell focus/selection we only present the changed location.
        AXTable.save_last_cell_coordinates(obj)

        # We save the offset for text objects because some apps and toolkits emit caret-moved events
        # immediately after a text object gains focus, even though the caret has not actually moved.
        offset = AXText.get_caret_offset(obj)
        self.set_last_cursor_position(obj, offset)
        AXUtilities.update_cached_selected_text(obj)
        AXUtilities.update_cached_text_attributes(obj, offset)

        # We save additional information about the object for events that were received at the same
        # time as the prioritized focus-change event so we don't double-present aspects about obj.
        EventUtilities.save_object_info_for_events(obj)

    def old_focus_was_dead(self) -> bool:
        """Returns True if the previous locus of focus was dead when last replaced."""

        return self._old_focus_was_dead

    def set_focus_on_menu(self, event: Atspi.Event, script: Script) -> None:
        """Moves focus to a newly shown menu, remembering the current reading position."""

        if self._focus == event.source:
            return

        position = self.get_reading_position(script)
        if position is not None and position.obj != self._focus:
            position = None
        self.set_locus_of_focus(event, event.source)
        if self._focus == event.source:
            self._position_before_menu = position

    def handle_menu_dismissal(self, event: Atspi.Event) -> None:
        """Restores the reading position or clears focus left on a dismissed menu."""

        if self._focus != event.source:
            return
        if not input_event_manager.get_manager().last_event_was_escape():
            return

        # A menu bar can lose selection after we ignored its window's deactivation.
        if event.type.endswith(":selected"):
            if AXUtilities.is_menu_bar_menu(event.source) and not AXUtilities.is_active(
                self._window
            ):
                self.clear_state("Menu dismissed in an inactive window")
            return

        position = self._position_before_menu
        if position is not None and position.obj is not None:
            self.set_locus_of_focus(
                event, position.obj, caret_offset=position.offset, root=position.root
            )
        else:
            self.set_locus_of_focus(event, None)

    def set_locus_of_focus(
        self,
        event: Atspi.Event | None,
        obj: Atspi.Accessible | None,
        *,
        notify_script: bool = True,
        force: bool = False,
        caret_offset: int | None = None,
        root: Atspi.Accessible | None = None,
    ) -> None:
        """Sets the locus of focus, saving a supplied reading position before notification."""

        tokens = ["FOCUS MANAGER: Request to set locus of focus to", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True, stack=True)

        # We clear the cache on the locus of focus because too many apps and toolkits fail
        # to emit the correct accessibility events. We do so recursively on table cells
        # to handle bugs like https://gitlab.gnome.org/GNOME/nautilus/-/issues/3253.
        recursive = AXUtilities.is_table_cell(obj)
        AXObject.clear_cache(obj, recursive=recursive, reason="Setting locus of focus.")
        if not force and obj == self._focus:
            if caret_offset is not None and AXObject.is_valid(obj):
                script = script_manager.get_manager().get_active_script()
                if script is not None:
                    self.set_reading_position(script, obj, caret_offset, root=root)
            msg = "FOCUS MANAGER: Setting locus of focus to existing locus of focus"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        # TODO - JD: Consider always updating the active script here.
        script = script_manager.get_manager().get_active_script()
        if event and (script and not script.app):
            app = AXUtilities.get_application(event.source)
            script = script_manager.get_manager().get_script(app, event.source)
            script_manager.get_manager().set_active_script(script, "Setting locus of focus")

        self._position_before_menu = None
        old_focus = self._focus
        self._old_focus_was_dead = AXObject.is_dead(old_focus)
        if self._old_focus_was_dead:
            old_focus = None

        if obj is None:
            msg = "FOCUS MANAGER: New locus of focus is null (being cleared)"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self._focus = None
            return

        if AXObject.is_dead(obj):
            tokens = ["FOCUS MANAGER: New locus of focus (", obj, ") is dead. Not updating."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        if script is not None:
            if not AXObject.is_valid(obj):
                tokens = ["FOCUS MANAGER: New locus of focus (", obj, ") is invalid. Not updating."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return

        if caret_offset is not None and script is not None:
            self.set_reading_position(script, obj, caret_offset, root=root)

        tokens = [
            "FOCUS MANAGER: Changing locus of focus from",
            old_focus,
            "to",
            obj,
            ". Notify:",
            notify_script,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._focus = obj

        if notify_script and script is not None:
            self.emit_region_changed(self._focus, mode=ActivePresentationMode.FOCUS_TRACKING)
            if caret_offset is None:
                script.locus_of_focus_changed(event, old_focus, self._focus)
            else:
                script.locus_of_focus_changed(
                    event, old_focus, self._focus, caret_offset=caret_offset
                )

        self._save_object_details(self._focus)

    def active_window_is_active(self) -> bool:
        """Returns True if the window we think is currently active is actually active."""

        AXObject.clear_cache(
            self._window, recursive=False, reason="Ensuring the active window is really active."
        )
        is_active = AXUtilities.is_active(self._window)
        tokens = ["FOCUS MANAGER:", self._window, "is active:", is_active]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return is_active

    def get_active_window(self) -> Atspi.Accessible | None:
        """Returns the currently-active window (i.e. without searching or verifying)."""

        tokens = ["FOCUS MANAGER: Active window is", self._window]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True, stack=True)
        return self._window

    def set_active_window(
        self,
        frame: Atspi.Accessible | None,
        app: Atspi.Accessible | None = None,
        *,
        set_window_as_focus: bool = False,
        notify_script: bool = False,
    ) -> None:
        """Sets the active window."""

        tokens = ["FOCUS MANAGER: Request to set active window to", frame]
        if app is not None:
            tokens.extend(["in", app])
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        # Because Chromium-based browsers have Omnibox popup issues.
        if frame is None and AXObject.has_broken_popup_ancestry(self._focus):
            tokens = [
                "FOCUS MANAGER: Not clearing active window; focus",
                self._focus,
                "is in popup with broken ancestry",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        if frame == self._window:
            msg = "FOCUS MANAGER: Setting active window to existing active window"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        else:
            self._window = frame

        if self._preferences_window_pending and frame is not None:
            self._preferences_window = frame
            self._preferences_window_pending = False
            tokens = ["FOCUS MANAGER: Preferences window captured as", frame]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if set_window_as_focus:
            self.set_locus_of_focus(None, self._window, notify_script=notify_script)
        elif not (self.focus_is_active_window() or self.focus_is_in_active_window()):
            tokens = ["FOCUS MANAGER: Focus", self._focus, "is not in", self._window]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            if AXUtilities.is_combo_box(self._focus) and (
                self._window is None or AXUtilities.is_combo_box_popup(self._window)
            ):
                tokens = ["FOCUS MANAGER: Saving focus to restore later", self._focus]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                self._object_to_restore = self._focus
            elif AXUtilities.is_ancestor(self._object_to_restore, self._window):
                self._focus = AXObject.get_parent(self._object_to_restore)
                tokens = [
                    "FOCUS MANAGER: Restoring focus to",
                    self._object_to_restore,
                    "after adjusting focus to",
                    self._focus,
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                self.set_locus_of_focus(None, self._object_to_restore, notify_script=True)
                self._object_to_restore = None
            elif not AXObject.has_broken_ancestry(self._focus):
                # Don't update the focus to the active window if we can't get to the active window
                # from the focused object. https://bugreports.qt.io/browse/QTBUG-130116
                self.set_locus_of_focus(None, self._window, notify_script=True)

        app = AXUtilities.get_application(self._focus)
        script = script_manager.get_manager().get_script(app, self._focus)
        script_manager.get_manager().set_active_script(script, "Setting active window")


_manager: FocusManager = FocusManager()


def get_manager() -> FocusManager:
    """Returns the focus manager singleton."""
    return _manager
