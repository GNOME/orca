# Unit tests for typing_echo_presenter.py methods.
#
# Copyright 2025 Igalia, S.L.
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

# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access

"""Unit tests for typing_echo_presenter.py methods."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestTypingEchoPresenter:
    """Test TypingEchoPresenter class methods."""

    def _setup_presenter(self, test_context: OrcaTestContext):
        """Isolate typing echo from the desktop and presentation."""

        test_context.setup_shared_dependencies(
            [
                "orca.command_manager",
                "orca.input_event_manager",
                "orca.speech_presenter",
                "orca.braille_presenter",
                "orca.presentation_manager",
                "orca.ax_utilities",
            ]
        )

        from orca import gsettings_registry
        from orca.typing_echo_presenter import TypingEchoPresenter

        gsettings_registry.get_registry().clear_runtime_values()
        return TypingEchoPresenter()

    @pytest.mark.parametrize("command", ["undo", "redo", "paste"])
    def test_command_announcement_survives_key_release(
        self, test_context: OrcaTestContext, command: str
    ) -> None:
        """Keep one announcement when key release separates a command's text events."""

        presenter = self._setup_presenter(test_context)
        test_context.monkeypatch.delitem(sys.modules, "orca.presentation_manager")

        from orca import presentation_manager, typing_echo_presenter
        from orca.presentation_manager import PresentationManager

        manager = PresentationManager()
        test_context.patch_object(
            typing_echo_presenter.presentation_manager,
            "get_manager",
            return_value=manager,
        )
        input_manager = test_context.Mock(
            last_event_was_undo=lambda: command == "undo",
            last_event_was_redo=lambda: command == "redo",
            last_event_was_paste=lambda: command == "paste",
        )
        test_context.patch_object(
            presentation_manager.input_event_manager,
            "get_manager",
            return_value=input_manager,
        )
        present = test_context.patch_object(manager, "present_message")
        test_context.patch_object(presenter, "should_echo_keyboard_event", return_value=False)
        event = test_context.Mock()

        event.is_pressed_key.return_value = True
        presenter.echo_keyboard_event(event)
        manager.present_command_announcement()
        event.is_pressed_key.return_value = False
        presenter.echo_keyboard_event(event)
        manager.present_command_announcement()
        assert present.call_count == 1

        event.is_pressed_key.return_value = True
        presenter.echo_keyboard_event(event)
        manager.present_command_announcement()
        assert present.call_count == 2

    def test_locking_keys_presented_getter_and_setter(self, test_context: OrcaTestContext) -> None:
        """Test locking keys presented getter and setter with special logic."""
        presenter = self._setup_presenter(test_context)

        presenter._present_locking_keys = True
        assert presenter.get_locking_keys_presented() is True

        presenter._present_locking_keys = False
        assert presenter.get_locking_keys_presented() is False

        presenter._present_locking_keys = None

        speech_presenter_patch = test_context.patch("orca.speech_presenter.get_presenter")
        speech_presenter_instance = speech_presenter_patch.return_value

        speech_presenter_instance.get_only_speak_displayed_text.return_value = False
        assert presenter.get_locking_keys_presented() is True

        speech_presenter_instance.get_only_speak_displayed_text.return_value = True
        assert presenter.get_locking_keys_presented() is False

        presenter.set_locking_keys_presented(True)
        assert presenter._present_locking_keys is True

        presenter.set_locking_keys_presented(None)
        assert presenter._present_locking_keys is None

    def test_should_echo_keyboard_event_orca_modifier(self, test_context: OrcaTestContext) -> None:
        """Test should_echo_keyboard_event for Orca modifier keys."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "Insert_L"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = True

        event_mock.get_click_count.return_value = 2
        assert presenter.should_echo_keyboard_event(event_mock) is True

        event_mock.get_click_count.return_value = 1
        assert presenter.should_echo_keyboard_event(event_mock) is True

        presenter.set_modifier_keys_enabled(False)
        assert presenter.should_echo_keyboard_event(event_mock) is False

    def test_should_echo_keyboard_event_modified_keys(self, test_context: OrcaTestContext) -> None:
        """Test should_echo_keyboard_event for modified keys."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "a"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False

        event_mock.is_alt_control_or_orca_modified.return_value = True
        assert presenter.should_echo_keyboard_event(event_mock) is False

    def test_should_echo_keyboard_event_character_echoable(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test should_echo_keyboard_event when character is echoable."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "a"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False
        event_mock.is_alt_control_or_orca_modified.return_value = False

        presenter.is_character_echoable = test_context.mocker.MagicMock(return_value=True)
        assert presenter.should_echo_keyboard_event(event_mock) is False

    @pytest.mark.parametrize("expected_result", [True, False])
    @pytest.mark.parametrize(
        "key_type",
        [
            "alphabetic",
            "numeric",
            "punctuation",
            "modifier",
            "function",
            "action",
            "navigation",
            "diacritical",
        ],
    )
    def test_should_echo_keyboard_event_key_types(
        self,
        test_context: OrcaTestContext,
        key_type: str,
        expected_result: bool,
    ) -> None:
        """Test should_echo_keyboard_event for different key types."""
        presenter = self._setup_presenter(test_context)

        from orca import gsettings_registry

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "test_key"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False
        event_mock.is_alt_control_or_orca_modified.return_value = False
        event_mock.is_locking_key.return_value = False
        event_mock.is_space.return_value = False
        presenter.is_character_echoable = test_context.mocker.MagicMock(return_value=False)

        # Set all key type checks to False first
        event_mock.is_alphabetic_key.return_value = False
        event_mock.is_numeric_key.return_value = False
        event_mock.is_punctuation_key.return_value = False
        event_mock.is_modifier_key.return_value = False
        event_mock.is_function_key.return_value = False
        event_mock.is_action_key.return_value = False
        event_mock.is_navigation_key.return_value = False
        event_mock.is_diacritical_key.return_value = False

        # Enable the specific key type being tested
        setattr(event_mock, f"is_{key_type}_key", lambda: True)

        gs_key = f"{key_type}-keys"
        gsettings_registry.get_registry().set_runtime_value("typing-echo", gs_key, expected_result)

        result = presenter.should_echo_keyboard_event(event_mock)
        assert result is expected_result

    def test_should_echo_keyboard_event_space_key_scenarios(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test should_echo_keyboard_event for space key with different settings."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "space"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False
        event_mock.is_alt_control_or_orca_modified.return_value = False
        event_mock.is_locking_key.return_value = False
        event_mock.is_space.return_value = True
        presenter.is_character_echoable = test_context.mocker.MagicMock(return_value=False)

        # Set all other key types to False
        event_mock.is_alphabetic_key.return_value = False
        event_mock.is_numeric_key.return_value = False
        event_mock.is_punctuation_key.return_value = False
        event_mock.is_modifier_key.return_value = False
        event_mock.is_function_key.return_value = False
        event_mock.is_action_key.return_value = False
        event_mock.is_navigation_key.return_value = False
        event_mock.is_diacritical_key.return_value = False

        # Test space key with space setting enabled (default), character echo disabled (default)
        assert presenter.should_echo_keyboard_event(event_mock) is True

        # Test space key with space disabled but character echo enabled (should echo)
        presenter.set_space_enabled(False)
        presenter.set_character_echo_enabled(True)
        assert presenter.should_echo_keyboard_event(event_mock) is True

        # Test space key with both space and character echo disabled
        presenter.set_character_echo_enabled(False)
        assert presenter.should_echo_keyboard_event(event_mock) is False

    def test_should_echo_keyboard_event_locking_keys(self, test_context: OrcaTestContext) -> None:
        """Test should_echo_keyboard_event for locking keys."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.should_obscure.return_value = False
        event_mock.get_key_name.return_value = "Caps_Lock"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False
        event_mock.is_alt_control_or_orca_modified.return_value = False
        event_mock.is_locking_key.return_value = True
        presenter.is_character_echoable = test_context.mocker.MagicMock(return_value=False)

        # Test locking key when locking keys are presented
        presenter._present_locking_keys = True
        assert presenter.should_echo_keyboard_event(event_mock) is True

        # Test locking key when locking keys are not presented
        presenter._present_locking_keys = False
        assert presenter.should_echo_keyboard_event(event_mock) is False

    def test_should_echo_keyboard_event_password_text_obscuring(
        self,
        test_context: OrcaTestContext,
    ) -> None:
        """Test should_echo_keyboard_event with password text that should be obscured."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()
        event_mock.get_key_name.return_value = "a"
        event_mock.is_pressed_key.return_value = True
        event_mock.is_orca_modifier.return_value = False
        event_mock.is_alt_control_or_orca_modified.return_value = False
        event_mock.is_locking_key.return_value = False
        # Set all other key type checks to False so we get to password text check
        event_mock.is_navigation_key.return_value = False
        event_mock.is_action_key.return_value = False
        event_mock.is_modifier_key.return_value = False
        event_mock.is_function_key.return_value = False
        event_mock.is_diacritical_key.return_value = False
        event_mock.is_alphabetic_key.return_value = True
        presenter.is_character_echoable = test_context.mocker.MagicMock(return_value=False)

        # Test with password text that should be obscured - should not echo
        event_mock.should_obscure.return_value = True
        test_context.patch("orca.ax_utilities.AXUtilities.is_password_text", return_value=True)
        assert presenter.should_echo_keyboard_event(event_mock) is False

        # Test with password text that should not be obscured - should echo alphabetic
        event_mock.should_obscure.return_value = False
        test_context.patch("orca.ax_utilities.AXUtilities.is_password_text", return_value=False)
        assert presenter.should_echo_keyboard_event(event_mock) is True

    def test_is_character_echoable(self, test_context: OrcaTestContext) -> None:
        """Test is_character_echoable method."""
        presenter = self._setup_presenter(test_context)

        event_mock = test_context.mocker.MagicMock()

        assert presenter.is_character_echoable(event_mock) is False

        presenter.set_character_echo_enabled(True)

        event_mock.is_alt_control_or_orca_modified.return_value = True
        assert presenter.is_character_echoable(event_mock) is False

        event_mock.is_alt_control_or_orca_modified.return_value = False
        event_mock.is_printable_key.return_value = False
        assert presenter.is_character_echoable(event_mock) is False

        event_mock.is_printable_key.return_value = True
        obj_mock = test_context.mocker.MagicMock()
        event_mock.get_object.return_value = obj_mock

        test_context.patch("orca.ax_utilities.AXUtilities.is_password_text", return_value=True)
        assert presenter.is_character_echoable(event_mock) is False

        test_context.patch("orca.ax_utilities.AXUtilities.is_password_text", return_value=False)
        test_context.patch("orca.ax_utilities.AXUtilities.is_editable", return_value=True)
        test_context.patch("orca.ax_utilities.AXUtilities.is_terminal", return_value=False)
        assert presenter.is_character_echoable(event_mock) is True

        test_context.patch("orca.ax_utilities.AXUtilities.is_editable", return_value=False)
        test_context.patch("orca.ax_utilities.AXUtilities.is_terminal", return_value=True)
        assert presenter.is_character_echoable(event_mock) is True

        test_context.patch("orca.ax_utilities.AXUtilities.is_terminal", return_value=False)
        assert presenter.is_character_echoable(event_mock) is False

    @pytest.mark.parametrize("unit", ["word", "sentence"])
    def test_missing_text_at_boundary(self, test_context: OrcaTestContext, unit: str) -> None:
        """Do not speak when an application returns no text at a word or sentence boundary."""

        presenter = self._setup_presenter(test_context)
        from orca import presentation_manager
        from orca.ax_text import AXText

        speak = test_context.patch_object(
            presentation_manager.get_manager(), "speak_accessible_text"
        )
        obj = test_context.Mock()
        test_context.patch_object(AXText, "get_caret_offset", return_value=2)
        previous = "a" if unit == "word" else "."
        test_context.patch_object(
            AXText,
            "get_character_at_offset",
            side_effect=[(" ", 1, 2), (previous, 0, 1)],
        )
        if unit == "word":
            presenter.set_word_echo_enabled(True)
            test_context.patch_object(AXText, "get_word_at_offset", return_value=("", 0, 0))
            assert not presenter.echo_previous_word(obj)
        else:
            presenter.set_sentence_echo_enabled(True)
            test_context.patch_object(AXText, "get_sentence_at_offset", return_value=("", 0, 0))
            assert not presenter.echo_previous_sentence(obj)
        speak.assert_not_called()
