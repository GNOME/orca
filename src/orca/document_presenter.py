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

# pylint: disable=too-many-lines
# pylint: disable=too-many-public-methods
# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-arguments,
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-return-statements

"""Module for document-related presentation and navigation settings."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi  # pylint: disable=no-name-in-module

from . import (
    caret_navigator,
    command_manager,
    dbus_service,
    debug,
    document_presenter_command_definitions,
    focus_manager,
    gsettings_registry,
    guilabels,
    input_event,
    input_event_manager,
    math_navigator,
    math_presenter,
    messages,
    presentation_manager,
    script_manager,
    structural_navigator,
    table_navigator,
)
from .ax_object import AXObject
from .ax_text import AXText
from .ax_utilities import AXUtilities
from .ax_utilities_math import AXUtilitiesMath
from .document_presenter_preferences_grid import DocumentPreferencesGrid
from .document_presenter_settings import DocumentSettings
from .enums import StructuralNavigationMode
from .extension import Extension

if TYPE_CHECKING:
    from collections.abc import Callable

    from .command import Command
    from .dbus_service import UInt32
    from .gsettings_registry import SettingType
    from .scripts import default


@gsettings_registry.get_registry().gsettings_enum(
    "org.gnome.Orca.FindResultsVerbosity",
    values={"none": 0, "if-line-changed": 1, "all": 2},
)
class FindResultsVerbosity(Enum):
    """Find results verbosity level enumeration."""

    NONE = 0
    IF_LINE_CHANGED = 1
    ALL = 2

    @property
    def string_name(self) -> str:
        """Returns the lowercase string name for this enum value."""

        return self.name.lower().replace("_", "-")


@dataclass
class _AppModeState:
    """Tracks focus/browse mode state for a specific application."""

    in_focus_mode: bool = True
    focus_mode_is_sticky: bool = False
    browse_mode_is_sticky: bool = False
    user_has_overridden_auto_sticky_focus_mode: bool = False
    document_with_last_manual_mode_change: int | None = None


@gsettings_registry.get_registry().gsettings_schema("org.gnome.Orca.Document", name="document")
class DocumentPresenter(Extension):
    """Manages document-related presentation and navigation settings."""

    GROUP_LABEL = guilabels.KB_GROUP_DOCUMENTS

    _ALWAYS_FOCUS_MODE_ROLES = frozenset(
        (
            Atspi.Role.COMBO_BOX,
            Atspi.Role.ENTRY,
            Atspi.Role.LIST_BOX,
            Atspi.Role.MENU,
            Atspi.Role.MENU_ITEM,
            Atspi.Role.CHECK_MENU_ITEM,
            Atspi.Role.RADIO_MENU_ITEM,
            Atspi.Role.PAGE_TAB,
            Atspi.Role.PASSWORD_TEXT,
            Atspi.Role.PROGRESS_BAR,
            Atspi.Role.SLIDER,
            Atspi.Role.SPIN_BUTTON,
            Atspi.Role.TOOL_BAR,
            Atspi.Role.TREE_ITEM,
            Atspi.Role.TREE_TABLE,
            Atspi.Role.TREE,
        )
    )

    _SCHEMA = "document"

    def _get_setting(self, key: str, gtype: str, default: SettingType) -> SettingType:
        """Returns the dconf value for key, or default if not in dconf."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            key,
            gtype,
            default=default,
        )

    def __init__(self) -> None:
        self._made_find_announcement = False
        self._app_states: dict[int, _AppModeState] = {}
        super().__init__()

    def _register_commands(self) -> None:
        """Registers commands and sets up exclusive groups."""

        super()._register_commands()

        manager = command_manager.get_manager()
        manager.add_exclusive_groups(
            guilabels.KB_GROUP_MATH_NAVIGATION,
            guilabels.KB_GROUP_CARET_NAVIGATION,
        )
        manager.add_exclusive_groups(
            guilabels.KB_GROUP_MATH_NAVIGATION,
            guilabels.KB_GROUP_STRUCTURAL_NAVIGATION,
        )
        manager.add_exclusive_groups(
            guilabels.KB_GROUP_MATH_NAVIGATION,
            guilabels.KB_GROUP_TABLE_NAVIGATION,
        )

    def _get_commands(self) -> list[Command]:
        """Returns commands for registration."""

        return document_presenter_command_definitions.get_commands(self)

    def _get_state_for_app(self, app: Atspi.Accessible | None) -> _AppModeState:
        """Returns the mode state for the given app, creating if needed."""

        if app is None:
            return _AppModeState()

        app_hash = hash(app)
        if app_hash not in self._app_states:
            self._app_states[app_hash] = _AppModeState()
        return self._app_states[app_hash]

    def _get_current_app(self) -> Atspi.Accessible | None:
        """Returns the current application from the active script."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            return None
        return script.app

    def _is_likely_electron_app(self, app: Atspi.Accessible | None) -> bool:
        """Returns True if app is likely an Electron app (Chromium-based, not a browser)."""

        if app is None:
            return False

        toolkit = AXObject.get_toolkit_name(app).lower()
        if toolkit != "chromium":
            return False

        app_name = AXObject.get_name(app).lower()
        known_browsers = ("brave", "chromium", "edge", "chrome", "opera", "vivaldi")
        result = not any(browser in app_name for browser in known_browsers)
        tokens = ["DOCUMENT PRESENTER:", app, "is likely Electron app:", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    def _is_top_level_web_app(self, script: default.Script, obj: Atspi.Accessible | None) -> bool:
        """Returns True if obj is in a top-level web application (e.g., Google Docs)."""

        if obj is None:
            return False

        document = script.utilities.active_document()
        if document is None:
            return False

        if not AXUtilities.is_embedded(document):
            return False

        uri = AXUtilities.get_uri(document)
        result = bool(uri and uri.startswith("http"))
        tokens = ["DOCUMENT PRESENTER:", document, "is top-level web app:", result, ". URI:", uri]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return result

    def in_focus_mode(self, app: Atspi.Accessible | None = None) -> bool:
        """Returns True if focus mode is active for the given app."""

        if app is None:
            app = self._get_current_app()
        if app is None:
            return False
        app_hash = hash(app)
        if app_hash not in self._app_states:
            return False
        return self._app_states[app_hash].in_focus_mode

    def user_has_overridden_auto_sticky_focus_mode(
        self, app: Atspi.Accessible | None = None
    ) -> bool:
        """Returns True if the user has changed the mode Orca automatically made sticky."""

        if app is None:
            app = self._get_current_app()
        if app is None:
            return False
        app_hash = hash(app)
        if app_hash not in self._app_states:
            return False
        return self._app_states[app_hash].user_has_overridden_auto_sticky_focus_mode

    def set_user_has_overridden_auto_sticky_focus_mode(
        self, app: Atspi.Accessible | None, *, overridden: bool
    ) -> None:
        """Sets whether the user has changed the mode Orca automatically made sticky."""

        self._get_state_for_app(app).user_has_overridden_auto_sticky_focus_mode = overridden

    def user_last_changed_mode_in_document(
        self, script: default.Script, obj: Atspi.Accessible | None
    ) -> bool:
        """Returns True if the user last changed the mode in the document containing obj."""

        state = self._get_state_for_app(script.app)
        if state.document_with_last_manual_mode_change is None:
            return False

        document = script.utilities.get_top_level_document_for_object(obj)
        if document is None:
            return False
        return state.document_with_last_manual_mode_change == hash(document)

    def set_document_with_last_manual_mode_change(
        self, script: default.Script, obj: Atspi.Accessible | None
    ) -> None:
        """Records the document containing obj as where the user last changed the mode."""

        document = script.utilities.get_top_level_document_for_object(obj)
        state = self._get_state_for_app(script.app)
        state.document_with_last_manual_mode_change = None if document is None else hash(document)

    def clear_document_with_last_manual_mode_change(self, app: Atspi.Accessible | None) -> None:
        """Clears the record of the document in which the user last changed the mode."""

        self._get_state_for_app(app).document_with_last_manual_mode_change = None

    def focus_mode_is_sticky(self, app: Atspi.Accessible | None = None) -> bool:
        """Returns True if focus mode is sticky for the given app."""

        if app is None:
            app = self._get_current_app()
        if app is None:
            return False
        app_hash = hash(app)
        if app_hash not in self._app_states:
            return False
        return self._app_states[app_hash].focus_mode_is_sticky

    def browse_mode_is_sticky(self, app: Atspi.Accessible | None = None) -> bool:
        """Returns True if browse mode is sticky for the given app."""

        if app is None:
            app = self._get_current_app()
        if app is None:
            return False
        app_hash = hash(app)
        if app_hash not in self._app_states:
            return False
        return self._app_states[app_hash].browse_mode_is_sticky

    def _set_presentation_mode(
        self,
        script: default.Script,
        *,
        use_focus_mode: bool,
        obj: Atspi.Accessible | None = None,
        document: Atspi.Accessible | None = None,
        notify_user: bool = True,
    ) -> bool:
        """Sets the presentation mode to focus or browse mode."""

        tokens = [
            "DOCUMENT PRESENTER: set_presentation_mode. Use focus mode:",
            use_focus_mode,
            ",",
            obj,
            "in",
            document,
            "notify user:",
            notify_user,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if obj is not None and AXObject.is_dead(obj):
            obj = None

        if not script.utilities.in_document_content(obj):
            if notify_user:
                presentation_manager.get_manager().present_message(messages.DOCUMENT_NOT_IN_A)
            return False

        has_state = self.has_state_for_app(script.app)
        in_focus_mode = self.in_focus_mode(script.app)
        if has_state and in_focus_mode == use_focus_mode:
            msg = "DOCUMENT PRESENTER: Presentation mode already set."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        obj = focus_manager.get_manager().resolve_caret_position(script, document).obj

        if in_focus_mode and not use_focus_mode:
            parent = AXObject.get_parent(obj)
            target = None
            if AXUtilities.is_list_box(parent):
                target = parent
            elif AXUtilities.is_menu(parent):
                target = AXObject.get_parent(parent)
            if target is not None:
                root = document or script.utilities.get_top_level_document_for_object(obj)
                if root is not None:
                    focus_manager.get_manager().set_caret_position(script, target, -1, root=root)

        if not in_focus_mode and use_focus_mode:
            if (
                caret_navigator.get_navigator().last_input_event_was_navigation_command()
                or structural_navigator.get_navigator().last_input_event_was_navigation_command()
                or table_navigator.get_navigator().last_input_event_was_navigation_command()
            ):
                AXObject.grab_focus(obj)

        if notify_user:
            msg = messages.MODE_FOCUS if use_focus_mode else messages.MODE_BROWSE
            presentation_manager.get_manager().present_message(msg)

        state = self._get_state_for_app(script.app)
        state.in_focus_mode = use_focus_mode
        state.focus_mode_is_sticky = False
        state.browse_mode_is_sticky = False

        reason = "setting presentation mode"
        if not use_focus_mode:
            self._enable_document_navigators(script, reason)

        self.suspend_navigators(script, suspended=use_focus_mode, reason=reason)
        return True

    def suspend_navigators(self, script: default.Script, *, suspended: bool, reason: str) -> bool:
        """Suspends or unsuspends navigation commands. Returns True if state changed."""

        if not suspended and math_navigator.get_navigator().is_active():
            msg = "DOCUMENT PRESENTER: Not unsuspending navigators: math navigation is active."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        caret_navigator.get_navigator().suspend_commands(script, suspended=suspended, reason=reason)
        structural_navigator.get_navigator().suspend_commands(
            script, suspended=suspended, reason=reason
        )
        return True

    def enter_math_navigation(self, script: default.Script, obj: Atspi.Accessible) -> bool:
        """Enters math navigation mode for the given math object."""

        if not math_navigator.get_navigator().enter_math_mode(obj):
            return False

        self.suspend_navigators(script, suspended=True, reason="math navigation")
        math_navigator.get_navigator().suspend_commands(
            script, suspended=False, reason="math navigation"
        )
        return True

    def exit_math_navigation(self, script: default.Script) -> None:
        """Exits math navigation mode and restores normal navigation."""

        nav = math_navigator.get_navigator()
        if nav.is_active():
            nav.reset(script)
        nav.suspend_commands(script, suspended=True, reason="leaving math navigation")
        self.suspend_navigators(script, suspended=False, reason="leaving math navigation")

    def _enable_document_navigators(self, script: default.Script, reason: str) -> None:
        """Enables document navigators for the given script."""

        tokens = ["DOCUMENT PRESENTER: _enable_document_navigators. Reason:", reason]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        structural_navigator.get_navigator().set_mode(
            script,
            StructuralNavigationMode.DOCUMENT,
        )
        caret_navigator.get_navigator().set_enabled_for_script(script, enabled=True)

    def _get_focus_mode_decision_by_state(self, obj: Atspi.Accessible) -> tuple[bool, str]:
        """Returns (True, reason) if obj's state makes it a focus mode widget."""

        if AXUtilities.is_editable(obj):
            return True, "it's editable"

        if (
            AXUtilities.is_expandable(obj)
            and AXUtilities.is_focusable(obj)
            and AXObject.get_attribute(obj, "tag") != "summary"
            and not AXUtilities.is_link(obj)
        ):
            return True, "it's expandable and focusable"

        return False, ""

    def _get_focus_mode_decision_by_role(
        self,
        script: default.Script,
        obj: Atspi.Accessible,
    ) -> tuple[bool | None, str]:
        """Returns (True/False, reason) if role determines focus mode, or (None, '') if unclear."""

        role = AXObject.get_role(obj)
        if role in self._ALWAYS_FOCUS_MODE_ROLES:
            return True, "due to its role"

        if role in (Atspi.Role.TABLE_CELL, Atspi.Role.TABLE):
            if AXUtilities.is_layout_table(AXUtilities.get_table(obj)):
                return False, "it's layout only"
            if AXUtilities.is_pdf(script.utilities.get_document_for_object(obj)):
                return False, "it's in a PDF"

        if AXUtilities.is_list_box_item(obj, role):
            return True, "it's a listbox item"

        if AXUtilities.is_button_with_popup(obj, role):
            return True, "it's a button with popup"

        if role == Atspi.Role.SEPARATOR and AXUtilities.is_focusable(obj):
            return True, "it's a focusable separator"

        if role == Atspi.Role.EMBEDDED:
            if script.utilities.has_name_and_action_and_no_useful_children(obj):
                return False, "has name and action and no useful children"
            return True, "based on presumed functionality"

        if role == Atspi.Role.TABLE and AXUtilities.is_grid(obj, role):
            return True, "it's a grid"

        return None, ""

    def _get_focus_mode_decision_by_ancestry(
        self,
        script: default.Script,
        obj: Atspi.Accessible,
    ) -> tuple[bool, str]:
        """Returns (True, reason) if obj's ancestry makes it a focus mode widget."""

        if AXUtilities.is_grid_descendant(obj):
            return True, "it's a grid descendant"
        if AXUtilities.is_menu_descendant(obj):
            return True, "it's a menu descendant"
        if AXUtilities.is_tool_bar_descendant(obj):
            return True, "it's a toolbar descendant"
        if AXUtilities.is_tree_or_tree_table_descendant(obj):
            return True, "it's a tree or tree table descendant"
        if script.utilities.is_content_editable_with_embedded_objects(obj):
            return True, "it's content editable"

        return False, ""

    def is_focus_mode_widget(self, script: default.Script, obj: Atspi.Accessible) -> bool:
        """Returns True if obj should be interacted with in focus mode."""

        result, reason = self._get_focus_mode_decision_by_state(obj)
        if not result:
            role_result, reason = self._get_focus_mode_decision_by_role(script, obj)
            if role_result is None:
                result, reason = self._get_focus_mode_decision_by_ancestry(script, obj)
            else:
                result = role_result

        prefix = "is" if result else "is not"
        if reason:
            tokens = ["DOCUMENT PRESENTER:", obj, prefix, "focus mode widget:", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        return result

    @dbus_service.command
    def enable_sticky_browse_mode(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Enables sticky browse mode."""

        tokens = ["DOCUMENT PRESENTER: enable_sticky_browse_mode(", event, ",", notify_user, ")"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not script.utilities.in_document_content():
            if notify_user:
                presentation_manager.get_manager().present_message(messages.DOCUMENT_NOT_IN_A)
            return True

        state = self._get_state_for_app(script.app)

        if not state.browse_mode_is_sticky or notify_user:
            presentation_manager.get_manager().present_message(messages.MODE_BROWSE_IS_STICKY)

        state.in_focus_mode = False
        state.focus_mode_is_sticky = False
        state.browse_mode_is_sticky = True
        if event is not None:
            state.user_has_overridden_auto_sticky_focus_mode = True

        reason = "enable sticky browse mode"
        self.suspend_navigators(script, suspended=state.in_focus_mode, reason=reason)
        return True

    @dbus_service.command
    def enable_sticky_focus_mode(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Enables sticky focus mode."""

        tokens = ["DOCUMENT PRESENTER: enable_sticky_focus_mode(", event, ",", notify_user, ")"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not script.utilities.in_document_content():
            if notify_user:
                presentation_manager.get_manager().present_message(messages.DOCUMENT_NOT_IN_A)
            return True

        state = self._get_state_for_app(script.app)

        if not state.focus_mode_is_sticky or notify_user:
            presentation_manager.get_manager().present_message(messages.MODE_FOCUS_IS_STICKY)

        state.in_focus_mode = True
        state.focus_mode_is_sticky = True
        state.browse_mode_is_sticky = False
        if event is not None:
            state.user_has_overridden_auto_sticky_focus_mode = True

        reason = "enable sticky focus mode"
        self.suspend_navigators(script, suspended=state.in_focus_mode, reason=reason)
        return True

    @dbus_service.command
    def toggle_presentation_mode(
        self,
        script: default.Script,
        event: input_event.InputEvent | None = None,
        document: Atspi.Accessible | None = None,
        *,
        notify_user: bool = True,
    ) -> bool:
        """Switches between browse mode and focus mode (user-initiated)."""

        if not script.utilities.in_document_content():
            if notify_user:
                presentation_manager.get_manager().present_message(messages.DOCUMENT_NOT_IN_A)
            return True

        use_focus = not self.in_focus_mode(script.app)
        obj = focus_manager.get_manager().resolve_caret_position(script, document).obj
        if event is not None and use_focus:
            AXObject.grab_focus(obj)

        self._set_presentation_mode(
            script,
            use_focus_mode=use_focus,
            obj=obj,
            document=document,
            notify_user=notify_user,
        )
        if event is not None:
            self.set_user_has_overridden_auto_sticky_focus_mode(script.app, overridden=True)
            self.set_document_with_last_manual_mode_change(script, obj)
        return True

    @dbus_service.getter
    def get_in_focus_mode(self) -> bool:
        """Returns True if focus mode is active (web content only)."""

        if script := script_manager.get_manager().get_active_script():
            return self.in_focus_mode(script.app)
        return False

    @dbus_service.getter
    def get_focus_mode_is_sticky(self) -> bool:
        """Returns True if focus mode is active and 'sticky' (web content only)."""

        if script := script_manager.get_manager().get_active_script():
            return self.focus_mode_is_sticky(script.app)
        return False

    @dbus_service.getter
    def get_browse_mode_is_sticky(self) -> bool:
        """Returns True if browse mode is active and 'sticky' (web content only)."""

        if script := script_manager.get_manager().get_active_script():
            return self.browse_mode_is_sticky(script.app)
        return False

    def restore_mode_for_script(self, script: default.Script) -> None:
        """Restores navigator suspension state when a script is activated."""

        if script.app is None:
            return

        app_hash = hash(script.app)
        if app_hash not in self._app_states:
            return

        state = self._app_states[app_hash]

        # When restoring browse mode, also re-enable the navigators.
        # This is needed because another script (e.g. file browser) may have
        # disabled them via set_mode(OFF) while it was active.
        reason = "restoring mode state for activated script"
        if not state.in_focus_mode:
            self._enable_document_navigators(script, reason)

        self.suspend_navigators(script, suspended=state.in_focus_mode, reason=reason)

        tokens = [
            "DOCUMENT PRESENTER: Restored mode for",
            script.app,
            ". Focus mode:",
            state.in_focus_mode,
            "Focus sticky:",
            state.focus_mode_is_sticky,
            "Browse sticky:",
            state.browse_mode_is_sticky,
            "User overrode auto sticky focus mode:",
            state.user_has_overridden_auto_sticky_focus_mode,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def has_state_for_app(self, app: Atspi.Accessible | None) -> bool:
        """Returns True if mode state exists for the given app."""

        if app is None:
            return False
        return hash(app) in self._app_states

    def clear_state_for_app(self, app: Atspi.Accessible | None) -> None:
        """Clears mode state when an app is closed."""

        if app is None:
            return
        app_hash = hash(app)
        if app_hash in self._app_states:
            del self._app_states[app_hash]
            tokens = ["DOCUMENT PRESENTER: Cleared state for", app]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _handle_entering_document(
        self,
        script: default.Script,
        new_focus: Atspi.Accessible,
        old_focus: Atspi.Accessible | None,
    ) -> bool:
        """Handles mode/navigator setup when entering a document from outside."""

        if self.focus_mode_is_sticky(script.app):
            presentation_manager.get_manager().present_message(messages.MODE_FOCUS_IS_STICKY)
            reason = "locus of focus now in document, focus mode is sticky"
            self.suspend_navigators(script, suspended=True, reason=reason)
            return True

        if self.browse_mode_is_sticky(script.app):
            presentation_manager.get_manager().present_message(messages.MODE_BROWSE_IS_STICKY)
            reason = "locus of focus now in document, browse mode is sticky"
            self._enable_document_navigators(script, reason)
            self.suspend_navigators(script, suspended=False, reason=reason)
            return True

        # Only do app-type detection if setting is enabled and user hasn't explicitly
        # toggled mode. This allows the user to escape auto-enabled sticky focus mode.
        if (
            self.get_auto_sticky_focus_mode_for_web_apps()
            and not self.user_has_overridden_auto_sticky_focus_mode(script.app)
        ):
            if self._is_likely_electron_app(script.app):
                msg = "DOCUMENT PRESENTER: Electron app detected, enabling sticky focus mode"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.enable_sticky_focus_mode(script, notify_user=True)
                return True

            if self._is_top_level_web_app(script, new_focus):
                msg = "DOCUMENT PRESENTER: Top-level web app detected, enabling sticky focus mode"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                self.enable_sticky_focus_mode(script, notify_user=True)
                return True

        use_focus = self.use_focus_mode(new_focus, old_focus)
        reason = "entering document"
        if not use_focus:
            self._enable_document_navigators(script, reason)

        state = self._get_state_for_app(script.app)
        state.in_focus_mode = use_focus
        self.suspend_navigators(script, suspended=use_focus, reason=reason)

        if use_focus:
            presentation_manager.get_manager().present_message(messages.MODE_FOCUS)
        else:
            presentation_manager.get_manager().present_message(messages.MODE_BROWSE)

        return True

    def update_mode_if_needed(
        self,
        script: default.Script,
        old_focus: Atspi.Accessible | None,
        new_focus: Atspi.Accessible | None,
        *,
        event: Atspi.Event | None = None,
    ) -> bool:
        """Updates focus/browse mode based on a focus change. Returns True if handled."""

        old_doc = script.utilities.get_top_level_document_for_object(old_focus)
        new_doc = script.utilities.get_top_level_document_for_object(new_focus)

        # The removed child can be the old focus or one of its ancestors.
        if (
            old_doc is None
            and new_doc is not None
            and old_focus is not None
            and event is not None
            and event.type.startswith("object:children-changed:remove")
        ):
            parent_doc = script.utilities.get_top_level_document_for_object(event.source)
            if parent_doc == new_doc:
                old_doc = parent_doc

        tokens = [
            "DOCUMENT PRESENTER: Updating mode for focus change.",
            "Old focus:",
            old_focus,
            "old doc:",
            old_doc,
            "New focus:",
            new_focus,
            "new doc:",
            new_doc,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if new_doc is None:
            self.reset_find_announcement_state()
            if math_navigator.get_navigator().is_active():
                self.exit_math_navigation(script)
            reason = "locus of focus no longer in document"
            self.suspend_navigators(script, suspended=False, reason=reason)
            structural_navigator.get_navigator().set_mode(
                script,
                StructuralNavigationMode.OFF,
            )
            caret_navigator.get_navigator().set_enabled_for_script(script, enabled=False)
            return True

        if math_navigator.get_navigator().is_active() and AXUtilitiesMath.find_math_root(new_focus):
            return True

        if old_doc is None and not focus_manager.get_manager().old_focus_was_dead():
            return self._handle_entering_document(script, new_focus, old_focus)

        # Focus change within document
        if self.focus_mode_is_sticky(script.app):
            return False
        if self.browse_mode_is_sticky(script.app):
            return False

        use_focus = self.use_focus_mode(new_focus, old_focus)
        if use_focus != self.in_focus_mode(script.app):
            msg = "DOCUMENT PRESENTER: Mode changed automatically. Clearing the manual change."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            self.clear_document_with_last_manual_mode_change(script.app)
        self._set_presentation_mode(
            script, use_focus_mode=use_focus, obj=new_focus, document=new_doc
        )
        return True

    def reset_find_announcement_state(self) -> None:
        """Resets the find announcement state."""

        self._made_find_announcement = False

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_NATIVE_NAV_TRIGGERS_FOCUS_MODE,
        schema="document",
        gtype="b",
        default=True,
        summary="Native navigation triggers focus mode",
        migration_key="nativeNavTriggersFocusMode",
    )
    @dbus_service.getter
    def get_native_nav_triggers_focus_mode(self) -> bool:
        """Returns whether native navigation triggers focus mode."""

        return self._get_setting(
            DocumentSettings.KEY_NATIVE_NAV_TRIGGERS_FOCUS_MODE, "b", default=True
        )

    @dbus_service.setter
    def set_native_nav_triggers_focus_mode(self, value: bool) -> bool:
        """Sets whether native navigation triggers focus mode."""

        if self.get_native_nav_triggers_focus_mode() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting native nav triggers focus mode to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_NATIVE_NAV_TRIGGERS_FOCUS_MODE,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_AUTO_STICKY_FOCUS_MODE,
        schema="document",
        gtype="b",
        default=True,
        summary="Auto-detect sticky focus mode for web apps",
        migration_key="autoStickyFocusModeForWebApps",
    )
    @dbus_service.getter
    def get_auto_sticky_focus_mode_for_web_apps(self) -> bool:
        """Returns whether to auto-detect web apps and enable sticky focus mode."""

        return self._get_setting(DocumentSettings.KEY_AUTO_STICKY_FOCUS_MODE, "b", default=True)

    @dbus_service.setter
    def set_auto_sticky_focus_mode_for_web_apps(self, value: bool) -> bool:
        """Sets whether to auto-detect web apps and enable sticky focus mode."""

        if self.get_auto_sticky_focus_mode_for_web_apps() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting auto sticky focus mode for web apps to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_AUTO_STICKY_FOCUS_MODE,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_SAY_ALL_ON_LOAD,
        schema="document",
        gtype="b",
        default=True,
        summary="Perform say all when document loads",
        migration_key="sayAllOnLoad",
    )
    @dbus_service.getter
    def get_say_all_on_load(self) -> bool:
        """Returns whether to perform say all when a document loads."""

        return self._get_setting(DocumentSettings.KEY_SAY_ALL_ON_LOAD, "b", default=True)

    @dbus_service.setter
    def set_say_all_on_load(self, value: bool) -> bool:
        """Sets whether to perform say all when a document loads."""

        if self.get_say_all_on_load() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting say all on load to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA, DocumentSettings.KEY_SAY_ALL_ON_LOAD, value
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_PAGE_SUMMARY_ON_LOAD,
        schema="document",
        gtype="b",
        default=True,
        summary="Present page summary when document loads",
        migration_key="pageSummaryOnLoad",
    )
    @dbus_service.getter
    def get_page_summary_on_load(self) -> bool:
        """Returns whether to present a page summary when a document loads."""

        return self._get_setting(DocumentSettings.KEY_PAGE_SUMMARY_ON_LOAD, "b", default=True)

    @dbus_service.setter
    def set_page_summary_on_load(self, value: bool) -> bool:
        """Sets whether to present a page summary when a document loads."""

        if self.get_page_summary_on_load() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting page summary on load to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_PAGE_SUMMARY_ON_LOAD,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_FIND_RESULTS_VERBOSITY,
        schema="document",
        genum="org.gnome.Orca.FindResultsVerbosity",
        default="all",
        summary="Find results verbosity (none, if-line-changed, all)",
        migration_key="findResultsVerbosity",
    )
    def get_find_results_verbosity_name(self) -> str:
        """Returns the find results verbosity level as a string name."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            DocumentSettings.KEY_FIND_RESULTS_VERBOSITY,
            "",
            genum="org.gnome.Orca.FindResultsVerbosity",
            default="all",
        )

    @dbus_service.getter
    def get_speak_find_results(self) -> bool:
        """Returns whether to speak find results."""

        return self.get_find_results_verbosity_name() != "none"

    @dbus_service.setter
    def set_speak_find_results(self, value: bool) -> bool:
        """Sets whether to speak find results."""

        if self.get_speak_find_results() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting speak find results to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        name = "all" if value else "none"
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_FIND_RESULTS_VERBOSITY,
            name,
        )
        return True

    @dbus_service.getter
    def get_only_speak_changed_lines(self) -> bool:
        """Returns whether to only speak changed lines during find."""

        return self.get_find_results_verbosity_name() == "if-line-changed"

    @dbus_service.setter
    def set_only_speak_changed_lines(self, value: bool) -> bool:
        """Sets whether to only speak changed lines during find."""

        if self.get_only_speak_changed_lines() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting only speak changed lines to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        name = "if-line-changed" if value else "all"
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_FIND_RESULTS_VERBOSITY,
            name,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=DocumentSettings.KEY_FIND_RESULTS_MINIMUM_LENGTH,
        schema="document",
        gtype="i",
        default=4,
        summary="Minimum length for find results to be spoken",
        migration_key="findResultsMinimumLength",
    )
    @dbus_service.getter
    def get_find_results_minimum_length(self) -> UInt32:
        """Returns the minimum length for find results to be spoken."""

        return self._get_setting(DocumentSettings.KEY_FIND_RESULTS_MINIMUM_LENGTH, "i", 4)

    @dbus_service.setter
    def set_find_results_minimum_length(self, value: UInt32) -> bool:
        """Sets the minimum length for find results to be spoken."""

        if self.get_find_results_minimum_length() == value:
            return True

        tokens = ["DOCUMENT PRESENTER: Setting find results minimum length to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            DocumentSettings.KEY_FIND_RESULTS_MINIMUM_LENGTH,
            value,
        )
        return True

    def _restrict_find_results_to_cell(
        self,
        obj: Atspi.Accessible,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Limits find-result contents to obj's table cell rather than the whole row."""

        cell = AXUtilities.find_ancestor_inclusive(obj, AXUtilities.is_table_cell)
        if cell is None:
            return contents

        return [
            content
            for content in contents
            if AXUtilities.find_ancestor_inclusive(content[0], AXUtilities.is_table_cell) == cell
        ]

    # pylint: disable-next=too-many-locals
    def present_find_results(self, obj: Atspi.Accessible, offset: int) -> bool:
        """Presents find results if appropriate based on settings. Returns True if presented."""

        if not self.get_speak_find_results():
            msg = "DOCUMENT PRESENTER: Speaking find results is disabled."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        script = script_manager.get_manager().get_active_script()
        if script is None:
            msg = "DOCUMENT PRESENTER: No active script for find results presentation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        document = script.utilities.get_document_for_object(obj)
        if document is None:
            msg = "DOCUMENT PRESENTER: No document for find results presentation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        start = AXUtilities.get_selection_start_offset(obj)
        if start < 0:
            msg = "DOCUMENT PRESENTER: Invalid selection start for find results presentation."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        tokens = [
            "DOCUMENT PRESENTER: Find results",
            obj,
            "offset:",
            offset,
            ", selection start offset:",
            start,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        offset = max(offset, start)
        prior_position = focus_manager.get_manager().resolve_caret_position(script, document)
        focus_manager.get_manager().set_caret_position(script, obj, offset, root=document)

        end = AXUtilities.get_selection_end_offset(obj)
        if end - start < self.get_find_results_minimum_length():
            manager = input_event_manager.get_manager()
            if (
                manager.last_event_was_printable_key()
                or manager.last_event_was_backspace()
                or manager.last_event_was_delete()
            ) and AXUtilities.is_editable(focus_manager.get_manager().get_locus_of_focus()):
                msg = "DOCUMENT PRESENTER: Search term is shorter than the minimum length."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

        if self._made_find_announcement:
            if prior_position.obj == obj and prior_position.offset == offset:
                msg = "DOCUMENT PRESENTER: Find result location is unchanged. Not presenting."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False

            if self.get_only_speak_changed_lines():
                context_rect = AXText.get_range_rect(
                    prior_position.obj, prior_position.offset, prior_position.offset + 1
                )
                current_rect = AXText.get_range_rect(obj, offset, offset + 1)
                if AXUtilities.rects_are_on_same_line(context_rect, current_rect):
                    msg = "DOCUMENT PRESENTER: Find result is on the same line as the last one."
                    debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                    return False

        contents = script.utilities.get_line_contents_at_offset(obj, offset)
        contents = self._restrict_find_results_to_cell(obj, contents)
        presentation_manager.get_manager().speak_contents(contents)
        script.update_braille(obj)

        results_count = script.utilities.get_find_results_count()
        if results_count:
            presentation_manager.get_manager().present_message(results_count)

        self._made_find_announcement = True
        return True

    def _force_browse_mode_for_web_app_descendant(
        self,
        script: default.Script,
        obj: Atspi.Accessible,
    ) -> bool:
        """Returns True if we should force browse mode for web-app descendant obj."""

        if not AXUtilities.is_embedded_descendant(obj):
            return False

        if AXUtilities.is_tool_tip(obj):
            return AXUtilities.is_focused(obj)

        document = AXUtilities.find_ancestor_inclusive(obj, AXUtilities.is_document)
        if document is not None and AXUtilities.is_embedded_descendant(document):
            return not self.is_focus_mode_widget(script, obj)

        return False

    def _get_focus_mode_decision_by_navigation(
        self,
        script: default.Script,
        obj: Atspi.Accessible,
        prev_obj: Atspi.Accessible | None,
    ) -> tuple[bool | None, str]:
        """Returns (True/False, reason) if navigation state determines focus mode.

        Returns (None, '') if navigation doesn't determine the result.
        """

        if self.focus_mode_is_sticky(script.app):
            return True, "focus mode is sticky"
        if self.browse_mode_is_sticky(script.app):
            return False, "browse mode is sticky"
        if focus_manager.get_manager().in_say_all():
            return self.in_focus_mode(script.app), "SayAll preserves current mode"
        if table_navigator.get_navigator().last_input_event_was_navigation_command():
            return self.in_focus_mode(script.app), "table nav preserves current mode"

        _structural_navigator = structural_navigator.get_navigator()
        if _structural_navigator.last_command_prevents_focus_mode():
            return False, "prevented by structural nav settings"
        _caret_navigator = caret_navigator.get_navigator()
        if (
            _caret_navigator.last_command_prevents_focus_mode()
            and not AXUtilities.is_tool_tip_descendant(prev_obj, inclusive=True)
        ):
            return False, "prevented by caret nav settings"

        if not self.get_native_nav_triggers_focus_mode():
            old_doc = script.utilities.get_top_level_document_for_object(prev_obj)
            new_doc = script.utilities.get_top_level_document_for_object(obj)
            if (
                old_doc == new_doc
                and not _structural_navigator.last_input_event_was_navigation_command()
                and not _caret_navigator.last_input_event_was_navigation_command()
            ):
                return self.in_focus_mode(script.app), "prevented by native nav settings"

        return None, ""

    def use_focus_mode(
        self,
        obj: Atspi.Accessible,
        prev_obj: Atspi.Accessible | None = None,
    ) -> bool:
        """Returns True if we should use focus mode in obj."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            msg = "DOCUMENT PRESENTER: No active script for focus mode decision."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        if prev_obj and AXObject.is_dead(prev_obj):
            prev_obj = None

        nav_result, reason = self._get_focus_mode_decision_by_navigation(script, obj, prev_obj)
        if nav_result is not None:
            prefix = "Using" if nav_result else "Not using"
            tokens = ["DOCUMENT PRESENTER:", prefix, "focus mode:", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return nav_result

        stay_in_focus = (
            self.in_focus_mode(script.app)
            and (AXUtilities.is_link(obj) or AXUtilities.is_radio_button(obj))
            and input_event_manager.get_manager().last_event_was_unmodified_arrow()
        )
        if self.is_focus_mode_widget(script, obj) or stay_in_focus:
            reason = "is a focus mode widget" if not stay_in_focus else "arrowing in link/radio"
            tokens = ["DOCUMENT PRESENTER: Using focus mode:", obj, reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        if AXUtilities.is_embedded_descendant(obj):
            if self._force_browse_mode_for_web_app_descendant(script, obj):
                tokens = ["DOCUMENT PRESENTER: Forcing browse mode for web app descendant", obj]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False
            if not AXUtilities.is_embedded_descendant(prev_obj):
                msg = "DOCUMENT PRESENTER: Using focus mode: just entered a web application"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True
            if self.in_focus_mode(script.app):
                msg = "DOCUMENT PRESENTER: Staying in focus mode: inside a web application"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True
            if self.user_last_changed_mode_in_document(script, obj):
                msg = "DOCUMENT PRESENTER: Not using focus mode: user changed the mode here"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return False
            msg = "DOCUMENT PRESENTER: Using focus mode: focus moved inside a web application"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        tokens = ["DOCUMENT PRESENTER: Not using focus mode for", obj, "due to lack of cause"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return False

    def create_preferences_grid(
        self,
        title_change_callback: Callable[[str], None] | None = None,
    ) -> DocumentPreferencesGrid:
        """Returns the preferences grid for document settings."""

        return DocumentPreferencesGrid(
            self,
            caret_navigator.get_navigator().create_preferences_grid(),
            structural_navigator.get_navigator().create_preferences_grid(),
            table_navigator.get_navigator().create_preferences_grid(),
            math_presenter.get_presenter().create_preferences_grid(),
            title_change_callback=title_change_callback,
        )


_presenter = DocumentPresenter()


def get_presenter() -> DocumentPresenter:
    """Returns the Document Presenter."""

    return _presenter
