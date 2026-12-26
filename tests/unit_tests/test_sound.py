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

"""Unit tests for sound playback."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from orca import sound

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from .orca_test_context import OrcaTestContext


@pytest.fixture
def gst(test_context: OrcaTestContext) -> MagicMock:
    """Provides playback elements without opening an audio device."""

    test_context.patch_object(sound, "_GSTREAMER_AVAILABLE", new=True)
    return test_context.patch_object(sound, "Gst", create=True)


@pytest.mark.unit
def test_enable_sound_after_startup(test_context: OrcaTestContext, gst: MagicMock) -> None:
    """After starting with sound disabled, enabling sound lets Orca play a tone."""

    test_context.patch_object(sound, "GLib")
    player = sound.Player()
    player.shutdown()
    player.init()
    player.play(sound.Tone(0.1, 440))
    gst.Pipeline.return_value.set_state.assert_called_with(gst.State.PLAYING)


@pytest.mark.unit
def test_reload_during_tone(test_context: OrcaTestContext, gst: MagicMock) -> None:
    """Applying preferences stops the current beep and lets Orca play the next one."""

    glib = test_context.patch_object(sound, "GLib")
    glib.timeout_add.return_value = 1
    player = sound.Player()
    player.play(sound.Tone(1.0, 440))
    player.shutdown()
    glib.source_remove.assert_called_once_with(1)
    gst.Pipeline.return_value.set_state.assert_called_with(gst.State.NULL)
    player.play(sound.Tone(0.1, 880))
    gst.Pipeline.assert_called_once()
    gst.Pipeline.return_value.set_state.assert_called_with(gst.State.PLAYING)


@pytest.mark.unit
@pytest.mark.parametrize("interrupt", [True, False])
def test_replace_tone(test_context: OrcaTestContext, gst: MagicMock, interrupt: bool) -> None:
    """A second beep lasts its full duration even when the first beep was shorter."""

    glib = test_context.patch_object(sound, "GLib")
    glib.timeout_add.side_effect = [1, 2]
    player = sound.Player()
    player.play(sound.Tone(0.075, 440))
    player.play(sound.Tone(1.0, 880), interrupt=interrupt)
    glib.source_remove.assert_called_once_with(1)
    duration, stop, pipeline = glib.timeout_add.call_args.args
    assert duration == 1000
    assert not stop(pipeline)
    gst.Pipeline.return_value.set_state.assert_called_with(gst.State.NULL)
    player.shutdown()
    glib.source_remove.assert_called_once_with(1)
