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

# pylint: disable=unused-argument
"""A no-audio speech server used by integration tests."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from gi.repository import GLib

from orca import dbus_service, speechserver

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from orca.acss import ACSS
    from orca.input_event import InputEvent
    from orca.script import Script


class SpeechServer(speechserver.SpeechServer):
    """A speech server that produces no audio, for integration tests."""

    _VOICE_FAMILIES = (
        speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: "Test voice",
                speechserver.VoiceFamily.LANG: "",
                speechserver.VoiceFamily.DIALECT: "",
            }
        ),
        speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: "Test American voice",
                speechserver.VoiceFamily.LANG: "en",
                speechserver.VoiceFamily.DIALECT: "US",
            }
        ),
        speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: "Test British voice",
                speechserver.VoiceFamily.LANG: "en",
                speechserver.VoiceFamily.DIALECT: "GB",
            }
        ),
        speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: "Test Italian voice",
                speechserver.VoiceFamily.LANG: "it",
                speechserver.VoiceFamily.DIALECT: "IT",
            }
        ),
        speechserver.VoiceFamily(
            {
                speechserver.VoiceFamily.NAME: "Test second Italian voice",
                speechserver.VoiceFamily.LANG: "it",
                speechserver.VoiceFamily.DIALECT: "IT",
            }
        ),
    )

    @staticmethod
    def get_factory_name() -> str:
        """Returns a name describing this factory."""

        return "Test (no audio)"

    def __init__(self, server_id: str = speechserver.SpeechServer.DEFAULT_SERVER_ID) -> None:
        super().__init__(server_id)
        speechserver.SpeechServer._active_servers[server_id] = self
        self._voice_family = self._VOICE_FAMILIES[0]
        self._say_all_source = 0
        self._hold_utterance: str | None = None
        self._report_interruption: Callable[[], None] | None = None
        self._resuming_held_speech = False
        if dbus_service.get_testing_secret():
            dbus_service.get_remote_controller().register_decorated_module("TestSpeechServer", self)

    @dbus_service.testing_command
    def hold_say_all_at_for_testing(
        self,
        token: str = "",
        text: str = "",
        script: Script | None = None,
        event: InputEvent | None = None,
    ) -> bool:
        """Holds the next matching utterance until speech is interrupted."""

        self._hold_utterance = text
        return True

    def get_voice_family(self) -> speechserver.VoiceFamily:
        """Returns the current test voice."""

        return self._voice_family

    def set_voice_family(self, family: speechserver.VoiceFamily) -> None:
        """Sets the current test voice."""

        self._voice_family = family

    def get_voice_families(self) -> list[speechserver.VoiceFamily]:
        """Returns the available test voices."""

        return list(self._VOICE_FAMILIES)

    def get_voice_families_for_language(
        self,
        language: str,
        dialect: str = "",
        variant: str | None = None,
        *,
        maximum: int | None = None,
    ) -> list[tuple[str, str, str | None]]:
        """Returns the test voices for language."""

        voices: list[tuple[str, str, str | None]] = [
            (
                family[speechserver.VoiceFamily.NAME] or "",
                f"{language_code}-{family[speechserver.VoiceFamily.DIALECT]}",
                "",
            )
            for family in self._VOICE_FAMILIES
            if (language_code := family.get(speechserver.VoiceFamily.LANG))
        ]
        target_language, target_dialect = self._normalized_language_and_dialect(language, dialect)
        candidates, fallbacks = self._filter_voices_for_language(
            voices, target_language, target_dialect, variant=variant, maximum=maximum
        )
        return candidates or fallbacks

    def say_all(
        self,
        utterance_iterator: Iterator[tuple[speechserver.SayAllContext, ACSS]],
        progress_callback: Callable[[speechserver.SayAllContext, int], None],
    ) -> None:
        """Reports speech progress, then yields to pending events before reporting completion."""

        self.stop()
        pending_context: speechserver.SayAllContext | None = None

        def advance() -> bool:
            nonlocal pending_context
            if pending_context is not None:
                pending_context.current_offset = pending_context.end_offset
                pending_context.current_end_offset = None
                progress_callback(pending_context.copy(), speechserver.SayAllContext.COMPLETED)
                pending_context = None
                return GLib.SOURCE_CONTINUE
            try:
                pending_context, _voice = next(utterance_iterator)
            except StopIteration:
                self._say_all_source = 0
                return GLib.SOURCE_REMOVE
            progress_callback(pending_context.copy(), speechserver.SayAllContext.PROGRESS)
            if (
                self._hold_utterance is not None
                and pending_context.utterance.strip() == self._hold_utterance
            ):
                self._hold_utterance = None
                self._say_all_source = 0
                self._report_interruption = partial(
                    progress_callback,
                    pending_context.copy(),
                    speechserver.SayAllContext.INTERRUPTED,
                )
                return GLib.SOURCE_REMOVE
            return GLib.SOURCE_CONTINUE

        if self._resuming_held_speech:
            # Give the app time to report caret moves while the resumed speech is playing.
            self._resuming_held_speech = False
            self._say_all_source = GLib.timeout_add(100, advance, priority=GLib.PRIORITY_LOW)
        else:
            self._say_all_source = GLib.idle_add(advance, priority=GLib.PRIORITY_LOW)

    def stop(self) -> None:
        """Cancels pending test speech when presentation is interrupted."""

        if self._say_all_source:
            GLib.source_remove(self._say_all_source)
            self._say_all_source = 0
        if self._report_interruption is not None:
            self._resuming_held_speech = True
            GLib.idle_add(self._report_interruption)
            self._report_interruption = None

    def shutdown(self) -> None:
        """Cancels speech when the test switches profiles or closes Orca."""

        self._report_interruption = None
        self._voice_family = self._VOICE_FAMILIES[0]
        self.stop()
