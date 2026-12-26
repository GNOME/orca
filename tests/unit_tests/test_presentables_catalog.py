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
