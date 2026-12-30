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

"""Tests the voices used for text in Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.native_app

_DEFAULT = """
[default/voice-sets/primary/default]
established=true
family-name='Test American voice'
family-lang='en'
family-dialect='US'
"""
_ITALIAN_DEFAULT = """
[default/voice-sets/primary/default]
established=true
family-name='Test second Italian voice'
family-lang='it'
family-dialect='IT'
"""
_HYPERLINK = """
[default/voice-sets/primary/hyperlink]
established=true
pitch=8.0
"""
_SYSTEM = """
[default/voice-sets/primary/system]
established=true
pitch=2.0
"""
_ITALIAN_HYPERLINK = """
[default/voice-sets/it/hyperlink]
established=true
pitch=7.0
"""
_ITALIAN_DIALECT_HYPERLINK = """
[default/voice-sets/it-it/hyperlink]
established=true
pitch=7.0
"""

_VOLUME_AND_PITCH_RANGE = """
[default/voice-sets/primary/hyperlink]
established=true
pitch-range=3.0
[default/voice-sets/primary/system]
established=true
volume=2.0
"""


@pytest.mark.parametrize(
    ("writer_with_voices", "read_only", "expected"),
    [
        (
            _DEFAULT,
            False,
            [[("See the tool link and the shed link.", None)], [("SEEDS link are on sale.", None)]],
        ),
        (
            _DEFAULT + _HYPERLINK,
            False,
            [
                [
                    ("See the ", None),
                    ("tool", 8.0),
                    ("link  and the ", None),
                    ("shed", 8.0),
                    ("link .", None),
                ],
                [("SEEDS", 8.0), ("link  are on sale.", None)],
            ],
        ),
        (
            _DEFAULT + _SYSTEM,
            False,
            [
                [
                    ("See the  tool", None),
                    ("link", 2.0),
                    (" and the  shed", None),
                    ("link", 2.0),
                    (".", None),
                ],
                [("SEEDS", None), ("link", 2.0), (" are on sale.", None)],
            ],
        ),
        (
            _DEFAULT + _HYPERLINK + _SYSTEM,
            True,
            [
                [
                    ("See the ", None),
                    ("tool", 8.0),
                    ("link", 2.0),
                    (" and the ", None),
                    ("shed", 8.0),
                    ("link", 2.0),
                    (".", None),
                ],
                [("SEEDS", 8.0), ("link", 2.0), (" are on sale.", None)],
            ],
        ),
    ],
    ids=["default", "hyperlink", "system", "hyperlink-and-system-read-only"],
    indirect=["writer_with_voices", "read_only"],
)
def test_lines_with_links(
    writer_with_voices: NativeAppSession, expected: list[list[tuple[str, float | None]]]
) -> None:
    """Tests the voices used for lines with links."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    helpers.move_to_top(writer)
    for line, speech in zip(
        ("See the tool and the shed.", "SEEDS are on sale."), expected, strict=True
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture_records(writer, wait_async=True)
        assert [(record.text, record.pitch) for record in spoken] == speech
        assert brailled[-1].full.removesuffix(" $l") == line


@pytest.mark.parametrize(
    "writer_with_voices", [_DEFAULT + _HYPERLINK + _SYSTEM], ids=["all"], indirect=True
)
def test_wrapped_link(writer_with_voices: NativeAppSession) -> None:
    """Tests the voices used for a link which spans several lines."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    helpers.move_to_top(writer)
    for _i in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture_records(writer, wait_async=True)

    for line, speech in (
        ("Plant tulips and", [("Plant ", None), ("tulips and", 8.0)]),
        ("roses and", [("roses and", 8.0)]),
        ("ferns now.", [("ferns", 8.0), ("link", 2.0), (" now.", None)]),
        ("Water them.", [("Water them.", None)]),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture_records(writer, wait_async=True)
        assert [(record.text.rstrip("\n"), record.pitch) for record in spoken] == speech
        assert brailled[-1].full.removesuffix(" $l") == line


@pytest.mark.parametrize(
    "writer_with_voices", [_DEFAULT + _ITALIAN_HYPERLINK], ids=["italian"], indirect=True
)
def test_active_voice_set(writer_with_voices: NativeAppSession) -> None:
    """Tests the voices used for links when only the active voice set has a hyperlink voice."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    for voice_set, speech in (
        ("it", [("SEEDS", 7.0), ("link  are on sale.", None)]),
        ("primary", [("SEEDS link are on sale.", None)]),
    ):
        writer.orca.set("SpeechManager", "ActiveVoiceSet", voice_set)
        helpers.move_to_top(writer)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture_records(writer, wait_async=True)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture_records(writer, wait_async=True)
        assert [(record.text, record.pitch) for record in spoken] == speech
        assert brailled[-1].full.removesuffix(" $l") == "SEEDS are on sale."


@pytest.mark.parametrize("read_only", [False, True], ids=["editable", "read-only"], indirect=True)
@pytest.mark.parametrize(
    "writer_with_voices", [_DEFAULT + _ITALIAN_HYPERLINK], ids=["italian"], indirect=True
)
def test_link_in_another_language(writer_with_voices: NativeAppSession) -> None:
    """Reads a link in Italian using the Italian hyperlink voice."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    helpers.move_to_top(writer)
    for _i in range(6):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture_records(writer, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture_records(writer, wait_async=True)
    assert [(record.text, record.pitch) for record in spoken] == [
        ("Vedi il ", None),
        ("libro", 7.0),
        ("link", None),
    ]
    assert brailled[-1].full.removesuffix(" $l") == "Vedi il libro"


@pytest.mark.parametrize(
    "writer_with_voices", [_DEFAULT + _VOLUME_AND_PITCH_RANGE], ids=["all"], indirect=True
)
def test_volume_and_pitch_range(writer_with_voices: NativeAppSession) -> None:
    """Tests voices which only differ in volume and pitch range."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    helpers.move_to_top(writer)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture_records(writer, wait_async=True)
    assert [(record.text, record.pitch_range, record.volume) for record in spoken] == [
        ("See the ", None, None),
        ("tool", 3.0, None),
        ("link", None, 2.0),
        (" and the ", None, None),
        ("shed", 3.0, None),
        ("link", None, 2.0),
        (".", None, None),
    ]
    assert brailled[-1].full.removesuffix(" $l") == "See the tool and the shed."


@pytest.mark.parametrize(
    "writer_with_voices",
    [_ITALIAN_DEFAULT + _ITALIAN_DIALECT_HYPERLINK],
    ids=["italian"],
    indirect=True,
)
def test_voice_set_for_dialect_of_default_voice(writer_with_voices: NativeAppSession) -> None:
    """Tests a voice set for the same language and dialect as the default voice."""

    writer = writer_with_voices
    writer.orca.set("SpeechPresenter", "SpeakMisspelledIndicator", False)
    writer.orca.set("SpeechPresenter", "SpeakTextAttributeChanges", "always")
    helpers.move_to_bottom(writer)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    helpers.capture_records(writer, wait_async=True)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture_records(writer, wait_async=True)
    assert [(record.text, record.voice_name) for record in spoken] == [
        ("Riga  bold molto bold off  italiana.", "Test second Italian voice")
    ]
    assert brailled[-1].full.removesuffix(" $l") == "Riga molto italiana."
