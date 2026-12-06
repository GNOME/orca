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

"""A no-audio speech server used by integration tests."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from gi.repository import GLib

from orca import dbus_service, speechserver

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from orca.acss import ACSS


class SpeechServer(speechserver.SpeechServer):
    """A speech server that produces no audio, for integration tests."""

    @staticmethod
    def get_factory_name() -> str:
        """Returns a name describing this factory."""

        return "Test (no audio)"

    def __init__(self, server_id: str = speechserver.SpeechServer.DEFAULT_SERVER_ID) -> None:
        super().__init__(server_id)
        speechserver.SpeechServer._active_servers[server_id] = self
        self._say_all_source = 0
        self._hold_utterance: str | None = None
        self._report_interruption: Callable[[], None] | None = None
        if dbus_service.get_testing_secret():
            dbus_service.get_remote_controller().register_decorated_module("TestSpeechServer", self)

    @dbus_service.testing_command
    def hold_say_all_at_for_testing(
        self, token: str = "", text: str = "", script=None, event=None
    ) -> bool:
        """Holds the next matching utterance until speech is interrupted."""

        self._hold_utterance = text
        return True

    def get_voice_family(self) -> speechserver.VoiceFamily:
        """Returns the test voice."""

        return speechserver.VoiceFamily({speechserver.VoiceFamily.NAME: "Test voice"})

    def get_voice_families(self) -> list[speechserver.VoiceFamily]:
        """Returns the available test voices."""

        return [self.get_voice_family()]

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

        self._say_all_source = GLib.idle_add(advance, priority=GLib.PRIORITY_LOW)

    def stop(self) -> None:
        """Cancels pending test speech when presentation is interrupted."""

        if self._say_all_source:
            GLib.source_remove(self._say_all_source)
            self._say_all_source = 0
        if self._report_interruption is not None:
            GLib.idle_add(self._report_interruption)
            self._report_interruption = None

    def shutdown(self) -> None:
        """Cancels speech when the test switches profiles or closes Orca."""

        self._report_interruption = None
        self.stop()
