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

"""Selects and launches the PDF viewer."""

from __future__ import annotations

import os
import sys

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio

VIEWERS = ("atril", "papers")
_selected_viewer: str | None = None  # pylint: disable=invalid-name


def configure(viewer: str | None) -> None:
    """Selects the PDF viewer."""

    global _selected_viewer  # noqa: PLW0603  # pylint: disable=global-statement
    _selected_viewer = viewer


def selected_viewer() -> str:
    """Returns the selected viewer."""

    if _selected_viewer is None:
        raise RuntimeError("PDF tests require the atril or papers Meson suite")
    return _selected_viewer


def is_papers() -> bool:
    """Returns whether the Papers suite was selected."""

    return _selected_viewer == "papers"


def is_atril() -> bool:
    """Returns whether the Atril suite was selected."""

    return _selected_viewer == "atril"


def main() -> None:
    """Starts the viewer with the test PDF."""

    os.environ["GSETTINGS_BACKEND"] = "keyfile"
    binary, document = sys.argv[1:]
    if os.path.basename(binary) == "atril":
        settings = Gio.Settings.new("org.mate.Atril")
        settings.set_boolean("show-caret-navigation-message", False)
    else:
        settings = Gio.Settings.new("org.gnome.Papers")
    defaults = settings.get_child("default")
    defaults.set_boolean("show-sidebar", False)
    defaults.set_string("sizing-mode", "fit-page")
    Gio.Settings.sync()  # pylint: disable=no-value-for-parameter
    os.execv(binary, [binary, document])  # noqa: S606 - replaces the owned launcher process


if __name__ == "__main__":
    main()
