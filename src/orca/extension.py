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

"""Base class for Orca extensions."""

from __future__ import annotations

import gettext
import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar

from . import command_manager, dbus_service, debug, gsettings_registry
from .enums import ActivePresentationMode
from .extension_preferences import ExtensionPreference, ExtensionPreferenceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from . import input_event
    from .braille import Region
    from .command import Command
    from .extension_preferences import PreferenceValue
    from .scripts import default

__all__ = [
    "ActivePresentationMode",
    "BrailleOutput",
    "BrailleOutputResult",
    "Extension",
    "ExtensionPreference",
    "ExtensionPreferenceKind",
    "RegionChange",
    "SpeechOutput",
    "SpeechOutputResult",
    "SpokenHeading",
    "SpokenRole",
    "get_translation",
]


def get_translation(source_file: str) -> gettext.NullTranslations:
    """Returns the package extension's translation for the current locale."""

    source_file = os.path.abspath(source_file)
    if os.path.basename(source_file) != "__init__.py":
        return gettext.NullTranslations()

    package_dir = os.path.dirname(source_file)
    domain = os.path.basename(package_dir)
    localedir = os.path.join(package_dir, "locale")

    try:
        catalog_paths = gettext.find(domain, localedir=localedir, all=True)
        translation: gettext.NullTranslations | None = None
        for catalog_path in catalog_paths or []:
            with open(catalog_path, "rb") as catalog_file:
                catalog = gettext.GNUTranslations(catalog_file)
            if translation is None:
                translation = catalog
            else:
                translation.add_fallback(catalog)
        return translation or gettext.NullTranslations()
    except Exception as error:  # pylint: disable=broad-exception-caught
        tokens = ["EXTENSION: Failed to load translations for", source_file, ":", error]
        debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
        return gettext.NullTranslations()


@dataclass(frozen=True)
class SpokenRole:
    """A role Orca is including in the speech for an object."""

    obj: Atspi.Accessible
    role_id: str | None
    text: str
    is_ancestor: bool
    mode: ActivePresentationMode | None


@dataclass(frozen=True)
class SpokenHeading(SpokenRole):
    """A heading whose role includes its level."""

    level: int


@dataclass(frozen=True)
class SpeechOutput:
    """Text Orca is about to send to the active speech provider."""

    text: str
    obj: Atspi.Accessible | None = None


@dataclass(frozen=True)
class SpeechOutputResult:
    """Result returned by an extension speech-output hook."""

    text: str | None = None
    consume: bool = False

    @classmethod
    def replace(cls, text: str) -> SpeechOutputResult:
        """Returns a result that replaces the text Orca will speak."""

        return cls(text=text)

    @classmethod
    def consume_output(cls) -> SpeechOutputResult:
        """Returns a result indicating that the extension handled speech output."""

        return cls(consume=True)


@dataclass(frozen=True)
class BrailleOutput:
    """Braille regions Orca is about to display."""

    regions: tuple[Region, ...] = ()
    focused_region: Region | None = None


@dataclass(frozen=True)
class BrailleOutputResult:
    """Result returned by an extension braille-output hook."""

    text: str | None = None
    consume: bool = False

    @classmethod
    def replace(cls, text: str) -> BrailleOutputResult:
        """Returns a result that replaces braille output with flat text."""

        return cls(text=text)

    @classmethod
    def consume_output(cls) -> BrailleOutputResult:
        """Returns a result indicating that the extension handled braille output."""

        return cls(consume=True)


@dataclass(frozen=True)
class RegionChange:
    """The object or region Orca moved to, and the mode responsible for the move."""

    obj: Atspi.Accessible | None
    start_offset: int
    end_offset: int
    mode: ActivePresentationMode


class ExtensionSettings:
    """Settings scoped to one extension."""

    _SCHEMA = "extensions"
    _KEY = "settings"
    _SETTING_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")

    def __init__(self, namespace: str) -> None:
        self._namespace = self._sanitize_namespace(namespace)

    @staticmethod
    def _sanitize_namespace(namespace: str) -> str:
        """Return a stable namespace for settings keys."""

        sanitized = gsettings_registry.GSettingsRegistry.sanitize_gsettings_path(namespace)
        return sanitized or "extension"

    def set_namespace(self, namespace: str) -> None:
        """Set the namespace used to store this extension's settings."""

        self._namespace = self._sanitize_namespace(namespace)

    def _sub_path(self) -> str:
        """Return the relocatable settings path for this extension."""

        return f"extensions/{self._namespace}"

    def _validate_key(self, key: str) -> str:
        """Return the storage key if it is valid."""

        if not key or not self._SETTING_NAME.fullmatch(key):
            raise ValueError(f"Invalid extension setting key: {key!r}")
        return key

    @classmethod
    def _unpack_setting_value(cls, value: object) -> object:
        """Return a plain Python value for an extension setting."""

        if isinstance(value, gsettings_registry.GLib.Variant):
            return cls._unpack_setting_value(value.unpack())
        if isinstance(value, dict):
            return {key: cls._unpack_setting_value(item) for key, item in value.items()}
        if isinstance(value, list):
            return [cls._unpack_setting_value(item) for item in value]
        return value

    def _get_local_settings(self) -> dict[str, PreferenceValue]:
        """Return the active profile's extension settings."""

        registry = gsettings_registry.get_registry()
        gs = registry.get_settings(
            self._SCHEMA,
            registry.get_active_profile(),
            self._sub_path(),
        )
        if gs is None:
            return {}
        variant = gs.get_user_value(self._KEY)
        if variant is None:
            return {}
        value = self._unpack_setting_value(variant.unpack())
        return dict(value) if isinstance(value, dict) else {}

    def get(self, key: str, default: PreferenceValue = None) -> PreferenceValue:
        """Return a setting value using Orca's layered settings lookup."""

        settings = self._unpack_setting_value(
            gsettings_registry.get_registry().layered_lookup(
                self._SCHEMA,
                self._KEY,
                "a{sv}",
                sub_path=self._sub_path(),
                default={},
            )
        )
        if not isinstance(settings, dict):
            return default
        return settings.get(self._validate_key(key), default)

    def set(self, key: str, value: PreferenceValue) -> bool:
        """Persist a setting value in the active profile."""

        settings = self._get_local_settings()
        settings[self._validate_key(key)] = value
        return gsettings_registry.get_registry().set_dict(
            self._SCHEMA,
            self._KEY,
            "a{sv}",
            settings,
            sub_path=self._sub_path(),
        )

    def reset(self, key: str) -> bool:
        """Remove a setting value from the active profile."""

        settings = self._get_local_settings()
        settings.pop(self._validate_key(key), None)
        return gsettings_registry.get_registry().set_dict(
            self._SCHEMA,
            self._KEY,
            "a{sv}",
            settings,
            sub_path=self._sub_path(),
        )


class _UserExtensionCommandFunction:
    """Adapts a parameterless user-extension function to Orca's command API."""

    def __init__(self, function: Callable[[], bool]) -> None:
        self._function = function

    def __call__(
        self, _script: default.Script | None, _event: input_event.InputEvent | None
    ) -> bool:
        return self._function()


class Extension:
    """Base class for Orca extensions."""

    GROUP_LABEL: ClassVar[str]
    DESCRIPTION: ClassVar[str] = ""
    VERSION: ClassVar[str] = ""
    AUTHOR: ClassVar[str] = ""
    ORGANIZATION: ClassVar[str] = ""
    COPYRIGHT: ClassVar[str] = ""
    WEBSITE: ClassVar[str] = ""

    def __init__(self) -> None:
        self._commands_initialized: bool = False
        self._is_user_extension: bool = False
        self._disabled: bool = False
        self._registered_command_names: list[str] = []
        # orca-rules: private-fields - Part of the public extension API.
        self.module_name: str = type(self).__name__
        self.settings = ExtensionSettings(self.module_name)  # orca-rules: private-fields
        self.controller = dbus_service.get_remote_controller()  # orca-rules: private-fields
        tokens = ["EXTENSION:", self.module_name, "Registering D-Bus commands."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self.controller.register_decorated_module(self.module_name, self)

    def disable(self) -> None:
        """Disables this extension, preventing command registration."""

        self._disabled = True
        tokens = ["EXTENSION:", self.module_name, "has been disabled."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self.reset_commands(f"disabled extension {self.module_name}")
        self.controller.deregister_module_commands(self.module_name)

    def reset_commands(self, reason: str | None = None) -> None:
        """Removes registered commands so they can be set up again."""

        manager = command_manager.get_manager()
        manager.remove_commands(
            self._registered_command_names,
            reason or f"reset extension {self.module_name}",
        )
        self._registered_command_names.clear()
        self._commands_initialized = False

    def set_up_commands(self) -> None:
        """Sets up commands with CommandManager."""

        if self._disabled or self._commands_initialized:
            return
        self._commands_initialized = True
        self._register_commands()

    def _register_commands(self) -> None:
        """Registers the commands returned by _get_commands."""

        commands = self._get_commands()
        if not commands:
            tokens: list[str | int] = ["EXTENSION:", self.module_name, "No commands to register."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        manager = command_manager.get_manager()
        for cmd in commands:
            if self._is_user_extension:
                cmd.set_function(self._wrap_function(cmd.get_function()))
                manager.add_user_extension_command(self.module_name, cmd)
            else:
                manager.add_command(cmd)
            self._registered_command_names.append(cmd.get_name())

        tokens = [
            "EXTENSION:",
            self.module_name,
            len(commands),
            "command(s) registered.",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def mark_as_user_extension(self, settings_namespace: str | None = None) -> None:
        """Marks this extension as user-provided so commands get wrapped."""

        self._is_user_extension = True
        command_manager.get_manager().register_user_extension(self)
        if settings_namespace is not None:
            self.settings.set_namespace(settings_namespace)

    def _get_commands(self) -> list[Command]:
        """Override to provide commands for registration."""

        return []

    def get_preferences(self) -> list[ExtensionPreference]:
        """Override to provide declarative preferences."""

        return []

    def on_spoken_role(self, role: SpokenRole) -> str | None:  # pylint: disable=unused-argument
        """Return None to keep the role, replacement text, or an empty string to silence it."""

        return None

    def on_speech_output(  # pylint: disable=unused-argument
        self,
        output: SpeechOutput,
    ) -> SpeechOutputResult | None:
        """Called before Orca sends speech to the active speech provider."""

        return None

    def on_braille_output(  # pylint: disable=unused-argument
        self,
        output: BrailleOutput,
    ) -> BrailleOutputResult | None:
        """Called before Orca displays generated braille."""

        return None

    def on_region_changed(self, change: RegionChange) -> None:  # pylint: disable=unused-argument
        """Called when Orca moves to a new object or region."""

    def on_ready(self) -> None:
        """Called when Orca is ready for normal operation."""

    def on_enabled(self) -> None:
        """Called when the extension becomes active."""

    def on_disabled(self) -> None:
        """Called before the extension becomes inactive."""

    def on_shutdown(self) -> None:
        """Called when Orca is shutting down."""

    @staticmethod
    def _wrap_function(func: Callable[..., bool]) -> Callable[..., bool]:
        """Wraps a user extension method so it accepts and discards script and event."""

        if isinstance(func, _UserExtensionCommandFunction):
            return func
        return _UserExtensionCommandFunction(func)
