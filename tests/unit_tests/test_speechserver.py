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
