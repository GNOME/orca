# Unit tests for preferences documentation metadata.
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

# pylint: disable=too-many-branches
"""Unit tests for preferences documentation metadata."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ORCA_SRC = _REPO_ROOT / "src" / "orca"
_PREFERENCES_GRID_FILES = tuple(sorted(_ORCA_SRC.glob("*preferences_grid.py")))
_GRID_BASES = {
    "AutoPreferencesGrid",
    "PreferencesGridBase",
    "preferences_grid_base.AutoPreferencesGrid",
    "preferences_grid_base.PreferencesGridBase",
}
_CONTROL_CLASSES = {
    "BooleanPreferenceControl",
    "ColorPreferenceControl",
    "EnumPreferenceControl",
    "FloatRangePreferenceControl",
    "IntRangePreferenceControl",
    "SelectionPreferenceControl",
    "preferences_grid_base.BooleanPreferenceControl",
    "preferences_grid_base.ColorPreferenceControl",
    "preferences_grid_base.EnumPreferenceControl",
    "preferences_grid_base.FloatRangePreferenceControl",
    "preferences_grid_base.IntRangePreferenceControl",
    "preferences_grid_base.SelectionPreferenceControl",
}
_DOC_CONTROL_CLASSES = {
    "PreferenceControlDoc",
    "preferences_grid_base.PreferenceControlDoc",
}


def _name(node: ast.AST) -> str:
    """Return a dotted name for node, or an empty string."""

    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def _keyword(call: ast.Call, name: str) -> ast.AST | None:
    """Return keyword value from call."""

    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _expression(node: ast.AST) -> str:
    """Return a stable expression string."""

    return ast.unparse(node)


def _is_dynamic_key(node: ast.AST) -> bool:
    """Return True if key expression cannot be checked statically."""

    expression = _expression(node)
    return expression in {"key", "pref.prefs_key", "prefs_key"} or expression.endswith(".prefs_key")


def _has_meaningful_documentation(class_node: ast.ClassDef) -> bool:
    """Return True if class overrides get_documentation with more than the base default."""

    for node in class_node.body:
        if not isinstance(node, ast.FunctionDef) or node.name != "get_documentation":
            continue
        for call in [item for item in ast.walk(node) if isinstance(item, ast.Call)]:
            if _name(call.func).endswith("PreferencePanelDoc"):
                title = _keyword(call, "title")
                controls = _keyword(call, "controls")
                description = _keyword(call, "description")
                summary = _keyword(call, "summary")
                return title is not None and (
                    controls is not None or description is not None or summary is not None
                )
    return False


def _preference_keys_in_ui(class_node: ast.ClassDef) -> set[str]:
    """Return explicit preference key expressions used by controls in the UI."""

    keys: set[str] = set()
    for call in [item for item in ast.walk(class_node) if isinstance(item, ast.Call)]:
        if _name(call.func) not in _CONTROL_CLASSES:
            continue
        key_node = _keyword(call, "prefs_key")
        if key_node is None or _is_dynamic_key(key_node):
            continue
        keys.add(_expression(key_node))
    return keys


def _preference_keys_in_metadata(class_node: ast.ClassDef) -> set[str]:
    """Return explicit preference key expressions documented in metadata."""

    keys: set[str] = set()
    for node in class_node.body:
        if not isinstance(node, ast.FunctionDef) or node.name != "get_documentation":
            continue
        for call in [item for item in ast.walk(node) if isinstance(item, ast.Call)]:
            if _name(call.func) not in _DOC_CONTROL_CLASSES:
                continue
            key_node = _keyword(call, "key")
            if key_node is None or _is_dynamic_key(key_node):
                continue
            keys.add(_expression(key_node))
    return keys


def _grid_classes(path: Path) -> list[ast.ClassDef]:
    """Return preferences grid classes from path."""

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    classes = []
    for node in [item for item in ast.walk(tree) if isinstance(item, ast.ClassDef)]:
        bases = {_name(base) for base in node.bases}
        if bases & _GRID_BASES:
            classes.append(node)
    return classes


def _static_control_documentation_issues(class_node: ast.ClassDef) -> list[str]:
    """Finds removed controls and mismatched bounds in explicitly constructed grids."""

    if not {_name(base) for base in class_node.bases} & {
        "AutoPreferencesGrid",
        "preferences_grid_base.AutoPreferencesGrid",
    }:
        return []

    controls: dict[str, ast.Call] = {}
    for call in (node for node in ast.walk(class_node) if isinstance(node, ast.Call)):
        if _name(call.func) not in _CONTROL_CLASSES:
            continue
        label = _keyword(call, "label")
        if label is None or not (
            isinstance(label, ast.Constant) or _name(label).startswith("guilabels.")
        ):
            # Dynamically built controls need their provider's own coverage.
            return []
        controls[_expression(label)] = call

    issues = []
    for method in class_node.body:
        if not isinstance(method, ast.FunctionDef) or method.name != "get_documentation":
            continue
        for call in (node for node in ast.walk(method) if isinstance(node, ast.Call)):
            if _name(call.func) not in _DOC_CONTROL_CLASSES or _keyword(call, "key") is None:
                continue
            kind = _keyword(call, "kind")
            if isinstance(kind, ast.Constant) and kind.value in {"group", "page"}:
                continue
            label = _keyword(call, "label")
            if label is None:
                continue
            name = _expression(label)
            if name not in controls:
                issues.append(f"{name}: documented control is absent from the UI")
                continue
            for bound in ("minimum", "maximum"):
                ui_value = _keyword(controls[name], bound)
                if ui_value is None:
                    continue
                try:
                    expected = float(ast.literal_eval(ui_value))
                except (ValueError, TypeError):
                    continue
                doc_value = _keyword(call, bound)
                if doc_value is None:
                    issues.append(f"{name}: undocumented {bound}")
                    continue
                actual = float(ast.literal_eval(doc_value))
                if actual != expected:
                    issues.append(f"{name}: documented {bound} {actual:g} != UI {expected:g}")
    return issues


@pytest.mark.unit
@pytest.mark.parametrize("path", _PREFERENCES_GRID_FILES, ids=lambda path: path.name)
def test_preferences_grids_have_documentation_metadata(path: Path) -> None:
    """Preferences grid classes should provide documentation metadata."""

    for class_node in _grid_classes(path):
        assert _has_meaningful_documentation(class_node), (
            f"{path.relative_to(_REPO_ROOT)}:{class_node.lineno}: "
            f"{class_node.name} needs get_documentation() metadata"
        )


@pytest.mark.unit
@pytest.mark.parametrize("path", _PREFERENCES_GRID_FILES, ids=lambda path: path.name)
def test_preferences_controls_have_documentation_metadata(path: Path) -> None:
    """Explicit preference controls should have matching documentation metadata."""

    for class_node in _grid_classes(path):
        ui_keys = _preference_keys_in_ui(class_node)
        metadata_keys = _preference_keys_in_metadata(class_node)
        missing = sorted(ui_keys - metadata_keys)
        assert not missing, (
            f"{path.relative_to(_REPO_ROOT)}:{class_node.lineno}: "
            f"{class_node.name} has undocumented preference keys: {missing}"
        )


@pytest.mark.unit
@pytest.mark.parametrize("path", _PREFERENCES_GRID_FILES, ids=lambda path: path.name)
def test_static_preference_documentation_matches_controls(path: Path) -> None:
    """Documented controls still exist and show the numeric bounds described in help."""

    for class_node in _grid_classes(path):
        issues = _static_control_documentation_issues(class_node)
        assert not issues, f"{path.name}:{class_node.name}: {issues}"


@pytest.fixture(name="range_grid")
def range_grid_fixture() -> ast.ClassDef:
    """A numeric control and its help share a label and range."""

    tree = ast.parse(
        "class Grid(AutoPreferencesGrid):\n"
        "    def get_documentation(cls):\n"
        "        return PreferenceControlDoc(label=guilabels.COUNT, kind='integer',\n"
        "            key='count', minimum='1', maximum='100')\n"
        "    def __init__(self):\n"
        "        IntRangePreferenceControl(label=guilabels.COUNT, minimum=1, maximum=100)\n"
    )
    node = tree.body[0]
    assert isinstance(node, ast.ClassDef)
    return node


def test_matching_numeric_control_documentation(range_grid: ast.ClassDef) -> None:
    """Help can express a numeric bound as text without changing its value."""

    assert not _static_control_documentation_issues(range_grid)


def test_changed_numeric_control_bound(range_grid: ast.ClassDef) -> None:
    """Changing a slider's maximum requires updating its documented range."""

    for call in ast.walk(range_grid.body[1]):
        if isinstance(call, ast.Call):
            for keyword in call.keywords:
                if keyword.arg == "maximum":
                    keyword.value = ast.Constant(200)
    assert _static_control_documentation_issues(range_grid) == [
        "guilabels.COUNT: documented maximum 100 != UI 200"
    ]


def test_removed_control_documentation(range_grid: ast.ClassDef) -> None:
    """Removing a control requires removing its help even if its schema key remains."""

    range_grid.body.pop()
    assert _static_control_documentation_issues(range_grid) == [
        "guilabels.COUNT: documented control is absent from the UI"
    ]


def test_dynamic_controls_are_not_inferred(range_grid: ast.ClassDef) -> None:
    """A provider-generated label cannot establish that a documented control was removed."""

    for call in ast.walk(range_grid.body[1]):
        if isinstance(call, ast.Call):
            for keyword in call.keywords:
                if keyword.arg == "label":
                    keyword.value = ast.Attribute(value=ast.Name(id="pref"), attr="label")
    assert not _static_control_documentation_issues(range_grid)
