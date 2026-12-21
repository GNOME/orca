#!/usr/bin/python
# find_missing_documentation.py
#
# Find preferences and commands which are missing from Orca's help.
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

"""Find preferences and commands which are missing from Orca's help."""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from generate_help_documentation import ControlDoc, PanelDoc


class MissingDocumentation:
    """Compares the preferences and commands in Orca's source with their documentation."""

    _GRID_CLASSES = frozenset({"AutoPreferencesGrid", "PreferencesGridBase"})
    _CHOICE_CLASSES = frozenset({"EnumPreferenceControl", "SelectionPreferenceControl"})
    _CONTROL_CLASSES = _CHOICE_CLASSES | {
        "BooleanPreferenceControl",
        "ColorPreferenceControl",
        "FloatRangePreferenceControl",
        "IntRangePreferenceControl",
    }
    _COMMAND_CLASSES = frozenset({"BrailleCommand", "Command", "KeyboardCommand"})
    _COMMAND_FUNCTIONS = frozenset({"get_commands", "get_voice_set_commands"})

    # The position and name of the argument which holds the button's label.
    _BUTTON_LABELS: ClassVar[dict[str, tuple[int, str]]] = {
        "ListRowAction": (1, "label"),
        "create_button_row": (0, "label_text"),
        "create_flat_icon_button": (1, "accessible_name"),
        "create_heading_action_box": (2, "accessible_name"),
    }

    # Labels which do not need to be documented, by preferences grid and reason.
    EXCEPTIONS: ClassVar[dict[str, dict[str, tuple[str, ...]]]] = {
        "BrailleOSDPreferencesGrid": {"Information": ("BRAILLE_MONITOR_INFO",)},
        "CaretNavigationPreferencesGrid": {
            "Information": (
                "AUTOMATIC_FOCUS_MODE_INFO",
                "CARET_NAVIGATION_INFO",
                "CARET_SELECTION_INFO",
                "LAYOUT_MODE_INFO",
            ),
        },
        "ExtensionLoaderPreferencesGrid": {
            "Information": ("EXTENSIONS_INFO", "EXTENSIONS_NO_EXTENSIONS"),
            "Confirmation or error": (
                "EXTENSIONS_DELETE_CONFIRMATION_MESSAGE",
                "EXTENSIONS_DELETE_CONFIRMATION_TITLE",
                "EXTENSIONS_DELETE_ERROR_MESSAGE",
            ),
            "Details of an extension": (
                "EXTENSIONS_INFO_AUTHOR",
                "EXTENSIONS_INFO_COPYRIGHT",
                "EXTENSIONS_INFO_DESCRIPTION",
                "EXTENSIONS_INFO_KEYBINDING_CONFLICT",
                "EXTENSIONS_INFO_LOCATION",
                "EXTENSIONS_INFO_NAME",
                "EXTENSIONS_INFO_ORGANIZATION",
                "EXTENSIONS_INFO_VERSION",
                "EXTENSIONS_INFO_WEBSITE",
                "EXTENSIONS_STATUS_APPROVED",
                "EXTENSIONS_STATUS_DISABLED",
                "EXTENSIONS_STATUS_INVALID",
                "EXTENSIONS_STATUS_MODIFIED",
                "EXTENSIONS_STATUS_UNAPPROVED",
            ),
        },
        "KeybindingsPreferencesGrid": {
            "Command group": ("KB_GROUP_SCREEN_READER_MANAGEMENT",),
            "Saved shortcut which Orca ignores": ("KB_NOT_VALID",),
        },
        "MousePreferencesGrid": {"Information": ("MOUSE_WAYLAND_WARNING",)},
        "NativeNavigationPreferencesGrid": {
            "Information": (
                "AUTOMATIC_FOCUS_MODE_INFO",
                "AUTO_STICKY_FOCUS_MODE_INFO",
                "NATIVE_NAVIGATION_INFO",
            ),
        },
        "ProfilePreferencesGrid": {
            "Information": ("APP_PROFILES_INFO", "PROFILES_INFO"),
            "Name of the default profile": ("PROFILE_DEFAULT",),
            "Confirmation or error": (
                "DIALOG_ERROR",
                "DIALOG_WARNING",
                "PROFILE_CREATE_UNSAVED_WARNING",
                "PROFILE_NAME_CONFLICT",
                "PROFILE_REMOVE_FAILED",
                "PROFILE_REMOVE_LABEL",
                "PROFILE_REMOVE_MESSAGE",
                "PROFILE_SAVE_FAILED",
                "PROFILE_SWITCH_UNSAVED_WARNING",
            ),
            "Dialog for naming a profile": ("PROFILE_NAME_LABEL",),
        },
        "PronunciationDictionaryPreferencesGrid": {
            "Information": ("DICTIONARY_EMPTY", "PRONUNCIATION_DICTIONARY_INFO"),
            "Confirmation or error": ("DIALOG_ERROR", "DICTIONARY_DUPLICATE"),
            "Dialogs for adding and editing a pronunciation": (
                "ADD_NEW_PRONUNCIATION",
                "BTN_OK",
                "DIALOG_ADD",
                "DIALOG_CANCEL",
                "DICTIONARY_ACTUAL_STRING",
                "DICTIONARY_REPLACEMENT_STRING",
                "EDIT_PRONUNCIATION",
            ),
        },
        "SayAllPreferencesGrid": {
            "Information": (
                "SAY_ALL_ANNOUNCEMENTS_INFO",
                "SAY_ALL_INFO",
                "SAY_ALL_NAVIGATION_INFO",
            ),
        },
        "SleepModePreferencesGrid": {"Information": ("SLEEP_MODE_INFO",)},
        "SpeechOSDPreferencesGrid": {"Information": ("SPEECH_MONITOR_INFO",)},
        "SpellCheckPreferencesGrid": {"Information": ("SPELL_CHECK_DESCRIPTION",)},
        "StructuralNavigationPreferencesGrid": {
            "Information": (
                "AUTOMATIC_FOCUS_MODE_INFO",
                "LARGE_OBJECT_INFO",
                "STRUCTURAL_NAVIGATION_INFO",
            ),
        },
        "TextAttributePreferencesGrid": {"Information": ("TEXT_ATTRIBUTES_INFO",)},
        "TypingEchoPreferencesGrid": {"Information": ("ECHO_INFO",)},
        "VoiceTypesPreferencesGrid": {
            "Information": ("VOICE_SET_INFO", "VOICE_SET_INFO_COMMANDS"),
            "Title": ("VOICE_TYPES",),
            "Voice types": ("VOICE_TYPE_LABELS", "VOICE_TYPE_SETTINGS"),
            "Confirmation or error": ("VOICE_SET_DELETE_CONFIRMATION",),
            "Dialogs for adding and editing a voice set": ("BTN_CANCEL", "BTN_OK"),
        },
        "VoicesPreferencesGrid": {"Title": ("SPEECH",)},
    }

    # Settings which do not need to be documented, with the reason.
    SETTINGS_EXCEPTIONS: ClassVar[dict[tuple[str, str], str]] = {
        ("extensions", "approved-user-extensions"): "Approval editor, not a direct preference",
        ("extensions", "disabled-extensions"): "Extension switches",
        ("extensions", "settings"): "Extension-owned dynamic settings",
        ("keybindings", "desktop-modifier-keys"): "Separate modifier switches",
        ("keybindings", "laptop-modifier-keys"): "Separate modifier switches",
        ("keybindings", "entries"): "Command shortcut editor",
        ("live-regions", "enabled"): "Command-controlled, no preferences control",
        ("live-regions", "present-from-inactive-tab"): "No preferences control",
        ("metadata", "display-name"): "Internal profile metadata",
        ("metadata", "internal-name"): "Internal profile metadata",
        ("pronunciations", "entries"): "Pronunciation dictionary editor",
        ("speech", "repeated-character-limit"): "No preferences control",
        ("speech", "speech-server-factory"): "Speech system chooser",
        ("text-attributes", "attributes-to-braille"): "Attribute list editor",
        ("text-attributes", "attributes-to-speak"): "Attribute list editor",
        ("voice", "established"): "Internal customization flag",
        ("voice", "family-dialect"): "Dynamic voice chooser",
        ("voice", "family-gender"): "Dynamic voice chooser",
        ("voice", "family-lang"): "Dynamic voice chooser",
        ("voice", "family-variant"): "Dynamic voice chooser",
    }

    def __init__(
        self,
        src_dir: Path,
        labels: dict[str, str],
        settings: set[tuple[str, str]],
        panels: list[PanelDoc],
    ) -> None:
        self._source = src_dir / "orca"
        self._labels = labels
        self._settings = settings
        self._panels = {(panel.source_file, panel.source_line): panel for panel in panels}
        self._untranslated = self._get_untranslated_labels()

    def find(self) -> list[str]:
        """Returns a description of everything which is missing documentation."""

        trees = {
            path: ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for path in sorted(self._source.rglob("*.py"))
        }
        problems = [*self._find_commands(trees), *self._find_settings()]
        unused = set(self.EXCEPTIONS)
        for path, grid in self._get_grids(trees):
            unused.discard(grid.name)
            if self._has_untranslated_title(grid):
                continue
            where = f"{path.name}:{grid.lineno}: {grid.name}"
            panel = self._panels.get((str(path), grid.lineno))
            if panel is None or not path.name.endswith("_preferences_grid.py"):
                problems.append(
                    f"{where} is not in the help. It needs get_documentation(), must directly "
                    "extend AutoPreferencesGrid or PreferencesGridBase, and must be in a "
                    "src/orca/*_preferences_grid.py file"
                )
                continue
            problems.extend(
                f"{where}: {problem}"
                for problem in (
                    *self._find_labels(grid, panel),
                    *self._find_buttons(grid, panel),
                    *self._find_choices(grid, panel),
                    *self._find_outdated_controls(grid, panel),
                )
            )
        problems.extend(f"{name} has exceptions, but does not exist" for name in sorted(unused))
        return problems

    def _get_grids(self, trees: dict[Path, ast.Module]) -> list[tuple[Path, ast.ClassDef]]:
        """Returns every preferences grid, including those which extend another grid."""

        remaining = [
            (path, node)
            for path, tree in trees.items()
            for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef) and node.name not in self._GRID_CLASSES
        ]
        names = set(self._GRID_CLASSES)
        grids: list[tuple[Path, ast.ClassDef]] = []
        while found := [
            (path, node)
            for path, node in remaining
            if names & {self._get_name(base) for base in node.bases}
        ]:
            grids.extend(found)
            names.update(node.name for _path, node in found)
            remaining = [item for item in remaining if item not in found]
        return grids

    def _find_commands(self, trees: dict[Path, ast.Module]) -> Iterator[str]:
        """Yields the commands which are not read by the help generator."""

        for path, tree in trees.items():
            if path.parent != self._source or not path.name.endswith("_command_definitions.py"):
                yield from self._find_misplaced_commands(path, tree)
                continue
            for node in tree.body:
                if not isinstance(node, ast.FunctionDef) or node.returns is None:
                    continue
                if node.name.startswith("_") or node.name in self._COMMAND_FUNCTIONS:
                    continue
                if self._COMMAND_CLASSES & {
                    self._get_name(item) for item in ast.walk(node.returns)
                }:
                    yield (
                        f"{path.name}:{node.lineno}: the commands from {node.name}() are not in "
                        "the help. Return them from get_commands()"
                    )

    def _find_misplaced_commands(self, path: Path, tree: ast.Module) -> Iterator[str]:
        """Yields the commands which are created in the wrong file."""

        # The commands for user extensions are created when the extension is loaded.
        extension_commands = {
            item
            for node in ast.walk(tree)
            if path.name == "command_manager.py"
            and isinstance(node, ast.FunctionDef)
            and node.name == "register_command"
            for item in ast.walk(node)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or node in extension_commands:
                continue
            if self._get_name(node.func) in self._COMMAND_CLASSES:
                yield (
                    f"{path.name}:{node.lineno}: this command is not in the help. Create it in a "
                    "src/orca/*_command_definitions.py file"
                )

    def _find_settings(self) -> Iterator[str]:
        """Yields the settings which are not documented, and exceptions which are not needed."""

        documented = {
            (control.schema, control.key)
            for panel in self._panels.values()
            for control in self._get_controls(panel)
        }
        missing = self._settings - documented
        for schema, key in sorted(missing - self.SETTINGS_EXCEPTIONS.keys()):
            yield f"the {schema} setting {key} is not documented"
        for schema, key in sorted(self.SETTINGS_EXCEPTIONS.keys() - missing):
            yield f"the {schema} setting {key} does not need an exception"

    def _find_labels(self, grid: ast.ClassDef, panel: PanelDoc) -> Iterator[str]:
        """Yields the labels which are not documented, and exceptions which are not needed."""

        documented = self._get_documented_labels(panel)
        prose = self._get_prose(panel)
        missing = {
            name
            for node in self._walk_interface(grid)
            if (name := self._get_label_name(node))
            and (text := self._labels.get(name)) not in documented
            and f'"{text}"' not in prose
        }
        exceptions = {
            name for names in self.EXCEPTIONS.get(grid.name, {}).values() for name in names
        }
        for name in sorted(missing - exceptions):
            yield f"guilabels.{name} is not documented"
        for name in sorted(exceptions - missing):
            yield f"guilabels.{name} does not need an exception"

    def _find_buttons(self, grid: ast.ClassDef, panel: PanelDoc) -> Iterator[str]:
        """Yields the buttons which are not documented as buttons."""

        documented = {
            action.label
            for control in self._get_controls(panel)
            for action in (*control.actions, *control.item_actions)
        }
        documented.update(
            control.label
            for control in self._get_controls(panel)
            if control.control_type == "button"
        )
        for node in self._walk_interface(grid):
            if not isinstance(node, ast.Call):
                continue
            if (argument := self._BUTTON_LABELS.get(self._get_name(node.func))) is None:
                continue
            position, keyword = argument
            label = self._get_keyword(node, keyword)
            if label is None and position < len(node.args):
                label = node.args[position]
            if label is None or not (name := self._get_label_name(label)):
                continue
            if self._labels.get(name) not in documented:
                yield f"the guilabels.{name} button is not documented as a button"

    def _find_choices(self, grid: ast.ClassDef, panel: PanelDoc) -> Iterator[str]:
        """Yields the choices which are not documented for their control."""

        controls = {control.label: control for control in self._get_controls(panel)}
        for node in self._walk_interface(grid):
            if not isinstance(node, ast.Call):
                continue
            if self._get_name(node.func) not in self._CHOICE_CLASSES:
                continue
            label = self._get_keyword(node, "label")
            options = self._get_keyword(node, "options")
            if label is None or not isinstance(options, (ast.List, ast.Tuple)):
                continue
            control_name = self._get_label_name(label)
            if (control := controls.get(self._labels.get(control_name, ""))) is None:
                continue
            documented = {*control.options, *(value.label for value in control.value_docs)}
            for option in options.elts:
                name = self._get_label_name(option)
                if name and self._labels.get(name) not in documented:
                    yield f"guilabels.{name} is not documented for guilabels.{control_name}"

    def _find_outdated_controls(self, grid: ast.ClassDef, panel: PanelDoc) -> Iterator[str]:
        """Yields the documented controls which were removed, or whose range is wrong."""

        if "AutoPreferencesGrid" not in {self._get_name(base) for base in grid.bases}:
            return

        controls: dict[str, ast.Call] = {}
        for node in self._walk_interface(grid):
            if not isinstance(node, ast.Call):
                continue
            if self._get_name(node.func) not in self._CONTROL_CLASSES:
                continue
            label = self._get_keyword(node, "label")
            text = self._labels.get(label.attr) if isinstance(label, ast.Attribute) else None
            if text is None:
                # The labels are not known until the preferences are shown.
                return
            controls[text] = node

        for documented in self._get_controls(panel):
            if not documented.key or documented.control_type in {"group", "page"}:
                continue
            if (control := controls.get(documented.label)) is None:
                yield f'"{documented.label}" is documented, but is not in the preferences'
                continue
            for name, value in (("minimum", documented.minimum), ("maximum", documented.maximum)):
                if (limit := self._get_keyword(control, name)) is None:
                    continue
                try:
                    actual = float(ast.unparse(limit))
                except ValueError:
                    continue
                if not value or float(value) != actual:
                    yield (
                        f'the {name} for "{documented.label}" is {actual:g}, but '
                        f"{value or 'nothing'} is documented"
                    )

    def _get_controls(self, panel: PanelDoc) -> list[ControlDoc]:
        """Returns all the documented controls in panel, including those inside other controls."""

        controls = list(panel.controls)
        for control in controls:
            controls.extend(control.controls)
        return controls

    def _get_documented_labels(self, panel: PanelDoc) -> set[str]:
        """Returns the labels documented for panel."""

        documented = {panel.title}
        for control in self._get_controls(panel):
            documented.add(control.label)
            documented.update(control.options)
            documented.update(value.label for value in control.value_docs)
            documented.update(value.label for value in control.default_labels)
            documented.update(action.label for action in control.actions)
            documented.update(action.label for action in control.item_actions)
        return documented

    def _get_prose(self, panel: PanelDoc) -> str:
        """Returns the descriptions and instructions for panel."""

        prose = [panel.instructions]
        for control in self._get_controls(panel):
            prose.append(control.summary)
            prose.extend(value.summary for value in control.value_docs)
            prose.extend(action.summary for action in (*control.actions, *control.item_actions))
        return "\n".join(prose)

    def _get_untranslated_labels(self) -> set[str]:
        """Returns the labels which are not marked for translation, as they are not user-facing."""

        tree = ast.parse((self._source / "guilabels.py").read_text(encoding="utf-8"))
        return {
            target.id
            for node in tree.body
            if isinstance(node, ast.Assign)
            and isinstance(node.value, (ast.Constant, ast.JoinedStr))
            for target in node.targets
            if isinstance(target, ast.Name)
        }

    def _has_untranslated_title(self, grid: ast.ClassDef) -> bool:
        """Returns True if the title of grid is not marked for translation."""

        return any(
            isinstance(node, ast.Call)
            and self._get_name(node.func) == "__init__"
            and bool(node.args)
            and isinstance(node.args[0], ast.Attribute)
            and node.args[0].attr in self._untranslated
            for node in self._walk_interface(grid)
        )

    @staticmethod
    def _walk_interface(grid: ast.ClassDef) -> Iterator[ast.AST]:
        """Yields everything in grid other than its documentation."""

        for item in grid.body:
            if not isinstance(item, ast.FunctionDef) or item.name != "get_documentation":
                yield from ast.walk(item)

    def _get_label_name(self, node: ast.AST) -> str:
        """Returns FOO if node is guilabels.FOO and FOO is user-facing."""

        if not isinstance(node, ast.Attribute) or self._get_name(node.value) != "guilabels":
            return ""
        return "" if node.attr in self._untranslated else node.attr

    @staticmethod
    def _get_name(node: ast.AST) -> str:
        """Returns the name of a class or function, without its module."""

        if isinstance(node, ast.Attribute):
            return node.attr
        return node.id if isinstance(node, ast.Name) else ""

    @staticmethod
    def _get_keyword(call: ast.Call, name: str) -> ast.expr | None:
        """Returns the value of the argument called name."""

        return next((item.value for item in call.keywords if item.arg == name), None)
