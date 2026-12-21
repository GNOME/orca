# Orca
#
# Copyright 2011-2026 Igalia, S.L.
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

"""Preferences grid for Orca profile management."""

from __future__ import annotations

import time
import unicodedata
from typing import TYPE_CHECKING

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # pylint: disable=no-name-in-module

from . import debug, gsettings_registry, guilabels, orca_gui_helpers, preferences_grid_base
from .help_metadata import (
    PreferenceActionDoc,
    PreferenceCategoryDoc,
    PreferenceControlDoc,
    PreferencePanelDoc,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from .profile_manager import ProfileManager


class ProfilePreferencesGrid(  # pylint: disable=too-many-instance-attributes
    preferences_grid_base.PreferencesGridBase,
):
    """GtkGrid containing the Profile management preferences page."""

    # pylint: disable=no-member

    @classmethod
    def get_documentation(cls) -> PreferencePanelDoc:
        """Return documentation metadata for profile preferences."""

        return PreferencePanelDoc(
            title="Profiles",
            panel_id="profile_manager.profiles",
            category=PreferenceCategoryDoc(
                category_id="profiles",
                title="Profiles",
                description=(
                    "Profiles are named collections of Orca settings for different activities. "
                    "Create, select, rename, or remove them."
                ),
                panels=("profile_manager.profiles",),
                application_details=(
                    f'In application preferences, use "{guilabels.CURRENT_PROFILE}" to select '
                    "the profile in which to save settings for that application. You can create, "
                    "rename, or remove profiles only in global preferences. The default profile "
                    "cannot be renamed or removed."
                ),
            ),
            command_groups=("commands.profiles",),
            instructions=(
                "To create a profile, open Orca's global preferences "
                "(see [[screen-reader.opening-preferences]]) and choose "
                f'"{guilabels.GENERAL_PROFILES}".\n\n'
                f'- In "{guilabels.CURRENT_PROFILE}", select the profile whose saved '
                "settings you want to use as a starting point. Apply any changes you "
                "want to keep before continuing.\n"
                f'- Press "{guilabels.PROFILE_CREATE_NEW}" and enter a unique name. '
                f'Turn on "{guilabels.PROFILE_COPY_APP_SETTINGS}" if you also want to '
                "copy settings you customized for individual applications.\n"
                '- Press "OK" to close the dialog and activate the new profile. '
                "You can now change any of its settings.\n"
                f'- Press F10 to reach "{guilabels.MENU_BUTTON_OPTIONS}". Choose '
                '"Apply" to save your changes and keep editing, or "Save" to save '
                "your changes and close preferences."
            ),
            link_summary="Use these settings to create, switch, rename, and remove Orca settings "
            "profiles.",
            controls=(
                PreferenceControlDoc(
                    label=guilabels.CURRENT_PROFILE,
                    kind="list",
                    summary=(
                        "Select a profile to activate it, then adjust settings in the other "
                        "categories and save your changes. If you have unsaved changes, "
                        'Orca asks before switching. Press "Cancel" to keep editing the '
                        'current profile or "Continue" to discard your changes and switch.'
                    ),
                    dynamic_values=True,
                    actions=(
                        PreferenceActionDoc(
                            label=guilabels.PROFILE_CREATE_NEW,
                            summary=(
                                "Creates a profile from the current profile's saved settings "
                                "and switches to it. Type a unique name and confirm. Apply "
                                "recent edits first if you want them included: unsaved changes "
                                "are not copied and are discarded if you continue."
                            ),
                            placement="header",
                        ),
                    ),
                    item_actions=(
                        PreferenceActionDoc(
                            label=guilabels.MENU_RENAME,
                            summary=(
                                "Changes the selected profile's name. Use Tab to reach the "
                                "button, enter a new name, and confirm it in the rename dialog. "
                                "Then apply or save the change in the Preferences window. The "
                                "default profile cannot be renamed."
                            ),
                        ),
                        PreferenceActionDoc(
                            label=guilabels.MENU_REMOVE_PROFILE,
                            summary=(
                                "Deletes the selected profile and its saved settings "
                                "immediately after confirmation. If it is active, Orca switches "
                                "to the default profile. The default profile cannot be removed."
                            ),
                        ),
                    ),
                ),
            ),
        )

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        manager: ProfileManager,
        profile_loaded_callback: Callable[[list[str]], None],
        *,
        is_app_specific: bool = False,
        labels_update_callback: Callable[[], None] | None = None,
        unsaved_changes_checker: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__(guilabels.GENERAL_PROFILES)
        self.set_margin_start(0)
        self.set_margin_end(0)
        self.set_margin_top(0)
        self.set_margin_bottom(0)
        self.set_border_width(0)

        self._manager: ProfileManager = manager
        self._original_profile: str | None = manager.get_active_profile()
        self._profile_loaded_callback = profile_loaded_callback
        self._is_app_specific: bool = is_app_specific
        self._labels_update_callback = labels_update_callback
        self._unsaved_changes_checker = unsaved_changes_checker
        self._initializing: bool = True
        self._default_profile: list[str] = [guilabels.PROFILE_DEFAULT, "default"]
        self._auto_grid: preferences_grid_base.AutoPreferencesGrid | None = None
        self._pending_renames: dict[str, str] = {}

        self._build()
        self.refresh()
        self._initializing = False

    def _build(self) -> None:
        available_profiles = self._get_available_profiles()
        profile_labels = [p[0] for p in available_profiles]
        profile_values = [p[1] for p in available_profiles]

        controls = [
            preferences_grid_base.SelectionPreferenceControl(
                label=guilabels.CURRENT_PROFILE,
                options=profile_labels,
                getter=self._get_active_profile,
                setter=self._set_active_profile,
                values=profile_values,
                member_of=guilabels.CURRENT_PROFILE,
                get_actions_for_option=None if self._is_app_specific else self._get_profile_actions,
                tracks_changes=False,
            ),
        ]

        self._auto_grid = preferences_grid_base.AutoPreferencesGrid(
            tab_label="",
            controls=controls,
            info_message=(
                guilabels.APP_PROFILES_INFO if self._is_app_specific else guilabels.PROFILES_INFO
            ),
        )
        self._auto_grid.set_focus_sidebar_callback(self.focus_sidebar)
        self.attach(self._auto_grid, 0, 0, 1, 1)

        if not self._is_app_specific:
            self._auto_grid.add_button_to_group_header(
                guilabels.CURRENT_PROFILE,
                "list-add-symbolic",
                self._on_new_profile_clicked,
                guilabels.PROFILE_CREATE_NEW.replace("_", ""),
            )

    def _confirm_discard_changes(self, message: str) -> bool:
        """Asks before discarding unsaved changes to the current profile."""

        if not self._unsaved_changes_checker or not self._unsaved_changes_checker():
            return True

        response = orca_gui_helpers.run_alert_dialog(
            guilabels.DIALOG_WARNING,
            message,
            guilabels.DIALOG_CANCEL,
            guilabels.DIALOG_CONTINUE,
            transient_for=self.get_toplevel(),
            focus_ok=False,
        )
        return response == Gtk.ResponseType.OK

    def _on_new_profile_clicked(self, _button: Gtk.Button) -> None:
        """Handle New Profile button click."""

        if not self._confirm_discard_changes(guilabels.PROFILE_CREATE_UNSAVED_WARNING):
            return

        name, copy_apps = self._prompt_for_profile_name()
        if not name:
            return

        new_profile = [name, name.replace(" ", "_").lower()]
        if not self._manager.create_profile(new_profile, copy_apps=copy_apps):
            self._show_error_dialog(guilabels.PROFILE_SAVE_FAILED % name)
            return

        self._manager.load_profile(new_profile[1])
        self._rebuild_ui()
        self._profile_loaded_callback(new_profile)

    def _get_available_profiles(self) -> list[list[str]]:
        """Get list of available profiles, including any pending renames."""

        profiles = self._manager.get_available_profiles()
        if not profiles or len(profiles) == 0:
            return [self._default_profile]

        result = []
        for profile in profiles:
            if profile is None:
                continue
            internal_name = profile[1]
            if internal_name in self._pending_renames:
                result.append([self._pending_renames[internal_name], internal_name])
            elif internal_name == "default":
                result.append(self._default_profile)
            else:
                result.append(profile)
        return result or [self._default_profile]

    def _get_active_profile(self) -> str:
        return self._manager.get_active_profile()

    def get_original_profile(self) -> str | None:
        """Returns the profile active when preferences opened, unless it was removed."""

        return self._original_profile

    def get_profile_label(self, internal_name: str) -> str:
        """Get the display label for a profile by its internal name."""

        if internal_name in self._pending_renames:
            return self._pending_renames[internal_name]

        if internal_name == "default":
            return self._default_profile[0]

        for profile in self._manager.get_available_profiles():
            if profile is not None and profile[1] == internal_name:
                return profile[0]
        return internal_name

    def get_current_profile_label(self) -> str:
        """Get the display label for the current profile, including pending renames."""

        return self.get_profile_label(self._manager.get_active_profile())

    def _set_active_profile(self, internal_name: str) -> None:
        if self._initializing or internal_name == self._manager.get_active_profile():
            return

        def do_load_profile() -> bool:
            if not self.get_realized():
                return False
            if not self._confirm_discard_changes(guilabels.PROFILE_SWITCH_UNSAVED_WARNING):
                if self.get_realized():
                    self._restore_profile_selection()
                return False

            profile = next(
                (p for p in self._get_available_profiles() if p[1] == internal_name), None
            )
            if profile is None:
                return False

            try:
                self._manager.load_profile(internal_name)
                self._profile_loaded_callback(profile)
            except (KeyError, FileNotFoundError) as error:
                tokens = ["PROFILE MANAGER: Failed to load profile", internal_name, error]
                debug.print_tokens(debug.LEVEL_SEVERE, tokens, timestamp=True)
                self.reload()
            return False

        GLib.idle_add(do_load_profile)

    def _restore_profile_selection(self) -> None:
        """Restores selection and keyboard focus after cancelling a profile switch."""

        self.refresh()
        focus = self.get_toplevel().get_focus()
        if isinstance(focus, Gtk.RadioButton):
            for radio in focus.get_group():
                if radio.get_active():
                    radio.grab_focus()
                    break

    def update_for_active_profile(self) -> None:
        """Updates the preferences window after the active profile was changed elsewhere."""

        internal_name = self._manager.get_active_profile()
        for profile in self._get_available_profiles():
            if profile[1] == internal_name:
                self.refresh()
                self._profile_loaded_callback(profile)
                return

    def _get_profile_actions(self, internal_name: str) -> list[tuple[str, str, Callable[[], None]]]:
        """Get the list of actions (label, icon_name, callback) for a profile."""

        if internal_name == "default":
            return []

        return [
            (
                guilabels.MENU_RENAME,
                "document-edit-symbolic",
                lambda: self._on_rename_profile(internal_name),
            ),
            (
                guilabels.MENU_REMOVE_PROFILE,
                "user-trash-symbolic",
                lambda: self._on_remove_profile(internal_name),
            ),
        ]

    @staticmethod
    def _sanitize_profile_label(name: str) -> str:
        """Strip control characters and surrounding whitespace from a profile label."""

        return "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()

    def _validate_profile_name(
        self,
        name: str,
        exclude_internal_name: str | None = None,
    ) -> bool:
        """Returns True if the name is available for a new or renamed profile."""

        registry = gsettings_registry.get_registry()
        internal_name = registry.sanitize_gsettings_path(name)
        if not internal_name:
            return False

        saved_profiles = self._manager.get_available_profiles()

        for profile in saved_profiles:
            if exclude_internal_name and profile[1] == exclude_internal_name:
                continue
            if registry.sanitize_gsettings_path(profile[1]) == internal_name:
                return False

        for old_name, new_label in self._pending_renames.items():
            if exclude_internal_name and old_name == exclude_internal_name:
                continue
            if registry.sanitize_gsettings_path(new_label) == internal_name:
                return False

        return True

    def _show_error_dialog(self, message: str, parent: Gtk.Window | None = None) -> None:
        """Shows an error and returns to the parent dialog."""

        orca_gui_helpers.run_alert_dialog(
            guilabels.DIALOG_ERROR,
            message,
            None,
            guilabels.BTN_OK,
            transient_for=parent or self.get_toplevel(),
        )

    def _show_confirmation_dialog(self, title: str, message: str) -> bool:
        """Show a confirmation dialog and return True if user clicked Yes."""

        parent = self.get_toplevel()
        dialog = Gtk.MessageDialog(
            transient_for=parent if parent.is_toplevel() else None,
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text=title,
        )
        dialog.format_secondary_text(message)
        dialog.present_with_time(time.time())
        response = dialog.run()
        dialog.destroy()
        return response == Gtk.ResponseType.YES

    def _on_remove_profile(self, internal_name: str) -> None:
        """Handle Remove Profile action from three-dot menu."""

        profile = None
        for p in self._get_available_profiles():
            if p[1] == internal_name:
                profile = p
                break

        if profile is None:
            return

        if not self._show_confirmation_dialog(
            guilabels.PROFILE_REMOVE_LABEL,
            guilabels.PROFILE_REMOVE_MESSAGE % profile[0],
        ):
            return

        if not self._manager.remove_profile(internal_name):
            self._show_error_dialog(guilabels.PROFILE_REMOVE_FAILED % profile[0])
            return
        self._pending_renames.pop(internal_name, None)
        if self._original_profile == internal_name:
            self._original_profile = None

        active_profile_name = self._manager.get_active_profile()
        if active_profile_name == internal_name:
            self._manager.activate_profile(self._default_profile[1])
            self._profile_loaded_callback(self._default_profile)

        self._rebuild_ui()

    def _prompt_for_profile_name(self, rename: list[str] | None = None) -> tuple[str, bool]:
        """Returns the profile name and whether to copy application-specific settings."""

        dialog, ok_button = orca_gui_helpers.create_header_bar_dialog(
            guilabels.MENU_RENAME if rename else guilabels.PROFILE_CREATE_NEW,
            guilabels.DIALOG_CANCEL,
            guilabels.DIALOG_APPLY if rename else guilabels.BTN_OK,
            transient_for=self.get_toplevel(),
            width=400,
        )

        content_area = dialog.get_content_area()
        content_area.set_spacing(12)

        entry = orca_gui_helpers.create_entry(
            rename[0] if rename else "",
            activates_default=True,
            changed_handler=lambda e: ok_button.set_sensitive(
                bool(self._sanitize_profile_label(e.get_text()))
            ),
        )
        hbox = orca_gui_helpers.create_labeled_entry_box(
            guilabels.PROFILE_NAME_LABEL,
            entry,
            margin=12,
        )
        content_area.pack_start(hbox, False, False, 0)

        copy_apps = None
        if not rename:
            copy_apps = orca_gui_helpers.create_switch_control()
            row = orca_gui_helpers.create_row_box()
            label = Gtk.Label(label=guilabels.PROFILE_COPY_APP_SETTINGS, xalign=0)
            label.set_mnemonic_widget(copy_apps)
            row.pack_start(label, True, True, 0)
            row.pack_end(copy_apps, False, False, 0)
            content_area.pack_start(row, False, False, 0)

        ok_button.set_sensitive(bool(rename))
        dialog.show_all()
        ok_button.grab_default()
        entry.grab_focus()

        try:
            while dialog.run() == Gtk.ResponseType.OK:
                name = self._sanitize_profile_label(entry.get_text())
                if self._validate_profile_name(
                    name, exclude_internal_name=rename[1] if rename else None
                ):
                    return name, copy_apps is not None and copy_apps.get_active()

                self._show_error_dialog(guilabels.PROFILE_NAME_CONFLICT % name, parent=dialog)
                # Orca may have shut down while the error was displayed.
                if not dialog.get_visible():
                    break
                entry.grab_focus()
                entry.select_region(0, -1)
        finally:
            dialog.destroy()
        return "", False

    def _on_rename_profile(self, internal_name: str) -> None:
        profile = None
        for p in self._get_available_profiles():
            if p[1] == internal_name:
                profile = p
                break

        if profile is None:
            return

        new_name, _copy_apps = self._prompt_for_profile_name(rename=profile)
        if not new_name:
            return

        # Stage the rename - don't write to disk yet
        self._pending_renames[internal_name] = new_name
        self._has_unsaved_changes = True

        self._rebuild_ui()

        if self._labels_update_callback:
            self._labels_update_callback()

    def _rebuild_ui(self) -> None:
        """Rebuild the UI without discarding pending changes."""

        if self._auto_grid:
            self.remove(self._auto_grid)
            self._auto_grid.destroy()
            self._auto_grid = None

        self._build()
        self.show_all()

    def reload(self) -> None:
        """Reload settings from the settings_manager and refresh the UI."""

        self._pending_renames.clear()
        self._rebuild_ui()

    def has_changes(self) -> bool:
        """Return True if the user has made changes that haven't been written to file."""

        if self._pending_renames:
            return True

        if self._auto_grid:
            return self._auto_grid.has_changes()
        return False

    def save_settings(self) -> bool:
        """Applies pending renames and updates the profile list."""

        if not self._pending_renames:
            return True

        active_profile_name = self._manager.get_active_profile()

        for old_internal_name, new_name in list(self._pending_renames.items()):
            new_internal_name = gsettings_registry.get_registry().sanitize_gsettings_path(new_name)
            new_profile = [new_name, new_internal_name]

            del self._pending_renames[old_internal_name]
            if not self._manager.rename_profile(old_internal_name, new_profile):
                self._rebuild_ui()
                if self._labels_update_callback:
                    self._labels_update_callback()
                self._show_error_dialog(guilabels.PROFILE_SAVE_FAILED % new_name)
                return False

            if self._original_profile == old_internal_name:
                self._original_profile = new_internal_name

            if active_profile_name == old_internal_name:
                self._manager.activate_profile(new_internal_name)
                active_profile_name = new_internal_name

        self.reload()
        return True

    def refresh(self) -> None:
        """Update UI to reflect current profiles and settings."""

        self._initializing = True
        if self._auto_grid:
            self._auto_grid.refresh()
        self._initializing = False
