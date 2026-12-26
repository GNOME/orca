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

"""Tests an extension that changes the spoken roles of headings and visited links."""

from __future__ import annotations

import pytest

from tests.integration_tests import helpers, orca_fixtures
from tests.integration_tests.harness import keyboard

_EXTENSION = """
from orca.extension import Extension, SpokenHeading


class Sample(Extension):
    GROUP_LABEL = "Sample"

    def on_spoken_role(self, role):
        if isinstance(role, SpokenHeading):
            if role.role_id == "role-heading-level" and role.text == "heading 1":
                return f"chapter {role.level}"
        elif role.role_id == "role-visited-link":
            return ""
        return None
"""


@pytest.mark.native_app
def test_spoken_roles(tmp_path_factory: pytest.TempPathFactory) -> None:
    """Down silences the visited link role and Up replaces the complete heading role."""

    with orca_fixtures.browser_with_extension(
        tmp_path_factory, "web_visited_link.html", _EXTENSION
    ) as session:
        helpers.move_to_top(session)
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Read the ", "guide", " first."]
        assert brailled[-1].full == "Read the guide first."

        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["Start heading", "chapter 1"]
        assert brailled[-1].full == "Start heading h1"
