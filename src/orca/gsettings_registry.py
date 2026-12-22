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

"""Shared GSettings infrastructure for Orca modules."""

# pylint: disable=too-many-arguments
# pylint: disable=too-many-branches
# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-lines
# pylint: disable=too-many-locals
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-public-methods
# pylint: disable=too-many-statements

from __future__ import annotations

import enum
import re
import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple, overload

from gi.repository import Gio, GLib

from . import ax_cache_manager, debug

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from typing import TypeVar

    from .extension_preferences import PreferenceValue, Scalar

    _DictionaryValue = PreferenceValue | list[list[str]]
    _Setting = Scalar | list[str] | Mapping[str, _DictionaryValue]
    _F = TypeVar("_F", bound=Callable[..., object])
    _T = TypeVar("_T")
    SettingType = TypeVar("SettingType", bound=_Setting)
    _ProfileValues = dict[Gio.Settings, dict[str, GLib.Variant]]

GSETTINGS_PATH_PREFIX = "/org/gnome/orca/"
PRIMARY_VOICE_SET = "primary"
VOICE_TYPES: list[str] = ["default", "uppercase", "hyperlink", "system"]


class _Default(enum.Enum):
    """Distinguishes a missing default from a setting value."""

    NOT_SET = enum.auto()


_NOT_SET = _Default.NOT_SET


@dataclass
class SettingDescriptor:
    """Describes a setting for schema generation and runtime saving."""

    gsettings_key: str
    schema: str
    gtype: str  # "b", "s", "i", "d", or "" when genum is set
    default: _Setting | None
    voice_type: str | None = None
    genum: str | None = None
    migration_key: str | None = None
    user_visible: bool = True
    preserve_default: bool = False  # Keep explicit values when key presence has meaning.


@dataclass
class SettingsMapping:
    """Describes a mapping between a preferences key and a GSettings key."""

    migration_key: str
    gs_key: str
    gtype: str  # "b", "s", "i", "d", "as"
    default: _Setting | None
    enum_map: dict[int, str] | None = None
    string_enum: bool = False


class LookupCacheKey(NamedTuple):
    """Hashable key representing a GSettings lookup context."""

    schema: str
    key: str
    sub_path: str
    voice_type: str
    app_name: str
    profile: str
    ignore_runtime: bool


class SettingPath:
    """Wrapper representing the path of a setting, for debug logging."""

    __slots__ = ("_key", "_schema")

    def __init__(self, schema: str, key: str) -> None:
        self._schema = schema
        self._key = key

    def __str__(self) -> str:
        return f"{self._schema}/{self._key}"


class SettingSource:
    """Wrapper representing the source of a setting, for debug logging."""

    __slots__ = ("_app", "_checked", "_profile")

    def __init__(self, app: str, profile: str, checked: tuple[str, ...]) -> None:
        self._app = app
        self._profile = profile
        self._checked = checked

    def __str__(self) -> str:
        where = (
            f"app:{self._app} profile:{self._profile}" if self._app else f"profile:{self._profile}"
        )
        skipped = f" [{', '.join(self._checked)} not set]" if self._checked else ""
        return f" ({where}){skipped}"


class SettingValue:
    """Wrapper representing the value of a setting, for debug logging."""

    __slots__ = ("_value",)

    def __init__(self, value: object) -> None:
        self._value = value

    def __str__(self) -> str:
        return repr(self._value)


class _GSettingsRegistryCache:
    """Provides GSettings-registry access to manager-backed cached values."""

    LOOKUP_VALUES = "GSettingsRegistry.lookup-values"

    def __init__(self) -> None:
        self._manager = ax_cache_manager.get_manager()
        self._manager.register_cache(
            self,
            self.LOOKUP_VALUES,
            lifetime=ax_cache_manager.Lifetime.OWNER,
            clear_on_demand=ax_cache_manager.ClearPolicy.PRESERVE,
            clear_interval_seconds=None,
        )
        self._lookup_values = self._manager.get_cache(self, self.LOOKUP_VALUES)

    def clear(self) -> None:
        """Clears cached lookup values."""

        if self._lookup_values is not None:
            self._lookup_values.invalidate(log=False)

    def get(self, key: LookupCacheKey) -> _Setting | _Default | ax_cache_manager.CacheMiss:
        """Returns a cached lookup result or ax_cache_manager.MISSING."""

        if self._lookup_values is None:
            return ax_cache_manager.MISSING
        return self._lookup_values.get(key)

    def set_lookup_miss(self, key: LookupCacheKey) -> None:
        """Records that no setting value was found for key."""

        if self._lookup_values is not None:
            self._lookup_values.put(key, _NOT_SET)

    def set_value(self, key: LookupCacheKey, value: _Setting) -> None:
        """Stores value unless it is mutable."""

        if isinstance(value, (list, dict)):
            return
        if self._lookup_values is not None:
            self._lookup_values.put(key, value)


class GSettingsRegistry:
    """Central registry for GSettings metadata, mappings, and active context."""

    def __init__(self) -> None:
        self._app_name: str | None = None
        self._active_app_is_orca: bool = False
        self._configured_app: str | None = None
        self._profile: str = "default"
        self._descriptors: dict[tuple[str, str], SettingDescriptor] = {}
        self._mappings: dict[str, list[SettingsMapping]] = {}
        self._enums: dict[str, dict[str, int]] = {}
        self._schemas: dict[str, str] = {}
        self._handles: dict[str, GSettingsSchemaHandle] = {}
        self._runtime_values: dict[tuple[str, str, str | None, str], _Setting] = {}
        self._ignore_runtime: bool = False
        self._cache = _GSettingsRegistryCache()
        self._dconf_listings: dict[str, tuple[str, ...]] = {}
        self._profile_change_observers: list[Callable[[str], None]] = []

    @staticmethod
    def _log_registry(schema: str, key: str, reason: str, value: _Setting | None) -> None:
        if debug.debugLevel > debug.LEVEL_INFO:
            return
        tokens = ["GSETTINGS REGISTRY:", SettingPath(schema, key), reason, SettingValue(value)]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def clear_value_cache(self, *, keep_listings: bool = False) -> None:
        """Clears cached settings, keeping directory listings for in-memory changes."""

        self._cache.clear()
        if not keep_listings:
            self.clear_dconf_listings()

    def clear_dconf_listings(self) -> None:
        """Forgets cached directory listings so external changes are picked up."""

        self._dconf_listings.clear()

    def set_ignore_runtime(self, ignore: bool) -> None:
        """Sets whether layered_lookup should skip runtime overrides."""

        self._ignore_runtime = ignore

    def _get_handle(self, schema_name: str) -> GSettingsSchemaHandle | None:
        """Returns a cached GSettingsSchemaHandle for a schema name."""

        if schema_name in self._handles:
            return self._handles[schema_name]
        schema_id = self._schemas.get(schema_name)
        if schema_id is None:
            return None
        handle = GSettingsSchemaHandle(schema_id, schema_name)
        self._handles[schema_name] = handle
        return handle

    def has_schema(self, schema_name: str) -> bool:
        """Returns True if the named schema is registered and installed."""

        handle = self._get_handle(schema_name)
        return handle is not None and handle.get_schema() is not None

    @overload
    def layered_lookup(
        self,
        schema: str,
        key: str,
        gtype: str,
        *,
        genum: str | None = None,
        voice_type: str | None = None,
        app_name: str | None = None,
        sub_path: str = "",
        default: SettingType,
    ) -> SettingType: ...

    @overload
    def layered_lookup(
        self,
        schema: str,
        key: str,
        gtype: str,
        *,
        genum: str | None = None,
        voice_type: str | None = None,
        app_name: str | None = None,
        sub_path: str = "",
    ) -> _Setting | None: ...

    def layered_lookup(
        self,
        schema: str,
        key: str,
        gtype: str,
        *,
        genum: str | None = None,
        voice_type: str | None = None,
        app_name: str | None = None,
        sub_path: str = "",
        default: _Setting | _Default = _NOT_SET,
    ) -> _Setting | None:
        """Returns a setting value via layered GSettings lookup, default, or None."""

        profile = self.get_active_profile()
        effective_app = app_name if app_name is not None else (self.get_active_app() or "")
        cache_key = LookupCacheKey(
            schema,
            key,
            sub_path,
            voice_type or "",
            effective_app,
            profile,
            self._ignore_runtime,
        )
        val = self._cache.get(cache_key)
        if val is not ax_cache_manager.MISSING:
            if val is _NOT_SET:
                return self._use_default(schema, key, default)
            return val

        handle = self._get_handle(schema)

        lookup_sub_path = sub_path
        if handle is not None and schema == "voice" and not lookup_sub_path:
            lookup_sub_path = self.voice_set_sub_path(voice_type or "default")

        # For explicit app lookups, check app dconf before runtime overrides.
        if app_name and handle is not None:
            gs = handle.get_for_app(app_name, self.get_active_profile(), lookup_sub_path)
            if gs is not None and gs.get_user_value(key) is not None:
                extractors: dict[str, Callable[[str], _Setting]] = {
                    "b": gs.get_boolean,
                    "s": gs.get_string,
                    "i": gs.get_int,
                    "d": gs.get_double,
                    "as": gs.get_strv,
                }
                extractor = extractors.get("s" if genum else gtype)
                if extractor is not None:
                    val = extractor(key)
                    self._cache.set_value(cache_key, val)
                    return val

        if not self._ignore_runtime:
            runtime = self._runtime_values.get((schema, key, voice_type, PRIMARY_VOICE_SET))
            if runtime is not None:
                self._log_registry(schema, key, "runtime override = ", runtime)
                self._cache.set_value(cache_key, runtime)
                return runtime

        if handle is None:
            self._cache.set_lookup_miss(cache_key)
            return self._use_default(schema, key, default)

        accessors: dict[str, Callable[[str, str, str | None], _Setting | None]] = {
            "b": handle.get_boolean,
            "s": handle.get_string,
            "i": handle.get_int,
            "d": handle.get_double,
            "as": handle.get_strv,
            "a{ss}": handle.get_dict,
            "a{saas}": handle.get_dict,
            "a{sv}": handle.get_dict,
        }
        accessor = accessors.get("s" if genum else gtype)
        # Include the app layer when merging dictionaries. Other app settings were checked above.
        if gtype in ("a{ss}", "a{saas}", "a{sv}"):
            effective_app_arg = app_name
        else:
            effective_app_arg = "" if app_name else None
        result = accessor(key, lookup_sub_path, effective_app_arg) if accessor is not None else None
        if result is not None:
            self._cache.set_value(cache_key, result)
            return result
        self._cache.set_lookup_miss(cache_key)
        return self._use_default(schema, key, default)

    @staticmethod
    def _use_default(schema: str, key: str, default: _Setting | _Default) -> _Setting | None:
        """Returns default value, or None if no default was provided."""

        if default is _NOT_SET:
            return None
        GSettingsRegistry._log_registry(schema, key, "using default value = ", default)
        return default

    @staticmethod
    def sanitize_gsettings_path(name: str) -> str:
        """Sanitize a name for use in a GSettings path."""

        sanitized = name.lower()
        if sanitized.isascii() and sanitized.isalnum():
            return sanitized

        return re.sub(r"[^a-z0-9]+", "-", sanitized).strip("-")

    @staticmethod
    def voice_set_sub_path(voice_type: str, voice_set: str = PRIMARY_VOICE_SET) -> str:
        """Returns the dconf sub-path for a voice type within a voice set."""

        sanitized = GSettingsRegistry.sanitize_gsettings_path(voice_type)
        return f"voice-sets/{voice_set}/{sanitized}"

    def get_settings(
        self,
        schema_name: str,
        profile: str,
        sub_path: str = "",
        *,
        app_name: str = "",
    ) -> Gio.Settings | None:
        """Creates Gio.Settings for a sub-schema at the correct dconf path."""

        schema_id = self._schemas.get(schema_name)
        if schema_id is None:
            return None
        source = Gio.SettingsSchemaSource.get_default()  # pylint: disable=no-value-for-parameter
        if source is None:
            return None
        if source.lookup(schema_id, True) is None:
            return None
        profile = GSettingsRegistry.sanitize_gsettings_path(profile)
        suffix = sub_path or schema_name
        if app_name:
            app = GSettingsRegistry.sanitize_gsettings_path(app_name)
            path = f"{GSETTINGS_PATH_PREFIX}{profile}/apps/{app}/{suffix}/"
        else:
            path = f"{GSETTINGS_PATH_PREFIX}{profile}/{suffix}/"
        gs = Gio.Settings.new_with_path(schema_id, path)
        gs.connect("changed", lambda *args: self.clear_value_cache())
        return gs

    def set_runtime_value(
        self,
        schema: str,
        key: str,
        value: _Setting,
        *,
        voice_type: str | None = None,
        voice_set: str = PRIMARY_VOICE_SET,
    ) -> None:
        """Stores a runtime value override."""

        self._runtime_values[(schema, key, voice_type, voice_set)] = value
        self.clear_value_cache(keep_listings=True)

    def get_runtime_value(
        self,
        schema: str,
        key: str,
        voice_type: str | None = None,
        *,
        voice_set: str = PRIMARY_VOICE_SET,
    ) -> tuple[bool, _Setting | None]:
        """Returns (found, value) for a runtime override."""

        rt_key = (schema, key, voice_type, voice_set)
        if rt_key in self._runtime_values:
            return True, self._runtime_values[rt_key]
        return False, None

    def remove_runtime_value(
        self,
        schema: str,
        key: str,
        voice_type: str | None = None,
        *,
        voice_set: str = PRIMARY_VOICE_SET,
    ) -> None:
        """Removes a single runtime value override."""

        self._runtime_values.pop((schema, key, voice_type, voice_set), None)
        self.clear_value_cache(keep_listings=True)

    def clear_runtime_values(self) -> None:
        """Clears all runtime value overrides."""

        self._runtime_values.clear()
        self.clear_value_cache(keep_listings=True)

    def set_dict(
        self,
        schema: str,
        key: str,
        gtype: str,
        value: Mapping[str, _DictionaryValue],
        *,
        sub_path: str = "",
    ) -> bool:
        """Sets a dict value in dconf for the current profile."""

        gs = self.get_settings(schema, self._profile, sub_path)
        if gs is None:
            return False
        if gtype == "a{sv}":
            value = self._variant_dict(value)
        gs.set_value(key, GLib.Variant(gtype, value))
        self.clear_value_cache()
        return True

    @staticmethod
    def _variant_for_value(value: _DictionaryValue) -> GLib.Variant:
        """Returns a GLib.Variant for supported extension-setting values."""

        if isinstance(value, bool):
            return GLib.Variant("b", value)
        if isinstance(value, int):
            return GLib.Variant("i", value)
        if isinstance(value, float):
            return GLib.Variant("d", value)
        if isinstance(value, str):
            return GLib.Variant("s", value)
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return GLib.Variant("as", value)
        if isinstance(value, dict) and all(
            isinstance(key, str) and not isinstance(item, (list, dict))
            for key, item in value.items()
        ):
            return GLib.Variant("a{sv}", GSettingsRegistry._variant_dict(value))
        raise TypeError(f"Unsupported GSettings variant value: {value!r}")

    @classmethod
    def _variant_dict(cls, value: Mapping[str, _DictionaryValue]) -> dict[str, GLib.Variant]:
        """Returns a dict suitable for constructing an a{sv} GLib.Variant."""

        return {key: cls._variant_for_value(item) for key, item in value.items()}

    def set_strv(self, schema: str, key: str, value: list[str]) -> bool:
        """Sets a string list in dconf for the current profile."""

        gs = self.get_settings(schema, self._profile)
        if gs is None:
            return False
        gs.set_strv(key, value)
        self.clear_value_cache()
        return True

    def get_pronunciations(self, profile: str = "", app_name: str = "") -> dict[str, str]:
        """Returns the pronunciation dictionary from dconf for a single profile/app layer."""

        if not profile:
            profile = self._profile
        gs = self.get_settings("pronunciations", profile, "pronunciations", app_name=app_name)
        if gs is None:
            return {}
        user_value = gs.get_user_value("entries")
        if user_value is None:
            return {}
        return user_value.unpack()

    def get_keybindings(self, profile: str = "", app_name: str = "") -> dict[str, list[list[str]]]:
        """Returns the keybinding overrides from dconf for a single profile/app layer."""

        if not profile:
            profile = self._profile
        gs = self.get_settings("keybindings", profile, "keybindings", app_name=app_name)
        if gs is None:
            return {}
        user_value = gs.get_user_value("entries")
        if user_value is None:
            return {}
        return user_value.unpack()

    def set_active_app(self, app_name: str | None, *, is_orca: bool = False) -> None:
        """Sets the active app name for GSettings lookups."""

        self._app_name = app_name or None
        self._active_app_is_orca = is_orca
        self.clear_value_cache(keep_listings=True)

    def set_configured_app(self, app_name: str | None) -> None:
        """Sets the app whose preferences window is open, used while Orca's own window is active."""

        self._configured_app = app_name or None
        self.clear_value_cache(keep_listings=True)

    def get_configured_app(self) -> str | None:
        """Returns the app whose preferences window is open."""

        return self._configured_app

    def add_profile_change_observer(self, observer: Callable[[str], None]) -> None:
        """Registers a callback invoked with the new profile name after the profile changes."""

        self._profile_change_observers.append(observer)

    def set_active_profile(self, profile: str) -> None:
        """Sets the active profile for GSettings lookups."""

        self._profile = profile
        self.clear_value_cache()
        for observer in self._profile_change_observers:
            observer(profile)

    def get_active_app(self) -> str | None:
        """Returns the active app name for GSettings lookups."""

        if self._configured_app and (self._active_app_is_orca or self._app_name is None):
            return self._configured_app
        return self._app_name

    def get_active_profile(self) -> str:
        """Returns the active profile for GSettings lookups."""

        return self._profile

    def gsetting(
        self,
        key: str,
        schema: str,
        default: _Setting | None,
        summary: str,  # pylint: disable=unused-argument
        *,
        gtype: str = "",
        genum: str | None = None,
        voice_type: str | None = None,
        migration_key: str | None = None,
        user_visible: bool = True,
        preserve_default: bool = False,
    ) -> Callable[[_F], _F]:
        """Decorator marking a method's associated GSettings key."""

        def decorator(func: _F) -> _F:
            self._descriptors[(schema, key)] = SettingDescriptor(
                gsettings_key=key,
                schema=schema,
                gtype=gtype,
                default=default,
                voice_type=voice_type,
                genum=genum,
                migration_key=migration_key,
                user_visible=user_visible,
                preserve_default=preserve_default,
            )
            func.gsetting_key = key  # type: ignore[attr-defined]
            return func

        return decorator

    def gsettings_schema(
        self,
        schema_id: str,
        name: str,
    ) -> Callable[[type[_T]], type[_T]]:
        """Class decorator declaring this class contributes to a GSettings schema."""

        self._schemas[name] = schema_id

        def decorator(cls: type[_T]) -> type[_T]:
            return cls

        return decorator

    def gsettings_enum(
        self,
        enum_id: str,
        values: dict[str, int],
    ) -> Callable[[type[_T]], type[_T]]:
        """Decorator marking an Enum class for GSettings schema generation."""

        self._enums[enum_id] = values

        def decorator(cls: type[_T]) -> type[_T]:
            return cls

        return decorator

    def get_enum_values(self, enum_id: str) -> dict[str, int] | None:
        """Returns the nick-to-int mapping for a registered GSettings enum."""

        return self._enums.get(enum_id)

    def register_settings_mappings(self, schema_name: str, mappings: list[SettingsMapping]) -> None:
        """Registers prefs-to-GSettings mappings for a schema."""

        self._mappings[schema_name] = mappings

    def _build_mappings_from_descriptors(self, schema_name: str) -> list[SettingsMapping]:
        """Builds SettingsMapping list from @gsetting descriptors for a schema."""

        mappings: list[SettingsMapping] = []
        for (schema, _key), desc in self._descriptors.items():
            if schema != schema_name or desc.migration_key is None:
                continue
            enum_map: dict[int, str] | None = None
            if desc.genum and desc.genum in self._enums:
                enum_map = {v: k for k, v in self._enums[desc.genum].items()}
            mappings.append(
                SettingsMapping(
                    desc.migration_key,
                    desc.gsettings_key,
                    desc.gtype,
                    desc.default,
                    enum_map,
                ),
            )
        return mappings

    def _get_settings_mappings(self, schema_name: str) -> list[SettingsMapping]:
        """Returns the registered mappings for a schema name."""

        if schema_name in self._mappings:
            return self._mappings[schema_name]
        return self._build_mappings_from_descriptors(schema_name)

    @staticmethod
    def _list_dconf_directory(path: str) -> list[str]:
        """Lists child directories, propagating errors to callers modifying profiles."""

        result = subprocess.run(  # noqa: S603
            ["dconf", "list", path],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        return [entry[:-1] for entry in result.stdout.splitlines() if entry.endswith("/")]

    def dconf_list(self, path: str) -> list[str]:
        """Returns directory entries under a dconf path, stripped of trailing slashes."""

        if (cached := self._dconf_listings.get(path)) is not None:
            return list(cached)
        # The dconf tool does not see this process's pending GSettings writes.
        Gio.Settings.sync()  # pylint: disable=no-value-for-parameter
        try:
            entries = self._list_dconf_directory(path)
        except (OSError, subprocess.SubprocessError):
            return []
        self._dconf_listings[path] = tuple(entries)
        return entries

    def get_schema_names(self) -> list[str]:
        """Returns the list of registered schema names."""

        return list(self._schemas.keys())

    def save_schema(
        self,
        schema_name: str,
        settings: Mapping[str, _Setting | Mapping[str, _Setting] | None],
        profile: str,
        *,
        app_name: str = "",
        skip_defaults: bool = False,
    ) -> None:
        """Writes settings keyed by GSettings keys directly to dconf."""

        gs = self.get_settings(schema_name, profile, app_name=app_name)
        if gs is None:
            return
        self.clear_value_cache()

        global_gs = None
        if app_name:
            global_gs = self.get_settings(schema_name, profile, app_name="")

        writers: dict[str, Callable[..., None]] = {
            "b": gs.set_boolean,
            "s": gs.set_string,
            "i": gs.set_int,
            "d": gs.set_double,
            "as": gs.set_strv,
            "a{sv}": lambda k, v: gs.set_value(k, GLib.Variant("a{sv}", self._variant_dict(v))),
        }
        readers: dict[str, Callable[[str], _Setting]] = {
            "b": gs.get_boolean,
            "s": gs.get_string,
            "i": gs.get_int,
            "d": gs.get_double,
            "as": gs.get_strv,
            "a{sv}": lambda k: gs.get_value(k).unpack(),
        }
        global_readers: dict[str, Callable[[str], _Setting]] = {}
        if global_gs is not None:
            global_readers = {
                "b": global_gs.get_boolean,
                "s": global_gs.get_string,
                "i": global_gs.get_int,
                "d": global_gs.get_double,
                "as": global_gs.get_strv,
                "a{sv}": lambda k: global_gs.get_value(k).unpack(),
            }

        for key, value in settings.items():
            setting = self._descriptors.get((schema_name, key))
            if setting is None:
                continue

            if setting.genum:
                nick: str
                if isinstance(value, str):
                    nick = value
                else:
                    enum_data = self._enums.get(setting.genum, {})
                    reverse = {v: k for k, v in enum_data.items()}
                    assert isinstance(value, (int, float))
                    resolved = reverse.get(int(value))
                    if resolved is None:
                        continue
                    nick = resolved
                is_redundant = (
                    not setting.preserve_default and skip_defaults and nick == setting.default
                )
                if not setting.preserve_default and not is_redundant and global_gs is not None:
                    is_redundant = nick == global_gs.get_string(key)
                if is_redundant:
                    if gs.get_user_value(key) is not None:
                        gs.reset(key)
                    continue
                if not app_name or gs.get_user_value(key) is None or gs.get_string(key) != nick:
                    gs.set_string(key, nick)
                continue

            is_redundant = (
                not setting.preserve_default and skip_defaults and value == setting.default
            )
            if not setting.preserve_default and not is_redundant and global_gs is not None:
                global_reader = global_readers.get(setting.gtype)
                if global_reader is not None:
                    is_redundant = value == global_reader(key)
            if is_redundant:
                if gs.get_user_value(key) is not None:
                    gs.reset(key)
                continue
            reader = readers.get(setting.gtype)
            if reader is not None and reader(key) == value:
                if (not app_name and not setting.preserve_default) or gs.get_user_value(
                    key
                ) is not None:
                    continue
            if value is None:
                tokens = ["GSETTINGS: Skipping None value for", schema_name, "/", key]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
                continue
            writer = writers.get(setting.gtype)
            if writer is not None:
                writer(key, value)

    def _iter_profile_paths(self, profile: str, *, include_apps: bool) -> Iterator[tuple[str, str]]:
        """Yields schema names and relative paths for the settings stored in a profile."""

        root = f"{GSETTINGS_PATH_PREFIX}{profile}/"
        prefixes = [""]
        if include_apps:
            prefixes.extend(f"apps/{app}/" for app in self._list_dconf_directory(root + "apps/"))

        for prefix in prefixes:
            stored = self._list_dconf_directory(root + prefix) if prefix else None
            for schema in self._schemas:
                if schema != "voice" and (stored is None or schema in stored):
                    yield schema, prefix + schema

            if stored is None or "voice-sets" in stored:
                sets = self._list_dconf_directory(root + prefix + "voice-sets/")
                if not prefix and PRIMARY_VOICE_SET not in sets:
                    sets.append(PRIMARY_VOICE_SET)
                for name in sets:
                    for voice_type in VOICE_TYPES:
                        yield "voice", prefix + self.voice_set_sub_path(voice_type, name)

            if stored is None or "extensions" in stored:
                for name in self._list_dconf_directory(root + prefix + "extensions/"):
                    yield "extensions", f"{prefix}extensions/{name}"

    @staticmethod
    def _stage_profile_values(changes: _ProfileValues, *, reset: bool = False) -> bool:
        """Checks and queues all writes on private settings objects."""

        for settings, values in changes.items():
            settings.delay()
            for key, value in values.items():
                if reset:
                    if not settings.is_writable(key):
                        return False
                    settings.reset(key)
                elif not settings.set_value(key, value):
                    return False
        return True

    @staticmethod
    def _apply_profile_values(changes: _ProfileValues, *, reset: bool = False) -> bool:
        """Applies the queued writes and checks the stored values."""

        for settings in changes:
            settings.apply()
        Gio.Settings.sync()  # pylint: disable=no-value-for-parameter
        return all(
            settings.get_user_value(key) == (None if reset else value)
            for settings, values in changes.items()
            for key, value in values.items()
        )

    def _clear_profile_values(self, saved: _ProfileValues) -> bool:
        """Clears only the keys included in the saved copy."""

        return self._stage_profile_values(saved, reset=True) and self._apply_profile_values(
            saved, reset=True
        )

    def copy_profile_settings(
        self,
        old_name: str,
        new_label: str,
        new_internal_name: str,
        *,
        copy_apps: bool = False,
        rename: bool = False,
    ) -> bool:
        """Saves a new profile and, on rename, clears the source only after verification."""

        source = self.sanitize_gsettings_path(old_name)
        target = self.sanitize_gsettings_path(new_internal_name)
        if not source or not target or (target == source and not rename):
            return False

        metadata = self.get_settings("metadata", target)
        if metadata is None:
            return False
        writes: _ProfileValues = {}
        originals: _ProfileValues = {}
        if source != target:
            Gio.Settings.sync()  # pylint: disable=no-value-for-parameter
            try:
                if self._list_dconf_directory(f"{GSETTINGS_PATH_PREFIX}{target}/"):
                    return False
                for schema, path in self._iter_profile_paths(
                    source, include_apps=copy_apps or rename
                ):
                    settings = self.get_settings(schema, source, path)
                    if settings is None:
                        return False
                    values = self._user_values(settings)
                    if not values:
                        continue
                    if rename:
                        originals[settings] = values
                    if path != "metadata":
                        dest = self.get_settings(schema, target, path)
                        if dest is None:
                            return False
                        writes[dest] = values
            except (OSError, subprocess.SubprocessError):
                return False

        writes[metadata] = {
            "display-name": GLib.Variant("s", new_label),
            "internal-name": GLib.Variant("s", new_internal_name),
        }
        if not self._stage_profile_values(writes):
            return False
        if originals and not self._stage_profile_values(originals, reset=True):
            return False

        if not self._apply_profile_values(writes):
            if source != target:
                self._clear_profile_values(writes)
            return False
        if originals and not self._apply_profile_values(originals, reset=True):
            # Keep the verified copy if we cannot restore the old profile.
            if self._stage_profile_values(originals) and self._apply_profile_values(originals):
                self._clear_profile_values(writes)
            return False
        self.clear_value_cache()
        return True

    def rename_profile(self, old_name: str, new_label: str, new_internal_name: str) -> bool:
        """Renames a profile, moving its settings only if the path changes."""

        return self.copy_profile_settings(old_name, new_label, new_internal_name, rename=True)

    @staticmethod
    def _user_values(settings: Gio.Settings) -> dict[str, GLib.Variant]:
        """Returns only the keys explicitly set by the user."""

        return {
            key: value
            for key in settings.props.settings_schema.list_keys()
            if (value := settings.get_user_value(key)) is not None
        }

    def reset_profile(self, profile_name: str) -> bool:
        """Resets all saved profile settings, including those for individual apps."""

        profile = self.sanitize_gsettings_path(profile_name)
        if not profile:
            return False
        Gio.Settings.sync()  # pylint: disable=no-value-for-parameter
        saved = {}
        try:
            for schema, path in self._iter_profile_paths(profile, include_apps=True):
                settings = self.get_settings(schema, profile, path)
                if settings is None:
                    return False
                if values := self._user_values(settings):
                    saved[settings] = values
        except (OSError, subprocess.SubprocessError):
            return False
        return self._clear_profile_values(saved)


class GSettingsSchemaHandle:
    """Encapsulates a GSettings schema and provides layered lookup."""

    def __init__(
        self,
        schema_id: str,
        path_suffix: str,
    ) -> None:
        self._schema_id = schema_id
        self._path_suffix = path_suffix
        self._schema: Gio.SettingsSchema | None = None
        self._cache: dict[str, Gio.Settings] = {}

    def get_schema_id(self) -> str:
        """Returns the schema ID for this handle."""
        return self._schema_id

    def get_schema(self) -> Gio.SettingsSchema | None:
        """Returns the GSettings schema, or None if not installed."""

        if self._schema is not None:
            return self._schema

        source = Gio.SettingsSchemaSource.get_default()  # pylint: disable=no-value-for-parameter
        if source is None:
            tokens = ["GSETTINGS REGISTRY: Schema source not available for", self._schema_id]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return None

        self._schema = source.lookup(self._schema_id, True)
        if self._schema is None:
            tokens = ["GSETTINGS REGISTRY: Schema", self._schema_id, "not found"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        else:
            tokens = ["GSETTINGS REGISTRY: Schema", self._schema_id, "loaded"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return self._schema

    def has_key(self, key: str) -> bool:
        """Returns True if the schema has the given key."""

        schema = self.get_schema()
        if schema is None:
            return False
        return schema.has_key(key)

    def _build_profile_path(self, profile: str, sub_path: str = "") -> str:
        """Returns the dconf path for a profile."""
        profile = GSettingsRegistry.sanitize_gsettings_path(profile)
        suffix = sub_path or self._path_suffix
        return f"{GSETTINGS_PATH_PREFIX}{profile}/{suffix}/"

    def _build_app_path(self, app_name: str, profile: str, sub_path: str = "") -> str:
        """Returns the dconf path for an app override."""

        profile = GSettingsRegistry.sanitize_gsettings_path(profile)
        app_name = GSettingsRegistry.sanitize_gsettings_path(app_name)
        suffix = sub_path or self._path_suffix
        return f"{GSETTINGS_PATH_PREFIX}{profile}/apps/{app_name}/{suffix}/"

    def _get_for_path(self, path: str) -> Gio.Settings | None:
        """Returns Gio.Settings for a specific dconf path, with caching."""

        if path in self._cache:
            return self._cache[path]

        if self.get_schema() is None:
            return None

        gs = Gio.Settings.new_with_path(self._schema_id, path)
        gs.connect("changed", lambda *args: get_registry().clear_value_cache())
        self._cache[path] = gs
        return gs

    def get_for_profile(self, profile: str, sub_path: str = "") -> Gio.Settings | None:
        """Returns Gio.Settings for a profile."""

        path = self._build_profile_path(profile, sub_path)
        return self._get_for_path(path)

    def get_for_app(
        self,
        app_name: str,
        profile: str = "default",
        sub_path: str = "",
    ) -> Gio.Settings | None:
        """Returns Gio.Settings for an app override within a profile."""

        path = self._build_app_path(app_name, profile, sub_path)
        return self._get_for_path(path)

    @staticmethod
    def _log_schema_handle(
        suffix: str, key: str, value: object, app: str, profile: str, checked: tuple[str, ...]
    ) -> None:
        if debug.debugLevel > debug.LEVEL_INFO:
            return
        tokens = [
            "GSETTINGS SCHEMA HANDLE:",
            SettingPath(suffix, key),
            "= ",
            SettingValue(value),
            SettingSource(app, profile, checked),
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _layered_get(
        self,
        key: str,
        extractor: Callable[[Gio.Settings, str], _T],
        sub_path: str = "",
        *,
        app_name: str | None = None,
    ) -> _T | None:
        """Returns the value from layered lookup (app -> profile -> default), or None."""

        if not self.has_key(key):
            return None

        registry = get_registry()
        if app_name is None:
            app_name = registry.get_active_app()
        profile = registry.get_active_profile()

        suffix = self._path_suffix
        checked: list[str] = []

        # Layer 1: App-specific override
        if app_name:
            gs = self.get_for_app(app_name, profile, sub_path)
            if gs is not None and gs.get_user_value(key) is not None:
                value = extractor(gs, key)
                self._log_schema_handle(suffix, key, value, app_name, profile, ())
                return value
            checked.append(f"app:{app_name}")

        # Layer 2: Current profile
        gs = self.get_for_profile(profile, sub_path)
        if gs is not None and gs.get_user_value(key) is not None:
            value = extractor(gs, key)
            self._log_schema_handle(suffix, key, value, "", profile, tuple(checked))
            return value
        checked.append(f"profile:{profile}")

        # Layer 3: Default profile (if current is not default)
        if profile != "default":
            gs = self.get_for_profile("default", sub_path)
            if gs is not None and gs.get_user_value(key) is not None:
                value = extractor(gs, key)
                self._log_schema_handle(suffix, key, value, "", "default fallback", tuple(checked))
                return value
            checked.append("profile:default")

        tokens = [
            "GSETTINGS SCHEMA HANDLE:",
            suffix,
            "/",
            key,
            "not set [",
            ", ".join(checked),
            "]",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return None

    def get_boolean(self, key: str, sub_path: str = "", app_name: str | None = None) -> bool | None:
        """Returns a boolean via layered lookup, or None."""
        return self._layered_get(key, lambda gs, k: gs.get_boolean(k), sub_path, app_name=app_name)

    def get_string(self, key: str, sub_path: str = "", app_name: str | None = None) -> str | None:
        """Returns a string via layered lookup, or None."""
        return self._layered_get(key, lambda gs, k: gs.get_string(k), sub_path, app_name=app_name)

    def get_int(self, key: str, sub_path: str = "", app_name: str | None = None) -> int | None:
        """Returns an int via layered lookup, or None."""
        return self._layered_get(key, lambda gs, k: gs.get_int(k), sub_path, app_name=app_name)

    def get_double(self, key: str, sub_path: str = "", app_name: str | None = None) -> float | None:
        """Returns a double via layered lookup, or None."""
        return self._layered_get(key, lambda gs, k: gs.get_double(k), sub_path, app_name=app_name)

    def get_strv(
        self,
        key: str,
        sub_path: str = "",
        app_name: str | None = None,
    ) -> list[str] | None:
        """Returns a string array via layered lookup, or None."""
        return self._layered_get(key, lambda gs, k: gs.get_strv(k), sub_path, app_name=app_name)

    def _layered_get_dict(
        self,
        key: str,
        sub_path: str = "",
        app_name: str | None = None,
    ) -> dict[str, _DictionaryValue] | None:
        """Returns a merged dict from default-profile, profile, and app layers.

        Later layers override earlier ones via dict merge, so profile entries
        shadow inherited default-profile entries (e.g. [] unbinds a keybinding).
        """

        if not self.has_key(key):
            return None

        registry = get_registry()
        if app_name is None:
            app_name = registry.get_active_app()
        profile = registry.get_active_profile()

        suffix = self._path_suffix
        result: dict[str, _DictionaryValue] = {}
        found_any = False

        if profile != "default":
            gs = self.get_for_profile("default", sub_path)
            if gs is not None:
                variant = gs.get_user_value(key)
                if variant is not None:
                    result |= variant.unpack()
                    found_any = True

        gs = self.get_for_profile(profile, sub_path)
        if gs is not None:
            variant = gs.get_user_value(key)
            if variant is not None:
                result |= variant.unpack()
                found_any = True

        if app_name:
            gs = self.get_for_app(app_name, profile, sub_path)
            if gs is not None:
                variant = gs.get_user_value(key)
                if variant is not None:
                    result |= variant.unpack()
                    found_any = True

        if not found_any:
            tokens: list[str | int] = [
                "GSETTINGS SCHEMA HANDLE:",
                suffix,
                "/",
                key,
                "no dict values set",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return None

        tokens = [
            "GSETTINGS SCHEMA HANDLE:",
            suffix,
            "/",
            key,
            "merged dict (",
            len(result),
            "entries)",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    def get_dict(
        self, key: str, sub_path: str = "", app_name: str | None = None
    ) -> dict[str, _DictionaryValue] | None:
        """Returns a merged dict via layered lookup, or None."""

        return self._layered_get_dict(key, sub_path, app_name)

    def _set_value(
        self,
        key: str,
        writer: Callable[[Gio.Settings, str], None],
        sub_path: str = "",
    ) -> bool:
        """Sets a value in the current profile."""

        if not self.has_key(key):
            return False

        profile = get_registry().get_active_profile()
        gs = self.get_for_profile(profile, sub_path)
        if gs is None:
            return False

        writer(gs, key)
        get_registry().clear_value_cache()
        return True

    def set_boolean(self, key: str, *, value: bool, sub_path: str = "") -> bool:
        """Sets a boolean in the current profile."""
        return self._set_value(key, lambda gs, k: gs.set_boolean(k, value), sub_path)

    def set_string(self, key: str, value: str, sub_path: str = "") -> bool:
        """Sets a string in the current profile."""
        return self._set_value(key, lambda gs, k: gs.set_string(k, value), sub_path)

    def set_int(self, key: str, value: int, sub_path: str = "") -> bool:
        """Sets an int in the current profile."""
        return self._set_value(key, lambda gs, k: gs.set_int(k, value), sub_path)

    def set_double(self, key: str, value: float, sub_path: str = "") -> bool:
        """Sets a double in the current profile."""
        return self._set_value(key, lambda gs, k: gs.set_double(k, value), sub_path)


_registry: GSettingsRegistry = GSettingsRegistry()


def get_registry() -> GSettingsRegistry:
    """Returns the GSettingsRegistry singleton."""

    return _registry
