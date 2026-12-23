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

"""Wrapper for the Atspi.Value interface."""

from __future__ import annotations

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib

from . import debug
from .ax_object import AXObject
from .ax_utilities_state import AXUtilitiesState


class AXValue:
    """Wrapper for the Atspi.Value interface."""

    @staticmethod
    def get_current_value(obj: Atspi.Accessible) -> float:
        """Returns the current value of obj."""

        if not AXObject.supports_value(obj):
            return 0.0

        try:
            value = Atspi.Value.get_current_value(obj)
        except GLib.GError as error:
            tokens = ["AXValue: Exception in get_current_value:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return 0.0

        tokens = ["AXValue: Current value of", obj, "is", value]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return value

    @staticmethod
    def get_current_value_text(obj: Atspi.Accessible) -> str:
        """Returns the app-provided text-alternative for the current value of obj."""

        text = AXObject.get_dynamic_attribute(obj, "valuetext") or ""
        if text:
            tokens = ["AXValue: valuetext attribute for", obj, "is '", text, "'"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return text

        if not AXObject.supports_value(obj):
            return ""

        try:
            value = Atspi.Value.get_text(obj)
        except GLib.GError as error:
            tokens = ["AXValue: Exception in get_current_value_text:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            value = ""

        tokens = ["AXValue: Value text of", obj, "is '", value, "'"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if value:
            return value

        current = AXValue.get_current_value(obj)
        if current % 1:
            str_current = str(current)
            decimal_places = len(str_current.split(".")[1])
        else:
            decimal_places = 0

        return f"{current:.{decimal_places}f}"

    @staticmethod
    def get_value_as_percent(obj: Atspi.Accessible) -> int | None:
        """Returns the current value as a percent, or None if that is not applicable."""

        if not AXObject.supports_value(obj):
            return None

        if AXUtilitiesState.is_indeterminate(obj):
            tokens = ["AXValue:", obj, "has state indeterminate"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return None

        minimum = AXValue.get_minimum_value(obj)
        maximum = AXValue.get_maximum_value(obj)
        if minimum >= maximum:
            return None

        value = AXValue.get_current_value(obj)
        if not minimum <= value <= maximum:
            return None

        if minimum == 0 and maximum == 100:
            result = int(value)
        else:
            result = int(((value - minimum) / (maximum - minimum)) * 100)
        tokens = ["AXValue: Current value of", obj, "as percent is", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    @staticmethod
    def get_minimum_value(obj: Atspi.Accessible) -> float:
        """Returns the minimum value of obj."""

        if not AXObject.supports_value(obj):
            return 0.0

        try:
            value = Atspi.Value.get_minimum_value(obj)
        except GLib.GError as error:
            tokens = ["AXValue: Exception in get_minimum_value:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return 0.0

        tokens = ["AXValue: Minimum value of", obj, "is", value]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return value

    @staticmethod
    def get_maximum_value(obj: Atspi.Accessible) -> float:
        """Returns the maximum value of obj."""

        if not AXObject.supports_value(obj):
            return 0.0

        try:
            value = Atspi.Value.get_maximum_value(obj)
        except GLib.GError as error:
            tokens = ["AXValue: Exception in get_maximum_value:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return 0.0

        tokens = ["AXValue: Maximum value of", obj, "is", value]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return value
