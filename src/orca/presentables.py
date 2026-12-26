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

"""Definitions of the information we present to the user."""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from gi.repository import Atspi


@dataclass(frozen=True, slots=True)
class Presentable:
    """A stable identifier and the localized text or formatter for presentation."""

    id: str
    default: str | Callable[..., str]
    parameters: tuple[str, ...] = ()

    def __str__(self) -> str:
        """Returns the localized text for callers that need a string."""

        if not isinstance(self.default, str):
            raise TypeError(f"{self.id} requires values")
        return self.default

    def __mod__(self, values: object) -> FormattedPresentable:
        """Keeps the definition and its values together until presentation."""

        return FormattedPresentable(self, values)


@dataclass(frozen=True, slots=True)
class Message(Presentable):
    """A message we present to the user."""


@dataclass(frozen=True, slots=True)
class ObjectProperty(Presentable):
    """Information we present about an accessible object."""


@dataclass(frozen=True, slots=True)
class Role(ObjectProperty):
    """The role we present for an object."""

    @staticmethod
    @functools.cache
    def for_atspi(role: Atspi.Role, name: str) -> Role:
        """Shares an ID between the full and abbreviated names of an AT-SPI role."""

        return Role(f"role-{role.value_nick}", name)


@dataclass(frozen=True, slots=True)
class State(ObjectProperty):
    """A state we present for an object."""


@dataclass(frozen=True, slots=True)
class FormattedPresentable:
    """A definition with the values to insert into its localized text."""

    presentable: Presentable
    values: object

    def __str__(self) -> str:
        """Returns the formatted default text."""

        return render(self.presentable, self.values)


MessageText = str | Presentable | FormattedPresentable
_NO_VALUES = object()


def render(message: MessageText, values: object = _NO_VALUES) -> str:
    """Returns localized text for output or a string fragment, leaving plain text alone."""

    if isinstance(message, FormattedPresentable):
        values = message.values
        message = message.presentable
    if isinstance(message, Presentable):
        default = message.default
        if not isinstance(default, str):
            if values is _NO_VALUES:
                raise TypeError(f"{message.id} requires values")
            if isinstance(values, tuple):
                return default(*values)
            return default(values)
    else:
        default = message

    if values is _NO_VALUES:
        return default
    return default % values
