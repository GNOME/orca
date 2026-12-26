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

"""Collects the default presentations for each stable identifier."""

from __future__ import annotations

from dataclasses import dataclass

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from . import braille_rolenames, messages, object_properties, presentables


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    """The defaults for one presentable, including each formatter's parameters."""

    speech: presentables.Presentable | None
    braille: presentables.Presentable | None
    abbreviated_braille: presentables.Role | None = None


def build_catalog() -> dict[str, CatalogEntry]:
    """Groups the current localized defaults by ID without formatting them."""

    shared: dict[str, presentables.Presentable] = {}
    speech: dict[str, presentables.Presentable] = {}
    braille: dict[str, presentables.Presentable] = {}
    for module in (messages, object_properties):
        for name, value in vars(module).items():
            # Unsuffixed definitions supply the default for either output.
            if name.endswith("_SPEECH"):
                defaults = speech
            elif name.endswith("_BRAILLE"):
                defaults = braille
            else:
                defaults = shared

            # Some braille indicators are defined directly in the state lists.
            for item in value if isinstance(value, list) else (value,):
                if isinstance(item, presentables.Presentable):
                    defaults[item.id] = item

    abbreviated: dict[str, presentables.Role] = {}
    for index in range(Atspi.Role.LAST_DEFINED):
        role = Atspi.Role(index)
        full = presentables.Role.for_atspi(role, Atspi.role_get_localized_name(role))
        # Orca supplies its own localized name for some roles, such as switch.
        shared.setdefault(full.id, full)
        if short := braille_rolenames.short_role_names.get(role):
            abbreviated[full.id] = presentables.Role.for_atspi(role, short)

    return {
        key: CatalogEntry(
            speech.get(key, shared.get(key)),
            braille.get(key, shared.get(key)),
            abbreviated.get(key),
        )
        for key in shared | speech | braille
    }
