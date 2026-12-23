# Orca
#
# Copyright 2004-2009 Sun Microsystems Inc.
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

"""Provides live region support."""

from __future__ import annotations

import copy
import enum
import heapq
import time
from typing import TYPE_CHECKING

from gi.repository import GLib

from . import (
    debug,
    focus_manager,
    gsettings_registry,
    guilabels,
    input_event,
    live_region_presenter_command_definitions,
    messages,
    presentation_manager,
    script_manager,
)
from .ax_object import AXObject
from .ax_utilities import AXUtilities
from .enums import CaretSetReason
from .extension import Extension
from .live_region_presenter_settings import LiveRegionSettings

if TYPE_CHECKING:
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from .command import Command
    from .scripts import default


class LivePoliteness(enum.Enum):
    """Live region politeness levels."""

    ASSERTIVE = (0, "assertive")
    POLITE = (1, "polite")
    OFF = (2, "off")

    def __init__(self, priority: int, name_str: str) -> None:
        self._priority = priority
        self._name_str = name_str

    def get_priority(self) -> int:
        """Returns the queue priority of this politeness level."""

        return self._priority

    def from_string(self, value: str | None) -> LivePoliteness:
        """Convert string to LivePoliteness enum."""

        for member in LivePoliteness:
            if member.get_name() == value:
                return member
        return LivePoliteness.OFF

    def get_name(self) -> str:
        """Convert LivePoliteness enum to string."""

        return self._name_str


class LiveRegionMessage:
    """Represents a live region message in the queue."""

    def __init__(
        self,
        text: str,
        politeness: LivePoliteness,
        obj: Atspi.Accessible,
        *,
        timestamp: float | None = None,
    ) -> None:
        self._text = text
        self._politeness = politeness
        self._obj = obj
        self._timestamp = timestamp if timestamp is not None else time.monotonic()

    @property
    def text(self) -> str:
        """Returns the text of the message."""

        return self._text

    @property
    def timestamp(self) -> float:
        """Returns the monotonic time the message was created."""

        return self._timestamp

    def get_object(self) -> Atspi.Accessible:
        """Returns the live region associated with the message."""

        return self._obj

    def get_priority(self) -> int:
        """Returns the priority of the message in the queue."""

        return self._politeness.get_priority()

    def __lt__(self, other: LiveRegionMessage) -> bool:
        """Compare messages for priority queue ordering."""

        # ASSERTIVE=0 before POLITE=1
        if self._politeness != other._politeness:
            return self._politeness.get_priority() < other._politeness.get_priority()

        # Older before newer
        return self._timestamp < other._timestamp

    def is_duplicate_of(self, other: LiveRegionMessage | None) -> bool:
        """Check if this message is a duplicate of another based on text and time."""

        if other is None:
            return False
        if self._text != other.text:
            return False
        time_delta = self._timestamp - other.timestamp
        return time_delta <= 0.25


class LiveRegionMessageQueue:
    """Holds the prioritized queue of live region messages."""

    # Seconds a message is held in the queue before it is discarded.
    MSG_KEEPALIVE_TIME = 45

    def __init__(self, max_size: int) -> None:
        self._heap: list[LiveRegionMessage] = []
        self._max_size = max_size

    def enqueue(self, message: LiveRegionMessage) -> None:
        """Add a new element to the queue according to priority and timestamp."""

        heapq.heappush(self._heap, message)

        if len(self._heap) > self._max_size:
            self._heap.sort()
            self._heap.pop()
            heapq.heapify(self._heap)

    def dequeue(self) -> LiveRegionMessage | None:
        """Get the highest priority element from the queue."""

        if not self._heap:
            return None

        return heapq.heappop(self._heap)

    def clear(self) -> None:
        """Clear the queue."""

        self._heap.clear()

    def purge_by_keep_alive(self) -> None:
        """Purge items from the queue that are older than the keepalive time."""

        current_time = time.monotonic()

        self._heap = [
            msg for msg in self._heap if msg.timestamp + self.MSG_KEEPALIVE_TIME > current_time
        ]
        heapq.heapify(self._heap)

    def purge_by_priority(self, priority: LivePoliteness) -> None:
        """Purge items from the queue that have a lower than or equal priority to priority."""

        threshold = priority.get_priority()
        self._heap = [msg for msg in self._heap if msg.get_priority() < threshold]
        heapq.heapify(self._heap)

    def __len__(self) -> int:
        """Return the length of the queue."""
        return len(self._heap)


@gsettings_registry.get_registry().gsettings_schema(
    "org.gnome.Orca.LiveRegions",
    name="live-regions",
)
class LiveRegionPresenter(Extension):
    """Presents live region announcements."""

    _SCHEMA = "live-regions"

    def _get_setting(self, key: str, *, default: bool) -> bool:
        """Returns the dconf value for key, or default if not in dconf."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            key,
            "b",
            default=default,
        )

    # Maximum size for message queue and cache
    QUEUE_SIZE = 9

    GROUP_LABEL = guilabels.KB_GROUP_LIVE_REGIONS

    def __init__(self) -> None:
        self._msg_queue = LiveRegionMessageQueue(max_size=self.QUEUE_SIZE)

        self._msg_cache: list[str] = []
        self._politeness_overrides: dict[int, LivePoliteness] = {}
        self._restore_overrides: dict[int, LivePoliteness] = {}

        self._deferred_containers: list[Atspi.Accessible] = []
        self._last_presented_message: LiveRegionMessage | None = None
        self._monitoring: bool = True
        # Use QUEUE_SIZE as sentinel to indicate "not yet navigating"
        self._current_index: int = self.QUEUE_SIZE
        super().__init__()

    def _get_commands(self) -> list[Command]:
        return live_region_presenter_command_definitions.get_commands(self)

    def reset(self) -> None:
        """Reset the live region presenter."""

        self._politeness_overrides = {}
        self._deferred_containers = []

    def handle_event(self, script: default.Script, event: Atspi.Event) -> None:
        """Handles a live region event."""

        if not self.is_presentable_live_region_event(script, event):
            return

        if self._defer_until_not_busy(event.source):
            return

        container = self._take_deferred_container(event.source)
        if container is not None and self._present_container(script, container):
            return

        politeness = self._get_live_event_type(event.source)
        if politeness == LivePoliteness.OFF:
            return

        text = self._get_message(event)
        if not text:
            return

        self._enqueue_message(text, politeness, event.source)

    def handle_busy_changed(self, script: default.Script, event: Atspi.Event) -> None:
        """Presents the live region update which was deferred while event.source was busy."""

        if event.detail1:
            return

        if (container := self._take_deferred_container(event.source)) is not None:
            self._present_container(script, container)

    def _defer_until_not_busy(self, obj: Atspi.Accessible) -> bool:
        """Returns True if obj's live region is busy, deferring its update until it is not."""

        attrs = AXObject.get_attributes_dict(obj, use_cache=False)
        if attrs.get("container-busy") != "true":
            return False

        container = AXUtilities.find_ancestor_inclusive(obj, AXUtilities.is_busy)
        if container is None:
            tokens = ["LIVE REGION PRESENTER: Could not find busy container for", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        if container not in self._deferred_containers:
            self._deferred_containers.append(container)

        tokens = ["LIVE REGION PRESENTER: Deferring update until", container, "is not busy"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return True

    def _take_deferred_container(self, obj: Atspi.Accessible) -> Atspi.Accessible | None:
        """Returns and forgets the deferred container of obj, if there is one."""

        for container in self._deferred_containers:
            if AXUtilities.is_ancestor(obj, container, inclusive=True):
                self._deferred_containers.remove(container)
                return container

        return None

    def _present_container(self, script: default.Script, container: Atspi.Accessible) -> bool:
        """Returns True after presenting the update of a live region which is no longer busy."""

        politeness = self._get_live_event_type(container)
        if politeness == LivePoliteness.OFF:
            return True

        text = self._add_name_to_content(container, AXUtilities.expand_eocs(container))
        if not text:
            tokens = ["LIVE REGION PRESENTER: Could not get deferred update from", container]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        tokens = ["LIVE REGION PRESENTER: Presenting deferred update from", container]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._enqueue_message(text, politeness, container)
        return True

    def _enqueue_message(
        self,
        text: str,
        politeness: LivePoliteness,
        obj: Atspi.Accessible,
    ) -> None:
        """Queues text for presentation unless it duplicates the previous message."""

        if politeness == LivePoliteness.ASSERTIVE:
            self._msg_queue.purge_by_priority(LivePoliteness.POLITE)

        message = LiveRegionMessage(text=text, politeness=politeness, obj=obj)

        # Check for duplicate and update tracking.
        if message.is_duplicate_of(self._last_presented_message):
            tokens = ["LIVE REGION PRESENTER: Ignoring duplicate message:", text]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        self._last_presented_message = message

        if len(self._msg_queue) == 0:
            GLib.timeout_add(100, self._pump_messages)

        self._msg_queue.enqueue(message)

    def is_presentable_live_region_event(self, script: default.Script, event: Atspi.Event) -> bool:
        """Returns whether the given event is a presentable live region event."""

        # Live regions were invented to work with web content. At the time the ARIA working group
        # invented them, they failed to ask for the creation of ATK/AT-SPI API that would make it
        # possible to distinguish live region events from DOM mutations. This, combined with what
        # is stated in the Core-AAM, means that user agents are firing both children changed and
        # text changed events which can cause us to double-present live region messages. Based on
        # testing of various user agents, we sometimes do not receive children changed events, but
        # do receive text changed events. Therefore we only pay attention to the latter here.
        # TODO - JD: Now that we have the "notification" event in AT-SPI, handle that here is well.
        if not event.type.startswith("object:text-changed:insert"):
            tokens = ["LIVE REGION PRESENTER: Ignoring event of type", event.type]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        if not self.get_is_enabled():
            msg = "LIVE REGION PRESENTER: Live region presenter is not enabled."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not AXUtilities.is_live_region(event.source):
            msg = "LIVE REGION PRESENTER: Event is not from a live region."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        this_doc = script.utilities.get_top_level_document_for_object(event.source)
        if this_doc is None:
            active_window = focus_manager.get_manager().get_active_window()
            if active_window is not None:
                window = script.utilities.top_level_object(event.source)
                if window is not None and window != active_window:
                    msg = "LIVE REGION PRESENTER: Ignoring event from an inactive window."
                    debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                    return False
        elif not self.get_present_live_region_from_inactive_tab():
            active_doc = script.utilities.active_document()
            if active_doc and this_doc != active_doc:
                tokens = [
                    "LIVE REGION PRESENTER: Event from",
                    this_doc,
                    "but active document is",
                    active_doc,
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

        alert = AXUtilities.find_ancestor(event.source, AXUtilities.is_aria_alert)
        if alert and AXUtilities.get_focused_object(alert) == event.source:
            msg = "LIVE REGION PRESENTER: Focused source will be presented as part of alert"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        return True

    def _pump_messages(self) -> bool:
        """Presents queued messages."""

        if len(self._msg_queue) > 0:
            debug.print_message(debug.LEVEL_INFO, "\nvvvvv PRESENT LIVE REGION MESSAGE vvvvv")
            self._msg_queue.purge_by_keep_alive()
            message = self._msg_queue.dequeue()
            if message is None:
                return False

            text = message.text
            if self._monitoring:
                presentation_manager.get_manager().present_message(text)
            else:
                msg = "INFO: Not presenting message because monitoring is off"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

            self._cache_message(text)

        # We still want to maintain our queue if we are not monitoring.
        if not self._monitoring:
            self._msg_queue.purge_by_keep_alive()

        tokens = ["LIVE REGIONS: messages in queue:", len(self._msg_queue)]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        debug.print_message(debug.LEVEL_INFO, "^^^^^ PRESENT LIVE REGION MESSAGE ^^^^^\n")
        return len(self._msg_queue) > 0

    def advance_politeness_level(
        self,
        _script: default.Script,
        _event: input_event.InputEvent,
    ) -> bool:
        """Advance the politeness level of the given object"""

        if not self.get_is_enabled():
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_SUPPORT_DISABLED,
            )
            return False

        obj = focus_manager.get_manager().get_locus_of_focus()
        object_id = self._get_object_id(obj)
        try:
            # The current priority is either a previous override or the live property. If an
            # exception is thrown, an override for this object has never occurred or the object
            # does not have live markup. In either case, set the override to LivePoliteness.OFF.
            cur_priority = self._politeness_overrides[object_id]
        except KeyError:
            attrs = AXObject.get_attributes_dict(obj, use_cache=False)
            cur_priority = LivePoliteness.OFF.from_string(attrs.get("container-live"))

        if cur_priority == LivePoliteness.OFF:
            self._politeness_overrides[object_id] = LivePoliteness.POLITE
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_LEVEL_POLITE)
        elif cur_priority == LivePoliteness.POLITE:
            self._politeness_overrides[object_id] = LivePoliteness.ASSERTIVE
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_LEVEL_ASSERTIVE,
            )
        elif cur_priority == LivePoliteness.ASSERTIVE:
            self._politeness_overrides[object_id] = LivePoliteness.OFF
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_LEVEL_OFF)
        return True

    def go_last_live_region(
        self,
        script: default.Script,
        _event: input_event.InputEvent | None,
    ) -> bool:
        """Move to the last announced live region and speak the contents of that object."""

        if self._last_presented_message is None:
            msg = "LIVE REGION PRESENTER: No last presented live region message."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if not self.get_is_enabled():
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_SUPPORT_DISABLED,
            )
            return False

        obj = self._last_presented_message.get_object()
        script.utilities.set_caret_position(obj, 0, reason=CaretSetReason.LIVE_REGION_NAVIGATION)
        presentation_manager.get_manager().present_contents(
            script.utilities.get_object_contents_at_offset(obj, 0),
        )
        return True

    def present_previous_live_region_message(
        self,
        script: default.Script,
        _event: input_event.InputEvent | None,
    ) -> bool:
        """Presents the previous live region message."""

        if not self.get_is_enabled():
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_SUPPORT_DISABLED,
            )
            return False

        tokens = [
            "LIVE REGION PRESENTER: present_previous_live_region_message. Script:",
            script,
            "Current index:",
            self._current_index,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not self._msg_cache:
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_NO_MESSAGES)
            return True

        oldest_index = -len(self._msg_cache)
        if self._current_index == oldest_index:
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_LIST_TOP)
            message = self._msg_cache[oldest_index]
            presentation_manager.get_manager().present_message(message)
            return True

        if self._current_index >= 0:
            self._current_index = -1
        else:
            self._current_index -= 1

        message = self._msg_cache[self._current_index]
        presentation_manager.get_manager().present_message(message)
        return True

    def present_next_live_region_message(
        self,
        script: default.Script,
        _event: input_event.InputEvent | None,
    ) -> bool:
        """Presents the next live region message."""

        if not self.get_is_enabled():
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_SUPPORT_DISABLED,
            )
            return False

        tokens = [
            "LIVE REGION PRESENTER: present_next_live_region_message. Script:",
            script,
            "Current index:",
            self._current_index,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not self._msg_cache:
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_NO_MESSAGES)
            return True

        oldest_index = -len(self._msg_cache)
        if self._current_index == -1:
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_LIST_BOTTOM)
            message = self._msg_cache[-1]
            presentation_manager.get_manager().present_message(message)
            return True

        if self._current_index >= 0:
            self._current_index = -1
        elif self._current_index < oldest_index:
            self._current_index = oldest_index
        else:
            self._current_index += 1

        message = self._msg_cache[self._current_index]
        presentation_manager.get_manager().present_message(message)
        return True

    @gsettings_registry.get_registry().gsetting(
        key=LiveRegionSettings.KEY_ENABLED,
        schema="live-regions",
        gtype="b",
        default=True,
        summary="Enable live region support",
        migration_key="enableLiveRegions",
    )
    def get_is_enabled(self) -> bool:
        """Returns whether live region support is enabled."""

        return self._get_setting(LiveRegionSettings.KEY_ENABLED, default=True)

    def set_is_enabled(self, value: bool) -> bool:
        """Sets whether live region support is enabled."""

        if self.get_is_enabled() == value:
            return True

        tokens = ["LIVE REGION PRESENTER: Setting enabled to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, LiveRegionSettings.KEY_ENABLED, value
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=LiveRegionSettings.KEY_PRESENT_FROM_INACTIVE_TAB,
        schema="live-regions",
        gtype="b",
        default=False,
        summary="Present live regions from inactive tabs",
        migration_key="presentLiveRegionFromInactiveTab",
    )
    def get_present_live_region_from_inactive_tab(self) -> bool:
        """Returns whether live region messages are presented from inactive tabs."""

        return self._get_setting(LiveRegionSettings.KEY_PRESENT_FROM_INACTIVE_TAB, default=False)

    def set_present_live_region_from_inactive_tab(self, value: bool) -> bool:
        """Sets whether live region messages are presented from inactive tabs."""

        if self.get_present_live_region_from_inactive_tab() == value:
            return True

        tokens = ["LIVE REGION PRESENTER: Setting presentLiveRegionFromInactiveTab to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            LiveRegionSettings.KEY_PRESENT_FROM_INACTIVE_TAB,
            value,
        )
        return True

    def toggle_monitoring(self, _script: default.Script, _event: input_event.InputEvent) -> bool:
        """Toggles live region monitoring on and off."""

        if not self.get_is_enabled():
            self.set_is_enabled(True)
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_ENABLED)
            return True

        self.set_is_enabled(False)
        self.flush_messages()
        self._current_index = self.QUEUE_SIZE
        presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_DISABLED)
        return True

    def toggle_live_region_presentation(
        self,
        script: default.Script,
        _event: input_event.InputEvent,
    ) -> bool:
        """Toggles between presenting live regions and not presenting them."""

        if not self.get_is_enabled():
            presentation_manager.get_manager().present_message(
                messages.LIVE_REGIONS_SUPPORT_DISABLED,
            )
            return False

        document = script.utilities.active_document()

        # The user is currently monitoring live regions but now wants to
        # change all live region politeness on page to LivePoliteness.OFF.
        if self._monitoring:
            presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_ALL_OFF)
            self._msg_queue.clear()

            self._restore_overrides = copy.copy(self._politeness_overrides)
            for override in self._politeness_overrides:
                self._politeness_overrides[override] = LivePoliteness.OFF

            matches = AXUtilities.find_all_live_regions(document)
            for match in matches:
                objectid = self._get_object_id(match)
                self._politeness_overrides[objectid] = LivePoliteness.OFF

            self._monitoring = False
            return True

        self._politeness_overrides = self._restore_overrides
        self._restore_overrides = {}
        presentation_manager.get_manager().present_message(messages.LIVE_REGIONS_ALL_RESTORED)
        self._monitoring = True
        return True

    def _find_container(self, obj: Atspi.Accessible) -> Atspi.Accessible | None:
        def is_container(x: Atspi.Accessible) -> bool:
            attrs = AXObject.get_attributes_dict(x, use_cache=False)
            return bool(attrs.get("atomic"))

        container = AXUtilities.find_ancestor_inclusive(obj, is_container)
        tokens = ["LIVE REGION PRESENTER: Container for", obj, "is", container]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return container

    def _get_message(self, event: Atspi.Event) -> str | None:
        """Gets the message associated with a given live event."""

        if script_manager.get_manager().get_active_script() is None:
            return None

        attrs = AXObject.get_attributes_dict(event.source, use_cache=False)
        if attrs.get("container-atomic") != "true":
            if "\ufffc" not in event.any_data:
                content = event.any_data
            else:
                content = AXUtilities.expand_eocs(
                    event.source,
                    event.detail1,
                    event.detail1 + event.detail2,
                )
        else:
            container = self._find_container(event.source)
            content = AXUtilities.expand_eocs(container)

        return self._add_name_to_content(event.source, content)

    def _add_name_to_content(self, obj: Atspi.Accessible, content: str) -> str | None:
        """Returns content prefixed with obj's name, or obj's name if there is no content."""

        content = content.strip()
        name = AXObject.get_name(obj).strip()
        if not content:
            return name or None

        if name and name != content:
            content = f"{name}. {content}"
        return content

    def flush_messages(self) -> None:
        """Flushes the message queue."""

        self._msg_queue.clear()

    def _cache_message(self, utts: str) -> None:
        """Cache a message in our cache list of length QUEUE_SIZE"""

        self._msg_cache.append(utts)
        if len(self._msg_cache) > self.QUEUE_SIZE:
            self._msg_cache.pop(0)

    def _get_live_event_type(self, obj: Atspi.Accessible) -> LivePoliteness:
        """Returns the live politeness setting for a given object."""

        object_id = self._get_object_id(obj)
        if object_id in self._politeness_overrides:
            return self._politeness_overrides[object_id]

        attrs = AXObject.get_attributes_dict(obj, use_cache=False)
        return LivePoliteness.OFF.from_string(attrs.get("container-live"))

    def _get_object_id(self, obj: Atspi.Accessible) -> int:
        """Returns the HTML 'id' or a path to the object is an HTML id is unavailable."""

        attrs = AXObject.get_attributes_dict(obj, use_cache=False)
        return hash(attrs.get("id") or obj)


_presenter: LiveRegionPresenter = LiveRegionPresenter()


def get_presenter() -> LiveRegionPresenter:
    """Returns the Live Region Presenter singleton."""

    return _presenter
