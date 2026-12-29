# Orca
#
# Copyright 2011-2024 Igalia, S.L.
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
# pylint: disable=too-many-locals
# pylint: disable=too-many-lines

"""Manager for accessible object events."""

from __future__ import annotations

import enum
import itertools
import queue
import threading
import time
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib

from . import (
    braille,
    braille_presenter,
    dbus_service,
    debug,
    focus_manager,
    generator,
    input_event,
    input_event_manager,
    orca_modifier_manager,
    script_manager,
    systemd,
)
from .ax_object import AXObject
from .ax_utilities import AXUtilities
from .ax_utilities_debugging import AXUtilitiesDebugging

if TYPE_CHECKING:
    from collections.abc import Callable

    from .scripts import default


class EventPriority(enum.IntEnum):
    """Priority levels for accessible object events."""

    IMMEDIATE = enum.auto()
    HIGHEST = enum.auto()
    HIGHER = enum.auto()
    HIGH = enum.auto()
    MEDIUM_HIGH = enum.auto()
    MEDIUM = enum.auto()
    NORMAL = enum.auto()
    LOWER = enum.auto()
    LOW = enum.auto()


class EventManager:
    """Manager for accessible object events."""

    _IGNORE_NAME_CHANGE_ROLES = frozenset(
        (
            Atspi.Role.CANVAS,
            Atspi.Role.CHECK_BOX,
            Atspi.Role.ICON,
            Atspi.Role.IMAGE,
            Atspi.Role.LIST,
            Atspi.Role.LIST_ITEM,
            Atspi.Role.MENU,
            Atspi.Role.MENU_ITEM,
            Atspi.Role.PANEL,
            Atspi.Role.RADIO_BUTTON,
            Atspi.Role.SECTION,
            Atspi.Role.TABLE_ROW,
            Atspi.Role.TABLE_CELL,
            Atspi.Role.TREE_ITEM,
        )
    )
    _IGNORE_SYSTEM_CHANGE_ROLES = frozenset(
        (
            Atspi.Role.TABLE,
            Atspi.Role.TABLE_CELL,
            Atspi.Role.TABLE_ROW,
            Atspi.Role.TREE,
            Atspi.Role.TREE_ITEM,
            Atspi.Role.TREE_TABLE,
        )
    )
    _SHOWING_CHANGED_ROLES = frozenset(
        (
            Atspi.Role.ALERT,
            Atspi.Role.ANIMATION,
            Atspi.Role.DIALOG,
            Atspi.Role.INFO_BAR,
            Atspi.Role.MENU,
            Atspi.Role.NOTIFICATION,
            Atspi.Role.POPUP_MENU,
            Atspi.Role.STATUS_BAR,
            Atspi.Role.TOOL_TIP,
        )
    )

    _SKIPPABLE_SAME_TYPE_PREFIXES = (
        "document:page-changed",
        "object:active-descendant-changed",
        "object:children-changed",
        "object:property-change",
        "object:selection-changed",
        "object:state-changed",
        "object:text-caret-moved",
        "object:text-selection-changed",
        "window",
    )

    _SKIPPABLE_SIBLING_PREFIXES = ("object:state-changed:focused",)

    _SKIPPABLE_WINDOW_PREFIXES = (
        "window:activate",
        "window:deactivate",
    )

    def __init__(self) -> None:
        debug.print_message(debug.LEVEL_INFO, "EVENT MANAGER: Initializing", timestamp=True)
        self._script_event_type_counts: dict[str, int] = {}
        # (callback, app) -> (AT-SPI listener, registered event types). None means all apps.
        # AT-SPI deregisters by listener and event type, so each scope needs its own listener.
        self._event_observers: dict[
            tuple[Callable[[Atspi.Event], None], Atspi.Accessible | None],
            tuple[Atspi.EventListener, set[str]],
        ] = {}
        self._active: bool = False
        self._paused: bool = False
        self._counter = itertools.count()
        self._last_focus_gain = -1
        self._event_queue: queue.PriorityQueue[
            tuple[EventPriority, int, Atspi.Event, default.Script]
        ] = queue.PriorityQueue(0)
        self._pending_events: dict[tuple[default.Script, str], dict[int, Atspi.Event]] = {}
        self._gidle_id: int = 0
        self._gidle_lock = threading.Lock()
        self._listener: Atspi.EventListener = Atspi.EventListener.new(self._enqueue_object_event)
        self._event_history: dict[str, tuple[int | None, int | None, float]] = {}
        self._latest_event: dict[tuple[str, int], int] = {}
        self._deactivated_windows: set[Atspi.Accessible] = set()
        dbus_service.get_remote_controller().register_decorated_module("EventManager", self)
        debug.print_message(debug.LEVEL_INFO, "Event manager initialized", timestamp=True)

    def is_idle(self) -> bool:
        """Returns True if the object-event queue is empty and nothing is queued to process."""

        with self._gidle_lock:
            return self._event_queue.empty() and self._gidle_id == 0

    @dbus_service.testing_command
    def is_idle_for_testing(
        self,
        token: str = "",  # pylint: disable=unused-argument
        script: default.Script | None = None,  # pylint: disable=unused-argument
        event: input_event.InputEvent | None = None,  # pylint: disable=unused-argument
    ) -> bool:
        """Returns True if Orca has finished processing queued events (test-only)."""

        return self.is_idle()

    def activate(self) -> None:
        """Called when this event manager is activated."""

        debug.print_message(
            debug.LEVEL_INFO, "EVENT MANAGER: Activating", timestamp=True, stack=True
        )
        if self._active:
            debug.print_message(
                debug.LEVEL_INFO, "EVENT MANAGER: Already activated", timestamp=True
            )
            return

        input_event_manager.get_manager().start_key_watcher()
        orca_modifier_manager.get_manager().add_grabs_for_orca_modifiers()
        self._active = True
        debug.print_message(debug.LEVEL_INFO, "EVENT MANAGER: Activated", timestamp=True)

    def deactivate(self) -> None:
        """Called when this event manager is deactivated."""

        debug.print_message(
            debug.LEVEL_INFO, "EVENT MANAGER: Deactivating", timestamp=True, stack=True
        )
        if not self._active:
            debug.print_message(
                debug.LEVEL_INFO, "EVENT MANAGER: Already deactivated", timestamp=True
            )
            return

        input_event_manager.get_manager().stop_key_watcher()
        self._active = False
        with self._gidle_lock:
            self._event_queue = queue.PriorityQueue(0)
            self._pending_events.clear()
            self._latest_event = {}
            self._deactivated_windows.clear()
        self._script_event_type_counts = {}
        for callback, app in tuple(self._event_observers):
            self.deregister_event_observer(callback, app=app)
        debug.print_message(debug.LEVEL_INFO, "EVENT MANAGER: Deactivated", timestamp=True)

    def pause_queuing(
        self,
        *,
        pause: bool = True,
        clear_queue: bool = False,
        reason: str = "",
    ) -> None:
        """Pauses/unpauses event queuing."""

        tokens = [
            "EVENT MANAGER: Pause queueing:",
            pause,
            ". Clear queue:",
            clear_queue,
            ".",
            reason,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._paused = pause
        if clear_queue:
            with self._gidle_lock:
                self._event_queue = queue.PriorityQueue(0)
                self._pending_events.clear()
                self._latest_event = {}
                self._deactivated_windows.clear()
        input_event_manager.get_manager().pause_key_watcher(pause=pause, reason=reason)

    def _get_text_changed_priority(self, event: Atspi.Event) -> EventPriority:
        """Returns the priority of a text-changed event, which is higher for live regions."""

        if not event.type.startswith("object:text-changed:insert"):
            return EventPriority.MEDIUM_HIGH

        if not AXUtilities.has_live_region_role(event.source):
            return EventPriority.MEDIUM_HIGH

        live = AXObject.get_attribute(event.source, "container-live")
        if live == "assertive":
            return EventPriority.HIGHEST
        if live == "polite":
            return EventPriority.HIGH
        return EventPriority.MEDIUM_HIGH

    def _get_priority(self, event: Atspi.Event) -> EventPriority:
        """Returns the priority associated with event."""

        event_type = event.type
        if event_type.startswith("window") or (
            event_type == "object:state-changed:active"
            and (AXUtilities.is_frame(event.source) or AXUtilities.is_dialog_or_alert(event.source))
        ):
            priority = EventPriority.HIGHEST
        elif (
            event_type.startswith("object:state-changed:expanded")
            and event.detail1
            and event.source == focus_manager.get_manager().get_locus_of_focus()
            and (AXUtilities.is_menu_item(event.source) or AXUtilities.is_menu(event.source))
        ):
            priority = EventPriority.HIGHER
        elif (
            event_type == "object:property-change:accessible-name"
            and event.source == focus_manager.get_manager().get_active_window()
        ):
            # Handle the name change before a later focus event caches the new name.
            priority = EventPriority.HIGH
        elif event_type.startswith(
            ("object:state-changed:focused", "object:active-descendant-changed"),
        ):
            priority = EventPriority.HIGH
        elif event_type.startswith("object:announcement"):
            if event.detail1 == Atspi.Live.ASSERTIVE:
                priority = EventPriority.HIGHEST
            elif event.detail1 == Atspi.Live.POLITE:
                priority = EventPriority.HIGH
            else:
                priority = EventPriority.NORMAL
        elif event_type.startswith("object:state-changed:invalid-entry"):
            # Setting this to lower ensures we present the state and/or text changes that triggered
            # the invalid state prior to presenting the invalid state.
            priority = EventPriority.LOWER
        elif event_type.startswith("object:children-changed"):
            priority = EventPriority.LOW
        elif event_type.startswith("object:text-changed"):
            priority = self._get_text_changed_priority(event)
        elif event_type.startswith("object:text-selection-changed"):
            # Present selection changes before caret events update the selection cache.
            priority = EventPriority.MEDIUM
        elif event_type.startswith("object:property-change:accessible-description"):
            priority = EventPriority.LOWER
        else:
            priority = EventPriority.NORMAL

        tokens = ["EVENT MANAGER:", event, "has priority level:", priority.name]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return priority

    # pylint: disable-next=too-many-return-statements
    def _is_obsolete(self, event: Atspi.Event, counter: int = -1) -> bool:
        """Returns True if we no longer need to process this event."""

        event_type = event.type
        if event_type.startswith(EventManager._SKIPPABLE_SAME_TYPE_PREFIXES):
            source_hash = hash(event.source)
            latest = self._latest_event.get((event_type, source_hash), -1)
            if latest > counter >= 0:
                # Removing a sibling doesn't make the removal of the locus of focus obsolete.
                if (
                    event_type.startswith("object:children-changed:remove")
                    and event.any_data is not None
                    and event.any_data == focus_manager.get_manager().get_locus_of_focus()
                ):
                    return False

                tokens = [
                    "EVENT MANAGER:",
                    event,
                    "(#",
                    counter,
                    ") obsoleted: a newer",
                    event_type,
                    "for same source is queued (#",
                    latest,
                    ")",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

            # Let the window event handle deactivation. Reactivation can render it obsolete.
            if event_type == "object:state-changed:active" and not event.detail1:
                deactivation = self._latest_event.get(("window:deactivate", source_hash), -1)
                if 0 <= counter < deactivation:
                    return True

        # Focus gains have higher priority and already present the combo box's selection.
        if (
            event_type == "object:selection-changed"
            and 0 <= counter < self._last_focus_gain
            and event.source == focus_manager.get_manager().get_locus_of_focus()
            and AXUtilities.is_combo_box(event.source)
        ):
            return True

        event_is_skippable_sibling = event_type.startswith(EventManager._SKIPPABLE_SIBLING_PREFIXES)
        event_is_window = event_type.startswith(EventManager._SKIPPABLE_WINDOW_PREFIXES)

        if not event_is_skippable_sibling and not event_is_window:
            return False

        # A focus gain can arrive before or after its window loses activation.
        if event_is_skippable_sibling and self._deactivated_windows and event.detail1:
            if AXUtilities.find_ancestor_inclusive(
                event.source, lambda obj: obj in self._deactivated_windows
            ):
                tokens = ["EVENT MANAGER: Ignoring", event, "because its window lost activation"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

        def is_same(x: Atspi.Event) -> bool:
            return (
                x.type == event_type
                and x.source == event.source
                and x.detail1 == event.detail1
                and x.detail2 == event.detail2
                and x.any_data == event.any_data
            )

        def obsoletes_if_same_type_in_sibling(x: Atspi.Event) -> bool:
            if not event_is_skippable_sibling:
                return False
            if (
                x.type != event_type
                or x.detail1 != event.detail1
                or x.detail2 != event.detail2
                or x.any_data != event.any_data
            ):
                return False
            return AXObject.get_parent(x.source) == AXObject.get_parent(event.source)

        def obsoletes_window_event(x: Atspi.Event) -> bool:
            if not event_is_window:
                return False
            if x.source != event.source:
                return False
            return x.type.startswith(EventManager._SKIPPABLE_WINDOW_PREFIXES)

        with self._event_queue.mutex:
            try:
                events = list(reversed(self._event_queue.queue))
            except queue.Empty as error:
                tokens = ["EVENT MANAGER: Exception in _is_obsolete:", error]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                events = []

        for _priority, _counter, e, _script in events:
            if e == event:
                return False
            if is_same(e):
                tokens = ["EVENT MANAGER:", event, "obsoleted by", e, "more recent duplicate"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            if obsoletes_if_same_type_in_sibling(e):
                tokens = [
                    "EVENT MANAGER:",
                    event,
                    "obsoleted by",
                    e,
                    "more recent event of same type from sibling",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            if obsoletes_window_event(e):
                tokens = [
                    "EVENT MANAGER:",
                    event,
                    "obsoleted by",
                    e,
                    "more recent window (de)activation event",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

        return False

    def _ignore_by_role(
        self, event: Atspi.Event, source: Atspi.Accessible, role: Atspi.Role, *, event_type: str
    ) -> bool | None:
        """Returns True/False if the source role determines ignore, or None if inconclusive."""

        # gnome-shell fires "focused" events spuriously after the Alt+Tab switcher
        # is used and something else has claimed focus.
        if AXUtilities.is_window(source, role) and "focused" in event_type:
            tokens = ["EVENT MANAGER: Ignoring", event_type, "based on type and role"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if AXUtilities.is_frame(source, role):
            app = AXUtilities.get_application(source)
            ignore = AXUtilities.is_mutter_x11_frames(app)
            prefix = "Ignoring" if ignore else "Not ignoring"
            reason = "application" if ignore else "role"
            tokens = ["EVENT MANAGER:", prefix, event_type, "based on", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return ignore

        # Events from the text role are typically something we want to handle.
        # One exception is a huge text insertion.
        if AXUtilities.is_text(source, role):
            if event_type.startswith("object:text-changed:insert") and event.detail2 > 5000:
                tokens = ["EVENT_MANAGER: Ignoring", event_type, "due to size of inserted text"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            if not event_type.startswith("object:text-caret-moved"):
                tokens = ["EVENT_MANAGER: Not ignoring", event_type, "due to role"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        if AXUtilities.is_notification(source, role) or AXUtilities.is_alert(source, role):
            tokens = ["EVENT_MANAGER: Not ignoring", event_type, "due to role"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        return None

    def _ignore_by_focus_state(
        self,
        event: Atspi.Event,
        focus: Atspi.Accessible | None,
        role: Atspi.Role,
        *,
        source: Atspi.Accessible,
        event_type: str,
    ) -> bool | None:
        """Returns False if focus/state means we should not ignore, or None if inconclusive."""

        source_has_focus = focus == source
        if source_has_focus or focus == event.any_data:
            reason = "source" if source_has_focus else "any_data"
            tokens = [
                "EVENT_MANAGER: Not ignoring",
                event_type,
                "due to",
                reason,
                "being locus of focus",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        source_states = AXObject.get_state_set(source)
        if AXUtilities.is_selected(source, source_states):
            tokens = ["EVENT_MANAGER: Not ignoring", event_type, "due to source being selected"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        # We see an unbelievable number of active-descendant-changed and selection changed
        # from Caja when the user navigates from one giant folder to another. We need the
        # spam filtering below to catch this bad behavior coming from a focused object, so
        # only return early here if the focused object doesn't manage descendants, or the
        # event is not a focus claim.
        if AXUtilities.is_focused(source, source_states):
            if not AXUtilities.manages_descendants(source, source_states) or (
                event_type.startswith("object:state-changed:focused") and event.detail1
            ):
                tokens = ["EVENT_MANAGER: Not ignoring", event_type, "due to source being focused"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        if event_type.startswith("object:text-changed:insert") and AXUtilities.has_live_region_role(
            source, role
        ):
            live = AXObject.get_attribute(source, "live")
            if live and live != "off":
                tokens = [
                    "EVENT_MANAGER: Not ignoring",
                    event_type,
                    "due to source being live region",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        return None

    def _ignore_by_spam_filter(self, event: Atspi.Event) -> bool | None:
        """Returns True if the event is spam, or None if inconclusive."""

        event_type = event.type
        # Let the queue discard older busy events in favor of the latest state.
        if event_type == "object:state-changed:busy":
            return None

        last_app_hash, last_source_hash, last_time = self._event_history.get(
            event_type, (None, None, 0)
        )
        source = event.source
        app = AXUtilities.get_application(source)
        app_hash = hash(app)
        source_hash = hash(source)
        now = time.monotonic()
        ignore = last_app_hash == app_hash and now - last_time < 0.1
        if ignore and event_type in ("object:text-selection-changed", "object:text-caret-moved"):
            # Another selection keystroke can move the caret into a different object.
            ignore = not input_event_manager.get_manager().last_event_was_caret_selection(
                since=last_time
            )
        if ignore and event_type == "object:selection-changed" and last_source_hash != source_hash:
            ignore = not AXUtilities.is_focused(source)
        if ignore and event_type == "object:active-descendant-changed":
            ignore = last_source_hash != source_hash
        self._event_history[event_type] = app_hash, source_hash, now
        if ignore:
            # A focus loss still renders a queued focus gain for the same object obsolete.
            if event_type == "object:state-changed:focused" and not event.detail1:
                key = (event_type, source_hash)
                with self._gidle_lock:
                    if key in self._latest_event:
                        self._latest_event[key] = next(self._counter)
            tokens = [
                "EVENT_MANAGER: Ignoring",
                event_type,
                "due to multiple instances in short time",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if AXUtilities.is_mutter_x11_frames(app):
            tokens = ["EVENT MANAGER: Ignoring", event_type, "based on application"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        return None

    def _ignore_children_changed(
        self,
        event: Atspi.Event,
        event_type: str,
        focus: Atspi.Accessible | None,
    ) -> bool | None:
        """Returns True/False for children-changed events, or None if not applicable."""

        if not event_type.startswith("object:children-changed"):
            return None

        if "remove" in event_type:
            if focus and AXObject.is_dead(focus):
                return False
            if event.source == AXUtilities.get_desktop():
                return False

        child = event.any_data
        if child is None or AXObject.is_dead(child):
            tokens = ["EVENT_MANAGER: Ignoring", event_type, "due to null/dead event.any_data"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True
        if AXUtilities.is_menu_related(child) or AXUtilities.is_image(child):
            tokens = ["EVENT_MANAGER: Ignoring", event_type, "due to role of event.any_data"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        script = script_manager.get_manager().get_active_script()
        if script is None or script.app != AXUtilities.get_application(event.source):
            reason = (
                "there is no active script" if script is None else "event is not from active app"
            )
            tokens = ["EVENT MANAGER: Ignoring", event_type, "because", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        return None

    @staticmethod
    def _ignore_property_change(event_type: str, role: Atspi.Role) -> bool | None:
        """Returns True/False for property-change events, or None if not applicable."""

        if not event_type.startswith("object:property-change"):
            return None

        if "name" in event_type:
            if role in EventManager._IGNORE_NAME_CHANGE_ROLES:
                tokens = ["EVENT MANAGER: Ignoring", event_type, "due to role of unfocused source"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False
        if "value" in event_type:
            if role in [Atspi.Role.SPLIT_PANE, Atspi.Role.SCROLL_BAR]:
                tokens = ["EVENT MANAGER: Ignoring", event_type, "due to role of unfocused source"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False

        return None

    @staticmethod
    def _ignore_state_changed(event: Atspi.Event, event_type: str, role: Atspi.Role) -> bool | None:
        """Returns True to ignore a state change, or None to continue filtering."""

        if not event_type.startswith("object:state-changed"):
            return None

        if event_type.endswith("system"):
            if role in EventManager._IGNORE_SYSTEM_CHANGE_ROLES:
                tokens = ["EVENT MANAGER: Ignoring", event_type, "based on role"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True

        return EventManager._ignore_state_changed_subtype(event, event_type, role)

    @staticmethod
    def _ignore_state_changed_subtype(
        event: Atspi.Event,
        event_type: str,
        role: int,
    ) -> bool | None:
        """Returns True to ignore a state-change subtype, or None to continue filtering."""

        ignore: bool | None = None
        reason = ""
        if "checked" in event_type:
            ignore = not AXUtilities.is_showing(event.source)
            reason = "unfocused, non-showing source"
        elif "selected" in event_type:
            ignore = not event.detail1 and role == Atspi.Role.BUTTON
            reason = "role of source and detail1"
        elif "sensitive" in event_type:
            ignore = role not in [Atspi.Role.TEXT, Atspi.Role.ENTRY]
            reason = "role of unfocused source"
        elif "showing" in event_type:
            ignore = role not in EventManager._SHOWING_CHANGED_ROLES
            reason = "role"

        if not ignore:
            return None

        tokens = ["EVENT MANAGER: Ignoring", event_type, "due to", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return True

    @staticmethod
    def _ignore_active_descendant_or_selection(event: Atspi.Event, event_type: str) -> bool | None:
        """Returns True/False for active-descendant and selection events."""

        if event_type.startswith("object:active-descendant-changed"):
            child = event.any_data
            if child is None or AXUtilities.is_invalid_role(child):
                tokens = [
                    "EVENT_MANAGER: Ignoring",
                    event_type,
                    "due to null/invalid event.any_data",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False

        if event_type.startswith("object:selection-changed"):
            source = event.source
            if AXObject.is_dead(source, AXUtilities.get_application(source)):
                tokens = ["EVENT MANAGER: Ignoring", event_type, "from dead source"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False

        return None

    @staticmethod
    def _ignore_text_events(
        event: Atspi.Event,
        focus: Atspi.Accessible | None,
        role: Atspi.Role,
        *,
        event_type: str,
    ) -> bool | None:
        """Returns True/False for text caret-moved and text-changed events."""

        if event_type.startswith("object:text-caret-moved"):
            if role == Atspi.Role.LABEL:
                tokens = ["EVENT MANAGER: Ignoring", event_type, "due to role of unfocused source"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False

        if event_type.startswith("object:text-changed"):
            if "insert" in event_type and event.detail2 > 1000:
                tokens = ["EVENT MANAGER: Ignoring", event_type, "due to inserted text size"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            if event_type.endswith("system") and AXUtilities.is_selectable(focus):
                tokens = ["EVENT MANAGER: Ignoring because", event_type, "is suspected spam"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return True
            return False

        return None

    def _ignore(self, event: Atspi.Event) -> bool:
        """Returns True if this event should be ignored."""

        debug.print_message(debug.LEVEL_INFO, "")
        tokens = ["EVENT MANAGER:", event]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        event_type = event.type
        if event_type.startswith("window"):
            return AXUtilities.is_mutter_x11_frames(event.sender)

        if event_type.startswith("mouse:button"):
            return False

        if not self._active or self._paused:
            msg = "EVENT MANAGER: Ignoring because manager is not active or queueing is paused"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        source = event.source
        role = AXObject.get_role(source)
        if (result := self._ignore_by_role(event, source, role, event_type=event_type)) is not None:
            return result

        focus = focus_manager.get_manager().get_locus_of_focus()
        if (
            result := self._ignore_by_focus_state(
                event, focus, role, source=source, event_type=event_type
            )
        ) is not None:
            return result
        if (result := self._ignore_property_change(event_type, role)) is not None:
            return result
        if (result := self._ignore_state_changed(event, event_type, role)) is not None:
            return result
        if (result := self._ignore_by_spam_filter(event)) is not None:
            return result
        if (result := self._ignore_active_descendant_or_selection(event, event_type)) is not None:
            return result
        if (result := self._ignore_children_changed(event, event_type, focus)) is not None:
            return result
        if (
            result := self._ignore_text_events(event, focus, role, event_type=event_type)
        ) is not None:
            return result

        return False

    def _queue_println(
        self,
        event: input_event.InputEvent | Atspi.Event,
        *,
        is_enqueue: bool = True,
    ) -> None:
        """Convenience method to output queue-related debugging info."""

        if debug.debugLevel > debug.LEVEL_INFO:
            return

        tokens = []
        if isinstance(event, input_event.KeyboardEvent):
            tokens.extend([event.keyval_name, event.hw_code])
        elif isinstance(event, input_event.BrailleEvent):
            tokens.append(event.event)
        else:
            tokens.append(event)

        if is_enqueue:
            tokens[0:0] = ["EVENT MANAGER: Queueing"]
        else:
            tokens[0:0] = ["EVENT MANAGER: Dequeueing"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _enqueue_object_event(self, e: Atspi.Event) -> None:
        """Callback for Atspi object events."""

        event_type = e.type
        if event_type.startswith(
            (
                "object:text-changed",
                "object:text-attributes-changed",
                "object:children-changed",
                "object:state-changed:defunct",
                "object:state-changed:focused",
            )
        ):
            braille.clear_cache()

        if event_type.startswith(("object:text-changed:insert", "object:text-changed:delete")):
            generator.Generator.clear_cached_text(e.source)

        # If we are enqueuing events, we're not dead and should not be killed
        # and restarted by systemd.
        if self._event_queue.qsize() > 75 and systemd.get_manager().is_systemd_managed():
            systemd.get_manager().notify_alive("Event queue size > 75")

        if self._ignore(e):
            return

        source = e.source
        self._queue_println(e)
        app = AXUtilities.get_application(source)
        tokens = ["EVENT MANAGER: App for event source is", app]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if AXObject.check_hung(source, app):
            tokens = ["EVENT MANAGER: Dropping", e, "from hung source or app"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        script = script_manager.get_manager().get_script(app, source)

        priority = self._get_priority(e)
        with self._gidle_lock:
            counter = next(self._counter)
            self._event_queue.put((priority, counter, e, script))
            key = (script, event_type)
            if key not in self._pending_events:
                self._pending_events[key] = {}
            self._pending_events[key][counter] = e
            if event_type.startswith(EventManager._SKIPPABLE_SAME_TYPE_PREFIXES):
                self._latest_event[(event_type, hash(source))] = counter
                if event_type == "window:deactivate":
                    self._deactivated_windows.add(source)
                elif self._deactivated_windows and (
                    event_type == "window:activate"
                    or (event_type == "object:state-changed:active" and e.detail1)
                ):
                    self._deactivated_windows.discard(source)
            if not self._gidle_id:
                self._gidle_id = GLib.idle_add(self._dequeue_object_event)
        tokens = ["EVENT MANAGER: Queued", e, "priority:", priority.name, ", counter:", counter]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def get_queued_event(self, script: default.Script, event_type: str) -> Atspi.Event | None:
        """Returns the most recently queued event of this type still pending for script."""

        with self._gidle_lock:
            pending = self._pending_events.get((script, event_type))
            return next(reversed(pending.values())) if pending else None

    def _on_no_focus(self) -> bool:
        if not focus_manager.get_manager().focus_and_window_are_unknown():
            return False

        # A window can lose activation before its script accepts it as the active window.
        manager = script_manager.get_manager()
        script = manager.get_active_script()
        if script is None or (script.app is not None and not manager.is_sleep_mode_active()):
            manager.set_active_script(manager.get_default_script(), "No focus")
            braille_presenter.get_presenter().disable_braille()

        return False

    def _dequeue_object_event(self) -> bool:
        """Handles all object events destined for scripts."""

        try:
            with self._gidle_lock:
                priority, counter, event, script = self._event_queue.get_nowait()
                event_type = event.type
                key = (script, event_type)
                pending = self._pending_events[key]
                del pending[counter]
                if not pending:
                    del self._pending_events[key]
            self._queue_println(event, is_enqueue=False)
            tokens = [
                "EVENT MANAGER: Dequeued",
                event,
                "priority:",
                priority.name,
                ", counter:",
                counter,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            event_name = event_type.upper()
            start_time = time.monotonic()
            tokens = [
                "\nvvvvv START ",
                priority.name,
                "-PRIORITY OBJECT EVENT",
                event_name,
                "(queue size:",
                self._event_queue.qsize(),
                ") vvvvv",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=False)
            self._process_object_event(event, counter)
            tokens = [
                "TOTAL PROCESSING TIME:",
                round(time.monotonic() - start_time, 4),
                "\n^^^^^ FINISHED ",
                priority.name,
                "-PRIORITY OBJECT EVENT",
                event_name,
                "^^^^^\n",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=False)
        except queue.Empty:
            msg = "EVENT MANAGER: Attempted dequeue, but the event queue is empty"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        except Exception:  # pylint: disable=broad-except
            with self._gidle_lock:
                self._gidle_id = GLib.idle_add(self._dequeue_object_event)
            raise

        with self._gidle_lock:
            rerun = not self._event_queue.empty()
            if not rerun:
                self._latest_event.clear()
                self._deactivated_windows.clear()
                self._gidle_id = 0

        if not rerun:
            braille.clear_cache()
            # Give the next window's activation and focus events a chance to arrive first.
            if focus_manager.get_manager().focus_and_window_are_unknown():
                GLib.idle_add(self._on_no_focus, priority=GLib.PRIORITY_LOW)
        return rerun

    def register_event_observer(
        self,
        event_type: str,
        callback: Callable[[Atspi.Event], None],
        *,
        app: Atspi.Accessible | None = None,
    ) -> None:
        """Registers an AT-SPI callback globally or for the given application."""

        key = (callback, app)
        registration = self._event_observers.get(key)
        if registration is None:
            listener = Atspi.EventListener.new(callback)
            event_types: set[str] = set()
        else:
            listener, event_types = registration
            if event_type in event_types:
                return

        if app is None:
            registered = listener.register(event_type)
        else:
            registered = listener.register_with_app(event_type, app=app)
        if not registered:
            raise RuntimeError(f"Could not register AT-SPI event type {event_type}")
        event_types.add(event_type)
        self._event_observers[key] = listener, event_types

    def deregister_event_observer(
        self, callback: Callable[[Atspi.Event], None], *, app: Atspi.Accessible | None = None
    ) -> None:
        """Deregisters the callback's event types for the given scope."""

        registration = self._event_observers.pop((callback, app), None)
        if registration is not None:
            listener, event_types = registration
            for event_type in event_types:
                self._deregister_event_type(listener, event_type)

    @staticmethod
    def _deregister_event_type(listener: Atspi.EventListener, event_type: str) -> None:
        try:
            listener.deregister(event_type)
        except GLib.GError as error:
            tokens = ["EVENT MANAGER: Exception deregistering event type", event_type, error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def register_script_event_type(self, event_type: str) -> None:
        """Registers an AT-SPI event type for scripts on the first request."""

        tokens = ["EVENT MANAGER: registering script event type:", event_type]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if event_type in self._script_event_type_counts:
            self._script_event_type_counts[event_type] += 1
        else:
            self._listener.register(event_type)
            self._script_event_type_counts[event_type] = 1

    def deregister_script_event_type(self, event_type: str) -> None:
        """Deregisters an AT-SPI event type for scripts when the last request is released."""

        tokens = ["EVENT MANAGER: deregistering script event type:", event_type]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if event_type not in self._script_event_type_counts:
            return

        self._script_event_type_counts[event_type] -= 1
        if self._script_event_type_counts[event_type] == 0:
            self._deregister_event_type(self._listener, event_type)
            del self._script_event_type_counts[event_type]

    def register_script_event_types(self, script: default.Script) -> None:
        """Registers the AT-SPI event types handled by the script."""

        tokens = ["EVENT MANAGER: Registering event types for:", script]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        for event_type in script.get_event_callbacks():
            self.register_script_event_type(event_type)

    def deregister_script_event_types(self, script: default.Script) -> None:
        """Deregisters the AT-SPI event types handled by the script."""

        tokens = ["EVENT MANAGER: Deregistering event types for:", script]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        for event_type in script.get_event_callbacks():
            self.deregister_script_event_type(event_type)

    def _get_script_for_event(
        self,
        event: Atspi.Event,
        active_script: default.Script | None = None,
    ) -> default.Script | None:
        """Returns the script associated with event."""

        source = event.source
        if not AXObject.is_valid(source):
            msg = "EVENT MANAGER: Cannot get script for event with invalid source."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return None

        focus = focus_manager.get_manager().get_locus_of_focus()
        if AXObject.is_valid(focus) and source == focus:
            script = active_script or script_manager.get_manager().get_active_script()
            tokens = ["EVENT MANAGER: Script for event from locus of focus is", script]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return script

        if event.type.startswith("mouse:"):
            mouse_event = input_event.MouseButtonEvent(event)
            script = script_manager.get_manager().get_script(mouse_event.app, mouse_event.window)
            tokens = ["EVENT MANAGER: Script for event is", script]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return script

        script = None
        app = AXUtilities.get_application(source)
        if AXUtilities.is_defunct(app):
            tokens = ["EVENT MANAGER:", app, "is defunct. Cannot get script for event."]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return None

        tokens = ["EVENT MANAGER: Getting script for event for", app, source]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        script = script_manager.get_manager().get_script(app, source)
        tokens = ["EVENT MANAGER: Script for event is", script]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return script

    def _get_script_activation_decision(
        self,
        event: Atspi.Event,
        script: default.Script | None = None,
    ) -> tuple[bool, str]:
        """Returns whether to activate the script for this event and the reason."""

        source = event.source
        if not source:
            return False, "event.source? What event.source??"

        if not script:
            script = self._get_script_for_event(event)
            if not script:
                return False, "There is no script for this event."

        app = AXUtilities.get_application(source)
        if app and not AXUtilities.is_application_in_desktop(app):
            return False, "The application is unknown to AT-SPI2"

        if not script.is_activatable_event(event):
            return False, "The script says not to activate for this event."

        if script.force_script_activation(event):
            return True, "The script insists it should be activated for this event."

        return self._get_activation_decision_for_event_type(event)

    @staticmethod
    def _get_activation_decision_for_event_type(event: Atspi.Event) -> tuple[bool, str]:
        """Returns whether this event type warrants script activation and the reason."""

        event_type = event.type

        window_activation = event_type.startswith("window:activate")
        if event_type.startswith("object:state-changed:active") and event.detail1:
            role = AXObject.get_role(event.source)
            window_activation = AXUtilities.is_frame(
                event.source, role
            ) or AXUtilities.is_dialog_or_alert(event.source, role)
        if window_activation:
            window = focus_manager.get_manager().get_active_window()
            is_new = event.source != window
            # Don't activate a script for a window activation it will ignore.
            if is_new and window is not None and not AXUtilities.can_be_active_window(event.source):
                return False, "Window cannot be active"
            reason = (
                "Window activation" if is_new else "Window activation for already-active window"
            )
            return is_new, reason

        if event_type.startswith("object:state-changed:focused") and event.detail1:
            return True, "Event source claimed focus."

        if (
            event_type.startswith("object:state-changed:selected")
            and event.detail1
            and AXUtilities.is_menu(event.source)
            and AXUtilities.is_focusable(event.source)
        ):
            return True, "Selection change in focused menu"

        # This condition appears with gnome-screensaver-dialog. See bug 530368.
        if (
            event_type.startswith("object:state-changed:showing")
            and AXUtilities.is_panel(event.source)
            and AXUtilities.is_modal(event.source)
        ):
            return True, "Modal panel is showing."

        return False, "No reason found to activate a different script."

    def _should_process_event(
        self,
        event: Atspi.Event,
        event_script: default.Script,
        active_script: default.Script | None,
    ) -> bool:
        """Returns True if this event should be processed."""

        if event_script == active_script:
            tokens = ["EVENT MANAGER: Processing", event.type, ": script for event is active"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if event_script.present_if_inactive:
            tokens = [
                "EVENT MANAGER: Processing",
                event.type,
                ": script handles events when inactive",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if "accessible-value" in event.type and AXUtilities.is_progress_bar(event.source):
            tokens = ["EVENT MANAGER: Processing", event.type, ": source is progress bar"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        tokens = ["EVENT MANAGER: Not processing", event.type, "due to lack of reason"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return False

    @staticmethod
    def _handle_early_event_processing(event: Atspi.Event) -> bool:
        """Handles early event processing. Returns True if the event was fully handled."""

        script_mgr = script_manager.get_manager()
        focus_mgr = focus_manager.get_manager()

        source = event.source
        event_type = event.type
        if (
            event_type.startswith("object:children-changed:remove")
            and source == AXUtilities.get_desktop()
        ):
            script_mgr.reclaim_scripts()
            return True

        app = AXUtilities.get_application(source)
        if AXObject.is_dead(source, app) or AXUtilities.is_defunct(source):
            if (
                event_type.startswith("window:activate")
                and AXObject.object_is_known_dead(source)
                and AXObject.revalidate_if_known_dead(source)
            ):
                app = AXUtilities.get_application(source)
                if not AXObject.is_dead(source, app) and not AXUtilities.is_defunct(source):
                    return False

            tokens = ["EVENT MANAGER: Ignoring defunct object:", source]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            if event_type.startswith("window:de") and focus_mgr.get_active_window() == source:
                focus_mgr.clear_state("Active window is dead or defunct")
                script_mgr.set_active_script(None, "Active window is dead or defunct")
            return True

        if event_type.startswith("window:") and event_type.endswith("destroy"):
            script_mgr.reclaim_scripts()

        if AXUtilities.is_iconified(source):
            tokens = ["EVENT MANAGER: Ignoring iconified object:", source]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        return False

    @staticmethod
    def _find_event_callback(
        script: default.Script, event_type: str
    ) -> Callable[[Atspi.Event], bool] | None:
        """Returns the script callback for the given AT-SPI event type, or None."""

        callbacks = script.get_event_callbacks()
        callback = callbacks.get(event_type)
        if callback is not None:
            return callback

        # Some event types have an additional suffix such as "system".
        for key, value in callbacks.items():
            if event_type.startswith(key):
                return value

        return None

    def _process_object_event(self, event: Atspi.Event, counter: int = -1) -> None:
        """Handles all object events destined for scripts."""

        if self._is_obsolete(event, counter):
            return
        if self._handle_early_event_processing(event):
            return

        if debug.debugLevel <= debug.LEVEL_INFO:
            # The details are still one string. They become tokens when the debug value tree
            # can carry them.
            tokens: list[str | bool] = [AXUtilitiesDebugging.object_event_details_as_string(event)]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        script_mgr = script_manager.get_manager()
        active_script = script_mgr.get_active_script()
        script = self._get_script_for_event(event, active_script)
        if not script:
            msg = "ERROR: Could not get script for event"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return

        if script != active_script:
            set_new_active_script, reason = self._get_script_activation_decision(event, script)
            tokens = [
                "EVENT MANAGER: Change active script:",
                set_new_active_script,
                "(",
                reason,
                ")",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            if set_new_active_script:
                script_mgr.set_active_script(script, reason)
                active_script = script

        if not self._should_process_event(event, script, active_script):
            return

        event_type = event.type
        callback = self._find_event_callback(script, event_type)
        if callback is None:
            tokens = ["EVENT MANAGER: No script callback for event type", event_type]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        focus_gain = event_type == "object:state-changed:focused" and event.detail1
        # A focus loss can arrive while we are processing the focus gain.
        if focus_gain:
            latest = self._latest_event.get((event_type, hash(event.source)), -1)
            if 0 <= counter < latest:
                return

        callback(event)
        if focus_gain:
            self._last_focus_gain = counter


_manager: EventManager = EventManager()


def get_manager() -> EventManager:
    """Returns the Event Manager singleton."""
    return _manager
