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

"""Feature documentation for sleep mode."""

from __future__ import annotations

from .help_metadata import FeaturePageDoc, FeatureSectionDoc


def get_feature_documentation() -> FeaturePageDoc:
    """Returns feature documentation for sleep mode."""

    return FeaturePageDoc(
        page_id="features_sleep_mode",
        title="Sleep mode",
        link_title="Sleep mode",
        description="Disable Orca for selected applications.",
        guide_xref="index#interaction",
        target="sleep-mode.feature",
        sections=(
            FeatureSectionDoc(
                title="Sleep mode",
                details=(
                    "Sleep mode temporarily disables Orca for an application. Use it for an "
                    "application Orca should ignore, such as one that is self-voicing or a "
                    "virtual machine running its own screen reader. It can be activated "
                    "manually or automatically for selected applications. The settings and "
                    "commands below control when Orca enters sleep mode.\n\n"
                    "While Orca is asleep for an application, it presents nothing from that "
                    "application. This includes focus changes, navigation, and typing. In "
                    "sleep mode, Orca's other commands are also unavailable. If you only "
                    "need to get around a key conflict and want Orca to keep presenting the "
                    "application, use [[bypass-mode.feature]] instead.\n\n"
                    "Sleep mode is associated with an application, so Orca must be able to "
                    "identify the application to use it."
                ),
                preference_categories=("sleep-mode",),
                command_groups=("commands.sleep-mode",),
            ),
        ),
    )
