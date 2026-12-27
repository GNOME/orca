# pylint: disable=too-many-arguments
"""Checks retry decisions using real pytest subprocesses and fixtures."""

from __future__ import annotations

import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

_RUNNER = Path(__file__).parents[1] / "integration_retry.py"


def _run(
    tmp_path: Path,
    source: str,
    *,
    retry: bool = True,
    user_agent: str | None = None,
    terminal_toolkit: str | None = None,
    gtk_toolkit: str | None = None,
    qt_toolkit: str | None = None,
    pdf_viewer: str | None = None,
) -> subprocess.CompletedProcess[str]:
    test_file = tmp_path / "test_example.py"
    test_file.write_text(source, encoding="utf-8")
    args = []
    if terminal_toolkit is not None:
        args.append(f"--terminal-toolkit={terminal_toolkit}")
    if gtk_toolkit is not None:
        args.append(f"--gtk-toolkit={gtk_toolkit}")
    if qt_toolkit is not None:
        args.append(f"--qt-toolkit={qt_toolkit}")
    if pdf_viewer is not None:
        args.append(f"--pdf-viewer={pdf_viewer}")
    if user_agent is not None:
        args.append(f"--user-agent={user_agent}")
        (tmp_path / "conftest.py").write_text(
            "from pathlib import Path\n"
            "def pytest_addoption(parser):\n"
            "    parser.addoption('--user-agent')\n"
            "def pytest_configure(config):\n"
            "    with Path(__file__).with_name('user-agents').open('a') as log:\n"
            "        log.write(str(config.getoption('user_agent')) + '\\n')\n",
            encoding="utf-8",
        )
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("ORCA_TEST_RETRY_DIR", None)
    env.pop("ORCA_TEST_DEBUG_FILE", None)
    env.pop("ORCA_TEST_DEBUG_DIR", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    if retry:
        env["ORCA_TEST_RETRY_DIR"] = str(tmp_path / "logs")
    build = tmp_path / "build"
    build.mkdir(exist_ok=True)
    return subprocess.run(
        [sys.executable, str(_RUNNER), str(test_file), *args],
        cwd=build,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


@pytest.mark.parametrize("user_agent", [None, "chromium", "gecko"])
def test_retry_uses_fresh_fixtures_and_only_failed_cases(
    tmp_path: Path, user_agent: str | None
) -> None:
    """A recovered assertion does not rerun passing or other parametrized cases."""

    result = _run(
        tmp_path,
        """
import os
from pathlib import Path
import pytest
root = Path(__file__).parent

@pytest.mark.xfail(strict=True)
def test_known_failure():
    assert False

@pytest.fixture(scope="session", autouse=True)
def application():
    with (root / "fixtures").open("a") as log:
        log.write(f"setup {os.getpid()}\\n")
    yield
    with (root / "fixtures").open("a") as log:
        log.write(f"teardown {os.getpid()}\\n")

@pytest.mark.parametrize("value", ["passes", "fails.once"])
def test_example(value):
    marker = root / value
    previous = marker.exists()
    with marker.open("a") as log:
        log.write("called\\n")
    if value == "fails.once":
        assert previous, "original assertion"
""",
        user_agent=user_agent,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    if user_agent is not None:
        assert (tmp_path / "user-agents").read_text().splitlines() == [user_agent, user_agent]
    assert (tmp_path / "passes").read_text() == "called\n"
    assert (tmp_path / "fails.once").read_text() == "called\ncalled\n"
    setup1, teardown1, setup2, teardown2 = (tmp_path / "fixtures").read_text().splitlines()
    assert setup1.split()[1] == teardown1.split()[1]
    assert setup2.split()[1] == teardown2.split()[1]
    assert setup1 != setup2
    assert "original assertion" in (tmp_path / "logs/test_example.first.log").read_text()
    summary = (tmp_path / "logs/test_example.summary").read_text()
    assert summary == "PASSED ON RETRY: test_example.py::test_example[fails.once]\n"


@pytest.mark.parametrize("recovers", [False, True])
def test_empty_braille_is_retried(tmp_path: Path, recovers: bool) -> None:
    """Missing braille output gets one retry and must be present for that retry to pass."""

    result = _run(
        tmp_path,
        f"""
from pathlib import Path
marker = Path(__file__).with_suffix(".attempts")
def test_example():
    previous = marker.exists()
    with marker.open("a") as log:
        log.write("called\\n")
    brailled = ["expected output"] if previous and {recovers!r} else []
    assert brailled[-1] == "expected output"
""",
    )
    assert result.returncode == (0 if recovers else 1), result.stdout + result.stderr
    assert (tmp_path / "test_example.attempts").read_text() == "called\ncalled\n"
    assert "IndexError" in (tmp_path / "logs/test_example.first.log").read_text()
    outcome = "PASSED" if recovers else "FAILED"
    assert (tmp_path / "logs/test_example.summary").read_text() == (
        f"{outcome} ON RETRY: test_example.py::test_example\n"
    )


@pytest.mark.parametrize(
    ("second", "outcome", "status"),
    [
        ("assert False", "FAILED", 1),
        ("pytest.skip('unavailable')", "FAILED", 1),
        ("pytest.xfail('known bug')", "XFAILED", 0),
    ],
)
def test_retry_outcome(tmp_path: Path, second: str, outcome: str, status: int) -> None:
    """Only a pass or an expected failure on the retry can recover the first failure."""

    result = _run(
        tmp_path,
        f"""
from pathlib import Path
import pytest
marker = Path(__file__).with_suffix(".attempts")
def test_example():
    previous = marker.exists()
    with marker.open("a") as log:
        log.write("called\\n")
    if previous:
        {second}
    assert False
""",
    )
    assert result.returncode == status, result.stdout + result.stderr
    assert (tmp_path / "test_example.attempts").read_text() == "called\ncalled\n"
    assert (tmp_path / "logs/test_example.summary").read_text().startswith(f"{outcome} ON RETRY: ")


@pytest.mark.parametrize(
    "source",
    [
        "def test_example():\n    raise RuntimeError('broken infrastructure')\n",
        (
            "import pytest\n@pytest.fixture\ndef broken():\n    return [][0]\n"
            "def test_example(broken):\n    pass\n"
        ),
        (
            "import pytest\n@pytest.fixture\ndef broken():\n    yield\n    [][0]\n"
            "def test_example(broken):\n    assert False\n"
        ),
        (
            "import pytest\n@pytest.fixture\ndef broken():\n    assert False\n"
            "def test_example(broken):\n    pass\n"
        ),
        (
            "import pytest\n@pytest.fixture\ndef broken():\n    yield\n    assert False\n"
            "def test_example(broken):\n    assert False\n"
        ),
        "import pytest\n@pytest.mark.xfail(strict=True)\ndef test_example():\n    pass\n",
        "import os\ndef test_example():\n    os._exit(1)\n",
        "import os\ndef test_example():\n    os._exit(0)\n",
        "def test_example(:\n",
    ],
)
def test_errors_are_not_retried(tmp_path: Path, source: str) -> None:
    """Setup, teardown, collection, process errors and strict XPASS remain failures."""

    result = _run(tmp_path, source)
    assert result.returncode != 0, result.stdout + result.stderr
    assert not (tmp_path / "logs/test_example.retry.log").exists()
    assert not (tmp_path / "logs/test_example.summary").exists()


@pytest.mark.parametrize(
    "source",
    [
        "def test_example():\n    pass\n",
        "import pytest\n@pytest.mark.xfail(strict=True)\ndef test_example():\n    assert False\n",
    ],
)
def test_success_and_expected_failure_are_not_retried(tmp_path: Path, source: str) -> None:
    """Passing and expected-failure results keep their normal pytest semantics."""

    result = _run(tmp_path, source)
    assert result.returncode == 0, result.stdout + result.stderr
    assert not list((tmp_path / "logs").iterdir())


def test_local_failure_is_not_retried(tmp_path: Path) -> None:
    """Local runs keep the original failure without enabling the CI retry."""

    result = _run(tmp_path, "def test_example():\n    assert False\n", retry=False)
    assert result.returncode == 1
    assert "1 failed" in result.stdout
    assert not (tmp_path / "logs").exists()


@pytest.mark.parametrize(
    "second", ["pass", "assert False", "[][0]", "raise RuntimeError('retry error')"]
)
def test_debug_logs_are_kept_only_for_failed_retries(tmp_path: Path, second: str) -> None:
    """Only retries receive a debug directory, archived on failure and cleaned on success."""

    result = _run(
        tmp_path,
        f"""
import os
from pathlib import Path
root = Path(__file__).parent
def test_example():
    marker = root / "attempt"
    if not marker.exists():
        assert "ORCA_TEST_DEBUG_DIR" not in os.environ
        marker.touch()
        assert False
    debug_dir = Path(os.environ["ORCA_TEST_DEBUG_DIR"])
    debug_dir.mkdir()
    (debug_dir / "orca.log").write_text("retry diagnostics")
    (root / "debug-path").write_text(str(debug_dir))
    {second}
""",
    )
    assert result.returncode == (0 if second == "pass" else 1), result.stdout + result.stderr
    assert not Path((tmp_path / "debug-path").read_text()).exists()
    archive = tmp_path / "logs/test_example.orca-debug.tar.gz"
    if second == "pass":
        assert not archive.exists()
    else:
        with tarfile.open(archive) as logs:
            log = logs.extractfile("./orca.log")
            assert log is not None
            assert log.read() == b"retry diagnostics"
        assert str(archive) in (tmp_path / "logs/test_example.summary").read_text()


@pytest.mark.parametrize(
    ("toolkit_option", "first", "second"),
    [
        ("terminal_toolkit", "gtk3", "gtk4"),
        ("gtk_toolkit", "gtk3", "gtk4"),
        ("qt_toolkit", "qt5", "qt6"),
        ("pdf_viewer", "atril", "papers"),
    ],
)
def test_toolkit_variants_preserve_each_others_results(
    tmp_path: Path, toolkit_option: str, first: str, second: str
) -> None:
    """A passing toolkit run must not erase another toolkit's failed run."""

    (tmp_path / "conftest.py").write_text(
        "from pathlib import Path\n"
        "def pytest_addoption(parser):\n"
        f"    parser.addoption('--{toolkit_option.replace('_', '-')}')\n"
        "def pytest_configure(config):\n"
        "    with Path(__file__).with_name('toolkits').open('a') as log:\n"
        f"        log.write(config.getoption('{toolkit_option}') + '\\n')\n",
    )
    source = (
        "def test_example(request):\n"
        f"    assert request.config.getoption('{toolkit_option}') == {second!r}\n"
    )
    failed = _run(tmp_path, source, retry=True, **{toolkit_option: first})
    assert failed.returncode == 1, failed.stdout + failed.stderr
    passed = _run(tmp_path, source, retry=True, **{toolkit_option: second})
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert (tmp_path / "toolkits").read_text().splitlines() == [first, first, second]
    assert "FAILED ON RETRY" in (tmp_path / f"logs/test_example_{first}.summary").read_text()
    assert (tmp_path / f"logs/test_example_{first}.first.log").exists()
    assert not (tmp_path / f"logs/test_example_{second}.summary").exists()
