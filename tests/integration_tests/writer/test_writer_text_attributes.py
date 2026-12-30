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

"""Tests text formatting and links in LibreOffice Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["formatting.fodt"], indirect=True),
]

_LINK = "\x40"
_ATTR = "\x80"
_BOTH = "\xc0"

_PLAIN_LINES = [
    ["Water the tomato bed daily."],
    ["Pick the basil leaves often."],
    ["Check the bean poles weekly."],
    ["Mulch the squash patch well."],
]
_FORMATTED_LINES = [
    ["Water the ", "bold", "tomato", "bold off", " bed daily."],
    ["Pick the ", "italic", "basil", "italic off", " leaves often."],
    ["Check the ", "underline", "bean", "underline off", " poles weekly."],
    ["Mulch the ", "italic bold", "squash", "italic off bold off", " patch well."],
]
_LINK_LINES = [
    ["See the seed list link and the tool shed link notes."],
    ["Order from the catalog link soon."],
]
_FORMATTED_LINK_LINES = [
    _LINK_LINES[0],
    ["Order from the ", "bold", "catalog link", "bold off", " soon."],
]
_FONT = [
    "background color: white",
    "family name: Liberation Serif",
    "foreground color: black",
    "justification: no justification",
    "paragraph style: Default Paragraph Style",
    "size: 12",
]
_LINK_FONT = [*_FONT[:2], "foreground color: navy", *_FONT[3:]]
_UNDERLINE = ["text decoration: underline", "underline: single"]


def _start(writer: NativeAppSession, mode: str = "off") -> None:
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    writer.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", mode)
    helpers.move_to_top(writer)


def _move(writer: NativeAppSession, key: int, *modifiers: int) -> tuple[list[str], str]:
    keyboard.press_chord(list(modifiers), key)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.25)
    assert brailled, "Nothing was shown in braille."
    return spoken, brailled[-1].full


def _lines(writer: NativeAppSession) -> list[tuple[list[str], str, str | None]]:
    result = []
    for _ in range(6):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.25)
        assert brailled, "Nothing was shown in braille."
        result.append((spoken, brailled[-1].full, brailled[-1].mask))
    return result


def _braille_lines(writer: NativeAppSession) -> list[tuple[str, str | None]]:
    return [(full, mask) for _spoken, full, mask in _lines(writer)]


def _mask(*runs: tuple[int, str]) -> str:
    return "".join(mark * count for count, mark in runs)


_BRAILLE_LINES = [
    ("Water the tomato bed daily. $l", "\x00" * 30),
    ("Pick the basil leaves often. $l", "\x00" * 31),
    ("Check the bean poles weekly. $l", "\x00" * 31),
    ("Mulch the squash patch well. $l", "\x00" * 31),
    (
        "See the seed list and the tool shed notes. $l",
        _mask((8, "\x00"), (9, _BOTH), (9, "\x00"), (9, _BOTH), (10, "\x00")),
    ),
    ("Order from the catalog soon. $l", _mask((15, "\x00"), (7, _BOTH), (9, "\x00"))),
]


def _with_braille(
    spoken: list[list[str]], read_only: bool = False
) -> list[tuple[list[str], str, str | None]]:
    lines = _BRAILLE_LINES
    if read_only:
        lines = [(full.removesuffix(" $l"), mask[:-3]) for full, mask in lines]
    return [(speech, *line) for speech, line in zip(spoken, lines, strict=True)]


def _set_braille_indicators(writer: NativeAppSession, table: str | None) -> None:
    writer.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", table is not None)
    if table is not None:
        writer.orca.set("BraillePresenter", "ContractionTable", table)
        writer.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", False)
    writer.orca.set("BraillePresenter", "LinkIndicator", "dot7")
    writer.orca.set("BraillePresenter", "TextAttributesIndicator", "dot8")
    writer.orca.set("TextAttributeManager", "AttributesToBraille", ["weight", "style"])


def test_lines_without_formatting_changes(writer: NativeAppSession) -> None:
    """Tests moving by line without formatting changes."""

    _start(writer)
    assert _lines(writer) == _with_braille([*_PLAIN_LINES, *_LINK_LINES])


@pytest.mark.parametrize("mode", ["editable-only", "always"])
def test_lines_with_formatting_changes(writer: NativeAppSession, mode: str) -> None:
    """Tests moving by line with formatting changes."""

    _start(writer, mode)
    assert _lines(writer) == _with_braille([*_FORMATTED_LINES, *_FORMATTED_LINK_LINES])


@pytest.mark.parametrize("mode", ["off", "editable-only"])
@pytest.mark.parametrize("read_only", [True], ids=["read-only"], indirect=True)
def test_read_only_lines_without_formatting_changes(writer: NativeAppSession, mode: str) -> None:
    """Tests moving by line without formatting changes in a read-only document."""

    _start(writer, mode)
    assert _lines(writer) == _with_braille([*_PLAIN_LINES, *_LINK_LINES], read_only=True)


@pytest.mark.parametrize("read_only", [True], ids=["read-only"], indirect=True)
def test_read_only_lines_with_formatting_changes(writer: NativeAppSession) -> None:
    """Tests moving by line with formatting changes in a read-only document."""

    _start(writer, "always")
    assert _lines(writer) == _with_braille(
        [*_FORMATTED_LINES, *_FORMATTED_LINK_LINES], read_only=True
    )


def test_voice_for_line_starting_with_uppercase_link(writer: NativeAppSession) -> None:
    """Tests the voice for a line which starts with an uppercase link."""

    _start(writer)
    for _ in range(6):
        _move(writer, keyboard.KEYSYM_DOWN)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture_records(writer, wait_async=True, quiescence=0.25)
    assert [(record.text, record.voice_type) for record in spoken] == [
        ("SEEDS link are on sale.", "default")
    ]
    full = "SEEDS are on sale. $l"
    assert brailled[-1] == helpers.BrailleLine(1, full, full, _mask((5, _BOTH), (16, "\x00")))


@pytest.mark.parametrize("read_only", [False, True], ids=["editable", "read-only"], indirect=True)
@pytest.mark.parametrize("mode", ["off", "editable-only", "always"])
def test_say_all_with_formatting_changes(
    writer: NativeAppSession, mode: str, read_only: bool
) -> None:
    """Tests Say All with formatting changes."""

    _start(writer)
    writer.orca.set("SayAllPresenter", "TextAttributeChangeModeAsString", mode)
    try:
        keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
        spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.4, overall=10)
    finally:
        writer.orca.set("SayAllPresenter", "TextAttributeChangeModeAsString", "off")
    lines = [*_PLAIN_LINES, *_LINK_LINES]
    if mode == "always" or (mode == "editable-only" and not read_only):
        # Say All speaks each change on its own; moving by line speaks them together.
        squash = [
            "Mulch the ",
            "italic",
            "bold",
            "squash",
            "italic off",
            "bold off",
            " patch well.",
        ]
        lines = [*_FORMATTED_LINES[:3], squash, *_FORMATTED_LINK_LINES]
    assert spoken == [
        "Garden notes.",
        *(text for line in lines for text in line),
        "SEEDS link are on sale.",
    ]
    assert brailled[-1].full == "SEEDS are on sale." + ("" if read_only else " $l")


def test_characters_with_formatting_changes(writer: NativeAppSession) -> None:
    """Tests moving by character with formatting changes."""

    _start(writer, "always")
    _move(writer, keyboard.KEYSYM_DOWN)
    spoken = [_move(writer, keyboard.KEYSYM_RIGHT)[0] for _ in range(17)]
    assert spoken[8:] == [
        [" "],
        ["bold", "t"],
        ["o"],
        ["m"],
        ["a"],
        ["t"],
        ["o"],
        ["bold off", " "],
        ["b"],
    ]


def test_words_with_formatting_changes(writer: NativeAppSession) -> None:
    """Tests moving by word with formatting changes."""

    _start(writer, "always")
    _move(writer, keyboard.KEYSYM_DOWN)
    control = keyboard.KEYSYM_CONTROL_L
    assert [_move(writer, keyboard.KEYSYM_RIGHT, control)[0] for _ in range(4)] == [
        ["the"],
        ["bold", "tomato"],
        ["bold off", "bed"],
        ["daily."],
    ]


@pytest.mark.parametrize(
    ("line", "words", "attributes"),
    [
        (1, 1, _FONT),
        (1, 2, [*_FONT, "bold"]),
        (2, 2, [*_FONT, "style: italic"]),
        (3, 2, [*_FONT, *_UNDERLINE]),
        (4, 2, [*_FONT, "style: italic", "bold"]),
        (5, 2, [*_LINK_FONT, *_UNDERLINE]),
        (6, 3, [*_LINK_FONT, *_UNDERLINE, "bold"]),
    ],
    ids=["plain", "bold", "italic", "underline", "bold-italic", "link", "bold-link"],
)
def test_present_attributes(
    writer: NativeAppSession, line: int, words: int, attributes: list[str]
) -> None:
    """Tests the command to present the formatting of the text at the caret."""

    _start(writer)
    for _ in range(line):
        _move(writer, keyboard.KEYSYM_DOWN)
    for _ in range(words):
        _move(writer, keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_CONTROL_L)
    writer.orca.press_orca_key(keyboard.KEYSYM_F)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.25)
    assert spoken == attributes
    assert brailled[-1].full == attributes[-1]


def test_braille_indicators(writer: NativeAppSession) -> None:
    """Tests the braille indicators for links and formatting."""

    _set_braille_indicators(writer, None)
    _start(writer)
    assert _braille_lines(writer) == [
        ("Water the tomato bed daily. $l", _mask((10, "\x00"), (6, _ATTR), (14, "\x00"))),
        ("Pick the basil leaves often. $l", _mask((9, "\x00"), (5, _ATTR), (17, "\x00"))),
        ("Check the bean poles weekly. $l", "\x00" * 31),
        ("Mulch the squash patch well. $l", _mask((10, "\x00"), (6, _ATTR), (15, "\x00"))),
        (
            "See the seed list and the tool shed notes. $l",
            _mask((8, "\x00"), (9, _LINK), (9, "\x00"), (9, _LINK), (10, "\x00")),
        ),
        ("Order from the catalog soon. $l", _mask((15, "\x00"), (7, _BOTH), (9, "\x00"))),
    ]


def test_braille_indicators_with_contracted_braille(writer: NativeAppSession) -> None:
    """Tests the braille indicators for links and formatting with contracted braille."""

    _set_braille_indicators(writer, "en-us-g2")
    _start(writer)
    assert _braille_lines(writer) == [
        (",wat} ! tomato b$ daily4 $l", _mask((8, "\x00"), (6, _ATTR), (13, "\x00"))),
        (",pick ! basil l1ves (t54 $l", _mask((8, "\x00"), (5, _ATTR), (14, "\x00"))),
        (",*eck ! b1n poles weekly4 $l", "\x00" * 28),
        (",mul* ! squa% pat* well4 $l", _mask((8, "\x00"), (5, _ATTR), (14, "\x00"))),
        (
            ",see ! se$ li/ &! tool %$ notes4 $l",
            _mask((7, "\x00"), (7, _LINK), (4, "\x00"), (7, _LINK), (10, "\x00")),
        ),
        (",ord} f ! catalog soon4 $l", _mask((10, "\x00"), (7, _BOTH), (9, "\x00"))),
    ]
