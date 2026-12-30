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

# pylint: disable=too-many-arguments,too-many-lines,too-many-locals
"""Session-scoped fixtures that own an Orca subprocess for integration tests."""

from __future__ import annotations

import contextlib
import curses
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import gi
import pytest

gi.require_version("Atspi", "2.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Atspi, Gio, GLib, PangoCairo

from orca.output_reader import OutputReader

from . import helpers, preferences_helpers, version_helpers
from .apps import (
    browser,
    file_manager,
    gtk,
    gtk3_announcement,
    gtk3_buttons,
    gtk3_combo_box,
    gtk3_entry_completion,
    gtk3_expander,
    gtk3_hidden_widgets,
    gtk3_multi_select_list,
    gtk3_note_reader,
    gtk3_redundant_names,
    gtk3_terminal,
    gtk3_terminal_focus,
    gtk3_terminal_trailing_deletion,
    gtk3_terminal_updates,
    gtk3_text_view,
    gtk3_toolbar,
    gtk3_tree_view,
    gtk3_tri_state_checkbox,
    gtk3_two_entries,
    gtk3_two_windows,
    gtk3_widget_notebook,
    gtk3_word_counts,
    konsole_terminal,
    pdf_viewer,
    qt,
    qt6_combo_box,
    qt6_disclosure,
    qt6_entry_completion,
    qt6_item_views,
    qt6_plain_text_view,
    qt6_progress,
    qt6_text_view,
    qt6_toolbar,
    qt6_two_entries,
    qt6_two_windows,
    qt6_widget_notebook,
    terminal,
)
from .harness import keyboard, sandbox
from .harness.orca_session import OrcaSession
from .harness.sandboxed_dconf import SandboxedDconf

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from types import ModuleType
    from typing import Literal

_WEB_PAGES_DIR = Path(__file__).parent / "web_pages"
_TIMEOUT_SCALE = float(os.environ.get("ORCA_TEST_TIMEOUT_SCALE") or 1.0)


@dataclass
class NativeAppSession:
    """The Orca session, output reader, and application process."""

    orca: OrcaSession
    reader: OutputReader
    process: subprocess.Popen[bytes]


@dataclass
class FileManagerSession(NativeAppSession):
    """A file-manager session and its configured view."""

    view: str
    folder: Path


@dataclass
class BrowserSession(NativeAppSession):
    """A web session with the browser identity used to select expectations."""

    browser: str


@pytest.fixture(scope="module", name="layouts")
def _layouts(request: pytest.FixtureRequest) -> Iterator[None]:
    """Loads the keyboard layouts given as parameter on the test display before Orca starts."""

    display = os.environ.get("ORCA_TEST_XVFB_DISPLAY")
    if not display or display != os.environ.get("DISPLAY"):
        pytest.fail("Keyboard layout tests require the integration wrapper's Xvfb display.")
    original = subprocess.check_output(["xkbcomp", display, "-"], timeout=5)
    keymap = f"""
xkb_keymap {{
    xkb_keycodes {{ include "evdev+aliases(qwerty)" }};
    xkb_types {{ include "complete" }};
    xkb_compatibility {{ include "complete" }};
    xkb_symbols {{ include "pc+{request.param}+inet(evdev)+group(alt_shift_toggle)" }};
}};
"""
    try:
        subprocess.run(
            ["xkbcomp", "-w0", "-", display], input=keymap.encode(), check=True, timeout=5
        )
        yield
    finally:
        subprocess.run(["xkbcomp", "-w0", "-", display], input=original, check=True, timeout=5)


@pytest.fixture(scope="session", name="orca")
def _orca(tmp_path_factory: pytest.TempPathFactory) -> Iterator[OrcaSession]:
    """Launches Orca as a subprocess for the test session and quits it at the end."""

    sandbox_dir = tmp_path_factory.mktemp("orca-session")
    env = sandbox.build_sandbox_env(sandbox_dir)

    session = OrcaSession(env)
    session.launch()
    try:
        yield session
    finally:
        session.quit()


def _font_is_installed(family: str) -> bool:
    """Returns True if family is installed, as opposed to being substituted by fontconfig."""

    families = PangoCairo.FontMap.get_default().list_families()
    return any(candidate.get_name() == family for candidate in families)


def _make_native_app_fixture(
    app: ModuleType,
    lines: tuple[str, ...] = (),
    scope: Literal["session", "function"] = "session",
    name: str | None = None,
    required_font: str | None = None,
    customizations: str = "",
) -> Callable[..., Iterator[NativeAppSession]]:
    @pytest.fixture(
        scope=scope,
        name=name
        or app.__name__.rsplit(".", 1)[-1].replace("gtk3_", "gtk_", 1).replace("qt6_", "qt_", 1),
    )
    def fixture(
        tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
    ) -> Iterator[NativeAppSession]:
        app_module = app.__name__
        if app_module.rsplit(".", 1)[-1].startswith("qt6_"):
            binding = qt.TOOLKITS[qt.selected_toolkit()]
            if importlib.util.find_spec(binding) is None:
                pytest.skip(f"{binding} is not installed")
            app_module = qt.app_module(app.__name__.rsplit("qt6_", 1)[1])
        elif gtk.is_gtk4():
            if app in (gtk3_tree_view, gtk3_multi_select_list):
                pytest.skip(
                    "GTK4 TreeView accessibility: "
                    "https://gitlab.gnome.org/GNOME/gtk/-/work_items/4274"
                )
            if not version_helpers.has_typelib("Gtk", "4.0"):
                pytest.skip("GTK 4.0 typelib is not available")
            app_module = gtk.app_module(app.__name__.rsplit("gtk3_", 1)[1])
        if required_font is not None and not _font_is_installed(required_font):
            pytest.skip(f"Font not installed: {required_font}")

        yield from _run_native_app(
            tmp_path_factory,
            app_module,
            ready_predicate=_name_equals(app.APP_TITLE),
            lines=lines,
            args=getattr(request, "param", ()),
            customizations=customizations,
        )

    return fixture


def _run_file_manager(
    name: str,
    tmp_path_factory: pytest.TempPathFactory,
    request: pytest.FixtureRequest,
) -> Iterator[FileManagerSession]:
    """Opens a private file tree in the requested application and view."""

    binary = shutil.which(name)
    if binary is None:
        pytest.skip(f"{name} is not installed")
    sandbox_dir = tmp_path_factory.mktemp(name)
    folder = sandbox_dir / "Test Files"
    file_manager.create_tree(folder)

    def ready(app: Atspi.Accessible) -> bool:
        pending = [app]
        while pending:
            obj = pending.pop()
            obj.clear_cache()
            if obj.get_name().startswith("alpha.txt"):
                return True
            pending.extend(
                child
                for i in range(obj.get_child_count())
                if (child := obj.get_child_at_index(i)) is not None
            )
        return False

    view = getattr(request, "param", "icon")
    argv = [sys.executable, "-m", f"tests.integration_tests.apps.{name}", binary, str(folder), view]
    for session in _run_app_with_orca(
        sandbox_dir,
        argv=argv,
        ready_predicate=ready,
        prepare_window=file_manager.prepare_window,
    ):
        yield FileManagerSession(session.orca, session.reader, session.process, view, folder)


@pytest.fixture(name="caja")
def _caja(
    tmp_path_factory: pytest.TempPathFactory,
    request: pytest.FixtureRequest,
) -> Iterator[FileManagerSession]:
    """Runs Caja on a private file tree."""

    yield from _run_file_manager("caja", tmp_path_factory, request)


@pytest.fixture(name="nautilus")
def _nautilus(
    tmp_path_factory: pytest.TempPathFactory,
    request: pytest.FixtureRequest,
) -> Iterator[FileManagerSession]:
    """Runs Nautilus on a private file tree."""

    yield from _run_file_manager("nautilus", tmp_path_factory, request)


@pytest.fixture(name="dolphin")
def _dolphin(
    tmp_path_factory: pytest.TempPathFactory,
    request: pytest.FixtureRequest,
) -> Iterator[FileManagerSession]:
    """Runs Dolphin on a private file tree."""

    yield from _run_file_manager("dolphin", tmp_path_factory, request)


@pytest.fixture(scope="session", name="writer_directory")
def _writer_directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Returns the directory holding the document open in Writer."""

    return tmp_path_factory.mktemp("writer")


@pytest.fixture(scope="session", name="read_only")
def _writer_read_only(request: pytest.FixtureRequest) -> bool:
    """Opens Writer documents for editing unless the test requests read-only mode."""

    return getattr(request, "param", False)


@pytest.fixture(scope="session", name="writer_for_file")
def _writer_for_file(
    writer_directory: Path, request: pytest.FixtureRequest, read_only: bool
) -> Iterator[NativeAppSession]:
    """Shares a Writer window between tests using the same document and editing mode."""

    yield from _run_libreoffice(
        writer_directory, "writer", getattr(request, "param", None), read_only=read_only
    )


@pytest.fixture(name="writer_with_voices")
def _writer_with_voices(
    tmp_path: Path, request: pytest.FixtureRequest, read_only: bool
) -> Iterator[NativeAppSession]:
    """Runs Writer under an Orca whose voices are in dconf."""

    with _dconf_environment(tmp_path, request.param, None) as env:
        yield from _run_libreoffice(tmp_path, "writer", "voices.fodt", read_only=read_only, env=env)


@pytest.fixture(name="writer")
def _writer(writer_for_file: NativeAppSession, read_only: bool) -> NativeAppSession:
    """Starts editable documents in focus mode and read-only documents in browse mode."""

    writer = writer_for_file
    # Setting the active profile clears all runtime overrides back to their defaults.
    writer.orca.set("ProfileManager", "ActiveProfile", "default")
    if writer.orca.get("DocumentPresenter", "InFocusMode") == read_only:
        writer.orca.call("DocumentPresenter", "TogglePresentationMode", False)
    # In a table, the first press only moves to the start of the table.
    for _ in range(2):
        helpers.move_to_top(writer)
    return writer


@pytest.fixture(name="calc")
def _calc(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[NativeAppSession]:
    """Opens the spreadsheet in Calc."""

    yield from _run_libreoffice(tmp_path, "calc", request.param)


@pytest.fixture(scope="session", name="calc_for_file")
def _calc_for_file(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Iterator[NativeAppSession]:
    """Opens the spreadsheet in Calc once for all the tests in a file."""

    yield from _run_libreoffice(tmp_path_factory.mktemp("calc"), "calc", request.param)


_HIDE_LIBREOFFICE_SIDEBAR = (
    '<oor:items xmlns:oor="http://openoffice.org/2001/registry"'
    ' xmlns:xs="http://www.w3.org/2001/XMLSchema">'
    '<item oor:path="/org.openoffice.Office.Views/Windows/'
    "org.openoffice.Office.Views:WindowType['s{}/10336']/UserData\">"
    '<prop oor:name="Data" oor:op="fuse" oor:type="xs:string"><value>V2,H,0</value></prop>'
    "</item></oor:items>"
)


def _run_libreoffice(
    tmp_path: Path,
    component: str,
    name: str | None,
    *,
    read_only: bool = False,
    env: dict[str, str] | None = None,
) -> Iterator[NativeAppSession]:
    """Opens a test document in LibreOffice."""

    launcher = shutil.which("soffice")
    if launcher is None:
        pytest.skip("LibreOffice is not installed")
    binary = Path(launcher).resolve().with_name("soffice.bin")
    library = {"writer": "libswlo.so", "calc": "libsclo.so"}[component]
    if not binary.is_file() or not binary.with_name(library).is_file():
        pytest.skip(f"LibreOffice {component.title()} is not installed")

    if name:
        document = tmp_path / name
        shutil.copyfile(Path(__file__).parent / "documents" / name, document)
    else:
        document = tmp_path / "Example.rtf"
        document.write_text(r"{\rtf1\ansi First line\par Second line\par Third line}")
    profile = "-env:UserInstallation=" + (tmp_path / "profile").as_uri()
    settings = tmp_path / "profile" / "user" / "registrymodifications.xcu"
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(_HIDE_LIBREOFFICE_SIDEBAR.format(component), encoding="utf-8")
    # The launcher handles the restart required to initialize a new profile.
    subprocess.run(
        [launcher, profile, "--headless", "--terminate_after_init"],
        env=env or sandbox.build_sandbox_env(tmp_path),
        check=True,
        timeout=30,
    )

    def document_showing(app: Atspi.Accessible) -> bool:
        for i in range(app.get_child_count()):
            window = app.get_child_at_index(i)
            if window and document.name in window.get_name():
                return window.get_state_set().contains(Atspi.StateType.SHOWING)
        return False

    # Launch the registered AT-SPI process directly so the harness owns its PID.
    yield from _run_app_with_orca(
        tmp_path,
        argv=[
            "env",
            "SAL_USE_VCLPLUGIN=gtk3",
            str(binary),
            profile,
            "--nologo",
            "--norestore",
            "--view" if read_only else f"--{component}",
            str(document),
        ],
        ready_predicate=document_showing,
        prepare_window=sandbox.prepare_window,
        env=env,
    )


def _run_pdf_viewer(tmp_path: Path, filename: str, first_line: str) -> Iterator[NativeAppSession]:
    """Opens the PDF with native caret navigation enabled."""

    viewer = pdf_viewer.selected_viewer()
    binary = shutil.which(viewer)
    if binary is None:
        pytest.skip(f"{viewer} is not installed")
    document = tmp_path / filename
    shutil.copyfile(Path(__file__).parent / "documents" / document.name, document)
    argv = [sys.executable, "-m", pdf_viewer.__name__, binary, str(document)]

    page_role = Atspi.Role.PAGE if viewer == "atril" else Atspi.Role.PARAGRAPH

    def page_loaded(app: Atspi.Accessible) -> bool:
        pending = [app]
        while pending:
            obj = pending.pop()
            if obj.get_role() == page_role and Atspi.Text.get_character_count(obj) > 0:
                return True
            pending.extend(
                child
                for i in range(obj.get_child_count())
                if (child := obj.get_child_at_index(i)) is not None
            )
        return False

    for session in _run_app_with_orca(
        tmp_path, argv=argv, ready_predicate=page_loaded, prepare_window=sandbox.prepare_window
    ):
        keyboard.tap_key(keyboard.KEYSYM_F7)
        session.reader.drain(quiescence_timeout=0.2, overall_timeout=2.0)
        session.reader.reset()
        if viewer == "papers":
            # Start from the page selector because Papers can initially focus its sidebar.
            keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_L)
            helpers.capture(session)
            for _ in range(12):
                keyboard.tap_key(keyboard.KEYSYM_TAB)
                spoken, _ = helpers.capture(session, wait_async=True, quiescence=0.2)
                if any(first_line in item for item in spoken):
                    break
            else:
                pytest.fail("Tab did not reach the document in Papers")
        yield session


@pytest.fixture(name="garden_pdf")
def _garden_pdf(tmp_path: Path) -> Iterator[NativeAppSession]:
    """Opens the tagged garden guide PDF."""

    yield from _run_pdf_viewer(tmp_path, "garden-guide.pdf", "Garden guide")


@pytest.fixture(name="wrapped_pdf")
def _wrapped_pdf(tmp_path: Path) -> Iterator[NativeAppSession]:
    """Opens a PDF with a paragraph wrapped across three lines."""

    yield from _run_pdf_viewer(tmp_path, "wrapped-paragraph.pdf", "The little red boat sailed")


@pytest.fixture(scope="session", name="pdf")
def _pdf(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Opens the two-page PDF."""

    yield from _run_pdf_viewer(
        tmp_path_factory.mktemp("pdf-session"), "simple-two-pages.pdf", "Do headings work?"
    )


@pytest.fixture(scope="session", name="gtk_drop_down")
def _gtk_drop_down(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Runs the GTK4 DropDown app."""

    if not version_helpers.has_typelib("Gtk", "4.0"):
        pytest.skip("GTK 4.0 typelib is not available")
    yield from _run_native_app(
        tmp_path_factory,
        "tests.integration_tests.apps.gtk4_drop_down",
        ready_predicate=_name_equals("OrcaDropDown"),
    )


def _make_terminal_widget_fixture(app: ModuleType) -> Callable[..., Iterator[NativeAppSession]]:
    suffix = app.__name__.split("gtk3_terminal", 1)[1]

    @pytest.fixture(scope="function", name=f"terminal{suffix}")
    def fixture(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
        _require_terminal()
        yield from _run_native_app(
            tmp_path_factory,
            terminal.app_module(suffix),
            ready_predicate=_name_equals(app.APP_TITLE),
        )

    return fixture


_terminal_focus = _make_terminal_widget_fixture(gtk3_terminal_focus)
_terminal_updates = _make_terminal_widget_fixture(gtk3_terminal_updates)
_terminal_trailing_deletion = _make_terminal_widget_fixture(gtk3_terminal_trailing_deletion)


_TEXT_VIEW_LINES = (
    "Line one.",
    "Line two has additional words to make it long enough that the text view wraps it.",
    "Line three.",
    "Line four also has extra words to push it past the wrap boundary in the view.",
    "Last line.",
)
_gtk_text_view = _make_native_app_fixture(
    gtk3_text_view,
    lines=_TEXT_VIEW_LINES,
    required_font=gtk3_text_view.FONT_FAMILY,
)
# Selection scenarios must not inherit stale selection/caret state from a previous case.
_gtk_text_view_selection = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_selection",
    scope="function",
    lines=_TEXT_VIEW_LINES,
    required_font=gtk3_text_view.FONT_FAMILY,
)
_BRAILLE_TEXT_VIEW_LINES = (
    "Line one.",
    "ac" * 15 + "b",
    _TEXT_VIEW_LINES[1],
    "Line one.",
    "a" * 31 + "b",
    "Line three.",
)
_gtk_braille_text_view = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_braille_text_view",
    lines=_BRAILLE_TEXT_VIEW_LINES,
    required_font=gtk3_text_view.FONT_FAMILY,
)
_gtk_text_view_sentences = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_sentences",
    scope="function",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "The first sentence starts here",
        "and ends here. The second is short.",
        "The third is last.",
    ),
)
_gtk_text_view_blank_line = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_blank_line",
    scope="function",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "First sentence.",
        "",
        "Second sentence.",
        "",
    ),
)
_gtk_text_view_word_boundaries = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_word_boundaries",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "Start doesn't end",
        "Start don't end",
        "Start doesn’t end",
        "Start don’t end",
        "a.b end",
        "Start word. end",
        "Start 'word' end",
        "Start `word` end",
        "Start doesn't, end",
        "Start don't, end",
        "Start doesn’t, end",
        "Start don’t, end",
        "Start ctrl+alt+f end",
        "Start c++ end",
        "Start yay!? end",
        "doesn't",
    ),
)
_gtk_text_view_emoji = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_emoji",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "Start.",
        "Flags 🇺🇸 and 🇮🇹 here.",
        "Joined 🇺🇸🇮🇹 flags.",
        "Family 👨‍👩‍👧‍👦 here.",
        "End.",
    ),
)
_gtk_text_view_indentation = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_indentation",
    scope="function",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=("Start.", "    First.", "    Second.", " Third.", "End."),
    customizations="""
from orca import presentables_catalog

presentables_catalog.set_customizations(
    speech={"spaces-count": "Indent {count}", "role-frame": "spoken frame"},
    braille={"role-frame": "brailled frame"},
)
""",
)
_gtk_text_view_repeated_symbols = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_repeated_symbols",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "Start.",
        "🎵" * 10,
        "🎵\ufeff" * 10,
        "abcdefghij",
        "\ufeff".join("abcdefghij"),
        "one \ufefftwo",
        "ab👨\u200d👩\u200d👧\u200d👦cd",
        "End.",
    ),
)
_gtk_text_view_uppercase = _make_native_app_fixture(
    gtk3_text_view,
    name="gtk_text_view_uppercase",
    required_font=gtk3_text_view.FONT_FAMILY,
    lines=(
        "Start.",
        "WARNING do not open.",
        "<b>WARNING</b> do not open.",
        "<b>W</b>atch your step.",
        "<b>WARNING</b>",
        "<b>WARN</b>ING",
        "End.",
    ),
)
_gtk_announcement = _make_native_app_fixture(gtk3_announcement, scope="function")
_gtk_buttons = _make_native_app_fixture(gtk3_buttons)
_gtk_combo_box = _make_native_app_fixture(gtk3_combo_box, scope="function")
_gtk_entry_completion = _make_native_app_fixture(gtk3_entry_completion, scope="function")
_gtk_expander = _make_native_app_fixture(gtk3_expander, scope="function")
_gtk_customized_expander = _make_native_app_fixture(
    gtk3_expander,
    name="gtk_customized_expander",
    scope="function",
    customizations="""
from orca import presentables_catalog

presentables_catalog.set_customizations(
    speech={"role-scroll-bar-vertical": "", "percentage": "{value} percent complete"},
    braille={
        "role-scroll-bar-vertical": "",
        "percentage": "{value} pct",
        "eol-indicator": " end",
        "state-read-only": "",
    },
)
""",
)
_gtk_note_reader = _make_native_app_fixture(gtk3_note_reader)
_gtk_hidden_widgets = _make_native_app_fixture(gtk3_hidden_widgets, scope="function")
_gtk_multi_select_list = _make_native_app_fixture(gtk3_multi_select_list, scope="function")
_gtk_tree_view = _make_native_app_fixture(gtk3_tree_view, scope="function")
_gtk_tri_state_checkbox = _make_native_app_fixture(gtk3_tri_state_checkbox, scope="function")
_gtk_customized_checkbox = _make_native_app_fixture(
    gtk3_tri_state_checkbox,
    name="gtk_customized_checkbox",
    scope="function",
    customizations="""
from orca import presentables_catalog

presentables_catalog.set_customizations(
    speech={
        "role-check-box": "",
        "state-checked": "yes",
        "state-not-checked": "",
        "state-partially-checked": "mixed",
        "status-bar-not-found-full": "No status",
        "dialog-not-in-a": "",
    },
    braille={
        "role-check-box": "box",
        "state-checked": "[+]",
        "status-bar-not-found-full": "No bar",
    },
    abbreviated_braille={"role-check-box": "cb"},
)
""",
)
_gtk_two_entries = _make_native_app_fixture(gtk3_two_entries, scope="function")
_gtk_two_windows = _make_native_app_fixture(gtk3_two_windows, scope="function")
_gtk_widget_notebook = _make_native_app_fixture(gtk3_widget_notebook)
_gtk_toolbar = _make_native_app_fixture(gtk3_toolbar, scope="function")
_gtk_redundant_names = _make_native_app_fixture(gtk3_redundant_names, scope="function")
_gtk_word_counts = _make_native_app_fixture(gtk3_word_counts)

_qt_two_entries = _make_native_app_fixture(qt6_two_entries, scope="function")
_qt_text_view = _make_native_app_fixture(
    qt6_text_view,
    lines=_TEXT_VIEW_LINES,
    required_font=qt6_text_view.FONT_FAMILY,
)

_qt_braille_text_view = _make_native_app_fixture(
    qt6_text_view,
    name="qt_braille_text_view",
    lines=_BRAILLE_TEXT_VIEW_LINES,
    required_font=qt6_text_view.FONT_FAMILY,
)

_qt_widget_notebook = _make_native_app_fixture(qt6_widget_notebook)
_qt_combo_box = _make_native_app_fixture(qt6_combo_box, scope="function")
_qt_disclosure = _make_native_app_fixture(qt6_disclosure, scope="function")
_qt_progress = _make_native_app_fixture(qt6_progress)
_qt_two_windows = _make_native_app_fixture(qt6_two_windows, scope="function")

_qt_item_views = _make_native_app_fixture(qt6_item_views)
_qt_entry_completion = _make_native_app_fixture(qt6_entry_completion, scope="function")
_qt_toolbar = _make_native_app_fixture(qt6_toolbar, scope="function")
_qt_text_view_sentences = _make_native_app_fixture(
    qt6_text_view,
    name="qt_text_view_sentences",
    scope="function",
    lines=(
        "The first sentence starts here",
        "and ends here. The second is short.",
        "The third is last.",
    ),
    required_font=qt6_text_view.FONT_FAMILY,
)
_qt_text_view_short = _make_native_app_fixture(
    qt6_text_view,
    name="qt_text_view_short",
    scope="function",
    lines=("First sentence.", "", "Second sentence.", ""),
    required_font=qt6_text_view.FONT_FAMILY,
)

_qt_plain_text_view = _make_native_app_fixture(
    qt6_plain_text_view,
    scope="function",
    lines=("First line.", "Second line.", "Third line."),
    required_font=qt6_plain_text_view.FONT_FAMILY,
)

_NOTIFICATION_DAEMON = Path("/usr/libexec/notification-daemon")


@pytest.fixture(scope="function", name="notification_daemon")
def _notification_daemon(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
    """Runs notification-daemon and the two-entries app under their own Orca subprocess."""

    if not _NOTIFICATION_DAEMON.exists():
        pytest.skip("notification-daemon is not installed")
    if shutil.which("notify-send") is None:
        pytest.skip("notify-send is not installed")

    sandbox_dir = tmp_path_factory.mktemp("orca-notifications")
    # pylint: disable-next=consider-using-with
    process = subprocess.Popen([_NOTIFICATION_DAEMON], env=sandbox.build_sandbox_env(sandbox_dir))
    try:
        _wait_for_bus_name(process, "org.freedesktop.Notifications")
        if gtk.is_gtk4() and not version_helpers.has_typelib("Gtk", "4.0"):
            pytest.skip("GTK 4.0 typelib is not available")
        app_module = gtk.app_module("two_entries") if gtk.is_gtk4() else gtk3_two_entries.__name__
        argv = [sys.executable, "-m", app_module]
        yield from _run_app_with_orca(
            sandbox_dir, argv=argv, ready_predicate=_name_equals(gtk3_two_entries.APP_TITLE)
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


_VOICE_SETS = """
[default/voice-sets/it/default]
established=true
family-name='Test Italian voice'
family-lang='it'
family-dialect='IT'
rate=30
"""


@pytest.fixture(scope="function", name="gtk_text_view_with_voice_sets")
def _gtk_text_view_with_voice_sets(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[NativeAppSession]:
    """Runs the text view under an Orca whose settings, with an Italian voice set, are in dconf."""

    with text_view_with_dconf(tmp_path_factory, _VOICE_SETS) as session:
        yield session


@pytest.fixture
def _without_babel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Makes importing Babel fail in the test session even when it is installed."""

    # Orca puts its installation directory ahead of PYTHONPATH, and Babel may be there too.
    (tmp_path / "sitecustomize.py").write_text(
        'import sys\nsys.modules["babel"] = None\n', encoding="utf-8"
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path), prepend=os.pathsep)


@pytest.fixture(name="preferences")
def _preferences(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> Iterator[NativeAppSession]:
    """Opens Orca's preferences with a fresh profile database for each test."""

    with text_view_with_dconf(tmp_path_factory, getattr(request, "param", "")) as session:
        preferences_helpers.open_preferences(session)
        yield session


@contextlib.contextmanager
def text_view_with_dconf(
    tmp_path_factory: pytest.TempPathFactory,
    settings: str = "",
    *,
    extensions: Mapping[str, str | bytes] | None = None,
    profile: str = "",
) -> Iterator[NativeAppSession]:
    """Runs the text view with a private dconf service."""

    if gtk.is_gtk4() and not version_helpers.has_typelib("Gtk", "4.0"):
        pytest.skip("GTK 4.0 typelib is not available")
    if not _font_is_installed(gtk3_text_view.FONT_FAMILY):
        pytest.skip(f"Font not installed: {gtk3_text_view.FONT_FAMILY}")
    sandbox_dir = tmp_path_factory.mktemp("orca-dconf")
    with _dconf_environment(sandbox_dir, settings, extensions) as env:
        content_file = sandbox_dir / "app-content.txt"
        content_file.write_text("\n".join(_TEXT_VIEW_LINES), encoding="utf-8")
        app_module = gtk.app_module("text_view") if gtk.is_gtk4() else gtk3_text_view.__name__
        yield from _run_app_with_orca(
            sandbox_dir,
            argv=[sys.executable, "-m", app_module, str(content_file)],
            ready_predicate=_name_equals(gtk3_text_view.APP_TITLE),
            env=env,
            profile=profile,
        )


@contextlib.contextmanager
def _dconf_environment(
    sandbox_dir: Path, settings: str, extensions: Mapping[str, str | bytes] | None
) -> Iterator[dict[str, str]]:
    """Start a private dconf service with the requested settings and extensions."""

    if not SandboxedDconf.is_available():
        pytest.skip("dconf is not installed")
    # A dconf service that is already running stores settings outside the sandbox.
    if _bus_name_has_owner(SandboxedDconf.get_service_name()):
        pytest.fail("A dconf service is already running on this session bus")

    env = sandbox.build_sandbox_env(sandbox_dir, use_dconf=True)
    for name, contents in (extensions or {}).items():
        path = Path(env["XDG_DATA_HOME"]) / "orca" / "extensions" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents if isinstance(contents, bytes) else contents.encode())
    dconf = SandboxedDconf(env)
    try:
        _wait_for_bus_name(dconf.start(), SandboxedDconf.get_service_name())
        if settings:
            dconf.load("/org/gnome/orca/", settings)
        yield env
    finally:
        dconf.stop()


def _bus_name_has_owner(name: str) -> bool:
    """Returns True if name is owned on the session bus."""

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    reply = bus.call_sync(
        "org.freedesktop.DBus",
        "/org/freedesktop/DBus",
        "org.freedesktop.DBus",
        "NameHasOwner",
        GLib.Variant("(s)", (name,)),
        GLib.VariantType("(b)"),
        Gio.DBusCallFlags.NONE,
        -1,
        None,
    )
    return reply.unpack()[0]


def _wait_for_bus_name(
    process: subprocess.Popen[bytes],
    name: str,
    timeout: float = 10.0,
    poll_interval: float = 0.05,
) -> None:
    """Waits until process owns name on the session bus."""

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if (returncode := process.poll()) is not None:
            raise RuntimeError(f"{process.args!r} exited early with code {returncode}")
        if _bus_name_has_owner(name):
            return
        time.sleep(poll_interval)
    raise TimeoutError(f"{name} was not owned within {timeout}s")


_PAGER_DOC = "\n".join(f"line {n:02d}" for n in range(1, 21)) + "\n"
_NANO_DOC = "\n".join(f"line {n}" for n in range(1, 31)) + "\n"


def _make_terminal_fixture(
    name: str,
    *,
    binary_names: tuple[str, ...],
    args: tuple[str, ...] = (),
    files: dict[str, str] | None = None,
) -> Callable[..., Iterator[NativeAppSession]]:
    @pytest.fixture(scope="function", name=name)
    def fixture(tmp_path_factory: pytest.TempPathFactory) -> Iterator[NativeAppSession]:
        yield from _run_terminal_app(
            tmp_path_factory, binary_names=binary_names, args=args, files=files
        )

    return fixture


_terminal_shell = _make_terminal_fixture(
    "terminal_shell", binary_names=("bash",), args=("--norc", "--noprofile")
)
_LIVE_UPDATE_HOLD = 3.0 * _TIMEOUT_SCALE
_terminal_flatrev = _make_terminal_fixture(
    "terminal_flatrev",
    binary_names=("bash",),
    args=("--norc", "--noprofile"),
    files={"t.sh": f"printf c1; sleep {_LIVE_UPDATE_HOLD:g}; printf '\\rc2'; echo\n"},
)
_terminal_review_update = _make_terminal_fixture(
    "terminal_review_update",
    binary_names=("bash",),
    args=("--norc", "--noprofile"),
    files={
        "review.sh": (f"printf 'anchor\\nc1'; sleep {_LIVE_UPDATE_HOLD:g}; printf '\\rc2'; echo\n"),
    },
)
_terminal_text_attributes = _make_terminal_fixture(
    "terminal_text_attributes",
    binary_names=("bash",),
    args=(
        "-c",
        (
            "printf 'Menu\nGreen \x1b[4mtea\x1b[0m today"
            "\nCaf\u00e9 \x1b[4mcr\u00e8me\x1b[0m today\nEnd\n'; read"
        ),
    ),
)
_terminal_pager = _make_terminal_fixture(
    "terminal_pager", binary_names=("less",), args=("doc.txt",), files={"doc.txt": _PAGER_DOC}
)
_terminal_nano = _make_terminal_fixture(
    "terminal_nano",
    binary_names=("nano",),
    args=("-I", "-v", "doc.txt"),
    files={"doc.txt": _NANO_DOC},
)

_WIDE_PAGER_DOC = "top\nthis line is wider than the display now\nbottom\n"
_terminal_wide_pager = _make_terminal_fixture(
    "terminal_wide_pager",
    binary_names=("less",),
    args=("doc.txt",),
    files={"doc.txt": _WIDE_PAGER_DOC},
)
_terminal_vim = _make_terminal_fixture(
    "terminal_vim",
    binary_names=("vim",),
    args=("-u", "NONE", "-i", "NONE", "-n", "-c", "set ruler", "doc.txt"),
    files={"doc.txt": "hello\n"},
)

_VIM_DOC_LINE_COUNT = 20
_VIM_DOC = "\n".join(f"line {n:02d}" for n in range(1, _VIM_DOC_LINE_COUNT + 1)) + "\n"
_terminal_vim_pages = _make_terminal_fixture(
    "terminal_vim_pages",
    binary_names=("vim",),
    args=("-u", "NONE", "-i", "NONE", "-n", "doc.txt"),
    files={"doc.txt": _VIM_DOC},
)
# scrolloff forces a scroll on each arrow key; showcmd repaints the pending command area.
_terminal_vim_scroll = _make_terminal_fixture(
    "terminal_vim_scroll",
    binary_names=("vim",),
    args=("-u", "NONE", "-i", "NONE", "-n", "-c", "set ruler showcmd scrolloff=2", "doc.txt"),
    files={"doc.txt": _VIM_DOC},
)
# Without scrolloff the caret sits on the row next to the ruler, so the scroll repaints both.
# The last two lines are identical so that reversing direction lands on the same text twice.
_VIM_BOTTOM_DOC = "\n".join(f"line {n:02d}" for n in range(1, 13)) + "\nsame\nsame\n"
_terminal_vim_bottom = _make_terminal_fixture(
    "terminal_vim_bottom",
    binary_names=("vim",),
    args=("-u", "NONE", "-i", "NONE", "-n", "-c", "set ruler showcmd", "doc.txt"),
    files={"doc.txt": _VIM_BOTTOM_DOC},
)


def _run_native_app(
    tmp_path_factory: pytest.TempPathFactory,
    app_module: str,
    *,
    ready_predicate: Callable[[Atspi.Accessible], bool],
    lines: tuple[str, ...] = (),
    args: tuple[str, ...] = (),
    customizations: str = "",
) -> Iterator[NativeAppSession]:
    """Runs app_module under its own Orca subprocess and yields a NativeAppSession."""

    sandbox_dir = tmp_path_factory.mktemp("orca-native-app")
    if customizations:
        path = sandbox_dir / "data" / "orca" / "orca-customizations.py"
        path.parent.mkdir(parents=True)
        path.write_text(customizations, encoding="utf-8")
    argv = [sys.executable, "-m", app_module, *args]
    if lines:
        content_file = sandbox_dir / "app-content.txt"
        content_file.write_text("\n".join(lines), encoding="utf-8")
        argv.append(str(content_file))
    yield from _run_app_with_orca(sandbox_dir, argv=argv, ready_predicate=ready_predicate)


def _terminfo_is_available() -> bool:
    """Returns True if the terminal type the terminal app uses can be looked up."""

    fd = os.open(os.devnull, os.O_WRONLY)
    try:
        curses.setupterm(gtk3_terminal.TERM, fd)
    except curses.error:
        return False
    finally:
        os.close(fd)
    return True


def _require_terminal() -> None:
    """Skips when the selected terminal is unavailable."""

    toolkit = terminal.selected_toolkit()
    version = terminal.TOOLKITS[toolkit]
    if version is None:
        if shutil.which("konsole") is None:
            pytest.skip("Konsole is not available")
        return
    if not version_helpers.has_typelib("Vte", version):
        pytest.skip(f"VTE {version} ({toolkit}) typelib is not available")


def _run_terminal_app(
    tmp_path_factory: pytest.TempPathFactory,
    *,
    binary_names: tuple[str, ...],
    args: tuple[str, ...] = (),
    files: dict[str, str] | None = None,
) -> Iterator[NativeAppSession]:
    """Runs a program inside a terminal under its own Orca subprocess."""

    _require_terminal()
    if not _terminfo_is_available():
        pytest.skip(f"no terminfo entry for {gtk3_terminal.TERM!r}")
    binary = _resolve_binary(binary_names)
    if binary is None:
        pytest.skip(f"no terminal program found among {binary_names!r}")

    sandbox_dir = tmp_path_factory.mktemp("orca-terminal")
    work_dir = sandbox_dir / "work"
    work_dir.mkdir()
    for filename, content in (files or {}).items():
        (work_dir / filename).write_text(content, encoding="utf-8")

    # Do not import GTK4 into the GTK3 keyboard driver process.
    argv = [sys.executable, "-m", terminal.app_module(), str(work_dir), binary, *args]
    is_konsole = terminal.selected_toolkit() == "konsole"
    yield from _run_app_with_orca(
        sandbox_dir,
        argv=argv,
        ready_predicate=None if is_konsole else _name_equals(gtk3_terminal.APP_TITLE),
        prepare_window=konsole_terminal.prepare_window if is_konsole else None,
    )


def _run_app_with_orca(
    sandbox_dir: Path,
    *,
    argv: list[str],
    ready_predicate: Callable[[Atspi.Accessible], bool] | None = None,
    prepare_window: Callable[[int], None] | None = None,
    env: dict[str, str] | None = None,
    profile: str = "",
) -> Iterator[NativeAppSession]:
    """Runs argv with Orca attached, yielding a NativeAppSession until teardown."""

    speech_log = sandbox_dir / "speech.jsonl"
    braille_log = sandbox_dir / "braille.jsonl"
    env = env or sandbox.build_sandbox_env(sandbox_dir)

    with _launch_subprocess(argv, env) as (_process, _app_accessible):
        if ready_predicate is not None:
            _wait_until_ready(_process.pid, ready_predicate)
        if prepare_window is not None:
            prepare_window(_process.pid)
        orca = OrcaSession(env, profile)
        orca.launch()
        try:
            orca.set_log_file("SpeechPresenter", str(speech_log))
            orca.set_log_file("BraillePresenter", str(braille_log))
            reader = OutputReader(str(speech_log), str(braille_log))
            reader.set_idle_check(orca.is_idle)
            reader.start()
            try:
                yield NativeAppSession(orca=orca, reader=reader, process=_process)
            finally:
                reader.stop()
        finally:
            orca.quit()


@contextlib.contextmanager
def _launch_subprocess(
    argv: list[str],
    env: dict[str, str],
    *,
    timeout: float = 30.0,
    poll_interval: float = 0.05,
) -> Iterator[tuple[subprocess.Popen[bytes], Atspi.Accessible]]:
    """Spawns argv, waits for its pid to appear in AT-SPI, yields (process, app_accessible)."""

    process = subprocess.Popen(argv, env=env)
    try:
        deadline = time.monotonic() + timeout
        app_accessible: Atspi.Accessible | None = None
        while time.monotonic() < deadline:
            if (returncode := process.poll()) is not None:
                raise RuntimeError(f"Test app {argv!r} exited early with code {returncode}")
            app_accessible = _find_registered_application(process.pid)
            if app_accessible is not None:
                break
            time.sleep(poll_interval)
        if app_accessible is None:
            raise TimeoutError(f"Test app {argv!r} did not appear in AT-SPI within {timeout}s")
        yield process, app_accessible
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _find_registered_application(
    pid: int,
    predicate: Callable[[Atspi.Accessible], bool] | None = None,
) -> Atspi.Accessible | None:
    """Returns an application matching the pid and optional predicate."""

    try:
        desktop = Atspi.get_desktop(0)
        child_count = desktop.get_child_count()
    except GLib.GError:
        return None

    for index in range(child_count):
        try:
            child = desktop.get_child_at_index(index)
            child_pid = Atspi.Accessible.get_process_id(child)
            matches = child_pid == pid and (predicate is None or predicate(child))
        except GLib.GError:
            continue
        if matches:
            return child
    return None


def _wait_until_ready(
    pid: int,
    predicate: Callable[[Atspi.Accessible], bool],
    timeout: float = 10.0,
    poll_interval: float = 0.1,
) -> None:
    """Waits for a registered application with this pid to satisfy predicate."""

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _find_registered_application(pid, predicate) is not None:
            return
        time.sleep(poll_interval)
    raise TimeoutError(f"App with pid {pid} did not become ready within {timeout}s")


def _name_equals(target: str) -> Callable[[Atspi.Accessible], bool]:
    """Predicate: app accessible's name equals target."""

    def predicate(accessible: Atspi.Accessible) -> bool:
        return Atspi.Accessible.get_name(accessible) == target

    return predicate


def _name_matches(matches: Callable[[str], bool]) -> Callable[[Atspi.Accessible], bool]:
    """Predicate: app accessible or any direct child has a matching name."""

    def predicate(accessible: Atspi.Accessible) -> bool:
        if (name := Atspi.Accessible.get_name(accessible)) and matches(name):
            return True
        for index in range(accessible.get_child_count()):
            child_name = Atspi.Accessible.get_name(accessible.get_child_at_index(index))
            if child_name and matches(child_name):
                return True
        return False

    return predicate


def _resolve_binary(names: tuple[str, ...]) -> str | None:
    """Returns the first of names that resolves on PATH, or None."""

    for name in names:
        if path := shutil.which(name):
            return path
    return None


def _document_loaded(accessible: Atspi.Accessible) -> bool:
    """Predicate: the app has a document-role descendant with content (no title to match)."""

    stack = [accessible]
    while stack:
        node = stack.pop()
        if node is None:
            continue
        try:
            count = node.get_child_count()
            if "document" in node.get_role_name() and count:
                return True
        except GLib.GError:
            continue
        for index in range(count):
            with contextlib.suppress(GLib.GError):
                stack.append(node.get_child_at_index(index))
    return False


@contextlib.contextmanager
def browser_with_extension(
    tmp_path_factory: pytest.TempPathFactory, page: str, extension: str
) -> Iterator[BrowserSession]:
    """Run a browser with one approved Orca extension."""

    sandbox_dir = tmp_path_factory.mktemp("orca-browser")
    approved = {"sample.py": hashlib.sha256(extension.encode()).hexdigest()}
    settings = f"[default/extensions]\napproved-user-extensions={approved}\n"
    with _dconf_environment(sandbox_dir, settings, {"sample.py": extension}) as env:
        yield from _run_browser_session(
            sandbox_dir, browser_name=browser.selected_browser(), page=page, env=env
        )


def _run_browser_session(
    sandbox_dir: Path,
    *,
    env: dict[str, str] | None = None,
    browser_name: str,
    page: str,
    caret_browsing: bool = False,
    firefox_kiosk: bool = True,
    ready_predicate: Callable[[Atspi.Accessible], bool] | None = None,
) -> Iterator[BrowserSession]:
    """Launches the selected browser on web_pages/<page> with its own Orca."""

    app = browser.BROWSERS[browser_name]
    binary = browser.resolve_binary(browser_name)
    if binary is None:
        pytest.skip(f"{app.__name__}: no binary found among {app.BINARY_NAMES!r}")

    source_page = _WEB_PAGES_DIR / page
    if not source_page.is_file():
        raise FileNotFoundError(f"Test page not found: {source_page}")

    page_path = sandbox_dir / page
    if source_page.suffix.lower() in (".html", ".htm"):
        for family in ("DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono"):
            if not _font_is_installed(family):
                pytest.skip(f"Font not installed: {family}")
        stylesheet = (_WEB_PAGES_DIR / "test_defaults.css").read_text(encoding="utf-8")

        def insert_defaults(match: re.Match[str]) -> str:
            return (
                f"{match[0]}\n<style>\n{stylesheet}</style>\n"
                f"<script>const timeoutScale = {_TIMEOUT_SCALE:g};</script>\n"
            )

        page_html, count = re.subn(
            r"(<head\b[^>]*>)",
            insert_defaults,
            source_page.read_text(encoding="utf-8"),
            count=1,
            flags=re.IGNORECASE,
        )
        if not count:
            raise ValueError(f"Test page has no head element: {source_page}")
        page_path.write_text(page_html, encoding="utf-8")
    else:
        page_path.write_bytes(source_page.read_bytes())
    profile_dir = sandbox_dir / "browser-profile"
    profile_dir.mkdir()
    argv = [
        sys.executable,
        "-m",
        browser.__name__,
        browser_name,
        f"file://{page_path}",
        str(profile_dir),
        binary,
    ]
    if caret_browsing:
        argv.append("--caret-browsing")
    if browser_name == "firefox" and not firefox_kiosk:
        argv.append("--no-kiosk")
    for session in _run_app_with_orca(
        sandbox_dir,
        argv=argv,
        env=env,
        ready_predicate=ready_predicate or _name_matches(app.is_ready_title),
        prepare_window=getattr(app, "prepare_window", None),
    ):
        yield BrowserSession(
            orca=session.orca, reader=session.reader, process=session.process, browser=browser_name
        )


def _make_web_fixture(
    page: str,
    *,
    caret_browsing: bool = False,
    firefox_kiosk: bool = True,
    name: str | None = None,
    scope: Literal["function", "class", "module", "package", "session"] = "session",
) -> Callable[..., Iterator[BrowserSession]]:
    @pytest.fixture(scope=scope, name=name or Path(page).stem)
    def fixture(
        tmp_path_factory: pytest.TempPathFactory,
    ) -> Iterator[BrowserSession]:
        yield from _run_browser_session(
            tmp_path_factory.mktemp("orca-browser"),
            browser_name=browser.selected_browser(),
            page=page,
            caret_browsing=caret_browsing,
            firefox_kiosk=firefox_kiosk,
        )

    return fixture


def _make_plain_text_fixture(page: str) -> Callable[..., Iterator[BrowserSession]]:
    @pytest.fixture(scope="session", name=Path(page).stem)
    def fixture(
        tmp_path_factory: pytest.TempPathFactory,
    ) -> Iterator[BrowserSession]:
        yield from _run_browser_session(
            tmp_path_factory.mktemp("orca-browser"),
            browser_name=browser.selected_browser(),
            page=page,
            ready_predicate=_document_loaded,
        )

    return fixture


_web_basic = _make_web_fixture("web_basic.html")
_web_canvas_fallback = _make_web_fixture("web_canvas_fallback.html")
_web_word_boundaries = _make_web_fixture("web_word_boundaries.html")
_web_block_context = _make_web_fixture("web_block_context.html")
_web_radio_button_lines = _make_web_fixture("web_radio_button_lines.html")
_web_blockquote_line_breaks = _make_web_fixture("web_blockquote_line_breaks.html")
_web_inline_code_wrapped = _make_web_fixture("web_inline_code_wrapped.html")
_web_inline_code = _make_web_fixture("web_inline_code.html")
_web_code_block = _make_web_fixture("web_code_block.html")
_web_code_block_multiline = _make_web_fixture("web_code_block_multiline.html")
_web_list_positions = _make_web_fixture("web_list_positions.html")
_web_list_replacement = _make_web_fixture("web_list_replacement.html")
_web_list_scroll = _make_web_fixture("web_list_scroll.html")
_web_preformatted_blank_lines = _make_web_fixture("web_preformatted_blank_lines.html")
_web_flex_header = _make_web_fixture("web_flex_header.html")
_web_article_headers = _make_web_fixture("web_article_headers.html")
_web_click_actions = _make_web_fixture("web_click_actions.html")
_web_colored_blocks = _make_web_fixture("web_colored_blocks.html")
_web_plain_text = _make_plain_text_fixture("web_plain_text.txt")
_web_languages = _make_web_fixture("web_languages.html")
_web_line_breaks = _make_web_fixture("web_line_breaks.html", caret_browsing=True)
_web_cssed_brokenness = _make_web_fixture("web_cssed_brokenness.html")
_web_wrapped_link = _make_web_fixture("web_wrapped_link.html")
_web_visited_link = _make_web_fixture("web_visited_link.html")
_web_link_starts_line = _make_web_fixture("web_link_starts_line.html")
_web_tables = _make_web_fixture("web_tables.html")
_web_table_block_cells = _make_web_fixture("web_table_block_cells.html")
_web_table_declared_size = _make_web_fixture("web_table_declared_size.html")
_web_grid_selection = _make_web_fixture("web_grid_selection.html")
_web_grid_named_cells = _make_web_fixture("web_grid_named_cells.html")
_web_combo_box = _make_web_fixture("web_combo_box.html")
_web_form_fields = _make_web_fixture("web_form_fields.html")
_web_form_label = _make_web_fixture("web_form_label.html")
_web_current = _make_web_fixture("web_current.html")
_web_actions_list = _make_web_fixture("web_actions_list.html")
_web_item_lists = _make_web_fixture("web_item_lists.html")
_web_landmarks = _make_web_fixture("web_landmarks.html")
_web_app_nested_documents = _make_web_fixture("web_app_nested_documents.html")
_web_aria_application = _make_web_fixture("web_aria_application.html")
_web_aria_document = _make_web_fixture("web_aria_document.html")
_web_dpub = _make_web_fixture("web_dpub.html")
_web_iframes = _make_web_fixture("web_iframes.html")
_web_inline_landmarks = _make_web_fixture("web_inline_landmarks.html")
_web_inline_list = _make_web_fixture("web_inline_list.html")
_web_inline_list_wrap = _make_web_fixture("web_inline_list_wrap.html")
_web_nested_headings = _make_web_fixture("web_nested_headings.html")
_web_nested_blockquotes = _make_web_fixture("web_nested_blockquotes.html")
_web_say_all_details = _make_web_fixture("web_say_all_details.html")
_web_say_all_expansion = _make_web_fixture("web_say_all_expansion.html")
_web_say_all_focus_replacement = _make_web_fixture("web_say_all_focus_replacement.html")
_web_say_all_repeated = _make_web_fixture("web_say_all_repeated.html")
_web_say_all_wrapped_text = _make_web_fixture("web_say_all_wrapped_text.html")
_web_nested_link_text = _make_web_fixture("web_nested_link_text.html")
_web_multi_line_content = _make_web_fixture("web_multi_line_content.html")
_web_label_inference = _make_web_fixture("web_label_inference.html")
_web_table_label_inference = _make_web_fixture("web_table_label_inference.html")
_web_structural_navigation = _make_web_fixture("web_structural_navigation.html")
_web_native_text_selection = _make_web_fixture(
    "web_structural_navigation.html",
    caret_browsing=True,
    name="web_native_text_selection",
    scope="function",
)
_web_headings = _make_web_fixture("web_headings.html")
_web_large_headings = _make_web_fixture("web_large_headings.html")
_web_large_paragraphs = _make_web_fixture("web_large_paragraphs.html")
_web_field_states = _make_web_fixture("web_field_states.html")
_web_flat_review = _make_web_fixture("web_flat_review.html")
_web_flat_review_shrink = _make_web_fixture("web_flat_review_shrink.html")
_web_wrapping_text = _make_web_fixture("web_wrapping_text.html")
_web_lists = _make_web_fixture("web_lists.html")
_web_mixed_lists = _make_web_fixture("web_mixed_lists.html")
_web_sister_projects = _make_web_fixture("web_sister_projects.html")
_web_sister_projects_2 = _make_web_fixture("web_sister_projects_2.html")
_web_weird_headings = _make_web_fixture("web_weird_headings.html")
_web_progress_updates = _make_web_fixture("web_progress_updates.html")
_web_range_widgets = _make_web_fixture("web_range_widgets.html")
_web_text_attributes = _make_web_fixture("web_text_attributes.html")
_web_tree = _make_web_fixture("web_tree.html")
_web_widget_boundaries = _make_web_fixture("web_widget_boundaries.html")
_web_tri_state_checkbox = _make_web_fixture("web_tri_state_checkbox.html")
_web_live_regions = _make_web_fixture("web_live_regions.html")
_web_dialogs = _make_web_fixture("web_dialogs.html")
_web_aria_spinbutton = _make_web_fixture("web_aria_spinbutton.html")
_web_autocomplete = _make_web_fixture("web_autocomplete.html")
_web_autocomplete_inline = _make_web_fixture("web_autocomplete_inline.html")
_web_dynamic_content = _make_web_fixture("web_dynamic_content.html")
_web_focus_after_removal = _make_web_fixture("web_focus_after_removal.html")
_web_focus_mutations = _make_web_fixture("web_focus_mutations.html")
_web_removed_child_recovery = _make_web_fixture("web_removed_child_recovery.html", scope="function")
_web_routing_keys = _make_web_fixture("web_routing_keys.html", scope="function")
_web_hidden_content = _make_web_fixture("web_hidden_content.html")
_web_document_switch = _make_web_fixture("web_document_switch.html")
_web_mixed_line_heights = _make_web_fixture("web_mixed_line_heights.html")
_web_pain_slider = _make_web_fixture("web_pain_slider.html")
_web_pain_slider_no_valuenow = _make_web_fixture("web_pain_slider_no_valuenow.html")
_web_redundant_content = _make_web_fixture("web_redundant_content.html")
_web_editing = _make_web_fixture("web_editing.html")
_web_editable_boundaries = _make_web_fixture("web_editable_boundaries.html")
_web_editable_embedded = _make_web_fixture("web_editable_embedded.html")
_web_editable_embedded_selection = _make_web_fixture("web_editable_embedded_selection.html")
_web_editable_focus = _make_web_fixture("web_editable_focus.html")
_web_contenteditable_replacement = _make_web_fixture("web_contenteditable_replacement.html")
_web_contenteditable_replacement_button = _make_web_fixture(
    "web_contenteditable_replacement_button.html"
)
_web_emoji_offset_skew = _make_web_fixture("web_emoji_offset_skew.html")
_web_long_line = _make_web_fixture("web_long_line.html")
_web_math = _make_web_fixture("web_math.html")
_web_math_document_edges = _make_web_fixture("web_math_document_edges.html")
_web_buttons = _make_web_fixture("web_buttons.html")
_web_temporary_aria_hidden = _make_web_fixture("web_temporary_aria_hidden.html")
_web_menu_button = _make_web_fixture("web_menu_button.html")
# Firefox disables native context menus in kiosk mode.
_web_context_menu = _make_web_fixture(
    "web_menu_button.html", name="web_context_menu", firefox_kiosk=False
)
_web_menubar = _make_web_fixture("web_menubar.html")
_web_missing_cells = _make_web_fixture("web_missing_cells.html")
_web_sortable_table = _make_web_fixture("web_sortable_table.html")
_web_page_up_down = _make_web_fixture("web_page_up_down.html", caret_browsing=True)
_web_image_descendants = _make_web_fixture("web_image_descendants.html", caret_browsing=True)
_web_image_link = _make_web_fixture("web_image_link.html")
_web_images = _make_web_fixture("web_images.html")
_web_uppercase = _make_web_fixture("web_uppercase.html")
_web_useless_images = _make_web_fixture("web_useless_images.html")
_web_offscreen_labels = _make_web_fixture("web_offscreen_labels.html")
_web_option_removal = _make_web_fixture("web_option_removal.html")
_web_alert = _make_web_fixture("web_alert.html")
_web_labelled_braille = _make_web_fixture("web_labelled_braille.html")
_web_contracted_braille = _make_web_fixture("web_contracted_braille.html", caret_browsing=True)
_web_custom_wrappers = _make_web_fixture("web_custom_wrappers.html")
_web_emoji_links = _make_web_fixture("web_emoji_links.html")
_web_attribute_mask = _make_web_fixture("web_attribute_mask.html", caret_browsing=True)
_web_region_headings = _make_web_fixture("web_region_headings.html")
_web_data_grid = _make_web_fixture("web_data_grid.html")
_web_feed = _make_web_fixture("web_feed.html")
_web_selection = _make_web_fixture("web_selection.html", caret_browsing=True)
_web_switch = _make_web_fixture("web_switch.html")
_web_accordion = _make_web_fixture("web_accordion.html")
_web_disclosure = _make_web_fixture("web_disclosure.html")
_web_toolbar = _make_web_fixture("web_toolbar.html")
_web_listbox = _make_web_fixture("web_listbox.html")
_web_tabs = _make_web_fixture("web_tabs.html")
_web_treegrid = _make_web_fixture("web_treegrid.html")
_web_multithumb_slider = _make_web_fixture("web_multithumb_slider.html")
_web_window_splitter = _make_web_fixture("web_window_splitter.html")
