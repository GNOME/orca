# Orca
#
# Copyright 2024-2026 Igalia, S.L.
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

"""Preferences grid for sleep mode settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import gsettings_registry, guilabels, orca_gui_helpers, preferences_grid_base
from .help_metadata import (
    PreferenceCategoryDoc,
    PreferenceControlDoc,
    PreferencePanelDoc,
)
from .sleep_mode_manager_settings import SleepModeSettings

if TYPE_CHECKING:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk  # pylint: disable=no-name-in-module

    from .sleep_mode_manager import SleepModeManager


class SleepModePreferencesGrid(preferences_grid_base.PreferencesGridBase):
    """Preferences grid for sleep mode settings."""

    @classmethod
    def get_documentation(cls) -> PreferencePanelDoc:
        """Return documentation metadata for sleep mode preferences."""

        return PreferencePanelDoc(
            title=guilabels.KB_GROUP_SLEEP_MODE,
            panel_id="sleep_mode_manager.sleep-mode",
            category=PreferenceCategoryDoc(
                category_id="sleep-mode",
                title="Sleep mode",
                description=(
                    "Sleep mode disables Orca for selected applications. Configure which "
                    "applications should trigger it automatically."
                ),
                panels=("sleep_mode_manager.sleep-mode",),
                application_preferences=False,
            ),
            command_groups=("commands.sleep-mode",),
            link_summary="Use these settings to choose applications where Orca should "
            "automatically enter sleep mode.",
            instructions=(""),
            schema="sleep-mode",
            controls=(
                PreferenceControlDoc(
                    label=guilabels.SLEEP_MODE_APPS,
                    kind="list",
                    summary=(
                        "Lists applications for which Orca automatically enters sleep mode. Add "
                        "an application, then enable or disable automatic sleep mode for its "
                        "entry. An application must be running to add it; saved applications "
                        "remain listed even when they are not running."
                    ),
                    schema="sleep-mode",
                    key=SleepModeSettings.KEY_APPS,
                    dynamic_values=True,
                ),
            ),
        )

    def __init__(self, manager: SleepModeManager) -> None:
        super().__init__(guilabels.KB_GROUP_SLEEP_MODE)
        self._manager: SleepModeManager = manager
        self._app_switches: list[tuple[str, Gtk.Switch]] = []
        self._listbox: preferences_grid_base.PreferencesFocusManagedListBox | None = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        """Create the Gtk widgets composing the grid."""

        row = 0

        info_listbox = orca_gui_helpers.create_info_listbox(guilabels.SLEEP_MODE_INFO)
        self.attach(info_listbox, 0, row, 1, 1)
        row += 1

        section_box, section_content, _heading_label = orca_gui_helpers.create_section_box(
            guilabels.SLEEP_MODE_APPS,
            margin_top=0,
        )
        self._scrolled = orca_gui_helpers.create_preferences_scrolled_window()
        orca_gui_helpers.add_section_content(section_box, section_content, self._scrolled)
        self.attach(section_box, 0, row, 1, 1)
        self._scrolled_row = row

    def _create_app_row(self, app_name: str, *, is_enabled: bool) -> None:
        """Create a switch row for an app and add it to the listbox."""

        assert self._listbox is not None
        row, switch, _label = orca_gui_helpers.create_switch_row(
            app_name,
            self._on_switch_toggled,
            state=is_enabled,
            include_top_separator=False,
        )
        self._listbox.add_row_with_widget(row, switch)
        self._app_switches.append((app_name, switch))

    def _on_switch_toggled(self, _switch: Gtk.Switch, _pspec: object) -> None:
        """Handle switch toggle."""

        self._has_unsaved_changes = True

    def reload(self) -> None:
        """Reload settings and refresh the UI."""

        self._has_unsaved_changes = False
        self.refresh()

    def refresh(self) -> None:
        """Rebuild the app list with a fresh PreferencesFocusManagedListBox."""

        # pylint: disable=no-member
        self._app_switches.clear()
        self._listbox = preferences_grid_base.PreferencesFocusManagedListBox()
        self._listbox.get_accessible().set_name(guilabels.SLEEP_MODE_APPS)

        saved_apps = set(self._manager.get_sleep_mode_apps())
        running_apps = set(self._manager.get_running_app_names())
        all_apps = running_apps | saved_apps

        for name in sorted(all_apps, key=lambda n: (n not in saved_apps, n.lower())):
            self._create_app_row(name, is_enabled=name in saved_apps)

        child = self._scrolled.get_child()
        if child is not None:
            self._scrolled.remove(child)
        self._scrolled.add(self._listbox)
        self._scrolled.show_all()
        # pylint: enable=no-member

    def save_settings(self, profile: str = "", app_name: str = "") -> dict[str, list[str]]:
        """Save the list of sleep-mode apps to dconf."""

        enabled_apps = [name for name, switch in self._app_switches if switch.get_active()]
        self._manager.set_sleep_mode_apps(enabled_apps)
        self._has_unsaved_changes = False

        if profile:
            registry = gsettings_registry.get_registry()
            registry.save_schema(
                "sleep-mode",
                {SleepModeSettings.KEY_APPS: enabled_apps},
                profile,
                app_name=app_name,
            )

        return {SleepModeSettings.KEY_APPS: enabled_apps}
