# Orca
#
# Copyright 2010 Joanmarie Diggs.
# Copyright 2014-2015 Igalia, S.L.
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
# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-boolean-expressions
# pylint: disable=too-many-branches
# pylint: disable=too-many-locals
# pylint: disable=too-many-public-methods
# pylint: disable=too-many-statements
# pylint: disable=too-many-return-statements

"""Utilities for providing information about objects and events in web content."""

from __future__ import annotations

import re
import time
from contextlib import contextmanager
from functools import cache
from typing import TYPE_CHECKING, Any

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from orca import (
    ax_cache_manager,
    caret_navigator,
    debug,
    document_presenter,
    focus_manager,
    input_event_manager,
    script_utilities,
    speech_presenter,
)
from orca.ax_component import AXComponent
from orca.ax_hypertext import AXHypertext
from orca.ax_object import AXObject
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities
from orca.ax_utilities_debugging import AXUtilitiesDebugging
from orca.ax_utilities_hypertext import CaretPolicy
from orca.enums import CaretSetReason

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .script import Script


class _WebUtilitiesCache:
    """Provides web-utility access to manager-backed cached values."""

    IN_DOCUMENT_CONTENT = "WebUtilities.in-document-content"
    IS_DOCUMENT = "WebUtilities.is-document"
    IS_TOP_LEVEL_DOCUMENT = "WebUtilities.is-top-level-document"
    DOCUMENT_FOR_OBJECT = "WebUtilities.document-for-object"
    TOP_LEVEL_DOCUMENT_FOR_OBJECT = "WebUtilities.top-level-document-for-object"
    IS_CONTENT_EDITABLE_WITH_EMBEDDED_OBJECTS = (
        "WebUtilities.is-content-editable-with-embedded-objects"
    )
    HAS_GRID_DESCENDANT = "WebUtilities.has-grid-descendant"
    IS_OFF_SCREEN_LABEL = "WebUtilities.is-off-screen-label"
    LINES_ARE_SINGLE_CHARS = "WebUtilities.lines-are-single-chars"
    LINES_ARE_SINGLE_WORDS = "WebUtilities.lines-are-single-words"
    IS_CLICKABLE_ELEMENT = "WebUtilities.is-clickable-element"
    IS_LINK = "WebUtilities.is-link"
    IS_USELESS_IMAGE = "WebUtilities.is-useless-image"
    IS_REDUNDANT_SVG = "WebUtilities.is-redundant-svg"
    IS_USELESS_EMPTY_ELEMENT = "WebUtilities.is-useless-empty-element"
    HAS_NAME_AND_ACTION_AND_NO_USEFUL_CHILDREN = (
        "WebUtilities.has-name-and-action-and-no-useful-children"
    )
    WRAPS_ONLY_SKIPPABLE_ELEMENTS = "WebUtilities.wraps-only-skippable-elements"
    INFERRED_LABEL = "WebUtilities.inferred-label"
    SHOULD_FILTER = "WebUtilities.should-filter"
    SHOULD_INFER_LABEL_FOR = "WebUtilities.should-infer-label-for"
    TREAT_AS_TEXT_OBJECT = "WebUtilities.treat-as-text-object"
    TREAT_NAMED_OBJECT_AS_WHOLE = "WebUtilities.treat-named-object-as-whole"
    TREAT_AS_DIV = "WebUtilities.treat-as-div"
    OBJECT_CONTENTS = "WebUtilities.object-contents"
    SENTENCE_CONTENTS = "WebUtilities.sentence-contents"
    LINE_CONTENTS = "WebUtilities.line-contents"
    WORD_CONTENTS = "WebUtilities.word-contents"
    CHARACTER_CONTENTS = "WebUtilities.character-contents"
    CAN_CONTAIN_READING_POSITION = "WebUtilities.can-contain-reading-position"
    FIND_CONTAINER = "WebUtilities.find-container"

    OBJECT_DECISION_NAMESPACES = (
        IN_DOCUMENT_CONTENT,
        IS_DOCUMENT,
        IS_TOP_LEVEL_DOCUMENT,
        DOCUMENT_FOR_OBJECT,
        TOP_LEVEL_DOCUMENT_FOR_OBJECT,
        IS_CONTENT_EDITABLE_WITH_EMBEDDED_OBJECTS,
        HAS_GRID_DESCENDANT,
        IS_OFF_SCREEN_LABEL,
        LINES_ARE_SINGLE_CHARS,
        LINES_ARE_SINGLE_WORDS,
        IS_CLICKABLE_ELEMENT,
        IS_LINK,
        IS_USELESS_IMAGE,
        IS_REDUNDANT_SVG,
        IS_USELESS_EMPTY_ELEMENT,
        HAS_NAME_AND_ACTION_AND_NO_USEFUL_CHILDREN,
        WRAPS_ONLY_SKIPPABLE_ELEMENTS,
        INFERRED_LABEL,
        SHOULD_FILTER,
        SHOULD_INFER_LABEL_FOR,
        TREAT_AS_TEXT_OBJECT,
        TREAT_NAMED_OBJECT_AS_WHOLE,
        TREAT_AS_DIV,
    )

    CONTENT_NAMESPACES = (
        OBJECT_CONTENTS,
        SENTENCE_CONTENTS,
        LINE_CONTENTS,
        WORD_CONTENTS,
        CHARACTER_CONTENTS,
    )

    TEMPORARY_NAMESPACES = (CAN_CONTAIN_READING_POSITION,)

    _CONTENT_KEY = "contents"
    _FIND_CONTAINER_KEY = "container"

    def __init__(self) -> None:
        self._manager = ax_cache_manager.get_manager()
        for namespace in (
            self.OBJECT_DECISION_NAMESPACES
            + self.CONTENT_NAMESPACES
            + self.TEMPORARY_NAMESPACES
            + (self.FIND_CONTAINER,)
        ):
            self._manager.register_cache(
                self,
                namespace,
                lifetime=ax_cache_manager.Lifetime.OWNER,
                clear_on_demand=ax_cache_manager.ClearPolicy.PRESERVE,
                clear_interval_seconds=None,
            )
        self._caches = {
            namespace: self._manager.get_cache(self, namespace)
            for namespace in (
                self.OBJECT_DECISION_NAMESPACES
                + self.CONTENT_NAMESPACES
                + self.TEMPORARY_NAMESPACES
                + (self.FIND_CONTAINER,)
            )
        }

    def get_for_object(
        self, namespace: str, obj: Atspi.Accessible, default: object = ax_cache_manager.MISSING
    ) -> Any:  # orca-rules: type-annotations
        """Returns a cached value for obj, or default on a miss."""

        cache = self._caches.get(namespace)
        if cache is None:
            return default

        value = cache.get(ax_cache_manager.get_object_key(obj), default)
        if isinstance(value, list):
            return list(value)
        return value

    def set_for_object(self, namespace: str, obj: Atspi.Accessible, value: object) -> None:
        """Stores a cached value for obj."""

        cache = self._caches.get(namespace)
        if cache is not None:
            if isinstance(value, list):
                value = list(value)
            cache.put(ax_cache_manager.get_object_key(obj), value)

    def clear_object_decisions(self, reason: str = "") -> None:
        """Clears cached web object decisions."""

        for namespace in self.OBJECT_DECISION_NAMESPACES:
            if cache := self._caches.get(namespace):
                cache.invalidate(reason)

    def clear_namespace(self, namespace: str, reason: str = "") -> None:
        """Clears one cached web namespace."""

        if cache := self._caches.get(namespace):
            cache.invalidate(reason)

    def get_content(
        self,
        namespace: str,
    ) -> list[tuple[Atspi.Accessible, int, int, str]] | None:
        """Returns cached web contents for namespace."""

        cache = self._caches.get(namespace)
        if cache is None:
            return None

        contents = cache.get(self._CONTENT_KEY, ax_cache_manager.MISSING)
        if contents is ax_cache_manager.MISSING:
            return None
        return list(contents)

    def set_content(
        self,
        namespace: str,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
    ) -> None:
        """Stores web contents for namespace."""

        cache = self._caches.get(namespace)
        if cache is not None:
            cache.put(self._CONTENT_KEY, list(contents))

    def clear_content(self, reason: str = "") -> None:
        """Clears cached web contents."""

        for namespace in self.CONTENT_NAMESPACES:
            if cache := self._caches.get(namespace):
                cache.invalidate(reason)

    def get_reading_position_eligibility(self, obj: Atspi.Accessible) -> bool | None:
        """Returns whether obj can contain a reading position, or None on a cache miss."""

        cache = self._caches.get(self.CAN_CONTAIN_READING_POSITION)
        if cache is None:
            return None

        return cache.get(ax_cache_manager.get_object_key(obj), None)

    def set_reading_position_eligibility(self, obj: Atspi.Accessible, *, eligible: bool) -> None:
        """Caches whether obj can contain a reading position."""

        cache = self._caches.get(self.CAN_CONTAIN_READING_POSITION)
        if cache is not None:
            cache.put(ax_cache_manager.get_object_key(obj), eligible)

    def clear_reading_position_eligibility(self, reason: str = "") -> None:
        """Clears cached reading position eligibility for all objects."""

        cache = self._caches.get(self.CAN_CONTAIN_READING_POSITION)
        if cache is not None:
            cache.invalidate(reason)

    def get_find_container(self) -> Atspi.Accessible | None:
        """Returns the cached find-in-page container."""

        cache = self._caches.get(self.FIND_CONTAINER)
        if cache is None:
            return None

        return cache.get(self._FIND_CONTAINER_KEY, None)

    def set_find_container(self, container: Atspi.Accessible) -> None:
        """Stores the find-in-page container."""

        cache = self._caches.get(self.FIND_CONTAINER)
        if cache is not None:
            cache.put(self._FIND_CONTAINER_KEY, container)


class Utilities(script_utilities.Utilities):
    """Utilities for providing information about objects and events in web content."""

    # Gecko exposes READ_ONLY unconditionally for this non-editable content.
    ROLES_WITH_REDUNDANT_READ_ONLY_STATE = frozenset(
        (
            Atspi.Role.DOCUMENT_WEB,
            Atspi.Role.DOCUMENT_FRAME,
            Atspi.Role.LIST,
            Atspi.Role.DESCRIPTION_LIST,
            Atspi.Role.DESCRIPTION_TERM,
        )
    )

    _NON_TEXT_ROLES = frozenset(
        (
            Atspi.Role.LIST_BOX,
            Atspi.Role.TABLE,
            Atspi.Role.TABLE_ROW,
        )
    )
    _TREAT_AS_WHOLE_ROLES = frozenset(
        (
            Atspi.Role.BUTTON,
            Atspi.Role.CHECK_BOX,
            Atspi.Role.CHECK_MENU_ITEM,
            Atspi.Role.MATH,
            Atspi.Role.MENU_ITEM,
            Atspi.Role.PAGE_TAB,
            Atspi.Role.RADIO_MENU_ITEM,
            Atspi.Role.RADIO_BUTTON,
            Atspi.Role.TOGGLE_BUTTON,
        )
    )
    _DESCENDABLE_ROLES = frozenset(
        (
            Atspi.Role.MENU,
            Atspi.Role.MENU_BAR,
            Atspi.Role.TOOL_BAR,
            Atspi.Role.TREE_ITEM,
        )
    )
    _TREAT_AS_WHOLE_IN_BROWSE_MODE = frozenset(
        (
            Atspi.Role.EMBEDDED,
            Atspi.Role.LIST_BOX,
            Atspi.Role.TREE,
            Atspi.Role.TREE_TABLE,
        )
    )
    _POSSIBLY_USELESS_EMPTY_ROLES = frozenset(
        (
            Atspi.Role.PARAGRAPH,
            Atspi.Role.SECTION,
            Atspi.Role.STATIC,
            Atspi.Role.TABLE_ROW,
        )
    )
    _INFER_LABEL_ROLES = frozenset(
        (
            Atspi.Role.CHECK_BOX,
            Atspi.Role.COMBO_BOX,
            Atspi.Role.ENTRY,
            Atspi.Role.LIST_BOX,
            Atspi.Role.PASSWORD_TEXT,
            Atspi.Role.RADIO_BUTTON,
        )
    )
    _LOOK_IN_CHILD_ROLES = frozenset(
        (
            Atspi.Role.LIST,
            Atspi.Role.INTERNAL_FRAME,
            Atspi.Role.TABLE,
            Atspi.Role.TABLE_ROW,
        )
    )

    _script: Script

    def __init__(self, script: Script) -> None:
        super().__init__(script)
        self._cache = _WebUtilitiesCache()
        self._caret_policy: CaretPolicy = CaretPolicy(
            can_contain_reading_position=self._can_contain_reading_position,
            treat_as_text_object=self.treat_as_text_object,
            treat_as_whole=self._treat_object_as_whole,
            in_document_content=self.in_document_content,
            is_boundary=self.is_top_level_document,
            is_text_block_element=self.is_text_block_element,
        )

    def get_caret_policy(self) -> CaretPolicy:
        """Returns the caret navigation policy for web content."""

        return self._caret_policy

    def get_reading_position_key(self, root: Atspi.Accessible) -> int:
        """Uses the parent to keep one slot per tab when the document changes."""

        return hash(AXObject.get_parent(root))

    def should_clear_reading_position_by_document(self) -> bool:
        """Returns True if handing caret control back clears only the active document's position."""

        return True

    def dump_cache(
        self,
        document: Atspi.Accessible | None = None,
        *,
        preserve_position: bool = False,
    ) -> None:
        """Clears cached object data and, by default, the document's reading position."""

        if not AXObject.is_valid(document):
            document = self.active_document()

        tokens = [
            "WEB: Clearing cached info for",
            document,
            "Preserving reading position:",
            preserve_position,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self.clear_content_cache()
        preserve_key = None
        if preserve_position:
            preserve_key = self.get_reading_position_key(document)
        elif document is not None:
            focus_manager.get_manager().clear_reading_position(self._script, document)
        self.clear_cached_objects(preserve_key=preserve_key)

    def clear_cached_objects(self, *, preserve_key: int | None = None) -> None:
        """Clears cached object details."""

        # TODO - JD: Should callers instead call dump_cache with preserve_position=True?

        debug.print_message(debug.LEVEL_INFO, "WEB: cleaning up cached objects", timestamp=True)
        self._cache.clear_object_decisions("web clear cached objects")
        self._cache.clear_reading_position_eligibility("web clear cached objects")
        focus_manager.get_manager().prune_reading_positions(
            self._script, clear_prior=True, preserve_key=preserve_key
        )

    def clear_content_cache(self) -> None:
        """Clears cached text content, if any."""

        self._cache.clear_content("web clear content cache")

    def is_document(self, obj: Atspi.Accessible) -> bool:
        """Returns True if obj is a document."""

        namespace = self._cache.IS_DOCUMENT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        role = AXObject.get_role(obj)
        rv = AXUtilities.is_document_web(obj, role) or AXUtilities.is_embedded(obj, role)
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def in_document_content(self, obj: Atspi.Accessible | None = None) -> bool:
        if not obj:
            obj = focus_manager.get_manager().get_locus_of_focus()

        if self.is_document(obj):
            return True

        namespace = self._cache.IN_DOCUMENT_CONTENT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        document = self.get_document_for_object(obj)
        rv = document is not None
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def get_document_for_object(self, obj: Atspi.Accessible) -> Atspi.Accessible | None:
        """Returns the nearest document ancestor of obj, or obj if it is a document."""

        namespace = self._cache.DOCUMENT_FOR_OBJECT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = super().get_document_for_object(obj)
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def is_top_level_document(self, obj: Atspi.Accessible) -> bool:
        """Returns true if obj is a top-level document."""

        namespace = self._cache.IS_TOP_LEVEL_DOCUMENT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = super().is_top_level_document(obj)
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def get_top_level_document_for_object(
        self,
        obj: Atspi.Accessible,
    ) -> Atspi.Accessible | None:
        """Returns the top-level document containing obj."""

        namespace = self._cache.TOP_LEVEL_DOCUMENT_FOR_OBJECT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = super().get_top_level_document_for_object(obj)
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def grab_focus_when_setting_caret(
        self, obj: Atspi.Accessible, state_set: Atspi.StateSet | None = None
    ) -> bool:
        """Returns true if we should grab focus when setting the caret."""

        # To avoid triggering popup lists.
        if AXUtilities.is_entry(obj):
            return False

        if AXUtilities.is_image(obj):
            return AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_link) is not None

        if AXUtilities.is_heading(obj) and AXObject.get_child_count(obj) == 1:
            return self.is_link(AXObject.get_child(obj, 0, 1))

        return AXUtilities.is_focusable(obj, state_set)

    def move_caret(
        self,
        obj: Atspi.Accessible,
        offset: int,
        root: Atspi.Accessible | None = None,
        *,
        reason: CaretSetReason,
    ) -> None:
        state_set = None
        avoid_expansion = False
        if reason == CaretSetReason.SAY_ALL_COMMAND:
            state_set = AXObject.get_state_set(obj)
            avoid_expansion = AXUtilities.has_popup(obj, state_set) or AXUtilities.is_expandable(
                obj, state_set
            )
        grab_focus = not avoid_expansion and self.grab_focus_when_setting_caret(obj, state_set)

        obj, offset = self.get_first_reading_position(obj, offset)
        manager = focus_manager.get_manager()
        if root is None or not self.is_document(root):
            root = self.active_document()
        if root is not None:
            manager.set_reading_position(self._script, obj, offset, root=root)

        old_focus = manager.get_locus_of_focus()
        if not reason.is_text_selection() and (old_focus != obj or avoid_expansion):
            AXUtilities.clear_all_selected_text(old_focus)
        manager.set_locus_of_focus(None, obj, notify_script=False)
        if grab_focus:
            AXObject.grab_focus(obj)

        # Setting the caret can also focus the control and expand it.
        if not avoid_expansion:
            super().set_caret_offset(obj, offset, reason=reason)

        # If we return earlier than here, braille cursor routing fails in sticky focus mode.
        presenter = document_presenter.get_presenter()
        if presenter.focus_mode_is_sticky(self._script.app):
            return

        if presenter.use_focus_mode(obj, old_focus) != presenter.in_focus_mode(self._script.app):
            presenter.toggle_presentation_mode(self._script)

    def in_find_container(self, obj: Atspi.Accessible | None = None) -> bool:
        """Returns True if obj is in a find-in-page container."""

        if not obj:
            obj = focus_manager.get_manager().get_locus_of_focus()

        if not obj or self.in_document_content(obj):
            return False

        if not (AXUtilities.is_entry(obj) or AXUtilities.is_push_button(obj)):
            return False

        # Gecko: tag=findbar, Chromium: class=FindBarView
        def is_find_bar(x: Atspi.Accessible) -> bool:
            return (
                AXObject.get_attribute(x, "tag") == "findbar"
                or AXObject.get_attribute(x, "class") == "FindBarView"
            )

        container = AXUtilities.find_ancestor(obj, is_find_bar)
        if container is not None and container == self._cache.get_find_container():
            return True

        if container:
            tokens = ["WEB:", obj, "believed to be find-in-page widget"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self._cache.set_find_container(container)
            return True

        return False

    def get_find_results_count(self, root: Atspi.Accessible | None = None) -> str:
        """Returns a string description of the number of find-in-page results in root."""

        root = root or self._cache.get_find_container()
        if not root:
            return ""

        def has_result_count(x: Atspi.Accessible) -> bool:
            return len(re.findall(r"\d+", AXObject.get_name(x))) == 2

        # Gecko uses a label, Chromium uses a status bar.
        matches = AXUtilities.find_all_with_role(
            root, [Atspi.Role.LABEL, Atspi.Role.STATUS_BAR], has_result_count
        )
        if len(matches) != 1:
            return ""

        match = matches[0]
        AXObject.clear_cache(
            match, recursive=False, reason="Ensuring we have correct name for find results."
        )
        return AXObject.get_name(match)

    def set_caret_offset(
        self, obj: Atspi.Accessible, offset: int, *, reason: CaretSetReason
    ) -> None:
        """Sets the caret offset via AtspiText."""

        # TODO - JD: Audit callers and see if this can be merged into the default logic.

        self.move_caret(obj, offset, reason=reason)
        self._script.update_braille(obj, offset)

    def get_next_reading_position(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        skip_space: bool = False,
        restrict_to: Atspi.Accessible | None = None,  # pylint: disable=unused-argument
        include_current: bool = False,
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the next reading position given obj and offset."""

        if obj is None:
            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)

        if include_current and offset >= 0 and self.treat_as_text_object(obj):
            text = AXText.get_all_text(obj)
            if offset < len(text) and not (skip_space and text[offset].isspace()):
                offset -= 1

        next_obj, next_offset = AXUtilities.find_next_reading_position(
            obj, offset, self._caret_policy
        )
        if skip_space:
            seen = {(next_obj, next_offset)}
            while (
                self.treat_as_text_object(next_obj)
                and AXText.get_character_at_offset(next_obj, next_offset)[0].isspace()
            ):
                next_obj, next_offset = AXUtilities.find_next_reading_position(
                    next_obj, next_offset, self._caret_policy
                )
                if (next_obj, next_offset) in seen:
                    msg = "WEB: Cycle detected in get_next_reading_position skip_space. Breaking."
                    debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                    break
                seen.add((next_obj, next_offset))

        return next_obj, next_offset

    def get_previous_reading_position(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        skip_space: bool = False,
        restrict_to: Atspi.Accessible | None = None,  # pylint: disable=unused-argument
    ) -> tuple[Atspi.Accessible | None, int]:
        """Returns the previous reading position given obj and offset."""

        if obj is None:
            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)

        prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
            obj, offset, self._caret_policy
        )
        if skip_space:
            seen = {(prev_obj, prev_offset)}
            while (
                self.treat_as_text_object(prev_obj)
                and AXText.get_character_at_offset(prev_obj, prev_offset)[0].isspace()
            ):
                prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
                    prev_obj, prev_offset, self._caret_policy
                )
                if (prev_obj, prev_offset) in seen:
                    msg = (
                        "WEB: Cycle detected in get_previous_reading_position skip_space. Breaking."
                    )
                    debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                    break
                seen.add((prev_obj, prev_offset))

        return prev_obj, prev_offset

    def get_last_reading_position(self, root: Atspi.Accessible) -> tuple[Atspi.Accessible, int]:
        """Returns the last reading position in root."""

        offset = 0
        if self.treat_as_text_object(root):
            offset = AXText.get_character_count(root) - 1

        def _is_in_root(o: Atspi.Accessible) -> bool:
            return o == root or AXUtilities.find_ancestor(o, lambda x: x == root) is not None

        obj = root
        while obj:
            last_obj, last_offset = self.get_next_reading_position(obj, offset)
            if not (last_obj and _is_in_root(last_obj)):
                break
            obj, offset = last_obj, last_offset

        return obj, offset

    def _get_extents(
        self,
        obj: Atspi.Accessible | None,
        start_offset: int,
        end_offset: int,
    ) -> Atspi.Rect:
        """Returns the extents for the text range, or the component rect as fallback."""

        if not obj:
            return Atspi.Rect()

        if self.treat_as_text_object(obj) and 0 <= start_offset < end_offset:
            rect = AXText.get_range_rect(obj, start_offset, end_offset)
            if not (
                rect.x
                and rect.y
                and rect.width == 0
                and rect.height == 0
                and AXText.get_substring(obj, start_offset, end_offset).strip()
            ):
                return rect

            tokens = [
                "WEB: Suspected bogus range extents for",
                obj,
                "(chars:",
                start_offset,
                ",",
                end_offset,
                "):",
                rect,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        parent = AXObject.get_parent(obj)
        if (AXUtilities.is_menu(obj) or AXUtilities.is_list_item(obj)) and (
            AXUtilities.is_combo_box(parent) or AXUtilities.is_list_box(parent)
        ):
            return AXComponent.get_rect(parent)

        # A non-text embedded object reports an absolute Component rect, but Chromium's
        # text-range extents are web-area-relative; use its parent-relative embedded-character
        # rect so both sides of a same-line comparison share one coordinate space. Firefox can
        # briefly collapse that height for an image mid-relayout, so use the image's own box height
        # when it is taller.
        offset = AXHypertext.get_character_offset_in_parent(obj)
        if offset >= 0:
            rect = AXText.get_character_rect(parent, offset)
            if rect.width and rect.height:
                if AXUtilities.is_image_or_canvas(obj):
                    component = AXComponent.get_rect(obj)
                    rect.height = max(rect.height, component.height)
                return rect

        return AXComponent.get_rect(obj)

    def _adjust_contents_for_language(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        rv = []
        for obj, start_offset, end_offset, text in contents:
            split = self.split_substring_by_language(obj, start_offset, end_offset, text=text)
            for start, end, string, _language, _dialect in split:
                rv.append((obj, start, end, string))

        return rv

    def get_language_and_dialect_from_text_attributes(
        self,
        obj: Atspi.Accessible | None,
        start_offset: int = 0,
        end_offset: int = -1,
    ) -> list[tuple[int, int, str, str]]:
        rv = super().get_language_and_dialect_from_text_attributes(obj, start_offset, end_offset)
        if rv or obj is None:
            return rv

        # Embedded objects such as images and certain widgets won't implement the text interface
        # and thus won't expose text attributes. Therefore try to get the info from the parent.
        parent = AXObject.get_parent(obj)
        if parent is None or not self.in_document_content(parent):
            return rv

        start = AXHypertext.get_link_start_offset(obj)
        end = AXHypertext.get_link_end_offset(obj)
        language, dialect = self.get_language_and_dialect_for_substring(parent, start, end)
        rv.append((0, 1, language, dialect))

        return rv

    def find_object_in_contents(
        self,
        obj: Atspi.Accessible | None,
        offset: int,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        *,
        use_cache: bool = False,
        is_line: bool = False,
    ) -> int:
        """Returns the index of obj + offset in contents."""

        if not obj or not contents:
            return -1

        offset = max(0, offset)
        at_end = -1
        for i, (candidate, start, end, string) in enumerate(contents):
            if candidate != obj:
                continue
            if start <= offset < end:
                return i
            if offset != end:
                continue
            if not use_cache and at_end == -1:
                at_end = i
            # At the end of the text, the caret is still on the last line.
            if (
                is_line
                and start < end
                and string
                and not string.endswith(("\n", "\r", "\ufffc"))
                and offset == AXText.get_character_count(obj)
            ):
                return i
        if at_end != -1:
            return at_end

        if not self.is_text_block_element(obj):
            return -1

        child = AXUtilities.find_child_at_offset(obj, offset)
        if child and not self.is_text_block_element(child):
            match = -1
            for i, content in enumerate(contents):
                if content[0] == child:
                    if match != -1:
                        return -1
                    match = i
            return match

        return -1

    def treat_as_text_object(self, obj: Atspi.Accessible | None) -> bool:
        """Returns True if obj should be treated as a text object."""

        if not obj:
            return False
        if AXObject.is_dead(obj):
            return False

        namespace = self._cache.TREAT_AS_TEXT_OBJECT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        if not AXObject.supports_text(obj):
            return False

        if not self.in_document_content(obj):
            return True
        if document_presenter.get_presenter().browse_mode_is_sticky(self._script.app):
            return True

        if AXUtilities.is_math(obj):
            return False

        # TODO - JD: Is this still needed?
        if AXUtilities.is_live_region(obj):
            return True

        rv = AXText.get_character_count(obj) > 0 or AXUtilities.is_editable(obj)
        if (
            rv
            and self._treat_object_as_whole(obj, -1)
            and AXObject.get_name(obj)
            and not AXUtilities.is_cell_with_name_from_header(obj)
        ):
            tokens = ["WEB: Treating", obj, "as non-text: named object treated as whole."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False

        elif rv:
            role = AXObject.get_role(obj)
            if role in self._NON_TEXT_ROLES:
                tokens = ["WEB: Treating", obj, "as non-text due to role."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False
            if rv and self._is_off_screen_label(obj):
                tokens = ["WEB: Treating", obj, "as non-text: is off-screen label."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False
            if rv and self._is_non_navigable_embedded_document(obj):
                tokens = ["WEB: Treating", obj, "as non-text: is non-navigable embedded document."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False
            if rv and self._is_fake_placeholder_for_entry(obj):
                tokens = ["WEB: Treating", obj, "as non-text: is fake placeholder for entry."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def has_name_and_action_and_no_useful_children(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.HAS_NAME_AND_ACTION_AND_NO_USEFUL_CHILDREN
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = False
        if AXUtilities.has_explicit_name(obj) and AXObject.supports_action(obj):
            for child in AXObject.iter_children(obj):
                if not (self._is_useless_empty_element(child) or self._is_useless_image(child)):
                    break
            else:
                rv = True

        if rv:
            tokens = ["WEB:", obj, "has name and action and no useful children"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _wraps_only_skippable_elements(self, obj: Atspi.Accessible) -> bool:
        """Returns True if obj contains only named sections and otherwise useless elements."""

        namespace = self._cache.WRAPS_ONLY_SKIPPABLE_ELEMENTS
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = False
        for child in AXObject.iter_children(obj):
            if self._is_useless_empty_element(child) or self._is_useless_image(child):
                continue
            if AXUtilities.is_section(child) and self.has_name_and_action_and_no_useful_children(
                child
            ):
                rv = True
                continue
            rv = False
            break

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _treat_object_as_whole(self, obj: Atspi.Accessible, offset: int | None = None) -> bool:
        role = AXObject.get_role(obj)
        if role in self._TREAT_AS_WHOLE_ROLES:
            return True

        if role in self._DESCENDABLE_ROLES:
            if document_presenter.get_presenter().in_focus_mode(self._script.app):
                return True

            # This should cause us to initially stop at the large containers before
            # allowing the user to drill down into them in browse mode.
            return offset == -1

        if role == Atspi.Role.ENTRY:
            return AXObject.get_child_count(obj) == 1 and self._is_fake_placeholder_for_entry(
                AXObject.get_child(obj, 0, 1),
            )

        if AXUtilities.is_editable(obj):
            return False

        if role == Atspi.Role.TABLE_CELL:
            presenter = document_presenter.get_presenter()
            if presenter.is_focus_mode_widget(self._script, obj):
                return not presenter.browse_mode_is_sticky(self._script.app)
            if self.has_name_and_action_and_no_useful_children(obj):
                return True

        if role in [
            Atspi.Role.COLUMN_HEADER,
            Atspi.Role.ROW_HEADER,
        ] and AXUtilities.has_explicit_name(obj):
            return True

        if role == Atspi.Role.COMBO_BOX:
            return True

        if role in self._TREAT_AS_WHOLE_IN_BROWSE_MODE:
            return not document_presenter.get_presenter().browse_mode_is_sticky(self._script.app)

        if role == Atspi.Role.LINK:
            return (
                AXUtilities.has_explicit_name(obj)
                or self.has_useless_canvas_descendant(obj)
                or self._wraps_only_skippable_elements(obj)
            )

        if self._is_non_navigable_embedded_document(obj):
            return True

        if self._is_fake_placeholder_for_entry(obj):
            return True

        if AXUtilities.is_custom_image(obj):
            return True

        if not AXUtilities.has_explicit_name(obj) or not AXObject.get_name(obj):
            return False

        namespace = self._cache.TREAT_NAMED_OBJECT_AS_WHOLE
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = False
        if (
            AXUtilities.is_text_block(obj, role) and AXUtilities.is_focusable(obj)
        ) or not AXText.get_all_text(obj).strip("\ufffc"):
            rv = all(self._is_useless_empty_element(child) for child in AXObject.iter_children(obj))

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _get_text_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        granularity: Atspi.TextGranularity,
    ) -> tuple[str, int, int]:
        def string_for_debug(x: str) -> str:
            return x.replace("\ufffc", "[OBJ]").replace("\n", "\\n")

        if not obj:
            tokens = [
                "WEB:",
                granularity,
                "at offset",
                offset,
                "for",
                obj,
                ":",
                "'', Start: 0, End: 0. (obj is None)",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return "", 0, 0

        if not self.treat_as_text_object(obj):
            tokens = [
                "WEB:",
                granularity,
                "at offset",
                offset,
                "for",
                obj,
                ":",
                "'', Start: 0, End: 1. (treat_as_text_object() returned False)",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return "", 0, 1

        if granularity is None:
            all_text = AXText.get_all_text(obj)
            string, start, end = all_text, 0, len(all_text)
            s = string_for_debug(string)
            tokens = [
                "WEB:",
                granularity,
                "at offset",
                offset,
                "for",
                obj,
                ":",
                "'",
                s,
                "', Start:",
                start,
                ", End:",
                end,
                ".",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return string, start, end

        if granularity == Atspi.TextGranularity.SENTENCE and not AXUtilities.is_editable(obj):
            all_text = AXText.get_all_text(obj)
            if AXObject.get_role(obj) in [Atspi.Role.LIST_ITEM, Atspi.Role.HEADING] or not (
                re.search(r"\w", all_text) and self.is_text_block_element(obj)
            ):
                string, start, end = all_text, 0, len(all_text)
                s = string_for_debug(string)
                tokens = [
                    "WEB:",
                    granularity,
                    "at offset",
                    offset,
                    "for",
                    obj,
                    ":",
                    "'",
                    s,
                    "', Start:",
                    start,
                    ", End:",
                    end,
                    ".",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return string, start, end

        if granularity == Atspi.TextGranularity.LINE and self.treat_as_end_of_line(obj, offset):
            offset -= 1
            tokens = [
                "WEB: Line sought for",
                obj,
                "at end of text. Adjusting offset to",
                offset,
                ".",
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        offset = max(0, offset)
        if granularity == Atspi.TextGranularity.LINE:
            string, start, end = AXText.get_line_at_offset(obj, offset)
        elif granularity == Atspi.TextGranularity.SENTENCE:
            string, start, end = AXText.get_sentence_at_offset(obj, offset)
        elif granularity == Atspi.TextGranularity.WORD:
            string, start, end = AXText.get_word_at_offset(
                obj, offset, ensure_whole_characters=True
            )
        elif granularity == Atspi.TextGranularity.CHAR:
            string, start, end = AXText.get_character_at_offset(
                obj, offset, ensure_whole_characters=True
            )
        else:
            string, start, end = AXText.get_line_at_offset(obj, offset)

        s = string_for_debug(string)
        tokens = [
            "WEB:",
            granularity,
            "at offset",
            offset,
            "for",
            obj,
            ":",
            "'",
            s,
            "', Start:",
            start,
            ", End:",
            end,
            ".",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return string, start, end

    def _get_contents_for_obj(
        self,
        obj: Atspi.Accessible,
        offset: int,
        granularity: Atspi.TextGranularity,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        tokens = ["WEB: Attempting to get contents for", obj, granularity]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if not obj:
            return []

        if granularity == Atspi.TextGranularity.SENTENCE and AXUtilities.is_time(obj):
            string = AXText.get_all_text(obj)
            if string:
                return [(obj, 0, len(string), string)]

        if granularity == Atspi.TextGranularity.LINE:
            treat_as_text = self.treat_as_text_object(obj)
            if self._element_lines_are_single_chars(obj):
                if treat_as_text and (name := AXObject.get_name(obj)):
                    tokens = ["WEB: Returning name as contents for", obj, "(single-char lines)"]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    return [(obj, 0, AXText.get_character_count(obj), name)]

                tokens = ["WEB: Returning all text as contents for", obj, "(single-char lines)"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                granularity = None

            if self._element_lines_are_single_words(obj):
                if treat_as_text and (name := AXObject.get_name(obj)):
                    tokens = ["WEB: Returning name as contents for", obj, "(single-word lines)"]
                    debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                    return [(obj, 0, AXText.get_character_count(obj), name)]

                tokens = ["WEB: Returning all text as contents for", obj, "(single-word lines)"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                granularity = None

        if AXUtilities.is_internal_frame(obj) and AXObject.get_child_count(obj) == 1:
            return self._get_contents_for_obj(AXObject.get_child(obj, 0, 1), 0, granularity)

        string, start, end = self._get_text_at_offset(obj, offset, granularity)
        if not string:
            return [(obj, start, end, string)]

        string_offset = max(0, offset - start)
        try:
            char = string[string_offset]
        except IndexError:
            tokens = ["WEB: Could not get char", string_offset, "for '", string, "'"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        else:
            if char == "\ufffc":
                if child := AXUtilities.find_child_at_offset(obj, offset):
                    return self._get_contents_for_obj(child, 0, granularity)

        ranges = [m.span() for m in re.finditer("[^\ufffc]+", string)]
        strings = list(filter(lambda x: x[0] <= string_offset <= x[1], ranges))
        if len(strings) == 1:
            range_start, range_end = strings[0]
            start += range_start
            string = string[range_start:range_end]
            end = start + len(string)

        if granularity in [Atspi.TextGranularity.WORD, Atspi.TextGranularity.CHAR]:
            return [(obj, start, end, string)]

        return self._adjust_contents_for_language([(obj, start, end, string)])

    def get_sentence_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns the sentence contents for the specified offset."""

        self._cache.clear_reading_position_eligibility("web sentence contents")
        rv = self._get_sentence_contents_at_offset_internal(obj, offset, use_cache=use_cache)
        self._cache.clear_reading_position_eligibility("web sentence contents")
        return rv

    def _get_sentence_contents_at_offset_internal(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        if not obj:
            return []

        offset = max(0, offset)

        if use_cache:
            cached = self._cache.get_content(self._cache.SENTENCE_CONTENTS)
            if cached and self.find_object_in_contents(obj, offset, cached, use_cache=True) != -1:
                return cached

        granularity = Atspi.TextGranularity.SENTENCE
        objects = self._get_contents_for_obj(obj, offset, granularity)
        if AXUtilities.is_editable(obj):
            if AXUtilities.is_focused(obj):
                return objects
            if self.is_content_editable_with_embedded_objects(obj):
                return objects

        def _treat_as_sentence_end(x: tuple[Atspi.Accessible, int, int, str]) -> bool:
            x_obj, x_start, x_end, x_string = x
            if not self.is_text_block_element(x_obj):
                return False

            if self.treat_as_text_object(x_obj) and 0 < AXText.get_character_count(x_obj) <= x_end:
                return True

            if 0 <= x_start <= 5:
                x_string = " ".join(x_string.split()[1:])

            return AXUtilities.has_sentence_ending(x_string)

        # Check for things in the same sentence before this object.
        first_obj, first_start, _first_end, first_string = objects[0]
        while first_obj and first_string:
            if self.is_text_block_element(first_obj):
                if first_start == 0:
                    break
            elif self.is_text_block_element(AXObject.get_parent(first_obj)):
                if AXHypertext.get_character_offset_in_parent(first_obj) == 0:
                    break

            prev_object, prev_offset = AXUtilities.find_previous_reading_position(
                first_obj, first_start, self._caret_policy
            )
            on_left = self._get_contents_for_obj(prev_object, prev_offset, granularity)
            on_left = list(filter(lambda x: x not in objects, on_left))
            ends_on_left = list(filter(_treat_as_sentence_end, on_left))
            if ends_on_left:
                i = on_left.index(ends_on_left[-1])
                on_left = on_left[i + 1 :]

            if not on_left:
                break

            objects[0:0] = on_left
            first_obj, first_start, _first_end, first_string = objects[0]

        # Check for things in the same sentence after this object.
        while not _treat_as_sentence_end(objects[-1]):
            last_obj, _last_start, last_end, _last_string = objects[-1]
            next_obj, next_offset = AXUtilities.find_next_reading_position(
                last_obj, last_end - 1, self._caret_policy
            )
            on_right = self._get_contents_for_obj(next_obj, next_offset, granularity)
            on_right = list(filter(lambda x: x not in objects, on_right))
            if not on_right:
                break

            objects.extend(on_right)

        if use_cache:
            self._cache.set_content(self._cache.SENTENCE_CONTENTS, objects)

        return objects

    def get_character_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns the character contents for obj at the specified offset."""

        self._cache.clear_reading_position_eligibility("web character contents")
        rv = self._get_character_contents_at_offset_internal(obj, offset, use_cache=use_cache)
        self._cache.clear_reading_position_eligibility("web character contents")
        return rv

    def _get_character_contents_at_offset_internal(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        if not obj:
            return []

        offset = max(0, offset)

        if use_cache:
            cached = self._cache.get_content(self._cache.CHARACTER_CONTENTS)
            if cached and self.find_object_in_contents(obj, offset, cached, use_cache=True) != -1:
                return cached

        granularity = Atspi.TextGranularity.CHAR
        objects = self._get_contents_for_obj(obj, offset, granularity)
        if use_cache:
            self._cache.set_content(self._cache.CHARACTER_CONTENTS, objects)

        return objects

    def get_word_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int = 0,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the word at offset."""

        self._cache.clear_reading_position_eligibility("web word contents")
        rv = self._get_word_contents_at_offset(obj, offset, use_cache=use_cache)
        self._cache.clear_reading_position_eligibility("web word contents")
        return rv

    def _get_word_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        if not obj:
            return []

        offset = max(0, offset)

        if use_cache:
            cached = self._cache.get_content(self._cache.WORD_CONTENTS)
            if cached and self.find_object_in_contents(obj, offset, cached, use_cache=True) != -1:
                self._debug_contents_info(obj, offset, cached, contents_msg="Word (cached)")
                return cached

        granularity = Atspi.TextGranularity.WORD
        objects = self._get_contents_for_obj(obj, offset, granularity)

        if AXUtilities.is_table_cell_or_header(obj):
            obj_cell = obj
        else:
            obj_cell = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_table_cell_or_header)

        def _include(x: tuple[Atspi.Accessible, int, int, str], *, before: bool) -> bool:
            if x in objects:
                return False

            if AXUtilities.is_text_input(obj):
                return False

            x_obj, x_start, x_end, x_string = x
            if x_start == x_end or not x_string:
                return False

            if obj != x_obj:
                if AXUtilities.is_list_item(obj) and AXUtilities.is_list_item(x_obj):
                    return False
                if obj_cell is not None and not AXUtilities.is_ancestor(
                    x_obj, obj_cell, inclusive=True
                ):
                    return False

            # CSS padding can leave a gap between characters without adding a space.
            left, right = (x, objects[0]) if before else (objects[-1], x)
            left_rect = self._get_extents(left[0], left[2] - 1, left[2])
            right_rect = self._get_extents(right[0], right[1], right[1] + 1)
            gap = max(left_rect.x, right_rect.x) - min(
                left_rect.x + left_rect.width, right_rect.x + right_rect.width
            )
            return gap <= 1 and AXUtilities.rects_are_on_same_line(left_rect, right_rect)

        # Check for things in the same word to the left of this object.
        first_obj, first_start, _first_end, first_string = objects[0]
        prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
            first_obj, first_start, self._caret_policy
        )
        while prev_obj and first_string and prev_obj != first_obj:
            char = AXText.get_character_at_offset(prev_obj, prev_offset)[0]
            if not char or char.isspace():
                break

            on_left = self._get_contents_for_obj(prev_obj, prev_offset, granularity)
            on_left = [item for item in on_left if _include(item, before=True)]
            if not on_left:
                break

            objects[0:0] = on_left
            first_obj, first_start, _first_end, first_string = objects[0]
            prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
                first_obj, first_start, self._caret_policy
            )

        # Check for things in the same word to the right of this object.
        last_obj, _last_start, last_end, last_string = objects[-1]
        while last_obj and last_string and not last_string[-1].isspace():
            next_obj, next_offset = AXUtilities.find_next_reading_position(
                last_obj, last_end - 1, self._caret_policy
            )
            if next_obj == last_obj:
                break

            on_right = self._get_contents_for_obj(next_obj, next_offset, granularity)
            on_right = [item for item in on_right if _include(item, before=False)]
            if not on_right:
                break

            objects.extend(on_right)
            last_obj, _last_start, last_end, last_string = objects[-1]

        # We want to treat the list item marker as its own word.
        first_obj, first_start, _first_end, first_string = objects[0]
        if first_start == 0 and AXUtilities.is_list_item(first_obj):
            objects = [objects[0]]

        if use_cache:
            self._cache.set_content(self._cache.WORD_CONTENTS, objects)

        self._debug_contents_info(obj, offset, objects, contents_msg="Word (not cached)")
        return objects

    def get_object_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int = 0,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the object at offset."""

        self._cache.clear_reading_position_eligibility("web object contents")
        rv = self._get_object_contents_at_offset(obj, offset, use_cache=use_cache)
        self._cache.clear_reading_position_eligibility("web object contents")
        return rv

    def _get_object_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int = 0,
        *,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        if obj is None:
            return []

        if AXObject.is_dead(obj):
            msg = "ERROR: Cannot get object contents at offset for dead object."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return []

        offset = max(0, offset)

        if use_cache:
            cached = self._cache.get_content(self._cache.OBJECT_CONTENTS)
            if cached and self.find_object_in_contents(obj, offset, cached, use_cache=True) != -1:
                self._debug_contents_info(obj, offset, cached, contents_msg="Object (cached)")
                return cached

        obj_is_landmark = AXUtilities.is_landmark(obj)

        @cache
        def _get_containing_list() -> Atspi.Accessible | None:
            return AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_list)

        def _is_in_object(x: Atspi.Accessible) -> bool:
            if not x:
                return False
            if x == obj:
                return True
            return _is_in_object(AXObject.get_parent(x))

        def _include(x: tuple[Atspi.Accessible, int, int, str]) -> bool:
            if x in objects:
                return False

            x_obj, x_start, x_end, _x_string = x
            if x_start == x_end:
                return False

            if obj_is_landmark and AXUtilities.is_landmark(x_obj) and obj != x_obj:
                return False

            if not _is_in_object(x_obj):
                return False

            obj_list = _get_containing_list()
            if obj_list is None:
                return True

            x_list = AXUtilities.find_ancestor_by_role(x_obj, AXUtilities.is_list)
            return x_list is None or x_list == obj_list

        objects = self._get_contents_for_obj(obj, offset, None)
        if not objects:
            tokens = ["ERROR: Cannot get object contents for", obj, "at offset", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return []

        last_obj, _last_start, last_end, _last_string = objects[-1]
        next_obj, next_offset = AXUtilities.find_next_reading_position(
            last_obj, last_end - 1, self._caret_policy
        )
        while next_obj:
            on_right = self._get_contents_for_obj(next_obj, next_offset, None)
            on_right = list(filter(_include, on_right))
            if not on_right:
                break

            objects.extend(on_right)
            last_obj, last_end = objects[-1][0], objects[-1][2]
            next_obj, next_offset = AXUtilities.find_next_reading_position(
                last_obj, last_end - 1, self._caret_policy
            )

        if use_cache:
            self._cache.set_content(self._cache.OBJECT_CONTENTS, objects)

        self._debug_contents_info(obj, offset, objects, contents_msg="Object (not cached)")
        return objects

    def _debug_contents_info(
        self,
        obj: Atspi.Accessible,
        offset: int,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        *,
        contents_msg: str = "",
    ) -> None:
        if debug.debugLevel > debug.LEVEL_INFO:
            return

        tokens = ["WEB: ", contents_msg, "for", obj, "at offset", offset, ":"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        indent = " " * 8
        for i, (acc, start, end, string) in enumerate(contents):
            rect = self._get_extents(acc, start, end)
            tokens = [
                "     ",
                i,
                ". chars: ",
                start,
                "-",
                end,
                ": '",
                string,
                "' extents=(",
                rect.x,
                ",",
                rect.y,
                ",",
                rect.width,
                ",",
                rect.height,
                ")",
                # The details are still one string. They become tokens when the debug value
                # tree can carry them.
                "\n",
                AXUtilitiesDebugging.object_details_as_string(acc, indent, include_app=False),
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def treat_as_end_of_line(self, obj: Atspi.Accessible, offset: int) -> bool:
        """Returns true if the offset in obj should be treated as the end of the line."""

        if not self.is_content_editable_with_embedded_objects(obj):
            return False

        if not AXObject.supports_text(obj):
            return False

        if self.is_document(obj):
            return False

        if offset == AXText.get_character_count(obj):
            tokens = ["WEB: ", obj, "offset", offset, "is end of line: offset is characterCount"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        # Do not treat a literal newline char as the end of line. When there is an
        # actual newline character present, user agents should give us the right value
        # for the line at that offset. Here we are trying to figure out where asking
        # for the line at offset will give us the next line rather than the line where
        # the cursor is physically blinking.
        char = AXText.get_character_at_offset(obj, offset)[0]
        if char == "\ufffc":
            prev_rect = self._get_extents(obj, offset - 1, offset)
            this_rect = self._get_extents(obj, offset, offset + 1)
            same_line = AXUtilities.rects_are_on_same_line(prev_rect, this_rect)
            tokens = [
                "WEB: ",
                obj,
                "offset",
                offset,
                "is [obj]. Same line: ",
                same_line,
                "Is end of line: ",
                not same_line,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return not same_line

        return False

    @staticmethod
    @contextmanager
    def _hypertext_content_building_scope() -> Iterator[None]:
        """Caches the AT-SPI reads made while assembling line contents, until the scope ends."""

        with ax_cache_manager.stable_tree_scope():
            yield

    def get_line_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        self._cache.clear_reading_position_eligibility("web line contents")
        with self._hypertext_content_building_scope():
            rv = self._get_line_contents_at_offset(
                obj, offset, layout_mode=layout_mode, use_cache=use_cache
            )
        self._cache.clear_reading_position_eligibility("web line contents")
        return rv

    def _get_line_contents_at_offset(
        self,
        obj: Atspi.Accessible,
        offset: int,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        tokens = ["WEB: _get_line_contents_at_offset for", obj, "at offset", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not obj:
            return []

        if AXObject.is_dead(obj):
            msg = "ERROR: Cannot get line contents at offset for dead object."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return []

        offset = max(0, offset)
        if (
            AXUtilities.is_tool_bar(obj) or AXUtilities.is_menu_bar(obj)
        ) and not self._treat_object_as_whole(obj):
            child = AXUtilities.find_child_at_offset(obj, offset)
            if child:
                obj = child
                offset = 0

        if use_cache:
            cached = self._cache.get_content(self._cache.LINE_CONTENTS)
            if (
                cached
                and self.find_object_in_contents(obj, offset, cached, use_cache=True, is_line=True)
                != -1
            ):
                self._debug_contents_info(obj, offset, cached, contents_msg="Line (cached)")
                return cached

        if layout_mode is None:
            layout_mode = (
                caret_navigator.get_navigator().get_layout_mode()
                or document_presenter.get_presenter().in_focus_mode(self._script.app)
            )

        # An overlaid label supplies the visual position of its associated control.
        if layout_mode and (label := AXUtilities.get_label_covering_object(obj)) is not None:
            obj, offset = label, 0

        granularity = Atspi.TextGranularity.LINE
        objects = self._get_contents_for_obj(obj, offset, granularity)
        if not layout_mode:
            if use_cache:
                self._cache.set_content(self._cache.LINE_CONTENTS, objects)

            self._debug_contents_info(obj, offset, objects, contents_msg="Line (not layout mode)")
            return objects

        if not (objects and objects[0]):
            tokens = ["WEB: Error. No objects found for", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return []

        if offset > 0 and (
            self.treat_as_end_of_line(obj, offset)
            or AXUtilities.is_whitespace_at_end_of_line(obj, offset)
        ):
            rect = self._get_extents(obj, offset - 1, offset)
            # The preceding character can be an embedded object spanning multiple
            # lines; when it is, the character at offset identifies this line.
            end_rect = self._get_extents(obj, offset, offset + 1)
            if 0 < end_rect.height * 2 <= rect.height:
                rect = end_rect
        else:
            rect = self._get_extents(obj, offset, offset + 1)

        @cache
        def _edge_rect(
            item: tuple[Atspi.Accessible, int, int, str], *, at_start: bool
        ) -> Atspi.Rect:
            # A range can span several lines. To check whether two text runs share a line,
            # compare the last non-whitespace character of the earlier run with the first
            # character of the later run.
            acc, start, end, string = item
            text = string.rstrip()
            if text and end > start and self.treat_as_text_object(acc):
                offset = start if at_start else min(end, start + len(text)) - 1
                return AXText.get_character_rect(acc, offset)
            return get_extents(acc, start, end)

        def _include(x: tuple[Atspi.Accessible, int, int, str], *, on_left: bool) -> bool:
            if x in seen:
                return False

            x_obj, x_start, x_end, _x_string = x

            if (label := AXUtilities.get_label_covering_object(x_obj)) is not None:
                return any(
                    item in seen or _include(item, on_left=on_left)
                    for item in self._get_contents_for_obj(label, 0, Atspi.TextGranularity.LINE)
                )

            # A lone newline after the last inline object ends the assembled line.
            # After a block element it starts a blank line instead.
            if (
                _x_string == "\n"
                and objects
                and x_start == AXHypertext.get_link_end_offset(objects[-1][0])
                and AXUtilities.is_ancestor(objects[-1][0], x_obj)
                and AXUtilities.is_inline_element(objects[-1][0])
            ):
                return True

            x_rect = _edge_rect(x, at_start=not on_left)

            if x_obj == obj:
                # Preserve explicit line breaks even when their bounds overlap the next line.
                first_obj, first_start, _, _ = objects[0]
                last_obj, _, last_end, last_string = objects[-1]
                if (first_obj == x_obj and x_end == first_start and _x_string.endswith("\n")) or (
                    last_obj == x_obj and x_start == last_end and last_string.endswith("\n")
                ):
                    return False

                return AXUtilities.rects_are_on_same_line(rect, x_rect, inline_flow=True)

            x_obj_block = AXUtilities.get_nearest_block_ancestor(x_obj)
            same_line = AXUtilities.rects_are_on_same_line(rect, x_rect, inline_flow=True)
            if obj_block != x_obj_block or not same_line:
                # A focusable tab-order control that is hidden but still holds its place (an
                # off-screen or clipped dropdown toggle) is an inline sibling; keep it on the
                # line when its parent shares obj's block. Non-focusable hidden content (e.g.
                # off-screen labels) is left out.
                x_obj_parent = AXObject.get_parent(x_obj)
                if (
                    x_obj_parent is not None
                    and AXUtilities.is_focusable(x_obj)
                    and AXUtilities.get_nearest_block_ancestor(x_obj_parent) == obj_block
                    and AXUtilities.object_is_outside_parent(x_obj)
                ):
                    return True

            if obj_block == x_obj_block:
                if not same_line:
                    return False
                # Coinciding starts are stacked (skip links) unless one contains the other.
                start_rect = _edge_rect(x, at_start=True) if on_left else x_rect
                if abs(rect.x - start_rect.x) <= 1 and abs(rect.y - start_rect.y) <= 1:
                    return AXUtilities.get_common_ancestor(obj, x_obj) in (obj, x_obj)
                # A tall image can vertically overlap text on the line below it; a text run joins
                # this line only if it also shares the line with text already on it, not merely
                # with the image (e.g. an icon beside a name must not pull in the description).
                if _x_string.strip():
                    for item in objects:
                        if item[3].strip():
                            e_rect = _edge_rect(item, at_start=on_left)
                            return AXUtilities.rects_are_on_same_line(
                                e_rect, x_rect, inline_flow=True
                            )
                return True

            reason = None
            if (obj_row := get_table_row(obj_block)) is None:
                reason = "different block ancestor"
            elif obj_row != get_table_row(x_obj_block):
                reason = "different table row"

            if reason:
                tokens = ["WEB: Excluding", x_obj, "from line contents:", reason]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return False

            # A clipped element is not laid out where its text appears, so its position cannot
            # be used to split the row it belongs to.
            if AXUtilities.clips_its_own_text(obj) or AXUtilities.clips_its_own_text(x_obj):
                return True

            return AXUtilities.rects_are_on_same_line(rect, x_rect, inline_flow=False)

        obj_block = AXUtilities.get_nearest_block_ancestor(obj)
        get_extents = cache(self._get_extents)
        get_table_row = cache(AXUtilities.get_nearest_table_row)
        seen = set(objects)

        first_obj, first_start, first_end, _first_string = objects[0]
        if rect.width == 0 and rect.height == 0:
            rect = self._get_extents(first_obj, first_start, first_end)

        last_obj, last_start, last_end, _last_string = objects[-1]
        if AXUtilities.is_math(last_obj):
            last_obj, last_end = self.get_last_reading_position(last_obj)
            last_end += 1

        document = self.get_document_for_object(obj)
        prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
            first_obj, first_start, self._caret_policy
        )
        next_obj, next_offset = AXUtilities.find_next_reading_position(
            last_obj, max(last_end - 1, last_start), self._caret_policy
        )

        # Check for things on the same line to the left of this object.
        while prev_obj and self.get_document_for_object(prev_obj) == document:
            on_left = self._get_contents_for_obj(prev_obj, prev_offset, granularity)
            on_left = [item for item in on_left if _include(item, on_left=True)]
            if not on_left:
                break

            objects[0:0] = on_left
            seen.update(on_left)
            first_obj, first_start = objects[0][0], objects[0][1]
            prev_obj, prev_offset = AXUtilities.find_previous_reading_position(
                first_obj, first_start, self._caret_policy
            )

        # Check for things on the same line to the right of this object.
        while next_obj and self.get_document_for_object(next_obj) == document:
            on_right = self._get_contents_for_obj(next_obj, next_offset, granularity)
            on_right = [item for item in on_right if _include(item, on_left=False)]
            if not on_right:
                break

            objects.extend(on_right)
            seen.update(on_right)
            last_obj, last_start, last_end = objects[-1][0], objects[-1][1], objects[-1][2]
            if AXUtilities.is_math(last_obj):
                last_obj, last_end = self.get_last_reading_position(last_obj)
                last_end += 1

            next_obj, next_offset = AXUtilities.find_next_reading_position(
                last_obj, max(last_end - 1, last_start), self._caret_policy
            )

        if use_cache:
            self._cache.set_content(self._cache.LINE_CONTENTS, objects)

        self._debug_contents_info(obj, offset, objects, contents_msg="Line (layout mode)")
        return objects

    def get_previous_line_contents(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the previous line."""

        with self._hypertext_content_building_scope():
            return self._get_previous_line_contents(
                obj, offset, layout_mode=layout_mode, use_cache=use_cache
            )

    def _get_previous_line_contents(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the previous line."""

        if obj is None:
            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)

        tokens = ["WEB: Current reading position: ", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not AXObject.is_valid(obj):
            tokens = ["WEB: Object at the reading position", obj, "is not valid. Clearing cache."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self.clear_cached_objects()

            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)
            tokens = ["WEB: Reading position after clearing cache: ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        line = self.get_line_contents_at_offset(
            obj, offset, layout_mode=layout_mode, use_cache=use_cache
        )
        if not (line and line[0]):
            return []

        first_obj, first_offset = line[0][0], line[0][1]
        tokens = ["WEB: First reading position on line: ", first_obj, ", ", first_offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        skip_space = not speech_presenter.get_presenter().get_speak_blank_lines()
        obj, offset = self.get_previous_reading_position(
            first_obj, first_offset, skip_space=skip_space
        )
        if not obj and first_obj:
            self.clear_cached_objects()
            obj, offset = self.get_previous_reading_position(
                first_obj, first_offset, skip_space=skip_space
            )

        tokens = ["WEB: Previous reading position: ", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        contents = self.get_line_contents_at_offset(
            obj, offset, layout_mode=layout_mode, use_cache=use_cache
        )
        if not contents:
            tokens = ["WEB: Could not get line contents for ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return []

        if line == contents:
            obj, offset = self.get_previous_reading_position(obj, offset, skip_space=True)
            tokens = ["WEB: Got same line. Trying again with ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.get_line_contents_at_offset(
                obj, offset, layout_mode=layout_mode, use_cache=use_cache
            )

        if line == contents:
            start = AXHypertext.get_link_start_offset(obj)
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            if start >= 0:
                parent = AXObject.get_parent(obj)
                obj, offset = self.get_previous_reading_position(parent, start, skip_space=True)
                tokens = ["WEB: Trying again with", obj, ", ", offset]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                contents = self.get_line_contents_at_offset(
                    obj, offset, layout_mode=layout_mode, use_cache=use_cache
                )

        return contents

    def get_next_line_contents(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the next line."""

        with self._hypertext_content_building_scope():
            return self._get_next_line_contents(
                obj, offset, layout_mode=layout_mode, use_cache=use_cache
            )

    def _get_next_line_contents(
        self,
        obj: Atspi.Accessible | None = None,
        offset: int = -1,
        *,
        layout_mode: bool | None = None,
        use_cache: bool = True,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Returns a list of (obj, start, end, string) tuples for the next line."""

        if obj is None:
            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)

        tokens = ["WEB: Current reading position: ", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not AXObject.is_valid(obj):
            tokens = ["WEB: Object at the reading position", obj, "is not valid. Clearing cache."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self.clear_cached_objects()

            _root, obj, offset = focus_manager.get_manager().resolve_reading_position(self._script)
            tokens = ["WEB: Reading position after clearing cache: ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        line = self.get_line_contents_at_offset(
            obj, offset, layout_mode=layout_mode, use_cache=use_cache
        )
        if not (line and line[0]):
            return []

        last_obj, last_offset = line[-1][0], line[-1][2] - 1
        math = AXUtilities.find_ancestor_inclusive(last_obj, AXUtilities.is_math)
        if math:
            last_obj, last_offset = self.get_last_reading_position(math)

        tokens = ["WEB: Last reading position on line: ", last_obj, ", ", last_offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        skip_space = not speech_presenter.get_presenter().get_speak_blank_lines()
        obj, offset = self.get_next_reading_position(last_obj, last_offset, skip_space=skip_space)
        if not obj and last_obj:
            self.clear_cached_objects()
            obj, offset = self.get_next_reading_position(
                last_obj, last_offset, skip_space=skip_space
            )

        tokens = ["WEB: Next reading position: ", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        contents = self.get_line_contents_at_offset(
            obj, offset, layout_mode=layout_mode, use_cache=use_cache
        )
        if line == contents:
            obj, offset = self.get_next_reading_position(obj, offset, skip_space=True)
            tokens = ["WEB: Got same line. Trying again with ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            contents = self.get_line_contents_at_offset(
                obj, offset, layout_mode=layout_mode, use_cache=use_cache
            )

        if line == contents:
            end = AXHypertext.get_link_end_offset(obj)
            if end >= 0:
                parent = AXObject.get_parent(obj)
                obj, offset = self.get_next_reading_position(parent, end, skip_space=True)
                tokens = ["WEB: Trying again with", obj, ", ", offset]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                contents = self.get_line_contents_at_offset(
                    obj, offset, layout_mode=layout_mode, use_cache=use_cache
                )

        if not contents:
            tokens = ["WEB: Could not get line contents for ", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return []

        return contents

    def unrelated_labels(
        self,
        root: Atspi.Accessible | None = None,
        *,
        only_showing: bool = True,
        minimum_words: int = 3,
    ) -> list[Atspi.Accessible]:
        """Returns a list of labels in root that lack a relationship."""

        if not (root and self.in_document_content(root)):
            return super().unrelated_labels(
                root, only_showing=only_showing, minimum_words=minimum_words
            )
        return []

    def treat_as_div(self, obj: Atspi.Accessible, offset: int | None = None) -> bool:
        """Returns True if the object should be treated as a div."""

        if not (obj and self.in_document_content(obj)):
            return False

        role = AXObject.get_role(obj)
        if AXUtilities.is_description_list(obj, role):
            return False

        is_list = AXUtilities.is_list(obj, role)
        if is_list and offset is not None:
            string = AXText.get_substring(obj, offset, offset + 1)
            if string and string != "\ufffc":
                return True

        namespace = self._cache.TREAT_AS_DIV
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        if AXUtilities.is_panel(obj, role) and not AXObject.get_child_count(obj):
            return True

        rv = is_list and next(AXObject.iter_children(obj, AXUtilities.is_list_item), None) is None
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def filter_contents_for_presentation(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        *,
        infer_labels: bool = False,
    ) -> list[tuple[Atspi.Accessible, int, int, str]]:
        """Filters contents for presentation, removing objects that should not be included."""

        # TODO - JD: Is this still needed?

        inferred_labels: set[tuple[Atspi.Accessible, str]] | None = None

        def _include(x: tuple[Atspi.Accessible, int, int, str]) -> bool:
            nonlocal inferred_labels

            obj, _start, _end, string = x
            if not obj:
                return False
            if AXObject.is_dead(obj):
                return False

            namespace = self._cache.SHOULD_FILTER
            cached = self._cache.get_for_object(namespace, obj)
            if cached is not ax_cache_manager.MISSING:
                return cached

            text = string or AXObject.get_name(obj)
            rv = True
            # TODO - JD: Audit this to see if they are now redundant.
            reason = None
            if not text and (self.is_text_block_element(obj) or self.is_link(obj)):
                reason = "empty text block or link"
            elif self.is_content_editable_with_embedded_objects(obj) and not string.strip():
                reason = "empty editable host"
            elif self._is_empty_anchor(obj):
                reason = "empty anchor"
            elif not text and AXUtilities.has_no_size(obj):
                reason = "sizeless and nameless"
            elif self._is_off_screen_label(obj):
                reason = "off-screen label"
            elif self._is_useless_image(obj):
                reason = "useless image"
            elif AXUtilities.is_error_for_contents(obj, contents):
                reason = "error for contents"
            elif self._is_labelling_contents(obj, contents):
                reason = "labels other contents"
            elif AXUtilities.is_table_row(obj):
                rv = AXUtilities.is_focused(obj) or AXUtilities.has_explicit_name(obj)
            else:
                if inferred_labels is None:
                    inferred_labels = self._get_inferred_labels(contents, infer_labels=infer_labels)
                if inferred_labels and (obj, string.strip()) in inferred_labels:
                    rv = False

            if reason:
                tokens = ["WEB: Excluding", obj, "from presentation:", reason]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False

            self._cache.set_for_object(namespace, obj, rv)
            return rv

        if len(contents) == 1:
            return contents

        rv = list(filter(_include, contents))
        self._cache.clear_namespace(self._cache.SHOULD_FILTER, "web filter complete")
        return rv

    def _has_grid_descendant(self, obj: Atspi.Accessible) -> bool:
        if not obj:
            return False

        namespace = self._cache.HAS_GRID_DESCENDANT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        document = self.active_document()
        if obj != document and not self._has_grid_descendant(document):
            rv = False
        else:
            rv = bool(AXUtilities.find_all_grids(obj))

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def should_read_full_row(
        self,
        obj: Atspi.Accessible,
        previous_object: Atspi.Accessible | None = None,
    ) -> bool:
        if not (obj and self.in_document_content(obj)):
            return super().should_read_full_row(obj, previous_object)

        if not super().should_read_full_row(obj, previous_object):
            return False

        if input_event_manager.get_manager().last_event_was_tab_navigation():
            return True

        if AXUtilities.is_grid_descendant(obj) or AXUtilities.is_tree_or_tree_table_descendant(obj):
            return not document_presenter.get_presenter().in_focus_mode(self._script.app)

        if input_event_manager.get_manager().last_event_was_line_navigation():
            return False

        return not input_event_manager.get_manager().last_event_was_mouse_button()

    def _check_element_line_pattern(self, obj: Atspi.Accessible) -> None:
        """Checks if element lines are single words or single chars, caching both results."""

        if not (obj and self.in_document_content(obj)) or self.is_document(obj):
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        if AXUtilities.has_non_inline_children(obj):
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        n_chars = AXText.get_character_count(obj)
        if not n_chars or not self.treat_as_text_object(obj):
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        # If we have a series of embedded object characters, there's a reasonable chance
        # they'll look like the one-word/char-per-line CSSified text we're trying to detect.
        # We don't want that false positive. By the same token, the one-word/char-per-line
        # CSSified text we're trying to detect can have embedded object characters. So
        # if we have more than 30% EOCs, don't use this workaround. (The 30% is based on
        # testing with problematic text.)
        string = AXText.get_all_text(obj, n_chars)
        if string.count("\ufffc") / n_chars > 0.3:
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        # An actual newline is a genuine hard line break (e.g. from a br element) whose
        # per-line structure must be honored. The CSSed-into-brokenness text we are trying
        # to detect is given to us a word/char at a time without any real line breaks.
        if "\n" in string:
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        # Note: We cannot check for the editable-text interface, because Gecko
        # seems to be exposing that for non-editable things. Thanks Gecko.
        is_editable = AXUtilities.is_editable(obj) or AXUtilities.is_text_input(obj)
        if is_editable:
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, False)
            self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, False)
            return

        # Check for single-char lines.
        is_single_chars = True
        for i, char in enumerate(string):
            if char.isspace() or char in ["\ufffc", "\ufffd"]:
                continue
            line_string = AXText.get_line_at_offset(obj, i)[0]
            if len(line_string.strip()) > 1:
                is_single_chars = False
                break

        # Check for single-word lines (also requires not being code).
        is_single_words = False
        if not AXUtilities.is_code(obj):
            tokens = list(filter(None, re.split(r"[\s\ufffc]", string)))
            if len(tokens) > 1:
                is_single_words = True
                i = 0
                while i < n_chars:
                    line_string, _start, end = AXText.get_line_at_offset(obj, i)
                    if len(line_string.split()) != 1:
                        is_single_words = False
                        break
                    i = max(i + 1, end)

        # A tall, narrow column is CSSed brokenness; a wider-than-tall element merely wrapped.
        # An element shorter than its own text is clipping it, so its shape proves nothing.
        if is_single_chars or is_single_words:
            rect = AXComponent.get_rect(obj)
            if rect.width > rect.height and not AXUtilities.clips_its_own_text(obj):
                is_single_chars = False
                is_single_words = False

        self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_CHARS, obj, is_single_chars)
        self._cache.set_for_object(self._cache.LINES_ARE_SINGLE_WORDS, obj, is_single_words)

    def _element_lines_are_single_words(self, obj: Atspi.Accessible) -> bool:
        """Returns True if each line of obj's text contains a single word."""

        namespace = self._cache.LINES_ARE_SINGLE_WORDS
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        self._check_element_line_pattern(obj)
        return self._cache.get_for_object(namespace, obj, False)

    def _element_lines_are_single_chars(self, obj: Atspi.Accessible) -> bool:
        """Returns True if each line of obj's text contains a single character."""

        namespace = self._cache.LINES_ARE_SINGLE_CHARS
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        self._check_element_line_pattern(obj)
        return self._cache.get_for_object(namespace, obj, False)

    def _is_off_screen_label(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.IS_OFF_SCREEN_LABEL
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        labelled_objects = AXUtilities.get_is_label_for(obj)
        if AXUtilities.label_is_ancestor_of_labelled(obj, labelled_objects):
            return False

        rv = False
        if labelled_objects:
            end = max(1, AXText.get_character_count(obj))
            rect = AXText.get_range_rect(obj, 0, end)
            box = AXComponent.get_rect(obj)
            box_is_collapsed = box.width <= 1 and box.height <= 1
            if rect.x < 0 or rect.y < 0 or box_is_collapsed:
                rv = True

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _get_inferred_labels(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        *,
        infer_labels: bool,
    ) -> set[tuple[Atspi.Accessible, str]]:
        """Returns the sources and text of inferred labels to exclude from contents."""

        labels: set[tuple[Atspi.Accessible, str]] = set()
        for obj in dict.fromkeys(item[0] for item in contents):
            if not self._should_infer_label_for(obj):
                continue
            if not infer_labels and AXObject.get_role(obj) not in (
                Atspi.Role.RADIO_BUTTON,
                Atspi.Role.CHECK_BOX,
            ):
                continue
            label, sources = self.infer_label_for(obj)
            if label:
                labels.update((source, label.strip()) for source in sources)
        return labels

    def _is_labelling_contents(
        self,
        obj: Atspi.Accessible,
        contents: list[tuple[Atspi.Accessible, int, int, str]] | None = None,
    ) -> bool:
        if AXUtilities.is_widget(obj):
            return False

        if AXUtilities.is_heading(obj) or AXUtilities.is_caption(obj):
            return False

        targets = AXUtilities.get_is_label_for(obj)
        if not contents:
            if targets:
                return True
            return AXUtilities.is_label_or_caption_descendant(obj)

        for acc, _start, _end, _string in contents:
            if acc in targets:
                return True

        if not self.is_text_block_element(obj):
            return False

        if not AXUtilities.is_label_or_caption_descendant(obj):
            return False

        for acc, _start, _end, _string in contents:
            if not AXUtilities.is_label_or_caption_descendant(acc):
                continue
            if self.is_text_block_element(acc):
                continue

            if AXUtilities.is_label_or_caption(AXUtilities.get_common_ancestor(acc, obj)):
                return True

        return False

    def _is_empty_anchor(self, obj: Atspi.Accessible) -> bool:
        return AXUtilities.is_anchor(obj) and not self.treat_as_text_object(obj)

    def is_browser_ui_alert(self, obj: Atspi.Accessible) -> bool:
        """Returns true if obj is an alert outside of document content."""

        if not AXUtilities.is_alert(obj):
            return False

        return not self.in_document_content(obj)

    def is_clickable_element(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.IS_CLICKABLE_ELEMENT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        if AXUtilities.label_is_ancestor_of_labelled(obj, AXUtilities.get_is_label_for(obj)):
            return False

        if self._has_grid_descendant(obj):
            tokens = ["WEB:", obj, "is not clickable: has grid descendant"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        rv = False
        if not document_presenter.get_presenter().is_focus_mode_widget(self._script, obj):
            if not AXUtilities.is_focusable(obj):
                rv = AXUtilities.has_action(obj, "click")
            else:
                rv = AXUtilities.has_action(obj, "click-ancestor")

        if rv and not AXObject.get_name(obj) and AXObject.supports_text(obj):
            text = AXText.get_all_text(obj)
            if not text.replace("\ufffc", ""):
                tokens = ["WEB:", obj, "is not clickable: its text is just EOCs"]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                rv = False
            elif not text.strip():
                rv = not (AXUtilities.is_static(obj) or AXUtilities.is_link(obj))

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _is_fake_placeholder_for_entry(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj) and AXObject.get_parent(obj)):
            return False

        if AXUtilities.is_editable(obj):
            return False

        if not AXUtilities.is_entry_descendant(obj):
            return False

        entry_name = AXObject.get_name(AXUtilities.find_ancestor(obj, AXUtilities.is_entry))
        if not entry_name:
            return False

        def matches_name(x: Atspi.Accessible) -> bool:
            return AXText.get_all_text(x).strip() == entry_name

        roles = [Atspi.Role.SECTION, Atspi.Role.STATIC]
        if AXObject.get_role(obj) in roles and matches_name(obj):
            return True

        return AXUtilities.get_descendant_with_role(obj, roles, matches_name) is not None

    def is_link(self, obj: Atspi.Accessible) -> bool:
        if not obj:
            return False

        namespace = self._cache.IS_LINK
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = AXUtilities.is_link(obj) and not AXUtilities.is_anchor(obj)
        if not rv and AXUtilities.is_static(obj):
            parent = AXObject.get_parent(obj)
            rv = AXUtilities.is_link(parent) and AXObject.has_same_non_empty_name(obj, parent)

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def has_useless_canvas_descendant(self, obj: Atspi.Accessible) -> bool:
        """Returns true if obj has a canvas descendant which lacks fallback content."""

        return len(AXUtilities.find_all_canvases(obj, self._is_useless_image)) > 0

    def _is_non_navigable_embedded_document(self, obj: Atspi.Accessible) -> bool:
        if self.is_document(obj) and self.get_document_for_object(obj):
            return "doubleclick" in AXObject.get_name(obj)
        return False

    def _is_redundant_svg(self, obj: Atspi.Accessible) -> bool:
        if not AXUtilities.is_svg(obj):
            return False
        parent = AXObject.get_parent(obj)
        child_count = AXObject.get_child_count(parent)
        if child_count == 1:
            return False

        namespace = self._cache.IS_REDUNDANT_SVG
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = False
        children = list(AXObject.iter_children(parent, AXUtilities.is_svg))
        if len(children) == child_count:
            sorted_children = AXUtilities.sort_objects_by_size(children)
            if obj != sorted_children[-1]:
                obj_extents = AXComponent.get_rect(obj)
                largest_extents = AXComponent.get_rect(sorted_children[-1])
                intersection = AXUtilities.get_rect_intersection(obj_extents, largest_extents)
                rv = intersection == obj_extents

        rv = bool(rv)
        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _is_useless_image(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.IS_USELESS_IMAGE
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = AXUtilities.is_image_or_canvas(obj) or AXUtilities.is_svg(obj)
        if rv and (AXObject.get_name(obj) or AXObject.get_description(obj)):
            rv = False
        has_explicit_name = rv and AXUtilities.has_explicit_name(obj)
        if rv and not has_explicit_name and self.is_clickable_element(obj):
            rv = False
        if rv and AXUtilities.is_focusable(obj):
            rv = False
        if rv and not has_explicit_name:
            parent = AXObject.get_parent(obj)
            if AXUtilities.is_link(parent):
                uri = AXHypertext.get_link_uri(parent)
                if uri and not uri.startswith("javascript") and not AXObject.get_name(parent):
                    rv = False
        if rv and AXObject.supports_image(obj):
            if AXObject.get_image_description(obj):
                rv = False
            elif not has_explicit_name and not self._is_redundant_svg(obj):
                width, height = AXObject.get_image_size(obj)
                if width > 25 and height > 25:
                    rv = False
        if rv and AXObject.supports_text(obj):
            rv = not self.treat_as_text_object(obj)
        if rv:
            child_count = AXObject.get_child_count(obj)
            for i in range(min(child_count, 50)):
                if not self._is_useless_image(AXObject.get_child(obj, i, child_count)):
                    rv = False
                    break

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _is_useless_empty_element(self, obj: Atspi.Accessible) -> bool:
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.IS_USELESS_EMPTY_ELEMENT
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        role = AXObject.get_role(obj)
        reason = None
        if role not in self._POSSIBLY_USELESS_EMPTY_ROLES and not AXUtilities.is_aria_alert(obj):
            reason = "ineligible role"
        elif AXUtilities.is_focusable(obj):
            reason = "focusable"
        elif AXUtilities.is_editable(obj):
            reason = "editable"
        elif AXUtilities.has_valid_name(obj):
            reason = "has valid name"
        elif AXObject.get_description(obj):
            reason = "has description"
        elif AXObject.get_child_count(obj):
            reason = "has children"
        elif (char_count := AXText.get_character_count(obj)) and (
            char_count > len(name := AXObject.get_name(obj))
            or AXText.get_all_text(obj, char_count) != name
        ):
            reason = "has text content"

        if reason:
            tokens = ["WEB:", obj, "is not a useless empty element:", reason]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif AXObject.supports_action(obj):
            names = AXUtilities.get_action_names(obj)
            ignore = ["click-ancestor", "show-context-menu", "do-default"]
            names = list(filter(lambda x: x not in ignore, names))
            rv = not names
        else:
            rv = True

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def infer_label_for(self, obj: Atspi.Accessible) -> tuple[str | None, list[Atspi.Accessible]]:
        """Attempts to infer the text serving as the functional label for obj."""

        if not self._should_infer_label_for(obj):
            return None, []

        namespace = self._cache.INFERRED_LABEL
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            label, sources = cached
            return label, list(sources)

        label, sources = self._script.get_label_inference().infer(obj, focused_only=False)
        self._cache.set_for_object(namespace, obj, (label, list(sources)))
        return label, sources

    def _should_infer_label_for(self, obj: Atspi.Accessible) -> bool:
        if not self.in_document_content():
            return False

        namespace = self._cache.SHOULD_INFER_LABEL_FOR
        cached = self._cache.get_for_object(namespace, obj)
        rv = None if cached is ax_cache_manager.MISSING else cached
        if rv and not caret_navigator.get_navigator().last_input_event_was_navigation_command():
            return not focus_manager.get_manager().in_say_all()
        if rv is False:
            return rv

        if AXUtilities.is_embedded_descendant(obj):
            self._cache.set_for_object(namespace, obj, False)
            return False

        role = AXObject.get_role(obj)
        if AXObject.get_name(obj) or AXUtilities.has_role_from_aria(obj):
            rv = False
        elif not rv:
            rv = role in self._INFER_LABEL_ROLES and not AXUtilities.get_displayed_label(obj)

        self._cache.set_for_object(namespace, obj, rv)
        if (
            caret_navigator.get_navigator().last_input_event_was_navigation_command()
            and role not in [Atspi.Role.RADIO_BUTTON, Atspi.Role.CHECK_BOX]
        ):
            return False

        return rv

    def event_is_browser_ui_page_switch(self, event: Atspi.Event) -> bool:
        """Returns true if event is a browser UI page switch event."""

        # TODO - JD: Move into AXUtilities.

        selection = ["object:selection-changed", "object:state-changed:selected"]
        if event.type not in selection:
            return False

        if not AXUtilities.is_page_tab_list_related(event.source):
            return False

        if self.in_document_content(event.source):
            return False

        return self.in_document_content(focus_manager.get_manager().get_locus_of_focus())

    def event_is_from_locus_of_focus_document(self, event: Atspi.Event) -> bool:
        """Returns true if event comes from the document of the locus of focus."""

        if focus_manager.get_manager().focus_is_active_window():
            focus = self.active_document()
            source = self.get_top_level_document_for_object(event.source)
        else:
            focus = self.get_document_for_object(focus_manager.get_manager().get_locus_of_focus())
            source = self.get_document_for_object(event.source)

        tokens = ["WEB: Event doc:", source, ". Focus doc:", focus, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if not (source and focus):
            return False

        if source == focus:
            return True

        if not AXObject.is_valid(focus) and AXObject.is_valid(source):
            if self.active_document() == source:
                msg = "WEB: Treating active doc as locusOfFocus doc"
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                return True

        return False

    def event_is_irrelevant_selection_changed_event(self, event: Atspi.Event) -> bool:
        """Returns true if event is an irrelevant selection changed event."""

        # TODO - JD: This should be in AXEventUtilities.
        if event.type != "object:selection-changed":
            return False

        focus = focus_manager.get_manager().get_locus_of_focus()
        if not focus:
            msg = "WEB: Selection changed event is relevant (no locusOfFocus)"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False
        if event.source == focus:
            msg = "WEB: Selection changed event is relevant (is locusOfFocus)"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False
        if AXUtilities.find_ancestor(focus, lambda x: x == event.source):
            msg = "WEB: Selection changed event is relevant (ancestor of locusOfFocus)"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        # There may be other roles where we need to do this. For now, solve the known one.
        if AXUtilities.is_page_tab_list(event.source):
            if debug.debugLevel <= debug.LEVEL_INFO:
                tokens = [
                    "WEB: Selection changed event is irrelevant (unrelated",
                    AXObject.get_role_name(event.source),
                    ")",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        msg = "WEB: Selection changed event is relevant (no reason found to ignore it)"
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return False

    def caret_moved_to_same_page_fragment(
        self, event: Atspi.Event | None, old_focus: Atspi.Accessible | None = None
    ) -> bool:
        """Returns true if the caret moved to a same-page fragment."""

        if not (event and event.type.startswith("object:text-caret-moved")):
            return False

        if AXUtilities.is_editable(event.source):
            return False

        document = self.active_document()
        fragment = AXUtilities.get_document_uri_fragment(document)
        if not fragment:
            return False

        source_id = AXObject.get_attribute(event.source, "id")
        if source_id and fragment == source_id:
            return True

        old_focus = old_focus or focus_manager.get_manager().get_locus_of_focus()
        if self.is_link(old_focus):
            link = old_focus
        else:
            link = AXUtilities.find_ancestor(old_focus, self.is_link)

        return link is not None and AXHypertext.get_link_uri(link) == AXUtilities.get_uri(document)

    def is_child_of_current_fragment(self, obj: Atspi.Accessible) -> bool:
        """Returns true if obj is a child of the current document fragment."""

        fragment = AXUtilities.get_document_uri_fragment(self.active_document())
        if not fragment:
            return False

        def is_same_fragment(x: Atspi.Accessible) -> bool:
            return AXObject.get_attribute(x, "id") == fragment

        return AXUtilities.find_ancestor(obj, is_same_fragment) is not None

    def focus_entered_content_editable(
        self,
        old_focus: Atspi.Accessible | None,
        new_focus: Atspi.Accessible,
    ) -> bool:
        """Returns True if focus entered content editable."""

        if old_focus == new_focus:
            return False
        if not AXUtilities.is_editable(new_focus):
            return False

        container = AXUtilities.find_outermost_ancestor_inclusive(
            AXObject.get_parent(new_focus), AXUtilities.is_editable
        )
        return not AXUtilities.is_ancestor(old_focus, container or new_focus, inclusive=True)

    def is_content_editable_with_embedded_objects(self, obj: Atspi.Accessible) -> bool:
        """Returns true if obj is content editable with embedded objects."""

        # TODO - JD: Revisit all the cases this function is used and white editablility is not
        # enough of a check.
        if not (obj and self.in_document_content(obj)):
            return False

        namespace = self._cache.IS_CONTENT_EDITABLE_WITH_EMBEDDED_OBJECTS
        cached = self._cache.get_for_object(namespace, obj)
        if cached is not ax_cache_manager.MISSING:
            return cached

        rv = False

        def has_text_block_role(x: Atspi.Accessible) -> bool:
            return (
                AXUtilities.is_text_block(x)
                and not self._is_fake_placeholder_for_entry(x)
                and AXUtilities.is_web_element(x)
            )

        if AXUtilities.is_text_input(obj):
            rv = False
        elif AXUtilities.is_multi_line_entry(obj):
            roles = list(AXUtilities.get_text_block_roles())
            rv = AXUtilities.get_descendant_with_role(obj, roles, has_text_block_role) is not None
        elif AXUtilities.is_editable(obj):
            rv = has_text_block_role(obj) or self.is_link(obj)
        elif not self.is_document(obj):
            document = self.get_document_for_object(obj)
            if document:
                rv = self.is_content_editable_with_embedded_objects(document)

        self._cache.set_for_object(namespace, obj, rv)
        return rv

    def _can_contain_reading_position(self, obj: Atspi.Accessible) -> bool:
        """Returns whether obj can contain Orca's reading position."""

        rv = self._cache.get_reading_position_eligibility(obj)
        if rv is not None:
            return rv

        if obj is None:
            return False
        if AXObject.is_dead(obj):
            msg = "WEB: Dead object cannot contain a reading position"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False
        if not AXObject.is_valid(obj):
            tokens = ["WEB: Invalid object cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False
        if not AXUtilities.is_web_element(obj):
            tokens = ["WEB: Non-element cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return False

        start_time = time.monotonic()
        rv = None
        if AXUtilities.is_focusable(obj):
            tokens = ["WEB: Focusable object can contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = True
        elif AXUtilities.is_editable(obj):
            tokens = ["WEB: Editable object can contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = True
        elif AXUtilities.is_landmark(obj, role := AXObject.get_role(obj)):
            tokens = ["WEB: Landmark can contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = True
        elif AXUtilities.is_table_related(obj, role, include_caption=True):
            tokens = ["WEB: Table-related object can contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = True
        elif AXUtilities.is_tool_tip(obj, role):
            tokens = ["WEB: Non-focusable tooltip cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif self._is_useless_empty_element(obj):
            tokens = ["WEB: Useless empty element cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif self._is_off_screen_label(obj):
            tokens = ["WEB: Off-screen label cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif self._is_useless_image(obj):
            tokens = ["WEB: Useless image cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif self._is_empty_anchor(obj):
            tokens = ["WEB: Empty anchor cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif self._is_fake_placeholder_for_entry(obj):
            tokens = ["WEB: Fake placeholder for entry cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        elif AXUtilities.is_presentational_child(obj):
            tokens = ["WEB: Presentational child cannot contain a reading position", obj]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = False
        else:
            tokens = ["WEB: ", obj, "can contain a reading position."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = True

        self._cache.set_reading_position_eligibility(obj, eligible=rv)
        tokens = [
            "INFO: _can_contain_reading_position took",
            round(time.monotonic() - start_time, 4),
            "s",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return rv

    def handle_event_for_removed_child(self, event: Atspi.Event) -> bool:
        """Attempts to recover when the current object has been removed from the document."""

        manager = focus_manager.get_manager()
        focus = manager.get_locus_of_focus()
        removed_child = event.any_data
        if removed_child == focus:
            msg = "WEB: Removed child is locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        elif AXUtilities.find_ancestor(focus, lambda x: x == removed_child):
            msg = "WEB: Removed child is ancestor of locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        else:
            msg = "WEB: Removed child is not locus of focus nor ancestor of locus of focus."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        obj = None
        notify = True
        focused_event = self._script.get_queued_event("object:state-changed:focused")
        if (
            focused_event
            and focused_event.detail1
            and focused_event.source != focus
            and AXUtilities.is_focused(focused_event.source)
            and self.get_top_level_document_for_object(focused_event.source)
            == self.get_top_level_document_for_object(event.source)
        ):
            obj = focused_event.source

        if (
            obj in (None, event.source)
            and input_event_manager.get_manager().last_event_was_caret_navigation()
        ):
            state_set = AXObject.get_state_set(event.source)
            if AXUtilities.is_editable(event.source, state_set) and AXUtilities.is_focused(
                event.source, state_set
            ):
                obj = event.source
                notify = False

        if obj is not None:
            tokens = ["WEB: Recovering removed focus using focused object", obj, "notify:", notify]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            manager.set_locus_of_focus(event, obj, notify_script=notify)
            return True

        if event.detail1 == -1:
            msg = "WEB: Event detail1 is useless."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        offset = -1
        child_count = AXObject.get_child_count(event.source)
        if 0 <= event.detail1 < child_count:
            # The replacement can already have received focus before we handle the removal.
            replacement = AXObject.get_child(event.source, event.detail1, child_count)
            if replacement is not None and AXUtilities.is_focused(replacement):
                manager.set_locus_of_focus(event, replacement)
                return True

        if input_event_manager.get_manager().last_event_was_up():
            if event.detail1 >= child_count:
                msg = "WEB: Last child removed. Getting new location from end of parent."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                obj, offset = self.get_previous_reading_position(event.source, -1)
            elif 0 <= event.detail1 - 1 < child_count:
                child = AXObject.get_child(event.source, event.detail1 - 1, child_count)
                tokens = ["WEB: Getting new location from end of previous child", child, "."]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                obj, offset = self.get_previous_reading_position(child, -1)
            else:
                prev_obj = self.find_previous_object(event.source)
                tokens = [
                    "WEB: Getting new location from end of source's previous object",
                    prev_obj,
                    ".",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                obj, offset = self.get_previous_reading_position(prev_obj, -1)

        elif input_event_manager.get_manager().last_event_was_down():
            if event.detail1 == 0:
                msg = "WEB: First child removed. Getting new location from start of parent."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
                obj, offset = self.get_next_reading_position(event.source, -1)
            elif 0 < event.detail1 < child_count:
                child = AXObject.get_child(event.source, event.detail1, child_count)
                tokens = [
                    "WEB: Getting new location from start of child",
                    event.detail1,
                    child,
                    ".",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                obj, offset = self.get_next_reading_position(child, -1)
            else:
                next_obj = self.find_next_object(event.source)
                tokens = [
                    "WEB: Getting new location from start of source's next object",
                    next_obj,
                    ".",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                obj, offset = self.get_next_reading_position(next_obj, -1)

        else:
            notify = False
            # TODO - JD: Can we remove this? Even if it is needed, we now also clear the
            # cache in _handleEventForRemovedSelectableChild. Also, if it is needed, should
            # it be recursive?
            AXObject.clear_cache(
                event.source, recursive=False, reason="Handling event for removed child."
            )
            obj, offset = AXUtilities.find_reading_position(
                event.source, self._caret_policy, self.is_document
            )
            if obj is None:
                obj = AXUtilities.get_focused_object(event.source)

            # If what we found in the removed child's place has focus, focus really moved.
            if obj is not None and AXUtilities.is_focused(obj):
                notify = True

        if obj:
            root = self.get_top_level_document_for_object(event.source)
            if root is not None and offset >= 0:
                manager.set_locus_of_focus(
                    event, obj, notify_script=notify, caret_offset=offset, root=root
                )
            else:
                manager.set_locus_of_focus(event, obj, notify_script=notify)
                if root is not None:
                    manager.set_reading_position(self._script, obj, offset, root=root)
            return True

        tokens = ["WEB: Unable to recover reading position after child removed from", event.source]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return False

    def get_first_reading_position(
        self, obj: Atspi.Accessible, offset: int
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the first reading position at or after obj and offset."""

        self._cache.clear_reading_position_eligibility("web first reading position")
        rv = self._get_first_reading_position(obj, offset)
        self._cache.clear_reading_position_eligibility("web first reading position")
        return rv

    def _get_first_reading_position(
        self, obj: Atspi.Accessible, offset: int
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the first reading position at or after obj, offset."""

        tokens = ["WEB: Looking for first reading position for", obj, ", ", offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        role = AXObject.get_role(obj)
        if (
            role in self._LOOK_IN_CHILD_ROLES
            and (child_count := AXObject.get_child_count(obj))
            and not self.treat_as_div(obj, offset)
        ):
            first_child = AXObject.get_child(obj, 0, child_count)
            tokens = ["WEB: Will look in child", first_child, "for first reading position"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return self._get_first_reading_position(first_child, 0)

        treat_as_text = self.treat_as_text_object(obj)
        length = AXText.get_character_count(obj) if treat_as_text else None
        if length is not None and offset >= length:
            return self._get_first_reading_position_at_text_end(obj, offset, length)

        offset = max(0, offset)
        valid = (
            AXUtilities.is_valid_text_position(obj, offset, length)
            if length is not None
            else self._can_contain_reading_position(obj)
        )
        if valid:
            if not treat_as_text:
                offset = 0
            tokens = ["WEB: First reading position is", obj, ", ", offset]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return obj, offset

        if treat_as_text and self._element_lines_are_single_chars(obj):
            msg = "WEB: EOC in single-char-lines element. Returning position unchanged."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return obj, offset

        return self._get_first_reading_position_in_child(obj, offset)

    def _get_first_reading_position_at_text_end(
        self, obj: Atspi.Accessible, offset: int, length: int
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the first reading position when offset is at or past the end of obj's text."""

        if (
            self.is_content_editable_with_embedded_objects(obj)
            and input_event_manager.get_manager().last_event_was_character_navigation()
        ):
            next_obj, next_offset = self.get_next_reading_position(obj, length)
            if not next_obj:
                tokens = ["WEB: No next object found at end of contenteditable", obj]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            elif not self.is_content_editable_with_embedded_objects(next_obj):
                tokens = [
                    "WEB: Next object",
                    next_obj,
                    "found at end of contenteditable",
                    obj,
                    "is not editable",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            else:
                tokens = [
                    "WEB: First reading position at end of contenteditable",
                    obj,
                    "is the next reading position",
                    next_obj,
                    ", ",
                    next_offset,
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return next_obj, next_offset

        tokens = [
            "WEB: First reading position at end of",
            obj,
            ", ",
            offset,
            "is",
            obj,
            ", ",
            length,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return obj, length

    def _get_first_reading_position_in_child(
        self, obj: Atspi.Accessible, offset: int
    ) -> tuple[Atspi.Accessible, int]:
        """Returns the first reading position found by descending into the child at offset."""

        child = AXUtilities.find_child_at_offset(obj, offset)
        if not child:
            msg = "WEB: Child at offset is null. Returning position unchanged."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return obj, offset

        if self.is_document(obj):
            while self._is_useless_empty_element(child):
                tokens = [
                    "WEB: Child",
                    child,
                    "of",
                    obj,
                    "at offset",
                    offset,
                    "cannot contain the reading position.",
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                offset += 1
                child = AXUtilities.find_child_at_offset(obj, offset)

        if self._is_empty_anchor(child):
            next_obj, next_offset = self.get_next_reading_position(obj, offset)
            if next_obj:
                tokens = [
                    "WEB: First reading position at end of empty anchor",
                    obj,
                    "is the next reading position",
                    next_obj,
                    ", ",
                    next_offset,
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                return next_obj, next_offset

        if not self._can_contain_reading_position(child):
            tokens = [
                "WEB: Child",
                child,
                "cannot contain a reading position. Returning",
                obj,
                ", ",
                offset,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return obj, offset

        tokens = [
            "WEB: Looking in child",
            child,
            "for first reading position for",
            obj,
            ", ",
            offset,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return self._get_first_reading_position(child, 0)
