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

# pylint: disable=protected-access,import-outside-toplevel

"""Speech Dispatcher voice and punctuation overrides."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

if TYPE_CHECKING:
    from typing import Any, NoReturn

    from orca.speechdispatcherfactory import SpeechServer

    from .orca_test_context import OrcaTestContext

    _Dispatcher = tuple[SpeechServer, list[str], list[tuple[str, str | None]]]


@pytest.fixture(name="dispatcher")
def _dispatcher(test_context: OrcaTestContext, monkeypatch: pytest.MonkeyPatch) -> _Dispatcher:
    """Use the real backend with a recording Speech Dispatcher connection."""

    speechd = pytest.importorskip("speechd")
    i18n = Mock()
    i18n._ = lambda value: value
    i18n.C_ = lambda _context, value: value
    i18n.ngettext = lambda singular, plural, count: singular if count == 1 else plural
    test_context.patch_module("orca.orca_i18n", i18n)
    from orca import speechserver
    from orca.speechdispatcherfactory import SpeechServer
    from orca.speechserver import PunctuationStyle

    server = SpeechServer.__new__(SpeechServer)
    speechserver.SpeechServer.__init__(server)
    server._current_synthesis_voice = None
    server._restored_voice_key = None
    server._output_module = None
    server._voice_families_cache = {}
    server._default_voice_name = "Test default voice"
    server._applied_punctuation_level = None
    server._current_capitalization_style = "none"
    server._punctuation_mode_map = {
        style: getattr(speechd.PunctuationMode, style.name, speechd.PunctuationMode.SOME)
        for style in PunctuationStyle
    }
    current = None
    requests = []
    queued = []

    def set_punctuation(value: str) -> None:
        nonlocal current
        current = value
        requests.append(value)

    def record(text: str, **_kwargs: Any) -> None:
        queued.append((text, current))

    server._client = Mock(set_punctuation=Mock(side_effect=set_punctuation))
    server._client.speak.side_effect = record
    server._client.char.side_effect = record
    monkeypatch.setattr(server, "_debug_sd_values", lambda _text: None)
    server._callback_type_map = {}
    server.update_punctuation_level(PunctuationStyle.MOST)
    requests.clear()
    return server, requests, queued


@pytest.mark.unit
@pytest.mark.parametrize("name", ["", "Test default voice"])
def test_restore_default_voice(dispatcher: _Dispatcher, name: str) -> None:
    """Restores the language's voice after an explicitly named voice."""

    from orca.acss import ACSS

    server, _requests, _queued = dispatcher
    client = server._client
    assert client is not None
    client.list_synthesis_voices.return_value = [("English", "en-US", None)]
    default = ACSS({ACSS.FAMILY: {"name": name, "lang": "en", "dialect": "US"}})
    uppercase = ACSS({ACSS.FAMILY: {"name": "Uppercase"}})
    server.speak("Before", default)
    server.speak("ARIA", uppercase)
    server.speak("and", default)
    server.speak("more", default)
    server.speak("HTML", uppercase)
    server.speak("roles", default)

    assert [call.args[0] for call in client.set_synthesis_voice.call_args_list] == [
        "Uppercase",
        "English",
        "Uppercase",
        "English",
    ]
    client.list_synthesis_voices.assert_called_once()


@pytest.mark.unit
def test_language_change_after_restoring_default_voice(dispatcher: _Dispatcher) -> None:
    """An unnamed voice follows changes in language after a named voice."""

    from orca.acss import ACSS
    from orca.speechserver import VoiceFamily

    server, _requests, _queued = dispatcher
    client = server._client
    assert client is not None
    client.list_synthesis_voices.return_value = [
        ("English", "en-US", None),
        ("French", "fr-FR", None),
    ]
    server.set_voice_family(VoiceFamily({"name": "Uppercase"}))
    server.set_voice_family(
        VoiceFamily({"name": "Test default voice", "lang": "en", "dialect": "US"})
    )
    server.speak("Bonjour", ACSS({ACSS.FAMILY: {"lang": "fr", "dialect": "FR"}}))
    server.speak("Hallo", ACSS({ACSS.FAMILY: {"lang": "de", "dialect": "DE"}}))
    assert [call.args[0] for call in client.set_synthesis_voice.call_args_list] == [
        "Uppercase",
        "English",
        "French",
        "",
    ]


@pytest.mark.unit
@pytest.mark.parametrize("level", ["none", "some", "most", "all"])
@pytest.mark.parametrize("failure", [False, True])
def test_punctuation_override_is_scoped_to_utterance(
    dispatcher: _Dispatcher, level: str, failure: bool
) -> None:
    """Code retains its override until the next ordinary utterance, even after failure."""

    from orca.acss import ACSS
    from orca.speechserver import PunctuationStyle, SayAllContext

    server, requests, queued = dispatcher
    initial = PunctuationStyle[level.upper()]
    server.update_punctuation_level(initial)
    requests.clear()
    if failure:
        assert server._client is not None
        record = server._client.speak.side_effect

        def fail(text: str, **kwargs: Any) -> NoReturn:
            record(text, **kwargs)
            raise RuntimeError("synthesis failed")

        server._client.speak.side_effect = fail

    # Both navigation and Say All submit through the same backend path.
    server.speak("return 0;", ACSS({ACSS.PUNCTUATIONS: "all"}))
    assert server._current_punctuation_level == initial
    context = SayAllContext(None, "    }", 0, 5)
    server._say_all(iter([(context, ACSS({ACSS.PUNCTUATIONS: "all"}))]), Mock())
    server.speak("Following prose.", ACSS({}))

    all_mode = server._punctuation_mode_map[PunctuationStyle.ALL]
    initial_mode = server._punctuation_mode_map[initial]
    assert [mode for _text, mode in queued] == [all_mode, all_mode, initial_mode]
    assert server._current_punctuation_level == initial
    assert requests == ([all_mode, initial_mode] if initial != PunctuationStyle.ALL else [])


@pytest.mark.unit
@pytest.mark.parametrize("method", ["speak", "speak_character", "speak_key_event"])
def test_character_after_code_uses_configured_punctuation(
    dispatcher: _Dispatcher, method: str
) -> None:
    """Character and key presentation also replace the preceding utterance's override."""

    from orca.acss import ACSS
    from orca.speechserver import PunctuationStyle

    server, requests, queued = dispatcher
    server.speak("return 0;", ACSS({ACSS.PUNCTUATIONS: "all"}))
    argument = ";"
    if method == "speak_key_event":
        argument = Mock()
        argument.get_key_name.return_value = ";"
        argument.get_locking_state_string.return_value = ""
    getattr(server, method)(argument)

    all_mode = server._punctuation_mode_map[PunctuationStyle.ALL]
    configured_mode = server._punctuation_mode_map[PunctuationStyle.MOST]
    assert requests == [all_mode, configured_mode]
    assert [mode for _text, mode in queued] == [all_mode, configured_mode]


@pytest.mark.unit
def test_setting_changed_during_override_is_used_for_next_utterance(
    dispatcher: _Dispatcher,
) -> None:
    """An override must not replace or restore an outdated user preference."""

    from orca.acss import ACSS
    from orca.speechserver import PunctuationStyle

    server, _requests, queued = dispatcher
    server.speak("return 0;", ACSS({ACSS.PUNCTUATIONS: "all"}))
    server.update_punctuation_level(PunctuationStyle.NONE)
    server.speak("Following prose.")
    assert queued[-1][1] == server._punctuation_mode_map[PunctuationStyle.NONE]
    assert server._current_punctuation_level == PunctuationStyle.NONE


@pytest.mark.unit
def test_failed_punctuation_change_is_retried(dispatcher: _Dispatcher) -> None:
    """Only successful commands update the applied punctuation cache."""

    from orca.acss import ACSS
    from orca.speechserver import PunctuationStyle

    server, _requests, queued = dispatcher
    assert server._client is not None
    setter = server._client.set_punctuation.side_effect
    server._client.set_punctuation.side_effect = RuntimeError("punctuation command failed")
    with pytest.raises(RuntimeError, match="punctuation command failed"):
        server.speak("return 0;", ACSS({ACSS.PUNCTUATIONS: "all"}))
    server._client.set_punctuation.side_effect = setter
    server.speak("return 0;", ACSS({ACSS.PUNCTUATIONS: "all"}))
    assert queued[-1][1] == server._punctuation_mode_map[PunctuationStyle.ALL]


@pytest.mark.unit
def test_new_connection_reapplies_configured_punctuation(
    dispatcher: _Dispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new connection must not inherit the previous connection's cached level."""

    import speechd

    from orca.speechserver import PunctuationStyle

    server, requests, _queued = dispatcher
    server._output_module = None
    monkeypatch.setattr(speechd, "SSIPClient", Mock(return_value=server._client))
    server._init()
    assert requests == [server._punctuation_mode_map[PunctuationStyle.MOST]]


@pytest.mark.unit
@pytest.mark.parametrize("fail_again", [False, True])
def test_retry_after_disconnect(
    dispatcher: _Dispatcher, monkeypatch: pytest.MonkeyPatch, fail_again: bool
) -> None:
    """Retry the interrupted utterance once on the new connection."""

    import speechd

    attempts = []

    class Client(Mock):
        """A speech connection that can disconnect while spelling."""

        def char(self, text: str) -> None:
            """Record which connection received the character."""

            attempts.append((self, text))
            if self is original or fail_again:
                raise speechd.SSIPCommunicationError("Disconnected")

    server, _requests, _queued = dispatcher
    server._client = original = Client()
    replacement = Client()
    monkeypatch.setattr(speechd, "SSIPClient", Mock(return_value=replacement))
    server.speak("x")
    assert attempts == [(original, "x"), (replacement, "x")]


@pytest.mark.unit
def test_speak_when_reconnecting_fails(
    dispatcher: _Dispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Speaking does not raise an exception when reconnecting fails."""

    import speechd

    from orca.acss import ACSS
    from orca.speechserver import CapitalizationStyle

    server, _requests, _queued = dispatcher
    error = speechd.SSIPCommunicationError("Disconnected")
    monkeypatch.setattr(speechd, "SSIPClient", Mock(side_effect=error))

    server._client = Mock()
    server._client.set_language.side_effect = error
    server.speak("hello", ACSS({ACSS.FAMILY: {"name": "", "lang": "en", "dialect": "US"}}))
    assert server._client is None

    server._client = Mock()
    server._client.set_cap_let_recogn.side_effect = error
    server.speak_character("A", cap_style=CapitalizationStyle.SPELL)
    assert server._client is None


@pytest.mark.unit
def test_capitalization_style_after_reconnecting(
    dispatcher: _Dispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The capitalization style is set once on a new connection."""

    import speechd

    server, _requests, _queued = dispatcher
    server._client = Mock()
    server._client.set_cap_let_recogn.side_effect = speechd.SSIPCommunicationError("Disconnected")
    replacement = Mock()
    monkeypatch.setattr(speechd, "SSIPClient", Mock(return_value=replacement))
    server.update_capitalization_style("icon")
    replacement.set_cap_let_recogn.assert_called_once_with("icon")


@pytest.mark.unit
def test_speech_resumes_when_capitalization_style_is_rejected(
    dispatcher: _Dispatcher, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The interrupted text is spoken even if the new connection rejects the style."""

    import speechd

    class Client(Mock):
        """A connection which records the text it speaks."""

        def char(self, text: str) -> None:
            """Speaks text, or fails if this is the original connection."""

            if self is original:
                raise speechd.SSIPCommunicationError("Disconnected")
            spoken.append(text)

    spoken: list[str] = []
    server, _requests, _queued = dispatcher
    server.update_capitalization_style("icon")
    server._client = original = Client()
    replacement = Client()
    replacement.set_cap_let_recogn.side_effect = speechd.SSIPCommandError(400, "Rejected", "SET")
    monkeypatch.setattr(speechd, "SSIPClient", Mock(return_value=replacement))
    server.speak("x")
    replacement.set_cap_let_recogn.assert_called_once_with("icon")
    assert spoken == ["x"]
