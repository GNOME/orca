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
                    "When you turn on sleep mode for an application Orca can identify, Orca "
                    "remembers your choice while the application is running. If you switch "
                    "away and return, Orca automatically enters sleep mode again.\n\n"
                    "If an application provides no accessibility information, you can still "
                    "turn on sleep mode using the command below. Orca announces that sleep "
                    "mode is enabled for an unknown application. Use the same command to "
                    "wake Orca. If you switch to an accessible application, Orca resumes "
                    "presenting it unless you have enabled sleep mode for it too.\n\n"
                    "Orca cannot tell whether you have returned to the same unknown "
                    "application or opened a different one. To avoid going silent in the "
                    "wrong application, Orca does not automatically enter sleep mode when "
                    "you return. Use the command again if you want Orca to sleep."
                ),
                preference_categories=("sleep-mode",),
                command_groups=("commands.sleep-mode",),
            ),
        ),
    )
