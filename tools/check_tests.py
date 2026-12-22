#!/usr/bin/python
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

"""Checks integration test registration and suggests ways to improve test coverage."""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


def _git(*args: str) -> str:
    """Reads the repository without using the working copy for staged changes."""

    git = shutil.which("git")
    if not git:
        sys.exit("Git is required to check tests")
    return subprocess.check_output([git, *args], text=True)  # noqa: S603


def _check_registration() -> int:
    """Reports integration tests missing from the Meson suite."""

    tests = Path("tests")
    build = tests / "meson.build"
    source = build.read_text(encoding="utf-8")
    groups = re.search(r"(?ms)^orca_integration_tests\s*=\s*\{(.*?)^\}", source)
    if not groups:
        sys.exit(f"{build}: cannot find orca_integration_tests")

    entries = re.sub(r"#.*", "", groups[1])
    registered = set(re.findall(r"'(integration_tests/[^']+\.py)'", entries))
    tracked = _git("ls-files", "-z", "--", "tests/integration_tests")
    missing = {
        path
        for path in map(Path, tracked.split("\0"))
        if path.match("test_*.py") and path.relative_to(tests).as_posix() not in registered
    }
    for path in sorted(missing):
        print(f"{path}: add this test to orca_integration_tests in {build}", file=sys.stderr)
    return int(bool(missing))


def _feature_name(call: ast.Call) -> str:
    """Identifies a command or a user-visible setting by its declaration."""

    if isinstance(call.func, ast.Attribute):
        name = call.func.attr
    elif isinstance(call.func, ast.Name):
        name = call.func.id
    else:
        return ""

    if name not in ("gsetting", "KeyboardCommand", "BrailleCommand", "Command"):
        return ""
    options = {kw.arg: kw.value for kw in call.keywords}
    if name == "gsetting":
        visible = options.get("user_visible")
        if isinstance(visible, ast.Constant) and not visible.value:
            return ""
        if "key" in options:
            return f"setting {ast.unparse(options['key'])}"
    else:
        command = call.args[0] if call.args else options.get("name")
        if isinstance(command, ast.Constant) and isinstance(command.value, str):
            return f"command {command.value}"
    return ""


@dataclass
class _Candidates:
    """Collects feature declarations and early returns for comparison across revisions."""

    features: dict[str, str] = field(default_factory=dict)
    returns: dict[str, list[str]] = field(default_factory=dict)

    def add(self, path: str, source: str) -> None:
        """Finds features and early returns with calls in multiple alternatives."""

        chained = set()
        for node in ast.walk(ast.parse(source)):
            match node:
                case ast.Call():
                    if name := _feature_name(node):
                        self.features[name] = f"{path}:{node.lineno}"
                case ast.If(orelse=[ast.If() as branch]):
                    chained.add(branch)
                case ast.If(
                    test=ast.BoolOp(op=ast.Or(), values=conditions),
                    body=[ast.Return(value=None | ast.Constant() | ast.Name() | ast.List(elts=[]))],
                    orelse=[],
                ) if node not in chained:
                    calls = sum(
                        any(isinstance(child, ast.Call) for child in ast.walk(condition))
                        for condition in conditions
                    )
                    if calls >= 2:
                        self.returns.setdefault(ast.dump(node), []).append(f"{path}:{node.lineno}")


def _tests(source: str) -> set[str]:
    """Returns test definitions, ignoring changes to module-level inventories."""

    tests = set()
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test_"):
            continue
        if ast.get_docstring(node) is not None:
            node.body.pop(0)
        if any(not isinstance(statement, ast.Pass) for statement in node.body):
            tests.add(ast.dump(node))
    return tests


def _suggest_tests(base: str) -> bool:
    """Prints coverage advice and returns True if CI should show a warning."""

    changes = _git(
        "diff",
        "--cached",
        "--no-renames",
        "--name-status",
        "-z",
        base,
        "--",
        "src/orca/*.py",
        "tests/integration_tests/*/test_*.py",
    ).split("\0")[:-1]
    tests_changed = False
    previous = _Candidates()
    current = _Candidates()
    for status, path in zip(changes[::2], changes[1::2], strict=True):
        before = "" if status == "A" else _git("show", f"{base}:{path}")
        after = "" if status == "D" else _git("show", f":{path}")
        if path.startswith("tests/"):
            if not tests_changed and _tests(after) - _tests(before):
                tests_changed = True
            continue
        previous.add(path, before)
        current.add(path, after)

    suggest_split = False
    for key, locations in current.returns.items():
        for location in locations[len(previous.returns.get(key, [])) :]:
            suggest_split = True
            print(
                f"{location}: Consider splitting this 'or' into separate early returns "
                "so test coverage can show which conditions caused a return.",
                file=sys.stderr,
            )

    added = current.features.keys() - previous.features.keys()
    if not added:
        return suggest_split
    for name in sorted(added):
        print(f"{current.features[name]}: new {name}", file=sys.stderr)
    if not tests_changed:
        print("No new or modified integration test case found.", file=sys.stderr)
    print(
        "Verify that an integration test exercises the new behavior with the keyboard "
        "and checks speech and braille. "
        "See tests/README.md. If existing tests cover it, identify them in the merge request.",
        file=sys.stderr,
    )
    return suggest_split or not tests_changed


def main() -> int:
    """Checks registration or reports suggestions for the staged diff."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="Suggest tests for changes since this revision")
    parser.add_argument("--ci", action="store_true", help="Exit with status 3 for warnings")
    args = parser.parse_args()
    if not args.base:
        return _check_registration()
    try:
        warn = _suggest_tests(args.base)
    except (subprocess.CalledProcessError, SyntaxError) as error:
        print(f"Could not generate test suggestions: {error}", file=sys.stderr)
        warn = True
    return 3 if args.ci and warn else 0


if __name__ == "__main__":
    sys.exit(main())
