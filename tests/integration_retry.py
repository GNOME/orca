# pylint: disable=too-many-locals
"""Runs integration tests with one CI-only retry for assertion and indexing failures."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TypedDict

import pytest


class _Outcome(TypedDict, total=False):
    """Stores the result of one pytest run."""

    failed: list[str]
    passed: list[str]
    xfailed: list[str]
    skipped: list[str]
    blocked: bool
    root: str


class AttemptReport:
    """Records skips, and retryable failures separately from other errors and expected failures."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.failed: list[str] = []
        self.passed: list[str] = []
        self.xfailed: list[str] = []
        self.skipped: list[str] = []
        self.retryable: set[str] = set()
        self.blocked = False

    def pytest_runtest_makereport(self, item: pytest.Item, call: pytest.CallInfo[None]) -> None:
        """Identifies skips, and assertion, indexing and timeout failures in the test body."""

        if call.excinfo is None:
            return
        if call.excinfo.errisinstance(pytest.skip.Exception):
            self.skipped.append(f"{item.name}: {call.excinfo.value}")
            return
        if call.when == "call" and call.excinfo.errisinstance(
            (AssertionError, IndexError, TimeoutError)
        ):
            self.retryable.add(item.nodeid)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Records the final result after pytest's xfail handling."""

        if report.failed:
            if (
                report.when == "call"
                and report.nodeid in self.retryable
                and not hasattr(report, "wasxfail")
            ):
                self.failed.append(report.nodeid)
            else:
                self.blocked = True
        elif report.when == "call" and report.passed:
            self.passed.append(report.nodeid)
        elif report.when == "call" and hasattr(report, "wasxfail"):
            self.xfailed.append(report.nodeid)

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        """Writes the outcome even when pytest reports a nonzero exit status."""

        self.path.write_text(
            json.dumps(
                {
                    "failed": self.failed,
                    "passed": self.passed,
                    "xfailed": self.xfailed,
                    "skipped": self.skipped,
                    "blocked": self.blocked,
                    "root": str(session.config.rootpath),
                }
            ),
            encoding="utf-8",
        )


def _attempt(
    selectors: list[str],
    report: Path,
    log: Path,
    cwd: str | None = None,
    *,
    env: dict[str, str] | None = None,
) -> tuple[int, _Outcome]:
    """Runs pytest in a fresh process and retains its output."""

    with log.open("w", encoding="utf-8") as output:
        result = subprocess.run(
            [sys.executable, __file__, "--attempt", str(report), *selectors],
            stdout=output,
            stderr=subprocess.STDOUT,
            cwd=cwd,
            env=env,
            check=False,
        )
    with log.open(encoding="utf-8") as output:
        shutil.copyfileobj(output, sys.stdout)
    sys.stdout.flush()
    data: _Outcome = {}
    if report.exists():
        data = json.loads(report.read_text(encoding="utf-8"))
    return result.returncode, data


def _run(test_file: str, directory: Path, pytest_args: list[str]) -> int:
    """Retries eligible test failures once, after the first pytest session has ended."""

    directory.mkdir(parents=True, exist_ok=True)
    name = Path(test_file).stem
    for argument in pytest_args:
        if argument.startswith(
            ("--pdf-viewer=", "--terminal-toolkit=", "--gtk-toolkit=", "--qt-toolkit=")
        ):
            name += "_" + argument.split("=", 1)[1]
    first_log = directory / f"{name}.first.log"
    retry_log = directory / f"{name}.retry.log"
    summary = directory / f"{name}.summary"
    skipped = directory / f"{name}.skipped"
    debug_archive = directory / f"{name}.orca-debug.tar.gz"
    summary.unlink(missing_ok=True)
    skipped.unlink(missing_ok=True)
    retry_log.unlink(missing_ok=True)
    debug_archive.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="orca-retry-") as temporary:
        code, first = _attempt([test_file, *pytest_args], Path(temporary) / "first.json", first_log)
        if tests := first.get("skipped"):
            text = "".join(f"SKIPPED: {name}::{test}\n" for test in tests)
            skipped.write_text(text, encoding="utf-8")
        if code == 0 and first:
            first_log.unlink()
            return 0
        if code != 1 or first.get("blocked") or not first.get("failed"):
            return code or 1
        failed = first["failed"]
        print(f"Retrying {len(failed)} failed test(s) once with fresh fixtures.", flush=True)
        debug_dir = Path(temporary) / "orca-debug"
        retry_env = os.environ.copy()
        retry_env.pop("ORCA_TEST_DEBUG_FILE", None)
        retry_env["ORCA_TEST_DEBUG_DIR"] = str(debug_dir)
        code, second = _attempt(
            [*failed, *pytest_args],
            Path(temporary) / "retry.json",
            retry_log,
            first["root"],
            env=retry_env,
        )
        outcomes = {}
        if code in (0, 1) and not second.get("blocked"):
            outcomes = dict.fromkeys(second.get("xfailed", []), "XFAILED")
            outcomes |= dict.fromkeys(second.get("passed", []), "PASSED")
        lines = [f"{outcomes.get(node, 'FAILED')} ON RETRY: {node}" for node in failed]
        if second.get("blocked") or code not in (0, 1):
            lines.append("Retry encountered an error; the test file remains failed.")
        recovered = code == 0 and set(failed) <= outcomes.keys()
        if not recovered and debug_dir.is_dir():
            shutil.make_archive(str(directory / f"{name}.orca-debug"), "gztar", debug_dir)
            lines.append(f"Orca retry debug logs: {debug_archive}")
        text = "\n".join(lines) + "\n"
        summary.write_text(text, encoding="utf-8")
        print(text, end="", flush=True)
        return 0 if recovered else 1


def _print_summary(directory: Path) -> None:
    """Prints which tests were retried and which were skipped."""

    summaries = sorted(directory.glob("*.summary"))
    print("Integration test retries:" if summaries else "No integration tests were retried.")
    for summary in summaries:
        print(summary.read_text(encoding="utf-8"), end="")
    skipped = sorted(directory.glob("*.skipped"))
    print("Skipped integration tests:" if skipped else "No integration tests were skipped.")
    for tests in skipped:
        print(tests.read_text(encoding="utf-8"), end="")


def main() -> int:
    """Runs a file, a single attempt, or prints the CI summary of retries and skips."""

    args = sys.argv[1:]
    if args[0] == "--attempt":
        return int(pytest.main([*args[2:], "-v"], plugins=[AttemptReport(Path(args[1]))]))
    if args[0] == "--summary":
        _print_summary(Path(args[1]))
        return 0
    directory = os.environ.get("ORCA_TEST_RETRY_DIR")
    if directory:
        return _run(args[0], Path(directory), args[1:])
    os.execv(sys.executable, [sys.executable, "-m", "pytest", *args, "-v"])  # noqa: S606
    return 1


if __name__ == "__main__":
    sys.exit(main())
