"""Orca Screen Reader"""

from __future__ import annotations

import os

_ORCA_DIR = os.path.dirname(os.path.realpath(__file__))
_ORCA_DIR_PREFIX = _ORCA_DIR + os.sep


def is_orca(filename: str, module_prefix: str = "") -> bool:
    """Return True if filename is Orca code, optionally matching module_prefix."""

    if not filename:
        return False

    filepath = os.path.realpath(filename)
    if filepath != _ORCA_DIR and not filepath.startswith(_ORCA_DIR_PREFIX):
        return False

    if not module_prefix:
        return True

    module_name = os.path.splitext(os.path.basename(filepath))[0]
    return module_name.startswith(module_prefix)
