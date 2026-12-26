# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2016-2026 Igalia, S.L.
# Copyright 2024 GNOME Foundation Inc.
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

"""Module for presenting system information"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

try:
    import psutil  # type: ignore

    _PSUTIL_AVAILABLE = True  # pylint: disable=invalid-name
except ModuleNotFoundError:
    _PSUTIL_AVAILABLE = False  # pylint: disable=invalid-name

from . import (
    ax_device_manager,
    dbus_service,
    debug,
    gsettings_registry,
    guilabels,
    input_event,
    keynames,
    messages,
    presentables,
    presentation_manager,
    system_information_presenter_command_definitions,
)
from .extension import Extension
from .system_information_presenter_preferences_grid import TimeAndDatePreferencesGrid
from .system_information_presenter_settings import DateFormat, SystemInformationSettings, TimeFormat

if TYPE_CHECKING:
    from .command import Command


if TYPE_CHECKING:
    from .scripts import default


@gsettings_registry.get_registry().gsettings_schema(
    "org.gnome.Orca.SystemInformation",
    name="system-information",
)
class SystemInformationPresenter(Extension):
    """Provides commands to present system information."""

    _SCHEMA = "system-information"

    def _get_setting(self, key: str, gtype: str, default: str) -> str:
        """Returns the dconf value for key, or default if not in dconf."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            key,
            gtype,
            default=default,
        )

    GROUP_LABEL = guilabels.KB_GROUP_SYSTEM_INFORMATION

    def _get_commands(self) -> list[Command]:
        return system_information_presenter_command_definitions.get_commands(self)

    def create_time_and_date_preferences_grid(self) -> TimeAndDatePreferencesGrid:
        """Returns the GtkGrid containing the time and date preferences UI."""

        return TimeAndDatePreferencesGrid(self)

    def get_date_format_string(self) -> str:
        """Returns the current date format string for internal use."""

        return self._get_setting(SystemInformationSettings.KEY_DATE_FORMAT, "s", "%x")

    def get_time_format_string(self) -> str:
        """Returns the current time format string for internal use."""

        return self._get_setting(SystemInformationSettings.KEY_TIME_FORMAT, "s", "%X")

    def set_date_format_string(self, value: str) -> bool:
        """Sets the date format string directly for internal use."""

        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, SystemInformationSettings.KEY_DATE_FORMAT, value
        )
        return True

    def set_time_format_string(self, value: str) -> bool:
        """Sets the time format string directly for internal use."""

        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, SystemInformationSettings.KEY_TIME_FORMAT, value
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=SystemInformationSettings.KEY_DATE_FORMAT,
        schema="system-information",
        gtype="s",
        default="%x",
        summary="Date format string",
    )
    @dbus_service.getter
    def get_date_format(self) -> str:
        """Returns the current date format name."""

        string_value = self.get_date_format_string()
        for fmt in DateFormat:
            if fmt.value == string_value:
                return fmt.string_name
        return string_value

    @dbus_service.setter
    def set_date_format(self, value: str) -> bool:
        """Sets the date format."""

        try:
            fmt = DateFormat[value.upper()]
        except KeyError:
            tokens = ["SYSTEM INFORMATION PRESENTER: Invalid date format:", value]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return False

        tokens = ["SYSTEM INFORMATION PRESENTER: Setting date format to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, SystemInformationSettings.KEY_DATE_FORMAT, fmt.value
        )
        return True

    @dbus_service.getter
    def get_available_date_formats(self) -> list[str]:
        """Returns a list of available date format names."""

        return [fmt.string_name for fmt in DateFormat]

    @gsettings_registry.get_registry().gsetting(
        key=SystemInformationSettings.KEY_TIME_FORMAT,
        schema="system-information",
        gtype="s",
        default="%X",
        summary="Time format string",
    )
    @dbus_service.getter
    def get_time_format(self) -> str:
        """Returns the current time format name."""

        string_value = self.get_time_format_string()
        for fmt in TimeFormat:
            if fmt.value == string_value:
                return fmt.string_name
        return string_value

    @dbus_service.setter
    def set_time_format(self, value: str) -> bool:
        """Sets the time format."""

        try:
            fmt = TimeFormat[value.upper()]
        except KeyError:
            tokens = ["SYSTEM INFORMATION PRESENTER: Invalid time format:", value]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return False

        tokens = ["SYSTEM INFORMATION PRESENTER: Setting time format to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, SystemInformationSettings.KEY_TIME_FORMAT, fmt.value
        )
        return True

    @dbus_service.getter
    def get_available_time_formats(self) -> list[str]:
        """Returns a list of available time format names."""

        return [fmt.string_name for fmt in TimeFormat]

    @dbus_service.command
    def present_time(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Presents the current time."""

        tokens = [
            "SYSTEM INFORMATION PRESENTER: present_time. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        time_format = self.get_time_format_string()
        presentation_manager.get_manager().present_message(
            time.strftime(time_format, time.localtime()),
        )
        return True

    @dbus_service.command
    def present_date(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Presents the current date."""

        tokens = [
            "SYSTEM INFORMATION PRESENTER: present_date. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        date_format = self.get_date_format_string()
        presentation_manager.get_manager().present_message(
            time.strftime(date_format, time.localtime()),
        )
        return True

    @dbus_service.command
    def present_battery_status(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Presents the battery status."""

        tokens = [
            "SYSTEM INFORMATION PRESENTER: present_battery_status. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        battery = psutil.sensors_battery() if _PSUTIL_AVAILABLE else None
        if battery is None:
            presentation_manager.get_manager().present_message(messages.BATTERY_STATUS_UNKNOWN)
            return True
        if battery.power_plugged:
            msg = presentables.JoinedMessage(
                (messages.BATTERY_LEVEL % battery.percent, messages.BATTERY_PLUGGED_IN_TRUE)
            )
        else:
            msg = presentables.JoinedMessage(
                (messages.BATTERY_LEVEL % battery.percent, messages.BATTERY_PLUGGED_IN_FALSE)
            )

        presentation_manager.get_manager().present_message(msg)
        return True

    @dbus_service.command
    def present_cpu_and_memory_usage(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Presents the cpu and memory usage."""

        tokens = [
            "SYSTEM INFORMATION PRESENTER: present_cpu_and_memory_usage. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not _PSUTIL_AVAILABLE:
            presentation_manager.get_manager().present_message(
                messages.CPU_AND_MEMORY_USAGE_UNKNOWN,
            )
            return True

        cpu_usage = round(psutil.cpu_percent())

        memory = psutil.virtual_memory()
        memory_percent = round(memory.percent)
        if memory.total > 1024**3:
            details = messages.MEMORY_USAGE_GB % (memory.used / (1024**3), memory.total / (1024**3))
        else:
            details = messages.MEMORY_USAGE_MB % (memory.used / (1024**2), memory.total / (1024**2))

        msg = presentables.JoinedMessage(
            (messages.CPU_AND_MEMORY_USAGE_LEVELS % (cpu_usage, memory_percent), details), ". "
        )
        presentation_manager.get_manager().present_message(msg)
        return True

    @dbus_service.command
    def present_modifier_keys_state(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Presents the state of locked modifier keys."""

        tokens = [
            "SYSTEM INFORMATION PRESENTER: present_modifier_keys_state. Script:",
            script,
            "Event:",
            event,
            "notify_user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        manager = ax_device_manager.get_manager()
        if not manager.is_active():
            presentation_manager.get_manager().present_message(
                messages.MODIFIER_KEYS_STATE_UNAVAILABLE,
            )
            return True

        locked = manager.get_locked_modifiers()
        modifiers = [
            ("Caps_Lock", Atspi.ModifierType.SHIFTLOCK),
            ("Num_Lock", Atspi.ModifierType.NUMLOCK),
        ]

        parts: list[presentables.JoinedMessage] = []
        for key_name, modifier_type in modifiers:
            bit = 1 << modifier_type
            is_locked = bool(locked & bit)
            tokens = [
                "SYSTEM INFORMATION PRESENTER:",
                key_name,
                ": modifier_type=",
                modifier_type,
                ", bit=",
                hex(bit),
                ", locked & bit=",
                hex(locked & bit),
                ", is_locked=",
                is_locked,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            localized_name = keynames.get_key_name(key_name) or key_name
            if is_locked:
                state = messages.LOCKING_KEY_STATE_ON
            else:
                state = messages.LOCKING_KEY_STATE_OFF
            parts.append(presentables.JoinedMessage((localized_name, state)))

        presentation_manager.get_manager().present_message(
            presentables.JoinedMessage(tuple(parts), ". ")
        )
        return True


_presenter = SystemInformationPresenter()


def get_presenter() -> SystemInformationPresenter:
    """Returns the system-information-presenter singleton."""

    return _presenter
