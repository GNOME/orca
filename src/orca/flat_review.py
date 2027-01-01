# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2016-2025 Igalia, S.L.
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

"""Provides the default implementation for flat review for Orca."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from . import (
    braille,
    braille_presenter,
    debug,
    focus_manager,
    object_properties,
    presentables,
    script_manager,
    speech_presenter,
)
from .ax_component import AXComponent
from .ax_object import AXObject
from .ax_text import AXText
from .ax_utilities import AXUtilities

if TYPE_CHECKING:
    from .scripts import default


class Char:
    """A character's worth of presentable information."""

    def __init__(self, word: Word, start_offset: int, string: str) -> None:
        """Creates a new char.

        Arguments:
        - word: the Word instance this belongs to
        - start_offset: the start offset with respect to the accessible object
        - string: the char string
        """

        self._word: Word = word
        self._start_offset: int = start_offset
        self._string: str = string
        self._rect: Atspi.Rect | None = None

    def __str__(self) -> str:
        text = self._string.replace("\n", "\\n")
        rect = self.get_rect()
        rect_string = f"({rect.x}, {rect.y}, {rect.width}, {rect.height})"
        return f"CHAR: '{text}' ({self._start_offset}-{self._start_offset + 1}) rect: {rect_string}"

    def get_string(self) -> str:
        """Returns the string being displayed for this Char."""

        return self._string

    def get_start_offset(self) -> int:
        """Returns the start offset of this Char with respect to the accessible object."""

        return self._start_offset

    def get_rect(self) -> Atspi.Rect:
        """Returns the Atspi.Rect instance representing the extents of this Char."""

        if self._rect is None:
            obj = self._word.get_object()
            self._rect = AXText.get_character_rect(obj, self._start_offset)

        return self._rect


class Word:
    """A single chunk (word or object) of presentable information."""

    _ZERO_WIDTH_NO_BREAK_SPACE = "\ufeff"

    def __init__(self, zone: Zone, start_offset: int, string: str) -> None:
        """Creates a new Word.

        Arguments:
        - zone: the Zone instance this belongs to
        - start_offset: the start offset with respect to the accessible object
        - string: the word string
        """

        self._zone: Zone = zone
        self._start_offset: int = start_offset
        self._string: str = string
        self._rect: Atspi.Rect | None = None
        self._characters: dict[int, Char] = {}

    def __str__(self) -> str:
        text = self._string.replace("\n", "\\n")
        rect = self.get_rect()
        rect_string = f"({rect.x}, {rect.y}, {rect.width}, {rect.height})"
        return (
            f"WORD: '{text}' ({self._start_offset}-{self._start_offset + len(self._string)}) "
            f"rect: {rect_string}"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Word):
            return False

        if (
            self._zone != other._zone
            or self._start_offset != other._start_offset
            or self._string != other._string
        ):
            return False

        this_rect = self.get_rect()
        other_rect = other.get_rect()
        return (
            this_rect.x == other_rect.x
            and this_rect.y == other_rect.y
            and this_rect.width == other_rect.width
            and this_rect.height == other_rect.height
        )

    def __hash__(self) -> int:
        return hash((self._zone, self._start_offset, self._string))

    def get_characters(self) -> list[Char]:
        """Returns a list of Char instances for this Word."""

        if not self._characters:
            for char_str, i in AXText.split_into_whole_characters(self._string):
                if char_str == Word._ZERO_WIDTH_NO_BREAK_SPACE:
                    continue
                self._characters[i] = Char(self, i + self._start_offset, char_str)

        return list(self._characters.values())

    def get_character_at_index(self, index: int) -> Char | None:
        """Returns the Char at the specified index with respect to this Word."""

        characters = self.get_characters()
        if not 0 <= index < len(characters):
            return None

        return characters[index]

    def get_start_offset(self) -> int:
        """Returns the start offset of this Word with respect to the accessible object."""

        return self._start_offset

    def get_relative_offset(self, offset: int) -> int:
        """Returns the char offset with respect to this word or -1."""

        if self._start_offset <= offset < self._start_offset + len(self._string):
            starts = [char.get_start_offset() for char in self.get_characters()]
            return sum(1 for start in starts if start <= offset) - 1

        return -1

    def get_visible_length(self) -> int:
        """Returns the length of this Word's string without zero-width no-break spaces."""

        return len(self._string) - self._string.count(Word._ZERO_WIDTH_NO_BREAK_SPACE)

    def get_visible_offset(self, index: int) -> int:
        """Returns the offset of the Char at index without zero-width no-break spaces."""

        if (char := self.get_character_at_index(index)) is None:
            return self.get_visible_length()

        before = self._string[: char.get_start_offset() - self._start_offset]
        return len(before) - before.count(Word._ZERO_WIDTH_NO_BREAK_SPACE)

    def get_string(self) -> str:
        """Returns the string being displayed for this Word."""

        return self._string

    def get_rect(self) -> Atspi.Rect:
        """Returns the Atspi.Rect instance representing the extents of this Word."""

        if self._rect is None:
            self._rect = self._zone.get_word_rect(self._start_offset, self._string)
        return self._rect

    def get_object(self) -> Atspi.Accessible:
        """Returns the accessible object associated with this Word's zone."""

        return self._zone.get_object()


class Zone:
    """Represents text that is a portion of a single horizontal line."""

    WORDS_RE = re.compile(r"(\S+\s*)")

    def __init__(
        self, obj: Atspi.Accessible, string: str, rect: Atspi.Rect, *, role: str = ""
    ) -> None:
        """Creates a new Zone.

        Arguments:
        - obj: the Accessible associated with this Zone
        - string: the string being displayed for this Zone
        - rect: an Atspi.Rect instance representing the extents of this Zone
        - role: the role appended to this Zone
        """

        self._obj: Atspi.Accessible = obj
        self._start_offset: int = 0
        self._role = role
        self._string = (
            presentables.ReviewText.join_parts([string, role])
            if string and role
            else string or role
        )
        self._rect: Atspi.Rect = rect
        self._words: list[Word] = []
        self._line: Line | None = None
        self._braille_region: braille.Region | None = None
        self._word_rect_cache: dict[tuple[int, int], Atspi.Rect] = {}
        self._word_index_map: dict[tuple[int, str], int] = {}  # (start_offset, string) -> index

    def __str__(self) -> str:
        text = self._string.replace("\n", "\\n")
        return f"ZONE: '{text}' {AXObject.get_role_name(self._obj)}"

    def get_line(self) -> Line | None:
        """Returns the line containing this zone."""

        return self._line

    def set_line(self, line: Line) -> None:
        """Sets the line containing this zone."""

        self._line = line

    def _can_cache_braille_region(self) -> bool:
        """Returns True if we can cache the braille region for this Zone."""

        if AXUtilities.is_editable(self._obj):
            return False

        return not AXObject.supports_value(self._obj)

    def get_braille_region(self) -> braille.Region | None:
        """Returns the braille region for this Zone."""

        if self._braille_region is not None:
            return self._braille_region

        region = braille.ReviewComponent(self._obj, self._string, 0, self)
        if self._can_cache_braille_region():
            self._braille_region = region
        return region

    def get_string(self) -> str:
        """Returns the string being displayed for this Zone."""

        return self._string

    def get_words(self) -> list[Word]:
        """Returns the list of Words in this Zone."""

        if self._words:
            return self._words

        # TODO - JD: For now, don't fake character and word extents.
        # The main goal is to improve reviewability.
        for i, word in enumerate(re.finditer(self.WORDS_RE, self._string)):
            text = word.group()
            if isinstance(self._role, presentables.ReviewText):
                offset = word.start() - (len(self._string) - len(self._role))
                if offset >= 0:
                    text = self._role.get_word(text, offset)
            word_obj = Word(self, word.start(), text)
            self._words.append(word_obj)
            key = (word_obj.get_start_offset(), word_obj.get_string())
            self._word_index_map[key] = i

        return self._words

    def get_index_of_word(self, word: Word) -> int:
        """Returns the index of the specified Word with respect to this Zone."""

        # orca-rules: unused-return-value - Populate the word index.
        self.get_words()
        key = (word.get_start_offset(), word.get_string())
        return self._word_index_map.get(key, -1)

    def get_object(self) -> Atspi.Accessible:
        """Returns the accessible object associated with this Zone."""

        return self._obj

    def get_rect(self) -> Atspi.Rect:
        """Returns the Atspi.Rect instance representing the extents of this Zone."""

        return self._rect

    def get_word_rect(self, start_offset: int, string: str) -> Atspi.Rect:
        """Returns the rectangle for a word within this zone."""

        cache_key = (start_offset, len(string))
        if cache_key in self._word_rect_cache:
            return self._word_rect_cache[cache_key]

        # TODO - JD: For now, don't fake character and word extents.
        # The main goal is to improve reviewability.
        rect = self._rect
        self._word_rect_cache[cache_key] = rect
        return rect

    def on_same_line(self, zone: Zone, pixel_delta: int = 5) -> bool:
        """Returns True if we treat this Zone and zone as being on one line."""

        if AXUtilities.is_scroll_bar(self._obj) or AXUtilities.is_scroll_bar(zone.get_object()):
            return self._obj == zone.get_object()

        this_rect = self._rect
        zone_rect = zone.get_rect()
        if this_rect.width == 0 and this_rect.height == 0:
            return zone_rect.y <= this_rect.y <= zone_rect.y + zone_rect.height

        if zone_rect.width == 0 and zone_rect.height == 0:
            return this_rect.y <= zone_rect.y <= this_rect.y + this_rect.height

        highest_bottom = min(this_rect.y + this_rect.height, zone_rect.y + zone_rect.height)
        lowest_top = max(this_rect.y, zone_rect.y)
        if lowest_top >= highest_bottom:
            return False

        this_middle = this_rect.y + this_rect.height / 2
        zone_middle = zone_rect.y + zone_rect.height / 2
        return abs(this_middle - zone_middle) <= pixel_delta

    def get_start_offset(self) -> int:
        """Returns the start offset of this Zone with respect to the accessible object."""

        return self._start_offset

    def get_end_offset(self) -> int:
        """Returns the end offset of this Zone with respect to the accessible object."""

        return self._start_offset + len(self._string)

    def get_word_at_offset(self, char_offset: int) -> tuple[Word | None, int]:
        """Returns the Word at the specified offset with respect to the accessible object."""

        tokens = ["FLAT REVIEW: Searching for word at offset", char_offset]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        words = self.get_words()
        for word in words:
            tokens = ["FLAT REVIEW: Checking", word]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

            offset = word.get_relative_offset(char_offset)
            if offset >= 0:
                return word, offset

        if self.get_end_offset() == char_offset and words:
            last_word = words[-1]
            return last_word, len(last_word.get_characters())

        return None, -1

    def has_caret(
        self, _caret_offset: int | None = None, _character_count: int | None = None
    ) -> bool:
        """Returns True if this Zone contains the caret."""

        return False

    def word_with_caret(self, _caret_offset: int | None = None) -> tuple[Word | None, int]:
        """Returns the Word and relative offset with the caret."""

        return None, -1


class TextZone(Zone):
    """A Zone whose purpose is to display text of an object."""

    def __init__(
        self,
        obj: Atspi.Accessible,
        start_offset: int,
        string: str,
        rect: Atspi.Rect,
    ) -> None:
        """Creates a new TextZone.

        Arguments:
        - obj: the Accessible associated with this Zone
        - string: the string being displayed for this Zone
        - rect: an Atspi.Rect instance representing the extents of this Zone
        """

        super().__init__(obj, string, rect)
        self._start_offset: int = start_offset
        self._word_rect_cache: dict[tuple[int, int], Atspi.Rect] = {}

    def __str__(self) -> str:
        text = self._string.replace("\n", "\\n")
        return f"TEXT ZONE: '{text}' {AXObject.get_role_name(self._obj)}"

    def _can_cache_braille_region(self) -> bool:
        """Returns True if we can cache the braille region for this Zone."""

        if AXUtilities.is_editable(self._obj) or AXUtilities.is_terminal(self._obj):
            return False

        return not AXUtilities.is_label(self._obj)

    def get_braille_region(self) -> braille.Region | None:
        """Returns the braille region for this Zone."""

        if self._braille_region is not None:
            return self._braille_region

        region = braille.ReviewText(self._obj, self._string, self._start_offset, self)
        if self._can_cache_braille_region():
            self._braille_region = region

        return region

    def get_string(self) -> str:
        """Returns the string being displayed for this Zone."""

        if not self._string:
            return ""

        end_offset = self._start_offset + len(self._string)
        self._string = AXText.get_substring(self._obj, self._start_offset, end_offset)
        return self._string

    def get_words(self) -> list[Word]:
        """Returns the list of Words in this Zone."""

        words = []
        self._word_index_map.clear()
        for i, word in enumerate(re.finditer(self.WORDS_RE, self.get_string())):
            start = word.start() + self._start_offset
            word_obj = Word(self, start, word.group())
            words.append(word_obj)
            key = (word_obj.get_start_offset(), word_obj.get_string())
            self._word_index_map[key] = i

        self._words = words
        return self._words

    def get_word_rect(self, start_offset: int, string: str) -> Atspi.Rect:
        """Returns the precise rectangle for a word within this TextZone."""

        cache_key = (start_offset, len(string))
        if cache_key in self._word_rect_cache:
            return self._word_rect_cache[cache_key]

        end_offset = start_offset + len(string)
        rect = AXText.get_range_rect(self._obj, start_offset, end_offset)
        self._word_rect_cache[cache_key] = rect
        return rect

    def has_caret(
        self, caret_offset: int | None = None, character_count: int | None = None
    ) -> bool:
        """Returns True if this Zone contains the caret."""

        if caret_offset is None:
            caret_offset = AXText.get_caret_offset(self._obj)

        end_offset = self.get_end_offset()
        if self._start_offset <= caret_offset < end_offset:
            return True

        if caret_offset == end_offset:
            char, start, end = AXText.get_character_at_offset(self._obj, caret_offset)
            if not char and start == end == caret_offset:
                msg = "FLAT REVIEW: Caret believed to be at end of wrapped line in this zone."
                debug.print_message(debug.LEVEL_INFO, msg, timestamp=True, stack=True)
                return True

        if character_count is None:
            character_count = AXText.get_character_count(self._obj)

        return end_offset == character_count

    def word_with_caret(self, caret_offset: int | None = None) -> tuple[Word | None, int]:
        """Returns the Word and relative offset with the caret."""

        if caret_offset is None:
            caret_offset = AXText.get_caret_offset(self._obj)
        if not self.has_caret(caret_offset):
            return None, -1

        return self.get_word_at_offset(caret_offset)


class StateZone(Zone):
    """A Zone whose purpose is to display the state of an object."""

    def __init__(self, obj: Atspi.Accessible, rect: Atspi.Rect) -> None:
        super().__init__(obj, "", rect)

    def __str__(self) -> str:
        text = self.get_string().replace("\n", "\\n")
        return f"STATE ZONE: '{text}' {AXObject.get_role_name(self._obj)}"

    def _can_cache_braille_region(self) -> bool:
        """Returns True if we can cache the braille region for this Zone."""

        return False

    def get_braille_region(self) -> braille.Region | None:
        """Returns the braille region for this Zone."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            return None

        result = braille_presenter.get_presenter().generate_state_indicator(script, self._obj)
        if result and result[0]:
            if isinstance(result[0], str):
                return braille.ReviewComponent(self._obj, result[0], 0, self)
            return result[0]
        return None

    def get_string(self) -> str:
        """Returns the string being displayed for this Zone."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            return ""

        generator = script.get_speech_generator()
        with generator.flat_review_text():
            result = generator.get_state_indicator(self._obj)
        return presentables.ReviewText.join_parts([r for r in result if isinstance(r, str)])


class ValueZone(Zone):
    """A Zone whose purpose is to display the value of an object."""

    def __init__(self, obj: Atspi.Accessible, rect: Atspi.Rect) -> None:
        super().__init__(obj, "", rect)

    def __str__(self) -> str:
        text = self.get_string().replace("\n", "\\n")
        return f"VALUE ZONE: '{text}' {AXObject.get_role_name(self._obj)}"

    def _can_cache_braille_region(self) -> bool:
        """Returns True if we can cache the braille region for this Zone."""

        return False

    def get_braille_region(self) -> braille.Region | None:
        """Returns the braille region for this Zone."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            return None

        generator = script.get_braille_generator()
        rolename = generator.get_localized_role_name(self._obj)
        value = generator.get_value(self._obj)
        if not value:
            return None
        result = " ".join(filter(None, (rolename, value[0])))
        return braille.ReviewComponent(self._obj, result, 0, self) if result else None

    def get_string(self) -> str:
        """Returns the string being displayed for this Zone."""

        script = script_manager.get_manager().get_active_script()
        if script is None:
            return ""

        generator = script.get_speech_generator()
        with generator.flat_review_text():
            rolename = generator.get_spoken_role(self._obj)
            if not rolename:
                return ""
            value = generator.get_value(self._obj)
        if value and isinstance(value[0], str):
            return presentables.ReviewText.join_parts([rolename, value[0]])
        return ""


class Line:
    """A Line is a single line across a window and is composed of Zones."""

    def __init__(self, line_number: int, zones: list[Zone]) -> None:
        """Creates a new Line, which is a horizontal region of text.

        Arguments:
        - line_number: the line number of this Line in the window
        - zones: the Zones that make up this line
        """

        self._line_number: int = line_number
        self._zones: list[Zone] = zones
        self._zone_index_map: dict[Zone, int] = {zone: i for i, zone in enumerate(zones)}

    def get_line_number(self) -> int:
        """Returns the index of this Line in the window."""

        return self._line_number

    def get_zones(self) -> list[Zone]:
        """Returns the list of Zones in this Line."""

        return self._zones

    def get_zone_at_index(self, index: int) -> Zone | None:
        """Returns the Zone at the specified index with respect to this Line."""

        if 0 <= index < len(self._zones):
            return self._zones[index]

        return None

    def get_index_of_zone(self, zone: Zone) -> int:
        """Returns the index of the specified Zone with respect to this Line."""

        return self._zone_index_map.get(zone, -1)

    def get_string(self) -> str:
        """Returns the string of this Line, which is the concatenation of all Zones."""

        return presentables.ReviewText.join_parts([zone.get_string() for zone in self._zones])

    def get_braille_regions(
        self, current_zone: Zone | None
    ) -> tuple[list[braille.Region], braille.Region | None]:
        """Returns the regions for this line and the one for the current zone."""

        regions: list[braille.Region] = []
        focused_region = None
        for zone in self._zones:
            region = zone.get_braille_region()
            if zone is current_zone:
                focused_region = region
            if region is not None:
                if regions:
                    regions.append(braille.Region(" "))
                regions.append(region)

        if braille_presenter.get_presenter().get_end_of_line_indicator_is_enabled():
            indicator = presentables.BRAILLE.render(object_properties.EOL_INDICATOR_BRAILLE)
            if not regions:
                indicator = indicator.removeprefix(" ")
            if indicator:
                regions.append(braille.Region(indicator))

        return regions, focused_region


class Context:
    """Contains the flat review regions for the current top-level object."""

    _TEXT_ENTRY_ROLES = frozenset(
        (
            Atspi.Role.ENTRY,
            Atspi.Role.TEXT,
            Atspi.Role.PASSWORD_TEXT,
        )
    )

    CHAR = 0
    WORD = 1
    ZONE = 2
    LINE = 3
    WINDOW = 4

    # pylint: disable-next=too-many-locals,too-many-statements
    def __init__(self, script: default.Script, root: Atspi.Accessible | None = None) -> None:
        """Create a new Context for script."""

        self._script = script
        self._zones: list[Zone] = []
        self._lines: list[Line] = []
        self._line_index: int = 0
        self._zone_index: int = 0
        self._word_index: int = 0
        self._char_index: int = 0
        self._focus_zone: Zone | None = None
        self._container: Atspi.Accessible | None = None
        self._object_to_zone_map: dict[Atspi.Accessible, list[Zone]] = {}
        self._focus_obj: Atspi.Accessible | None = focus_manager.get_manager().get_locus_of_focus()
        self._top_level: Atspi.Accessible | None = None
        self._rect: Atspi.Rect = Atspi.Rect()

        frame, dialog = script.utilities.frame_and_dialog(self._focus_obj)
        if root is not None:
            self._top_level = root
            tokens = ["FLAT REVIEW: Restricting flat review to", root]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        else:
            self._top_level = dialog or frame
        tokens = ["FLAT REVIEW: Frame:", frame, "Dialog:", dialog, ". Top level:", self._top_level]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        self._rect = AXComponent.get_rect(self._top_level)

        container = AXUtilities.find_ancestor(self._focus_obj, AXUtilities.is_menu)
        if container is None and AXUtilities.is_menu(self._focus_obj):
            container = self._focus_obj
        self._container = container or self._top_level

        self._zones = self._get_showing_zones(self._container)
        for zone in self._zones:
            obj = zone.get_object()
            if obj not in self._object_to_zone_map:
                self._object_to_zone_map[obj] = []
            self._object_to_zone_map[obj].append(zone)

        caret_offset = AXText.get_caret_offset(self._focus_obj)
        character_count = AXText.get_character_count(self._focus_obj)
        self._focus_zone = self._find_zone_with_object(
            self._focus_obj, caret_offset, character_count
        )

        self._lines = self._cluster_zones_by_line(self._zones)
        if not (self._lines and self._focus_zone):
            return

        zone_object = self._focus_zone.get_object()
        if self._focus_obj != zone_object:
            caret_offset = AXText.get_caret_offset(zone_object)

        for i, line in enumerate(self._lines):
            index = line.get_index_of_zone(self._focus_zone)
            if index < 0:
                continue

            self._line_index = i
            self._zone_index = index
            word, offset = self._focus_zone.word_with_caret(caret_offset)
            if word:
                self._word_index = self._focus_zone.get_index_of_word(word)
                self._char_index = offset
            break

        tokens = [
            "FLAT REVIEW: On line",
            self._line_index,
            ", zone",
            self._zone_index,
            "word",
            self._word_index,
            ", char",
            self._char_index,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _split_text_into_zones(
        self,
        obj: Atspi.Accessible,
        line: tuple[str, int, int, Atspi.Rect | None],
        cliprect: Atspi.Rect,
    ) -> list[TextZone]:
        """Returns a list of TextZones with embedded object characters removed."""

        zones: list[TextZone] = []
        string, start_offset, end_offset, line_rect = line
        ranges = [(*m.span(), m.group(0)) for m in re.finditer(r"[^\ufffc]+", string)]
        ranges = [(x[0] + start_offset, x[1] + start_offset, x[2]) for x in ranges]
        for start, end, substring in ranges:
            if line_rect is not None and start == start_offset and end == end_offset:
                rect = line_rect
            else:
                rect = AXText.get_range_rect(obj, start, end)
            intersection = AXUtilities.get_rect_intersection(rect, cliprect)
            if not AXUtilities.is_empty_rect(intersection):
                zones.append(TextZone(obj, start, substring, intersection))

        return zones

    def _get_trailing_blank_line(
        self, zone: TextZone, line: tuple[str, int, int, Atspi.Rect | None], cliprect: Atspi.Rect
    ) -> TextZone | None:
        """Returns the visible empty line after a final newline in a text editor."""

        obj = zone.get_object()
        if obj != self._focus_obj:
            return None

        count = AXText.get_character_count(obj)
        text, _, end, _ = line
        if end not in (count, count - 1) or end != zone.get_end_offset():
            return None

        # Some toolkits omit the newline from the line's range.
        if end == count - 1:
            text = AXText.get_substring(obj, end, count)
        if not text.endswith(("\n", "\r")):
            return None

        states = AXObject.get_state_set(obj)
        if not AXUtilities.is_multi_line(obj, states) or not AXUtilities.is_editable(obj, states):
            return None

        rect = AXText.get_character_rect(obj, count)
        if not rect.height:
            # GTK 4 and Qt provide no extents past the last character.
            previous = zone.get_rect()
            rect.x = previous.x
            rect.y = previous.y + previous.height
            rect.height = previous.height

        intersection = AXUtilities.get_rect_intersection(rect, cliprect)
        if intersection.height <= 0:
            return None
        return TextZone(obj, count, "", intersection)

    def _get_zones_from_text(self, obj: Atspi.Accessible, cliprect: Atspi.Rect) -> list[TextZone]:
        """Returns a list of TextZones for the given object."""

        # List markers and other punctuation need text zones, not a name containing child text.
        if not AXUtilities.has_presentable_text(obj, include_punctuation_and_symbols=True):
            return []

        zones: list[TextZone] = []

        def _is_container(x: Atspi.Accessible) -> bool:
            return AXUtilities.is_scroll_pane(x) or AXUtilities.is_document(x)

        container = AXUtilities.find_ancestor(obj, _is_container)
        if container:
            rect = AXComponent.get_rect(container)
            intersection = AXUtilities.get_rect_intersection(rect, cliprect)
            if AXUtilities.is_same_rect(rect, intersection):
                tokens = ["FLAT REVIEW: Cliprect", cliprect, "->", rect, "from", container]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                cliprect = rect

        if AXObject.supports_editable_text(obj) and AXUtilities.is_single_line(obj):
            rect = AXComponent.get_rect(obj)
            return [TextZone(obj, 0, AXText.get_all_text(obj), rect)]

        tokens = ["FLAT REVIEW: Getting lines for", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        lines = AXUtilities.get_visible_lines(obj, cliprect)
        # Optionally skip whitespace-only lines based on user preference.
        speak_blank_lines = speech_presenter.get_presenter().get_speak_blank_lines()
        if not speak_blank_lines:
            lines = [t for t in lines if t[0] and t[0].strip()]
        tokens = ["FLAT REVIEW:", len(lines), "lines found for", obj]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        for line in lines:
            zones.extend(self._split_text_into_zones(obj, line, cliprect))

        if zones and speak_blank_lines:
            if blank := self._get_trailing_blank_line(zones[-1], lines[-1], cliprect):
                zones.append(blank)

        return zones

    def _get_zones_from_object(self, obj: Atspi.Accessible, cliprect: Atspi.Rect) -> list[Zone]:
        """Returns a list of Zones for the given object."""

        rect = AXComponent.get_rect(obj)
        zones: list[Zone] = list(self._get_zones_from_text(obj, cliprect))
        if not zones:
            if AXObject.supports_value(obj):
                zones.append(ValueZone(obj, rect))
            else:
                string = ""
                role = AXObject.get_role(obj)
                generator = self._script.get_speech_generator()
                role_name = ""
                with generator.flat_review_text():
                    if not AXUtilities.is_table_row(obj, role):
                        string = generator.get_name(obj, in_flat_review=True)
                    if role in self._TEXT_ENTRY_ROLES:
                        role_name = generator.get_spoken_role(obj, role=role)
                        string = string.strip()
                    elif not string:
                        role_name = generator.get_role_name(obj)
                if string or role_name:
                    zones.append(Zone(obj, string, rect, role=role_name))

        zone = StateZone(obj, rect)
        if zone.get_string():
            zones.insert(0, zone)

        return zones

    def set_current_to_zone_with_object(self, obj: Atspi.Accessible) -> bool:
        """Attempts to set the current zone to obj, if obj is in the current context."""

        tokens = [
            "FLAT REVIEW: Current",
            self.get_current_object(),
            "line:",
            self._line_index,
            ", zone:",
            self._zone_index,
            ",",
            "word:",
            self._word_index,
            ", char:",
            self._char_index,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        zone = self._find_zone_with_object(obj)
        tokens = ["FLAT REVIEW: Zone with", obj, "is", zone]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if zone is None:
            return False

        for i, line in enumerate(self._lines):
            index = line.get_index_of_zone(zone)
            if index < 0:
                continue

            self._line_index = i
            self._zone_index = index
            word, offset = zone.word_with_caret()
            if word:
                self._word_index = zone.get_index_of_word(word)
                self._char_index = offset
            msg = "FLAT REVIEW: Updated current zone."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            break
        else:
            msg = "FLAT REVIEW: Failed to update current zone."
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return False

        tokens = [
            "FLAT REVIEW: Updated",
            self.get_current_object(),
            "line:",
            self._line_index,
            ", zone:",
            self._zone_index,
            ",",
            "word:",
            self._word_index,
            ", char:",
            self._char_index,
            ")",
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return True

    def _find_zone_with_object(
        self,
        obj: Atspi.Accessible | None,
        caret_offset: int | None = None,
        character_count: int | None = None,
    ) -> Zone | None:
        """Returns the existing zone which contains obj."""

        if obj is None:
            return None

        if matching_zones := self._object_to_zone_map.get(obj, []):
            # A final blank line shares its start offset with the preceding line's end.
            last = matching_zones[-1]
            if character_count and caret_offset == character_count == last.get_start_offset():
                return last
            for zone in matching_zones:
                if zone.has_caret(caret_offset, character_count):
                    return zone
            return matching_zones[0]

        # Items can be pruned from the flat review context. When this happens, usually the parent
        # or one of its children will still be in the context.
        if parent := AXObject.get_parent(obj):
            if parent_zones := self._object_to_zone_map.get(parent, []):
                return parent_zones[0]

        for child in AXObject.iter_children(obj):
            if child_zones := self._object_to_zone_map.get(child, []):
                return child_zones[0]

        return None

    @staticmethod
    def _label_is_redundant(label: Atspi.Accessible, targets: set[Atspi.Accessible]) -> bool:
        """Returns True if a visible target's name repeats the label."""

        label_name = AXObject.get_name(label)
        length = None if label_name else AXText.get_character_count(label)
        if length == 0:
            return False

        for target in targets:
            name = AXObject.get_name(target)
            if not name:
                continue
            if name == label_name:
                return True
            if len(name) == length:
                if AXText.get_all_text(label, length) == name:
                    return True
            elif AXObject.get_parent(target) == label:
                # The label's name can include the entry's value. Its text has a placeholder.
                text = AXText.get_all_text(label, length)
                if text.replace("\ufffc", "").strip() == name:
                    return True
        return False

    def _get_showing_zones(
        self,
        root: Atspi.Accessible,
        boundingbox: Atspi.Rect | None = None,
    ) -> list[Zone]:
        """Returns an unsorted list of all the zones under root."""

        if boundingbox is None:
            boundingbox = self._rect

        if AXUtilities.is_menu(root):
            objs = []
            for child in AXObject.iter_children(root):
                objs.extend(AXUtilities.get_on_screen_objects(child))
        else:
            objs = AXUtilities.get_on_screen_objects(root, boundingbox)
        tokens = ["FLAT REVIEW:", len(objs), "on-screen objects found for", root]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        all_zones: list[Zone] = []
        obj_set = set(objs)
        for o in objs:
            targets = obj_set.intersection(AXUtilities.get_is_label_for(o))
            if targets and self._label_is_redundant(o, targets):
                continue

            zones = self._get_zones_from_object(o, boundingbox)
            if not zones:
                descendant = AXUtilities.active_descendant(o)
                if descendant:
                    zones = self._get_zones_from_object(descendant, boundingbox)
            all_zones.extend(zones)

        tokens = ["FLAT REVIEW:", len(all_zones), "zones found for", root]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return all_zones

    def _cluster_zones_by_line(self, zones: list[Zone]) -> list[Line]:
        """Returns a sorted list of Line clusters containing sorted Zones."""

        if not zones:
            return []

        zones.sort(key=lambda zone: zone.get_rect().y)
        line_clusters: list[list[Zone]] = []
        by_center: dict[float, list[Zone]] = {}
        current_cluster: list[Zone] = []
        for zone in zones:
            if current_cluster and zone.on_same_line(current_cluster[-1]):
                current_cluster.append(zone)
                continue

            # A label in another column can start between two controls centered on the same row.
            rect = zone.get_rect()
            center = rect.y + rect.height / 2
            aligned = by_center.get(center)
            if aligned and aligned is not current_cluster:
                other = aligned[-1].get_rect()
                separate = rect.x >= other.x + other.width or other.x >= rect.x + rect.width
                if separate and zone.on_same_line(aligned[-1]):
                    current_cluster = aligned
                    current_cluster.append(zone)
                    continue

            current_cluster = [zone]
            line_clusters.append(current_cluster)
            by_center[center] = current_cluster

        lines: list[Line] = []
        for line_index, zones_in_line in enumerate(line_clusters):
            zones_in_line.sort(key=lambda z: z.get_rect().x)
            line = Line(line_index, zones_in_line)
            lines.append(line)
            for zone in zones_in_line:
                zone.set_line(line)
                tokens = ["FLAT REVIEW: Line", line_index, "has", zone, "at", zone.get_rect()]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        tokens = ["FLAT REVIEW: Zones clustered into", len(lines), "lines"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        return lines

    def get_current_line_string(self) -> str:
        """Returns the string of the current line."""

        if (zone := self._get_current_zone()) and (line := zone.get_line()):
            return line.get_string()
        return ""

    def get_current_zone_string(self) -> str:
        """Returns the string of the current zone."""

        if zone := self._get_current_zone():
            return zone.get_string()
        return ""

    def get_current_line_start_offset(self) -> int | None:
        """Returns a text offset only when the current line consists of a single TextZone."""

        zone = self._get_current_zone()
        if zone is None or (line := zone.get_line()) is None:
            return None
        zones = line.get_zones()
        if len(zones) != 1 or not isinstance(zones[0], TextZone):
            return None
        return zones[0].get_start_offset()

    def _get_current_word(self) -> Word | None:
        """Returns the current word, or None (with a warning) if its index is out of range."""

        zone = self._get_current_zone()
        if zone is None:
            return None
        words = zone.get_words()
        if not words:
            return None
        try:
            return words[self._word_index]
        except IndexError:
            tokens = [
                "FLAT REVIEW: Word index",
                self._word_index,
                "out of range for",
                len(words),
                "words",
            ]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return None

    def get_current_word_start_offset(self) -> int | None:
        """Returns the start offset of the current word."""

        zone = self._get_current_zone()
        if zone is None:
            return None
        words = zone.get_words()
        if not words or not 0 <= self._word_index < len(words):
            return zone.get_start_offset()
        return words[self._word_index].get_start_offset()

    def get_current_word_string(self) -> str:
        """Returns the string of the current word."""

        if (word := self._get_current_word()) is not None:
            return word.get_string()
        zone = self._get_current_zone()
        return zone.get_string() if zone is not None else ""

    def get_current_character_string(self) -> str:
        """Returns the string of the current character."""

        word = self._get_current_word()
        if word is None:
            return ""
        if char := word.get_character_at_index(self._char_index):
            return char.get_string()
        return ""

    def _get_current_character_rect(self) -> Atspi.Rect:
        """Returns the extents of the current character."""

        word = self._get_current_word()
        if word is None:
            return Atspi.Rect()
        if char := word.get_character_at_index(self._char_index):
            return char.get_rect()
        return Atspi.Rect()

    def is_stale(self) -> bool:
        """Returns True if this context no longer reflects the on-screen state."""

        if self._top_level is None:
            return True

        current = AXComponent.get_rect(self._top_level)
        if current.width != self._rect.width or current.height != self._rect.height:
            tokens = [
                "FLAT REVIEW: Context is stale due to top level",
                self._top_level,
                "being resized from",
                self._rect,
                "to",
                current,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        return False

    def get_current_location(self) -> tuple[int, int, int, int]:
        """Returns the location as a (lineIndex, zoneIndex, wordIndex, charIndex) tuple."""

        return self._line_index, self._zone_index, self._word_index, self._char_index

    def set_current_location(self, location: tuple[int, int, int, int]) -> None:
        """Sets the location to the specified (lineIndex, zoneIndex, wordIndex, charIndex)."""

        self._line_index, self._zone_index, self._word_index, self._char_index = location

    def can_set_location(
        self, location: tuple[int, int, int, int], obj: Atspi.Accessible | None
    ) -> bool:
        """Returns True if the location is valid and belongs to obj."""

        line_idx, zone_idx, word_idx, char_idx = location
        if not 0 <= line_idx < len(self._lines):
            return False
        zone = self._lines[line_idx].get_zone_at_index(zone_idx)
        if zone is None or zone.get_object() != obj:
            return False
        words = zone.get_words()
        if not words:
            return word_idx == 0 and char_idx == 0
        if not 0 <= word_idx < len(words):
            return False
        return 0 <= char_idx < len(words[word_idx].get_characters())

    def set_current_zone(self, zone: Zone, offset_in_zone: int = 0) -> None:
        """Sets zone as the current zone."""

        if zone is None or (line := zone.get_line()) is None:
            return

        self._line_index = line.get_line_number()
        self._zone_index = self._lines[self._line_index].get_index_of_zone(zone)
        self._word_index = 0
        self._char_index = 0

        text_offset = zone.get_start_offset()
        word, character_offset = zone.get_word_at_offset(text_offset + offset_in_zone)
        if word:
            self._word_index = zone.get_index_of_word(word)
            self._char_index = character_offset

    def _get_current_zone(self) -> Zone | None:
        """Returns the current Zone."""

        if not (self._lines and 0 <= self._line_index < len(self._lines)):
            return None

        line = self._lines[self._line_index]
        zones = line.get_zones()
        if not (line and 0 <= self._zone_index < len(zones)):
            return None

        return zones[self._zone_index]

    def get_current_text_offset(self) -> int:
        """Returns the current text offset in the current object."""

        word = self._get_current_word()
        if word is None:
            return -1
        if char := word.get_character_at_index(self._char_index):
            return char.get_start_offset()
        return -1

    def get_current_object(self) -> Atspi.Accessible | None:
        """Returns the current object."""

        zone = self._get_current_zone()
        if not zone:
            return None

        return zone.get_object()

    def get_current_braille_regions(self) -> tuple[list[braille.Region], braille.Region | None]:
        """Returns a (regions, focused-region) tuple."""

        if not self._lines:
            return [], None

        line = self._lines[self._line_index]
        zone = self._get_current_zone()
        regions, focused_region = line.get_braille_regions(zone)
        if zone is None or focused_region is None:
            return regions, None

        cursor_offset = 0
        if words := zone.get_words():
            cursor_offset += words[0].get_start_offset() - zone.get_start_offset()
            try:
                for word_index in range(self._word_index):
                    cursor_offset += words[word_index].get_visible_length()
            except IndexError:
                tokens = [
                    "FLAT REVIEW: Word index",
                    self._word_index,
                    "out of range for",
                    len(words),
                    "words",
                ]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
        if word := self._get_current_word():
            cursor_offset += word.get_visible_offset(self._char_index)
        focused_region.set_cursor_offset(cursor_offset)
        # This is related to contracted braille.
        focused_region.reposition_cursor()
        return regions, focused_region

    def go_to_start_of(self, review_type: int = WINDOW) -> None:
        """Moves to the start of the window, line, or zone."""

        self._char_index = 0
        self._word_index = 0
        if review_type == Context.WINDOW:
            self._zone_index = 0
            self._line_index = 0
        elif review_type == Context.LINE:
            self._zone_index = 0

    def go_to_end_of(self, review_type: int = WINDOW) -> None:
        """Moves to the end of the window, line, or zone."""

        if not self._lines:
            return

        if review_type == Context.WINDOW:
            self._line_index = len(self._lines) - 1
        if review_type in (Context.WINDOW, Context.LINE):
            self._zone_index = len(self._lines[self._line_index].get_zones()) - 1

        zone = self._get_current_zone()
        if zone is None:
            return
        if words := zone.get_words():
            self._word_index = len(words) - 1
            word = words[self._word_index]
            chars = word.get_characters()
            self._char_index = max(len(chars) - 1, 0)
        else:
            self._word_index = 0
            self._char_index = 0

    def go_previous_line(self, *, wrap: bool = False) -> bool:
        """Returns True if moving to the previous line succeeded."""

        if self._line_index > 0:
            self._line_index -= 1
            self._zone_index = 0
            self._word_index = 0
            self._char_index = 0
            return True

        if not wrap:
            return False

        self._line_index = max(0, len(self._lines) - 1)
        self._zone_index = 0
        self._word_index = 0
        self._char_index = 0
        return True

    def go_next_line(self, *, wrap: bool = False) -> bool:
        """Returns True if moving to the next line succeeded."""

        if self._line_index < (len(self._lines) - 1):
            self._line_index += 1
            self._zone_index = 0
            self._word_index = 0
            self._char_index = 0
            return True

        if not wrap:
            return False

        self._line_index = 0
        self._zone_index = 0
        self._word_index = 0
        self._char_index = 0
        return True

    def go_previous_zone(self) -> bool:
        """Returns True if moving to the previous zone succeeded."""

        if self._zone_index > 0:
            self._zone_index -= 1
            self._word_index = 0
            self._char_index = 0
            return True

        if not self.go_previous_line():
            return False

        zones = self._lines[self._line_index].get_zones()
        self._zone_index = max(len(zones) - 1, 0)
        self._word_index = 0
        self._char_index = 0
        return True

    def go_next_zone(self) -> bool:
        """Returns True if moving to the next zone succeeded."""

        zones = self._lines[self._line_index].get_zones()
        if self._zone_index < len(zones) - 1:
            self._zone_index += 1
            self._word_index = 0
            self._char_index = 0
            return True

        return self.go_next_line()

    def go_previous_word(self) -> bool:
        """Returns True if moving to the previous word succeeded."""

        if self._word_index > 0:
            self._word_index -= 1
            self._char_index = 0
            return True

        if not self.go_previous_zone():
            return False

        self.go_to_end_of(Context.ZONE)
        return True

    def go_next_word(self) -> bool:
        """Returns True if moving to the next word succeeded."""

        zone = self._get_current_zone()
        if zone is None:
            return False
        words = zone.get_words()
        if self._word_index < len(words) - 1:
            self._word_index += 1
            self._char_index = 0
            return True

        return self.go_next_zone()

    def go_previous_character(self) -> bool:
        """Returns True if moving to the previous character succeeded."""

        if self._char_index > 0:
            self._char_index -= 1
            return True

        if not self.go_previous_word():
            return False

        zone = self._get_current_zone()
        if zone is None:
            return False
        if word := self._get_current_word():
            chars = word.get_characters()
            self._char_index = max(len(chars) - 1, 0)
        else:
            self._char_index = 0
        return True

    def go_next_character(self) -> bool:
        """Returns True if moving to the next character succeeded."""

        zone = self._get_current_zone()
        if zone is None:
            return False
        if word := self._get_current_word():
            chars = word.get_characters()
            if self._char_index < (len(chars) - 1):
                self._char_index += 1
                return True

        return self.go_next_word()

    def _align_to_x(self, target_x: float) -> None:
        """Moves to the target x coordinate or the last character of the current line."""

        line = self._line_index
        while True:
            rect = self._get_current_character_rect()
            if rect.x + rect.width >= target_x:
                return
            zone, word, char = self._zone_index, self._word_index, self._char_index
            if not self.go_next_character():
                return
            if self._line_index != line:
                self.set_current_location((line, zone, word, char))
                return

    def go_up(self) -> bool:
        """Returns True if moving up succeeded."""

        rect = self._get_current_character_rect()
        target_x = rect.x + (rect.width / 2)
        if not self.go_previous_line():
            return False

        self._align_to_x(target_x)
        return True

    def go_down(self) -> bool:
        """Returns True if moving down succeeded."""

        rect = self._get_current_character_rect()
        target_x = rect.x + (rect.width / 2)
        if not self.go_next_line():
            return False

        # There is no character to align with on a final blank line.
        zone = self._get_current_zone()
        if isinstance(zone, TextZone) and zone.get_start_offset() == zone.get_end_offset():
            return True

        self._align_to_x(target_x)
        return True
