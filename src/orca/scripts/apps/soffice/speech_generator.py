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

"""Produces speech presentation for accessible objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

from orca import debug, messages, speech_generator, table_navigator
from orca.ax_object import AXObject
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities
from orca.enums import PresentationReason

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import ParamSpec, TypeVar

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from orca.speech_generator import SpeechItem

    from . import script

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


class SpeechGenerator(speech_generator.SpeechGenerator):
    """Produces speech presentation for accessible objects."""

    # Type annotation to override the base class script type
    _script: script.Script

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["SOFFICE SPEECH GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return result

        return wrapper

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXUtilities.is_table_cell_or_header(obj) and self._script.utilities.in_document_content(
            obj
        ):
            # Currently the coordinates of the cell are exposed as the name.
            return []
        return super()._generate_accessible_name(obj)

    @log_generator_output
    def _generate_text_content(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        result = super()._generate_text_content(obj)
        if result:
            return result
        if not AXUtilities.is_table_cell_or_header(obj):
            return result
        if AXUtilities.is_editable(obj):
            return result

        document = self._script.utilities.get_document_for_object(obj)
        if document is not None and AXUtilities.is_document_text(document):
            for child in AXObject.iter_children(obj, AXUtilities.is_paragraph):
                result.extend(super()._generate_text_content(child))
        return result

    @log_generator_output
    def _generate_text_line(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXUtilities.is_combo_box(obj):
            if entry := AXUtilities.get_text_input(obj):
                return super()._generate_text_line(entry)
            return []

        # TODO - JD: The SayLine, etc. code should be generated and not put
        # together in the scripts. In addition, the voice crap needs to go
        # here. Then it needs to be removed from the scripts.
        if AXObject.supports_text(obj):
            text = AXText.get_line_at_offset(obj)[0]
            if not text:
                if placeholder := self._generate_accessible_placeholder_text(obj):
                    return placeholder
                result: list[SpeechItem] = [self._render(messages.BLANK)]
                result.extend(self.voice(string=text, obj=obj))
                return result

        return super()._generate_text_line(obj)

    @log_generator_output
    def _generate_state_pressed(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Treat toggle buttons in the toolbar specially. This is so we can
        have more natural sounding speech such as "bold on", "bold off", etc."""

        if not AXUtilities.is_toggle_button(obj, self._get_resolved_role()):
            return []

        if not AXUtilities.is_tool_bar(AXObject.get_parent(obj)):
            return super()._generate_state_pressed(obj)

        if AXUtilities.is_checked(obj):
            result: list[SpeechItem] = [self._render(messages.ON)]
        else:
            result = [self._render(messages.OFF)]
        result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
        return result

    def _generate_too_long(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        """Returns speech for characters that extend beyond the cell's rect."""

        if self._only_speak_displayed_text():
            return []

        too_long_count = AXUtilities.get_character_overflow_count(obj)
        if not too_long_count:
            return []

        result: list[SpeechItem] = [self._render(messages.CHARACTERS_TOO_LONG, too_long_count)]
        result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
        return result

    @log_generator_output
    def _generate_table_cell_contents(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if self._is_say_all():
            return []

        result = super()._generate_table_cell_contents(obj)
        if not self._script.utilities.in_document_content(obj):
            return result

        if not AXUtilities.is_spreadsheet_cell(obj):
            if table_navigator.get_navigator().last_input_event_was_navigation_command():
                return result

            if self._context.announce_cell_coordinates:
                result.append(AXObject.get_name(obj))
                result.extend(self.voice(speech_generator.SYSTEM, obj=obj))
            return result

        if (
            self._context.announce_spreadsheet_cell_coordinates
            or self._get_reason() == PresentationReason.WHERE_AM_I_BASIC
        ):
            label = AXUtilities.get_label_for_cell_coordinates(
                obj,
            ) or AXObject.get_name(obj)
            result.append(label)
            result.extend(self.voice(speech_generator.SYSTEM, obj=obj))

        if self._script.utilities.should_read_full_row(obj, self._get_prior_obj()):
            if AXUtilities.cell_row_changed(obj):
                return result

        too_long = self._generate_too_long(obj)
        if too_long:
            result.extend(self._generate_pause(obj))
            result.extend(too_long)

        if result == speech_generator.PAUSE:
            result = [self._render(messages.BLANK)]
            result.extend(self.voice(speech_generator.DEFAULT, obj=obj))

        return result

    @log_generator_output
    def _generate_new_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXUtilities.is_spreadsheet_cell(
            obj,
        ) and AXUtilities.is_document_panel(AXObject.get_parent(self._get_prior_obj())):
            return []

        return super()._generate_new_ancestors(obj)

    @log_generator_output
    def _generate_old_ancestors(self, obj: Atspi.Accessible) -> list[SpeechItem]:
        if AXUtilities.is_spreadsheet_cell(self._get_prior_obj()):
            return []

        return super()._generate_old_ancestors(obj)
