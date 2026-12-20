# Orca Test Context - Test Isolation Framework
#
# Copyright 2025 Igalia, S.L.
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

"""Test isolation framework for Orca screen reader tests."""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING, Any

import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gio", "2.0")
from gi.repository import Atspi, Gio, GLib  # pylint: disable=wrong-import-position

if TYPE_CHECKING:
    from types import TracebackType
    from unittest.mock import MagicMock

    from _pytest.monkeypatch import MonkeyPatch
    from pytest_mock import MockerFixture


class OrcaTestContext:
    """Test isolation framework for Orca tests."""

    def __init__(self, mocker: MockerFixture, monkeypatch: MonkeyPatch) -> None:
        """Initialize the test context."""

        self.mocker: MockerFixture = mocker
        self.monkeypatch: MonkeyPatch = monkeypatch
        self.patches: dict[str, Any] = {}
        self.mocks: dict[str, MagicMock] = {}

    def patch(self, target: str, **kwargs: Any) -> MagicMock:
        """Convenience method for creating patches."""

        return self.mocker.patch(target, **kwargs)

    def patch_object(self, target: object, attribute: str, **kwargs: Any) -> MagicMock:
        """Convenience method for patching object attributes."""

        return self.mocker.patch.object(target, attribute, **kwargs)

    def Mock(self, **kwargs: Any) -> MagicMock:  # pylint: disable=invalid-name
        """Convenience method for creating Mock objects."""

        return self.mocker.Mock(**kwargs)

    def patch_env(
        self,
        env_vars: dict[str, str],
        remove_vars: list[str] | None = None,
    ) -> MagicMock | None:
        """Convenience method for patching environment variables."""

        if remove_vars:
            for var in remove_vars:
                if var in os.environ:
                    del os.environ[var]

        if env_vars:
            return self.mocker.patch.dict(os.environ, env_vars)
        return None

    def patch_module(self, module_name: str, mock_module: Any) -> MagicMock:
        """Convenience method for patching sys.modules entries."""

        return self.mocker.patch.dict(sys.modules, {module_name: mock_module})

    def patch_modules(self, modules: dict[str, Any]) -> MagicMock:
        """Convenience method for patching multiple sys.modules entries."""

        return self.mocker.patch.dict(sys.modules, modules)

    def _setup_required_imports(self) -> None:
        """Sets up commonly required module imports that real modules need."""

        required_modules = [
            "orca.orca_i18n",
            "orca.cmdnames",
            "orca.input_event",
            "orca.keybindings",
            "orca.messages",
            "orca.text_attribute_names",
        ]

        for module_name in required_modules:
            if module_name not in self.mocks:
                mock_module = self.mocker.patch(module_name, create=True)
                if module_name == "orca.orca_i18n":
                    mock_module._ = lambda x: x
                self.mocks[module_name] = mock_module

    def _setup_essential_modules(self, module_names: list[str]) -> dict[str, MagicMock]:
        """Returns dictionary mapping module names to mock objects."""

        essential_modules = {}
        for module_name in module_names:
            mock_module = self.mocker.Mock()
            self.patch_module(module_name, mock_module)
            essential_modules[module_name] = mock_module
        return essential_modules

    def setup_shared_dependencies(
        self,
        additional_modules: list[str] | None = None,
    ) -> dict[str, MagicMock]:
        """Returns common/shared dependencies used across most Orca test modules."""

        core_modules = [
            "orca.debug",
            "orca.messages",
            "orca.input_event",
            "orca.keybindings",
            "orca.cmdnames",
            "orca.ax_object",
            "orca.dbus_service",
            "orca.script_manager",
            "orca.orca_i18n",
            "orca.guilabels",
            "orca.text_attribute_names",
            "orca.focus_manager",
            "orca.braille",
            "orca.orca_platform",
        ]

        if additional_modules:
            core_modules.extend(additional_modules)

        essential_modules = self._setup_essential_modules(core_modules)
        self.configure_shared_module_behaviors(essential_modules)
        return essential_modules

    # pylint: disable-next=too-many-locals, too-many-statements, too-many-branches
    def configure_shared_module_behaviors(self, essential_modules: dict[str, MagicMock]) -> None:
        """Configure standard behaviors for shared modules to reduce duplication."""

        if "orca.orca_i18n" in essential_modules:
            i18n_mock = essential_modules["orca.orca_i18n"]
            i18n_mock._ = lambda x: x
            i18n_mock.C_ = lambda c, x: x
            i18n_mock.ngettext = lambda s, p, n: s if n == 1 else p

        if "orca.debug" in essential_modules:
            debug_mock = essential_modules["orca.debug"]
            debug_mock.LEVEL_INFO = 800
            debug_mock.LEVEL_SEVERE = 1000
            debug_mock.debugLevel = 800
            debug_mock.print_message = self.mocker.Mock()
            debug_mock.print_tokens = self.mocker.Mock()
            debug_mock.println = self.mocker.Mock()

        if "orca.keybindings" in essential_modules:
            keybindings_mock = essential_modules["orca.keybindings"]
            bindings_instance = self.mocker.Mock()
            bindings_instance.is_empty = self.mocker.Mock(return_value=True)
            bindings_instance.add = self.mocker.Mock()
            keybindings_mock.KeyBindings = self.mocker.Mock(return_value=bindings_instance)
            keybindings_mock.KeyBinding = self.mocker.Mock(return_value=self.mocker.Mock())
            keybindings_mock.DEFAULT_MODIFIER_MASK = 1
            keybindings_mock.ORCA_SHIFT_MODIFIER_MASK = 2

        if "orca.focus_manager" in essential_modules:
            focus_manager_mock = essential_modules["orca.focus_manager"]
            manager_instance = self.mocker.Mock()
            manager_instance.get_locus_of_focus = self.mocker.Mock(return_value=None)
            manager_instance.set_locus_of_focus = self.mocker.Mock()
            manager_instance.in_say_all = self.mocker.Mock(return_value=False)
            manager_instance.is_in_preferences_window = self.mocker.Mock(return_value=False)
            manager_instance.get_active_mode_and_object_of_interest = self.mocker.Mock(
                return_value=(None, None),
            )
            focus_manager_mock.get_manager = self.mocker.Mock(return_value=manager_instance)
            essential_modules["focus_manager_instance"] = manager_instance

        if "orca.dbus_service" in essential_modules:
            dbus_service_mock = essential_modules["orca.dbus_service"]
            dbus_service_mock.get_testing_secret.return_value = None
            controller_mock = self.mocker.Mock()
            controller_mock.register_decorated_module = self.mocker.Mock()
            dbus_service_mock.get_remote_controller = self.mocker.Mock(return_value=controller_mock)
            dbus_service_mock.command = lambda func: func
            dbus_service_mock.undocumented = lambda func: func
            dbus_service_mock.getter = lambda func: func
            dbus_service_mock.setter = lambda func: func
            dbus_service_mock.parameterized_command = lambda func: func

        if "orca.script_manager" in essential_modules:
            script_manager_mock = essential_modules["orca.script_manager"]
            manager_instance = self.mocker.Mock()
            script_instance = self.mocker.Mock()
            script_instance.present_message = self.mocker.Mock()
            script_instance.present_object = self.mocker.Mock()
            script_instance.speak_message = self.mocker.Mock()
            script_instance.update_braille = self.mocker.Mock()
            speech_gen = self.mocker.Mock()
            braille_gen = self.mocker.Mock()
            script_instance.get_speech_generator = self.mocker.Mock(return_value=speech_gen)
            script_instance.get_braille_generator = self.mocker.Mock(return_value=braille_gen)
            manager_instance.get_active_script = self.mocker.Mock(return_value=script_instance)
            manager_instance.get_script = self.mocker.Mock(return_value=script_instance)
            manager_instance.get_manager = self.mocker.Mock(return_value=manager_instance)
            script_manager_mock.get_manager = self.mocker.Mock(return_value=manager_instance)

        if "orca.ax_object" in essential_modules:
            ax_object_mock = essential_modules["orca.ax_object"]
            ax_object_class_mock = self.mocker.Mock()
            ax_object_class_mock.is_valid = self.mocker.Mock(return_value=True)
            ax_object_class_mock.is_dead = self.mocker.Mock(return_value=False)
            ax_object_class_mock.check_hung = self.mocker.Mock(return_value=False)
            ax_object_class_mock.get_name = self.mocker.Mock(return_value="")
            ax_object_class_mock.get_role = self.mocker.Mock(return_value=Atspi.Role.PANEL)
            ax_object_class_mock.get_parent = self.mocker.Mock(return_value=None)
            ax_object_class_mock.find_ancestor = self.mocker.Mock(return_value=None)
            ax_object_class_mock.clear_cache = self.mocker.Mock()
            ax_object_mock.AXObject = ax_object_class_mock

        if "orca.ax_utilities" in essential_modules:
            ax_utilities_mock = essential_modules["orca.ax_utilities"]
            ax_utilities_class_mock = self.mocker.Mock()
            ax_utilities_class_mock.is_focused = self.mocker.Mock(return_value=True)
            ax_utilities_class_mock.is_table_cell_or_header = self.mocker.Mock(return_value=False)
            ax_utilities_class_mock.is_list_item = self.mocker.Mock(return_value=False)
            ax_utilities_class_mock.is_layout_only = self.mocker.Mock(return_value=False)
            ax_utilities_class_mock.get_status_bar = self.mocker.Mock(return_value=None)
            ax_utilities_class_mock.get_info_bar = self.mocker.Mock(return_value=None)
            ax_utilities_class_mock.is_showing = self.mocker.Mock(return_value=True)
            ax_utilities_class_mock.is_visible = self.mocker.Mock(return_value=True)
            ax_utilities_class_mock.is_sensitive = self.mocker.Mock(return_value=True)
            ax_utilities_mock.AXUtilities = ax_utilities_class_mock

        if "orca.input_event" in essential_modules:
            input_event_mock = essential_modules["orca.input_event"]
            input_event_mock.KEY_PRESSED_EVENT = "key-pressed"
            input_event_mock.KEY_RELEASED_EVENT = "key-released"
            input_event_mock.MOUSE_BUTTON_CLICKED_EVENT = "mouse-clicked"

        if "orca.orca_platform" in essential_modules:
            orca_platform_mock = essential_modules["orca.orca_platform"]
            orca_platform_mock.tablesdir = "/usr/share/liblouis/tables"

        if "orca.braille_presenter" in essential_modules:
            braille_presenter_mock = essential_modules["orca.braille_presenter"]
            presenter_instance = self.mocker.Mock()
            presenter_instance.use_braille = self.mocker.Mock(return_value=False)
            presenter_instance.get_braille_is_enabled = self.mocker.Mock(return_value=False)
            presenter_instance.get_flash_messages_are_enabled = self.mocker.Mock(return_value=False)
            presenter_instance.get_flash_messages_are_detailed = self.mocker.Mock(
                return_value=False,
            )
            presenter_instance.get_flashtime_from_settings = self.mocker.Mock(return_value=5000)
            braille_presenter_mock.get_presenter = self.mocker.Mock(return_value=presenter_instance)

        if "orca.presentation_manager" in essential_modules:
            presentation_manager_mock = essential_modules["orca.presentation_manager"]
            manager_instance = self.mocker.Mock()
            manager_instance.interrupt_presentation = self.mocker.Mock()
            manager_instance.present_message = self.mocker.Mock()
            manager_instance.speak_message = self.mocker.Mock()
            manager_instance.speak_character = self.mocker.Mock()
            manager_instance.present_braille_message = self.mocker.Mock()
            manager_instance.spell_item = self.mocker.Mock()
            manager_instance.spell_phonetically = self.mocker.Mock()
            manager_instance.play_sound = self.mocker.Mock()
            manager_instance.speak_contents = self.mocker.Mock()
            manager_instance.display_contents = self.mocker.Mock()
            presentation_manager_mock.get_manager = self.mocker.Mock(return_value=manager_instance)

        if "gi.repository" in essential_modules:
            gi_repo_mock = essential_modules["gi.repository"]
            gi_repo_mock.Gio = Gio
            gi_repo_mock.GLib = GLib

    def get_mock(self, name: str) -> MagicMock | None:
        """Returns mock object if it exists, None otherwise."""

        return self.mocks.get(name)

    def __enter__(self) -> OrcaTestContext:  # noqa: PYI034
        """Enter the test context."""

        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit the test context and clean up all patches."""

        for patch_obj in self.patches.values():
            patch_obj.stop()

        self.patches.clear()
        self.mocks.clear()
