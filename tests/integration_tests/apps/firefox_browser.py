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

"""Firefox launched with a fresh integration-test profile."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

BINARY_NAMES = ("firefox",)
ENVIRONMENT = {"GNOME_ACCESSIBILITY": "1"}


def resolve_binary() -> str | None:
    """Returns the Firefox executable found on PATH."""

    return shutil.which(BINARY_NAMES[0])


def prepare_launch(profile_dir: Path, *, caret_browsing: bool = False) -> tuple[str, ...]:
    """Prepares browser-specific settings and returns additional launch flags."""

    prefs = {
        "app.update.disabledForTesting": True,
        "browser.newtabpage.enabled": False,
        "browser.pagethumbnails.capturing_disabled": True,
        "browser.shell.checkDefaultBrowser": False,
        "browser.startup.homepage_override.mstone": "ignore",
        "browser.aboutwelcome.enabled": False,
        "browser.preonboarding.enabled": False,
        "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
        "accessibility.browsewithcaret": caret_browsing,
        "accessibility.warn_on_browsewithcaret": False,
        "layout.css.devPixelsPerPx": "1.0",
        "ui.textScaleFactor": 100,
        "font.name.serif.x-western": "DejaVu Serif",
        # Xvfb has no window manager to acknowledge native fullscreen requests.
        "full-screen-api.ignore-widgets": True,
    }
    (profile_dir / "user.js").write_text(
        "".join(
            f"user_pref({json.dumps(key)}, {json.dumps(value)});\n" for key, value in prefs.items()
        ),
        encoding="utf-8",
    )
    return ()


def build_argv(
    url: str,
    profile_dir: Path,
    binary: str,
    *,
    extra_flags: tuple[str, ...] = (),
    kiosk: bool = True,
) -> list[str]:
    """Returns argv for an isolated Firefox on the wrapper's fixed-size Xvfb screen."""

    return [
        binary,
        "--no-remote",
        "--profile",
        str(profile_dir),
        *(["--kiosk"] if kiosk else []),
        *extra_flags,
        url,
    ]


def is_ready_title(title: str) -> bool:
    """Accepts the page title with or without Firefox's window-branding suffix."""

    return title.rsplit(" — ", 1)[0].endswith(" ready")


def prepare_window(pid: int) -> None:
    """Sizes and focuses the test window on Xvfb, which has no window manager."""

    # pylint: disable-next=import-outside-toplevel
    from Xlib import X, display  # type: ignore[import-untyped]

    connection = display.Display()
    try:
        pid_atom = connection.intern_atom("_NET_WM_PID")
        screen = connection.screen()
        for window in screen.root.query_tree().children:
            owner = window.get_full_property(pid_atom, X.AnyPropertyType)
            if owner is None or owner.value[0] != pid:
                continue
            attributes = window.get_attributes()
            if attributes.map_state != X.IsViewable or attributes.win_class != X.InputOutput:
                continue
            # On the wrapper's 1024x768 Xvfb screen, Chromium's --app window has
            # a 1023x767 content area. Match that existing expectation baseline.
            window.configure(
                x=0, y=0, width=screen.width_in_pixels - 1, height=screen.height_in_pixels - 1
            )
            window.set_input_focus(X.RevertToParent, X.CurrentTime)
            connection.sync()
            return
        raise RuntimeError(f"No mapped browser window found for pid {pid}")
    finally:
        connection.close()
