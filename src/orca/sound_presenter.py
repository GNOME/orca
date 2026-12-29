# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2011-2025 Igalia, S.L.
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

# pylint: disable=too-many-public-methods

"""Provides sound presentation support."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from . import dbus_service, debug, gsettings_registry, sound
from .sound_presenter_preferences_grid import SoundPreferencesGrid
from .sound_presenter_settings import ProgressBarVerbosity, SoundSettings

if TYPE_CHECKING:
    from collections.abc import Callable

    import gi

    from .dbus_service import UInt32
    from .gsettings_registry import SettingType
    from .sound import Icon, Tone

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi


@gsettings_registry.get_registry().gsettings_schema("org.gnome.Orca.Sound", name="sound")
class SoundPresenter:
    """Provides sound presentation support."""

    _SCHEMA = "sound"

    def _get_setting(self, key: str, gtype: str, default: SettingType) -> SettingType:
        """Returns the dconf value for key, or default if not in dconf."""

        return gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            key,
            gtype,
            default=default,
        )

    def __init__(self) -> None:
        msg = "SOUND PRESENTER: Registering D-Bus commands."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        controller = dbus_service.get_remote_controller()
        controller.register_decorated_module("SoundPresenter", self)
        self._progress_bar_cache: dict[int, tuple[float, int | None]] = {}

    def create_preferences_grid(
        self,
        title_change_callback: Callable[[str], None] | None = None,
    ) -> SoundPreferencesGrid:
        """Returns the GtkGrid containing the preferences UI."""

        return SoundPreferencesGrid(self, title_change_callback)

    @gsettings_registry.get_registry().gsetting(
        key=SoundSettings.KEY_ENABLED,
        schema="sound",
        gtype="b",
        default=True,
        summary="Enable sound output",
    )
    @dbus_service.getter
    def get_sound_is_enabled(self) -> bool:
        """Returns whether sound is enabled."""

        return self._get_setting(SoundSettings.KEY_ENABLED, "b", default=True)

    @dbus_service.setter
    def set_sound_is_enabled(self, value: bool) -> bool:
        """Sets whether sound is enabled."""

        tokens = ["SOUND PRESENTER: Setting enable sound to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            SoundSettings.KEY_ENABLED,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=SoundSettings.KEY_VOLUME,
        schema="sound",
        gtype="d",
        default=0.5,
        summary="Sound volume (0.0-1.0)",
    )
    @dbus_service.getter
    def get_sound_volume(self) -> float:
        """Returns the sound volume (0.0 to 1.0)."""

        return self._get_setting(SoundSettings.KEY_VOLUME, "d", 0.5)

    @dbus_service.setter
    def set_sound_volume(self, value: float) -> bool:
        """Sets the sound volume (0.0 to 1.0)."""

        tokens = ["SOUND PRESENTER: Setting sound volume to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            SoundSettings.KEY_VOLUME,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=SoundSettings.KEY_BEEP_PROGRESS_BAR_UPDATES,
        schema="sound",
        gtype="b",
        default=False,
        summary="Beep progress bar updates",
    )
    @dbus_service.getter
    def get_beep_progress_bar_updates(self) -> bool:
        """Returns whether beep progress bar updates are enabled."""

        return self._get_setting(SoundSettings.KEY_BEEP_PROGRESS_BAR_UPDATES, "b", default=False)

    @dbus_service.setter
    def set_beep_progress_bar_updates(self, value: bool) -> bool:
        """Sets whether beep progress bar updates are enabled."""

        tokens = ["SOUND PRESENTER: Setting beep progress bar updates to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            SoundSettings.KEY_BEEP_PROGRESS_BAR_UPDATES,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=SoundSettings.KEY_PROGRESS_BAR_BEEP_INTERVAL,
        schema="sound",
        gtype="i",
        default=0,
        summary="Progress bar beep interval in seconds",
    )
    @dbus_service.getter
    def get_progress_bar_beep_interval(self) -> UInt32:
        """Returns the beep progress bar update interval in seconds."""

        return self._get_setting(SoundSettings.KEY_PROGRESS_BAR_BEEP_INTERVAL, "i", 0)

    @dbus_service.setter
    def set_progress_bar_beep_interval(self, value: UInt32) -> bool:
        """Sets the beep progress bar update interval in seconds."""

        tokens = ["SOUND PRESENTER: Setting progress bar beep interval to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            SoundSettings.KEY_PROGRESS_BAR_BEEP_INTERVAL,
            value,
        )
        return True

    @gsettings_registry.get_registry().gsetting(
        key=SoundSettings.KEY_PROGRESS_BAR_BEEP_VERBOSITY,
        schema="sound",
        genum="org.gnome.Orca.ProgressBarVerbosity",
        default="application",
        summary="Progress bar beep verbosity (all, application, window)",
    )
    @dbus_service.getter
    def get_progress_bar_beep_verbosity(self) -> UInt32:
        """Returns the beep progress bar verbosity level."""

        nick = gsettings_registry.get_registry().layered_lookup(
            self._SCHEMA,
            SoundSettings.KEY_PROGRESS_BAR_BEEP_VERBOSITY,
            "",
            genum="org.gnome.Orca.ProgressBarVerbosity",
            default="application",
        )
        return ProgressBarVerbosity[nick.upper()].value

    @dbus_service.setter
    def set_progress_bar_beep_verbosity(self, value: UInt32) -> bool:
        """Sets the beep progress bar verbosity level."""

        tokens = ["SOUND PRESENTER: Setting progress bar beep verbosity to", value, "."]
        debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
        level = ProgressBarVerbosity(value)
        gsettings_registry.get_registry().set_runtime_value(
            self._SCHEMA,
            SoundSettings.KEY_PROGRESS_BAR_BEEP_VERBOSITY,
            level.name.lower(),
        )
        return True

    def should_present_progress_bar_update(
        self,
        obj: Atspi.Accessible,
        percent: int | None,
        *,
        is_same_app: bool,
        is_same_window: bool,
    ) -> bool:
        """Returns True if the progress bar update should be beeped."""

        if not self.get_beep_progress_bar_updates():
            return False

        last_time, last_value = self._progress_bar_cache.get(hash(obj), (None, None))
        if percent == last_value:
            return False

        now = time.monotonic()
        if percent != 100 and last_time is not None:
            interval = int(now - last_time)
            if interval < self.get_progress_bar_beep_interval():
                return False

        verbosity = self.get_progress_bar_beep_verbosity()
        if verbosity == ProgressBarVerbosity.ALL.value:
            present = True
        elif verbosity == ProgressBarVerbosity.APPLICATION.value:
            present = is_same_app
        elif verbosity == ProgressBarVerbosity.WINDOW.value:
            present = is_same_window
        else:
            present = True

        if present:
            self._progress_bar_cache[hash(obj)] = (now, percent)

        return present

    def beep_progress_bar_update(self, percent: int) -> None:
        """Plays a rising pitch with a longer tone near completion."""

        if not self.get_sound_is_enabled():
            return

        duration = 1.0 if percent >= 99 else 0.075
        # Keep low percentages audible and reduce volume as pitch increases.
        frequency = int(98 + percent * 5.4) if percent < 7 else percent * 22
        volume = self.get_sound_volume() * (1 - percent / 120)
        self.play(sound.Tone(duration, frequency, volume))

    @staticmethod
    def play(item: Icon | Tone, *, interrupt: bool = True) -> None:
        """Plays a sound file or tone."""

        sound.get_player().play(item, interrupt=interrupt)

    def init_sound(self) -> None:
        """Initializes sound if enabled."""

        if not self.get_sound_is_enabled():
            return

        sound.get_player().init()

    def shutdown_sound(self) -> None:
        """Shuts down sound."""

        sound.get_player().shutdown()


_presenter: SoundPresenter = SoundPresenter()


def get_presenter() -> SoundPresenter:
    """Returns the Sound Presenter"""

    return _presenter
