# Copyright 2006, 2007, 2008, 2009 Brailcom, o.p.s.
# Copyright © 2024 GNOME Foundation Inc.
#
# Author: Andy Holmes <andyholmes@gnome.org>
# Contributor: Tomas Cerha <cerha@brailcom.org>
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

# pylint: disable=broad-exception-caught
# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-statements
# pylint: disable=too-many-locals

"""Provides an Orca speech server for Spiel backend."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import gi

try:
    gi.require_version("Spiel", "1.0")
    from gi.repository import Spiel  # pylint: disable=no-name-in-module

    _SPIEL_AVAILABLE = True
except Exception:
    _SPIEL_AVAILABLE = False

from . import debug, guilabels, speechserver, systemd
from .acss import ACSS
from .speechserver import CapitalizationStyle, VoiceFamily
from .ssml import SSML, SSMLCapabilities

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from typing import ClassVar

    from gi.repository import Gio, GLib

    from . import input_event

    _SayAllData = tuple[
        Callable[[speechserver.SayAllContext, int], None], Spiel.Utterance, list[int]
    ]


class SpeechServer(speechserver.SpeechServer):
    """Spiel speech server for Orca."""

    _active_providers: ClassVar[dict[str, Spiel.Provider]] = {}
    _LOG_PREFIX: ClassVar[str] = "SPIEL"

    DEFAULT_SPEAKER: Spiel.Speaker | None = None

    @staticmethod
    def get_factory_name() -> str:
        return guilabels.SPIEL

    @staticmethod
    def get_speech_servers() -> list[speechserver.SpeechServer]:
        servers = []
        default = SpeechServer._get_speech_server(SpeechServer.DEFAULT_SERVER_ID)
        if default is not None and SpeechServer.DEFAULT_SPEAKER is not None:
            servers.append(default)
            for provider in SpeechServer.DEFAULT_SPEAKER.props.providers:
                server = SpeechServer._get_speech_server(provider.props.well_known_name)
                if server is not None:
                    servers.append(server)
        return servers

    @classmethod
    def _update_providers(cls, providers: Gio.ListModel, *_args: int) -> None:
        """Shutdown unavailable providers."""

        cls._SERVER_NAMES = {SpeechServer.DEFAULT_SERVER_ID: guilabels.DEFAULT_SYNTHESIZER}
        for provider in providers:
            cls._SERVER_NAMES[provider.props.well_known_name] = provider.props.name

        # Shutdown unavailable providers
        for well_known_name, server in list(cls._active_servers.items()):
            if well_known_name not in cls._SERVER_NAMES:
                server.shutdown()

        cls._active_providers = {p.props.well_known_name: p for p in providers}

        # Update the default server's voices
        if len(providers) > 0 and cls.DEFAULT_SERVER_ID in cls._active_servers:
            server = cls._active_servers[cls.DEFAULT_SERVER_ID]
            assert isinstance(server, SpeechServer)
            server.update_voices(providers[0].props.voices)

    def update_voices(self, voices: Gio.ListModel, *_args: int) -> None:
        """Update the list of known voices for the server.

        get_voice_families() prepends the list with the locale default and
        the default family.
        """
        tokens = ["SPIEL: Updating voices for provider", self._id, ", got", len(voices), "voices"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        voice_profiles: tuple[tuple[str, str, None], ...] = ()
        for voice in voices:
            for language in voice.props.languages:
                voice_profiles += ((voice.props.name, language, None),)

        self._current_voice_profiles = voice_profiles
        tokens = ["SPIEL: Updated voice profiles:", len(voice_profiles), "profiles"]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    # *** Instance methods ***

    def __init__(self, server_id: str) -> None:
        # The speechServerInfo setting is not connected to the speechServerFactory. As a result,
        # the user's chosen server (synthesizer) might be from speech-dispatcher.
        if (
            server_id != SpeechServer.DEFAULT_SERVER_ID
            and server_id not in SpeechServer._active_providers
        ):
            server_id = SpeechServer.DEFAULT_SERVER_ID

        super().__init__(server_id)
        self._speaker: Spiel.Speaker | None = None
        self._current_voice_profiles = ()
        self._provider: Spiel.Provider | None = None
        self._voices_id: int | None = None
        self._default_voice_name: str = ""
        self._current_voice: Spiel.Voice | None = None
        if not _SPIEL_AVAILABLE:
            msg = "ERROR: Spiel is not available"
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            return

        try:
            self._init()
        except Exception as error:
            debug.print_exception(debug.LEVEL_WARNING)
            tokens = ["ERROR: Spiel service failed to connect", error]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
        else:
            SpeechServer._active_servers[server_id] = self

    def _get_rate(self, acss_rate: float) -> float:
        # The default 50 (0-100) to Spiel's 1.0 (0.1-10.0)
        if acss_rate == 100:
            return 10.0
        rate = (acss_rate / 100.0) * 2
        if acss_rate > 50:
            rate += (rate % 1) * 9
        return max(0.1, min(rate, 10.0))

    def _get_pitch(self, acss_pitch: float) -> float:
        # The default 5.0 (0-10.0) is mapped to Spiel's 1.0 (0-2.0)
        pitch = acss_pitch / 5.0
        return max(0.0, min(pitch, 2.0))

    def _get_volume(self, acss_volume: float) -> float:
        # The default 5.0 (0-10.0) to Spiel's 1.0 (0-2.0)
        volume = acss_volume / 10.0
        return max(0.0, min(volume, 2.0))

    def _get_language(self, acss_family: VoiceFamily | None) -> str:
        lang, dialect = self._get_language_and_dialect(acss_family)
        return lang + "-" + dialect

    def _get_voice(self, acss_family: VoiceFamily | None) -> Spiel.Voice | None:
        """Return a Spiel voice for an ACSS family.

        If an exact match is not found the fallback will prioritize
        lang-dialect, then lang, and failing that anything available. This
        method may return None, in the rare case no voices are available.
        """
        # Use voices from the current provider, not all voices from the speaker
        if self._provider is None or len(self._provider.props.voices) == 0:
            tokens = ["SPIEL: No voices available for provider", self._id]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return None

        if acss_family is None:
            acss_family = VoiceFamily(None)
        acss_name = acss_family.get(speechserver.VoiceFamily.NAME)
        acss_lang, acss_dialect = self._get_language_and_dialect(acss_family)
        accs_lang_dialect = f"{acss_lang}-{acss_dialect}"

        # If we have a tracked voice, prioritize it over ACSS family. This allows D-Bus voice
        # changes to take precedence.
        if self._current_voice:
            return self._current_voice

        # If no specific voice family is requested, use first available voice.
        voices = self._provider.props.voices
        if not acss_name:
            return voices[0] if voices else None

        fallback = voices[0]
        fallback_lang = None
        for voice in voices:
            # Prioritize the voice language, dialect and then family
            for language in voice.props.languages:
                [lang, _, dialect] = language.partition("-")
                if lang == acss_lang:
                    if fallback_lang not in [accs_lang_dialect, acss_lang]:
                        fallback = voice
                        fallback_lang = language

                    if dialect == acss_dialect:
                        break
            else:
                # next voice
                continue

            # Language and dialect are ensured, so a match here is perfect
            if acss_name in [self._default_voice_name, voice.props.name]:
                return voice

        return fallback

    def _debug_spiel_values(self, prefix: str = "") -> None:
        if debug.debugLevel > debug.LEVEL_INFO:
            return

        try:
            rate_val = self._get_rate(self._current_voice_properties.get(ACSS.RATE, 50.0))
            pitch_val = self._get_pitch(self._current_voice_properties.get(ACSS.AVERAGE_PITCH, 5.0))
            volume_val = self._get_volume(self._current_voice_properties.get(ACSS.GAIN, 5.0))
            language = self._get_language(
                self._current_voice_properties.get(ACSS.FAMILY, VoiceFamily(None)),
            )
            rate = str(rate_val)
            pitch = str(pitch_val)
            volume = str(volume_val)
        except Exception:
            rate = pitch = volume = language = "(exception occurred)"

        family = self._current_voice_properties.get(ACSS.FAMILY)

        punctuation_style = self._current_punctuation_level.name

        tokens = [
            "SPIEL:",
            prefix,
            "\nORCA rate",
            self._current_voice_properties.get(ACSS.RATE),
            ", pitch",
            self._current_voice_properties.get(ACSS.AVERAGE_PITCH),
            ", volume",
            self._current_voice_properties.get(ACSS.GAIN),
            ", language",
            self._get_language_and_dialect(family)[0],
            ", punctuation:",
            punctuation_style,
            "\nSPIEL rate",
            rate,
            ", pitch",
            pitch,
            ", volume",
            volume,
            ", language",
            language,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _init(self) -> None:
        # Maintain a speaker singleton for all providers
        if SpeechServer.DEFAULT_SPEAKER is None:
            SpeechServer.DEFAULT_SPEAKER = Spiel.Speaker.new_sync(None)
            SpeechServer.DEFAULT_SPEAKER.props.providers.connect(
                "items-changed",
                SpeechServer._update_providers,
            )
            SpeechServer._update_providers(SpeechServer.DEFAULT_SPEAKER.props.providers)

        self._speaker = SpeechServer.DEFAULT_SPEAKER
        self._current_voice_properties = {}
        self._default_voice_name = guilabels.SPEECH_DEFAULT_VOICE % SpeechServer._SERVER_NAMES.get(
            self._id,
            self._id,
        )

        if not SpeechServer._active_providers:
            msg = "ERROR: No Spiel providers available."
            debug.print_message(debug.LEVEL_WARNING, msg, timestamp=True)
            systemd.get_manager().set_status("Speech", "not connected")
            return

        self._provider = SpeechServer._active_providers.get(self._id)
        if self._provider is None:
            self._provider = next(iter(SpeechServer._active_providers.values()))

        # Load the provider voices for this server
        if self._id != SpeechServer.DEFAULT_SERVER_ID:
            self._voices_id = self._provider.props.voices.connect(
                "items-changed",
                self.update_voices,
            )
            tokens = [
                "SPIEL: Connected voices signal with ID",
                self._voices_id,
                "for provider",
                self._id,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self.update_voices(self._provider.props.voices)
        else:
            msg = "SPIEL: No voices signal connection for default server"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            if len(self._speaker.props.providers) > 0:
                provider = self._speaker.props.providers[0]
                self.update_voices(provider.props.voices)

    def _create_utterance(self, text: str, acss: ACSS) -> Spiel.Utterance | None:
        default = self._default_voice
        default_pitch: float = default.get(ACSS.AVERAGE_PITCH, 5.0)
        default_rate: float = default.get(ACSS.RATE, 50)
        default_volume: float = default.get(ACSS.GAIN, 5.0)
        pitch = self._get_pitch(acss.get(ACSS.AVERAGE_PITCH, default_pitch))
        rate = self._get_rate(acss.get(ACSS.RATE, default_rate))
        volume = self._get_volume(acss.get(ACSS.GAIN, default_volume))
        voice = self._get_voice(acss.get(ACSS.FAMILY, default.get(ACSS.FAMILY, VoiceFamily(None))))

        if voice is None:
            debug.print_message(debug.LEVEL_WARNING, "No available voices", timestamp=True)
            return None

        # If the text is not pre-formatted SSML, and the voice supports it,
        # convert the text to SSML with word offsets marked.
        is_ssml = text.startswith("<speak>") and text.endswith("</speak>")
        if not is_ssml and voice.props.features & Spiel.VoiceFeature.EVENTS_SSML_MARK:
            text = SSML.markup_text(text, SSMLCapabilities.MARK)
            is_ssml = True

        return Spiel.Utterance(
            text=text,
            pitch=pitch,
            rate=rate,
            volume=volume,
            voice=voice,
            is_ssml=is_ssml,
        )

    def _speak_utterance(self, utterance: Spiel.Utterance, acss: ACSS) -> None:
        if not utterance:
            return

        self._apply_acss(acss)
        self._debug_spiel_values(f"Speaking '{utterance.props.text}' ")
        if self._speaker is not None:
            self._speaker.speak(utterance)

    def get_voice_families(self) -> list[speechserver.VoiceFamily]:
        return self._build_voice_families(self._current_voice_profiles)

    def speak_character(
        self,
        character: str,
        acss: ACSS | None = None,
        cap_style: CapitalizationStyle | None = None,
    ) -> None:
        debug.print_tokens(debug.LEVEL_INFO, ["SPIEL Character: '", character, "'"])

        if not acss:
            acss = ACSS(self._default_voice)

        voice = self._get_voice(acss.get(ACSS.FAMILY, VoiceFamily(None)))
        if voice is None:
            debug.print_message(debug.LEVEL_WARNING, "No available voices", timestamp=True)
            return

        features = voice.props.features
        if features & Spiel.VoiceFeature.SSML_SAY_AS_CHARACTERS_GLYPHS:
            text = (
                "<speak>"
                f'<say-as interpret-as="characters" format="glyphs">{character}</say-as>'
                "</speak>"
            )
        elif features & Spiel.VoiceFeature.SSML_SAY_AS_CHARACTERS:
            text = f'<speak><say-as interpret-as="characters">{character}</say-as></speak>'
        else:
            text = character

        utterance = self._create_utterance(text, acss)
        self._speak_utterance(utterance, acss)

    def speak_key_event(self, event: input_event.KeyboardEvent, acss: ACSS | None = None) -> None:
        """Speaks event."""

        event_string = event.get_key_name()
        locking_state_string = event.get_locking_state_string()
        event_string = f"{event_string} {locking_state_string}".strip()
        if len(event_string) == 1:
            tokens = ["SPIEL: Speaking '", event_string, "' as key"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self._apply_acss(acss)
            self.speak_character(event_string, acss)
        else:
            tokens = ["SPIEL: Speaking '", event_string, "' as string"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self.speak(event_string, acss=acss)

    def speak(self, text: str | None = None, acss: ACSS | None = None) -> None:
        if not text:
            return

        if not acss:
            acss = ACSS(self._default_voice)

        if len(text) == 1:
            tokens = ["SPIEL: Speaking '", text, "' as char"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            self._apply_acss(acss)
            self.speak_character(text, acss)
        else:
            tokens = ["SPIEL: Speaking '", text, "' as string"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            utterance = self._create_utterance(text, acss)
            self._speak_utterance(utterance, acss)

    def say_all(
        self,
        utterance_iterator: Iterator[tuple[speechserver.SayAllContext, ACSS]],
        progress_callback: Callable[[speechserver.SayAllContext, int], None],
    ) -> None:
        """Iterates through the given utterance_iterator, speaking each utterance."""

        try:
            context, acss_data = next(utterance_iterator)
            # Convert dict to ACSS if needed for compatibility with speech generation system
            acss = ACSS(acss_data) if isinstance(acss_data, dict) else acss_data
        except StopIteration:
            pass
        else:

            def _utterance_started(
                _speaker: Spiel.Speaker, utterance: Spiel.Utterance, sayall_data: _SayAllData
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["STARTED:", utterance.props.text])
                (callback, current_utterance, _) = sayall_data
                if current_utterance == utterance:
                    callback(context, speechserver.SayAllContext.PROGRESS)

            def _utterance_finished(
                speaker: Spiel.Speaker, utterance: Spiel.Utterance, sayall_data: _SayAllData
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["FINISHED:", utterance.props.text])
                (callback, current_utterance, handlers) = sayall_data
                if current_utterance == utterance:
                    callback(context, speechserver.SayAllContext.PROGRESS)
                    for handler in handlers:
                        speaker.disconnect(handler)
                    callback(context, speechserver.SayAllContext.COMPLETED)
                    context.current_offset = context.end_offset
                    context.current_end_offset = None
                    self.say_all(utterance_iterator, callback)

            def _utterance_canceled(
                speaker: Spiel.Speaker, utterance: Spiel.Utterance, sayall_data: _SayAllData
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["CANCELED:", utterance.props.text])
                (callback, current_utterance, handlers) = sayall_data
                if current_utterance == utterance:
                    for handler in handlers:
                        speaker.disconnect(handler)
                    callback(context, speechserver.SayAllContext.INTERRUPTED)

            def _utterance_error(
                speaker: Spiel.Speaker,
                utterance: Spiel.Utterance,
                error: GLib.Error,
                sayall_data: _SayAllData,
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["ERROR:", utterance.props.text])
                debug.print_tokens(debug.LEVEL_WARNING, ["ERROR:", error])
                (callback, current_utterance, handlers) = sayall_data
                if current_utterance == utterance:
                    for handler in handlers:
                        speaker.disconnect(handler)
                    callback(context, speechserver.SayAllContext.INTERRUPTED)

            def _mark_reached(
                _speaker: Spiel.Speaker,
                utterance: Spiel.Utterance,
                name: str,
                sayall_data: _SayAllData,
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["MARK REACHED:", name])
                (callback, current_utterance, _handlers) = sayall_data
                if current_utterance == utterance:
                    callback(context, speechserver.SayAllContext.PROGRESS)

            def _range_started(
                _speaker: Spiel.Speaker,
                utterance: Spiel.Utterance,
                start: int,
                end: int,
                sayall_data: _SayAllData,
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["RANGE STARTED:", start, "-", end])
                (callback, current_utterance, _handlers) = sayall_data
                if current_utterance == utterance:
                    # TODO: map start/end to current_offset/current_end_offset
                    callback(context, speechserver.SayAllContext.PROGRESS)

            def _word_started(
                _speaker: Spiel.Speaker,
                utterance: Spiel.Utterance,
                start: int,
                end: int,
                sayall_data: _SayAllData,
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["WORD STARTED:", start, "-", end])
                (callback, current_utterance, _handlers) = sayall_data
                if current_utterance == utterance:
                    context.current_offset = start
                    context.current_end_offset = end
                    # TODO: map start/end to current_offset/current_end_offset
                    callback(context, speechserver.SayAllContext.PROGRESS)

            def _sentence_started(
                _speaker: Spiel.Speaker,
                _utterance: Spiel.Utterance,
                start: int,
                end: int,
                sayall_data: _SayAllData,
            ) -> None:
                debug.print_tokens(debug.LEVEL_INFO, ["SENTENCE STARTED:", start, "-", end])
                (callback, current_utterance, _handlers) = sayall_data
                if current_utterance == _utterance:
                    # TODO: map start/end to current_offset/current_end_offset
                    callback(context, speechserver.SayAllContext.PROGRESS)

            spiel_utterance = self._create_utterance(context.utterance, acss)
            if not spiel_utterance:
                return

            handlers = []
            sayall_data = (progress_callback, spiel_utterance, handlers)
            if self._speaker is not None:
                handlers += [
                    self._speaker.connect("utterance-started", _utterance_started, sayall_data),
                    self._speaker.connect("utterance-finished", _utterance_finished, sayall_data),
                    self._speaker.connect("utterance-canceled", _utterance_canceled, sayall_data),
                    self._speaker.connect("utterance-error", _utterance_error, sayall_data),
                ]

            # Use the range-started signal for progress, if supported
            if hasattr(spiel_utterance, "props") and hasattr(spiel_utterance.props, "voice"):
                voice = spiel_utterance.props.voice
                features = voice.props.features
            else:
                features = 0
            if self._speaker is not None:
                if features & Spiel.VoiceFeature.EVENTS_WORD:
                    handlers.append(
                        self._speaker.connect("word-started", _word_started, sayall_data),
                    )
                if features & Spiel.VoiceFeature.EVENTS_SENTENCE:
                    handlers.append(
                        self._speaker.connect("sentence-started", _sentence_started, sayall_data),
                    )
                if features & Spiel.VoiceFeature.EVENTS_RANGE:
                    handlers.append(
                        self._speaker.connect("range-started", _range_started, sayall_data),
                    )
                if features & Spiel.VoiceFeature.EVENTS_SSML_MARK:
                    handlers.append(
                        self._speaker.connect("mark-reached", _mark_reached, sayall_data),
                    )

            self._speak_utterance(spiel_utterance, acss)

    def _maybe_shutdown(self) -> bool:
        # If we're not the last speaker, don't shut down.
        if len(SpeechServer._active_servers) > 1:
            return False

        # If there's not a default speaker, there's nothing we can do.
        if SpeechServer.DEFAULT_SPEAKER is None:
            return True

        # Don't immediately cut off speech.
        for _ in range(200):
            try:
                if not SpeechServer.DEFAULT_SPEAKER.props.speaking:
                    SpeechServer.DEFAULT_SPEAKER.pause()
                    break
            except (AttributeError, TypeError):
                break
            time.sleep(0.01)

        SpeechServer.DEFAULT_SPEAKER = None
        return True

    def stop(self) -> None:
        if self._speaker is not None:
            self._speaker.cancel()

    def shutdown(self) -> None:
        tokens: list[str | int | Exception | None] = [
            "SPIEL: Shutting down server",
            self._id,
            ", voices_id:",
            self._voices_id,
        ]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        if (
            self._id != SpeechServer.DEFAULT_SERVER_ID
            and self._voices_id is not None
            and self._provider is not None
        ):
            try:
                self._provider.props.voices.disconnect(self._voices_id)
                tokens = ["SPIEL: Successfully disconnected voices signal", self._voices_id]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                self._voices_id = None
            except Exception as error:
                tokens = [
                    "SPIEL: Error disconnecting voices signal",
                    self._voices_id,
                    ":",
                    error,
                ]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
                self._voices_id = None
        self._maybe_shutdown()
        if self._id in SpeechServer._active_servers:
            del SpeechServer._active_servers[self._id]

    def reset(self) -> None:
        if self._speaker is not None:
            self._speaker.cancel()
        if (
            self._id != SpeechServer.DEFAULT_SERVER_ID
            and self._voices_id is not None
            and self._provider is not None
        ):
            try:
                self._provider.props.voices.disconnect(self._voices_id)
                self._voices_id = None
            except Exception as error:
                tokens = ["SPIEL: Error disconnecting voices signal in reset:", error]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
                self._voices_id = None
        self._init()
        if self._provider is not None:
            systemd.get_manager().set_status("Speech", "reconnected")
        else:
            systemd.get_manager().set_status("Speech", "not connected")

    def get_voice_families_for_language(
        self,
        language: str,
        dialect: str = "",
        variant: str | None = None,
        maximum: int | None = None,
    ) -> list[tuple[str, str, str | None]]:
        """Returns the families for language available in the current synthesizer."""

        if not language:
            language, dialect = self._get_language_and_dialect(None)

        target_language, target_dialect = self._normalized_language_and_dialect(language, dialect)
        candidates, fallbacks = self._filter_voices_for_language(
            self._current_voice_profiles,
            target_language,
            target_dialect,
            variant=variant,
            maximum=maximum,
        )
        if not candidates and fallbacks:
            return fallbacks
        return candidates

    def get_output_module(self) -> str:
        """Returns the output module associated with this speech server."""

        if self._provider is not None:
            return self._provider.props.name

        return self._id

    def set_output_module(self, module_id: str) -> None:
        """Set the speech output module to the specified provider."""

        if module_id not in SpeechServer._active_providers:
            tokens: list[str | int | dict[str, Spiel.Provider] | Exception | None] = [
                "SPIEL:",
                module_id,
                "is not in",
                SpeechServer._active_providers,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        if self._id == module_id:
            tokens = ["SPIEL: Already using provider", module_id]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        if (
            self._id
            and self._id != SpeechServer.DEFAULT_SERVER_ID
            and self._voices_id is not None
            and self._provider is not None
        ):
            try:
                self._provider.props.voices.disconnect(self._voices_id)
                self._voices_id = None
                tokens = ["SPIEL: Disconnected voices signal for old provider", self._id]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            except Exception as error:
                tokens = ["SPIEL: Error disconnecting voices signal:", error]
                debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)

        old_id = self._id
        self._id = module_id
        self._provider = SpeechServer._active_providers.get(self._id)
        if self._provider is None:
            self._provider = next(iter(SpeechServer._active_providers.values()))

        if old_id in SpeechServer._active_servers:
            del SpeechServer._active_servers[old_id]
        SpeechServer._active_servers[self._id] = self

        if self._id != SpeechServer.DEFAULT_SERVER_ID:
            self._voices_id = self._provider.props.voices.connect(
                "items-changed",
                self.update_voices,
            )
            tokens = [
                "SPIEL: Connected voices signal with ID",
                self._voices_id,
                "for new provider",
                self._id,
            ]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

        self.update_voices(self._provider.props.voices)
        self._default_voice_name = guilabels.SPEECH_DEFAULT_VOICE % SpeechServer._SERVER_NAMES.get(
            self._id,
            self._id,
        )

        tokens = ["SPIEL: Switched from", old_id, "to", self._id]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def get_voice_family(self) -> VoiceFamily:
        """Returns the current voice family as a VoiceFamily dictionary."""

        voice_name = ""
        language = ""
        try:
            if self._current_voice:
                voice_name = self._current_voice.props.name
                languages = self._current_voice.props.languages
                language = languages[0] if languages else ""
            else:
                voice_name = self._default_voice_name or "spiel-default"
        except (AttributeError, IndexError):
            voice_name = self._default_voice_name or "spiel-default"

        lang_parts = language.partition("-")
        lang = lang_parts[0]
        dialect = lang_parts[2]
        return speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: voice_name,
                speechserver.VoiceFamily.LANG: lang,
                speechserver.VoiceFamily.DIALECT: dialect,
                speechserver.VoiceFamily.VARIANT: None,
            },
        )

    def _match_voice(self, voice: Spiel.Voice, voice_name: str, language: str | None) -> str | None:
        """Check if voice matches the requested name/language. Returns match type or None."""

        try:
            if voice.props.name != voice_name:
                return None
            if not language or (language in voice.props.languages):
                return "exact"
            return "partial"
        except AttributeError as error:
            tokens = ["SPIEL: Error accessing voice properties:", error]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return None

    def set_voice_family(self, family: VoiceFamily) -> None:
        """Sets the voice family to family VoiceFamily dictionary."""

        if not family:
            return

        voice_name = family.get(speechserver.VoiceFamily.NAME, "")
        language = family.get(speechserver.VoiceFamily.LANG, "")
        dialect = family.get(speechserver.VoiceFamily.DIALECT, "")
        if dialect:
            language = f"{language}-{dialect}" if language else dialect

        if not voice_name or self._provider is None:
            return

        try:
            voices = self._provider.props.voices
        except AttributeError as error:
            tokens = ["SPIEL: Error getting voices from provider:", error]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            return

        partial_matches = []
        for voice in voices:
            match = self._match_voice(voice, voice_name, language)
            if match == "exact":
                self._current_voice = voice
                return
            if match == "partial":
                partial_matches.append(voice)

        if partial_matches:
            tokens = [
                "SPIEL:",
                len(partial_matches),
                "partial matches found for voice '",
                voice_name,
                "'. Using the first (",
                partial_matches[0],
                ")",
            ]
            debug.print_tokens(debug.LEVEL_WARNING, tokens, timestamp=True)
            self._current_voice = partial_matches[0]
