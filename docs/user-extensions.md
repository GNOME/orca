# User Extensions

[TOC]

## Status

This feature is early and experimental. The following are still pending:

- Stable convenience functions for creating non-preferences user-extension UI.
- Utilities to facilitate user-extension-driven navigation (setting the caret, updating focus, etc.)
- Fixing bugs and improving the API based on user feedback.

## Overview

User extensions allow you to add custom commands and features to Orca.

Extensions live in `~/.local/share/orca/extensions/`. Orca supports both
single-file extensions and package extensions:

```text
~/.local/share/orca/extensions/hello_world.py
~/.local/share/orca/extensions/reverse_words/__init__.py
```

Each `.py` file or package directory with an `__init__.py` file that contains an
`Extension` subclass is a potential extension.

## Extension Catalogs and Stores

User extensions are an advanced customization mechanism. The Orca project does
not maintain an official extension store because user extensions may have broad
access to user data and system interaction, and the project does not have the
resources or infrastructure to audit, sandbox, continuously monitor, and revoke
unsafe extensions.

Community members may maintain third-party lists, catalogs, or stores, but
those are not official Orca resources and should not imply endorsement or
security review by the Orca project.

## Approving Extensions

For security, extensions must be approved by the user before Orca will load
them. When Orca discovers an unapproved extension, it logs the extension's
SHA256 hash.

Use the User Extensions page in Orca's Preferences window to approve,
re-approve, revoke, or delete user extensions. The page computes the
extension's SHA256 hash and persists the approval in dconf. Approving or
revoking an extension applies to all profiles. When deleting an
extension, it removes the extension file or package directory from the user
extensions folder and cleans up Orca's approval and disabled-state records for
that extension. This is the recommended way to manage user extensions.

Approval and revocation can also be done via the command line:

```sh
# Approve an extension:
orca --approve-extension my_extension.py
orca --approve-extension my_package

# Revoke approval:
orca --revoke-extension my_extension.py
orca --revoke-extension my_package
```

These commands compute the extension's SHA256 hash and persist the approval in
dconf. For package extensions, Orca computes the hash from the package contents.
Extensions approved from the command line will be loaded on the next Orca
startup.

If the contents of an approved extension change, its hash changes and Orca will
not load it until you re-approve it from the User Extensions preferences page
or the command line. If you delete an extension file or package directory
outside Orca's Preferences window, any existing approval entry remains but has
no effect.

## Disabling Extensions

Use the User Extensions page in Orca's Preferences window to enable or disable
user extensions for the current profile. Profiles inherit the list of disabled
extensions from Default until you change it in that profile. Approving or
revoking an extension applies to all profiles.

User extensions can also be disabled via `dconf`, primarily for testing or
scripting. Note that `dconf write` replaces the entire list:

```sh
# Disable one extension:
dconf write /org/gnome/orca/default/extensions/disabled-extensions \
    "['HelloWorld']"

# Disable multiple extensions:
dconf write /org/gnome/orca/default/extensions/disabled-extensions \
    "['HelloWorld', 'ReverseWords']"

# Re-enable all:
dconf reset /org/gnome/orca/default/extensions/disabled-extensions
```

Disabling a user extension does not revoke its approval.

## Extension Class Basics

### What Extensions Can Use

User extensions should only rely on what this document describes, including
what the examples use. Anything else in Orca, even if it is public, is for
Orca's own use and may change or be removed as Orca's internals change.

Unless otherwise noted, the API described here is available in Orca 51.0 and
later. Each addition lists the version that introduced it. Nothing is
currently deprecated. If something is deprecated or scheduled for removal, this
document will say so.

### Required Class Attributes

- `GROUP_LABEL`: The user-visible label for this extension. It is also used to
  group the extension's commands in Orca's keybindings list.

Optional class attributes:

- `DESCRIPTION`: A short description shown in Orca's User Extensions
  preferences page and extension information dialog.
- `VERSION`: Version string shown in the extension information dialog.
- `AUTHOR`: Author string shown in the extension information dialog.
- `ORGANIZATION`: Organization string shown in the extension information
  dialog.
- `COPYRIGHT`: Copyright holder or notice shown in the extension information
  dialog.
- `WEBSITE`: Website shown in the extension information dialog.

Metadata is read from the extension class without executing the extension.
Simple string constants are supported. The User Extensions page includes an
Info button for each extension that displays this metadata.

## Localization

User extensions can use the same GNU gettext catalog format as Orca. Python's
standard-library `gettext` module provides the runtime support, so localized
extensions do not add an Orca dependency.

Localized extensions must be package extensions. Keeping the catalogs inside
the package ensures Orca includes them in the extension's approval hash. A
catalog change therefore requires re-approval, just like a Python code change.

### Loading Translations

Import `get_translation()` and create the translation before defining the
extension class. The gettext domain is automatically the name of the package
directory:

```python
from orca.extension import Extension, get_translation

_translation = get_translation(__file__)
_ = _translation.gettext
ngettext = _translation.ngettext
pgettext = _translation.pgettext
npgettext = _translation.npgettext


class ExampleExtension(Extension):
    GROUP_LABEL = _("Example Extension")
    DESCRIPTION = _("Demonstrates localized extension strings.")
```

Mark all user-visible extension strings, including command descriptions,
preference labels and choices, validation errors, and presented messages:

```python
description = _("Reports the number of selected items")
message = ngettext("One item selected", "%d items selected", count) % count
label = pgettext("extension preference", "Language")
```

Use stable command names and preference keys as identifiers; do not translate
them. User-entered setting values should normally be left unchanged.

`GROUP_LABEL` and `DESCRIPTION` can use `_()` or `pgettext()` with literal
strings. Orca safely recognizes these forms when showing extension metadata
without executing unapproved extension code. Other metadata such as author,
version, organization, copyright, and website is not localized.

If the catalog or an individual message is missing, gettext returns the source
string. A broken catalog is ignored and reported in Orca's debug output.

### Package Layout

For a package named `example_extension`, use this layout:

```text
~/.local/share/orca/extensions/example_extension/
├── __init__.py
├── po/
│   ├── example_extension.pot
│   └── it.po
└── locale/
    └── it/
        └── LC_MESSAGES/
            └── example_extension.mo
```

The package directory, translation domain, and `.mo` filename must match. In
this example all three use `example_extension`.

The `po/` directory is conventional source material for translators. Orca uses
the compiled `.mo` file in `locale/` at runtime. Keeping both in the package is
recommended so other people can update the translation.

### Creating a Catalog

GNU gettext's command-line tools can extract marked strings, initialize a
translation, and compile it. Run these commands from the package directory,
replacing `it` with the desired locale:

```sh
mkdir -p po locale/it/LC_MESSAGES

xgettext --language=Python --from-code=UTF-8 \
    --keyword=_ \
    --keyword=ngettext:1,2 \
    --keyword=pgettext:1c,2 \
    --keyword=npgettext:1c,2,3 \
    --add-comments=Translators \
    --output=po/example_extension.pot \
    __init__.py

msginit --locale=it \
    --input=po/example_extension.pot \
    --output-file=po/it.po
```

Edit `po/it.po` with a PO editor or text editor. Each `msgid` is the source
string and its `msgstr` is the translation. Then compile it:

```sh
msgfmt --check \
    --output-file=locale/it/LC_MESSAGES/example_extension.mo \
    po/it.po
```

When the Python strings change, run the `xgettext` command above again to
regenerate the template. Then merge it into each existing translation and
compile again:

```sh
msgmerge --update po/it.po po/example_extension.pot

msgfmt --check \
    --output-file=locale/it/LC_MESSAGES/example_extension.mo \
    po/it.po
```

Gettext selects catalogs from the process locale. For example, an extension can
be tested in Italian by starting a separate Orca test session with `LANGUAGE=it`
in its environment.

Translator comments immediately before a marked string can clarify ambiguous
wording. `xgettext` includes comments that begin with `Translators` because of
the `--add-comments=Translators` option above:

```python
# Translators: This command reverses the order of the selected words. For
# example, "one two three" becomes "three two one".
description = _("Reverse")
```

## Commands and Keybindings

### Declaring Commands

Override `_get_commands()` and return a list of `KeyboardCommand` instances.
Orca registers these as your extension's commands. `KeyboardCommand` takes:

- `name`: A stable identifier for the command. Do not translate it. Orca saves
  keybindings the user assigns in preferences under this name, so renaming a
  command loses the user's keybinding.
- `function`: The command function. See [Command Functions](#command-functions).
- `group_label`: Normally `self.GROUP_LABEL`.
- `description`: The user-visible description shown in Orca's keybindings list.
  Mark it for translation. See [Localization](#localization).
- `desktop_keybinding` and `laptop_keybinding`: Optional default keybindings.
  See [Keybindings](#keybindings).

Orca may call `_get_commands()` more than once during a session, such as when
another user extension is enabled, disabled, or reloaded. It should only build
and return the list.

Do not override `set_up_commands()` or `reset_commands()`. Orca uses them to
register and remove your extension's commands.

For complete examples, see
[Example 1](#example-1-commands-controller-api-and-settings) and
[Example 2](#example-2-modal-command-observer).

### Command Functions

Command functions take no arguments (other than `self`) and return `True` when
handled. The base class automatically wraps them to be compatible with Orca's
internal command dispatch.

### Keybindings

If a command has no keybinding, the user can assign one in preferences.

Available modifier masks:

- `keybindings.NO_MODIFIER_MASK`
- `keybindings.ORCA_MODIFIER_MASK` (Insert or Caps Lock, depending on layout)
- `keybindings.SHIFT_MODIFIER_MASK`
- `keybindings.CTRL_MODIFIER_MASK`
- `keybindings.ALT_MODIFIER_MASK`
- `keybindings.ORCA_SHIFT_MODIFIER_MASK`
- `keybindings.ORCA_CTRL_MODIFIER_MASK`

### Multi-Press Keybindings

A keybinding can respond to a key being pressed two or three times in quick
succession through the optional `click_count` argument. The default is `1`.

```python
keybindings.KeyBinding("F9", keybindings.ORCA_MODIFIER_MASK, click_count=2)
```

Each press runs the command bound to that press count. If a key has both a
single-press and a double-press binding, pressing it twice runs the
single-press command on the first press and the double-press command on the
second press. Orca's own commands follow this pattern, e.g. Orca+T presents the
time and Orca+T pressed twice presents the date. Design multi-press commands so
that running the single-press command first is not a problem.

A keybinding with a different `click_count` is a different keybinding. It does
not conflict with a binding that uses the same key and modifiers but a
different press count.

### Keybinding Conflicts

User-extension commands cannot take a keybinding that is already used by an
Orca command. This includes keybindings that users have assigned in Orca's
preferences. If a user-extension command requests a keybinding that conflicts
with a built-in Orca command, Orca registers the extension command but leaves it
unbound.

If two user extensions request the same keybinding, one extension keeps the
binding and the other extension's conflicting command is left unbound. Choose
non-conflicting defaults and let users rebind commands in Orca's preferences
when needed.

The User Extensions information dialog reports this in the Status row as
`Some commands were unbound due to conflicts.` for an approved extension whose
commands lost one or more requested keybindings.

### Monitoring and Consuming Input Events

For security and privacy reasons, user extensions are not permitted to monitor
all input events. In addition, Orca cannot intercept input events for which it
has not registered a key grab. Without the grab, the focused application
receives those events.

For this reason, if your extension needs to consume a key press that is not an
existing Orca command, it must register that key as the keybinding for one of
its commands. Orca will then manage the key grab on behalf of your extension.
Your command will need to perform whatever work is expected because the key
grab, by definition, prevents the key from reaching the focused application.

If an extension needs to temporarily observe or consume existing Orca commands,
use [Modal Input Handling](#modal-input-handling).

## The Controller API

Command extensions can use the remote controller, available as
`self.controller` on the `Extension` base class. The controller provides access
to all of Orca's settings and its commands, both bound and unbound.

Please note: The controller's helper functions whose names end in
`_internal()` are the ones intended for user extensions. Its other public
functions are for Orca's own use.

### `get_version_internal()`

Returns Orca's version and revision (if available) as a string, for example
`"51.beta (rev abc1234)"`.

```python
version = self.controller.get_version_internal()
```

### `get_atspi_version_internal()`

Returns the version of AT-SPI2 Orca is using as a string, for example `"2.56.0"`.

```python
atspi_version = self.controller.get_atspi_version_internal()
```

### `present_message_internal(message)`

Presents a message using Orca's normal message presentation. This can include
speech and a braille flash message, depending on the user's settings.

```python
self.controller.present_message_internal("Text to speak and braille")
```

### `speak_message_internal(message)`

Speaks a message.

```python
self.controller.speak_message_internal("Text to speak")
```

### `display_message_internal(message, persistent=False)`

Displays a plain text, non-interactive message in braille.

```python
self.controller.display_message_internal("Text to display in braille")
```

Set `persistent=True` when the message should remain until it is interrupted or
replaced, such as when the user navigates to new content, Orca updates the
braille display, or the extension displays another string.

```python
self.controller.display_message_internal("Persistent braille text", persistent=True)
```

### `present_pretranslated_braille_internal(cells)` (Added in Orca 52.0)

Pass a single line of pretranslated braille as text produced by liblouis or
another translator, or as Unicode braille. Orca passes the characters to
BRLTTY without applying the user's contraction table.

```python
# Display "hello" in Unicode braille.
self.controller.present_pretranslated_braille_internal("\u2813\u2811\u2807\u2807\u2815")
```

```python
import louis

# Display "knowledge is good" in US English Grade 2 braille.
cells = louis.translateString(["en-us-g2.ctb"], "knowledge is good")
self.controller.present_pretranslated_braille_internal(cells)
```

The line has no cursor or routing target. It stays on the display until the
next braille update. For ordinary text, use `display_message_internal()`.

### `play_sound_file_internal(path, interrupt=True, volume=1.0)` (`volume` Added in Orca 51.2)

Plays the sound file at `path`. The path must name an existing file.

```python
self.controller.play_sound_file_internal("/home/me/sounds/ding.ogg")
self.controller.play_sound_file_internal("/home/me/sounds/ding.ogg", volume=0.5)
```

Set `interrupt=False` to play the file without first interrupting any sound
already being played.

The file plays at the volume set in Orca's sound preferences. In Orca 51.1 and
earlier, it played at full volume. `volume` is a fraction of the user's sound
volume and is clamped between `0.0` and `1.0`, so `volume=0.5` plays the file at
half of the user's sound volume. To get the current sound volume, use
`get_value_internal("SoundPresenter", "SoundVolume")`.

### `play_tone_internal(duration, frequency, volume=1.0, wave="sine", interrupt=True)`

Plays a generated tone. `duration` is in seconds, `frequency` is in Hz, and
`volume` is clamped between `0.0` and `1.0`.

```python
self.controller.play_tone_internal(0.2, 440)
self.controller.play_tone_internal(0.5, 880, volume=0.5, wave="triangle")
```

Supported wave names are `sine`, `square`, `saw`, `triangle`, `silence`,
`white-noise`, and `pink-noise`.

### `get_active_window_internal()`

Returns the accessible object Orca currently believes to be the active window.

Note: This is deliberately read-only. Extensions should not attempt to manipulate
this value through calls to code within Orca because that can have unwanted side
effects on Orca's script management, event management, settings management, key
grab management, etc.

```python
window = self.controller.get_active_window_internal()
```

### `get_current_object_internal()`

Returns the accessible object Orca currently treats as the current/focused object.

Note: This is deliberately read-only. Extensions should not attempt to manipulate
this value through calls to code within Orca because that can have unwanted side
effects on Orca's script management, event management, settings management, key
grab management, etc. Utilities will be put into place to facilitate navigation
driven by user extensions.

```python
obj = self.controller.get_current_object_internal()
```

### `set_clipboard_text_internal(text)` - Unsupported

Attempts to set the clipboard contents to `text`. May or may not succeed.

This support is more likely to work in GTK-based Wayland desktop environments if
GPaste is installed. In KDE Orca attempts to use Klipper.

The reason this is unsupported is that Wayland's privacy and security restrictions
limit what Orca can place in the clipboard when the user is not in an Orca window.
Orca is also unable to prevent the application being used with Orca from modifying
those contents. These things are beyond Orca's control.

The most reliable way to ensure something can be successfully added to, and persisted
in, the clipboard is to provide an actual window with the desired contents. This is
the approach used in Orca's features to display Orca's speech history and to display
the current flat-review contents.

```python
self.controller.set_clipboard_text_internal("Text to copy")
```

### `append_clipboard_text_internal(text, separator="\n")` - Unsupported

Attempts to append `text` to the clipboard contents, separated from the existing
contents by `separator`. May or may not succeed.

Please see the note above regarding why this function is available, but unsupported.

```python
self.controller.append_clipboard_text_internal("Text to append")
```

### `execute_command_internal(module_name, command_name)`

Executes a command registered by an Orca module. The module and command names
correspond to those listed in
[remote-controller-commands.md](remote-controller-commands.md).

```python
self.controller.execute_command_internal("SpeechManager", "DecreaseRate")
self.controller.execute_command_internal("SpeechManager", "ToggleSpeech")
self.controller.execute_command_internal("WhereAmIPresenter", "WhereAmIBasic")
self.controller.execute_command_internal("StructuralNavigator", "NextHeading")
```

### Pointer and Click Commands - Unsupported

Some Orca commands attempt to move the mouse pointer or perform mouse clicks.
Extensions can invoke those commands with `execute_command_internal()`, for example:

```python
self.controller.execute_command_internal("MousePresenter", "RoutePointerToItem")
self.controller.execute_command_internal("MousePresenter", "LeftClickItem")
self.controller.execute_command_internal("MousePresenter", "RightClickItem")
```

These commands operate on Orca's current item. In focus-tracking mode, that is
normally the current/focused object. If flat review is active, the commands operate
on the current flat-review location instead.

This functionality is available, but unsupported for user extensions. Orca's
click commands first try click-like accessible actions. When that succeeds, the
application or toolkit performs the action, which is more likely to work across
display servers and can also work when an object is scrolled off screen. The
fragile part is the fallback to synthesized mouse events when no suitable
accessible action is available.

Synthesized pointer movement and mouse clicks depend on display-server support.
On Wayland, Orca cannot synthesize global mouse movement or clicks. Routing the
pointer is therefore not expected to work on Wayland, and click commands only
work when Orca can perform an accessible action instead.

On X11, synthesized mouse events generally work, but Orca chooses the click
location based on the bounding box reported through AT-SPI. If the object is not
actually at that reported location, for instance because of toolkit bugs,
application bugs, or display scaling, Orca does not know that and the click can
happen in the wrong place. This is beyond Orca's control.

### `get_value_internal(module_name, property_name)`

Reads a runtime value from an Orca module. The property names correspond to the
getter names in [remote-controller-commands.md](remote-controller-commands.md).

```python
rate = self.controller.get_value_internal("SpeechManager", "Rate")
pitch = self.controller.get_value_internal("SpeechManager", "Pitch")
volume = self.controller.get_value_internal("SpeechManager", "Volume")
voice = self.controller.get_value_internal("SpeechManager", "CurrentVoice")
synth = self.controller.get_value_internal("SpeechManager", "CurrentSynthesizer")
muted = self.controller.get_value_internal("SpeechManager", "SpeechIsMuted")
layout = self.controller.get_value_internal("CommandManager", "KeyboardLayoutIsDesktop")
```

### `set_value_internal(module_name, property_name, value)`

Sets a runtime value on an Orca module. The property names follow the same
convention as `get_value_internal`:

```python
self.controller.set_value_internal("SpeechManager", "Rate", 50)
self.controller.set_value_internal("SpeechManager", "Pitch", 5.0)
self.controller.set_value_internal("SpeechManager", "Volume", 8.0)
```

## Extension Settings

User extensions can store simple settings using `self.settings`. This is the
supported API for extension settings; extensions should not use Orca's
`gsettings_registry` module directly. Settings belong to the extension that
creates them and are stored in Orca's active profile.

Supported setting values are booleans, integers, floats, strings, lists of
strings, and dictionaries whose keys are strings and whose values are booleans,
integers, floats, or strings. Setting keys must be simple names containing only
letters, numbers, underscores, hyphens, or periods.

Use `get()` when deciding what your extension should do. Always pass a default
unless `None` is meaningful for that setting:

```python
scope = self.settings.get("scope", default="objects")
```

Extension settings do not have registered per-key defaults. If a stored value
does not exist, `get()` returns the default passed by the caller, or `None` if no
default is provided.

Use `set()` and `reset()` from extension code when the extension needs to change
its own settings:

```python
self.settings.set("scope", "both")
self.settings.reset("scope")
```

`reset()` removes the stored value; it does not write the default.

### Preferences UI

Generated preferences dialogs are the supported way for extensions to expose
settings in Orca's Preferences window. The generated dialog can be opened by
pressing the settings button for the selected extension on the User Extensions
page. Pressing OK in that dialog stages the changes in Orca's Preferences
window. The changes are saved to dconf when the user applies or saves the main
preferences.

Extensions are not prevented from creating their own dialogs. Extensions that
do create their own dialogs are responsible for the dialog's behavior,
accessibility, theming, staging settings until the user applies or saves the
main preferences, writing settings to the correct dconf location, and future
compatibility. If Orca's generated dialogs lack a feature your extension needs,
please file a bug so the missing feature can be considered for generated-dialog
support.

The UI helpers in Orca's source tree, such as `orca_gui_helpers.py` and
`preferences_grid_base.py`, are internal implementation details even when a
method or function is public. They may change as Orca's own UI changes.

#### Declaring Preferences

Extensions that want to show settings in Orca's generated dialog should
override `get_preferences()` and return a list of `ExtensionPreference`
instances:

```python
from orca.extension import ExtensionPreference


def get_preferences(self) -> list[ExtensionPreference]:
    return [
        ExtensionPreference.string(
            "greeting-message",
            "Greeting message",
            "Hello, world!",
        ),
        ExtensionPreference.integer("slow-rate", "Slow rate", 20, 0, 100),
    ]
```

The preference key must match the key used with `self.settings.get()`. If the
user sets a preference back to its declared default, Orca removes the stored
value so the extension falls back to the default passed to `get()`.

#### Supported Controls

Generated dialogs currently support these preference types:

- `info`: informational text box. Info entries are not stored as settings.
- `boolean`: switch.
- `string`: text entry.
- `path`: text entry with a Browse button. Path preferences open a file
  chooser by default. Pass `directory=True` to open a folder chooser instead.
- `color`: color button. Color preferences are stored as hex strings such as
  `#ffffff`.
- `integer`: spin button.
- `float`: slider.
- `enum`: combo box.
- `string_list`: editable list rows. String-list preferences can include an
  optional item validator and error message for values that need
  extension-specific validation.
- `dictionary`: editable list rows with two fields per item. Dictionary
  preferences can include custom field labels, validators, and error messages.
  The generated dialog edits dictionary values as strings.

```python
# Message only; not stored as a setting.
ExtensionPreference.info("This extension changes what Orca speaks.")

# key, label, default
ExtensionPreference.boolean("enabled", "Enabled", True)
ExtensionPreference.string("message", "Message", "Hello")
ExtensionPreference.color("foreground-color", "Foreground color", "#000000")

# key, label, default, and whether the chooser selects a directory
ExtensionPreference.path("folder", "Folder", "~/orca-output", directory=True)

# key, label, default, minimum, maximum
ExtensionPreference.integer("rate", "Rate", 50, 0, 100)
ExtensionPreference.floating("volume", "Volume", 5.0, 0.0, 10.0)

# key, label, choices, default
ExtensionPreference.enum(
    "scope",
    "Scope",
    (("objects", "Objects"), ("messages", "Messages"), ("both", "Both")),
    "objects",
)

# key, label, default list, optional item validator and error message
ExtensionPreference.string_list(
    "applications",
    "Applications",
    ["gnome-shell"],
    item_validator=self._is_application_name,
    item_error="Enter one application name.",
)

# key, label, default dictionary, labels and validators for item fields
ExtensionPreference.dictionary(
    "word-replacements",
    "Word replacements",
    {"orca": "screen reader"},
    key_label="Word",
    value_label="Replacement",
    key_validator=self._is_word,
    value_validator=self._is_replacement,
    key_error="Enter one word.",
    value_error="Enter replacement text.",
)
```

### Testing Settings With dconf

Extension authors may find it useful to test settings with `dconf`. Orca stores
each user extension's settings in its own path:

```sh
dconf read /org/gnome/orca/default/extensions/hello-world/settings
```

When using `dconf write`, include any existing values for that extension that
you want to keep. The command replaces the settings dictionary for the extension
path being written.

For example, to test
[Example 1](#example-1-commands-controller-api-and-settings) with alternative
messages and rates:

```sh
dconf write /org/gnome/orca/default/extensions/hello-world/settings \
    "{'greeting-message': <'Very slow hello'>, "\
    "'goodbye-message': <'Very fast goodbye'>, "\
    "'slow-rate': <5>, 'fast-rate': <90>}"
```

And to test [Example 3](#example-3-speech-output-hook) with messages only and
one word replacement:

```sh
dconf write /org/gnome/orca/default/extensions/reverse-words/settings \
    "{'scope': <'messages'>, 'word-replacements': <{'screen': <'display'>}>}"
```

Because message speech has no accessible object, application filters are not
relevant when `scope` is `"messages"` and can thus be left out.

To reset an extension's settings:

```sh
dconf reset /org/gnome/orca/default/extensions/reverse-words/settings
```

For a complete extension using class metadata, commands, keybindings, the
controller API, and settings, see
[Example 1](#example-1-commands-controller-api-and-settings).

## Hooks and Observers

### Enabled and Disabled Hooks

Override `on_enabled()` and `on_disabled()` to respond when an extension
becomes active or inactive because of an action on the User Extensions
preferences page:

```python
def on_enabled(self) -> None:
    self.controller.present_message_internal(_("Example extension enabled."))


def on_disabled(self) -> None:
    self.controller.present_message_internal(_("Example extension disabled."))
```

Changing an extension from the preferences page reloads only that extension.
Once Orca is ready, it calls `on_disabled()` before unloading the current
instance and `on_enabled()` after activating its replacement. Other extensions
remain loaded and do not receive either hook. Orca rechecks user-extension
commands and keybinding conflicts without replacing those unrelated instances.

An extension that is newly enabled or approved receives `on_enabled()`. An
active extension that is disabled, revoked, or deleted receives
`on_disabled()`. The same is true when switching to a profile in which the
extension is enabled or disabled. Approval and the saved enabled state are
separate, so re-approving an extension restores that state. A disabled extension
remains unloaded and receives neither hook.

These hooks are not called during startup or shutdown. Use `on_ready()` for
startup initialization and `on_shutdown()` for exit cleanup.

Enabled and disabled hooks run synchronously on Orca's main thread and must
return quickly. If a hook raises an exception, Orca logs it and completes the
state change.

### Ready Hook

Override `on_ready()` if your extension needs to wait until Orca is ready for
normal operation before doing one-time startup work:

```python
def on_ready(self) -> None:
    self.controller.present_message_internal(_("Example extension is ready."))
```

During startup, Orca calls the hook once on each extension instance loaded at
that time, after its presenters, remote controller, accessibility services,
commands, and initial focus tracking are ready. The startup message has already
been presented, so the hook can use the controller API to present its own
messages. Disabled and unapproved extensions are not loaded and do not receive
the notification.

Ready hooks run synchronously on Orca's main thread and must return quickly. A
hook should not perform slow file, service, or network operations itself. If a
hook raises an exception, Orca logs it and continues notifying the other
extensions.

`on_ready()` is a startup hook. Reloading extensions during an Orca session
does not call it again; a newly enabled extension receives it the next time
Orca starts.

### Shutdown Hook

Override `on_shutdown()` if your extension needs to clean up when Orca exits:

```python
def on_shutdown(self) -> None:
    self._stop_background_worker()
```

Shutdown hooks must return quickly. Orca starts all loaded user-extension
shutdown hooks, waits up to half a second total for them to finish, then
continues shutting down so an extension cannot block shutdown.

Shutdown hooks should only do local cleanup, such as stopping background workers
or closing files. They should not present messages, invoke speech or braille
commands, start services, or do network work. Orca has already presented
"Screen reader off" before calling these hooks and is in the process of shutting
down.

### Modal Input Handling

Extensions can temporarily observe command input events for which Orca has a key
grab by becoming Orca's modal input handler. This is useful when an extension
has a mode in which it needs to observe, consume, or pass through Orca commands
before they are executed.

As described in
[Monitoring and Consuming Input Events](#monitoring-and-consuming-input-events),
Orca does not permit user extensions to monitor all input events. Modal input
handlers in user extensions are only called for input events that match an Orca
command.

User extensions must not grab the keyboard. Keyboard grabs are difficult to get
right and can prevent the user from controlling their session. Instead, register
normal commands for keys your extension needs. Use modal input handling only for
events bound to another Orca command that your extension temporarily needs to
override.

If a modal input handler is active, when Orca receives an input event for which
there is a key grab and a matching Orca command, Orca calls two methods on the
handler:

- `will_handle_event(script, event, command)`: Return `True` to claim the
  event, or `False` to leave it to Orca's normal event processing. The
  `command` argument is the Orca command matched to the event.
- `handle_event(script, event, command)`: Handle an event that was claimed by
  `will_handle_event()`.

Only one modal input handler can be active at a time. User extension modal
handlers cannot replace another active modal handler. Orca's own modal handlers
can replace a user extension modal handler when needed, for instance when an
Orca command starts a built-in modal feature. When your mode starts, call
`command_manager.get_manager().set_modal_handler(self)`. If it returns `False`,
another modal handler is active and your extension should not enter its mode.
When your mode ends, call `clear_modal_handler(self)`. Orca only clears the
handler if it still belongs to your extension.

To pass a command through after observing it, call `command.execute(script,
event)`. To consume a command, return `True` without executing the command.

For a complete extension using modal input handling, see
[Example 2](#example-2-modal-command-observer).

### Spoken Role Hook (Added in Orca 52.beta)

Override `on_spoken_role(role)` to change how Orca speaks an object's role.

The hook receives a `SpokenRole` from `orca.extension` with these fields.

- `obj` is the accessible object whose role Orca is presenting.
- `role_id` is Orca's internal identifier for the role being presented.
  This role can differ from the object's AT-SPI role. `role_id` can be
  `None` when the application supplies the role description.
- `text` is the complete text Orca would speak for the role.
- `is_ancestor` indicates whether Orca is presenting ancestor context.
- `mode` is the current `ActivePresentationMode`, or `None` if no mode is active.
  The Region Changed Hook section lists the modes.

For `role-heading-level`, the hook receives a `SpokenHeading` from
`orca.extension`. This subclass of `SpokenRole` adds a `level` field
with the numeric heading level.

Return `None` to keep the current text, a string to replace it, or `""` to
silence the entire role.

Orca calls the hook in extension load order while generating speech, before
`on_speech_output()`. Each extension receives the previous extension's
replacement. Silencing the role stops further role hooks for that role.
If a hook raises an exception or returns an invalid value, Orca keeps the
current text and continues.

### Speech Output Hooks

Extensions can observe, replace, or consume speech immediately before Orca sends
it to the active speech provider. This enables features such as translating
Orca's generated speech, or routing speech through a provider that Orca does not
support directly.

Override `on_speech_output(output)` in your extension. It receives a
`SpeechOutput` instance with:

- `text`: The text Orca is about to speak.
- `obj`: The accessible object associated with the speech, or `None` for
  messages and other speech that is not tied to an accessible object.

When `obj` is not `None`, extensions can use standard AT-SPI calls on it to
determine the application, role, state, attributes, and other details that might
be relevant to whether they wish to modify or consume the speech.

Return `None` to observe without changing speech. Return
`SpeechOutputResult.replace(text)` to replace what Orca will speak. Return
`SpeechOutputResult.consume_output()` if the extension has handled the speech
itself and Orca should not send it to its configured speech provider.

Speech hooks are called in extension load order. Replacements are chained, so
later hooks receive the text returned by earlier hooks. If an extension consumes
the output, hook processing stops and that extension owns the speech. Orca does
not try to coordinate multiple consumers yet; the current model keeps ownership
simple until there is a compelling use case for more orchestration.

Speech hooks are latency-sensitive. Slow work, including network calls to AI or
translation services, can make Orca feel unresponsive. If your extension needs
to do slow work, consider consuming the output and speaking asynchronously
through your own provider.

Speech hooks can receive anything Orca is about to speak, including typed text,
document contents, chat messages, and notifications. Only approve extensions
you trust.

For a complete extension using speech output hooks, see
[Example 3](#example-3-speech-output-hook).

### Braille Output Hooks

Extensions can observe, replace, or consume braille immediately before Orca
displays generated braille. Override `on_braille_output(output)` in your
extension. It receives a `BrailleOutput` instance with:

- `regions`: The tuple of braille regions Orca is about to display.
- `focused_region`: The region that has focus, or `None`.

Return `None` to observe without changing braille. Return
`BrailleOutputResult.consume_output()` if the extension has handled the braille
itself. Return `BrailleOutputResult.replace(text)` to replace Orca's generated
braille with a single flat, non-interactive string.

Braille regions include the information and accessible objects Orca needs for
positioning the caret in text, synthesizing clicks on objects, displaying link,
selection, and text-attribute indicators, and supporting panning. Those pieces
are tightly coupled to the region objects and to Orca's braille line model. For
that reason, Orca does not provide an API for extensions to return modified
regions.

### Region Changed Hook (Added in Orca 51.2)

Override `on_region_changed(change)` to be told when Orca moves to a new object,
or to a new range of text within an object. This is useful for extensions that
need to follow where the user is, such as a magnifier or a highlighter. The hook
receives a `RegionChange` instance with:

- `obj`: The accessible object Orca moved to, or `None`.
- `start_offset` and `end_offset`: The range of text within `obj`. When Orca
  moved to a position rather than a range, both offsets are the same. When Orca
  moved to the object as a whole, both are `0`.
- `mode`: What caused the move, as an `ActivePresentationMode`. Import it from
  `orca.extension` along with `Extension` and `RegionChange`.

| `mode` | Cause |
| --- | --- |
| `ActivePresentationMode.CARET_NAVIGATOR` | Orca's caret navigation moved the caret. |
| `ActivePresentationMode.CARET_TRACKING` | The caret moved in the application. |
| `ActivePresentationMode.FLAT_REVIEW` | Flat review moved. |
| `ActivePresentationMode.FOCUS_TRACKING` | Focus changed. |
| `ActivePresentationMode.MATH_NAVIGATOR` | Math navigation moved. |
| `ActivePresentationMode.MOUSE_REVIEW` | Mouse review moved to the object under the pointer. |
| `ActivePresentationMode.OBJECT_NAVIGATOR` | Object navigation moved. |
| `ActivePresentationMode.SAY_ALL` | Say All moved to the next part of the document. |
| `ActivePresentationMode.STRUCTURAL_NAVIGATOR` | Structural navigation moved, for instance to the next heading. |
| `ActivePresentationMode.TABLE_NAVIGATOR` | Table navigation moved. |

Orca calls the hook before it presents the new location. The exception is Say
All, where the hook is called as each part is spoken. The hook can also be
called when Orca moves without presenting anything.

Region changed hooks run synchronously on Orca's main thread and must return
quickly. They are called in extension load order. If a hook raises an exception,
Orca logs it and continues notifying the other extensions.

## Examples

To keep them short, these examples do not mark user-visible strings for
translation. See [Localization](#localization).

### Example 1: Commands, Controller API, and Settings

This example demonstrates class metadata, command functions, keybindings,
controller API calls, and extension settings.

```python
"""Example extension demonstrating custom Orca commands."""

from orca import keybindings
from orca.command import Command, KeyboardCommand
from orca.extension import Extension, ExtensionPreference


class HelloWorld(Extension):
    """Example extension with greeting and voice-info commands."""

    GROUP_LABEL = "Hello World"
    DESCRIPTION = "Adds greeting and voice-info commands."
    VERSION = "1.0"
    AUTHOR = "Extension Author"
    ORGANIZATION = "Example, Inc."
    COPYRIGHT = "2026 Example, Inc."
    WEBSITE = "https://example.com/hello-world"

    def _get_greeting_message(self) -> str:
        return self.settings.get("greeting-message", default="Hello, world!")

    def _get_goodbye_message(self) -> str:
        return self.settings.get("goodbye-message", default="Goodbye, world!")

    def _get_slow_rate(self) -> int:
        return self.settings.get("slow-rate", default=20)

    def _get_fast_rate(self) -> int:
        return self.settings.get("fast-rate", default=90)

    def get_preferences(self) -> list[ExtensionPreference]:
        return [
            ExtensionPreference.string(
                "greeting-message",
                "Greeting message",
                "Hello, world!",
            ),
            ExtensionPreference.string(
                "goodbye-message",
                "Goodbye message",
                "Goodbye, world!",
            ),
            ExtensionPreference.integer("slow-rate", "Slow rate", 20, 0, 100),
            ExtensionPreference.integer("fast-rate", "Fast rate", 90, 0, 100),
        ]

    def _get_commands(self) -> list[Command]:
        return [
            KeyboardCommand(
                "say_hello_slowly",
                self.say_hello_slowly,
                self.GROUP_LABEL,
                "Says hello slowly",
                desktop_keybinding=keybindings.KeyBinding(
                    "F9",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
                laptop_keybinding=keybindings.KeyBinding(
                    "F9",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
            ),
            KeyboardCommand(
                "say_goodbye_fast",
                self.say_goodbye_fast,
                self.GROUP_LABEL,
                "Says goodbye fast",
                desktop_keybinding=keybindings.KeyBinding(
                    "F10",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
                laptop_keybinding=keybindings.KeyBinding(
                    "F10",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
            ),
            KeyboardCommand(
                "get_voice_settings",
                self.get_voice_settings,
                self.GROUP_LABEL,
                "Reports current voice settings",
                desktop_keybinding=keybindings.KeyBinding(
                    "F8",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
                laptop_keybinding=keybindings.KeyBinding(
                    "F8",
                    keybindings.ORCA_MODIFIER_MASK,
                ),
            ),
        ]

    def say_hello_slowly(self):
        """Decreases the speech rate, says hello, then restores it."""

        original_rate = self.controller.get_value_internal("SpeechManager", "Rate")
        self.controller.set_value_internal("SpeechManager", "Rate", self._get_slow_rate())
        self.controller.present_message_internal(self._get_greeting_message())
        self.controller.set_value_internal("SpeechManager", "Rate", original_rate)
        return True

    def say_goodbye_fast(self):
        """Increases the speech rate, says goodbye, then restores it."""

        original_rate = self.controller.get_value_internal("SpeechManager", "Rate")
        self.controller.set_value_internal("SpeechManager", "Rate", self._get_fast_rate())
        self.controller.present_message_internal(self._get_goodbye_message())
        self.controller.set_value_internal("SpeechManager", "Rate", original_rate)
        return True

    def get_voice_settings(self):
        """Reports the current voice settings."""

        rate = self.controller.get_value_internal("SpeechManager", "Rate")
        volume = self.controller.get_value_internal("SpeechManager", "Volume")
        pitch = self.controller.get_value_internal("SpeechManager", "Pitch")
        pitch_range = self.controller.get_value_internal(
            "SpeechManager",
            "PitchRange",
        )
        voice = self.controller.get_value_internal(
            "SpeechManager",
            "CurrentVoice",
        )
        synthesizer = self.controller.get_value_internal(
            "SpeechManager",
            "CurrentSynthesizer",
        )

        parts = [
            f"Voice: {voice}",
            f"Synthesizer: {synthesizer}",
            f"Rate: {rate}",
            f"Pitch: {pitch}",
            f"Pitch range: {pitch_range}",
            f"Volume: {volume}",
            f"Greeting message: {self._get_greeting_message()}",
            f"Goodbye message: {self._get_goodbye_message()}",
            f"Slow rate: {self._get_slow_rate()}",
            f"Fast rate: {self._get_fast_rate()}",
        ]
        self.controller.present_message_internal(". ".join(parts))
        return True
```

### Example 2: Modal Command Observer

This example demonstrates modal input handling by observing, passing through,
and consuming Orca commands.

It toggles a modal command observer with Orca+Shift+F2. When enabled, it
consumes Orca+E regardless of the command currently bound to that keystroke. It
presents other commands it sees and then passes them through.

```python
"""Example extension demonstrating modal command observation."""

from orca import command_manager, keybindings
from orca.command import Command, KeyboardCommand
from orca.extension import Extension


class ModalCommandObserver(Extension):
    """Observes and optionally consumes Orca commands while enabled."""

    GROUP_LABEL = "Modal Command Observer"
    DESCRIPTION = "Demonstrates observing, passing through, and consuming commands."
    VERSION = "1.0"
    AUTHOR = "Extension Author"
    ORGANIZATION = "Example, Inc."
    COPYRIGHT = "2026 Example, Inc."
    WEBSITE = "https://example.com/modal-command-observer"

    def __init__(self) -> None:
        self._enabled = False
        super().__init__()

    def _get_commands(self) -> list[Command]:
        return [
            KeyboardCommand(
                "toggle_modal_command_observer",
                self.toggle_observer,
                self.GROUP_LABEL,
                "Toggles modal command observation",
                desktop_keybinding=keybindings.KeyBinding(
                    "F2",
                    keybindings.ORCA_SHIFT_MODIFIER_MASK,
                ),
                laptop_keybinding=keybindings.KeyBinding(
                    "F2",
                    keybindings.ORCA_SHIFT_MODIFIER_MASK,
                ),
            ),
        ]

    def toggle_observer(self) -> bool:
        manager = command_manager.get_manager()

        if not self._enabled:
            if not manager.set_modal_handler(self):
                self.controller.present_message_internal("Another modal input handler is active.")
                return True
            self._enabled = True
            self.controller.present_message_internal("Modal command observer enabled.")
            return True

        manager.clear_modal_handler(self)
        self._enabled = False
        self.controller.present_message_internal("Modal command observer disabled.")
        return True

    def will_handle_event(self, script, event, command=None) -> bool:
        if not self._enabled:
            return False

        if not event.is_pressed_key():
            return False

        if self._is_consumed_event(event):
            return True

        return command.get_name() != "toggle_modal_command_observer"

    def handle_event(self, script, event, command=None) -> bool:
        if self._is_consumed_event(event):
            self.controller.present_message_internal("I am consuming Orca+E.")
            return True

        description = command.get_description() or command.get_name()
        self.controller.present_message_internal(f"I see you want to use {description}. Ok.")
        return command.execute(script, event)

    def _is_consumed_event(self, event) -> bool:
        return keybindings.KeyBinding("e", keybindings.ORCA_MODIFIER_MASK).matches(
            event.id, event.hw_code, event.modifiers
        )
```

### Example 3: Speech Output Hook

This example demonstrates speech output hooks by replacing Orca's generated
speech before it is sent to the active speech provider.

This silly example lets you test the hook locally. It reverses what Orca speaks
based on extension settings. By default it applies to speech associated with
accessible objects, skips messages, and skips gnome-shell. The `scope` setting
can be `"objects"`, `"messages"`, `"both"`, or `"none"`. The
`excluded-applications` setting is a list of application names. The
`word-replacements` setting is a dictionary whose keys are words and whose
values are replacement text to use before reversing the output. Application
filters are only used for speech associated with an accessible object; messages
do not have an object.

Create this as a package extension in
`~/.local/share/orca/extensions/reverse_words/__init__.py`.

```python
"""Example extension that reverses the order of spoken words."""

import re

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi

from orca.extension import (
    Extension,
    ExtensionPreference,
    SpeechOutput,
    SpeechOutputResult,
)


class ReverseWords(Extension):
    """Reverses word order before Orca sends speech to the synthesizer."""

    GROUP_LABEL = "Reverse Words"
    DESCRIPTION = "Reverses spoken word order for testing speech hooks."
    VERSION = "1.0"
    AUTHOR = "Extension Author"
    ORGANIZATION = "Example, Inc."
    COPYRIGHT = "2026 Example, Inc."
    WEBSITE = "https://example.com/reverse-words"

    _APP_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
    _WORD = re.compile(r"^\S+$")

    def get_preferences(self) -> list[ExtensionPreference]:
        return [
            ExtensionPreference.enum(
                "scope",
                "Scope",
                (
                    ("objects", "Objects"),
                    ("messages", "Messages"),
                    ("both", "Objects and messages"),
                    ("none", "None"),
                ),
                "objects",
            ),
            ExtensionPreference.string_list(
                "excluded-applications",
                "Excluded applications",
                ["gnome-shell"],
                item_validator=self._is_application_name,
                item_error="Enter one application name.",
            ),
            ExtensionPreference.dictionary(
                "word-replacements",
                "Word replacements",
                {"hello": "hi"},
                key_label="Word",
                value_label="Replacement",
                key_validator=self._is_word,
                value_validator=self._is_replacement,
                key_error="Enter one word.",
                value_error="Enter replacement text.",
            ),
        ]

    @classmethod
    def _is_application_name(cls, value: str) -> bool:
        return bool(cls._APP_NAME.fullmatch(value))

    @classmethod
    def _is_word(cls, value: str) -> bool:
        return bool(cls._WORD.fullmatch(value))

    @staticmethod
    def _is_replacement(value: str) -> bool:
        return bool(value.strip())

    def _applies_to_message(self) -> bool:
        scope = self.settings.get("scope", default="objects")
        return scope in ("messages", "both")

    def _applies_to_object(self, obj: Atspi.Accessible | None) -> bool:
        if obj is None:
            return False

        scope = self.settings.get("scope", default="objects")
        if scope not in ("objects", "both"):
            return False

        app = Atspi.Accessible.get_application(obj)
        app_name = Atspi.Accessible.get_name(app) if app else ""
        excluded_apps = self.settings.get(
            "excluded-applications",
            default=["gnome-shell"],
        )
        if app_name in excluded_apps:
            return False

        return True

    def _should_process(self, output: SpeechOutput) -> bool:
        if output.obj is None:
            return self._applies_to_message()
        return self._applies_to_object(output.obj)

    def on_speech_output(self, output: SpeechOutput) -> SpeechOutputResult | None:
        if not self._should_process(output):
            return None

        replacements = self.settings.get("word-replacements", default={"hello": "hi"})
        words = [
            str(replacements.get(word, replacements.get(word.lower(), word)))
            for word in output.text.split()
        ]
        if len(words) < 2:
            return None

        return SpeechOutputResult.replace(" ".join(reversed(words)))
```
