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


"""Produces braille presentation for accessible objects."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from orca import braille, braille_generator, debug
from orca.ax_object import AXObject
from orca.ax_text import AXText
from orca.ax_utilities import AXUtilities

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import ParamSpec, TypeVar

    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    from . import script

    _P = ParamSpec("_P")
    _R = TypeVar("_R")


class BrailleGenerator(braille_generator.BrailleGenerator):
    """Produces braille presentation for accessible objects."""

    # Type annotation to override the base class script type
    _script: script.Script

    @staticmethod
    def log_generator_output(func: Callable[_P, _R]) -> Callable[_P, _R]:
        """Decorator for logging."""

        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            result = func(*args, **kwargs)
            tokens = ["SOFFICE BRAILLE GENERATOR:", func.__name__, ":", result]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return result

        return wrapper

    @log_generator_output
    def _generate_accessible_role(self, obj: Atspi.Accessible) -> list[str]:
        if self._script.utilities.is_document(obj):
            return []

        return super()._generate_accessible_role(obj)

    @log_generator_output
    def _generate_accessible_name(self, obj: Atspi.Accessible) -> list[str]:
        if AXUtilities.is_table_cell_or_header(obj) and self._script.utilities.in_document_content(
            obj
        ):
            # Currently the coordinates of the cell are exposed as the name.
            return []
        return super()._generate_accessible_name(obj)

    @log_generator_output
    def _generate_text_content(self, obj: Atspi.Accessible) -> list[str]:
        result = super()._generate_text_content(obj)
        if result:
            return result
        if not AXUtilities.is_table_cell_or_header(obj):
            return result
        if AXUtilities.is_editable(obj):
            return result

        document = self._script.utilities.get_document_for_object(obj)
        if document is None or not AXUtilities.is_document_text(document):
            return []

        paragraphs = []
        for child in AXObject.iter_children(obj, AXUtilities.is_paragraph):
            paragraphs.extend(super()._generate_text_content(child))
        return [" ".join(paragraphs)] if paragraphs else []

    @log_generator_output
    def _generate_table_cell_contents(self, obj: Atspi.Accessible) -> list[braille.Region]:
        if not self._script.utilities.in_document_content(obj):
            return super()._generate_table_cell_contents(obj)

        if not AXObject.get_child_count(obj):
            result = super()._generate_table_cell_contents(obj)
        else:
            result = []
            original_context = self._context
            for child in AXObject.iter_children(obj):
                self._context = replace(original_context, prior_obj=child)
                result.extend(self.generate(child))
            self._context = original_context

        if not AXUtilities.is_spreadsheet_cell(obj):
            return result

        object_text = AXText.get_substring(obj, 0, -1)
        cell_name = AXUtilities.get_label_for_cell_coordinates(
            obj,
        ) or AXObject.get_name(obj)
        return [braille.Component(obj, f"{object_text} {cell_name}")]
