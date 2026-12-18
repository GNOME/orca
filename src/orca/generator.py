# Orca
#
# Copyright 2009 Sun Microsystems Inc.
# Copyright 2015-2016 Igalia, S.L.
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
# pylint: disable=unused-argument

"""Superclass of classes used to generate presentations for objects."""

from __future__ import annotations

import re
import time
from dataclasses import replace
from difflib import SequenceMatcher
from enum import Enum
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from . import ax_cache_manager, debug, messages, object_properties
from .ax_object import AXObject
from .ax_text import AXText
from .ax_utilities import AXUtilities
from .ax_value import AXValue
from .enums import ActivePresentationMode, PresentationReason
from .generator_context import ContentItem, ContentPosition, GeneratorContext

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable, Sequence
    from typing import ParamSpec

    from .script import Script

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


_Item = TypeVar("_Item")
_TextItem = TypeVar("_TextItem")
_Context = TypeVar("_Context", bound=GeneratorContext)


class GeneratorMode(Enum):
    """The type of output a generator produces."""

    SPEECH = "speech"
    BRAILLE = "braille"
    SOUND = "sound"


class _GeneratorCache:
    """Provides generator-specific access to manager-backed cached values."""

    DESCRIPTION = "Generator.description"
    IMAGE_DESCRIPTION = "Generator.image-description"
    STATIC_TEXT = "Generator.static-text"
    TEXT_SUBSTRING = "Generator.text-substring"
    TEXT_LINE = "Generator.text-line"
    TEXT = "Generator.text"
    TEXT_EXPANDING_EOCS = "Generator.text-expanding-eocs"
    DESCENDANTS = "Generator.descendants"
    NESTING_LEVEL = "Generator.nesting-level"
    TREE_ITEM_LEVEL = "Generator.tree-item-level"
    IS_NAMELESS_TOGGLE = "Generator.is-nameless-toggle"
    IS_DESCRIPTION_USED_FOR_NAME = "Generator.is-description-used-for-name"
    IS_DESCRIPTION_USED_FOR_STATIC_TEXT = "Generator.is-description-used-for-static-text"
    _CACHE_CLEAR_INTERVAL_SECONDS = 2

    def __init__(self) -> None:
        manager = ax_cache_manager.get_manager()
        for namespace in (
            self.DESCRIPTION,
            self.IMAGE_DESCRIPTION,
            self.STATIC_TEXT,
            self.TEXT_SUBSTRING,
            self.TEXT_LINE,
            self.TEXT,
            self.TEXT_EXPANDING_EOCS,
            self.DESCENDANTS,
            self.NESTING_LEVEL,
            self.TREE_ITEM_LEVEL,
            self.IS_NAMELESS_TOGGLE,
            self.IS_DESCRIPTION_USED_FOR_NAME,
            self.IS_DESCRIPTION_USED_FOR_STATIC_TEXT,
        ):
            manager.register_cache(
                self,
                namespace,
                lifetime=ax_cache_manager.Lifetime.PROCESS,
                clear_on_demand=ax_cache_manager.ClearPolicy.PRESERVE,
                clear_interval_seconds=self._CACHE_CLEAR_INTERVAL_SECONDS,
            )
        self._caches = {
            namespace: manager.get_cache(self, namespace)
            for namespace in (
                self.DESCRIPTION,
                self.IMAGE_DESCRIPTION,
                self.STATIC_TEXT,
                self.TEXT_SUBSTRING,
                self.TEXT_LINE,
                self.TEXT,
                self.TEXT_EXPANDING_EOCS,
                self.DESCENDANTS,
                self.NESTING_LEVEL,
                self.TREE_ITEM_LEVEL,
                self.IS_NAMELESS_TOGGLE,
                self.IS_DESCRIPTION_USED_FOR_NAME,
                self.IS_DESCRIPTION_USED_FOR_STATIC_TEXT,
            )
        }

    def get_value(
        self,
        namespace: str,
        key: Hashable,
        default: object = None,
        *,
        subkey: Hashable | None = None,
    ) -> Any:  # orca-rules: type-annotations
        """Returns a cached value for key."""

        cache = self._caches.get(namespace)
        if cache is None:
            return default

        scope = ax_cache_manager.active_stable_tree_scope()
        if scope is not None:
            value = cache.get_scoped(scope, key, ax_cache_manager.MISSING)
        else:
            value = cache.get(key, ax_cache_manager.MISSING)
        if value is ax_cache_manager.MISSING:
            return default
        if subkey is not None:
            value = value.get(subkey, default)
        if isinstance(value, list):
            return list(value)
        return value

    def set_value(
        self, namespace: str, key: Hashable, value: object, *, subkey: Hashable | None = None
    ) -> None:
        """Stores a cached value for key."""

        cache = self._caches.get(namespace)
        if cache is None:
            return

        if isinstance(value, list):
            value = list(value)
        scope = ax_cache_manager.active_stable_tree_scope()
        if subkey is not None:
            values = cache.get_scoped(scope, key) if scope is not None else cache.get(key)
            if values is ax_cache_manager.MISSING:
                values = {}
            values[subkey] = value
            value = values
        if scope is not None:
            cache.put_scoped(scope, key, value)
            return
        cache.put(key, value)

    def clear_text(self, obj: Atspi.Accessible) -> None:
        """Discards the object's text and ranges without searching other objects' entries."""

        key = ax_cache_manager.get_object_key(obj)
        scope = ax_cache_manager.active_stable_tree_scope()
        for namespace in (
            self.STATIC_TEXT,
            self.TEXT_SUBSTRING,
            self.TEXT_LINE,
            self.TEXT,
            self.TEXT_EXPANDING_EOCS,
            self.IS_DESCRIPTION_USED_FOR_STATIC_TEXT,
        ):
            cache = self._caches[namespace]
            if cache is not None:
                cache.discard(key)
                if scope is not None:
                    cache.discard_scoped(scope, key)


class Generator(Generic[_Item, _Context, _TextItem]):
    """Superclass of classes used to generate presentations for objects."""

    _CACHE = _GeneratorCache()

    @staticmethod
    def clear_cached_text(obj: Atspi.Accessible) -> None:
        """Invalidates generated text for an object whose text has changed."""

        Generator._CACHE.clear_text(obj)

    def __init__(self, script: Script, mode: GeneratorMode) -> None:
        self._mode: GeneratorMode = mode
        self._script: Script = script
        self._context: _Context = None  # type: ignore[assignment]
        self._reading_row: bool = False
        self._is_generating_descendants: bool = False
        self._active_progress_bars: dict[Atspi.Accessible, tuple[float, int | None]] = {}
        self._generators: dict[Atspi.Role | str, Callable[[Atspi.Accessible], list[_Item]]] = {
            Atspi.Role.ALERT: self._generate_alert,
            Atspi.Role.ANIMATION: self._generate_animation,
            Atspi.Role.ARTICLE: self._generate_article,
            "ROLE_ARTICLE_IN_FEED": self._generate_article_in_feed,
            Atspi.Role.BLOCK_QUOTE: self._generate_block_quote,
            Atspi.Role.BUTTON: self._generate_push_button,
            Atspi.Role.CANVAS: self._generate_canvas,
            Atspi.Role.CAPTION: self._generate_caption,
            Atspi.Role.CHECK_BOX: self._generate_check_box,
            Atspi.Role.CHECK_MENU_ITEM: self._generate_check_menu_item,
            Atspi.Role.COLOR_CHOOSER: self._generate_color_chooser,
            Atspi.Role.COLUMN_HEADER: self._generate_column_header,
            Atspi.Role.COMBO_BOX: self._generate_combo_box,
            "ROLE_CODE_BLOCK": self._generate_code_block,
            Atspi.Role.COMMENT: self._generate_comment,
            Atspi.Role.CONTENT_DELETION: self._generate_content_deletion,
            Atspi.Role.CONTENT_INSERTION: self._generate_content_insertion,
            Atspi.Role.DEFINITION: self._generate_definition,
            Atspi.Role.DESCRIPTION_LIST: self._generate_description_list,
            Atspi.Role.DESCRIPTION_TERM: self._generate_description_term,
            Atspi.Role.DESCRIPTION_VALUE: self._generate_description_value,
            Atspi.Role.DIAL: self._generate_dial,
            Atspi.Role.DIALOG: self._generate_dialog,
            Atspi.Role.DOCUMENT_EMAIL: self._generate_document_email,
            Atspi.Role.DOCUMENT_FRAME: self._generate_document_frame,
            Atspi.Role.DOCUMENT_PRESENTATION: self._generate_document_presentation,
            Atspi.Role.DOCUMENT_SPREADSHEET: self._generate_document_spreadsheet,
            Atspi.Role.DOCUMENT_TEXT: self._generate_document_text,
            Atspi.Role.DOCUMENT_WEB: self._generate_document_web,
            Atspi.Role.EDITBAR: self._generate_editbar,
            Atspi.Role.EMBEDDED: self._generate_embedded,
            Atspi.Role.ENTRY: self._generate_entry,
            "ROLE_FEED": self._generate_feed,
            Atspi.Role.FOOTNOTE: self._generate_footnote,
            Atspi.Role.FOOTER: self._generate_footer,
            Atspi.Role.FORM: self._generate_form,
            Atspi.Role.FRAME: self._generate_frame,
            Atspi.Role.GROUPING: self._generate_grouping,
            Atspi.Role.HEADER: self._generate_header,
            Atspi.Role.HEADING: self._generate_heading,
            Atspi.Role.ICON: self._generate_icon,
            Atspi.Role.IMAGE: self._generate_image,
            Atspi.Role.INFO_BAR: self._generate_info_bar,
            Atspi.Role.INTERNAL_FRAME: self._generate_internal_frame,
            Atspi.Role.LABEL: self._generate_label,
            Atspi.Role.LANDMARK: self._generate_landmark,
            Atspi.Role.LAYERED_PANE: self._generate_layered_pane,
            Atspi.Role.LINK: self._generate_link,
            Atspi.Role.LEVEL_BAR: self._generate_level_bar,
            Atspi.Role.LIST: self._generate_list,
            Atspi.Role.LIST_BOX: self._generate_list_box,
            Atspi.Role.LIST_ITEM: self._generate_list_item,
            Atspi.Role.MATH: self._generate_math,
            Atspi.Role.MARK: self._generate_mark,
            Atspi.Role.MENU: self._generate_menu,
            Atspi.Role.MENU_ITEM: self._generate_menu_item,
            Atspi.Role.NOTIFICATION: self._generate_notification,
            Atspi.Role.PAGE: self._generate_page,
            Atspi.Role.PAGE_TAB: self._generate_page_tab,
            Atspi.Role.PANEL: self._generate_panel,
            Atspi.Role.PARAGRAPH: self._generate_paragraph,
            Atspi.Role.PASSWORD_TEXT: self._generate_password_text,
            Atspi.Role.PROGRESS_BAR: self._generate_progress_bar,
            Atspi.Role.RADIO_BUTTON: self._generate_radio_button,
            Atspi.Role.RADIO_MENU_ITEM: self._generate_radio_menu_item,
            "ROLE_REGION": self._generate_region,
            "ROLE_SPLITTER": self._generate_split_pane,
            Atspi.Role.ROOT_PANE: self._generate_root_pane,
            Atspi.Role.ROW_HEADER: self._generate_row_header,
            Atspi.Role.SCROLL_BAR: self._generate_scroll_bar,
            Atspi.Role.SCROLL_PANE: self._generate_scroll_pane,
            Atspi.Role.SECTION: self._generate_section,
            Atspi.Role.SLIDER: self._generate_slider,
            Atspi.Role.SPIN_BUTTON: self._generate_spin_button,
            Atspi.Role.SEPARATOR: self._generate_separator,
            Atspi.Role.SPLIT_PANE: self._generate_split_pane,
            Atspi.Role.STATIC: self._generate_static,
            Atspi.Role.STATUS_BAR: self._generate_status_bar,
            Atspi.Role.SUBSCRIPT: self._generate_subscript,
            Atspi.Role.SUGGESTION: self._generate_suggestion,
            Atspi.Role.SUPERSCRIPT: self._generate_superscript,
            Atspi.Role.SWITCH: self._generate_switch,
            Atspi.Role.TABLE: self._generate_table,
            Atspi.Role.TABLE_CELL: self._generate_table_cell,
            Atspi.Role.TABLE_ROW: self._generate_table_row,
            Atspi.Role.TEAROFF_MENU_ITEM: self._generate_tearoff_menu_item,
            Atspi.Role.TERMINAL: self._generate_terminal,
            Atspi.Role.TEXT: self._generate_text,
            Atspi.Role.TOGGLE_BUTTON: self._generate_toggle_button,
            Atspi.Role.TOOL_BAR: self._generate_tool_bar,
            Atspi.Role.TOOL_TIP: self._generate_tool_tip,
            Atspi.Role.TREE: self._generate_tree,
            Atspi.Role.TREE_ITEM: self._generate_tree_item,
            Atspi.Role.WINDOW: self._generate_window,
        }

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, True)
            return result

        return wrapper

    def _strings_are_redundant(self, str1: str, str2: str, threshold: float = 0.7) -> bool:
        if not (str1 and str2):
            return False

        if (str1 in str2 and len(str1.split()) > 3) or (str2 in str1 and len(str2.split()) > 3):
            tokens: list[object] = ["GENERATOR: Treating '", str2, "' as redundant to '", str1, "'"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, True)
            return True

        similarity = round(SequenceMatcher(None, str1.lower(), str2.lower()).ratio(), 2)
        tokens = [
            "GENERATOR: Similarity between '",
            str1,
            "', '",
            str2,
            "':",
            similarity,
            "(threshold:",
            threshold,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, True)
        return similarity >= threshold

    def generate_contents(
        self, contents: list[tuple[Atspi.Accessible, int, int, str]], context: _Context
    ) -> list[_Item] | tuple[list[list[_Item]], _Item | None]:
        """Returns presentation for a list of [obj, start, end, string]."""

        return []

    def generate_context(self, obj: Atspi.Accessible) -> list[_Item]:
        """Returns the presentation of the context of the object. Subclasses must override this."""

        return []

    def _get_prior_obj(self) -> Atspi.Accessible | None:
        """Returns the prior object from the context."""

        if self._context is None:
            return None
        return self._context.prior_obj

    def _is_progress_bar_update(self) -> bool:
        """Returns True if this is a progress bar update presentation."""

        return self._get_reason() == PresentationReason.PROGRESS_BAR_UPDATE

    def _get_reason(self) -> PresentationReason:
        """Returns the reason this presentation is being generated."""

        if self._context is None:
            return PresentationReason.FOCUS_CHANGE
        return self._context.reason

    def _is_where_am_i(self) -> bool:
        """Returns True if this is a where-am-i presentation (basic or detailed)."""

        return self._get_reason() in (
            PresentationReason.WHERE_AM_I_BASIC,
            PresentationReason.WHERE_AM_I_DETAILED,
        )

    def _is_minimal(self) -> bool:
        """Returns True if only the changed state/value should be presented."""

        reason = self._get_reason()
        return reason.is_state_change() or reason == PresentationReason.PROGRESS_BAR_UPDATE

    def _is_say_all(self) -> bool:
        """Returns True if this presentation is part of a say-all read."""

        return (
            self._context is not None
            and self._context.active_mode == ActivePresentationMode.SAY_ALL
        )

    def _get_offset(self) -> int | None:
        """Returns the caller-supplied caret offset from the context."""

        if self._context is None:
            return None
        return self._context.offset

    def _is_leaving(self) -> bool:
        """Returns True if this presentation is leaving an ancestor chain."""

        if self._context is None:
            return False
        return self._context.leaving

    def _get_ancestor_of(self) -> Atspi.Accessible | None:
        """Returns the object whose ancestors are being presented."""

        if self._context is None:
            return None
        return self._context.ancestor_of

    def _is_ancestor(self) -> bool:
        """Returns True if an ancestor (not the leaf object) is being presented."""

        return self._get_ancestor_of() is not None

    def _get_content_item(self, obj: Atspi.Accessible) -> ContentItem | None:
        """Returns obj's content slice, or None if obj is not the slice's subject."""

        if self._context is None or self._context.content_subject != obj:
            return None
        return self._context.content_item

    def _content_continues_in(self, obj: Atspi.Accessible) -> bool:
        """Returns True if the next piece of content is in obj or one of its descendants."""

        if self._context is None or self._context.next_content_subject is None:
            return False
        return AXUtilities.is_ancestor(self._context.next_content_subject, obj, inclusive=True)

    def _get_content_position(self, obj: Atspi.Accessible) -> ContentPosition:
        """Returns obj's position within its contents batch, or the default if not its subject."""

        if (
            self._context is None
            or self._context.content_subject != obj
            or self._context.content_position is None
        ):
            return ContentPosition()
        return self._context.content_position

    def _get_start_offset(self, obj: Atspi.Accessible, default: int | None = None) -> int | None:
        """Returns obj's content-slice start offset, or default if obj is not the subject."""

        item = self._get_content_item(obj)
        return item.start_offset if item is not None else default

    def _get_end_offset(self, obj: Atspi.Accessible, default: int | None = None) -> int | None:
        """Returns obj's content-slice end offset, or default if obj is not the subject."""

        item = self._get_content_item(obj)
        return item.end_offset if item is not None else default

    def _get_content_string(self, obj: Atspi.Accessible, default: str | None = None) -> str | None:
        """Returns obj's content-slice string, or default if obj is not the subject."""

        item = self._get_content_item(obj)
        return item.string if item is not None else default

    def _content_slice_is_partial(self, obj: Atspi.Accessible) -> bool:
        """Returns True if obj's content slice covers only part of obj's text."""

        item = self._get_content_item(obj)
        if item is None:
            return False

        return item.start_offset > 0 or item.end_offset < AXText.get_character_count(obj)

    def _get_caret_offset(self, obj: Atspi.Accessible, default: int | None = None) -> int | None:
        """Returns obj's content-slice caret offset, or default if obj is not the subject."""

        item = self._get_content_item(obj)
        return item.caret_offset if item is not None else default

    def _get_resolved_role(self, obj: Atspi.Accessible | None = None) -> Atspi.Role | str | None:
        """Returns obj's resolved role, or its own role if obj is not the role subject."""

        if self._context is None:
            return AXObject.get_role(obj) if obj is not None else None
        subject = self._context.role_subject
        if obj is not None and subject is not None and subject != obj:
            return AXObject.get_role(obj)
        role = self._context.resolved_role
        if role is None and obj is not None:
            return AXObject.get_role(obj)
        return role

    def _include_context(self) -> bool:
        """Returns whether to present obj framed in its surrounding context (ancestry + suffix)."""

        return self._context is None or self._context.include_context

    def generate(
        self,
        obj: Atspi.Accessible,
        *,
        role: Atspi.Role | str | None = None,
        include_context: bool = True,
    ) -> list[_Item]:
        """Returns the presentation of obj; role overrides the dispatch/treat-as role."""

        resolved_role = role or self._get_functional_role(obj)

        _generator = self._generators.get(
            resolved_role or AXObject.get_role(obj),
        )
        if _generator is None:
            tokens = [self._mode.name, "GENERATOR:", obj, "lacks dedicated generator"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, True)
            _generator = self._generate_default_presentation

        tokens = [self._mode.name, "GENERATOR:", _generator, "for", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, True)

        original_context = self._context
        self._context = replace(
            original_context,
            resolved_role=resolved_role,
            role_subject=obj,
            include_context=include_context,
        )
        result = _generator(obj)
        self._context = original_context

        tokens = [self._mode.name, "GENERATOR: Results:", result]
        debug.print_tokens(debug.LEVEL_INFO, tokens, True)

        if self._is_progress_bar_update() and result and result[0]:
            self._set_progress_bar_update_time_and_value(obj)

        return result

    def get_localized_role_name(
        self, obj: Atspi.Accessible, *, role: Atspi.Role | str | None = None
    ) -> str:
        """Returns a string representing the localized rolename of obj."""

        resolved = role if role is not None else self._get_resolved_role(obj)
        if not isinstance(resolved, Atspi.Role):
            resolved = None
        return AXUtilities.get_localized_role_name(obj, resolved)

    def get_state_indicator(
        self, obj: Atspi.Accessible
    ) -> list[str] | list[_TextItem] | list[_Item]:
        """Returns an array with the generated state of obj."""

        role = self._get_resolved_role(obj)
        checks: list[
            tuple[Callable[[], bool], Callable[[], list[str] | list[_TextItem] | list[_Item]]]
        ] = [
            (
                lambda: AXUtilities.is_menu_item(obj, role),
                lambda: self._generate_state_checked_if_checkable(obj),
            ),
            (
                lambda: (
                    AXUtilities.is_radio_button(obj, role)
                    or AXUtilities.is_radio_menu_item(obj, role)
                ),
                lambda: self._generate_state_selected_for_radio_button(obj),
            ),
            (
                lambda: AXUtilities.is_check_box(obj, role) or AXUtilities.is_check_menu_item(obj),
                lambda: self._generate_state_checked(obj),
            ),
            (
                lambda: AXUtilities.is_switch(obj, role),
                lambda: self._generate_state_checked_for_switch(obj),
            ),
            (
                lambda: AXUtilities.is_toggle_button(obj, role),
                lambda: self._generate_state_pressed(obj),
            ),
            (
                lambda: AXUtilities.is_table_cell(obj, role),
                lambda: self._generate_state_checked_for_cell(obj),
            ),
        ]
        for predicate, generator in checks:
            if predicate():
                return generator()
        return []

    def get_value(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        """Returns an array with the generated value."""

        role = self._get_resolved_role(obj)
        if AXUtilities.is_progress_bar(obj, role):
            return self._generate_progress_bar_value(obj)

        if AXUtilities.is_scroll_bar(obj, role) or AXUtilities.is_slider(obj, role):
            return self._generate_value_as_percentage(obj)

        return []

    def _generate_result_separator(self, obj: Atspi.Accessible) -> Sequence[_Item]:
        return []

    ################################# BASIC DETAILS #################################

    def _prefer_description_over_name(self, obj: Atspi.Accessible) -> bool:
        if not AXObject.get_description(obj):
            return False

        name = AXObject.get_name(obj)
        if len(name) == 1:
            if ord(name) in range(0xE000, 0xF8FF):
                tokens: list[str | Atspi.Accessible] = [
                    "GENERATOR: Name of",
                    obj,
                    "is in unicode private use area.",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, True)
                return True
            if AXUtilities.is_push_button(obj):
                tokens = ["GENERATOR: Preferring description over name of", obj]
                debug.print_tokens(debug.LEVEL_INFO, tokens, True)
                return True

        return False

    @log_generator_output
    def _generate_accessible_description(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if self._is_generating_descendants or AXUtilities.is_terminal(obj):
            return []

        obj_hash = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.DESCRIPTION, obj_hash, ax_cache_manager.MISSING
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        if Generator._CACHE.get_value(
            Generator._CACHE.IS_DESCRIPTION_USED_FOR_STATIC_TEXT, obj_hash, False
        ) or Generator._CACHE.get_value(
            Generator._CACHE.IS_DESCRIPTION_USED_FOR_NAME, obj_hash, False
        ):
            Generator._CACHE.set_value(Generator._CACHE.DESCRIPTION, obj_hash, [])
            return []

        description = AXObject.get_description(obj) or AXUtilities.get_displayed_description(obj)
        if not description or self._strings_are_redundant(AXObject.get_name(obj), description):
            Generator._CACHE.set_value(Generator._CACHE.DESCRIPTION, obj_hash, [])
            return []

        # TODO - JD: The table-cell check is a workaround for
        # https://bugreports.qt.io/browse/QTBUG-128558 in which Qt gives us a different
        # object each time we ask for the cell, causing obj != focus even though they are
        # functionally the same object.
        focus: Atspi.Accessible | None = self._context.focus
        if (
            focus
            and obj != focus
            and not (AXUtilities.is_table_cell(obj) and AXUtilities.is_table_cell(focus))
            and (
                description == AXObject.get_name(focus)
                or description == AXObject.get_description(focus)
            )
        ):
            Generator._CACHE.set_value(Generator._CACHE.DESCRIPTION, obj_hash, [])
            return []

        Generator._CACHE.set_value(Generator._CACHE.DESCRIPTION, obj_hash, [description])
        return [description]

    @log_generator_output
    def _generate_accessible_image_description(
        self, obj: Atspi.Accessible
    ) -> list[str | _TextItem]:
        obj_hash = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.IMAGE_DESCRIPTION, obj_hash, ax_cache_manager.MISSING
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        description = AXObject.get_image_description(obj)
        if not description:
            Generator._CACHE.set_value(Generator._CACHE.IMAGE_DESCRIPTION, obj_hash, [])
            return []

        Generator._CACHE.set_value(Generator._CACHE.IMAGE_DESCRIPTION, obj_hash, [description])
        return [description]

    @log_generator_output
    def _generate_accessible_label(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        result: list[str | _TextItem] = []
        label = AXUtilities.get_displayed_label(obj)
        if label:
            result.append(label)
        return result

    @log_generator_output
    def _generate_accessible_label_and_name(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        presented_names = self._context.presented_names
        if presented_names is not None and obj in presented_names:
            return []

        focus: Atspi.Accessible | None = self._context.focus

        # TODO - JD: The role check is a quick workaround for issue #535 in which we stopped
        # presenting Qt table cells because Qt keeps giving us a different object each and
        # every time we ask for the cell. https://bugreports.qt.io/browse/QTBUG-128558
        # It was fixed in Qt in 2024, but users are still using apps without the fix, like
        # TeamTalk.
        if (
            focus
            and obj not in (focus, self._context.content_subject)
            and not AXUtilities.is_dialog_or_window(obj)
            and AXObject.get_role(obj) != AXObject.get_role(focus)
            and (self._is_ancestor() or not AXUtilities.is_ancestor(focus, obj))
        ):
            obj_name = AXObject.get_name(obj) or AXObject.get_description(obj)
            if obj_name and (
                obj_name == AXObject.get_name(focus) or obj_name == AXObject.get_description(focus)
            ):
                return []

        result = []
        label = self._generate_accessible_label(obj)
        name = self._generate_accessible_name(obj)
        if presented_names is not None and (label or name):
            presented_names.add(obj)

        # If we don't have a label, always use the name.
        if not label:
            return name

        result.extend(label)
        if not name:
            return result

        if (
            isinstance(name[0], str)
            and isinstance(label[0], str)
            and self._strings_are_redundant(name[0], label[0])
        ):
            return label if len(name[0]) < len(label[0]) else name

        result.extend(name)
        if result:
            return result

        parent = AXObject.get_parent(obj)
        if AXUtilities.is_autocomplete(parent):
            result = self._generate_accessible_label_and_name(parent)

        return result

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        obj_hash = ax_cache_manager.get_object_key(obj)
        Generator._CACHE.set_value(
            Generator._CACHE.IS_DESCRIPTION_USED_FOR_NAME,
            obj_hash,
            False,
        )
        name = AXObject.get_name(obj)
        if name:
            return [name]

        description = AXObject.get_description(obj)
        if description:
            Generator._CACHE.set_value(
                Generator._CACHE.IS_DESCRIPTION_USED_FOR_NAME,
                obj_hash,
                True,
            )
            # GtkScale can expose the previous numeric value as its description.
            if re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?", description) and AXObject.supports_value(obj):
                return []
            return [description]

        link = None
        parent = AXObject.get_parent(obj)
        if AXUtilities.is_link(obj, self._get_resolved_role()):
            link = obj
        elif AXUtilities.is_link(parent) and not self._is_ancestor():
            link = parent
        if link:
            basename = AXUtilities.get_link_basename(link, remove_extension=True)
            if basename:
                return [basename]

        # To make the unlabeled icons in gnome-panel more accessible.
        if AXUtilities.is_icon(obj) and AXUtilities.is_panel(parent):
            return self._generate_accessible_name(parent)

        return []

    @log_generator_output
    def _generate_accessible_placeholder_text(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        attrs = AXObject.get_attributes_dict(obj)
        placeholder = attrs.get("placeholder-text")
        if placeholder and placeholder != AXObject.get_name(obj):
            return [placeholder]

        placeholder = attrs.get("placeholder")
        if placeholder and placeholder != AXObject.get_name(obj):
            return [placeholder]

        return []

    @log_generator_output
    def _generate_accessible_role(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        return []

    @log_generator_output
    def _generate_accessible_static_text(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        obj_hash = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.STATIC_TEXT, obj_hash, ax_cache_manager.MISSING
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        result = self._generate_accessible_description(obj)
        Generator._CACHE.set_value(
            Generator._CACHE.IS_DESCRIPTION_USED_FOR_STATIC_TEXT,
            obj_hash,
            bool(result),
        )
        if result:
            Generator._CACHE.set_value(Generator._CACHE.STATIC_TEXT, obj_hash, result)
            return result

        if not self._is_ancestor():
            result = self._generate_text_expanding_embedded_objects(obj)
            if result:
                Generator._CACHE.set_value(Generator._CACHE.STATIC_TEXT, obj_hash, result)
                return result

        result = []
        labels = self._script.utilities.unrelated_labels(obj)
        for label in labels:
            result.extend(self._generate_accessible_name(label))

        Generator._CACHE.set_value(Generator._CACHE.STATIC_TEXT, obj_hash, result)
        return result

    @log_generator_output
    def _get_functional_role(self, obj: Atspi.Accessible) -> Atspi.Role | str:
        role = AXObject.get_role(obj)
        if role in (Atspi.Role.LANDMARK, Atspi.Role.SECTION) and AXUtilities.is_dpub(obj):
            return role

        role_checks: list[tuple[Callable[[], bool], Atspi.Role | str]] = [
            # Firefox exposes doc-example as a panel.
            (
                lambda: role == Atspi.Role.PANEL and AXUtilities.is_dpub_example(obj),
                Atspi.Role.SECTION,
            ),
            (lambda: AXUtilities.is_anchor(obj), Atspi.Role.STATIC),
            (lambda: AXUtilities.is_block_quote(obj, role), Atspi.Role.BLOCK_QUOTE),
            (lambda: AXUtilities.is_comment(obj, role), Atspi.Role.COMMENT),
            (lambda: AXUtilities.is_description_list(obj, role), Atspi.Role.DESCRIPTION_LIST),
            (lambda: AXUtilities.is_description_term(obj, role), Atspi.Role.DESCRIPTION_TERM),
            (lambda: AXUtilities.is_description_value(obj, role), Atspi.Role.DESCRIPTION_VALUE),
            (
                lambda: (
                    AXUtilities.is_code_block(obj)
                    and not AXUtilities.is_plain_text(
                        AXUtilities.find_ancestor_inclusive(obj, AXUtilities.is_document)
                    )
                ),
                "ROLE_CODE_BLOCK",
            ),
            (lambda: AXUtilities.is_feed_article(obj, role), "ROLE_ARTICLE_IN_FEED"),
            (lambda: AXUtilities.is_feed(obj, role), "ROLE_FEED"),
            (lambda: AXUtilities.is_switch(obj, role), Atspi.Role.SWITCH),
            (
                lambda: (
                    AXUtilities.is_separator(obj, role)
                    and AXUtilities.is_focusable(obj)
                    and AXObject.supports_value(obj)
                ),
                "ROLE_SPLITTER",
            ),
        ]
        for predicate, result in role_checks:
            if predicate():
                return result

        if AXUtilities.is_landmark(obj, role):
            return "ROLE_REGION" if AXUtilities.is_landmark_region(obj) else Atspi.Role.LANDMARK

        if self._script.utilities.is_document(obj) and AXObject.supports_image(obj):
            return Atspi.Role.IMAGE

        if AXUtilities.is_menu_item(obj, role) and AXUtilities.has_action(obj, "show-menu"):
            return Atspi.Role.MENU

        return role

    @log_generator_output
    def _generate_keyboard_mnemonic(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if mnemonic := AXUtilities.get_mnemonic(obj):
            return [mnemonic]
        return []

    @log_generator_output
    def _get_presentable_descendants(self, obj: Atspi.Accessible) -> list[Atspi.Accessible]:
        """Returns a list of presentable descendants of obj."""

        obj_hash = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.DESCENDANTS, obj_hash, ax_cache_manager.MISSING
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        descendants = AXUtilities.get_on_screen_objects(obj)
        if not descendants:
            Generator._CACHE.set_value(Generator._CACHE.DESCENDANTS, obj_hash, [])
            return []

        labelled_by = AXUtilities.get_is_labelled_by(obj)
        obj_name = AXObject.get_name(obj) or AXUtilities.get_displayed_label(obj)

        skip_roles: tuple[Callable[[Atspi.Accessible], bool], ...] = (
            AXUtilities.is_section,
            AXUtilities.is_paragraph,
            AXUtilities.is_table_related,
            AXUtilities.is_static,
            AXUtilities.is_link,
            AXUtilities.is_image,
            AXUtilities.is_separator,
        )
        presentable_descendants = []
        for child in descendants:
            if child == obj or child in labelled_by:
                continue
            if any(check(child) for check in skip_roles):
                continue

            child_name = AXObject.get_name(child)
            if self._strings_are_redundant(obj_name, child_name):
                continue

            if AXUtilities.is_label(child):
                if not AXUtilities.has_presentable_text(child) or AXUtilities.get_is_label_for(
                    child
                ):
                    continue

            presentable_descendants.append(child)

        Generator._CACHE.set_value(Generator._CACHE.DESCENDANTS, obj_hash, presentable_descendants)
        return presentable_descendants

    @log_generator_output
    def _generate_descendants(self, obj: Atspi.Accessible) -> list[_Item]:
        descendants = self._get_presentable_descendants(obj)
        if not descendants:
            return []

        result: list[_Item] = []
        used_description_as_static_text = False
        obj_desc = AXObject.get_description(obj) or AXUtilities.get_displayed_description(obj)

        prior_generating_descendants = self._is_generating_descendants
        self._is_generating_descendants = True
        for child in descendants:
            if AXUtilities.is_label(child):
                if self._strings_are_redundant(obj_desc, AXObject.get_name(child)):
                    used_description_as_static_text = True

            child_result = self.generate(child, include_context=False)

            if child_result:
                if result:
                    result.extend(self._generate_result_separator(child))
                result.extend(child_result)
        self._is_generating_descendants = prior_generating_descendants

        Generator._CACHE.set_value(
            Generator._CACHE.IS_DESCRIPTION_USED_FOR_STATIC_TEXT,
            ax_cache_manager.get_object_key(obj),
            used_description_as_static_text,
        )
        return result

    @log_generator_output
    def _generate_focused_item(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        role = self._get_resolved_role()
        if not (AXUtilities.is_list(obj, role) or AXUtilities.is_list_box(obj, role)):
            return []

        if AXObject.supports_selection(obj):
            items = AXUtilities.selected_children(obj)
        else:
            items = [AXUtilities.get_focused_object(obj)]
        if not (items and items[0]):
            return []

        result = []
        for item in map(self._generate_accessible_name, items):
            result.extend(item)

        return result

    @log_generator_output
    def _generate_radio_button_group(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if not AXUtilities.is_radio_button(obj):
            return []

        radio_group_label = None
        labels = AXUtilities.get_is_labelled_by(obj, False)
        if labels:
            radio_group_label = labels[0]
        if radio_group_label:
            name = AXObject.get_name(radio_group_label)
            if name and name != AXObject.get_name(obj):
                return [name]

        parent = AXObject.get_parent_checked(obj)
        while parent:
            if AXUtilities.is_list(parent):
                break
            if AXUtilities.is_panel(parent) or AXUtilities.is_filler(parent):
                label = self._generate_accessible_label_and_name(parent)
                if label:
                    return label
            parent = AXObject.get_parent_checked(parent)
        return []

    def _get_values_for_term(self, obj: Atspi.Accessible) -> list[Atspi.Accessible]:
        if not AXUtilities.is_description_term(obj):
            return []

        values = []
        obj = AXObject.get_next_sibling(obj)
        while obj and AXUtilities.is_description_value(obj):
            values.append(obj)
            obj = AXObject.get_next_sibling(obj)

        return values

    @log_generator_output
    def _generate_term_value_count(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        count = len(self._get_values_for_term(obj))
        if count in (-1, 1):
            return []

        return [f"({messages.value_count_for_term(count)})"]

    ##################################### STATE #####################################

    @log_generator_output
    def _generate_state_current(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        result = AXUtilities.get_current_item_status_string(obj)
        if not result:
            return []
        return [f"({result})"]

    @log_generator_output
    def _generate_state_checked(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.CHECK_BOX_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.CHECK_BOX_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.CHECK_BOX_INDICATORS_SOUND
        else:
            return []

        state_set = AXObject.get_state_set(obj)
        if AXUtilities.is_checked(obj, state_set):
            return [indicators[1]]
        if AXUtilities.is_indeterminate(obj, state_set):
            return [indicators[2]]
        return [indicators[0]]

    @log_generator_output
    def _generate_state_checked_for_cell(self, obj: Atspi.Accessible) -> list[_Item]:
        result = []
        checkable = AXUtilities.is_checkable(obj)
        if checkable or AXUtilities.is_gtk3_toggle_cell(obj):
            result.extend(self.generate(obj, role=Atspi.Role.CHECK_BOX, include_context=False))

        return result

    @log_generator_output
    def _generate_state_checked_for_switch(
        self, obj: Atspi.Accessible
    ) -> list[str] | list[_TextItem]:
        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.SWITCH_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.SWITCH_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.SWITCH_INDICATORS_SOUND
        else:
            return []

        state_set = AXObject.get_state_set(obj)
        if AXUtilities.is_checked(obj, state_set) or AXUtilities.is_pressed(obj, state_set):
            return [indicators[1]]
        return [indicators[0]]

    @log_generator_output
    def _generate_state_checked_if_checkable(
        self, obj: Atspi.Accessible
    ) -> list[str] | list[_TextItem]:
        if AXUtilities.is_checkable(obj) or AXUtilities.is_check_menu_item(obj):
            return self._generate_state_checked(obj)

        if AXUtilities.is_checked(obj):
            return self._generate_state_checked(obj)

        return []

    @log_generator_output
    def _generate_state_expanded(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.EXPANSION_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.EXPANSION_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.EXPANSION_INDICATORS_SOUND
        else:
            return []

        state_set = AXObject.get_state_set(obj)
        if AXUtilities.is_collapsed(obj, state_set):
            return [indicators[0]]
        if AXUtilities.is_expanded(obj, state_set):
            return [indicators[1]]
        if AXUtilities.is_expandable(obj, state_set):
            return [indicators[0]]
        return []

    @log_generator_output
    def _generate_state_has_popup(self, obj: Atspi.Accessible) -> Sequence[_Item]:
        return []

    @log_generator_output
    def _generate_state_invalid(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if not AXUtilities.is_invalid_entry(obj):
            return []

        attrs, _start, _end = AXText.get_text_attributes_at_offset(obj)
        error = attrs.get("invalid")
        if error == "false":
            return []

        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.INVALID_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.INVALID_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.INVALID_INDICATORS_SOUND
        else:
            return []

        result = []
        if error == "spelling":
            indicator = indicators[1]
        elif error == "grammar":
            indicator = indicators[2]
        else:
            indicator = indicators[0]

        targets = AXUtilities.get_error_message(obj) or ""
        error_message = "\n".join(map(AXUtilities.expand_eocs, targets or []))
        if error_message:
            result.append(f"{indicator}: {error_message}")
        else:
            result.append(indicator)

        return result

    @log_generator_output
    def _generate_state_multiselectable(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if not (AXUtilities.is_multiselectable(obj) and AXObject.get_child_count(obj)):
            return []

        # TODO - JD: There is no braille property and the braille generation
        # doesn't generate this state. Shouldn't it be presented in braille?

        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.STATE_MULTISELECT_SPEECH]
        if self._mode is GeneratorMode.SOUND:
            return [object_properties.STATE_MULTISELECT_SOUND]
        return []

    @log_generator_output
    def _generate_state_pressed(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.TOGGLE_BUTTON_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.TOGGLE_BUTTON_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.TOGGLE_BUTTON_INDICATORS_SOUND
        else:
            return []

        state_set = AXObject.get_state_set(obj)
        if AXUtilities.is_checked(obj, state_set) or AXUtilities.is_pressed(obj, state_set):
            return [indicators[1]]
        return [indicators[0]]

    @log_generator_output
    def _generate_state_read_only(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if not AXUtilities.is_read_only(obj):
            return []

        if self._mode is GeneratorMode.BRAILLE:
            return [object_properties.STATE_READ_ONLY_BRAILLE]
        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.STATE_READ_ONLY_SPEECH]
        if self._mode is GeneratorMode.SOUND:
            return [object_properties.STATE_READ_ONLY_SOUND]

        return []

    @log_generator_output
    def _generate_state_required(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        is_required = AXUtilities.is_required(obj)
        if not is_required and AXUtilities.is_radio_button(obj):
            is_required = AXUtilities.is_required(AXObject.get_parent(obj))
        if not is_required:
            return []

        if self._mode is GeneratorMode.BRAILLE:
            return [object_properties.STATE_REQUIRED_BRAILLE]
        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.STATE_REQUIRED_SPEECH]
        if self._mode is GeneratorMode.SOUND:
            return [object_properties.STATE_REQUIRED_SOUND]

        return []

    @log_generator_output
    def _generate_state_selected_for_radio_button(
        self, obj: Atspi.Accessible
    ) -> list[str] | list[_TextItem]:
        if self._mode is GeneratorMode.BRAILLE:
            indicators = object_properties.RADIO_BUTTON_INDICATORS_BRAILLE
        elif self._mode is GeneratorMode.SPEECH:
            indicators = object_properties.RADIO_BUTTON_INDICATORS_SPEECH
        elif self._mode is GeneratorMode.SOUND:
            indicators = object_properties.RADIO_BUTTON_INDICATORS_SOUND
        else:
            return []

        if AXUtilities.is_checked(obj):
            return [indicators[1]]
        return [indicators[0]]

    @log_generator_output
    def _generate_state_sensitive(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        if AXUtilities.is_sensitive(obj):
            return []

        if AXUtilities.is_editable(obj):
            return []

        if self._mode is GeneratorMode.BRAILLE:
            return [object_properties.STATE_INSENSITIVE_BRAILLE]
        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.STATE_INSENSITIVE_SPEECH]
        if self._mode is GeneratorMode.SOUND:
            return [object_properties.STATE_INSENSITIVE_SOUND]

        return []

    @log_generator_output
    def _generate_state_unselected(self, obj: Atspi.Accessible) -> Sequence[_Item]:
        return []

    @log_generator_output
    def _generate_state_visited(self, obj: Atspi.Accessible) -> Sequence[_Item]:
        # Note that in the case of speech, this state is added to the role name.
        return []

    ##################################### TEXT ######################################

    @log_generator_output
    def _generate_text_substring(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        start = self._get_start_offset(obj)
        end = self._get_end_offset(obj)
        key = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.TEXT_SUBSTRING, key, ax_cache_manager.MISSING, subkey=(start, end)
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        if start is None or end is None:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT_SUBSTRING, key, [], subkey=(start, end)
                )
            return []

        substring = self._get_content_string(obj)
        if substring is None:
            substring = AXText.get_substring(obj, start, end)
        if "\ufffc" not in substring:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT_SUBSTRING, key, [substring], subkey=(start, end)
                )
            return [substring]

        if not AXUtilities.is_editable(obj):
            Generator._CACHE.set_value(
                Generator._CACHE.TEXT_SUBSTRING, key, [], subkey=(start, end)
            )
        return []

    @log_generator_output
    def _generate_text_line(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        start = self._get_start_offset(obj)
        end = self._get_end_offset(obj)
        key = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.TEXT_LINE, key, ax_cache_manager.MISSING, subkey=(start, end)
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        result = Generator._generate_text_substring(self, obj)
        if result and result[0]:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT_LINE, key, result, subkey=(start, end)
                )
            return result

        text = AXText.get_line_at_offset(obj)[0]
        if text and "\ufffc" not in text:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT_LINE, key, [text], subkey=(start, end)
                )
            return [text]

        if not AXUtilities.is_editable(obj):
            Generator._CACHE.set_value(Generator._CACHE.TEXT_LINE, key, [], subkey=(start, end))
        return []

    @log_generator_output
    def _generate_text_content(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        cached = Generator._CACHE.get_value(
            Generator._CACHE.TEXT, ax_cache_manager.get_object_key(obj), ax_cache_manager.MISSING
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        result = Generator._generate_text_substring(self, obj)
        if result and result[0]:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT, ax_cache_manager.get_object_key(obj), result
                )
            return result

        text = AXText.get_all_text(obj)
        if not text and AXUtilities.is_table_cell_or_header(obj) and AXUtilities.is_editable(obj):
            text = " ".join(AXText.get_all_text(child) for child in AXObject.iter_children(obj))

        if text and "\ufffc" not in text:
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT, ax_cache_manager.get_object_key(obj), [text]
                )
            return [text]

        if not AXUtilities.is_editable(obj):
            Generator._CACHE.set_value(
                Generator._CACHE.TEXT, ax_cache_manager.get_object_key(obj), []
            )
        return []

    @log_generator_output
    def _generate_text_expanding_embedded_objects(
        self, obj: Atspi.Accessible
    ) -> list[str | _TextItem]:
        start = self._get_start_offset(obj)
        end = self._get_end_offset(obj)
        key = ax_cache_manager.get_object_key(obj)
        cached = Generator._CACHE.get_value(
            Generator._CACHE.TEXT_EXPANDING_EOCS, key, ax_cache_manager.MISSING, subkey=(start, end)
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        item = self._get_content_item(obj)
        text = AXUtilities.expand_eocs(
            obj,
            item.start_offset if item is not None else 0,
            item.end_offset if item is not None else -1,
        )
        if (
            text.strip()
            and "\ufffc" not in text
            and not self._strings_are_redundant(AXObject.get_name(obj), text)
        ):
            if not AXUtilities.is_editable(obj):
                Generator._CACHE.set_value(
                    Generator._CACHE.TEXT_EXPANDING_EOCS, key, [text], subkey=(start, end)
                )
            return [text]

        if not AXUtilities.is_editable(obj):
            Generator._CACHE.set_value(
                Generator._CACHE.TEXT_EXPANDING_EOCS, key, [], subkey=(start, end)
            )
        return []

    ################################## POSITION #####################################

    @log_generator_output
    def _get_nesting_level(self, obj: Atspi.Accessible) -> int:
        level = Generator._CACHE.get_value(
            Generator._CACHE.NESTING_LEVEL, ax_cache_manager.get_object_key(obj)
        )
        if level is None:
            level = AXUtilities.get_nesting_level(obj)
            Generator._CACHE.set_value(
                Generator._CACHE.NESTING_LEVEL, ax_cache_manager.get_object_key(obj), level
            )
        return level

    @log_generator_output
    def _generate_nesting_level(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if self._get_start_offset(obj) is not None and self._get_end_offset(obj) is not None:
            return []

        level = self._get_nesting_level(obj)
        if not level:
            return []

        if self._mode is GeneratorMode.BRAILLE:
            return [object_properties.NESTING_LEVEL_BRAILLE % (level)]
        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.NESTING_LEVEL_SPEECH % (level)]
        return []

    @log_generator_output
    def _generate_position_in_list(self, obj: Atspi.Accessible) -> Sequence[_Item]:
        return []

    @log_generator_output
    def _generate_tree_item_level(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        level = Generator._CACHE.get_value(
            Generator._CACHE.TREE_ITEM_LEVEL, ax_cache_manager.get_object_key(obj)
        )
        if level is None:
            level = self._script.utilities.node_level(obj)
            Generator._CACHE.set_value(
                Generator._CACHE.TREE_ITEM_LEVEL, ax_cache_manager.get_object_key(obj), level
            )

        if level < 0:
            return []

        # Speech announces the level only when it changes; braille always includes it.
        prior_object = self._get_prior_obj()
        new_only = self._mode is GeneratorMode.SPEECH
        if new_only and prior_object:
            old_level = Generator._CACHE.get_value(
                Generator._CACHE.TREE_ITEM_LEVEL, ax_cache_manager.get_object_key(prior_object)
            )
            if old_level is None:
                old_level = self._script.utilities.node_level(prior_object)
                Generator._CACHE.set_value(
                    Generator._CACHE.TREE_ITEM_LEVEL,
                    ax_cache_manager.get_object_key(prior_object),
                    old_level,
                )
            if old_level == level:
                return []

        if self._mode is GeneratorMode.BRAILLE:
            return [object_properties.NODE_LEVEL_BRAILLE % (level + 1)]
        if self._mode is GeneratorMode.SPEECH:
            return [object_properties.NODE_LEVEL_SPEECH % (level + 1)]
        return []

    ################################ PROGRESS BARS ##################################

    @log_generator_output
    def _generate_progress_bar_index(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        return []

    @log_generator_output
    def _generate_progress_bar_value(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        return []

    def _clean_up_cached_progress_bars(self) -> None:
        self._active_progress_bars = {
            obj: value
            for obj, value in self._active_progress_bars.items()
            if AXObject.is_valid(obj)
        }

    def _get_most_recent_progress_bar_update(
        self,
    ) -> tuple[Atspi.Accessible | None, float, int | None]:
        self._clean_up_cached_progress_bars()
        if not self._active_progress_bars.values():
            return None, 0.0, None

        sorted_values = sorted(self._active_progress_bars.values(), key=lambda x: x[0])
        prev_time, prev_value = sorted_values[-1]
        return list(self._active_progress_bars.keys())[-1], prev_time, prev_value

    def _get_progress_bar_number_and_count(self, obj: Atspi.Accessible) -> tuple[int, int]:
        self._clean_up_cached_progress_bars()
        if obj not in self._active_progress_bars:
            self._active_progress_bars[obj] = 0.0, None

        this_value = self._get_progress_bar_update_time_and_value(obj)
        index = list(self._active_progress_bars.values()).index(this_value)
        return index + 1, len(self._active_progress_bars)

    def _get_progress_bar_update_time_and_value(
        self, obj: Atspi.Accessible
    ) -> tuple[float, int | None]:
        if obj not in self._active_progress_bars:
            self._active_progress_bars[obj] = 0.0, None

        return self._active_progress_bars[obj]

    def _set_progress_bar_update_time_and_value(
        self, obj: Atspi.Accessible, last_time: float | None = None, last_value: int | None = None
    ) -> None:
        last_time = last_time or time.time()
        last_value = last_value or AXValue.get_value_as_percent(obj)
        self._active_progress_bars[obj] = last_time, last_value

    ##################################### TABLE #####################################

    def _get_is_nameless_toggle(self, obj: Atspi.Accessible) -> bool:
        cached = Generator._CACHE.get_value(
            Generator._CACHE.IS_NAMELESS_TOGGLE,
            ax_cache_manager.get_object_key(obj),
            ax_cache_manager.MISSING,
        )
        if cached is not ax_cache_manager.MISSING:
            return cached

        if not AXUtilities.is_gtk3_toggle_cell(obj):
            Generator._CACHE.set_value(
                Generator._CACHE.IS_NAMELESS_TOGGLE, ax_cache_manager.get_object_key(obj), False
            )
            return False

        descendant = AXUtilities.active_descendant(obj)
        if AXObject.get_name(descendant) or AXText.get_all_text(descendant):
            Generator._CACHE.set_value(
                Generator._CACHE.IS_NAMELESS_TOGGLE, ax_cache_manager.get_object_key(obj), False
            )
            return False

        Generator._CACHE.set_value(
            Generator._CACHE.IS_NAMELESS_TOGGLE, ax_cache_manager.get_object_key(obj), True
        )
        return True

    def _cells_to_present(self, obj: Atspi.Accessible) -> tuple[bool, list[Atspi.Accessible]]:
        """Returns whether obj's whole row is read, plus the cells to present for obj."""

        reading_row = (
            self._reading_row
            or self._get_reason() == PresentationReason.WHERE_AM_I_DETAILED
            or self._script.utilities.should_read_full_row(obj, self._get_prior_obj())
        )
        if not reading_row:
            return False, [obj]

        cells = AXUtilities.get_showing_cells_in_same_row(
            obj,
            clip_to_window=AXUtilities.is_spreadsheet_cell(obj),
        )
        return True, cells

    @log_generator_output
    def _combine_cell_results(
        self, obj: Atspi.Accessible, make_region: Callable[[str], _Item] | None = None
    ) -> list[_Item]:
        """Stitches the per-cell results for obj into one presentation."""

        reading_row, cells = self._cells_to_present(obj)

        # A named, non-layout row is presented as the row itself, not as its cells.
        if reading_row:
            row = AXUtilities.find_ancestor(obj, AXUtilities.is_table_row)
            if row and AXObject.get_name(row) and not AXUtilities.is_layout_only(row):
                return self.generate(row)

        # The first cell carries its context (notably the table's ancestry, e.g. its
        # size); the rest of a row do not, unless this is a detailed where-am-i.
        detailed = self._get_reason() == PresentationReason.WHERE_AM_I_DETAILED

        result: list[_Item] = []
        original_context = self._context
        names = original_context.presented_names
        prior = original_context.prior_obj
        prior_reading_row = self._reading_row
        self._reading_row = reading_row
        for index, cell in enumerate(cells):
            with_context = index == 0 or detailed
            self._context = replace(
                original_context,
                prior_obj=prior,
                include_context=with_context,
                presented_names=names if names is not None else set(),
            )
            cell_result = self._generate_table_cell_contents(cell)
            if cell_result and result and make_region is not None:
                result.append(make_region(object_properties.TABLE_CELL_DELIMITER_BRAILLE))
            result.extend(cell_result)
            prior = cell
        self._reading_row = prior_reading_row
        self._context = original_context

        if reading_row and not row:
            result.extend(self._generate_position_in_list(obj))
        if reading_row:
            result.extend(self._generate_state_unselected(obj))
        return result

    # TODO - JD: This needs to also be looked into.
    @log_generator_output
    def _generate_real_active_descendant_displayed_text(
        self,
        obj: Atspi.Accessible,
    ) -> list[str | _TextItem]:
        rad = AXUtilities.active_descendant(obj)

        if not (AXUtilities.is_table_cell(rad) and AXObject.get_child_count(rad)):
            return self._generate_text_content(rad)

        content = {AXObject.get_name(x) for x in AXObject.iter_children(rad)}
        rv = " ".join(filter(lambda x: x, content))
        if not rv:
            return self._generate_text_content(rad)
        return [rv]

    def _get_table_header_text(self, headers: list[Atspi.Accessible]) -> str:
        """Returns the name or text of each header in order."""

        tokens: list[str] = []
        for header in headers:
            name = self._generate_accessible_name(header)
            if name and isinstance(name[0], str) and name[0].strip():
                tokens.append(name[0])
                continue

            content = self._generate_text_content(header)
            text = " ".join(part for part in content if isinstance(part, str))
            if text.strip():
                tokens.append(text)

        return ". ".join(tokens)

    @log_generator_output
    def _generate_table_cell_column_header(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if self._reading_row and not self._get_is_nameless_toggle(obj):
            return []

        result: list[str | _TextItem] = []
        # Speech announces only changed headers (except nameless toggles); braille shows all.
        new_only = (
            self._mode is GeneratorMode.SPEECH
            and not self._get_is_nameless_toggle(obj)
            and not self._is_where_am_i()
        )
        if new_only:
            headers = AXUtilities.get_new_column_headers(obj, self._get_prior_obj())
        else:
            headers = AXUtilities.get_column_headers(obj)

        text = self._get_table_header_text(headers)
        if not text:
            return result

        if not self._get_is_nameless_toggle(obj):
            role_string = self.get_localized_role_name(obj, role=Atspi.Role.COLUMN_HEADER)
            if self._mode is GeneratorMode.SPEECH:
                if self._context.verbose and not self._is_where_am_i():
                    text = f"{text} {role_string}"
            elif self._mode is GeneratorMode.BRAILLE and self._context.verbose:
                text = f"{text} {role_string}"

        result.append(text)
        return result

    @log_generator_output
    def _generate_table_cell_row_header(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        if self._reading_row:
            return []

        result: list[str | _TextItem] = []
        # Speech announces the row header only when it changes; braille always includes it.
        new_only = self._mode is GeneratorMode.SPEECH and not self._is_where_am_i()
        if new_only:
            headers = AXUtilities.get_new_row_headers(obj, self._get_prior_obj())
        else:
            headers = AXUtilities.get_row_headers(obj)

        text = self._get_table_header_text(headers)
        if not text:
            return result

        role_string = self.get_localized_role_name(obj, role=Atspi.Role.ROW_HEADER)
        if self._mode is GeneratorMode.SPEECH:
            if self._context.verbose and not self._is_where_am_i():
                text = f"{text} {role_string}"
        elif self._mode is GeneratorMode.BRAILLE and self._context.verbose:
            text = f"{text} {role_string}"

        result.append(text)
        return result

    @log_generator_output
    def _generate_table_sort_order(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        description = AXUtilities.get_presentable_sort_order_from_header(obj)
        if not description:
            return []

        return [description]

    ##################################### VALUE #####################################

    def _get_combo_box_value(self, obj: Atspi.Accessible) -> str:
        attrs = AXObject.get_attributes_dict(obj, False)
        if "valuetext" in attrs:
            return attrs["valuetext"]

        if not AXObject.get_child_count(obj):
            return AXText.get_all_text(obj)

        children = list(AXObject.iter_children(obj, AXUtilities.is_text_input))
        if len(children) == 1:
            return AXText.get_all_text(children[0])

        selected = AXUtilities.selected_children(obj)
        selected = selected or AXUtilities.selected_children(AXObject.get_child(obj, 0))
        if len(selected) == 1:
            return AXObject.get_name(selected[0]) or AXText.get_all_text(selected[0])

        # Qt5 exposes the selected item's text as the name, but lacks Selection support.
        return AXText.get_all_text(obj) or AXObject.get_name(obj)

    @log_generator_output
    def _generate_value(self, obj: Atspi.Accessible) -> list[str | _TextItem]:
        role = self._get_resolved_role()
        if AXUtilities.is_combo_box(obj, role):
            if value := self._get_combo_box_value(obj):
                return [value]
            return []

        if AXUtilities.is_separator(obj, role) and not AXUtilities.is_focused(obj):
            return []

        result = AXValue.get_current_value_text(obj)
        if result:
            return [result]
        return []

    @log_generator_output
    def _generate_value_as_percentage(self, obj: Atspi.Accessible) -> list[str] | list[_TextItem]:
        percent = AXValue.get_value_as_percent(obj)
        if percent is not None:
            return [f"{percent}%"]

        return []

    ################################### PER-ROLE ###################################

    def _generate_default_presentation(self, obj: Atspi.Accessible) -> list[_Item]:
        """Provides a default/role-agnostic presentation of obj."""

        return []

    def _generate_accelerator_label(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the accelerator-label role."""

        return []

    def _generate_alert(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the alert role."""

        return []

    def _generate_animation(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the animation role."""

        return []

    def _generate_application(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the application role."""

        return []

    def _generate_arrow(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the arrow role."""

        return []

    def _generate_article(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the article role."""

        return []

    def _generate_article_in_feed(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the article role when the article is in a feed."""

        return []

    def _generate_audio(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the audio role."""

        return []

    def _generate_autocomplete(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the autocomplete role."""

        return []

    def _generate_block_quote(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the block-quote role."""

        return []

    def _generate_calendar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the calendar role."""

        return []

    def _generate_canvas(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the canvas role."""

        return []

    def _generate_caption(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the caption role."""

        return []

    def _generate_chart(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the chart role."""

        return []

    def _generate_check_box(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the check-box role."""

        return []

    def _generate_check_menu_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the check-menu-item role."""

        return []

    def _generate_color_chooser(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the color-chooser role."""

        return []

    def _generate_column_header(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the column-header role."""

        return []

    def _generate_combo_box(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the combo-box role."""

        return []

    def _generate_code_block(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the code block role."""

        return []

    def _generate_comment(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the comment role."""

        return []

    def _generate_content_deletion(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the content-deletion role."""

        return []

    def _generate_content_insertion(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the content-insertion role."""

        return []

    def _generate_date_editor(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the date-editor role."""

        return []

    def _generate_definition(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the definition role."""

        return []

    def _generate_description_list(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the description-list role."""

        return []

    def _generate_description_term(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the description-term role."""

        return []

    def _generate_description_value(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the description-value role."""

        return []

    def _generate_desktop_frame(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the desktop-frame role."""

        return []

    def _generate_desktop_icon(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the desktop-icon role."""

        return []

    def _generate_dial(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the dial role."""

        return []

    def _generate_dialog(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the dialog role."""

        return []

    def _generate_directory_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the directory_pane role."""

        return []

    def _generate_document(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for document-related roles."""

        return []

    def _generate_document_email(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-email role."""

        return []

    def _generate_document_frame(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-frame role."""

        return []

    def _generate_document_presentation(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-presentation role."""

        return []

    def _generate_document_spreadsheet(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-spreadsheet role."""

        return []

    def _generate_document_text(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-text role."""

        return []

    def _generate_document_web(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the document-web role."""

        return []

    def _generate_drawing_area(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the drawing-area role."""

        return []

    def _generate_editbar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the editbar role."""

        return []

    def _generate_embedded(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the embedded role."""

        return []

    def _generate_entry(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the entry role."""

        return []

    def _generate_feed(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the feed role."""

        return []

    def _generate_file_chooser(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the file-chooser role."""

        return []

    def _generate_filler(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the filler role."""

        return []

    def _generate_font_chooser(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the font-chooser role."""

        return []

    def _generate_footer(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the footer role."""

        return []

    def _generate_footnote(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the footnote role."""

        return []

    def _generate_form(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the form role."""

        return []

    def _generate_frame(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the frame role."""

        return []

    def _generate_glass_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the glass-pane role."""

        return []

    def _generate_grouping(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the grouping role."""

        return []

    def _generate_header(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the header role."""

        return []

    def _generate_heading(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the heading role."""

        return []

    def _generate_html_container(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the html-container role."""

        return []

    def _generate_icon(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the icon role."""

        return []

    def _generate_image(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the image role."""

        return []

    def _generate_image_map(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the image-map role."""

        return []

    def _generate_info_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the info-bar role."""

        return []

    def _generate_input_method_window(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the input-method-window role."""

        return []

    def _generate_internal_frame(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the internal-frame role."""

        return []

    def _generate_label(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the label role."""

        return []

    def _generate_landmark(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the landmark role."""

        return []

    def _generate_layered_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the layered-pane role."""

        return []

    def _generate_level_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the level-bar role."""

        return []

    def _generate_link(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the link role."""

        return []

    def _generate_list(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the list role."""

        return []

    def _generate_list_box(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the list-box role."""

        return []

    def _generate_list_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the list-item role."""

        return []

    def _generate_log(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the log role."""

        return []

    def _generate_mark(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the mark role."""

        return []

    def _generate_marquee(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the marquee role."""

        return []

    def _generate_math(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the math role."""

        return []

    def _generate_menu(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the menu role."""

        return []

    def _generate_menu_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the menu-bar role."""

        return []

    def _generate_menu_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the menu-item role."""

        return []

    def _generate_notification(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the notification role."""

        return []

    def _generate_option_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the option-pane role."""

        return []

    def _generate_page(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the page role."""

        return []

    def _generate_page_tab(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the page-tab role."""

        return []

    def _generate_page_tab_list(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the page-tab-list role."""

        return []

    def _generate_panel(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the panel role."""

        return []

    def _generate_paragraph(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the paragraph role."""

        return []

    def _generate_password_text(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the password-text role."""

        return []

    def _generate_popup_menu(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the popup-menu role."""

        return []

    def _generate_progress_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the progress-bar role."""

        return []

    def _generate_push_button(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the push-button role."""

        return []

    def _generate_push_button_menu(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the push-button-menu role."""

        return []

    def _generate_radio_button(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the radio-button role."""

        return []

    def _generate_radio_menu_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the radio-menu-item role."""

        return []

    def _generate_rating(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the rating role."""

        return []

    def _generate_region(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the region landmark role."""

        return []

    def _generate_root_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the root-pane role."""

        return []

    def _generate_row_header(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the row-header role."""

        return []

    def _generate_ruler(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the ruler role."""

        return []

    def _generate_scroll_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the scroll-bar role."""

        return []

    def _generate_scroll_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the scroll-pane role."""

        return []

    def _generate_section(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the section role."""

        return []

    def _generate_separator(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the separator role."""

        return []

    def _generate_slider(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the slider role."""

        return []

    def _generate_spin_button(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the spin-button role."""

        return []

    def _generate_split_pane(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the split-pane role."""

        return []

    def _generate_static(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the static role."""

        return []

    def _generate_status_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the status-bar role."""

        return []

    def _generate_subscript(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the subscript role."""

        return []

    def _generate_suggestion(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the suggestion role."""

        return []

    def _generate_superscript(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the superscript role."""

        return []

    def _generate_switch(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the switch role."""

        return []

    def _generate_table(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the table role."""

        return []

    def _generate_table_cell_contents(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates the core presentation for the table-cell role."""

        return []

    def _generate_table_cell(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the table-cell role."""

        return []

    def _generate_table_column_header(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the table-column-header role."""

        return []

    def _generate_table_row(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the table-row role."""

        return []

    def _generate_table_row_header(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the table-row-header role."""

        return []

    def _generate_tearoff_menu_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tearoff-menu-item role."""

        return []

    def _generate_terminal(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the terminal role."""

        return []

    def _generate_text(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the text role."""

        return []

    def _generate_timer(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the timer role."""

        return []

    def _generate_title_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the title-bar role."""

        return []

    def _generate_toggle_button(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the toggle-button role."""

        return []

    def _generate_tool_bar(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tool-bar role."""

        return []

    def _generate_tool_tip(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tool-tip role."""

        return []

    def _generate_tree(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tree role."""

        return []

    def _generate_tree_item(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tree-item role."""

        return []

    def _generate_tree_table(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the tree-table role."""

        return []

    def _generate_unknown(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the unknown role."""

        return []

    def _generate_video(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the video role."""

        return []

    def _generate_viewport(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the viewport role."""

        return []

    def _generate_window(self, obj: Atspi.Accessible) -> list[_Item]:
        """Generates presentation for the window role."""

        return []
