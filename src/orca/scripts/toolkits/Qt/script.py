# Orca
#
# Copyright (C) 2013-2019 Igalia, S.L.
#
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

"""Custom script for Qt."""

from __future__ import annotations

from typing import TYPE_CHECKING

from orca import debug, focus_manager
from orca.ax_object import AXObject
from orca.ax_utilities import AXUtilities
from orca.scripts import default

from .script_utilities import Utilities

if TYPE_CHECKING:
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi


class Script(default.Script):
    """Custom script for Qt."""

    def __init__(self, app: Atspi.Accessible) -> None:
        super().__init__(app)
        self._is_qt5 = AXUtilities.get_application_toolkit_version(app).startswith("5.")

    def get_utilities(self) -> Utilities:
        return Utilities(self)

    def _on_focused_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:focused accessibility events."""

        if not event.detail1:
            return True

        if not self._is_qt5:
            return super()._on_focused_changed(event)

        if AXUtilities.is_menu_item(event.source):
            parent = AXObject.get_parent(event.source)
            if parent is not None and AXUtilities.is_menu_item(parent):
                AXObject.clear_cache(
                    parent, reason="Qt5 can reuse a menu item's path for a new popup menu."
                )

        if not self.utilities.top_level_object(event.source):
            return True

        if AXUtilities.is_focused(event.source):
            return super()._on_focused_changed(event)

        msg = "QT: WARNING - source lacks focused state. Setting focus anyway."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        focus_manager.get_manager().set_locus_of_focus(event, event.source)
        return True
