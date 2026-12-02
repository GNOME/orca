# Unit tests for gsettings_registry.py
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

# pylint: disable=wrong-import-position
# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access
# pylint: disable=too-many-lines

"""Unit tests for gsettings_registry.py."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestSanitizeGsettingsPath:
    """Tests for sanitize_gsettings_path."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    @pytest.mark.parametrize(
        "input_name,expected",
        [
            ("default", "default"),
            ("Default", "default"),
            ("MY_PROFILE", "my-profile"),
            ("Hello World", "hello-world"),
            ("based_on_italian,_or_is_it?", "based-on-italian-or-is-it"),
            ("--leading--", "leading"),
            ("trailing--", "trailing"),
            ("  spaces  ", "spaces"),
            ("a--b---c", "a-b-c"),
            ("simple", "simple"),
            ("CamelCase", "camelcase"),
            ("with.dots.here", "with-dots-here"),
            ("Firefox", "firefox"),
        ],
    )
    def test_sanitize_gsettings_path(
        self,
        test_context: OrcaTestContext,
        input_name: str,
        expected: str,
    ) -> None:
        """Test sanitize_gsettings_path with various inputs."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        assert get_registry().sanitize_gsettings_path(input_name) == expected


@pytest.mark.unit
class TestActiveState:
    """Tests for set_active_app/get_active_app and set_active_profile/get_active_profile."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies and return essential modules."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        return test_context.setup_shared_dependencies(additional_modules)

    def test_default_profile_is_default(self, test_context: OrcaTestContext) -> None:
        """Test that the default active profile is 'default'."""

        self._setup(test_context)
        from orca import gsettings_registry

        assert gsettings_registry.get_registry().get_active_profile() == "default"

    def test_default_app_is_none(self, test_context: OrcaTestContext) -> None:
        """Test that the default active app is None."""

        self._setup(test_context)
        from orca import gsettings_registry

        assert gsettings_registry.get_registry().get_active_app() is None

    def test_set_active_profile(self, test_context: OrcaTestContext) -> None:
        """Test set_active_profile updates the stored profile."""

        self._setup(test_context)
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_active_profile("spanish")
        assert gsettings_registry.get_registry().get_active_profile() == "spanish"
        gsettings_registry.get_registry().set_active_profile("default")

    def test_set_active_app(self, test_context: OrcaTestContext) -> None:
        """Test set_active_app updates the stored app name."""

        self._setup(test_context)
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_active_app("Firefox")
        assert gsettings_registry.get_registry().get_active_app() == "Firefox"
        gsettings_registry.get_registry().set_active_app(None)

    def test_set_active_profile_notifies_observers(self, test_context: OrcaTestContext) -> None:
        """Test set_active_profile invokes registered profile-change observers."""

        self._setup(test_context)
        from orca import gsettings_registry

        calls = []
        registry = gsettings_registry.get_registry()
        registry.add_profile_change_observer(calls.append)
        registry.set_active_profile("spanish")
        registry.set_active_profile("default")
        assert calls == ["spanish", "default"]

    def test_set_active_app_empty_string_becomes_none(self, test_context: OrcaTestContext) -> None:
        """Test set_active_app treats empty string as None."""

        self._setup(test_context)
        from orca import gsettings_registry

        gsettings_registry.get_registry().set_active_app("")
        assert gsettings_registry.get_registry().get_active_app() is None


@pytest.mark.unit
class TestGsettingDecorator:
    """Tests for the @gsetting decorator and registry."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_decorator_registers_metadata(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting decorator populates the registry."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(
            key="test-key",
            schema="test-schema",
            gtype="b",
            default=True,
            summary="Test",
        )
        def some_getter():
            return True

        assert ("test-schema", "test-key") in registry._descriptors
        desc = registry._descriptors[("test-schema", "test-key")]
        assert desc.gsettings_key == "test-key"
        assert desc.schema == "test-schema"
        assert desc.gtype == "b"
        assert desc.default is True
        assert desc.migration_key is None
        assert desc.user_visible is True
        assert desc.preserve_default is False

        # Clean up
        del registry._descriptors[("test-schema", "test-key")]

    @pytest.mark.parametrize("preserve_default", [False, True])
    @pytest.mark.parametrize("stored_value", [None, False, True])
    @pytest.mark.parametrize(
        "profile,app_name", [("default", ""), ("work", ""), ("default", "app")]
    )
    def test_save_preserves_explicit_defaults_when_requested(
        self,
        test_context: OrcaTestContext,
        preserve_default: bool,
        stored_value: bool | None,
        profile: str,
        app_name: str,
    ) -> None:
        """Preserve opted-in keys across saves without changing ordinary default removal."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()

        @registry.gsetting(
            key="enabled",
            schema="test",
            gtype="b",
            default=False,
            summary="Test",
            preserve_default=preserve_default,
        )
        def getter():
            return False

        state = {"value": stored_value}
        gs = test_context.Mock()
        gs.get_boolean.side_effect = lambda _key: bool(state["value"])
        gs.get_user_value.side_effect = lambda _key: state["value"]
        gs.set_boolean.side_effect = lambda _key, value: state.update(value=value)
        gs.reset.side_effect = lambda _key: state.update(value=None)
        global_gs = test_context.Mock()
        global_gs.get_boolean.return_value = False
        test_context.patch_object(
            registry,
            "get_settings",
            side_effect=lambda _schema, _profile, **kwargs: (
                gs if kwargs.get("app_name", "") == app_name else global_gs
            ),
        )

        registry.save_schema("test", {"enabled": False}, profile, app_name, profile == "default")

        if preserve_default:
            assert state["value"] is False
            gs.reset.assert_not_called()
            assert gs.set_boolean.call_count == int(stored_value is not False)
            registry.save_schema(
                "test", {"enabled": False}, profile, app_name, profile == "default"
            )
            assert gs.set_boolean.call_count == int(stored_value is not False)
        elif profile == "default" or app_name or stored_value is None:
            assert state["value"] is None
        else:
            assert state["value"] is False

    def test_decorator_registers_hidden_setting(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting records that a setting should not be exposed to users."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(
            key="hidden",
            schema="test",
            gtype="b",
            default=False,
            summary="Test",
            user_visible=False,
        )
        def some_getter():
            return False

        assert registry._descriptors[("test", "hidden")].user_visible is False

        del registry._descriptors[("test", "hidden")]

    def test_decorator_registers_migration_key(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting decorator stores migration_key in the descriptor."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(
            key="test-sk",
            schema="test",
            gtype="b",
            default=True,
            summary="Test",
            migration_key="enableTestSetting",
        )
        def some_getter():
            return True

        desc = registry._descriptors[("test", "test-sk")]
        assert desc.migration_key == "enableTestSetting"

        del registry._descriptors[("test", "test-sk")]

    def test_decorator_migration_key_defaults_to_none(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting decorator defaults migration_key to None when omitted."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(key="test-no-sk", schema="test", gtype="s", default="", summary="Test")
        def some_getter():
            return ""

        desc = registry._descriptors[("test", "test-no-sk")]
        assert desc.migration_key is None

        del registry._descriptors[("test", "test-no-sk")]

    def test_decorator_preserves_function(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting decorator returns the function unchanged."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(key="test-key2", schema="test", gtype="s", default="", summary="Test")
        def my_func():
            return "hello"

        assert my_func() == "hello"
        assert my_func.gsetting_key == "test-key2"  # type: ignore[attr-defined]

        del registry._descriptors[("test", "test-key2")]

    def test_decorator_with_voice_type(self, test_context: OrcaTestContext) -> None:
        """Test @gsetting decorator handles voice_type parameter."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(
            key="test-voice-key",
            schema="voice",
            gtype="i",
            default=50,
            summary="Test",
            voice_type="default",
        )
        def voice_getter():
            return 50

        desc = registry._descriptors[("voice", "test-voice-key")]
        assert desc.voice_type == "default"

        del registry._descriptors[("voice", "test-voice-key")]


@pytest.mark.unit
class TestVariantDict:
    """Tests for a{sv} value encoding."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_variant_dict_encodes_supported_values(self, test_context: OrcaTestContext) -> None:
        """Test supported Python values are wrapped as GLib variants."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        result = GSettingsRegistry._variant_dict(
            {
                "enabled": True,
                "count": 3,
                "scale": 1.5,
                "name": "orca",
                "items": ["one", "two"],
                "details": {"enabled": True, "count": 3, "scale": 1.5, "name": "orca"},
            }
        )

        assert {key: value.unpack() for key, value in result.items()} == {
            "enabled": True,
            "count": 3,
            "scale": 1.5,
            "name": "orca",
            "items": ["one", "two"],
            "details": {"enabled": True, "count": 3, "scale": 1.5, "name": "orca"},
        }

    def test_variant_dict_rejects_unsupported_values(self, test_context: OrcaTestContext) -> None:
        """Test unsupported values raise TypeError."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        with pytest.raises(TypeError):
            GSettingsRegistry._variant_dict({"bad-list": {"value": ["one"]}})

        with pytest.raises(TypeError):
            GSettingsRegistry._variant_dict({"bad-key": {1: "one"}})


@pytest.mark.unit
class TestGSettingsSchemaHandle:
    """Tests for GSettingsSchemaHandle."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        return test_context.setup_shared_dependencies(additional_modules)

    def test_get_schema_returns_none_when_source_unavailable(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test get_schema returns None when GSettings schema source is unavailable."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        # Schema won't exist in test environment unless installed
        # Force it to return None by patching
        test_context.patch_object(handle, "get_schema", return_value=None)
        assert handle.get_schema() is None

    def test_has_key_returns_false_without_schema(self, test_context: OrcaTestContext) -> None:
        """Test has_key returns False when schema unavailable."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        test_context.patch_object(handle, "get_schema", return_value=None)
        assert handle.has_key("some-key") is False

    def test_has_key_delegates_to_schema(self, test_context: OrcaTestContext) -> None:
        """Test has_key delegates to schema.has_key."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)
        assert handle.has_key("existing-key") is True
        mock_schema.has_key.assert_called_with("existing-key")

    def test_build_profile_path(self, test_context: OrcaTestContext) -> None:
        """Test _build_profile_path produces correct dconf path."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.TypingEcho", "typing-echo")
        assert handle._build_profile_path("default") == "/org/gnome/orca/default/typing-echo/"
        assert handle._build_profile_path("Spanish") == "/org/gnome/orca/spanish/typing-echo/"

    def test_build_profile_path_with_sub_path(self, test_context: OrcaTestContext) -> None:
        """Test _build_profile_path with sub_path override."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Voice", "voices")
        from orca.gsettings_registry import GSettingsRegistry

        path = handle._build_profile_path(
            "default", sub_path=GSettingsRegistry.voice_set_sub_path("uppercase")
        )
        assert path == "/org/gnome/orca/default/voice-sets/primary/uppercase/"

    def test_build_app_path(self, test_context: OrcaTestContext) -> None:
        """Test _build_app_path produces correct dconf path."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Speech", "speech")
        path = handle._build_app_path("Firefox", "default")
        assert path == "/org/gnome/orca/default/apps/firefox/speech/"

    def test_build_app_path_with_sub_path(self, test_context: OrcaTestContext) -> None:
        """Test _build_app_path with sub_path override."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Voice", "voices")
        path = handle._build_app_path(
            "Firefox", "spanish", sub_path=GSettingsRegistry.voice_set_sub_path("default")
        )
        assert path == "/org/gnome/orca/spanish/apps/firefox/voice-sets/primary/default/"

    def test_get_for_profile_returns_none_without_schema(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test get_for_profile returns None when schema unavailable."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        test_context.patch_object(handle, "get_schema", return_value=None)
        assert handle.get_for_profile("default") is None

    def test_get_boolean_returns_none_without_schema(self, test_context: OrcaTestContext) -> None:
        """Test get_boolean returns None when schema unavailable."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        test_context.patch_object(handle, "get_schema", return_value=None)
        assert handle.get_boolean("some-key") is None

    def test_set_boolean_returns_false_without_schema(self, test_context: OrcaTestContext) -> None:
        """Test set_boolean returns False when schema unavailable."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        test_context.patch_object(handle, "get_schema", return_value=None)
        assert handle.set_boolean("some-key", True) is False

    def test_layered_get_app_override_wins(self, test_context: OrcaTestContext) -> None:
        """Test layered getter returns app-specific value when set."""

        self._setup(test_context)

        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")

        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        # Set context: app is "Firefox", profile is "default"
        gsettings_registry.get_registry().set_active_app("Firefox")
        gsettings_registry.get_registry().set_active_profile("default")

        # App GSettings has the value
        mock_app_gs = test_context.Mock()
        mock_app_variant = test_context.Mock()
        mock_app_gs.get_user_value.return_value = mock_app_variant
        mock_app_gs.get_boolean.return_value = False

        # Profile GSettings also has a value (should be ignored)
        mock_profile_gs = test_context.Mock()
        mock_profile_variant = test_context.Mock()
        mock_profile_gs.get_user_value.return_value = mock_profile_variant
        mock_profile_gs.get_boolean.return_value = True

        test_context.patch_object(handle, "get_for_app", return_value=mock_app_gs)
        test_context.patch_object(handle, "get_for_profile", return_value=mock_profile_gs)

        result = handle.get_boolean("some-key")
        assert result is False  # App value wins
        gsettings_registry.get_registry().set_active_app(None)

    def test_layered_get_profile_fallback(self, test_context: OrcaTestContext) -> None:
        """Test layered getter falls back to profile when app has no user value."""

        self._setup(test_context)

        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")

        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app("Firefox")
        gsettings_registry.get_registry().set_active_profile("default")

        # App GSettings has no user value
        mock_app_gs = test_context.Mock()
        mock_app_gs.get_user_value.return_value = None

        # Profile GSettings has the value
        mock_profile_gs = test_context.Mock()
        mock_profile_variant = test_context.Mock()
        mock_profile_gs.get_user_value.return_value = mock_profile_variant
        mock_profile_gs.get_boolean.return_value = True

        test_context.patch_object(handle, "get_for_app", return_value=mock_app_gs)
        test_context.patch_object(handle, "get_for_profile", return_value=mock_profile_gs)

        result = handle.get_boolean("some-key")
        assert result is True
        gsettings_registry.get_registry().set_active_app(None)

    def test_layered_get_default_profile_fallback(self, test_context: OrcaTestContext) -> None:
        """Test layered getter falls back to default profile for non-default profiles."""

        self._setup(test_context)

        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")

        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("spanish")

        # Spanish profile has no user value
        mock_spanish_gs = test_context.Mock()
        mock_spanish_gs.get_user_value.return_value = None

        # Default profile has the value
        mock_default_gs = test_context.Mock()
        mock_default_variant = test_context.Mock()
        mock_default_gs.get_user_value.return_value = mock_default_variant
        mock_default_gs.get_boolean.return_value = True

        def get_for_profile_side_effect(profile, _sub_path=""):
            if profile == "spanish":
                return mock_spanish_gs
            return mock_default_gs

        test_context.patch_object(
            handle,
            "get_for_profile",
            side_effect=get_for_profile_side_effect,
        )

        result = handle.get_boolean("some-key")
        assert result is True
        gsettings_registry.get_registry().set_active_profile("default")

    def test_layered_get_returns_none_when_nothing_set(self, test_context: OrcaTestContext) -> None:
        """Test layered getter returns None when no layer has a user value."""

        self._setup(test_context)

        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")

        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("default")

        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None
        test_context.patch_object(handle, "get_for_profile", return_value=mock_gs)

        result = handle.get_boolean("some-key")
        assert result is None

    def test_get_string_layered(self, test_context: OrcaTestContext) -> None:
        """Test get_string uses layered lookup."""

        self._setup(test_context)

        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")

        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("default")

        mock_gs = test_context.Mock()
        mock_variant = test_context.Mock()
        mock_gs.get_user_value.return_value = mock_variant
        mock_gs.get_string.return_value = "voxin"
        test_context.patch_object(handle, "get_for_profile", return_value=mock_gs)

        result = handle.get_string("synthesizer")
        assert result == "voxin"


@pytest.mark.unit
class TestSettingsMappings:
    """Tests for settings mappings registration."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_register_and_get_mappings(self, test_context: OrcaTestContext) -> None:
        """Test register_settings_mappings and _get_settings_mappings."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingsMapping, get_registry

        registry = get_registry()

        mappings = [
            SettingsMapping("enableFoo", "foo-enabled", "b", True),
            SettingsMapping("barLevel", "bar-level", "s", "none"),
        ]
        registry.register_settings_mappings("test-schema", mappings)
        assert registry._get_settings_mappings("test-schema") == mappings
        assert not registry._get_settings_mappings("nonexistent")

        del registry._mappings["test-schema"]


@pytest.mark.unit
class TestBuildMappingsFromDescriptors:
    """Tests for auto-generating SettingsMapping from @gsetting descriptors."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_builds_mappings_from_descriptors(self, test_context: OrcaTestContext) -> None:
        """Test _build_mappings_from_descriptors creates SettingsMapping from descriptors."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, get_registry

        registry = get_registry()

        registry._descriptors[("my-schema", "foo-enabled")] = SettingDescriptor(
            gsettings_key="foo-enabled",
            schema="my-schema",
            gtype="b",
            default=True,
            migration_key="enableFoo",
        )
        registry._descriptors[("my-schema", "bar-level")] = SettingDescriptor(
            gsettings_key="bar-level",
            schema="my-schema",
            gtype="i",
            default=50,
            migration_key="barLevel",
        )
        try:
            mappings = registry._build_mappings_from_descriptors("my-schema")
            assert len(mappings) == 2

            by_gs_key = {m.gs_key: m for m in mappings}
            assert "foo-enabled" in by_gs_key
            assert by_gs_key["foo-enabled"].migration_key == "enableFoo"
            assert by_gs_key["foo-enabled"].gtype == "b"
            assert by_gs_key["foo-enabled"].default is True
            assert by_gs_key["foo-enabled"].enum_map is None

            assert "bar-level" in by_gs_key
            assert by_gs_key["bar-level"].migration_key == "barLevel"
            assert by_gs_key["bar-level"].gtype == "i"
            assert by_gs_key["bar-level"].default == 50
        finally:
            registry._descriptors.pop(("my-schema", "foo-enabled"), None)
            registry._descriptors.pop(("my-schema", "bar-level"), None)

    def test_skips_descriptors_without_migration_key(self, test_context: OrcaTestContext) -> None:
        """Test _build_mappings_from_descriptors skips descriptors with migration_key=None."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, get_registry

        registry = get_registry()

        registry._descriptors[("my-schema", "has-key")] = SettingDescriptor(
            gsettings_key="has-key",
            schema="my-schema",
            gtype="b",
            default=True,
            migration_key="enableHasKey",
        )
        registry._descriptors[("my-schema", "no-key")] = SettingDescriptor(
            gsettings_key="no-key",
            schema="my-schema",
            gtype="b",
            default=False,
            migration_key=None,
        )
        try:
            mappings = registry._build_mappings_from_descriptors("my-schema")
            assert len(mappings) == 1
            assert mappings[0].migration_key == "enableHasKey"
        finally:
            registry._descriptors.pop(("my-schema", "has-key"), None)
            registry._descriptors.pop(("my-schema", "no-key"), None)

    def test_skips_descriptors_from_other_schemas(self, test_context: OrcaTestContext) -> None:
        """Test _build_mappings_from_descriptors only includes matching schema."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, get_registry

        registry = get_registry()

        registry._descriptors[("schema-a", "enabled")] = SettingDescriptor(
            gsettings_key="enabled",
            schema="schema-a",
            gtype="b",
            default=True,
            migration_key="enableA",
        )
        registry._descriptors[("schema-b", "enabled")] = SettingDescriptor(
            gsettings_key="enabled",
            schema="schema-b",
            gtype="b",
            default=False,
            migration_key="enableB",
        )
        try:
            mappings_a = registry._build_mappings_from_descriptors("schema-a")
            assert len(mappings_a) == 1
            assert mappings_a[0].migration_key == "enableA"

            mappings_b = registry._build_mappings_from_descriptors("schema-b")
            assert len(mappings_b) == 1
            assert mappings_b[0].migration_key == "enableB"
        finally:
            registry._descriptors.pop(("schema-a", "enabled"), None)
            registry._descriptors.pop(("schema-b", "enabled"), None)

    def test_builds_enum_map_from_registered_enum(self, test_context: OrcaTestContext) -> None:
        """Test _build_mappings_from_descriptors builds enum_map from registered enums."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, get_registry

        registry = get_registry()

        registry._enums["org.gnome.Orca.Verbosity"] = {"brief": 0, "verbose": 1}
        registry._descriptors[("my-schema", "verbosity")] = SettingDescriptor(
            gsettings_key="verbosity",
            schema="my-schema",
            gtype="",
            default=1,
            migration_key="verbosityLevel",
            genum="org.gnome.Orca.Verbosity",
        )
        try:
            mappings = registry._build_mappings_from_descriptors("my-schema")
            assert len(mappings) == 1
            assert mappings[0].enum_map == {0: "brief", 1: "verbose"}
        finally:
            registry._descriptors.pop(("my-schema", "verbosity"), None)
            registry._enums.pop("org.gnome.Orca.Verbosity", None)

    def test_returns_empty_list_for_unknown_schema(self, test_context: OrcaTestContext) -> None:
        """Test _build_mappings_from_descriptors returns [] for unknown schema."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mappings = registry._build_mappings_from_descriptors("nonexistent-schema")
        assert not mappings


@pytest.mark.unit
class TestGetSettingsMappingsFallback:
    """Tests for _get_settings_mappings fallback to descriptors."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_prefers_explicit_mappings(self, test_context: OrcaTestContext) -> None:
        """Test _get_settings_mappings prefers explicitly registered mappings."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, SettingsMapping, get_registry

        registry = get_registry()

        explicit = [SettingsMapping("enableFoo", "foo-enabled", "b", True)]
        registry.register_settings_mappings("test-pref", explicit)

        registry._descriptors[("test-pref", "foo-enabled")] = SettingDescriptor(
            gsettings_key="foo-enabled",
            schema="test-pref",
            gtype="b",
            default=False,
            migration_key="enableFoo",
        )
        try:
            result = registry._get_settings_mappings("test-pref")
            assert result is explicit
        finally:
            registry._mappings.pop("test-pref", None)
            registry._descriptors.pop(("test-pref", "foo-enabled"), None)

    def test_falls_back_to_descriptors(self, test_context: OrcaTestContext) -> None:
        """Test _get_settings_mappings falls back to descriptors when no explicit mappings."""

        self._setup(test_context)
        from orca.gsettings_registry import SettingDescriptor, get_registry

        registry = get_registry()

        registry._descriptors[("test-fb", "bar")] = SettingDescriptor(
            gsettings_key="bar",
            schema="test-fb",
            gtype="s",
            default="",
            migration_key="barSetting",
        )
        try:
            result = registry._get_settings_mappings("test-fb")
            assert len(result) == 1
            assert result[0].migration_key == "barSetting"
            assert result[0].gs_key == "bar"
        finally:
            registry._descriptors.pop(("test-fb", "bar"), None)


@pytest.mark.unit
class TestDescriptorKeyCollision:
    """Tests verifying (schema, key) tuple prevents collisions."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_same_key_different_schemas_coexist(self, test_context: OrcaTestContext) -> None:
        """Test that the same gsettings key in different schemas does not collide."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()

        @registry.gsetting(
            key="enabled",
            schema="braille",
            gtype="b",
            default=True,
            summary="Test",
            migration_key="enableBraille",
        )
        def get_braille_enabled():
            return True

        @registry.gsetting(
            key="enabled",
            schema="sound",
            gtype="b",
            default=True,
            summary="Test",
            migration_key="enableSound",
        )
        def get_sound_enabled():
            return True

        try:
            assert ("braille", "enabled") in registry._descriptors
            assert ("sound", "enabled") in registry._descriptors
            assert registry._descriptors[("braille", "enabled")].migration_key == "enableBraille"
            assert registry._descriptors[("sound", "enabled")].migration_key == "enableSound"
        finally:
            registry._descriptors.pop(("braille", "enabled"), None)
            registry._descriptors.pop(("sound", "enabled"), None)


@pytest.mark.unit
class TestRuntimeValues:
    """Tests for runtime value storage (set/get/clear)."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_get_returns_false_for_unset_key(self, test_context: OrcaTestContext) -> None:
        """Test get_runtime_value returns (False, None) for a key that was never set."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        found, value = registry.get_runtime_value("speech", "enable")
        assert found is False
        assert value is None

    def test_set_and_get_boolean(self, test_context: OrcaTestContext) -> None:
        """Test set_runtime_value stores a boolean retrievable by get_runtime_value."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "enable", False)
        found, value = registry.get_runtime_value("speech", "enable")
        assert found is True
        assert value is False

    def test_set_and_get_int(self, test_context: OrcaTestContext) -> None:
        """Test set_runtime_value stores an int value."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "repeated-character-limit", 4)
        found, value = registry.get_runtime_value("speech", "repeated-character-limit")
        assert found is True
        assert value == 4

    def test_set_and_get_string(self, test_context: OrcaTestContext) -> None:
        """Test set_runtime_value stores a string value."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "capitalization-style", "spell")
        found, value = registry.get_runtime_value("speech", "capitalization-style")
        assert found is True
        assert value == "spell"

    def test_set_overwrites_previous_value(self, test_context: OrcaTestContext) -> None:
        """Test set_runtime_value overwrites a previously stored value."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "enable", True)
        registry.set_runtime_value("speech", "enable", False)
        found, value = registry.get_runtime_value("speech", "enable")
        assert found is True
        assert value is False

    def test_clear_removes_all_values(self, test_context: OrcaTestContext) -> None:
        """Test clear_runtime_values removes all stored runtime values."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "enable", False)
        registry.set_runtime_value("braille", "enabled", True)
        registry.clear_runtime_values()
        found_speech, _ = registry.get_runtime_value("speech", "enable")
        found_braille, _ = registry.get_runtime_value("braille", "enabled")
        assert found_speech is False
        assert found_braille is False

    def test_different_schemas_are_independent(self, test_context: OrcaTestContext) -> None:
        """Test that the same key in different schemas stores independently."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("speech", "enable", True)
        registry.set_runtime_value("braille", "enable", False)
        _, speech_val = registry.get_runtime_value("speech", "enable")
        _, braille_val = registry.get_runtime_value("braille", "enable")
        assert speech_val is True
        assert braille_val is False

    def test_voice_type_specific_values(self, test_context: OrcaTestContext) -> None:
        """Test that voice-type-specific runtime values are stored independently."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry.set_runtime_value("voice", "rate", 50, voice_type="default")
        registry.set_runtime_value("voice", "rate", 75, voice_type="uppercase")

        found_default, val_default = registry.get_runtime_value(
            "voice",
            "rate",
            voice_type="default",
        )
        found_upper, val_upper = registry.get_runtime_value("voice", "rate", voice_type="uppercase")
        found_none, _ = registry.get_runtime_value("voice", "rate")

        assert found_default is True
        assert val_default == 50
        assert found_upper is True
        assert val_upper == 75
        assert found_none is False

    def test_singleton_set_and_get(self, test_context: OrcaTestContext) -> None:
        """Test set/get via the global singleton registry."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        registry.set_runtime_value("speech", "test-singleton-key", 42)
        found, value = registry.get_runtime_value("speech", "test-singleton-key")
        assert found is True
        assert value == 42
        registry.clear_runtime_values()


@pytest.mark.unit
class TestLayeredLookup:
    """Tests for GSettingsRegistry.layered_lookup."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_returns_none_when_schema_missing(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns None for an unknown schema."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        assert registry.layered_lookup("nonexistent", "key", "b") is None

    def test_returns_boolean(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns boolean from handle."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_boolean.return_value = True
        registry._handles["speech"] = mock_handle

        result = registry.layered_lookup("speech", "enabled", "b")
        assert result is True
        mock_handle.get_boolean.assert_called_once_with("enabled", "", None)

    def test_returns_string(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns string from handle."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_string.return_value = "voxin"
        registry._handles["speech"] = mock_handle

        result = registry.layered_lookup("speech", "synthesizer", "s")
        assert result == "voxin"
        mock_handle.get_string.assert_called_once_with("synthesizer", "", None)

    def test_returns_int(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns int from handle."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["typing-echo"] = "org.gnome.Orca.TypingEcho"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_int.return_value = 75
        registry._handles["typing-echo"] = mock_handle

        result = registry.layered_lookup("typing-echo", "rate", "i")
        assert result == 75

    def test_returns_double(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns double from handle."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["voice"] = "org.gnome.Orca.Voice"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_double.return_value = 7.5
        registry._handles["voice"] = mock_handle

        result = registry.layered_lookup("voice", "pitch", "d", voice_type="default")
        assert result == 7.5
        mock_handle.get_double.assert_called_once_with(
            "pitch",
            "voice-sets/primary/default",
            None,
        )

    def test_voice_sub_path(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup uses voice-sets/primary/{voice_type} sub_path for voice schema."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["voice"] = "org.gnome.Orca.Voice"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_int.return_value = 56
        registry._handles["voice"] = mock_handle

        result = registry.layered_lookup("voice", "rate", "i", voice_type="uppercase")
        assert result == 56
        mock_handle.get_int.assert_called_once_with("rate", "voice-sets/primary/uppercase", None)

    def test_enum_returns_string(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup returns string nick for enum settings."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_string.return_value = "verbose"
        registry._handles["speech"] = mock_handle

        result = registry.layered_lookup(
            "speech",
            "verbosity-level",
            "",
            genum="org.gnome.Orca.Verbosity",
        )
        assert result == "verbose"
        mock_handle.get_string.assert_called_once_with("verbosity-level", "", None)

    def test_passes_app_name_to_handle(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup checks app dconf first for explicit app_name."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["chat"] = "org.gnome.Orca.Chat"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_app_gs = mock_handle.get_for_app.return_value
        mock_app_gs.get_user_value.return_value = test_context.Mock()
        mock_app_gs.get_boolean.return_value = True
        registry._handles["chat"] = mock_handle

        result = registry.layered_lookup("chat", "speak-room-name", "b", app_name="Firefox")
        assert result is True
        mock_handle.get_for_app.assert_called_once_with(
            "Firefox",
            registry.get_active_profile(),
            "",
        )

    def test_app_name_none_uses_active_app(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup with app_name=None passes None (active app fallback)."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["chat"] = "org.gnome.Orca.Chat"
        registry.set_active_app("Pidgin")

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_boolean.return_value = False
        registry._handles["chat"] = mock_handle

        result = registry.layered_lookup("chat", "speak-room-name", "b")
        assert result is False
        mock_handle.get_boolean.assert_called_once_with("speak-room-name", "", None)

    def test_scalar_values_cached_until_explicit_clear(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test layered_lookup reuses scalar values until the cache is explicitly cleared."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_boolean.side_effect = [True, False]
        registry._handles["speech"] = mock_handle

        assert registry.layered_lookup("speech", "enabled", "b") is True
        assert registry.layered_lookup("speech", "enabled", "b") is True
        mock_handle.get_boolean.assert_called_once_with("enabled", "", None)

        registry.clear_value_cache()
        assert registry.layered_lookup("speech", "enabled", "b") is False

    def test_lookup_cache_includes_sub_path(self, test_context: OrcaTestContext) -> None:
        """Test layered_lookup keeps relocatable subpaths separate in the cache."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["extensions"] = "org.gnome.Orca.Extensions"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_dict.side_effect = [{"scope": "messages"}, {"scope": "objects"}]
        registry._handles["extensions"] = mock_handle

        assert registry.layered_lookup(
            "extensions",
            "settings",
            "a{sv}",
            sub_path="extensions/reverse-words",
        ) == {"scope": "messages"}
        assert registry.layered_lookup(
            "extensions",
            "settings",
            "a{sv}",
            sub_path="extensions/hello-world",
        ) == {"scope": "objects"}
        assert [call.args for call in mock_handle.get_dict.call_args_list] == [
            ("settings", "extensions/reverse-words", None),
            ("settings", "extensions/hello-world", None),
        ]

    def test_routine_manager_clear_preserves_lookup_cache(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test routine manager cache clearing does not clear GSettings lookup values."""

        self._setup(test_context)
        from orca import ax_cache_manager
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_boolean.side_effect = [True, False]
        registry._handles["speech"] = mock_handle

        assert registry.layered_lookup("speech", "enabled", "b") is True
        ax_cache_manager.get_manager().clear_cache_now("Unit test.")
        assert registry.layered_lookup("speech", "enabled", "b") is True
        mock_handle.get_boolean.assert_called_once_with("enabled", "", None)


@pytest.mark.unit
class TestLayeredGetDict:
    """Tests for GSettingsSchemaHandle._layered_get_dict merge semantics."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def _make_gs_with_entries(self, test_context, entries):
        """Creates a mock Gio.Settings with user_value for 'entries'."""

        gs = test_context.Mock()
        if entries is None:
            gs.get_user_value.return_value = None
        else:
            variant = test_context.Mock()
            variant.unpack.return_value = entries
            gs.get_user_value.return_value = variant
        return gs

    @pytest.mark.parametrize("profile", ["default", "work"])
    def test_explicit_app_lookup_merges_inherited_entries(
        self,
        test_context: OrcaTestContext,
        profile: str,
    ) -> None:
        """Explicit app lookups include app entries and preserve inherited pronunciations."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        test_context.patch_object(gsettings_registry, "get_registry", return_value=registry)
        registry.set_active_profile(profile)
        registry.set_active_app("orca")

        handle = GSettingsSchemaHandle("org.gnome.Orca.Pronunciations", "pronunciations")
        registry._handles["pronunciations"] = handle
        test_context.patch_object(handle, "has_key", return_value=True)

        default_entries = {"inherited": "default pronunciation", "overridden": "default"}
        profile_entries = {"profile": "work pronunciation", "overridden": "work"}
        app_entries = {"tst": "test", "overridden": "pluma"}
        profile_settings = {
            "default": self._make_gs_with_entries(test_context, default_entries),
            "work": self._make_gs_with_entries(test_context, profile_entries),
        }
        test_context.patch_object(
            handle,
            "get_for_profile",
            side_effect=lambda name, _sub_path="": profile_settings[name],
        )
        app_settings = self._make_gs_with_entries(test_context, app_entries)
        get_for_app = test_context.patch_object(
            handle,
            "get_for_app",
            side_effect=lambda name, *_args: app_settings if name == "pluma" else None,
        )

        expected = default_entries | (profile_entries if profile == "work" else {}) | app_entries
        assert (
            registry.layered_lookup(
                "pronunciations",
                "entries",
                "a{ss}",
                app_name="pluma",
                default={},
            )
            == expected
        )
        get_for_app.assert_called_with("pluma", profile, "")

    def test_non_default_profile_inherits_default(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test that dict lookup merges entries from the default profile as base."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("spanish")

        default_gs = self._make_gs_with_entries(test_context, {"a": "1", "b": "2"})
        spanish_gs = self._make_gs_with_entries(test_context, {"b": "3", "c": "4"})

        def get_for_profile(profile, _sub_path=""):
            if profile == "default":
                return default_gs
            return spanish_gs

        test_context.patch_object(handle, "get_for_profile", side_effect=get_for_profile)

        result = handle.get_dict("entries")
        assert result == {"a": "1", "b": "3", "c": "4"}
        gsettings_registry.get_registry().set_active_profile("default")

    def test_merges_profile_and_app(self, test_context: OrcaTestContext) -> None:
        """Test dict merge: profile | app (no default profile layer)."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app("Firefox")
        gsettings_registry.get_registry().set_active_profile("spanish")

        spanish_gs = self._make_gs_with_entries(test_context, {"b": "3"})
        app_gs = self._make_gs_with_entries(test_context, {"a": "5"})

        test_context.patch_object(handle, "get_for_profile", return_value=spanish_gs)
        test_context.patch_object(handle, "get_for_app", return_value=app_gs)

        result = handle.get_dict("entries")
        assert result == {"a": "5", "b": "3"}

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("default")

    def test_returns_none_when_no_layer_set(self, test_context: OrcaTestContext) -> None:
        """Test dict merge returns None when no layer has a value."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("default")

        empty_gs = self._make_gs_with_entries(test_context, None)
        test_context.patch_object(handle, "get_for_profile", return_value=empty_gs)

        result = handle.get_dict("entries")
        assert result is None

    def test_app_layer_wins_over_profile(self, test_context: OrcaTestContext) -> None:
        """Test dict merge: app-specific entries override profile entries."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app("Firefox")
        gsettings_registry.get_registry().set_active_profile("default")

        profile_gs = self._make_gs_with_entries(test_context, {"word": "old"})
        app_gs = self._make_gs_with_entries(test_context, {"word": "new"})

        test_context.patch_object(handle, "get_for_profile", return_value=profile_gs)
        test_context.patch_object(handle, "get_for_app", return_value=app_gs)

        result = handle.get_dict("entries")
        assert result == {"word": "new"}

        gsettings_registry.get_registry().set_active_app(None)

    def test_default_profile_only(self, test_context: OrcaTestContext) -> None:
        """Test dict merge with only default profile having entries."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsSchemaHandle

        handle = GSettingsSchemaHandle("org.gnome.Orca.Test", "test")
        mock_schema = test_context.Mock()
        mock_schema.has_key.return_value = True
        test_context.patch_object(handle, "get_schema", return_value=mock_schema)

        gsettings_registry.get_registry().set_active_app(None)
        gsettings_registry.get_registry().set_active_profile("default")

        profile_gs = self._make_gs_with_entries(test_context, {"hello": "hi"})
        test_context.patch_object(handle, "get_for_profile", return_value=profile_gs)

        result = handle.get_dict("entries")
        assert result == {"hello": "hi"}


@pytest.mark.unit
class TestGetPronunciations:
    """Tests for GSettingsRegistry.get_pronunciations."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_returns_empty_dict_when_no_schema(self, test_context: OrcaTestContext) -> None:
        """Test get_pronunciations returns {} when pronunciations schema is not registered."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        assert not registry.get_pronunciations("default")

    def test_returns_raw_dconf_pronunciations(self, test_context: OrcaTestContext) -> None:
        """Test get_pronunciations returns raw dconf format {word: replacement}."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        expected = {"hello": "hi", "world": "earth"}
        mock_variant = test_context.Mock()
        mock_variant.unpack.return_value = expected
        mock_gs.get_user_value.return_value = mock_variant

        test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        result = registry.get_pronunciations("default")
        assert result == expected

    def test_uses_active_profile_when_empty(self, test_context: OrcaTestContext) -> None:
        """Test get_pronunciations uses active profile when profile arg is empty."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        registry.set_active_profile("spanish")
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None

        mockget_settings = test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        registry.get_pronunciations()
        mockget_settings.assert_called_once_with("pronunciations", "spanish", "pronunciations", "")
        registry.set_active_profile("default")

    def test_passes_app_name(self, test_context: OrcaTestContext) -> None:
        """Test get_pronunciations passes app_name to get_settings."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None

        mockget_settings = test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        registry.get_pronunciations("default", "Firefox")
        mockget_settings.assert_called_once_with(
            "pronunciations",
            "default",
            "pronunciations",
            "Firefox",
        )

    def test_returns_empty_when_get_settings_returns_none(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test get_pronunciations returns {} when get_settings returns None."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        test_context.patch_object(registry, "get_settings", return_value=None)

        result = registry.get_pronunciations("default")
        assert not result

    def test_returns_empty_when_no_user_value(self, test_context: OrcaTestContext) -> None:
        """Test get_pronunciations returns {} when entries have no user value."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None
        test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        result = registry.get_pronunciations("default")
        assert not result


@pytest.mark.unit
class TestGetKeybindings:
    """Tests for GSettingsRegistry.get_keybindings."""

    def _setup(self, test_context: OrcaTestContext):
        """Set up dependencies."""

        additional_modules = [
            "orca.cmdnames",
            "orca.messages",
            "orca.object_properties",
            "orca.orca_gui_navlist",
            "orca.orca_i18n",
            "orca.AXHypertext",
            "orca.AXObject",
            "orca.AXTable",
            "orca.AXText",
            "orca.AXUtilities",
            "orca.input_event",
        ]
        test_context.setup_shared_dependencies(additional_modules)

    def test_returns_empty_dict_when_no_schema(self, test_context: OrcaTestContext) -> None:
        """Test get_keybindings returns {} when keybindings schema is not registered."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        assert not registry.get_keybindings("default")

    def test_returns_raw_dconf_keybindings(self, test_context: OrcaTestContext) -> None:
        """Test get_keybindings returns raw dconf format."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        expected = {
            "next_heading": [["h", "269", "0", "1"]],
            "prev_heading": [["h", "269", "0", "2"]],
        }
        mock_variant = test_context.Mock()
        mock_variant.unpack.return_value = expected
        mock_gs.get_user_value.return_value = mock_variant

        test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        result = registry.get_keybindings("default")
        assert result == expected

    def test_uses_active_profile_when_empty(self, test_context: OrcaTestContext) -> None:
        """Test get_keybindings uses active profile when profile arg is empty."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        registry.set_active_profile("spanish")
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None

        mockget_settings = test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        registry.get_keybindings()
        mockget_settings.assert_called_once_with("keybindings", "spanish", "keybindings", "")
        registry.set_active_profile("default")

    def test_passes_app_name(self, test_context: OrcaTestContext) -> None:
        """Test get_keybindings passes app_name to get_settings."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None

        mockget_settings = test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        registry.get_keybindings("default", "Firefox")
        mockget_settings.assert_called_once_with("keybindings", "default", "keybindings", "Firefox")

    def test_returns_empty_when_get_settings_returns_none(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test get_keybindings returns {} when get_settings returns None."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        test_context.patch_object(registry, "get_settings", return_value=None)

        result = registry.get_keybindings("default")
        assert not result

    def test_returns_empty_when_no_user_value(self, test_context: OrcaTestContext) -> None:
        """Test get_keybindings returns {} when entries have no user value."""

        self._setup(test_context)
        from orca.gsettings_registry import get_registry

        registry = get_registry()
        mock_gs = test_context.Mock()
        mock_gs.get_user_value.return_value = None
        test_context.patch_object(registry, "get_settings", return_value=mock_gs)

        result = registry.get_keybindings("default")
        assert not result

    def test_layered_lookup_caching_does_not_mix_defaults(
        self, test_context: OrcaTestContext
    ) -> None:
        """Test layered_lookup does not cache default fallback values."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry

        registry = GSettingsRegistry()
        registry._schemas["missing"] = "org.gnome.Orca.Missing"

        # 1. Query with default=True
        val1 = registry.layered_lookup("missing", "key", "b", default=True)
        assert val1 is True

        # 2. Query without default (should be None)
        val2 = registry.layered_lookup("missing", "key", "b")
        assert val2 is None

        # 3. Query with default=False
        val3 = registry.layered_lookup("missing", "key", "b", default=False)
        assert val3 is False

    def test_layered_lookup_does_not_cache_mutable_types(
        self, test_context: OrcaTestContext
    ) -> None:
        """Test layered_lookup does not cache mutable dict or list types."""

        self._setup(test_context)
        from orca.gsettings_registry import GSettingsRegistry, GSettingsSchemaHandle

        registry = GSettingsRegistry()
        registry._schemas["speech"] = "org.gnome.Orca.Speech"

        mock_handle = test_context.Mock(spec=GSettingsSchemaHandle)
        mock_handle.get_dict.side_effect = lambda *args: {"a": "1"}
        mock_handle.get_strv.side_effect = lambda *args: ["a", "b"]
        registry._handles["speech"] = mock_handle

        # First lookup returns the dict
        dict1 = registry.layered_lookup("speech", "entries", "a{ss}")
        assert dict1 == {"a": "1"}
        # Mutate the returned dict
        dict1["a"] = "mutated"

        # Second lookup should not see the mutation (it must return a new {"a": "1"})
        dict2 = registry.layered_lookup("speech", "entries", "a{ss}")
        assert dict2 == {"a": "1"}


@pytest.mark.unit
class TestDconfListCache:
    """dconf_list runs the dconf tool once per path until settings change."""

    def _setup(self, test_context: OrcaTestContext):
        test_context.setup_shared_dependencies(
            ["orca.cmdnames", "orca.messages", "orca.orca_i18n", "orca.input_event"]
        )

    def test_listing_is_cached_until_value_cache_cleared(
        self, test_context: OrcaTestContext
    ) -> None:
        """A second listing reuses the first result; clearing the cache lists again."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsRegistry

        gsettings_registry._DCONF_LIST_CACHE.clear()
        completed = test_context.Mock(stdout="primary/\nspanish/\n")
        run = test_context.patch_object(
            gsettings_registry.subprocess, "run", return_value=completed
        )
        sync = test_context.patch_object(gsettings_registry.Gio.Settings, "sync")

        path = "/org/gnome/orca/default/voice-sets/"
        assert GSettingsRegistry.dconf_list(path) == ["primary", "spanish"]
        first = GSettingsRegistry.dconf_list(path)
        first.append("mutated")
        assert GSettingsRegistry.dconf_list(path) == ["primary", "spanish"]
        assert run.call_count == 1

        assert sync.call_count == 1  # pending writes are flushed before listing

        gsettings_registry.get_registry().clear_value_cache()
        assert GSettingsRegistry.dconf_list(path) == ["primary", "spanish"]
        assert run.call_count == 2
        gsettings_registry._DCONF_LIST_CACHE.clear()

    def test_failed_listing_is_not_cached(self, test_context: OrcaTestContext) -> None:
        """Errors and timeouts return an empty list and are retried next time."""

        self._setup(test_context)
        from orca import gsettings_registry
        from orca.gsettings_registry import GSettingsRegistry

        gsettings_registry._DCONF_LIST_CACHE.clear()
        test_context.patch_object(gsettings_registry.Gio.Settings, "sync")
        run = test_context.patch_object(
            gsettings_registry.subprocess,
            "run",
            side_effect=gsettings_registry.subprocess.TimeoutExpired(["dconf"], 5),
        )
        path = "/org/gnome/orca/default/voice-sets/"
        assert GSettingsRegistry.dconf_list(path) == []
        assert GSettingsRegistry.dconf_list(path) == []
        assert run.call_count == 2
