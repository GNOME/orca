# Orca
#
# Copyright 2016 Orca Team.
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

"""Utilities for playing sounds."""

from __future__ import annotations

import os
from dataclasses import dataclass

import gi
from gi.repository import GLib

try:
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst
except (ImportError, ValueError, gi.repository.GLib.GError):
    _GSTREAMER_AVAILABLE = False
else:
    _GSTREAMER_AVAILABLE = True

from . import debug


class Icon:
    """Sound file representing a particular aspect of an object."""

    def __init__(self, location: str, filename: str, volume: float = 1.0) -> None:
        self._path = os.path.join(location, filename)
        self._volume = volume
        tokens = ["SOUND: Looking for '", filename, "' in", location]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def __str__(self) -> str:
        return f"Icon(path: {self._path}, volume: {self._volume}, is_valid: {self.is_valid()})"

    def is_valid(self) -> bool:
        """Returns True if the path associated with this icon is valid."""
        return os.path.isfile(self._path)

    def get_path(self) -> str:
        """Returns the path to the sound file."""

        return self._path

    def get_volume(self) -> float:
        """Returns the playback volume."""

        return self._volume


@dataclass(eq=False, repr=False)
class Tone:
    """Tone representing a particular aspect of an object."""

    SINE_WAVE = 0
    SQUARE_WAVE = 1
    SAW_WAVE = 2
    TRIANGLE_WAVE = 3
    SILENCE = 4
    WHITE_UNIFORM_NOISE = 5
    PINK_NOISE = 6
    SINE_WAVE_USING_TABLE = 7
    PERIODIC_TICKS = 8
    WHITE_GAUSSIAN_NOISE = 9
    RED_NOISE = 10
    INVERTED_PINK_NOISE = 11
    INVERTED_RED_NOISE = 12

    duration: float
    frequency: int
    volume: float = 1.0
    wave: int = SINE_WAVE

    def __post_init__(self) -> None:
        self.frequency = min(max(0, self.frequency), 20000)

    def __str__(self) -> str:
        return (
            f"Tone(duration: {self.duration}, "
            f"frequency: {self.frequency}, "
            f"volume: {self.volume}, "
            f"wave: {self.wave})"
        )


class Player:
    """Plays Icons and Tones."""

    def __init__(self) -> None:
        self._initialized: bool = False
        self._source: Gst.Element | None = None
        self._sink: Gst.Element | None = None
        self._player: Gst.Element | None = None
        self._pipeline: Gst.Pipeline | None = None
        self._tone_timeout_id = 0

        if not _GSTREAMER_AVAILABLE:
            msg = "SOUND: Gstreamer is not available"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)

    def _on_player_message(self, _bus: Gst.Bus, message: Gst.Message) -> None:
        assert self._player is not None
        if message.type == Gst.MessageType.EOS:
            self._player.set_state(Gst.State.NULL)
        elif message.type == Gst.MessageType.ERROR:
            self._player.set_state(Gst.State.NULL)
            error, _info = message.parse_error()
            tokens = ["SOUND ERROR:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _on_pipeline_message(self, _bus: Gst.Bus, message: Gst.Message) -> None:
        assert self._pipeline is not None
        if message.type in (Gst.MessageType.EOS, Gst.MessageType.ERROR):
            self._cancel_tone_timeout()
            self._pipeline.set_state(Gst.State.NULL)
        if message.type == Gst.MessageType.ERROR:
            error, _info = message.parse_error()
            tokens = ["SOUND:", error]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def _cancel_tone_timeout(self) -> None:
        if self._tone_timeout_id:
            GLib.source_remove(self._tone_timeout_id)
            self._tone_timeout_id = 0

    def _on_timeout(self, element: Gst.Element) -> bool:
        self._tone_timeout_id = 0
        element.set_state(Gst.State.NULL)
        return False

    def _play_icon(self, icon: Icon, *, interrupt: bool = True) -> None:
        """Plays a sound icon, interrupting the current play first unless specified."""

        if self._player is None:
            return
        if interrupt:
            self._player.set_state(Gst.State.NULL)

        self._player.set_property("uri", f"file://{icon.get_path()}")
        self._player.set_property("volume", icon.get_volume())
        self._player.set_state(Gst.State.PLAYING)

    def _play_tone(self, tone: Tone, *, interrupt: bool = True) -> None:
        """Plays a tone, interrupting the current play first unless specified."""

        if self._pipeline is None:
            return
        assert self._source is not None
        # Both interrupt modes reuse the same source and replace the previous tone.
        self._cancel_tone_timeout()
        if interrupt:
            self._pipeline.set_state(Gst.State.NULL)

        self._source.set_property("volume", tone.volume)
        self._source.set_property("freq", tone.frequency)
        self._source.set_property("wave", tone.wave)
        self._pipeline.set_state(Gst.State.PLAYING)
        duration = int(1000 * tone.duration)
        self._tone_timeout_id = GLib.timeout_add(duration, self._on_timeout, self._pipeline)

    def init(self) -> None:
        """Initializes the available playback elements once."""

        if self._initialized or not _GSTREAMER_AVAILABLE:
            return

        Gst.init(None)
        self._initialized = True

        self._player = Gst.ElementFactory.make("playbin", "player")
        if self._player is None:
            msg = "SOUND: Gstreamer is available, but player is None"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        else:
            bus = self._player.get_bus()
            bus.add_signal_watch()
            bus.connect("message", self._on_player_message)

        self._source = Gst.ElementFactory.make("audiotestsrc", "src")
        self._sink = Gst.ElementFactory.make("autoaudiosink", "output")
        if self._source is None or self._sink is None:
            return

        self._pipeline = Gst.Pipeline(name="orca-pipeline")
        bus = self._pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self._on_pipeline_message)

        self._pipeline.add(self._source)
        self._pipeline.add(self._sink)
        self._source.link(self._sink)

    def play(self, item: Icon | Tone, *, interrupt: bool = True) -> None:
        """Plays a sound, interrupting the current play first unless specified."""

        self.init()
        if isinstance(item, Icon):
            self._play_icon(item, interrupt=interrupt)
        elif isinstance(item, Tone):
            self._play_tone(item, interrupt=interrupt)
        else:
            tokens = ["SOUND:", item, "is not an Icon or Tone"]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)

    def shutdown(self) -> None:
        """Stops playback and keeps the elements available for preference reloads."""

        self._cancel_tone_timeout()
        if self._player:
            self._player.set_state(Gst.State.NULL)

        if self._pipeline:
            self._pipeline.set_state(Gst.State.NULL)


_player: Player = Player()


def get_player() -> Player:
    """Returns the Player singleton."""

    return _player
