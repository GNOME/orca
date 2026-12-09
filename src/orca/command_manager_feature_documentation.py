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
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with this library; if not, write to the
# Free Software Foundation, Inc., Franklin Street, Fifth Floor,
# Boston MA 02110-1301 USA.

"""Documentation for Orca's keyboard layouts, modifier keys, and list of keyboard commands."""

from __future__ import annotations

from .help_metadata import (
    FeatureDocumentationDoc,
    FeatureLinkDoc,
    FeaturePageDoc,
    FeatureSectionDoc,
)


def get_feature_documentation() -> FeatureDocumentationDoc:
    """Returns documentation for keyboard layouts, modifier keys, and the keyboard commands list."""

    return FeatureDocumentationDoc(
        pages=(
            _get_keyboard_layout_documentation(),
            _get_keyboard_commands_documentation(),
        )
    )


def _get_keyboard_commands_documentation() -> FeaturePageDoc:
    """Returns documentation for the page listing all keyboard commands."""

    return FeaturePageDoc(
        page_id="keyboard_commands",
        title="Keyboard commands",
        link_title="Keyboard commands",
        description="Find the default shortcut for every Orca command.",
        guide_xref="",
        target="keyboard-commands.reference",
        intro=(
            "This page lists every Orca command along with its default shortcut.\n\n"
            "Commands shown as unbound have no default shortcut. To assign shortcuts or to "
            "choose your layout and Orca Modifier, see [[keyboard-layout.feature]]."
        ),
        lists_all_keyboard_commands=True,
    )


def _get_keyboard_layout_documentation() -> FeaturePageDoc:
    """Returns feature documentation for keyboard layouts and modifier keys."""

    return FeaturePageDoc(
        page_id="features_keyboard_layout",
        title="Keyboard layout and Orca Modifier",
        link_title="Keyboard layout and Orca Modifier",
        description="Choose shortcuts and modifier keys for Orca commands.",
        guide_xref="index#getting_started",
        target="keyboard-layout.feature",
        sections=(
            FeatureSectionDoc(
                title="Keyboard layout and Orca Modifier",
                preference_categories=("commands",),
                command_groups=("keyboard-layout.commands",),
                intro=(
                    "Orca has keyboard layouts that determine the default shortcuts for some "
                    "commands. You can use either layout on any computer.\n\n"
                    "Orca also has its own modifier key, which works like Shift, Ctrl, or Alt: "
                    "hold it down while pressing another key to perform a command. In this "
                    "documentation, Orca Modifier means whichever key you have configured for "
                    "this purpose.\n\n"
                    "In the command lists, press twice or press three times means to press the "
                    "shortcut that many times quickly. The settings below configure your layout "
                    "and modifier keys."
                ),
                settings_and_commands=(FeatureLinkDoc("preferences.commands"),),
                links=(FeatureLinkDoc("screen-reader.configuration"),),
            ),
        ),
    )
