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

"""Tests for the default speech and braille presentations."""

from __future__ import annotations

from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext

# pylint: disable=import-outside-toplevel


@pytest.fixture(autouse=True)
def _generated_modules(test_context: OrcaTestContext) -> None:
    """Provide the two modules generated at build time."""

    modules = {"orca.orca_i18n": test_context.Mock(), "orca.orca_platform": test_context.Mock()}
    test_context.configure_shared_module_behaviors(modules)
    test_context.patch_modules(modules)


def test_catalog_includes_all_defaults() -> None:
    """Every message, property and state indicator retains its original definition."""

    from orca import messages, object_properties, presentables, presentables_catalog

    catalog = presentables_catalog.build_catalog()
    for module in (messages, object_properties):
        for value in vars(module).values():
            if isinstance(value, presentables.Presentable):
                entry = catalog[value.id]
                assert entry.speech is value or entry.braille is value
    for name, indicators in vars(object_properties).items():
        if name.endswith("_INDICATORS_BRAILLE"):
            for indicator in indicators:
                assert catalog[indicator.id].braille is indicator
        elif name.endswith("_INDICATORS_SPEECH"):
            for indicator in indicators:
                assert catalog[indicator.id].speech is indicator


def test_single_output_defaults() -> None:
    """Only properties specific to one output lack a counterpart."""

    from orca import presentables_catalog

    catalog = presentables_catalog.build_catalog()
    assert {key for key, entry in catalog.items() if entry.speech is None} == {
        "table-cell-delimiter",
        "eol-indicator",
    }
    assert {key for key, entry in catalog.items() if entry.braille is None} == {
        "icon-index",
        "group-index",
        "group-index-total-unknown",
        "state-multiselect",
    }


def test_paired_defaults() -> None:
    """Speech and braille can use different wording and parameters for one item."""

    from orca import messages, object_properties, presentables_catalog

    catalog = presentables_catalog.build_catalog()
    for entry in catalog.values():
        if entry.speech is not None and entry.braille is not None:
            assert type(entry.speech) is type(entry.braille)
    count = catalog["dialog-count"]
    assert count.speech is messages.DIALOG_COUNT_SPEECH
    assert count.braille is messages.DIALOG_COUNT_BRAILLE
    heading = catalog["role-heading-level"]
    assert heading.speech is object_properties.ROLE_HEADING_LEVEL_SPEECH
    assert heading.braille is object_properties.ROLE_HEADING_LEVEL_BRAILLE


def test_role_defaults() -> None:
    """Each AT-SPI role keeps its full name and any abbreviated braille name together."""

    from orca import braille_rolenames, object_properties, presentables, presentables_catalog

    catalog = presentables_catalog.build_catalog()
    overrides = {
        Atspi.Role.SUGGESTION: object_properties.ROLE_CONTENT_SUGGESTION,
        Atspi.Role.SWITCH: object_properties.ROLE_SWITCH,
    }
    for index in range(Atspi.Role.LAST_DEFINED):
        role = Atspi.Role(index)
        name = Atspi.role_get_localized_name(role)
        full = presentables.Role.for_atspi(role, name)
        entry = catalog[full.id]
        assert entry.speech is entry.braille
        assert entry.speech is overrides.get(role, full)
        if role in braille_rolenames.short_role_names:
            assert entry.abbreviated_braille is not None
            assert entry.abbreviated_braille.id == full.id
            assert entry.abbreviated_braille.default == braille_rolenames.short_role_names[role]
        else:
            assert entry.abbreviated_braille is None


def test_invalid_templates_use_defaults() -> None:
    """Invalid fields, unsupported outputs and unknown IDs leave other choices intact."""

    from orca import messages, presentables, presentables_catalog

    rejected = presentables_catalog.set_customizations(
        speech={
            "not-found": "Missing",
            "selected-items-count": "{selected.real}",
            "character-count": "{count:100}",
            "list-item-count": "{count!r}",
            "profile-current": "{name[0]}",
            "table-size": "{rows}",
            "blank": "{",
            "eol-indicator": "",
            "unknown": "",
        },
        braille={"not-found": "{count}"},
    )
    try:
        assert rejected == {
            "selected-items-count",
            "character-count",
            "list-item-count",
            "profile-current",
            "table-size",
            "blank",
            "eol-indicator",
            "unknown",
            "not-found",
        }
        assert presentables.SPEECH.render(messages.NOT_FOUND) == "Missing"
        assert presentables.BRAILLE.render(messages.NOT_FOUND) == str(messages.NOT_FOUND)
        assert presentables.SPEECH.render("plain text") == "plain text"
    finally:
        presentables_catalog.set_customizations()
    assert presentables.SPEECH.render(messages.NOT_FOUND) == str(messages.NOT_FOUND)


def test_template_values() -> None:
    """Each output can reorder or omit values without changing the localized original."""

    from orca import messages, object_properties, presentables, presentables_catalog

    selected = messages.SELECTED_ITEMS_COUNT % (1, 3)
    original = str(selected)
    presentables_catalog.set_customizations(
        speech={
            "selected-items-count": "{total} total, {selected} selected",
            "profile-current": "{{{name}}}",
            "role-heading-level": "{level} {role}",
            "table-size": "{n_rows} x {n_columns}",
            "table-rows-unknown": "{n_columns} columns",
        },
        braille={"selected-items-count": "{selected}", "role-heading-level": "#{level}"},
    )
    try:
        assert presentables.SPEECH.render(selected) == "3 total, 1 selected"
        assert presentables.BRAILLE.render(selected) == "1"
        assert (
            presentables.SPEECH.render(messages.SELECTED_ITEMS_COUNT % (2, 3))
            == "3 total, 2 selected"
        )
        assert str(selected) == original
        assert presentables.SPEECH.render(messages.PROFILE_CURRENT % "{name}") == "{{name}}"
        heading = object_properties.ROLE_HEADING_LEVEL_SPEECH % {"role": "heading", "level": 2}
        assert presentables.SPEECH.render(heading) == "2 heading"
        assert presentables.BRAILLE.render(object_properties.ROLE_HEADING_LEVEL_BRAILLE % 2) == "#2"
        assert presentables.SPEECH.render(messages.get_table_size_message(-1, 4)) == "4 columns"
        assert presentables.SPEECH.render(messages.get_table_size_message(3, 4)) == "3 x 4"
    finally:
        presentables_catalog.set_customizations()


def test_combined_messages() -> None:
    """A summary omits silenced counts and disappears when all counts are silent."""

    from orca import messages, presentables, presentables_catalog

    parts = presentables.JoinedMessage((messages.HEADING_COUNT % 3, messages.FORM_COUNT % 1), ", ")
    summary = messages.PAGE_SUMMARY_PREFIX % parts
    presentables_catalog.set_customizations(
        speech={"heading-count": "", "form-count": "", "page-summary-prefix": "Page: {summary}"},
        braille={
            "heading-count": "{count}h",
            "form-count": "",
            "page-summary-prefix": "[{summary}]",
        },
    )
    try:
        assert presentables.SPEECH.render(summary) == ""
        assert presentables.BRAILLE.render(summary) == "[3h]"
    finally:
        presentables_catalog.set_customizations()
