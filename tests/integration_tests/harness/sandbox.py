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

"""Shared helpers for building the isolated environment Orca-launching fixtures use."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def build_sandbox_env(sandbox: Path, *, use_dconf: bool = False) -> dict[str, str]:
    """Builds an isolated environment for Orca; points Orca's XDG dirs into the sandbox."""

    env = os.environ.copy()
    # XDG_RUNTIME_DIR is owned by the wrapper (it hosts the AT-SPI sockets);
    # only the Orca-specific XDG dirs are sandboxed here.
    for subdir, key in (
        ("data", "XDG_DATA_HOME"),
        ("config", "XDG_CONFIG_HOME"),
        ("cache", "XDG_CACHE_HOME"),
        ("state", "XDG_STATE_HOME"),
    ):
        path = sandbox / subdir
        path.mkdir(exist_ok=True)
        env[key] = str(path)

    env["HOME"] = str(sandbox)
    # The dconf database is in XDG_CONFIG_HOME, so with dconf the settings stay in the sandbox.
    env["GSETTINGS_BACKEND"] = "dconf" if use_dconf else "memory"
    env["LANG"] = "en_US.UTF-8"
    env["LC_ALL"] = "en_US.UTF-8"
    env["GDK_BACKEND"] = "x11"
    # Point BrlAPI at a dead address so Orca never attaches to a brltty running on
    # the host. A real display pads every braille line to its cell count, which
    # makes the exact-braille assertions depend on the developer's hardware.
    env["BRLAPI_HOST"] = "127.0.0.1:9999"
    return env


def prepare_window(pid: int) -> None:
    """Sizes and focuses the application's window."""

    # pylint: disable-next=import-outside-toplevel
    from Xlib import X, display  # type: ignore[import-untyped]

    connection = display.Display()
    try:
        pid_atom = connection.intern_atom("_NET_WM_PID")
        for window in connection.screen().root.query_tree().children:
            owner = window.get_full_property(pid_atom, X.AnyPropertyType)
            if owner is None or owner.value[0] != pid:
                continue
            attributes = window.get_attributes()
            if attributes.map_state != X.IsViewable or attributes.win_class != X.InputOutput:
                continue
            window.configure(x=0, y=0, width=1023, height=767)
            window.set_input_focus(X.RevertToParent, X.CurrentTime)
            connection.sync()
            return
        raise RuntimeError(f"No mapped window found for pid {pid}")
    finally:
        connection.close()
