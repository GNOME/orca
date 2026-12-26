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

import contextlib
import contextvars
import functools
import string
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import Self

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

    abbreviated: bool = False

    @staticmethod
    @functools.cache
    def for_atspi(role: Atspi.Role, name: str, *, abbreviated: bool = False) -> Role:
        """Shares an ID between the full and abbreviated names of an AT-SPI role."""

        return Role(f"role-{role.value_nick}", name, abbreviated=abbreviated)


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


@dataclass(frozen=True, slots=True)
class JoinedMessage:
    """Parts to join after omitting any silenced for the chosen output."""

    parts: tuple[MessageText, ...]
    separator: str = " "

    def __str__(self) -> str:
        """Returns the combined default text."""

        return render(self)


MessageText = str | Presentable | FormattedPresentable | JoinedMessage
_NO_VALUES = object()
_DEFAULT_TEXT = contextlib.nullcontext()


def is_valid_template(message: Presentable, template: str) -> bool:
    """Accepts literal text and simple named fields declared by the message."""

    try:
        for _, name, spec, conversion in string.Formatter().parse(template):
            if name is not None and (name not in message.parameters or spec or conversion):
                return False
    except (TypeError, ValueError):
        return False
    return True


class Renderer:
    """Resolves text for one output without changing localized defaults."""

    def __init__(self) -> None:
        self._use_defaults = contextvars.ContextVar("use_defaults", default=False)
        self._templates: dict[str, str] = {}
        self._abbreviations: dict[str, str] = {}

    def set_templates(self, templates: dict[str, str], abbreviations: dict[str, str]) -> None:
        """Replaces the validated templates for this output."""

        self._templates = templates
        self._abbreviations = abbreviations

    def use_default_text(self) -> contextlib.AbstractContextManager[None]:
        """Keep text used by Find, flat review and lists independent of customizations."""

        if not (self._templates or self._abbreviations):
            return _DEFAULT_TEXT
        return self._use_default_text()

    @contextlib.contextmanager
    def _use_default_text(self) -> Iterator[None]:
        token = self._use_defaults.set(True)
        try:
            yield
        finally:
            self._use_defaults.reset(token)

    def uses_default(self, message: MessageText) -> bool:
        """Returns whether the other output can reuse this message's default text."""

        if not (self._templates or self._abbreviations):
            return True
        if isinstance(message, str):
            return True
        if self._use_defaults.get():
            return True
        if isinstance(message, JoinedMessage):
            return False
        if isinstance(message, FormattedPresentable):
            if isinstance(message.values, (JoinedMessage, FormattedPresentable)):
                return False
            message = message.presentable
        if isinstance(message, Role) and message.abbreviated:
            return message.id not in self._abbreviations
        return message.id not in self._templates

    @staticmethod
    def _format_template(template: str, message: Presentable, values: object) -> str:
        if "{" not in template and "}" not in template:
            return template
        if values is _NO_VALUES:
            return template.format()
        if isinstance(values, dict):
            return template.format_map(values)
        args = values if isinstance(values, tuple) else (values,)
        return template.format_map(dict(zip(message.parameters, args, strict=True)))

    def render(self, message: MessageText, values: object = _NO_VALUES) -> str:
        """Formats a message using this output's template or the localized default."""

        if isinstance(message, FormattedPresentable):
            values = message.values
            message = message.presentable
        elif not isinstance(message, Presentable):
            if isinstance(message, JoinedMessage):
                parts = (self.render(part) for part in message.parts)
                return message.separator.join(filter(None, parts))
            return message if values is _NO_VALUES else message % values

        if values is not _NO_VALUES and isinstance(values, (FormattedPresentable, JoinedMessage)):
            values = self.render(values)
            if not values:
                return ""

        if (self._templates or self._abbreviations) and not self._use_defaults.get():
            templates = self._templates
            if isinstance(message, Role) and message.abbreviated:
                templates = self._abbreviations
            if (template := templates.get(message.id)) is not None:
                return self._format_template(template, message, values)

        default = message.default
        if isinstance(default, str):
            return default if values is _NO_VALUES else default % values
        if values is _NO_VALUES:
            raise TypeError(f"{message.id} requires values")
        if isinstance(values, tuple):
            return default(*values)
        return default(values)


SPEECH = Renderer()
BRAILLE = Renderer()
_DEFAULT = Renderer()


def render(message: MessageText, values: object = _NO_VALUES) -> str:
    """Returns localized defaults for callers such as Find and list dialogs."""

    return _DEFAULT.render(message, values)


class ReviewText(str):
    """The original review text with a separate rendering for speech."""

    __slots__ = ("render_speech",)

    render_speech: Callable[[], str]

    def __new__(cls, text: str, speak: Callable[[], str]) -> Self:
        result = super().__new__(cls, text)
        result.render_speech = speak
        return result

    @staticmethod
    def for_speech(text: str) -> str:
        """Resolves customizations only when speaking the review text."""

        return text.render_speech() if isinstance(text, ReviewText) else text

    def get_word(self, word: str, offset: int) -> str:
        """Speak a replacement once, at the first word of the original role."""

        def speak() -> str:
            replacement = self.render_speech()
            if replacement == self:
                return word
            return replacement if offset == 0 else ""

        return ReviewText(word, speak)

    @staticmethod
    def join_parts(parts: list[str]) -> str:
        """Joins review text without leaving gaps for silenced properties."""

        if not parts:
            return ""
        if len(parts) == 1:
            return parts[0]
        text = " ".join(parts)
        if not any(isinstance(part, ReviewText) for part in parts):
            return text

        def speak() -> str:
            spoken = (ReviewText.for_speech(part) for part in parts)
            return " ".join(filter(None, spoken))

        return ReviewText(text, speak)

    @staticmethod
    def render(message: MessageText, values: object = _NO_VALUES) -> str:
        """Keep customized properties with their localized text and formatting values."""

        text = render(message, values)
        if isinstance(values, dict) and isinstance(role := values.get("role"), ReviewText):

            def speak() -> str:
                name = role.render_speech()
                result = SPEECH.render(message, {**values, "role": name})
                return result if name else result.strip()

            return ReviewText(text, speak)
        if SPEECH.uses_default(message):
            return text
        return ReviewText(text, functools.partial(SPEECH.render, message, values))
