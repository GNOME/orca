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

"""Runs the dconf service for tests whose settings must be stored in dconf."""

from __future__ import annotations

import configparser
import shutil
import subprocess
from pathlib import Path

from gi.repository import GLib

_SERVICE_NAME = "ca.desrt.dconf"


class SandboxedDconf:
    """The dconf service and tool, both using the settings stored in the sandbox."""

    def __init__(self, env: dict[str, str]) -> None:
        self._env = env
        self._process: subprocess.Popen[bytes] | None = None

    @staticmethod
    def get_service_name() -> str:
        """Returns the name the dconf service owns on the session bus."""

        return _SERVICE_NAME

    @staticmethod
    def get_service_binary() -> str | None:
        """Returns the dconf service binary named by its D-Bus service file."""

        for data_dir in GLib.get_system_data_dirs():
            service_file = Path(data_dir) / "dbus-1" / "services" / f"{_SERVICE_NAME}.service"
            if not service_file.is_file():
                continue
            parser = configparser.ConfigParser(interpolation=None)
            parser.read(service_file, encoding="utf-8")
            binary = parser.get("D-BUS Service", "Exec", fallback="")
            if binary and Path(binary).is_file():
                return binary
        return None

    @staticmethod
    def is_available() -> bool:
        """Returns True if the dconf service and tool are installed."""

        return SandboxedDconf.get_service_binary() is not None and shutil.which("dconf") is not None

    def start(self) -> subprocess.Popen[bytes]:
        """Starts the dconf service and returns its process."""

        binary = self.get_service_binary()
        assert binary is not None
        # Not a `with`: the service must outlive start() and is terminated in stop().
        # pylint: disable-next=consider-using-with
        self._process = subprocess.Popen([binary], env=self._env)
        return self._process

    def stop(self) -> None:
        """Stops the dconf service."""

        if self._process is None:
            return
        self._process.terminate()
        try:
            self._process.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._process = None

    def load(self, path: str, contents: str) -> None:
        """Adds the settings in contents, written in the format of dconf dump, under path."""

        subprocess.run(
            ["dconf", "load", path], input=contents, text=True, env=self._env, check=True
        )
