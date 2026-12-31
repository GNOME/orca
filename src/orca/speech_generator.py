# Orca
#
# Copyright 2005-2009 Sun Microsystems Inc.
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
# pylint: disable=too-many-locals
# pylint: disable=too-many-boolean-expressions
# pylint: disable=unused-argument
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-instance-attributes

"""Produces speech presentation for accessible objects."""

from __future__ import annotations

import contextlib
import itertools
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from . import (
    debug,
    extension_loader,
    generator,
    gsettings_registry,
    input_event_manager,
    math_presenter,
    messages,
    object_properties,
    presentables,
    speech_manager,
    speech_presenter,
    speechserver,
    text_attribute_manager,
)
from .acss import ACSS
from .ax_hypertext import AXHypertext
from .ax_object import AXObject
from .ax_table import AXTable
from .ax_text import AXText, AXTextAttribute
from .ax_utilities import AXUtilities
from .ax_value import AXValue
from .enums import ActivePresentationMode, PresentationReason, VoiceType
from .extension import SpokenHeading, SpokenRole
from .generator import GeneratorMode
from .speechserver import VoiceFamily

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from typing import ParamSpec, TypeVar

    from . import script
    from .extension import Extension
    from .generator_context import SpeechGeneratorContext

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


class Pause:
    """A dummy class to indicate we want to insert a pause into an
    utterance."""

    def __init__(self) -> None:
        pass

    def __str__(self) -> str:
        return "PAUSE"


if TYPE_CHECKING:
    SpeechItem = str | ACSS | Pause | list["SpeechItem"]
    _Base = generator.Generator[SpeechItem, SpeechGeneratorContext, SpeechItem]
else:
    _Base = generator.Generator

PAUSE = [Pause()]

DEFAULT = "default"
UPPERCASE = "uppercase"
HYPERLINK = "hyperlink"
SYSTEM = "system"
STATE = "state"  # Candidate for sound
VALUE = "value"  # Candidate for sound

voice_type = {
    DEFAULT: VoiceType.DEFAULT,
    UPPERCASE: VoiceType.UPPERCASE,
    HYPERLINK: VoiceType.HYPERLINK,
    SYSTEM: VoiceType.SYSTEM,
    STATE: VoiceType.SYSTEM,  # Users may prefer VoiceType.DEFAULT here
    VALUE: VoiceType.SYSTEM,  # Users may prefer VoiceType.DEFAULT here
}


_ROLES_SKIPPED_FOR_SUBSTRINGS = frozenset(
    (
        Atspi.Role.ALERT,
        Atspi.Role.DOCUMENT_FRAME,
        Atspi.Role.DOCUMENT_PRESENTATION,
        Atspi.Role.DOCUMENT_SPREADSHEET,
        Atspi.Role.DOCUMENT_TEXT,
        Atspi.Role.DOCUMENT_WEB,
    )
)

_ROLES_NOT_SPOKEN_BY_DEFAULT = frozenset(
    (
        Atspi.Role.ARTICLE,
        Atspi.Role.EXTENDED,
        Atspi.Role.FILLER,
        Atspi.Role.FOOTER,
        Atspi.Role.FORM,
        Atspi.Role.LABEL,
        Atspi.Role.MENU_ITEM,
        Atspi.Role.PARAGRAPH,
        Atspi.Role.REDUNDANT_OBJECT,
        Atspi.Role.STATIC,
        Atspi.Role.TABLE_CELL,
        Atspi.Role.UNKNOWN,
    )
)


class SpeechGenerator(_Base):
    """Produces speech presentation for accessible objects."""

    # orca-rules: private-fields - Keep this method on the class for backward compatibility.
    get_localized_role_name = _Base.get_localized_role_name

    def __init__(self, script: script.Script) -> None:
        super().__init__(script, GeneratorMode.SPEECH)
        self._leaving_count: int = 1
        self._in_flat_review: bool = False

    def _should_announce_attribute_changes(self, obj: Atspi.Accessible) -> bool:
        """Returns True if text attribute changes should be announced for obj."""

        if self._context is None or self._only_speak_displayed_text():
            return False
        mode = text_attribute_manager.TextAttributeChangeMode(
            self._context.text_attribute_change_mode,
        )
        if mode == text_attribute_manager.TextAttributeChangeMode.OFF:
            return False
        if mode == text_attribute_manager.TextAttributeChangeMode.ALWAYS:
            return True
        return AXUtilities.is_editable(obj)

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["SPEECH GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return result

        return wrapper

    def generate_speech(
        self,
        obj: Atspi.Accessible,
        context: SpeechGeneratorContext,
        *,
        role: Atspi.Role | str | None = None,
        include_context: bool = True,
    ) -> list[SpeechItem]:
        """Generates speech presentation for obj."""

        self._context = context
        rv = self.generate(obj, role=role, include_context=include_context)
        if rv and not list(filter(lambda x: not isinstance(x, Pause), rv)):
            tokens = ["SPEECH GENERATOR: Results for", obj, "are pauses only"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            rv = []
        return rv

    def get_name(self, obj: Atspi.Accessible, *, in_flat_review: bool = False) -> str:
        """Returns the generated name of obj as a string."""

        prior = self._in_flat_review
        self._in_flat_review = in_flat_review
        generated = self._generate_accessible_name(obj)
        self._in_flat_review = prior
        if generated and isinstance(text := generated[0], str):
            return text
        return ""

    def get_error_message(self, obj: Atspi.Accessible) -> str:
        """Returns the generated error message for obj as a string."""

        generated = self._generate_state_invalid(obj)
        if generated and isinstance(text := generated[0], str):
            return text
        return ""

    def _get_presentable_role(
        self, obj: Atspi.Accessible, *, role: Atspi.Role | str | None = None
    ) -> str | presentables.Role:
        if AXUtilities.is_editable_combo_box_descendant(obj, inclusive=True):
            return object_properties.ROLE_EDITABLE_COMBO_BOX

        resolved_role = self._get_resolved_role(obj)
        if AXUtilities.is_link(obj, resolved_role) and AXUtilities.is_visited(obj):
            return object_properties.ROLE_VISITED_LINK

        if role is None:
            role = resolved_role
        if (
            role in (Atspi.Role.TEXT, Atspi.Role.ENTRY)
            and self._context is not None
            and self._context.verbose
            and AXUtilities.is_multi_line(obj)
        ):
            if role == Atspi.Role.ENTRY:
                return object_properties.ROLE_MULTI_LINE_ENTRY
            return object_properties.ROLE_MULTI_LINE_TEXT

        return super()._get_presentable_role(obj, role=role)

    @contextlib.contextmanager
    def flat_review_text(self) -> Iterator[None]:
        """Keep the text for navigation when generating speech for flat review."""

        prior = self._render
        in_flat_review = self._in_flat_review
        self._render = presentables.ReviewText.render
        self._in_flat_review = True
        try:
            yield
        finally:
            self._render = prior
            self._in_flat_review = in_flat_review

    def get_role_name(self, obj: Atspi.Accessible) -> str:
        """Returns the generated rolename of obj as a string."""

        generated = self._generate_accessible_role(obj)
        if generated and isinstance(text := generated[0], str):
            return text

        return ""

    def generate_window_title(
        self,
        obj: Atspi.Accessible,
        context: SpeechGeneratorContext,
    ) -> list[presentables.MessageText]:
        """Returns the window title, leaving roles and counts for each output to render."""

        self._context = context
        result: list[presentables.MessageText] = []
        frame, dialog = self._script.utilities.frame_and_dialog(obj)
        if frame:
            title = self._generate_accessible_label_and_name(frame)
            if title and isinstance(title[0], str):
                result.append(title[0])
            elif self._should_speak_role(frame):
                result.append(self._get_presentable_role(frame))

        if secondary := dialog or AXUtilities.find_ancestor(obj, AXUtilities.is_spreadsheet_table):
            title = self._generate_accessible_label_and_name(secondary)
            if title and isinstance(title[0], str):
                result.append(title[0])

        if count := len(AXUtilities.get_unfocused_alerts_and_dialogs(obj)):
            result.append(messages.DIALOG_COUNT_SPEECH % count)
        return result

    def _only_speak_displayed_text(self) -> bool:
        if self._context is None:
            return False
        return self._context.only_displayed_text

    def _generate_result_separator(self, obj: Atspi.Accessible) -> list[Pause]:
        return PAUSE

    def _generate_pause(self, obj: Atspi.Accessible) -> list[Pause]:
        context = self._context
        if context is None:
            return PAUSE

        if not context.insert_pauses_between_utterances or context.eliminate_pauses:
            return []

        if context.punctuation_level == "all":
            return []

        return PAUSE

    def _resolve_language_and_dialect(
        self,
        obj: Atspi.Accessible | None,
        language: str,
        dialect: str,
        server: speechserver.SpeechServer,
        family: dict[str, str | None],
    ) -> tuple[str, str]:
        """Returns the resolved language and dialect for voice selection."""

        if not language:
            obj_locale = AXObject.get_locale(obj).split(".")[0]
            if parts := obj_locale.split("_"):
                language = parts[0]
                if len(parts) > 1:
                    dialect = parts[1]
            tokens = ["SPEECH GENERATOR: Reported locale of", obj, "is", obj_locale]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        if len(language) <= 1 or not language.isalpha():
            language = ""
            dialect = ""
        elif len(dialect) <= 1 or not dialect.isalpha():
            dialect = ""

        if not language:
            language, dialect = server.get_language_and_dialect(family)
            tokens = ["SPEECH GENERATOR: Updated to: '", language, "', '", dialect, "'"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        return language, dialect

    def _apply_default_voice_overrides(  # pylint: disable=too-many-branches
        self,
        voice_props: ACSS,
        family: dict[str, str | None],
        obj: Atspi.Accessible | None,
        context: SpeechGeneratorContext,
        server: speechserver.SpeechServer,
        language: str,
        dialect: str,
        string: str,
        *,
        in_link: bool,
    ) -> dict[str, str | None]:
        """Applies voice overrides and auto-language-switching for default voice key."""

        auto_lang_switching = (
            context.auto_language_switching_content
            if language
            else context.auto_language_switching_ui
        )
        if auto_lang_switching and not context.in_preferences_window:
            language, dialect = self._resolve_language_and_dialect(
                obj, language, dialect, server, family
            )
        else:
            language = ""

        voice_override: ACSS | None = None
        resolved_voice_type = VoiceType.DEFAULT
        if in_link or AXUtilities.is_link_descendant(obj, inclusive=True):
            voice_override = context.voices[VoiceType.HYPERLINK]
            resolved_voice_type = VoiceType.HYPERLINK
        elif isinstance(string, str) and string.isupper() and string.strip().isalpha():
            voice_override = context.voices[VoiceType.UPPERCASE]
            resolved_voice_type = VoiceType.UPPERCASE

        voice_props[ACSS.VOICE_TYPE] = resolved_voice_type
        if voice_override and voice_override.get("established"):
            voice_props.update_from_voice(voice_override)
            if ACSS.FAMILY in voice_override:
                family.update(voice_override[ACSS.FAMILY])

        if not language:
            return family

        same_language = language == family.get(VoiceFamily.LANG)
        family_dialect = family.get(VoiceFamily.DIALECT) or ""
        different_dialect = dialect and dialect.lower() != family_dialect.lower()
        dialect_code = f"{language}-{dialect}".lower() if dialect else ""

        if same_language:
            if not different_dialect or dialect_code not in context.voice_set_languages:
                return family
        elif (
            context.only_switch_configured_languages and language not in context.voice_set_languages
        ):
            return family

        family[VoiceFamily.LANG] = language
        family[VoiceFamily.DIALECT] = dialect
        if families := server.get_voice_families_for_language(
            language,
            dialect,
            family.get(VoiceFamily.VARIANT),
        ):
            family[VoiceFamily.NAME] = families[0][0]
        else:
            family[VoiceFamily.NAME] = ""
        tokens = ["SPEECH GENERATOR: Family updated to", family]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        return family

    def voice(
        self,
        key: str | None = None,
        context: SpeechGeneratorContext | None = None,
        *,
        obj: Atspi.Accessible | None = None,
        string: str | None = None,
        language: str = "",
        dialect: str = "",
        in_link: bool = False,
    ) -> list[ACSS]:
        """Returns an array containing a voice."""

        effective_context = context or self._context
        try:
            assert effective_context is not None
        except AssertionError:
            tokens = ["SPEECH GENERATOR: voice called without context for", obj]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True, stack=True)
            return []

        voice = ACSS(dict(effective_context.voices[VoiceType.DEFAULT]))

        language = language or effective_context.language
        dialect = dialect or effective_context.dialect
        family = voice.get(ACSS.FAMILY, {}).copy()
        tokens = [
            "SPEECH GENERATOR:",
            key,
            "voice requested for",
            obj,
            "language='",
            language,
            "', dialect='",
            dialect,
            "'",
            "Unmodified voice=",
            voice,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        server = effective_context.speech_server
        if server is None:
            msg = "SPEECH GENERATOR: No speech server available"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return [voice]

        if key in [None, DEFAULT]:
            family = self._apply_default_voice_overrides(
                voice,
                family,
                obj,
                effective_context,
                server,
                language,
                dialect,
                string if string is not None else self._get_content_string(obj) or "",
                in_link=in_link,
            )
        else:
            voice_type_name = voice_type.get(key or DEFAULT, voice_type[DEFAULT])
            voice[ACSS.VOICE_TYPE] = voice_type_name
            override = effective_context.voices[voice_type_name]
            if override and override.get("established"):
                voice.update_from_voice(override)
                if ACSS.FAMILY in override:
                    family = override[ACSS.FAMILY]

        voice[ACSS.FAMILY] = family
        tokens = ["SPEECH GENERATOR: Final voice is", voice]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return [voice]

    def should_verbalize_punctuation(
        self,
        obj: Atspi.Accessible | None,
        context: SpeechGeneratorContext | None = None,
    ) -> bool:
        """Returns True if presentation should override punctuation to All for obj."""

        effective_context = context or self._context
        if obj is None or effective_context is None:
            return False

        # All already speaks punctuation; None must not be overridden.
        if effective_context.punctuation_level not in ("some", "most"):
            return False

        ancestor = AXUtilities.find_ancestor_inclusive(obj, AXUtilities.is_code)
        if ancestor is None:
            return False

        document = AXUtilities.find_ancestor_by_role(
            ancestor, AXUtilities.is_document, inclusive=True
        )
        return not AXUtilities.is_plain_text(document)

    def adjust_voice_for_presentation(
        self,
        obj: Atspi.Accessible | None,
        voice: list[ACSS],
        context: SpeechGeneratorContext | None = None,
    ) -> None:
        """Adjusts the supplied voice properties for spoken text presentation."""

        if voice and self.should_verbalize_punctuation(obj, context):
            for acss in voice:
                acss[ACSS.PUNCTUATIONS] = "all"

    def utterances_to_string(self, utterances: list[SpeechItem]) -> str:
        """Converts utterances to a string."""

        string = ""
        for u in utterances:
            if isinstance(u, str):
                string += f" {u}"
            elif isinstance(u, Pause) and string and string[-1].isalnum():
                string += "."

        return string.strip()

    ################################# BASIC DETAILS #################################

    @log_generator_output
    def _generate_accessible_description(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._context.speak_description:
            return []
        if self._only_speak_displayed_text():
            return []

        prior_obj = self._get_prior_obj()
        if prior_obj == obj:
            return []

        if AXUtilities.is_tool_tip(prior_obj):
            return []

        result = super()._generate_accessible_description(obj)
        if result:
            assert isinstance(result[0], str)
            result[0] = speech_presenter.get_presenter().adjust_for_presentation(obj, result[0])
            if self._script.utilities.in_document_content(obj):
                result.extend(self.voice(DEFAULT, obj=obj))
            else:
                result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_accessible_image_description(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        result = super()._generate_accessible_image_description(obj)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_accessible_label(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._get_prior_obj() == obj:
            return []

        result = super()._generate_accessible_label(obj)
        if result:
            result.extend(self.voice(DEFAULT, obj=obj))
        return result

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        is_layered_pane = AXUtilities.is_layered_pane(obj, self._get_resolved_role())
        if is_layered_pane and self._only_speak_displayed_text():
            return []

        result = super()._generate_accessible_name(obj)
        if result:
            if is_layered_pane:
                result.extend(self.voice(SYSTEM, obj=obj))
            else:
                result.extend(self.voice(DEFAULT, obj=obj))

        return result

    @log_generator_output
    def _generate_accessible_label_and_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_accessible_label_and_name(obj)
        if result:
            assert isinstance(result[0], str)
            result[0] = speech_presenter.get_presenter().adjust_for_presentation(obj, result[0])
            if len(result) == 1:
                result.extend(self.voice(DEFAULT, obj=obj))
        return result

    @log_generator_output
    def _generate_accessible_placeholder_text(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_accessible_placeholder_text(obj)
        if result:
            assert isinstance(result[0], str)
            result[0] = speech_presenter.get_presenter().adjust_for_presentation(obj, result[0])
            result.extend(self.voice(DEFAULT, obj=obj))
        return result

    def _get_ancestor_with_usable_role(self, obj: Atspi.Accessible) -> Atspi.Accessible | None:
        role = self._get_resolved_role(obj)
        content = None

        def use_ancestor_role(x: Atspi.Accessible, x_role: Atspi.Role) -> bool:
            nonlocal content

            is_inline_code = (
                self._context is not None
                and self._context.announce_inline_code
                and AXUtilities.is_code(x)
                and not AXUtilities.is_code_block_descendant(x, inclusive=True)
            )
            if x_role == role and not is_inline_code:
                return False
            if x_role == Atspi.Role.CAPTION:
                return not self._content_continues_in(x)
            if not (
                AXUtilities.is_heading(x, x_role)
                or AXUtilities.is_link(x, x_role)
                or is_inline_code
            ):
                return False
            if not self._content_continues_in(x):
                return True
            if is_inline_code:
                return False
            if content is None:
                position = self._get_content_position(obj)
                if position.index == position.total - 1:
                    return True
                content = AXObject.get_name(obj) or AXText.get_all_text(obj)
            x_content = AXObject.get_name(x) or AXText.get_all_text(x)
            if content == x_content:
                return True
            return bool(content.strip()) and x_content.endswith(content)

        return AXUtilities.find_ancestor_by_role(obj, use_ancestor_role)

    def _should_speak_role(self, obj: Atspi.Accessible) -> bool:
        if self._only_speak_displayed_text():
            return False

        if (
            self._context is not None
            and self._context.active_mode == ActivePresentationMode.OBJECT_NAVIGATOR
        ):
            return True

        role = self._get_resolved_role(obj)
        if role == Atspi.Role.SECTION and not AXUtilities.is_dpub(obj):
            return False

        setting = self._get_context_role_setting(role)
        if setting is False:
            return False

        if not (setting and self._is_ancestor()):
            if role in _ROLES_NOT_SPOKEN_BY_DEFAULT:
                return False
            if (
                role in (Atspi.Role.CANVAS, Atspi.Role.ICON)
                and self._context
                and not self._context.verbose
            ):
                return False
            if role == "ROLE_CONTENT_SUGGESTION" and self._get_content_string(obj):
                return False
            if (
                role in (Atspi.Role.LIST, Atspi.Role.LIST_ITEM)
                and self._context
                and self._get_reason() != PresentationReason.WHERE_AM_I_BASIC
            ):
                return False
            if role in _ROLES_SKIPPED_FOR_SUBSTRINGS and (
                self._get_start_offset(obj) is not None or self._get_end_offset(obj) is not None
            ):
                return False
            if (
                role == Atspi.Role.ROW_HEADER
                and self._get_content_position(obj).total > 1
                and not self._is_where_am_i()
            ):
                return False

        if (
            AXUtilities.is_combo_box(AXObject.get_parent(obj))
            or AXUtilities.is_anchor(obj)
            or AXUtilities.is_desktop_frame(obj)
            or AXUtilities.is_docked_frame(obj)
        ):
            return False

        if AXUtilities.is_panel(obj, role):
            if AXUtilities.is_selected(obj):
                return False
            ancestor_of = self._get_ancestor_of()
            if ancestor_of is None or not (
                AXUtilities.is_widget(ancestor_of)
                or obj in AXUtilities.get_is_label_for(ancestor_of)
            ):
                return False

        if self._is_where_am_i():
            return True

        if self._is_say_all() and AXUtilities.is_caption(obj, role):
            length = AXText.get_character_count(obj)
            return self._get_end_offset(obj, length) == length

        role_subject = (self._context.role_subject if self._context is not None else None) or obj
        if obj == self._get_prior_obj() == role_subject:
            if not (AXUtilities.is_heading(obj, role) or AXUtilities.is_link(obj, role)):
                return False
            return input_event_manager.get_manager().last_event_was_line_navigation()

        next_obj = self._context.next_content_subject if self._context is not None else None
        if next_obj is None:
            return True
        if self._is_ancestor():
            return True

        return not AXUtilities.is_ancestor(next_obj, obj)

    def get_spoken_role(
        self,
        obj: Atspi.Accessible,
        *,
        role: Atspi.Role | None = None,
        name: str | presentables.Presentable | None = None,
        heading_level: int | None = None,
    ) -> str:
        """Let extensions change the complete role selected for speech."""

        context = self._context
        handlers = context.spoken_role_handlers if context is not None else ()
        if heading_level is not None:
            name = object_properties.ROLE_HEADING_LEVEL_SPEECH
            text = self._render(
                name, {"role": self.get_localized_role_name(obj), "level": heading_level}
            )
        elif name is not None:
            text = self._render(name)
        elif not handlers and not self._in_flat_review:
            return self.get_localized_role_name(obj, role=role)
        else:
            name = self._get_presentable_role(obj, role=role)
            text = self._render(name)

        role_id = name.id if isinstance(name, presentables.Presentable) else None
        if self._in_flat_review:
            if not extension_loader.get_loader().has_spoken_role_handlers():
                return text
            return self._defer_spoken_role(obj, role_id, text, heading_level)
        if not handlers:
            return text
        return self._apply_spoken_role_handlers(
            obj,
            role_id,
            text,
            handlers,
            heading_level=heading_level,
            is_ancestor=self._is_ancestor(),
            mode=context.active_mode,
        )

    @staticmethod
    def _defer_spoken_role(
        obj: Atspi.Accessible,
        role_id: str | None,
        text: str,
        heading_level: int | None,
    ) -> str:
        """Defer role hooks until the user asks to hear this part of the window."""

        def speak() -> str:
            spoken = presentables.ReviewText.for_speech(text)
            handlers = extension_loader.get_loader().get_spoken_role_handlers()
            if (
                not handlers
                or not speech_manager.get_manager().get_speech_is_enabled_and_not_muted()
            ):
                return spoken
            return SpeechGenerator._apply_spoken_role_handlers(
                obj,
                role_id,
                spoken,
                handlers,
                heading_level=heading_level,
                is_ancestor=False,
                mode=ActivePresentationMode.FLAT_REVIEW,
            )

        return presentables.ReviewText(text, speak)

    @staticmethod
    def _apply_spoken_role_handlers(
        obj: Atspi.Accessible,
        role_id: str | None,
        text: str,
        handlers: tuple[Extension, ...],
        *,
        heading_level: int | None,
        is_ancestor: bool,
        mode: ActivePresentationMode | None,
    ) -> str:
        if not text:
            return ""

        for handler in handlers:
            if heading_level is None:
                spoken = SpokenRole(obj, role_id, text, is_ancestor=is_ancestor, mode=mode)
            else:
                spoken = SpokenHeading(
                    obj, role_id, text, is_ancestor=is_ancestor, mode=mode, level=heading_level
                )
            try:
                replacement = handler.on_spoken_role(spoken)
            except Exception:  # pylint: disable=broad-exception-caught
                debug.print_exception(debug.LEVEL_WARNING)
                continue
            if replacement is None:
                continue
            if not isinstance(replacement, str):
                tokens = ["SPEECH GENERATOR:", handler.module_name, "returned a non-string role"]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
                continue
            if not replacement:
                return ""
            text = replacement
        return text

    @log_generator_output
    def _generate_accessible_role(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._should_speak_role(obj):
            return []

        if AXUtilities.is_menu(obj, self._get_resolved_role(obj)):
            parent = AXObject.get_parent(obj)
            if AXUtilities.is_combo_box(parent):
                return self._generate_accessible_role(parent)

        if AXUtilities.is_single_line_autocomplete_entry(obj):
            result: list[SpeechItem] = [self.get_spoken_role(obj, role=Atspi.Role.AUTOCOMPLETE)]
            result.extend(self.voice(SYSTEM, obj=obj))
            return result

        level = AXUtilities.get_heading_level(obj)
        result = [self.get_spoken_role(obj, heading_level=level or None)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_tutorial(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Provides the tutorial message for obj."""

        if not self._context.speak_tutorial_messages and not self._is_where_am_i():
            return []

        text = AXObject.get_help_text(obj)
        if not text:
            return []

        return [text, *self.voice(SYSTEM, obj=obj)]

    @log_generator_output
    def _generate_has_click_action(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        return []

    @log_generator_output
    def _generate_has_details(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        return []

    @log_generator_output
    def _generate_details_for(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        return []

    @log_generator_output
    def _generate_new_radio_button_group(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not AXUtilities.is_radio_button(obj):
            return []

        result = super()._generate_radio_button_group(obj)
        if not result:
            return []

        result.extend(self.voice(DEFAULT, obj=obj))
        prior_obj = self._get_prior_obj()
        if not AXUtilities.is_radio_button(prior_obj):
            return result

        # TODO - JD: We need other ways to determine group membership. Not all
        # implementations expose the member-of relation. Gtk3 does. Others are TBD.
        members = AXUtilities.get_is_member_of(obj)
        if prior_obj not in members:
            return result

        return []

    @log_generator_output
    def _generate_term_value_count(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        result = super()._generate_term_value_count(obj)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_number_of_children(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text() or not self._context.verbose:
            return []

        if AXUtilities.is_tree_or_tree_table_descendant(obj):
            child_nodes = self._script.utilities.child_nodes(obj)
            result: list[SpeechItem] = (
                [self._render(messages.ITEM_COUNT, len(child_nodes))] if child_nodes else []
            )
            if result:
                result.extend(self.voice(SYSTEM, obj=obj))
            return result

        role = self._get_resolved_role()
        is_list_box = AXUtilities.is_list_box(obj, role)
        if AXUtilities.is_list(obj, role) or is_list_box:
            set_size = AXUtilities.get_set_size(obj)
            if set_size:
                if set_size == -1:
                    count_message = self._render(messages.LIST_SIZE_UNKNOWN)
                else:
                    count_message = self._render(messages.LIST_ITEM_COUNT, set_size)
                if set_size > 0 and is_list_box:
                    available_count = AXUtilities.get_sensitive_child_count(obj)
                    if 0 < available_count < set_size:
                        count_message = self._render(
                            messages.AVAILABLE_LIST_ITEM_COUNT, available_count
                        )
                result = [count_message]
                result.extend(self.voice(SYSTEM, obj=obj))
                return result
            return []

        # TODO - JD: Only presenting the lack of children is what we were doing before the
        # generator cleanup. This is potentially because we would (optionally) present the
        # number of children as part of the selected child's presentation. Figure out what
        # we should really be doing, e.g in the case where no item is selected.
        if AXUtilities.is_layered_pane(obj, role):
            children = list(AXObject.iter_children(obj, AXUtilities.is_icon_or_canvas))
            if not children:
                result = [self._render(messages.ZERO_ITEMS)]
                result.extend(self.voice(SYSTEM, obj=obj))
                return result

        return []

    @log_generator_output
    def _generate_selected_item_count(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._only_speak_displayed_text():
            return []

        container = obj
        if not AXObject.supports_selection(container):
            container = AXObject.get_parent(obj)
            if not AXObject.supports_selection(container):
                return []

        result: list[str | ACSS] = []
        child_count = AXObject.get_child_count(container)
        selected_count = len(AXUtilities.selected_children(container))
        result.append(self._render(messages.SELECTED_ITEMS_COUNT, (selected_count, child_count)))
        result.extend(self.voice(SYSTEM, obj=obj))
        result.append(
            self._render(
                object_properties.ICON_INDEX_SPEECH,
                {"index": AXObject.get_index_in_parent(obj) + 1, "total": child_count},
            ),
        )
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_selected_items(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        container = obj
        if not AXObject.supports_selection(container):
            container = AXObject.get_parent(obj)
            if not AXObject.supports_selection(container):
                return []

        selected_items = AXUtilities.selected_children(container)
        return list(map(self._generate_accessible_label_and_name, selected_items))

    @log_generator_output
    def _generate_unfocused_dialog_count(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._only_speak_displayed_text():
            return []

        result: list[str | ACSS] = []
        alert_and_dialog_count = len(AXUtilities.get_unfocused_alerts_and_dialogs(obj))
        if alert_and_dialog_count > 0:
            result.append(self._render(messages.DIALOG_COUNT_SPEECH, alert_and_dialog_count))
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    def _get_context_role_setting(self, role: Atspi.Role | str | None) -> bool | None:
        """Returns whether to announce role as context, or None if it has no setting."""

        context = self._context
        roles = Atspi.Role
        match role:
            case roles.ARTICLE:
                return context is None or context.announce_article
            case roles.BLOCK_QUOTE:
                return context is None or context.announce_blockquote
            case "ROLE_CODE_BLOCK":
                return context is None or context.announce_code_block
            case roles.DOCUMENT_FRAME:
                return context is None or context.announce_document
            case roles.FORM:
                return context is None or context.announce_form
            case roles.PANEL | roles.TOOL_TIP | roles.GROUPING | roles.SECTION:
                return context is None or context.announce_grouping
            case roles.HEADER | roles.FOOTER:
                return context is None or context.announce_header_and_footer
            case roles.LANDMARK | "ROLE_REGION":
                return context is None or context.announce_landmark
            case roles.LIST | roles.DESCRIPTION_LIST | "ROLE_FEED":
                return context is None or context.announce_list
            case roles.CONTENT_DELETION | roles.CONTENT_INSERTION | roles.MARK | roles.SUGGESTION:
                return context is None or context.announce_tracked_changes
            case roles.TABLE:
                return context is None or context.announce_table
        return None

    @log_generator_output
    def _get_dpub_landmark_leaving_message(self, obj: Atspi.Accessible) -> str:
        """Returns the leaving message for a DPUB landmark."""

        dpub_landmark_checks: list[
            tuple[Callable[[Atspi.Accessible], bool], presentables.Message]
        ] = [
            (AXUtilities.is_dpub_acknowledgments, messages.LEAVING_ACKNOWLEDGMENTS),
            (AXUtilities.is_dpub_afterword, messages.LEAVING_AFTERWORD),
            (AXUtilities.is_dpub_appendix, messages.LEAVING_APPENDIX),
            (AXUtilities.is_dpub_bibliography, messages.LEAVING_BIBLIOGRAPHY),
            (AXUtilities.is_dpub_chapter, messages.LEAVING_CHAPTER),
            (AXUtilities.is_dpub_conclusion, messages.LEAVING_CONCLUSION),
            (AXUtilities.is_dpub_credits, messages.LEAVING_CREDITS),
            (AXUtilities.is_dpub_endnotes, messages.LEAVING_ENDNOTES),
            (AXUtilities.is_dpub_epilogue, messages.LEAVING_EPILOGUE),
            (AXUtilities.is_dpub_errata, messages.LEAVING_ERRATA),
            (AXUtilities.is_dpub_foreword, messages.LEAVING_FOREWORD),
            (AXUtilities.is_dpub_glossary, messages.LEAVING_GLOSSARY),
            (AXUtilities.is_dpub_index, messages.LEAVING_INDEX),
            (AXUtilities.is_dpub_introduction, messages.LEAVING_INTRODUCTION),
            (AXUtilities.is_dpub_pagelist, messages.LEAVING_PAGELIST),
            (AXUtilities.is_dpub_part, messages.LEAVING_PART),
            (AXUtilities.is_dpub_preface, messages.LEAVING_PREFACE),
            (AXUtilities.is_dpub_prologue, messages.LEAVING_PROLOGUE),
            (AXUtilities.is_dpub_toc, messages.LEAVING_TOC),
        ]
        for predicate, msg in dpub_landmark_checks:
            if predicate(obj):
                return self._render(msg)
        return ""

    @staticmethod
    def _get_dpub_section_leaving_message(obj: Atspi.Accessible) -> str:
        """Returns the leaving message for a DPUB section."""

        dpub_section_checks: list[
            tuple[Callable[[Atspi.Accessible], bool], presentables.Message]
        ] = [
            (AXUtilities.is_dpub_abstract, messages.LEAVING_ABSTRACT),
            (AXUtilities.is_dpub_colophon, messages.LEAVING_COLOPHON),
            (AXUtilities.is_dpub_credit, messages.LEAVING_CREDIT),
            (AXUtilities.is_dpub_dedication, messages.LEAVING_DEDICATION),
            (AXUtilities.is_dpub_epigraph, messages.LEAVING_EPIGRAPH),
            (AXUtilities.is_dpub_example, messages.LEAVING_EXAMPLE),
            (AXUtilities.is_dpub_pullquote, messages.LEAVING_PULLQUOTE),
            (AXUtilities.is_dpub_qna, messages.LEAVING_QNA),
        ]
        for predicate, msg in dpub_section_checks:
            if predicate(obj):
                return presentables.SPEECH.render(msg)
        return ""

    @staticmethod
    def _get_landmark_leaving_message(obj: Atspi.Accessible) -> str:
        """Returns the leaving message for a landmark."""

        landmark_checks: list[tuple[Callable[[Atspi.Accessible], bool], presentables.Message]] = [
            (AXUtilities.is_landmark_banner, messages.LEAVING_LANDMARK_BANNER),
            (AXUtilities.is_landmark_complementary, messages.LEAVING_LANDMARK_COMPLEMENTARY),
            (AXUtilities.is_landmark_contentinfo, messages.LEAVING_LANDMARK_CONTENTINFO),
            (AXUtilities.is_landmark_main, messages.LEAVING_LANDMARK_MAIN),
            (AXUtilities.is_landmark_navigation, messages.LEAVING_LANDMARK_NAVIGATION),
            (AXUtilities.is_landmark_region, messages.LEAVING_LANDMARK_REGION),
            (AXUtilities.is_landmark_search, messages.LEAVING_LANDMARK_SEARCH),
            (AXUtilities.is_landmark_form, messages.LEAVING_FORM),
        ]
        for predicate, msg in landmark_checks:
            if predicate(obj):
                return presentables.SPEECH.render(msg)
        return ""

    def _generate_leaving(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._is_leaving():
            return []

        role = self._get_resolved_role(obj)
        is_details = bool(AXUtilities.get_is_details_for(obj))
        if not (is_details or self._get_context_role_setting(role)):
            return []

        result = self._get_leaving_message(obj, role, self._leaving_count, is_details=is_details)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    def _get_leaving_message(
        self,
        obj: Atspi.Accessible,
        role: Atspi.Role | str,
        count: int,
        *,
        is_details: bool,
    ) -> list[SpeechItem]:
        """Returns the leaving message for the given object and role."""

        simple_role_messages: dict[Atspi.Role | str, presentables.Message] = {
            Atspi.Role.ARTICLE: messages.LEAVING_ARTICLE,
            "ROLE_CODE_BLOCK": messages.LEAVING_CODE,
            "ROLE_FEED": messages.LEAVING_FEED,
            Atspi.Role.GROUPING: messages.LEAVING_GROUPING,
            Atspi.Role.FORM: messages.LEAVING_FORM,
            Atspi.Role.TOOL_TIP: messages.LEAVING_TOOL_TIP,
            Atspi.Role.CONTENT_DELETION: messages.CONTENT_DELETION_END,
            Atspi.Role.CONTENT_INSERTION: messages.CONTENT_INSERTION_END,
            Atspi.Role.MARK: messages.CONTENT_MARK_END,
        }

        result: str | presentables.Message = ""
        if is_details:
            result = messages.LEAVING_DETAILS
        elif role == Atspi.Role.BLOCK_QUOTE:
            result = (
                self._render(messages.LEAVING_N_BLOCKQUOTES, count)
                if count > 1
                else messages.LEAVING_BLOCKQUOTE
            )
        elif AXUtilities.is_document_list(obj):
            result = (
                self._render(messages.LEAVING_N_LISTS, count)
                if count > 1
                else messages.LEAVING_LIST
            )
        elif role == Atspi.Role.PANEL:
            if AXUtilities.is_figure(obj):
                result = messages.LEAVING_FIGURE
            elif AXUtilities.is_document_panel(obj):
                result = messages.LEAVING_PANEL
        elif role == Atspi.Role.TABLE and AXUtilities.is_text_document_table(obj):
            result = messages.LEAVING_TABLE
        elif role == Atspi.Role.SECTION:
            result = self._get_dpub_section_leaving_message(obj)
        elif AXUtilities.is_landmark(obj):
            if AXUtilities.is_dpub(obj):
                result = self._get_dpub_landmark_leaving_message(obj)
            else:
                result = self._get_landmark_leaving_message(obj)
        elif AXUtilities.is_embedded_document_frame(obj):
            result = messages.LEAVING_DOCUMENT
        elif role in simple_role_messages:
            result = simple_role_messages[role]
        elif role == Atspi.Role.SUGGESTION and not AXUtilities.is_inline_suggestion(obj, role):
            result = messages.LEAVING_SUGGESTION

        return [self._render(result)]

    def _should_present_common_ancestor(
        self,
        obj: Atspi.Accessible,
        prior_obj: Atspi.Accessible | None,
        common_ancestor: Atspi.Accessible,
        present_once: list[Atspi.Role],
    ) -> bool:
        """Returns True if the common ancestor's nesting level has changed."""

        common_role = self._get_functional_role(common_ancestor)
        if common_role not in present_once:
            return False

        def pred(x: Atspi.Accessible) -> bool:
            return self._get_functional_role(x) == common_role

        obj_level = self._get_nesting_level(AXUtilities.find_ancestor(obj, pred))
        prior_level = self._get_nesting_level(AXUtilities.find_ancestor(prior_obj, pred))
        return obj_level != prior_level

    def _present_ancestor_results(
        self,
        ancestors: list[Atspi.Accessible],
        ancestor_roles: list[Atspi.Role],
        obj: Atspi.Accessible,
        prior_obj: Atspi.Accessible | None,
        *,
        leaving: bool,
    ) -> list[SpeechItem]:
        """Generates presentations for the collected ancestor chain."""

        present_once = [Atspi.Role.BLOCK_QUOTE, Atspi.Role.LIST, "ROLE_CODE_BLOCK"]
        result: list[SpeechItem] = []
        presented_roles: list[Atspi.Role] = []
        original_context = self._context
        original_leaving_count = self._leaving_count
        self._context = replace(
            original_context,
            prior_obj=prior_obj,
            leaving=leaving,
            ancestor_of=obj,
        )
        for i, ancestor in enumerate(ancestors):
            alt_role = ancestor_roles[i]
            if alt_role in present_once and alt_role in presented_roles:
                continue

            presented_roles.append(alt_role)
            ancestor_language = ""
            ancestor_dialect = ""
            if self._script.utilities.in_document_content(ancestor):
                locale_parts = AXObject.get_locale(ancestor).split(".")[0].split("_")
                if locale_parts[0]:
                    ancestor_language = locale_parts[0]
                    if len(locale_parts) > 1:
                        ancestor_dialect = locale_parts[1]
            self._context = replace(
                self._context,
                language=ancestor_language,
                dialect=ancestor_dialect,
            )
            self._leaving_count = ancestor_roles.count(alt_role)
            if generated := self.generate(ancestor, role=alt_role):
                result.append(generated)
        self._context = original_context
        self._leaving_count = original_leaving_count

        if not leaving:
            result.reverse()
        return result

    def _generate_ancestors(
        self,
        obj: Atspi.Accessible,
        *,
        include_only: list[Atspi.Role | str] | None = None,
        skip_roles: Sequence[Atspi.Role | str] | None = None,
        stop_at_roles: Sequence[Atspi.Role | str] | None = None,
        stop_after_roles: Sequence[Atspi.Role | str] | None = None,
    ) -> list[SpeechItem]:
        if self._context.active_mode == ActivePresentationMode.FLAT_REVIEW:
            return []

        leaving = self._is_leaving()
        if leaving and self._get_prior_obj():
            prior_obj = obj
            obj = self._get_prior_obj()
        else:
            prior_obj = self._get_prior_obj()

        if (prior_obj and AXObject.is_dead(prior_obj)) or AXUtilities.is_tool_tip(prior_obj):
            return []

        include_self = self._context.announce_code_block and (
            AXUtilities.is_code_block(obj)
            if leaving
            else self._get_resolved_role(obj) == "ROLE_CODE_BLOCK"
        )
        same_parent = prior_obj and AXObject.get_parent(prior_obj) == AXObject.get_parent(obj)
        if same_parent and not include_self:
            return []

        if AXUtilities.is_page_tab(obj) or AXUtilities.is_tool_tip(obj):
            return []

        common_ancestor = (
            AXObject.get_parent(obj)
            if same_parent
            else AXUtilities.get_common_ancestor(prior_obj, obj)
        )
        if obj == common_ancestor:
            return []

        if include_only is None:
            include_only = []

        skip_roles = list(skip_roles) if skip_roles else []
        skip_roles.append(Atspi.Role.TREE_ITEM)

        stop_at_roles = list(stop_at_roles) if stop_at_roles else []
        stop_at_roles.extend([Atspi.Role.APPLICATION, Atspi.Role.MENU_BAR])

        stop_after_roles = list(stop_after_roles) if stop_after_roles else []
        stop_after_roles.extend([Atspi.Role.TOOL_TIP])

        present_once = [Atspi.Role.BLOCK_QUOTE, Atspi.Role.LIST]
        present_common = (
            common_ancestor is not None
            and not leaving
            and self._should_present_common_ancestor(obj, prior_obj, common_ancestor, present_once)
        )

        expanded_menu_name = ""
        if AXUtilities.is_expanded(prior_obj) and (
            AXUtilities.is_menu(prior_obj) or AXUtilities.is_menu_item(prior_obj)
        ):
            expanded_menu_name = AXObject.get_name(prior_obj)

        ancestors: list[Atspi.Accessible] = []
        ancestor_roles: list[Atspi.Role] = []
        parent = AXObject.get_parent_checked(obj)
        while parent:
            parent_role = self._get_functional_role(parent)
            if parent_role == "ROLE_CODE_BLOCK":
                include_self = False
            if parent_role in stop_at_roles:
                break

            if (
                expanded_menu_name
                and AXUtilities.is_menu(parent, parent_role)
                and AXObject.get_name(parent) == expanded_menu_name
            ):
                break

            if parent_role == Atspi.Role.SECTION and not AXUtilities.is_dpub(parent):
                # Ordinary sections can have a name to present on entry, but no leaving message.
                skip_role = leaving
            else:
                # TODO - JD: Create an alternative role for this.
                skip_role = (
                    parent_role in skip_roles
                    or self._get_context_role_setting(parent_role) is False
                ) and not AXUtilities.is_spreadsheet_table(parent)

            should_skip = (
                skip_role
                or (include_only and parent_role not in include_only)
                or AXUtilities.is_layout_only(parent)
                or AXUtilities.is_button_with_popup(parent)
            )
            if (
                not should_skip
                and (parent != common_ancestor or present_common)
                and not any(AXUtilities.is_redundant_object(a, parent) for a in ancestors)
            ):
                ancestors.append(parent)
                ancestor_roles.append(parent_role)

            if parent == common_ancestor or parent_role in stop_after_roles:
                break

            parent = AXObject.get_parent_checked(parent)

        # A standalone pre contains its own text; pre/code uses the enclosing pre.
        if include_self:
            ancestors.insert(0, obj)
            ancestor_roles.insert(0, "ROLE_CODE_BLOCK")

        return self._present_ancestor_results(
            ancestors, ancestor_roles, obj, prior_obj, leaving=leaving
        )

    @log_generator_output
    def _generate_old_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []
        if self._script.utilities.in_find_container(self._context.focus):
            return []

        prior_obj = self._get_prior_obj()
        if not prior_obj:
            return []
        if obj == prior_obj:
            return []
        if not AXObject.is_valid(prior_obj):
            return []

        table = AXUtilities.get_table(obj)
        if table is not None and table == AXUtilities.get_table(prior_obj):
            return []

        if AXUtilities.is_page_tab(obj):
            return []

        if AXUtilities.get_application(obj) != AXUtilities.get_application(prior_obj):
            return []
        if AXUtilities.find_ancestor(obj, lambda x: x == prior_obj):
            return []

        _frame, dialog = self._script.utilities.frame_and_dialog(obj)
        if dialog:
            return []

        if any(
            AXUtilities.is_ancestor(prior_obj, labelled)
            for labelled in AXUtilities.get_is_label_for(prior_obj)
        ):
            return []

        include_only = [
            Atspi.Role.ARTICLE,
            Atspi.Role.BLOCK_QUOTE,
            "ROLE_CODE_BLOCK",
            Atspi.Role.CONTENT_DELETION,
            Atspi.Role.CONTENT_INSERTION,
            Atspi.Role.DESCRIPTION_LIST,
            Atspi.Role.DOCUMENT_FRAME,
            "ROLE_FEED",
            Atspi.Role.FORM,
            Atspi.Role.LANDMARK,
            Atspi.Role.LIST,
            Atspi.Role.MARK,
            Atspi.Role.PANEL,
            "ROLE_REGION",
            Atspi.Role.SECTION,
            Atspi.Role.SUGGESTION,
            Atspi.Role.TABLE,
            Atspi.Role.TOOL_TIP,
        ]

        original_context = self._context
        self._context = replace(original_context, leaving=True)
        result: list[SpeechItem] = []
        if AXUtilities.is_block_quote(prior_obj):
            self._context = replace(original_context, prior_obj=prior_obj, leaving=True)
            result.append(
                self.generate(prior_obj, role=self._get_functional_role(prior_obj)),
            )
            self._context = replace(original_context, leaving=True)

        result.extend(self._generate_ancestors(obj, include_only=include_only))
        self._context = original_context

        return result

    @log_generator_output
    def _generate_new_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []
        if self._script.utilities.in_find_container(self._context.focus):
            return []

        prior_obj = self._get_prior_obj()
        if prior_obj == obj:
            return []

        role = self._get_resolved_role(obj)
        if (
            AXUtilities.is_frame(obj, role)
            or AXUtilities.is_window(obj, role)
            or (
                AXUtilities.is_menu_item_of_any_kind(obj, role)
                and (not prior_obj or AXUtilities.is_window(prior_obj))
            )
        ):
            return []

        if prior_obj is not None or role == "ROLE_CODE_BLOCK":
            return self._generate_ancestors(obj)

        frame, dialog = self._script.utilities.frame_and_dialog(obj)
        top_level = dialog or frame
        if AXUtilities.is_dialog_or_alert(top_level):
            return self._generate_ancestors(obj)

        return []

    def _generate_parent_role_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._get_resolved_role(obj) == Atspi.Role.ICON and (self._is_where_am_i()):
            return [self._render(object_properties.ROLE_ICON_PANEL)]

        parent = AXObject.get_parent(obj)
        if AXUtilities.is_table_cell(parent) or AXUtilities.is_menu(parent):
            obj = parent
        return self._generate_accessible_role(AXObject.get_parent(obj))

    @log_generator_output
    def _generate_position_in_list(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        detailed = self._get_reason() == PresentationReason.WHERE_AM_I_DETAILED
        if self._only_speak_displayed_text():
            return []
        if not (self._context.speak_position_in_set or detailed):
            return []
        if self._is_ancestor():
            return []

        if obj != self._context.focus:
            return []
        position = self._get_content_position(obj)
        if position.index + 1 < position.total:
            return []

        return self._generate_position_in_set(obj)

    def _generate_position_in_set(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        """Generates the position of obj within its set."""

        result: list[str | ACSS] = []
        position = AXUtilities.get_position_in_set(obj)
        if position < 0:
            return []

        total = AXUtilities.get_set_size(obj)
        string = object_properties.GROUP_INDEX_SPEECH
        if total < 0:
            if not AXUtilities.get_set_size_is_unknown(obj):
                return []
            string = object_properties.GROUP_INDEX_TOTAL_UNKNOWN_SPEECH

        if total == 1 and AXUtilities.is_menu(obj):
            return []

        position += 1
        result.append(self._render(string, {"index": position, "total": total}))
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ################################### KEYBOARD ###################################

    @log_generator_output
    def _generate_keyboard_accelerator(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        result: list[SpeechItem] = []
        accelerator = AXUtilities.get_accelerator(obj)
        if accelerator:
            result.append(accelerator)
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    @log_generator_output
    def _generate_keyboard_mnemonic(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if not (
            self._context.speak_widget_mnemonic
            or self._get_reason() == PresentationReason.WHERE_AM_I_DETAILED
        ):
            return []

        if self._get_prior_obj() == obj and not self._is_where_am_i():
            return []

        if result := super()._generate_keyboard_mnemonic(obj):
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    ##################################### LINK #####################################

    @log_generator_output
    def _generate_link_info(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = []
        link_uri = AXHypertext.get_link_uri(obj)
        if not link_uri:
            result.extend(self._generate_accessible_label(obj))
            result.extend(self._generate_accessible_role(obj))
            result.append(AXText.get_all_text(obj))
            result.extend(self.voice(SYSTEM, obj=obj))
            return result

        link_uri_info = urllib.parse.urlparse(link_uri)
        if link_uri_info[0] in ["ftp", "ftps", "file"]:
            file_name = link_uri_info[2].split("/")
            result.append(
                self._render(
                    messages.LINK_TO_FILE, {"uri": link_uri_info[0], "file": file_name[-1]}
                )
            )
            result.extend(self.voice(SYSTEM, obj=obj))
            return result

        link_output = self._render(messages.LINK_WITH_PROTOCOL, link_uri_info[0])
        text = AXText.get_all_text(obj)
        if not AXUtilities.is_visited(obj):
            link_output = self._render(messages.LINK_WITH_PROTOCOL, link_uri_info[0])
        else:
            link_output = self._render(messages.LINK_WITH_PROTOCOL_VISITED, link_uri_info[0])
        if not text:
            text = AXUtilities.get_link_basename(obj)
        if text:
            link_output += " " + text
        result.append(link_output)
        child = AXObject.get_child(obj, 0)
        if AXUtilities.is_image(child):
            result.extend(self._generate_accessible_role(child))

        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_link_site_description(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        link_uri = AXHypertext.get_link_uri(obj)
        if not link_uri:
            return []

        doc_uri = AXUtilities.get_uri(self._script.utilities.active_document())
        if not doc_uri:
            return []

        result: list[str | ACSS] = []
        link_uri_info = urllib.parse.urlparse(link_uri)
        doc_uri_info = urllib.parse.urlparse(doc_uri)
        if not link_uri_info.netloc and link_uri_info.scheme != doc_uri_info.scheme:
            return []

        if link_uri_info.netloc == doc_uri_info.netloc:
            if link_uri_info.path == doc_uri_info.path:
                result.append(self._render(messages.LINK_SAME_PAGE))
            else:
                result.append(self._render(messages.LINK_SAME_SITE))
        else:
            link_domain = link_uri_info.netloc.split(".")
            doc_domain = doc_uri_info.netloc.split(".")
            if (
                len(link_domain) > 1
                and len(doc_domain) > 1
                and link_domain[-1] == doc_domain[-1]
                and link_domain[-2] == doc_domain[-2]
            ):
                result.append(self._render(messages.LINK_SAME_SITE))
            else:
                result.append(self._render(messages.LINK_DIFFERENT_SITE))

        if result:
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    @log_generator_output
    def _generate_link_file_size(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result: list[SpeechItem] = []
        size_string = ""
        uri = AXHypertext.get_link_uri(obj)
        if not uri:
            return result
        try:
            request = urllib.request.Request(uri, method="HEAD")  # noqa: S310
            with urllib.request.urlopen(request, timeout=5) as x, contextlib.suppress(KeyError):  # noqa: S310
                size_string = x.info()["Content-length"]
        except (ValueError, urllib.error.URLError, OSError):
            pass
        if size_string:
            size = int(size_string)
            if size < 10000:
                result.append(self._render(messages.FILE_SIZE_BYTES, size))
            elif size < 1000000:
                result.append(self._render(messages.FILE_SIZE_KB, float(size) * 0.001))
            elif size >= 1000000:
                result.append(self._render(messages.FILE_SIZE_MB, float(size) * 0.000001))
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ############################### START-OF/END-OF ################################

    @log_generator_output
    def _generate_start_of_deletion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        start_offset = self._get_start_offset(obj, 0)
        if start_offset != 0:
            return []

        result: list[SpeechItem] = []
        suggestion = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_inline_suggestion)
        if suggestion and obj == AXObject.get_child(suggestion, 0):
            result.extend([self._render(object_properties.ROLE_CONTENT_SUGGESTION)])
            result.extend(self.voice(SYSTEM, obj=obj))
            result.extend(self._generate_pause(obj))

        result.extend([self._render(messages.CONTENT_DELETION_START)])
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_end_of_deletion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        end_offset = self._get_end_offset(obj)
        if end_offset is not None:
            length = AXText.get_character_count(obj)
            if length and length != end_offset:
                return []

        result: list[SpeechItem] = [self._render(messages.CONTENT_DELETION_END)]
        result.extend(self.voice(SYSTEM, obj=obj))

        suggestion = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_inline_suggestion)
        if suggestion and obj == AXObject.get_child(suggestion, -1):
            result.extend(self._generate_pause(obj))
            result.extend([self._render(messages.CONTENT_SUGGESTION_END)])
            result.extend(self.voice(SYSTEM, obj=obj))

            container = AXUtilities.find_ancestor(obj, lambda x: bool(AXUtilities.get_details(x)))
            if AXUtilities.is_suggestion(container):
                result.extend(self._generate_pause(obj))
                result.extend(self._generate_has_details(container))

        return result

    @log_generator_output
    def _generate_start_of_insertion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        start_offset = self._get_start_offset(obj, 0)
        if start_offset != 0:
            return []

        result: list[SpeechItem] = []
        suggestion = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_inline_suggestion)
        if suggestion and obj == AXObject.get_child(suggestion, 0):
            result.extend([self._render(object_properties.ROLE_CONTENT_SUGGESTION)])
            result.extend(self.voice(SYSTEM, obj=obj))
            result.extend(self._generate_pause(obj))

        result.extend([self._render(messages.CONTENT_INSERTION_START)])
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_end_of_insertion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        end_offset = self._get_end_offset(obj)
        if end_offset is not None:
            length = AXText.get_character_count(obj)
            if length and length != end_offset:
                return []

        result: list[SpeechItem] = [self._render(messages.CONTENT_INSERTION_END)]
        result.extend(self.voice(SYSTEM, obj=obj))

        suggestion = AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_inline_suggestion)
        if suggestion and obj == AXObject.get_child(suggestion, -1):
            result.extend(self._generate_pause(obj))
            result.extend([self._render(messages.CONTENT_SUGGESTION_END)])
            result.extend(self.voice(SYSTEM, obj=obj))

            container = AXUtilities.find_ancestor(obj, lambda x: bool(AXUtilities.get_details(x)))
            if AXUtilities.is_suggestion(container):
                result.extend(self._generate_pause(obj))
                result.extend(self._generate_has_details(container))

        return result

    def _should_announce_code(self, obj: Atspi.Accessible) -> bool:
        """Returns whether the applicable code announcement setting is enabled."""

        if self._only_speak_displayed_text():
            return False
        if self._context is None:
            return True
        if self._get_resolved_role(obj) == "ROLE_CODE_BLOCK":
            return self._context.announce_code_block
        return self._context.announce_inline_code and not AXUtilities.is_code_block_descendant(
            obj, inclusive=True
        )

    @log_generator_output
    def _generate_start_of_code(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._should_announce_code(obj):
            return []

        start_offset = self._get_start_offset(obj, 0)
        if start_offset != 0:
            return []

        message = (
            self._render(messages.CONTENT_CODE_START)
            if self._get_resolved_role(obj) == "ROLE_CODE_BLOCK"
            else self._render(object_properties.ROLE_CODE_BLOCK)
        )
        result: list[SpeechItem] = [message]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_end_of_code(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._should_announce_code(obj):
            return []

        end_offset = self._get_end_offset(obj)
        if end_offset is not None:
            length = AXText.get_character_count(obj)
            if length and length != end_offset:
                return []

        if self._get_resolved_role(obj) != "ROLE_CODE_BLOCK":
            text = self._get_content_string(obj)
            if text is not None and self._get_start_offset(obj) != 0:
                text = AXText.get_all_text(obj)
            if text is None or "\ufffc" in text:
                text = AXUtilities.expand_eocs(obj)
            if re.search(r"\S\s+\S", text) is None:
                return []

        result: list[SpeechItem] = [self._render(messages.CONTENT_CODE_END)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_start_of_mark(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        start_offset = self._get_start_offset(obj, 0)
        if start_offset != 0:
            return []

        result: list[SpeechItem] = []
        role_description = AXObject.get_role_description(obj)
        if role_description:
            result.append(role_description)
            result.extend(self.voice(SYSTEM, obj=obj))
            result.extend(self._generate_pause(obj))

        result.append(self._render(messages.CONTENT_MARK_START))
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_end_of_mark(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._only_speak_displayed_text():
            return []

        end_offset = self._get_end_offset(obj)
        if end_offset is not None:
            length = AXText.get_character_count(obj)
            if length and length != end_offset:
                return []

        result: list[str | ACSS] = [self._render(messages.CONTENT_MARK_END)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ##################################### STATE #####################################

    def _add_state_voice(
        self, items: list[str] | list[SpeechItem], obj: Atspi.Accessible, voice: str
    ) -> list[SpeechItem]:
        """Adds the voice to the state generated for obj."""

        result = cast("list[SpeechItem]", items)
        if not result or not result[0]:
            return []
        result.extend(self.voice(voice, obj=obj))
        return result

    @log_generator_output
    def _generate_state_current(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_current(obj), obj, STATE)

    @log_generator_output
    def _generate_state_checked(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_checked(obj), obj, STATE)

    @log_generator_output
    def _generate_state_checked_for_switch(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_checked_for_switch(obj), obj, STATE)

    @log_generator_output
    def _generate_state_checked_if_checkable(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_checked_if_checkable(obj), obj, STATE)

    @log_generator_output
    def _generate_state_expanded(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_expanded(obj), obj, STATE)

    @log_generator_output
    def _generate_state_has_popup(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []
        if not self._context.verbose:
            return []

        if AXUtilities.is_menu(obj):
            return []
        if not AXUtilities.has_popup(obj):
            return []

        return [self._render(messages.HAS_POPUP), *self.voice(SYSTEM, obj=obj)]

    @log_generator_output
    def _generate_state_invalid(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_invalid(obj), obj, SYSTEM)

    @log_generator_output
    def _generate_state_multiselectable(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_multiselectable(obj), obj, STATE)

    @log_generator_output
    def _generate_state_pressed(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_pressed(obj), obj, STATE)

    @log_generator_output
    def _generate_state_read_only(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        return self._add_state_voice(super()._generate_state_read_only(obj), obj, SYSTEM)

    @log_generator_output
    def _generate_state_required(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        if self._is_minimal():
            return []

        return self._add_state_voice(super()._generate_state_required(obj), obj, SYSTEM)

    @log_generator_output
    def _generate_state_selected_for_radio_button(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(
            super()._generate_state_selected_for_radio_button(obj), obj, STATE
        )

    @log_generator_output
    def _generate_state_sensitive(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        return self._add_state_voice(super()._generate_state_sensitive(obj), obj, STATE)

    @log_generator_output
    def _generate_state_unselected(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        role = self._get_resolved_role()
        if self._only_speak_displayed_text():
            return []
        if self._context.active_mode == ActivePresentationMode.MOUSE_REVIEW:
            return []
        if not obj:
            return []
        if AXUtilities.is_text(obj, role):
            return []

        state_set = AXObject.get_state_set(obj)
        if not AXUtilities.is_selectable(obj, state_set) or AXUtilities.is_selected(obj, state_set):
            return []

        if AXUtilities.is_list_item(obj, role):
            result: list[str | ACSS] = [self._render(object_properties.STATE_UNSELECTED_LIST_ITEM)]
            result.extend(self.voice(STATE, obj=obj))
            return result

        if AXUtilities.is_table_cell_or_header(obj, role):
            if not AXUtilities.is_focused(obj, state_set):
                return []
            if AXUtilities.is_spreadsheet_cell(obj):
                return []
        elif AXUtilities.is_layered_pane(parent := AXObject.get_parent(obj)):
            if obj in AXUtilities.selected_children(parent):
                return []
        else:
            return []

        result = [self._render(object_properties.STATE_UNSELECTED_TABLE_CELL)]
        result.extend(self.voice(STATE, obj=obj))
        return result

    ################################## POSITION #####################################

    @log_generator_output
    def _generate_nesting_level(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_nesting_level(obj)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    @log_generator_output
    def _generate_tree_item_level(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        result = super()._generate_tree_item_level(obj)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ################################ PROGRESS BARS ##################################

    @log_generator_output
    def _generate_progress_bar_index(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        number = self._get_progress_bar_number(obj)
        if number is None:
            return []

        result: list[SpeechItem] = [self._render(messages.PROGRESS_BAR_NUMBER, number)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_progress_bar_value(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result: list[SpeechItem] = []
        percent = AXValue.get_value_as_percent(obj)
        if percent is not None:
            result.append(self._render(messages.PERCENTAGE, percent))
            result.extend(self.voice(SYSTEM, obj=obj))

        return result

    ##################################### TABLE #####################################

    @log_generator_output
    def _generate_table_cell_column_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._context.announce_cell_headers:
            return []

        if self._is_say_all():
            return []

        if (
            not AXUtilities.cell_column_changed(
                obj,
                self._get_prior_obj(),
            )
            and not self._is_where_am_i()
        ):
            return []

        result = super()._generate_table_cell_column_header(obj)
        if result:
            result.extend(self.voice(DEFAULT, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_row_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._reading_row:
            return []

        if not self._context.announce_cell_headers:
            return []

        if self._is_say_all():
            return []

        if not AXUtilities.cell_row_changed(obj, self._get_prior_obj()) and (
            not self._is_where_am_i()
        ):
            return []

        result = super()._generate_table_cell_row_header(obj)
        if result:
            result.extend(self.voice(DEFAULT, obj=obj))
        return result

    @log_generator_output
    def _generate_table_size(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if (
            self._only_speak_displayed_text()
            or self._is_leaving()
            or AXUtilities.is_layout_table(obj)
            or AXUtilities.is_spreadsheet_table(obj)
        ):
            return []

        if not self._context.verbose:
            return self._generate_accessible_role(obj)

        if AXUtilities.is_text_document_table(obj):
            role = self._get_resolved_role(obj)
            if self._get_context_role_setting(role) is False:
                return []

        rows = AXTable.get_row_count(obj)
        cols = AXTable.get_column_count(obj)
        if (rows < 0 or cols < 0) and not AXUtilities.get_set_size_is_unknown(obj):
            return []

        result: list[SpeechItem] = [self._render(messages.get_table_size_message(rows, cols))]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_sort_order(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        result = super()._generate_table_sort_order(obj)
        if result:
            result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_column_index(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._reading_row:
            return []

        if not self._context.announce_cell_coordinates:
            return []

        if not AXUtilities.cell_column_changed(obj):
            return []

        col = AXTable.get_cell_coordinates(obj, find_cell=True)[1]
        if col == -1:
            return []

        result: list[str | ACSS] = [self._render(messages.TABLE_COLUMN, col + 1)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_row_index(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if not AXUtilities.cell_row_changed(obj):
            return []

        if self._reading_row:
            return []

        if not self._context.announce_cell_coordinates:
            return []

        row = AXTable.get_cell_coordinates(obj, find_cell=True)[0]
        if row == -1:
            return []

        result: list[str | ACSS] = [self._render(messages.TABLE_ROW, row + 1)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_coordinates(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._context.announce_cell_coordinates:
            return []

        if not self._is_presenting_table_navigation():
            return []

        row, col = AXTable.get_cell_coordinates(obj, find_cell=True)
        if row == -1 or col == -1:
            return []

        result: list[SpeechItem] = [
            self._render(messages.TABLE_CELL_COORDINATES, {"row": row + 1, "column": col + 1})
        ]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_span(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._context.announce_cell_span:
            return []

        if not self._is_presenting_table_navigation():
            return []

        cell = AXUtilities.find_ancestor_by_role(
            obj, AXUtilities.is_table_cell_or_header, inclusive=True
        )
        rowspan, colspan = AXTable.get_cell_spans(cell)
        if rowspan <= 1 and colspan <= 1:
            return []

        result: list[SpeechItem] = [self._render(messages.CELL_SPAN, (rowspan, colspan))]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    def _is_presenting_table_navigation(self) -> bool:
        """Returns True if the presentation is the result of a table navigation command."""

        if self._context.active_mode != ActivePresentationMode.TABLE_NAVIGATOR:
            return False

        if self._is_ancestor():
            return False
        if self._is_where_am_i():
            return False

        return self._context.content_item is None

    @log_generator_output
    def _generate_table_cell_position(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._only_speak_displayed_text():
            return []

        row, col = AXTable.get_cell_coordinates(obj, find_cell=True)
        if row == -1 or col == -1:
            return []

        table = AXUtilities.get_table(obj)
        if table is None:
            return []

        result: list[str | ACSS] = []
        rows = AXTable.get_row_count(table)
        columns = AXTable.get_column_count(table)

        result.append(
            self._render(messages.TABLE_COLUMN_DETAILED, {"index": (col + 1), "total": columns})
        )
        result.append(
            self._render(messages.TABLE_ROW_DETAILED, {"index": (row + 1), "total": rows})
        )
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    def _generate_has_formula(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        formula = AXUtilities.get_cell_formula(obj)
        if not formula:
            return []

        if self._get_reason() == PresentationReason.WHERE_AM_I_BASIC:
            label = self._render(messages.HAS_FORMULA)
            result: list[SpeechItem] = [f"{label}. {formula}" if label else formula]
        else:
            result = [self._render(messages.HAS_FORMULA)]

        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ##################################### TEXT ######################################

    @log_generator_output
    def _generate_text_substring(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_text_substring(obj)
        if not result:
            return []

        voice = self.voice(DEFAULT, obj=obj)
        result.extend(voice)
        if result[0] in ["\n", ""]:
            if self._get_content_position(obj).total > 1:
                return [""]
            if (
                self._context.speak_blank_lines
                and not self._is_say_all()
                and not AXUtilities.is_table_cell_or_header(obj)
                and not self._is_ancestor()
            ):
                result[0] = self._render(messages.BLANK)
            return result

        presenter = speech_presenter.get_presenter()
        self.adjust_voice_for_presentation(obj, voice)
        assert isinstance(result[0], str)
        result[0] = presenter.adjust_for_presentation(obj, result[0], self._get_start_offset(obj))
        return result

    @log_generator_output
    def _generate_text_line(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if (
            self._context.active_mode == ActivePresentationMode.MOUSE_REVIEW
            and AXUtilities.is_editable(obj)
        ):
            return []

        announce_formatting = self._should_announce_attribute_changes(obj)
        if not announce_formatting and not AXUtilities.is_editable(obj):
            if self._context is None or not self._context.speak_misspelled_indicator:
                result = self._generate_text_substring(obj)
                if result:
                    return result

        item = self._get_content_item(obj)
        if item is not None:
            # The object's attribute offsets don't apply to text from a descendant.
            if item.from_descendant:
                return []
            text = item.string
            start_offset, end_offset = item.start_offset, item.end_offset
        elif AXUtilities.is_spreadsheet_cell(obj):
            text, start_offset = AXText.get_all_text(obj), 0
            end_offset = len(text)
        else:
            text, start_offset = AXText.get_line_at_offset(obj)[0:2]
            end_offset = start_offset + len(text)

        if text == "\n":
            if self._get_content_position(obj).total > 1:
                return [""]

            if (
                self._context.speak_blank_lines
                and not self._is_say_all()
                and not AXUtilities.is_table_cell_or_header(obj)
                and not self._is_ancestor()
            ):
                result = [self._render(messages.BLANK)]
                result.extend(self.voice(string=text, obj=obj))
                return result

        if text.endswith("\n"):
            text = text.rstrip("\n")
            end_offset = min(end_offset, start_offset + len(text))

        return self._generate_text_with_attribute_changes(
            obj,
            start_offset,
            end_offset,
            text,
            announce_formatting=announce_formatting,
            links=AXUtilities.get_inline_link_ranges(obj, start_offset, end_offset),
        )

    def _should_split_text_by_attributes(
        self, obj: Atspi.Accessible, *, announce_formatting: bool
    ) -> bool:
        """Returns True if text must be walked by attribute run rather than spoken as a whole."""

        if AXUtilities.is_terminal(obj):
            # Terminals don't expose language or spelling/grammar attributes, so the only
            # reason to split is to announce a formatting change.
            return announce_formatting
        if self._context is None:
            return False
        return (
            announce_formatting
            or self._context.speak_misspelled_indicator
            or self._context.auto_language_switching_content
        )

    def _get_run_annotations(
        self,
        obj: Atspi.Accessible,
        attr_runs: list[tuple[int, int, dict[str, str]]],
        *,
        announce_formatting: bool,
    ) -> list[list[SpeechItem]]:
        """Returns the leading annotations to speak before each run's text."""

        announce_spelling = self._context is not None and self._context.speak_misspelled_indicator
        system_voice = self.voice(VoiceType.SYSTEM)
        annotations_per_run: list[list[SpeechItem]] = []
        prev_had_spelling = False
        prev_had_grammar = False
        prev_attrs: dict[str, str] = {}
        for i, (run_start, run_end, attrs) in enumerate(attr_runs):
            annotations: list[SpeechItem] = []
            if i > 0 and announce_formatting:
                for desc in self._get_attribute_change_descriptions(
                    obj, run_start, run_end, prev_attrs, attrs
                ):
                    annotations.extend([desc, *system_voice])
            if announce_spelling:
                has_spelling = AXUtilities.attributes_indicate_spelling_error(attrs)
                has_grammar = AXUtilities.attributes_indicate_grammar_error(attrs)
                if has_spelling and not prev_had_spelling:
                    annotations.extend([self._render(messages.MISSPELLED), *system_voice])
                elif has_grammar and not prev_had_grammar:
                    annotations.extend(
                        [
                            self._render(object_properties.STATE_INVALID_GRAMMAR_SPEECH),
                            *system_voice,
                        ]
                    )
                prev_had_spelling = has_spelling
                prev_had_grammar = has_grammar
            prev_attrs = attrs
            annotations_per_run.append(annotations)
        return annotations_per_run

    def _should_split_links(self, attr_runs: list[tuple[int, int, dict[str, str]]]) -> bool:
        """Returns True if a link or its role has a voice of its own."""

        # Say All needs one utterance per line to track where it was interrupted.
        context = self._context
        if context is None or self._is_say_all():
            return False

        voice_types = (VoiceType.HYPERLINK, VoiceType.SYSTEM)
        if any(context.voices[vtype].get("established") for vtype in voice_types):
            return True

        manager = speech_manager.get_manager()
        active = manager.get_active_voice_set()
        if active != gsettings_registry.PRIMARY_VOICE_SET:
            sets = {active}
        elif names := context.voice_set_languages:
            family = context.voices[VoiceType.DEFAULT].get(ACSS.FAMILY, {})
            sets = {
                manager.get_voice_set_for_language(
                    family.get(VoiceFamily.LANG) or "", family.get(VoiceFamily.DIALECT) or "", names
                )
            }
            if context.auto_language_switching_content:
                for locale in {attrs.get("language", "") for _, _, attrs in attr_runs}:
                    language, _, dialect = locale.partition("-")
                    sets.add(manager.get_voice_set_for_language(language, dialect, names))
            sets.discard("")
        else:
            return False

        return any(
            manager.get_voice_properties(vtype, voice_set=name).get("established")
            for name in sets
            for vtype in voice_types
        )

    @staticmethod
    def _split_at_links(
        start_offset: int, end_offset: int, links: list[tuple[int, int]]
    ) -> list[tuple[int, int]]:
        """Returns the start and end offsets of the text inside and outside of links."""

        edges = {edge for link in links for edge in link if start_offset < edge < end_offset}
        return list(itertools.pairwise(sorted({start_offset, end_offset} | edges)))

    def _generate_text_with_attribute_changes(
        self,
        obj: Atspi.Accessible,
        start_offset: int,
        end_offset: int,
        text: str,
        *,
        announce_formatting: bool = True,
        check_attributes: bool = True,
        links: list[tuple[int, int]],
    ) -> list[SpeechItem]:
        """Generates speech for a text range with inline attribute change annotations."""

        presenter = speech_presenter.get_presenter()
        can_reuse_text = start_offset >= 0 and len(text) == end_offset - start_offset
        check_attributes = check_attributes and self._should_split_text_by_attributes(
            obj, announce_formatting=announce_formatting
        )
        if not links and not check_attributes:
            if not can_reuse_text:
                text = AXText.get_substring(obj, start_offset, end_offset)
            string = text.replace("\ufffc", "")
            if not string:
                return []
            voice = self.voice(string=string, obj=obj)
            self.adjust_voice_for_presentation(obj, voice)
            adjusted = presenter.adjust_for_presentation(obj, string)
            return [adjusted, *voice] if adjusted else []

        attr_runs: list[tuple[int, int, dict[str, str]]] = [(start_offset, end_offset, {})]
        if check_attributes:
            attr_runs = AXUtilities.get_all_text_attributes(
                obj, start_offset, end_offset, need_paragraph_attributes=announce_formatting
            )
        annotations_by_run = self._get_run_annotations(
            obj, attr_runs, announce_formatting=announce_formatting
        )

        strings: list[tuple[list[SpeechItem], str, str, str, bool]] = []
        annotations: list[SpeechItem] = []
        split_links = bool(links) and self._should_split_links(attr_runs)
        for (run_start, run_end, attrs), run_annotations in zip(
            attr_runs, annotations_by_run, strict=True
        ):
            annotations.extend(run_annotations)
            locale = attrs.get("language", "")
            segments = (
                self._split_at_links(run_start, run_end, links)
                if split_links
                else ((run_start, run_end),)
            )
            for start, end in segments:
                if can_reuse_text:
                    string = text[start - start_offset : end - start_offset]
                else:
                    string = AXText.get_substring(obj, start, end)
                string = string.replace("\ufffc", "")
                adjusted = string
                if links and not split_links:
                    adjusted = presenter.insert_link_labels(string, start, links)
                adjusted = presenter.adjust_for_presentation(obj, adjusted)
                in_link = split_links and any(link[0] <= start < link[1] for link in links)
                if adjusted:
                    # Nothing announced and same language: add to the previous string rather than
                    # start a new utterance, which speech.speak() would otherwise separate with a
                    # stray space.
                    if strings and not annotations and strings[-1][3:] == (locale, in_link):
                        annotations, previous_string, previous_adjusted, *_same = strings.pop()
                        string = previous_string + string
                        adjusted = previous_adjusted + adjusted
                    strings.append((annotations, string, adjusted, locale, in_link))
                    annotations = []
                if split_links and any(end == link[1] for link in links):
                    annotations.extend([self._render(messages.LINK), *self.voice(VoiceType.SYSTEM)])

        result: list[SpeechItem] = []
        for string_annotations, string, adjusted, locale, in_link in strings:
            language, _separator, dialect = locale.partition("-")
            voice = self.voice(
                string=string, obj=obj, language=language, dialect=dialect, in_link=in_link
            )
            self.adjust_voice_for_presentation(obj, voice)
            result.extend([*string_annotations, adjusted, *voice])

        result.extend(annotations)
        return result

    @log_generator_output
    def _generate_text_content(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXObject.supports_text(obj) and (
            AXUtilities.is_editable(obj) or self._should_announce_attribute_changes(obj)
        ):
            return self._generate_text_line(obj)

        substring = self._generate_text_substring(obj)
        if substring and substring[0]:
            return substring

        result = super()._generate_text_content(obj)
        if not (result and result[0]):
            return []

        presenter = speech_presenter.get_presenter()
        assert isinstance(result[0], str)
        result[0] = presenter.adjust_for_presentation(obj, result[0])
        voice = self.voice(DEFAULT, obj=obj)
        self.adjust_voice_for_presentation(obj, voice)
        result.extend(voice)
        return result

    @log_generator_output
    def _generate_text_selection(self, obj: Atspi.Accessible) -> list[str | ACSS]:
        if self._only_speak_displayed_text():
            return []

        if not AXUtilities.is_all_text_selected(obj):
            return []

        result: list[str | ACSS] = [self._render(messages.TEXT_SELECTED)]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_text_indentation(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if not self._context.speak_indentation:
            return []

        if input_event_manager.get_manager().last_event_was_word_navigation():
            return []

        only_if_changed = None
        if self._is_where_am_i():
            only_if_changed = False

        line = AXText.get_line_at_offset(obj, self._get_start_offset(obj))[0]
        description = speech_presenter.get_presenter().get_indentation_description(
            line,
            only_if_changed=only_if_changed,
        )
        if not description:
            return []

        result: list[SpeechItem] = [description]
        result.extend(self.voice(SYSTEM, obj=obj))
        return result

    ##################################### VALUE #####################################

    @log_generator_output
    def _generate_value(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_value(obj)
        if result:
            result.extend(self.voice(DEFAULT, obj=obj))

        return result

    @log_generator_output
    def _generate_value_as_percentage(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._only_speak_displayed_text():
            return []

        percent_value = AXValue.get_value_as_percent(obj)
        if percent_value is not None:
            result: list[SpeechItem] = [self._render(messages.PERCENTAGE, percent_value)]
            result.extend(self.voice(SYSTEM, obj=obj))
            return result

        return []

    ################################### PER-ROLE ###################################

    def _generate_default_prefix(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Provides the default/role-agnostic information to present before obj."""

        if not self._include_context():
            return []

        if self._is_ancestor() or self._is_minimal():
            return self._generate_details_for(obj)
        if self._get_reason() == PresentationReason.WHERE_AM_I_BASIC:
            return []
        if self._get_reason() == PresentationReason.WHERE_AM_I_DETAILED:
            return self._generate_ancestors(obj)
        if not self._is_ancestor():
            return self._generate_old_ancestors(obj) + self._generate_new_ancestors(
                obj,
            )
        return []

    def _generate_default_presentation(
        self,
        obj: Atspi.Accessible,
        *,
        include_text: bool = False,
        include_sort_order: bool = False,
    ) -> list[SpeechItem]:
        """Provides a default/role-agnostic presentation of obj."""

        result = self._generate_default_prefix(obj)
        if self._is_ancestor() or self._is_minimal():
            return result

        content = self._generate_accessible_label_and_name(obj)
        if include_text and (text := self._generate_text_content(obj)):
            by_word = input_event_manager.get_manager().last_event_was_word_navigation()
            content = text if by_word or text == content else content + text
        result += content
        result += self._generate_accessible_role(obj)
        if include_sort_order:
            result += self._generate_table_sort_order(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_default_suffix(
        self, obj: Atspi.Accessible, *, include_description: bool = True
    ) -> list[SpeechItem]:
        """Provides the default/role-agnostic information to present after obj."""

        if not self._include_context():
            return []

        if obj == self._get_prior_obj():
            return []

        # Do not call _generate_accessible_static_text here for ancestors.
        # The roles of objects which typically have static text we want to
        # present (panels, groupings, dialogs) already generate it. If we
        # include it here, it will be double-presented.
        if self._is_ancestor() or self._is_minimal():
            return []

        result = []
        if self._is_where_am_i():
            result += self._generate_tutorial(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)

        result += self._generate_state_current(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_has_click_action(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_has_details(obj)
        result += self._generate_details_for(obj)
        if include_description:
            result += self._generate_accessible_description(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_state_has_popup(obj)
        if cell := AXUtilities.find_ancestor_by_role(obj, AXUtilities.is_table_cell):
            result += self._generate_has_formula(cell)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
        if not self._is_ancestor():
            result += self._generate_tutorial(obj)

        return result

    def _generate_accelerator_label(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the accelerator-label role."""

        return self._generate_default_presentation(obj)

    def _generate_alert(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the alert role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_pause(obj)
        result += self._generate_accessible_static_text(obj)
        return result

    def _generate_animation(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the animation role."""

        return self._generate_default_presentation(obj)

    def _generate_application(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the application role."""

        return self._generate_default_presentation(obj)

    def _generate_arrow(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the arrow role."""

        return self._generate_default_presentation(obj)

    def _generate_article(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the article role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            result = self._generate_accessible_label_and_name(obj)
            result += self._generate_accessible_role(obj)
            return result

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_article_in_feed(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the article role when the article is in a feed."""

        result = []
        result += self._generate_accessible_label_and_name(obj)
        if not result:
            result += self._generate_text_line(obj)
        if not result:
            result += self._generate_accessible_role(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return self._generate_default_prefix(obj) + result

    def _generate_code_block(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the code block role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        is_ancestor = self._is_ancestor()
        if is_ancestor or self._is_minimal():
            result = []
            if not is_ancestor or AXUtilities.has_explicit_name(obj):
                result += self._generate_accessible_label_and_name(obj)
            result += self._generate_accessible_role(obj)
            return result

        result = self._generate_default_prefix(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(obj)
        result += self._generate_pause(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_audio(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the audio role."""

        return self._generate_default_presentation(obj)

    def _generate_autocomplete(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the autocomplete role."""

        return self._generate_default_presentation(obj)

    def _generate_block_quote(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the block-quote role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = []
        if self._get_prior_obj() != obj:
            result += self._generate_default_prefix(obj)
            result += self._generate_accessible_role(obj)
            result += self._generate_pause(obj)
            result += self._generate_nesting_level(obj)

        result += self._generate_text_line(obj)
        if self._is_ancestor() or self._is_minimal():
            return result

        result += self._generate_default_suffix(obj)
        return result

    def _generate_calendar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the calendar role."""

        return self._generate_default_presentation(obj)

    def _generate_canvas(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the canvas role."""

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_parent_role_name(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_image_description(
            obj,
        ) or self._generate_accessible_role(obj)
        result += self._generate_pause(obj)

        if self._is_where_am_i():
            result += self._generate_selected_item_count(obj)
            result += self._generate_pause(obj)
            result += self._generate_selected_items(obj)
        else:
            result += self._generate_position_in_list(obj)

        result += self._generate_state_unselected(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_caption(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the caption role."""

        result = []
        if self._generate_text_substring(obj):
            result += self._generate_text_line(obj)
        if not result:
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return self._generate_default_prefix(obj) + result

    def _generate_chart(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the chart role."""

        return self._generate_default_presentation(obj)

    def _generate_check_box(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the check-box role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_checked(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_read_only(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_checked(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_check_menu_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the check-menu-item role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_checked(obj)

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_ancestors(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_checked(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_color_chooser(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the color-chooser role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_value(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_value(obj)

        if self._is_where_am_i():
            result += self._generate_value_as_percentage(obj)

        result += self._generate_default_suffix(obj)
        return result

    def _generate_column_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the column-header role."""

        result = []
        if (
            self._get_prior_obj() != obj
            or self._is_where_am_i()
            or self._content_slice_is_partial(obj)
        ) and (text := self._generate_text_line(obj) or self._generate_text_substring(obj)):
            result += text
        if not result:
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_table_sort_order(obj)
        result += self._generate_pause(obj)
        result += self._generate_table_cell_row_index(obj)
        result += self._generate_pause(obj)
        result += self._generate_table_cell_column_index(obj)
        result += self._generate_default_suffix(obj)
        return self._generate_default_prefix(obj) + result

    def _generate_combo_box(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the combo-box role."""

        result = []
        value = self._generate_value(obj)
        if self._is_minimal():
            result += value
            result += self._generate_pause(obj)
            result += self._generate_position_in_list(obj)
            return result

        label_and_name = self._generate_accessible_label_and_name(obj)
        include_value = bool(value and value[0] and value[0] not in label_and_name)
        result += label_and_name
        result += self._generate_accessible_role(obj)
        if self._is_ancestor():
            if AXUtilities.is_editable(obj):
                text_substring = self._generate_text_substring(obj)
                if text_substring:
                    result += text_substring
                    return result
            result += self._generate_state_expanded(obj)
            return result

        if include_value:
            result += value
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return self._generate_default_prefix(obj) + result

    def _generate_comment(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the comment role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        if self._is_ancestor() or self._is_minimal():
            return result

        result += self._generate_pause(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_content_deletion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the content-deletion role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_start_of_deletion(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_start_of_deletion(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_content(obj)
        result += self._generate_pause(obj)
        result += self._generate_end_of_deletion(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_content_insertion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the content-insertion role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_start_of_insertion(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_start_of_insertion(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_content(obj)
        result += self._generate_pause(obj)
        result += self._generate_end_of_insertion(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_date_editor(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the date-editor role."""

        return self._generate_default_presentation(obj)

    def _generate_definition(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the definition role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_content(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_description_list(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the description-list role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_number_of_children(obj) or self._generate_accessible_role(
            obj,
        )
        result += self._generate_nesting_level(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_description_term(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the description-term role."""

        if self._is_ancestor() or self._is_minimal():
            return []

        result = self._generate_default_prefix(obj)

        if self._generate_text_substring(obj):
            result += self._generate_text_line(obj)
        else:
            result += self._generate_accessible_label_and_name(
                obj,
            ) or self._generate_text_line(obj)

        if self._context.announce_list:
            position = self._get_content_position(obj)
            if position.index + 1 < position.total:
                return result

            result += self._generate_accessible_role(obj)
            result += self._generate_pause(obj)
            result += self._generate_term_value_count(obj)
            result += self._generate_pause(obj)
            result += self._generate_position_in_list(obj)

        result += self._generate_default_suffix(obj)
        return result

    def _generate_description_value(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the description-value role."""

        if self._is_ancestor() or self._is_minimal():
            return []

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj) or self._generate_text_line(
            obj,
        )

        if self._context.announce_list:
            position = self._get_content_position(obj)
            if position.index + 1 < position.total:
                return result

            result += self._generate_accessible_role(obj)
            result += self._generate_pause(obj)
            result += self._generate_position_in_list(obj)

        result += self._generate_default_suffix(obj)
        return result

    def _generate_desktop_frame(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the desktop-frame role."""

        return self._generate_default_presentation(obj)

    def _generate_desktop_icon(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the desktop-icon role."""

        return self._generate_icon(obj)

    def _generate_dial(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the dial role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_value(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_value(obj)
        result += self._generate_state_required(obj)
        result += self._generate_value_as_percentage(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_dialog(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the dialog role."""

        result: list[SpeechItem] = []
        if self._get_prior_obj() == obj:
            result += self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        text = self._generate_text_expanding_embedded_objects(obj)
        if text and isinstance(text[0], str):
            # Don't repeat the name if the text starts with it.
            result.append(text[0].removeprefix(AXObject.get_name(obj)).strip())
        else:
            result += self._generate_accessible_static_text(obj)
        result += self._generate_default_suffix(obj, include_description=False)
        return result

    def _generate_directory_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the directory_pane role."""

        return self._generate_default_presentation(obj)

    def _generate_document(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for document-related roles."""

        prior_doc = None
        if prior_obj := self._get_prior_obj():
            prior_doc = AXUtilities.find_ancestor_by_role(
                prior_obj, AXUtilities.is_document, inclusive=True
            )

        result = self._generate_default_prefix(obj)
        if prior_doc != obj:
            result += self._generate_accessible_label_and_name(obj)
            result += self._generate_state_read_only(obj)
            result += self._generate_accessible_role(obj)

        result += self._generate_text_line(obj)

        if prior_doc != obj:
            result += self._generate_default_suffix(obj)
        return result

    def _generate_document_email(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-email role."""

        return self._generate_document(obj)

    def _generate_document_frame(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-frame role."""

        if self._is_leaving():
            return self._generate_leaving(obj)
        return self._generate_document(obj)

    def _generate_document_presentation(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-presentation role."""

        return self._generate_document(obj)

    def _generate_document_spreadsheet(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-spreadsheet role."""

        return self._generate_document(obj)

    def _generate_document_text(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-text role."""

        return self._generate_document(obj)

    def _generate_document_web(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the document-web role."""

        return self._generate_document(obj)

    def _generate_dpub(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for a DPUB landmark or section."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)

        if self._is_ancestor() or self._is_minimal():
            return result

        result += self._generate_pause(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_drawing_area(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the drawing-area role."""

        return self._generate_default_presentation(obj)

    def _generate_editbar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the editbar role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_read_only(obj)
        result += self._generate_pause(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(obj)
        result += self._generate_text_selection(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_embedded(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the embedded role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)

        if self._get_prior_obj() != obj:
            result += self._generate_text_expanding_embedded_objects(
                obj,
            ) or self._generate_accessible_static_text(obj)

        result += self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_entry(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the entry role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_read_only(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(
            obj,
        ) or self._generate_accessible_placeholder_text(obj)
        result += self._generate_text_selection(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_feed(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the feed role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        if (self._is_ancestor() or self._is_minimal()) and result:
            return result

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_number_of_children(obj) or self._generate_accessible_role(
            obj,
        )
        result += self._generate_default_suffix(obj)
        return result

    def _generate_file_chooser(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the file-chooser role."""

        return self._generate_dialog(obj)

    def _generate_filler(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the filler role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_font_chooser(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the font-chooser role."""

        return self._generate_dialog(obj)

    def _generate_footer(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the footer role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_footnote(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the footnote role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_form(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the form role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_accessible_label_and_name(obj) + self._generate_accessible_role(
                obj
            )

        result = self._generate_default_prefix(obj)
        if self._generate_text_substring(obj):
            result += self._generate_text_line(obj)
        else:
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_frame(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the frame role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_accessible_label_and_name(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_unfocused_dialog_count(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_glass_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the glass-pane role."""

        return self._generate_default_presentation(obj)

    def _generate_grouping(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the grouping role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        if (self._is_ancestor() or self._is_minimal()) and result:
            return result

        if self._generate_text_substring(obj):
            result += self._generate_text_line(obj)
        if not result:
            result += self._generate_accessible_label_and_name(obj)

        result += self._generate_accessible_static_text(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the header role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_heading(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the heading role."""

        result = self._generate_default_prefix(obj)
        if AXUtilities.has_presentable_text(obj):
            result += self._generate_text_content(obj)
        else:
            result += self._generate_accessible_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_html_container(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the html-container role."""

        return self._generate_default_presentation(obj)

    def _generate_icon(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the icon role."""

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_parent_role_name(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_image_description(
            obj,
        ) or self._generate_accessible_role(obj)
        result += self._generate_pause(obj)

        if self._is_where_am_i():
            result += self._generate_selected_item_count(obj)
            result += self._generate_pause(obj)
            result += self._generate_selected_items(obj)
        else:
            result += self._generate_position_in_list(obj)

        result += self._generate_state_unselected(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_image(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the image role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_image_map(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the image-map role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_info_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the info-bar role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_accessible_static_text(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_input_method_window(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the input-method-window role."""

        return self._generate_default_presentation(obj)

    def _generate_internal_frame(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the internal-frame role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_label(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the label role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label(obj)
        result += self._generate_text_content(obj) or self._generate_accessible_name(obj)
        result += self._generate_text_selection(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_landmark(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the landmark role."""

        if AXUtilities.is_dpub(obj):
            return self._generate_dpub(obj)

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            result = self._generate_accessible_role(obj)
            result += self._generate_accessible_label_and_name(obj)
            return result

        result = self._generate_default_prefix(obj)
        prior_obj = self._get_prior_obj()
        if prior_obj and obj != prior_obj and not AXUtilities.is_ancestor(prior_obj, obj):
            result += self._generate_accessible_role(obj)
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_text_line(obj)
        result += self._generate_pause(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_layered_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the layered-pane role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(
            obj,
        ) or self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_number_of_children(obj)

        if not self._is_where_am_i():
            return result

        result += self._generate_selected_item_count(obj)
        result += self._generate_pause(obj)
        result += self._generate_selected_items(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_level_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the level-bar role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_value(obj)

        result = []
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_value(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_link(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the link role."""

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_link_info(obj)
            result += self._generate_pause(obj)
            result += self._generate_link_site_description(obj)
            result += self._generate_pause(obj)
            result += self._generate_link_file_size(obj)
            return result

        result += self._generate_accessible_label_and_name(
            obj,
        ) or self._generate_text_content(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_list(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the list role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        if (self._is_ancestor() or self._is_minimal()) and result:
            return result

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_number_of_children(obj) or self._generate_accessible_role(
            obj,
        )
        if AXUtilities.is_gui_list(obj):
            result += self._generate_accessible_static_text(obj)
        else:
            result += self._generate_nesting_level(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_list_box(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the list-box role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)

        if not self._is_ancestor() and self._get_prior_obj() != obj:
            result += self._generate_focused_item(obj)
            result += self._generate_pause(obj)

        result += self._generate_state_multiselectable(obj)
        result += self._generate_number_of_children(obj) or self._generate_accessible_role(
            obj,
        )
        result += self._generate_default_suffix(obj)
        return result

    def _generate_list_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the list-item role."""

        result = self._generate_default_prefix(obj)
        if self._is_ancestor() or self._is_minimal():
            result += self._generate_state_checked_if_checkable(obj)
            result += self._generate_pause(obj)
            result += self._generate_state_expanded(obj)
            return result

        result += self._generate_text_line(obj) or self._generate_accessible_label_and_name(
            obj,
        )
        result += self._generate_accessible_role(obj)
        result += self._generate_state_checked_if_checkable(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_unselected(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_expanded(obj)
        if AXUtilities.is_focusable(obj):
            result += self._generate_descendants(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_pause(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_log(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the log role."""

        return self._generate_default_presentation(obj, include_text=True)

    def _generate_mark(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the mark role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_start_of_mark(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_start_of_mark(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_content(obj)
        result += self._generate_pause(obj)
        result += self._generate_end_of_mark(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_marquee(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the marquee role."""

        return self._generate_default_presentation(obj, include_text=True)

    def _generate_math(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the math role."""

        if speech := math_presenter.get_presenter().expand_embedded_math(obj):
            result: list[SpeechItem] = [speech]
            result.extend(self.voice(DEFAULT, obj=obj))
            return result

        return self._generate_default_presentation(obj)

    def _generate_menu(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the menu role."""

        result = self._generate_default_prefix(obj)
        if self._is_ancestor() or self._is_minimal():
            result += self._generate_accessible_label_and_name(obj)
            result += self._generate_accessible_role(obj)
            return result

        if self._is_where_am_i():
            result += self._generate_ancestors(obj) or self._generate_parent_role_name(
                obj,
            )
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_menu_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the menu-bar role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_menu_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the menu-item role."""

        is_ancestor = self._is_ancestor()
        if is_ancestor and self._get_reason() == PresentationReason.FOCUS_CHANGE:
            return []

        if is_ancestor or self._is_minimal():
            return self._generate_state_expanded(obj)

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_ancestors(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_checked_if_checkable(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_notification(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the notification role."""

        # TODO - JD: Should this instead or also be using the logic in get_notification_content()?
        result = []
        result += self._generate_accessible_role(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_expanding_embedded_objects(
            obj,
        ) or self._generate_accessible_static_text(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_option_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the option-pane role."""

        return self._generate_default_presentation(obj)

    def _generate_page(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the page role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_read_only(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_page_tab(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the page-tab role."""

        if self._is_ancestor():
            result = self._generate_accessible_label_and_name(obj)
            if result:
                result += self._generate_accessible_role(obj)
            return result

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_page_tab_list(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the page-tab-list role."""

        return self._generate_default_presentation(obj)

    def _generate_panel(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the panel role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        if (self._is_ancestor() or self._is_minimal()) and result:
            return result

        if self._generate_text_substring(obj):
            result += self._generate_text_line(obj)
        if not result:
            result += self._generate_accessible_label_and_name(obj)

        result += self._generate_accessible_static_text(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_paragraph(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the paragraph role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        read_only = self._generate_state_read_only(obj)
        result += read_only
        if read_only:
            result += self._generate_accessible_role(obj)
        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(obj)
        if not read_only:
            result += self._generate_accessible_role(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_password_text(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the password-text role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_text_selection(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_popup_menu(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the popup-menu role."""

        return self._generate_menu(obj)

    def _generate_progress_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the progress-bar role."""

        result: list[SpeechItem] = []
        result += self._generate_progress_bar_index(obj)
        if self._get_prior_obj() != obj:
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_progress_bar_value(obj) or self._generate_accessible_role(
            obj,
        )
        result += self._generate_default_suffix(obj)
        return result

    def _generate_push_button(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the push-button role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_expanded(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_push_button_menu(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the push-button-menu role."""

        return self._generate_push_button(obj)

    def _generate_radio_button(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the radio-button role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_selected_for_radio_button(obj)

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_radio_button_group(obj)
        else:
            result += self._generate_new_radio_button_group(obj)

        result += self._generate_pause(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_selected_for_radio_button(obj)
        result += self._generate_accessible_role(obj)
        if not AXUtilities.is_focused(obj):
            return result

        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_radio_menu_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the radio-menu-item role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_selected_for_radio_button(obj)

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_ancestors(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_selected_for_radio_button(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_accelerator(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_rating(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the rating role."""

        return self._generate_default_presentation(obj)

    def _generate_region(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the region landmark role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        prior_obj = self._get_prior_obj()
        if prior_obj and obj != prior_obj and not AXUtilities.is_ancestor(prior_obj, obj):
            name = self._generate_accessible_label_and_name(obj)
            if name:
                result += name
                result += self._generate_accessible_role(obj)

        if self._is_ancestor() or self._is_minimal():
            return result

        result += self._generate_pause(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_root_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the root-pane role."""

        return self._generate_default_presentation(obj)

    def _generate_row_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the row-header role."""

        result = self._generate_default_prefix(obj)
        if (
            self._get_prior_obj() != obj
            or self._is_where_am_i()
            or self._content_slice_is_partial(obj)
        ) and (text := self._generate_text_line(obj) or self._generate_text_substring(obj)):
            result += text
        if not result:
            result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_table_sort_order(obj)
        result += self._generate_pause(obj)
        result += self._generate_table_cell_row_index(obj)
        result += self._generate_pause(obj)
        result += self._generate_table_cell_column_index(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_ruler(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the ruler role."""

        return self._generate_default_presentation(obj)

    def _generate_scroll_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the scroll-bar role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_value(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_value(obj)
        result += self._generate_value_as_percentage(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_scroll_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the scroll-pane role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_section(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the section role."""

        if AXUtilities.is_dpub(obj):
            return self._generate_dpub(obj)

        result = self._generate_default_prefix(obj)
        if AXUtilities.is_focusable(obj) and (
            AXUtilities.has_explicit_name(obj) or self._context.in_focus_mode
        ):
            result += self._generate_accessible_label_and_name(obj)
            result += self._generate_pause(obj)
        if self._is_ancestor():
            return result

        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_separator(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the separator role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)

        if self._is_ancestor() or self._is_minimal():
            return result

        result += (
            self._generate_accessible_label_and_name(obj)
            or self._generate_text_content(obj)
            or self._generate_value(obj)
        )
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_slider(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the slider role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_value(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_value(obj)
        result += self._generate_value_as_percentage(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_spin_button(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the spin-button role."""

        value = []
        if self._get_content_string(obj) == "" and not AXUtilities.is_editable(obj):
            value = self._generate_value(obj)

        if self._is_ancestor() or self._is_minimal():
            return value or self._generate_text_content(obj) or self._generate_value(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += value or self._generate_text_content(obj) or self._generate_value(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_split_pane(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the split-pane role."""

        if self._is_minimal():
            return self._generate_value(obj)
        if self._is_ancestor():
            return []

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)

        value = AXValue.get_current_value_text(obj)
        percent = None if self._only_speak_displayed_text() else AXValue.get_value_as_percent(obj)
        if value and (percent is None or value != str(percent)):
            result.append(value)
            result.extend(self.voice(DEFAULT, obj=obj))
        if percent is not None:
            result.append(self._render(messages.PERCENTAGE, percent))
            result.extend(self.voice(SYSTEM, obj=obj))

        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_static(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the static role."""

        result = self._generate_default_prefix(obj)
        if AXUtilities.is_code(obj):
            result += self._generate_start_of_code(obj)
            result += self._generate_text_indentation(obj)
            result += self._generate_text_line(obj)
            if end := self._generate_end_of_code(obj):
                result += self._generate_pause(obj)
                result += end
        else:
            result += self._generate_text_content(obj) or self._generate_accessible_name(
                obj,
            )
        result += self._generate_accessible_role(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_status_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the status-bar role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)

        if self._is_ancestor() or self._is_minimal():
            return result

        content = self._generate_descendants(obj) or self._generate_text_content(
            obj,
        )
        if not content and AXObject.get_child_count(obj) == 1:
            content = self._generate_text_content(AXObject.get_child(obj, 0))
        if content:
            result += self._generate_pause(obj) + content

        result += self._generate_default_suffix(obj)
        return result

    def _generate_subscript(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the subscript role."""

        result = []
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_suggestion(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the suggestion role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_accessible_role(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_text_content(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_superscript(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the superscript role."""

        result = []
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_switch(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the switch role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_checked_for_switch(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_checked_for_switch(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_table(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the table role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_pause(obj)
        result += self._generate_table_size(obj)
        result += self._generate_default_suffix(obj)
        return result

    @log_generator_output
    def _generate_table_cell_contents(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates the core speech for the table-cell role."""

        # TODO - JD: There should be separate generators for each type of cell.
        result = self._generate_default_prefix(obj)
        result += self._generate_table_cell_row_header(obj)
        result += self._generate_table_cell_column_header(obj)
        result += self._generate_state_checked_for_cell(obj)
        result += (
            self._generate_real_active_descendant_displayed_text(obj)
            or self._generate_accessible_label_and_name(obj)
            or self._generate_accessible_image_description(obj)
        )
        result += self._generate_state_expanded(obj)
        result += self._generate_number_of_children(obj)
        result += self._generate_state_required(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_tree_item_level(obj)
        if not self._reading_row:
            result += self._generate_state_unselected(obj)
        result += self._generate_default_suffix(obj)

        if (
            not (result and result[0])
            and self._context.speak_blank_lines
            and not self._reading_row
            and not self._is_ancestor()
        ):
            result.append(self._render(messages.BLANK))
            if result:
                result.extend(self.voice(DEFAULT, obj=obj))
        elif has_formula := self._generate_has_formula(obj):
            result.extend(self._generate_pause(obj))
            result.extend(has_formula)

        return result

    def _generate_table_cell(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the table-cell role."""

        if self._is_minimal():
            result = self._generate_state_checked_for_cell(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += self._generate_state_expanded(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += self._generate_number_of_children(obj)
            return result

        if self._is_ancestor():
            result = self._generate_table_cell_row_header(obj)
            result += self._generate_table_cell_column_header(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += self._generate_table_cell_row_index(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += self._generate_table_cell_column_index(obj)
            return result

        if self._is_where_am_i():
            result = self._generate_accessible_role(obj)
            result += self._combine_cell_results(obj)
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += self._generate_table_cell_position(obj)
            return result

        result = self._combine_cell_results(obj)
        if coordinates := self._generate_table_cell_coordinates(obj):
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += coordinates
        if span := self._generate_table_cell_span(obj):
            if result and not isinstance(result[-1], Pause):
                result += self._generate_pause(obj)
            result += span
        return result

    def _generate_table_column_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the table-column-header role."""

        return self._generate_default_presentation(obj, include_sort_order=True)

    def _generate_table_row(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the table-row role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_expanded(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(
            obj,
        ) or self._generate_text_content(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_expanded(obj)
        result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_table_row_header(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the table-row-header role."""

        return self._generate_default_presentation(obj, include_sort_order=True)

    def _generate_tearoff_menu_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tearoff-menu-item role."""

        return self._generate_menu_item(obj)

    def _generate_terminal(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the terminal role."""

        result = self._generate_default_prefix(obj)
        if not self._is_where_am_i():
            return result + self._generate_text_line(obj)

        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_text_line(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_text(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the text role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_state_read_only(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_pause(obj)
        result += self._generate_text_indentation(obj)
        result += self._generate_text_line(
            obj,
        ) or self._generate_accessible_placeholder_text(obj)
        result += self._generate_text_selection(obj)
        result += self._generate_state_required(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_invalid(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_timer(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the timer role."""

        return self._generate_default_presentation(obj, include_text=True)

    def _generate_title_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the title-bar role."""

        return self._generate_default_presentation(obj)

    def _generate_toggle_button(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the toggle-button role."""

        if self._is_ancestor() or self._is_minimal():
            return self._generate_state_expanded(obj) or self._generate_state_pressed(
                obj,
            )

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_state_expanded(obj) or self._generate_state_pressed(
            obj,
        )
        result += self._generate_state_sensitive(obj)
        result += self._generate_pause(obj)
        result += self._generate_keyboard_mnemonic(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_tool_bar(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tool-bar role."""

        return self._generate_default_presentation(obj)

    def _generate_tool_tip(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tool-tip role."""

        if self._is_leaving():
            return self._generate_leaving(obj)

        if self._is_ancestor() or self._is_minimal():
            return self._generate_accessible_role(obj)

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_role(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_tree(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tree role."""

        return self._generate_default_presentation(obj)

    def _generate_tree_item(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tree-item role."""

        if self._is_ancestor():
            return self._generate_state_expanded(obj)

        if self._get_reason() == PresentationReason.CHECKED_STATE_CHANGE:
            return self._generate_state_checked_if_checkable(obj)

        if self._is_minimal():
            return self._generate_state_expanded(obj)

        result = self._generate_default_prefix(obj)
        if self._is_where_am_i():
            result += self._generate_ancestors(obj)
            result += self._generate_pause(obj)

        result += self._generate_accessible_label_and_name(
            obj,
        ) or self._generate_text_content(obj)
        result += self._generate_state_checked_if_checkable(obj)
        result += self._generate_pause(obj)
        result += self._generate_state_expanded(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_position_in_list(obj)
        if result and not isinstance(result[-1], Pause):
            result += self._generate_pause(obj)
        result += self._generate_tree_item_level(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_tree_table(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the tree-table role."""

        return self._generate_default_presentation(obj)

    def _generate_unknown(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the unknown role."""

        result = self._generate_default_prefix(obj)
        result += self._generate_accessible_label_and_name(obj)
        result += self._generate_default_suffix(obj)
        return result

    def _generate_video(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the video role."""

        return self._generate_default_presentation(obj)

    def _generate_viewport(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the viewport role."""

        return self._generate_default_presentation(obj)

    def _generate_window(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Generates speech for the window role."""

        return self._generate_default_presentation(obj)

    def generate_contents(
        self,
        contents: list[tuple[Atspi.Accessible, int, int, str]],
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a list of [obj, start, end, string] contents."""

        self._context = context
        result: list[SpeechItem] = []
        for content in contents:
            obj, start, end, text = content
            if not text:
                continue

            announce_formatting = self._should_announce_attribute_changes(obj)
            check_attributes = announce_formatting or AXUtilities.is_editable(obj)
            links = AXUtilities.get_inline_link_ranges(obj, start, end)
            if (
                links
                and context.auto_language_switching_content
                and context.voice_set_languages
                and not self._is_say_all()
            ):
                check_attributes = True
            if check_attributes or links:
                utterances = self._generate_text_with_attribute_changes(
                    obj,
                    start,
                    end,
                    text,
                    announce_formatting=announce_formatting,
                    check_attributes=check_attributes,
                    links=links,
                )
                if utterances:
                    result.append(utterances)
                    if end >= AXText.get_character_count(obj):
                        result.append(self._generate_accessible_role(obj))
                    continue

            voices = self.voice(obj=obj, string=text)
            text = speech_presenter.get_presenter().adjust_for_presentation(obj, text)
            result.append([text, *voices])
            if end >= AXText.get_character_count(obj):
                result.append(self._generate_accessible_role(obj))

        if not result or (
            len(result) == 1 and isinstance(result[0], list) and result[0][0] == "\n"
        ):
            if self._is_say_all() or not self._context.speak_blank_lines or self._is_ancestor():
                string = ""
            else:
                string = self._render(messages.BLANK)
            result = [[string, *self.voice(DEFAULT)]]

        return result

    def _get_attribute_change_descriptions(
        self,
        obj: Atspi.Accessible,
        run_start: int,
        run_end: int,
        prev_attrs: dict[str, str],
        curr_attrs: dict[str, str],
    ) -> list[str]:
        """Returns descriptions for presentable attribute changes between two runs."""

        excluded = {AXTextAttribute.TEXT_DECORATION, AXTextAttribute.INVALID}
        allowed = [
            attr
            for attr in text_attribute_manager.get_manager().get_resolved_attributes_to_speak()
            if attr not in excluded
        ]

        changes: dict[AXTextAttribute, str | None] = {}
        for key in sorted(set(prev_attrs) | set(curr_attrs)):
            if prev_attrs.get(key) == curr_attrs.get(key):
                continue
            attr = AXTextAttribute.from_string(key)
            if attr is None or attr not in allowed or attr in changes:
                continue
            changes[attr] = curr_attrs.get(key)

        if not changes:
            return []

        redundant = AXUtilities.get_redundant_text_attributes(
            obj, run_start, run_end, changed=changes.keys()
        )
        descriptions = []
        for attr in allowed:
            if attr not in changes or attr in redundant:
                continue
            if desc := attr.get_change_description(
                changes[attr], use_color_names=self._context.use_color_names
            ):
                descriptions.append(desc)
        return descriptions

    # TODO - JD: generate_line duplicates _generate_text_line. speak_line (the sole
    # caller of generate_line) should be consolidated with the _generate_text_line
    # path used by present_object/generate_speech so there is one code path for
    # line presentation.
    def generate_line(
        self,
        obj: Atspi.Accessible,
        start_offset: int,
        end_offset: int,
        line: str,
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a line of text, handling language splitting and voice selection."""

        self._context = context

        if not line or line == "\n":
            if not self._context.speak_blank_lines:
                return []
            return [self._render(messages.BLANK), *self.voice(DEFAULT)]

        return self._generate_text_with_attribute_changes(
            obj,
            start_offset,
            end_offset,
            line,
            announce_formatting=self._should_announce_attribute_changes(obj),
            links=AXUtilities.get_inline_link_ranges(obj, start_offset, end_offset),
        )

    def generate_phrase(
        self,
        obj: Atspi.Accessible,
        start_offset: int,
        end_offset: int,
        phrase: str,
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a phrase of text with voice selection and text adjustment."""

        self._context = context
        presenter = speech_presenter.get_presenter()
        text = presenter.adjust_for_presentation(obj, phrase, start_offset)
        if not text:
            return []

        attrs = AXText.get_text_attributes_at_offset(
            obj, start_offset, need_paragraph_attributes=False
        )[0]
        lang = attrs.get("language", "")
        dialect = ""
        if "-" in lang:
            lang, dialect = lang.split("-", 1)

        voice = self.voice(obj=obj, string=text, language=lang, dialect=dialect)
        self.adjust_voice_for_presentation(obj, voice)
        return [text, *voice]

    def generate_word(
        self,
        obj: Atspi.Accessible,
        offset: int,
        context: SpeechGeneratorContext,
    ) -> list[SpeechItem]:
        """Generates speech for a word at offset. Overridden by web for DOM-walking."""

        return []
