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

# pylint: disable=protected-access

# pylint: disable=import-outside-toplevel
"""Tests speech server voice and provider selection."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from orca.speechserver import SayAllContext
    from orca.spiel import SpeechServer

    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
def test_build_voice_families_prepends_default_family(
    test_context: OrcaTestContext,
) -> None:
    """_build_voice_families() puts the speech server's default family first."""

    i18n = test_context.Mock()
    i18n._ = lambda value: value
    i18n.C_ = lambda _context, value: value
    i18n.ngettext = lambda singular, plural, count: singular if count == 1 else plural
    test_context.patch_module("orca.orca_i18n", i18n)

    from orca.speechserver import SpeechServer, VoiceFamily

    server = SpeechServer("test")
    server._default_voice_name = "Default Voice"
    voices = (
        ("Alice", "en-US", None),
        ("Bob", "en-GB", "variant"),
    )

    families = server._build_voice_families(voices)

    assert [family[VoiceFamily.NAME] for family in families] == [
        "Default Voice",
        "Alice",
        "Bob",
    ]


@pytest.fixture(name="spiel_server")
def _spiel_server(test_context: OrcaTestContext, monkeypatch: pytest.MonkeyPatch) -> SpeechServer:
    """Provides two Spiel providers without starting speech on the session bus."""

    i18n = test_context.Mock()
    i18n._ = lambda value: value
    i18n.C_ = lambda _context, value: value
    i18n.ngettext = lambda singular, plural, count: singular if count == 1 else plural
    test_context.patch_module("orca.orca_i18n", i18n)
    from orca import spiel

    providers = []
    for name in ("First", "Second"):
        voices = test_context.mocker.MagicMock()
        items = [
            SimpleNamespace(props=SimpleNamespace(name=label, languages=["en-US"]))
            for label in (name, f"{name} alternate")
        ]
        voices.__iter__.return_value = items
        voices.__getitem__.side_effect = items.__getitem__
        voices.__len__.return_value = len(items)
        props = SimpleNamespace(name=name, well_known_name=f"org.example.{name}", voices=voices)
        providers.append(SimpleNamespace(props=props))

    speaker = SimpleNamespace(props=SimpleNamespace(providers=providers))
    monkeypatch.setattr(spiel, "_SPIEL_AVAILABLE", True)
    monkeypatch.setattr(spiel.SpeechServer, "DEFAULT_SPEAKER", speaker)
    monkeypatch.setattr(spiel.SpeechServer, "_active_servers", {})
    monkeypatch.setattr(spiel.SpeechServer, "_active_providers", {})
    monkeypatch.setattr(spiel.SpeechServer, "_SERVER_NAMES", {})
    spiel.SpeechServer._update_providers(providers)
    return spiel.SpeechServer("default")


@pytest.mark.unit
def test_spiel_provider_selection(spiel_server: SpeechServer) -> None:
    """Switching providers reports the selected ID and uses the new provider's voice."""

    from orca.speechserver import VoiceFamily

    spiel_server.set_voice_family(VoiceFamily({"name": "First alternate"}))
    spiel_server.set_output_module("org.example.Second")
    assert spiel_server.get_output_module() == "org.example.Second"
    voice = spiel_server._get_voice(None)
    assert voice is not None
    assert voice.props.name == "Second"
    spiel_server.set_output_module("default")
    assert spiel_server.get_output_module() == "default"
    voice = spiel_server._get_voice(None)
    assert voice is not None
    assert voice.props.name == "First"


@pytest.mark.unit
@pytest.mark.parametrize("feature", [1, 2])
@pytest.mark.parametrize("character", ["<", "&"])
def test_spiel_character_markup(
    spiel_server: SpeechServer, test_context: OrcaTestContext, feature: int, character: str
) -> None:
    """Send literal characters to voices which use SSML for spelling."""

    from orca import spiel

    features = SimpleNamespace(SSML_SAY_AS_CHARACTERS=1, SSML_SAY_AS_CHARACTERS_GLYPHS=2)
    test_context.patch_object(
        spiel,
        "Spiel",
        new=SimpleNamespace(VoiceFeature=features, Utterance=SimpleNamespace),
        create=True,
    )
    voice = spiel_server._get_voice(None)
    assert voice is not None
    voice.props.features = feature
    speak = test_context.patch_object(spiel_server, "_speak_utterance")
    spiel_server.speak_character(character)
    utterance = speak.call_args.args[0]
    assert utterance.is_ssml
    escaped = "&lt;" if character == "<" else "&amp;"
    attribute = ' format="glyphs"' if feature == 2 else ""
    expected = f'<say-as interpret-as="characters"{attribute}>{escaped}</say-as>'
    assert utterance.text == f"<speak>{expected}</speak>"


@pytest.mark.unit
def test_spiel_default_voice(spiel_server: SpeechServer) -> None:
    """Selecting the default voice releases the override set by the remote controller."""

    default, first, alternate = spiel_server.get_voice_families()
    spiel_server.set_voice_family(alternate)
    voice = spiel_server._get_voice(first)
    assert voice is not None
    assert voice.props.name == "First alternate"
    spiel_server.set_voice_family(default)
    assert spiel_server.get_voice_family()["name"] == default["name"]
    voice = spiel_server._get_voice(first)
    assert voice is not None
    assert voice.props.name == "First"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("signal", "feature"),
    [("word-started", 1), ("sentence-started", 2), ("range-started", 4), ("mark-reached", 8)],
)
@pytest.mark.parametrize("interrupt", [False, True])
def test_spiel_say_all_offsets(
    spiel_server: SpeechServer,
    test_context: OrcaTestContext,
    signal: str,
    feature: int,
    interrupt: bool,
) -> None:
    """Say All stops at the current word or sentence, or finishes at the end of the text."""

    from orca import spiel
    from orca.acss import ACSS
    from orca.speechserver import SayAllContext

    features = SimpleNamespace(EVENTS_WORD=1, EVENTS_SENTENCE=2, EVENTS_RANGE=4, EVENTS_SSML_MARK=8)
    test_context.patch_object(
        spiel, "Spiel", new=SimpleNamespace(VoiceFeature=features), create=True
    )
    speaker = test_context.Mock()
    utterance = test_context.Mock()
    utterance.get_voice.return_value.get_features.return_value = feature
    test_context.patch_object(spiel_server, "_speaker", new=speaker)
    test_context.patch_object(spiel_server, "_create_utterance", return_value=utterance)
    test_context.patch_object(spiel_server, "_speak_utterance")
    positions: list[tuple[int, int, int | None]] = []

    def progress(context: SayAllContext, kind: int) -> None:
        positions.append((kind, context.current_offset, context.current_end_offset))

    def emit(name: str, *args: str | int) -> None:
        for call in speaker.connect.call_args_list:
            event, callback, data = call.args
            if event == name:
                callback(speaker, utterance, *args, data)
                return
        pytest.fail(f"No handler for {name}")

    context = SayAllContext(None, "One. Two.", 40, 49)
    spiel_server.say_all(iter([(context, ACSS())]), progress)
    if signal == "mark-reached":
        emit(signal, "5:9")
        emit(signal, "bookmark")
    else:
        emit(signal, 5, 9)
        emit(signal, 9, 12)
    assert positions == [(SayAllContext.PROGRESS, 45, 49)]

    if interrupt:
        emit("utterance-canceled")
        assert positions[1:] == [(SayAllContext.INTERRUPTED, 45, 49)]
    else:
        emit("utterance-finished")
        assert positions[1:] == [(SayAllContext.COMPLETED, 49, None)]
