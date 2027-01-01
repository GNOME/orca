# Orca
#
# Copyright 2004-2009 Sun Microsystems Inc.
# Copyright 2010-2013 The Orca Team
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

# pylint: disable=too-many-lines

"""Messages which Orca presents in speech and/or braille. These
have been put in their own module so that we can present them in
the correct language when users change the synthesizer language
on the fly without having to reload a bunch of modules."""

from . import presentables
from .orca_i18n import C_, _, ngettext  # pylint: disable=import-error
from .orca_platform import version  # pylint: disable=import-error

# Translators: Orca has a command to report the battery status. This message
# is presented to the user when they use this command but Orca was unable to
# retrieve any information about the battery.
BATTERY_STATUS_UNKNOWN = presentables.Message("battery-status-unknown", _("Battery status unknown"))

# Translators: Orca has a command to report the battery status. This message
# presents the battery level as a percent.
BATTERY_LEVEL = presentables.Message("battery-level", _("Battery: %d%%"), ("percent",))

BATTERY_PLUGGED_IN_TRUE = presentables.Message(
    "battery-plugged-in-true",
    # Translators: Orca has a command to report the battery status. This message
    # presents the plugged-in status to the user.
    C_("Battery", "plugged in"),
)

BATTERY_PLUGGED_IN_FALSE = presentables.Message(
    "battery-plugged-in-false",
    # Translators: Orca has a command to report the battery status. This message
    # presents the plugged-in status to the user.
    C_("Battery", "not plugged in"),
)

# Translators: This is presented when the user has navigated to an empty line.
BLANK = presentables.Message("blank", _("blank"))

# Translators: This refers to font weight.
BOLD = presentables.Message("bold", _("bold"))

# Translators: This indicates a text formatting attribute is no longer applied.
# The string substitution is the localized attribute name (e.g. "bold", "italic").
# See text_attribute_names.py for the localized attribute names.
TEXT_ATTRIBUTE_OFF = presentables.Message("text-attribute-off", _("%s off"), ("attribute",))

TEXT_ATTRIBUTE_CHANGES_OFF = presentables.Message(
    "text-attribute-changes-off",
    # Translators: This is presented when the user cycles the text attribute change
    # announcement mode. In this mode, formatting changes are not announced.
    _("Text attributes: off."),
)

TEXT_ATTRIBUTE_CHANGES_EDITABLE_ONLY = presentables.Message(
    "text-attribute-changes-editable-only",
    # Translators: This is presented when the user cycles the text attribute change
    # announcement mode. In this mode, formatting changes are only announced in
    # editable content.
    _("Text attributes: editable text."),
)

TEXT_ATTRIBUTE_CHANGES_ON = presentables.Message(
    "text-attribute-changes-on",
    # Translators: This is presented when the user cycles the text attribute change
    # announcement mode. In this mode, formatting changes are always announced.
    _("Text attributes: on."),
)

# Translators: Orca has a command which toggles all (other) Orca commands so that
# the associated keystroke can by consumed by the native application. For example,
# if there were an Orca command bound to Alt+Down, normally pressing Alt+Down
# would cause the Orca command to be used. This would mean Alt+Down could not be
# used in editors to move the current line of text down. By temporarily disabling
# Orca commands, Alt+Down would be ignored by Orca and work as expected in the
# editor. This string is what Orca presents to the user when Orca's commands are
# being toggled off.
BYPASS_MODE_ENABLED = presentables.Message("bypass-mode-enabled", _("Orca command keys off."))

# Translators: Orca has a command which toggles all (other) Orca commands so that
# the associated keystroke can by consumed by the native application. For example,
# if there were an Orca command bound to Alt+Down, normally pressing Alt+Down
# would cause the Orca command to be used. This would mean Alt+Down could not be
# used in editors to move the current line of text down. By temporarily disabling
# Orca commands, Alt+Down would be ignored by Orca and work as expected in the
# editor. This string is what Orca presents to the user when Orca's commands are
# being toggled back on.
BYPASS_MODE_DISABLED = presentables.Message("bypass-mode-disabled", _("Orca command keys on."))

CAPITALIZATION_ICON_BRIEF = presentables.Message(
    "capitalization-icon-brief",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the brief/
    # non-verbose output presented in response to the use of an Orca command which
    # makes it possible for users to quickly cycle amongst these alternatives
    # without having to get into a GUI.
    C_("capitalization style", "icon"),
)

CAPITALIZATION_ICON_FULL = presentables.Message(
    "capitalization-icon-full",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the full/verbose
    # output presented in response to the use of an Orca command which makes it
    # possible for users to quickly cycle amongst these alternatives without having
    # to get into a GUI.
    _("Capitalization style set to icon."),
)

CAPITALIZATION_NONE_BRIEF = presentables.Message(
    "capitalization-none-brief",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the brief/
    # non-verbose output presented in response to the use of an Orca command which
    # makes it possible for users to quickly cycle amongst these alternatives
    # without having to get into a GUI.
    C_("capitalization style", "none"),
)

CAPITALIZATION_NONE_FULL = presentables.Message(
    "capitalization-none-full",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the full/verbose
    # output presented in response to the use of an Orca command which makes it
    # possible for users to quickly cycle amongst these alternatives without having
    # to get into a GUI.
    _("Capitalization style set to none."),
)

CAPITALIZATION_SPELL_BRIEF = presentables.Message(
    "capitalization-spell-brief",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the brief/
    # non-verbose output presented in response to the use of an Orca command which
    # makes it possible for users to quickly cycle amongst these alternatives
    # without having to get into a GUI.
    C_("capitalization style", "spell"),
)

CAPITALIZATION_SPELL_FULL = presentables.Message(
    "capitalization-spell-full",
    # Translators: Orca uses Speech Dispatcher to present content to users via
    # text-to-speech. Speech Dispatcher has a feature to control how capital
    # letters are presented: Do nothing at all, say the word 'capital' prior to
    # presenting a capital letter, or play a tone which Speech Dispatcher refers
    # to as a sound 'icon'. This string to be translated refers to the full/verbose
    # output presented in response to the use of an Orca command which makes it
    # possible for users to quickly cycle amongst these alternatives without having
    # to get into a GUI.
    _("Capitalization style set to spell."),
)

CARET_CONTROL_APP = presentables.Message(
    "caret-control-app",
    # Translators: Native application caret navigation does not always work as the
    # Orca user wants. As such, Orca offers the user the ability to toggle between
    # the application controlling the caret and Orca controlling it. This message
    # is presented to indicate that the application's native caret navigation is
    # active / not being overridden by Orca.
    _("The application is controlling the caret."),
)

CARET_CONTROL_ORCA = presentables.Message(
    "caret-control-orca",
    # Translators: Gecko native caret navigation is where Firefox (or Thunderbird)
    # itself controls how the arrow keys move the caret around HTML content. It's
    # often broken, so Orca needs to provide its own support. As such, Orca offers
    # the user the ability to toggle which application is controlling the caret.
    _("The screen reader is controlling the caret."),
)

# Translators: this message is spoken to announce that a table cell just became
# selected (e.g as a result of navigation via Shift + Arrows). The string
# substitution is the cell name. In the case of a spreadsheet the cell name
# will be something like "B3".
CELL_SELECTED = presentables.Message("cell-selected", C_("cell", "%s selected"), ("cell",))

CELL_RANGE_SELECTED = presentables.Message(
    "cell-range-selected",
    # Translators: this message is spoken to announce that multiple table cells just
    # became selected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the name of the first cell in the range. The second string
    # substitution is for the name of the last cell in the range. An example message
    # for Calc would be "A1 through A30 selected".
    C_("cell", "%s through %s selected"),
    ("first", "last"),
)

CELL_RANGE_UNSELECTED = presentables.Message(
    "cell-range-unselected",
    # Translators: this message is spoken to announce that multiple table cells just
    # became unselected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the name of the first cell in the range. The second string
    # substitution is for the name of the last cell in the range. An example message
    # for Calc would be "A1 through A30 unselected".
    C_("cell", "%s through %s unselected"),
    ("first", "last"),
)

# Translators: this message is spoken to announce that a table cell just became
# unselected (e.g as a result of navigation via Shift + Arrows). The string
# substitution is the cell name. In the case of a spreadsheet the cell name
# will be something like "B3".
CELL_UNSELECTED = presentables.Message("cell-unselected", C_("cell", "%s unselected"), ("cell",))

# Translators: This string appears when using 'Orca -h' at the command line.
# It serves as a sort of title and is followed by a detailed list of Orca's
# optional command-line arguments.
CLI_OPTIONAL_ARGUMENTS = _("Optional arguments")

# Translators: This string appears when using 'Orca -h' at the command line.
# It is followed by a brief list of Orca's optional command-line arguments.
CLI_USAGE = _("Usage: ")

# Translators: This message is displayed when the user starts Orca from the
# command line and includes an invalid option or argument. After the message,
# the list of invalid items, as typed by the user, is displayed.
CLI_INVALID_OPTIONS = _("The following are not valid: ")

# Translators: This is the description of command line option '-l, --list-apps'
# which prints the names of running applications which can be seen by assistive
# technologies such as Orca and Accerciser.
CLI_LIST_APPS = _("Print the known running applications")

# Translators: This is the description of command line option '-p, --profile'
# which allows you to specify a profile to be loaded. A profile stores a group
# of Orca settings configured by the user for a particular purpose, such as a
# 'Spanish' profile which would include Spanish braille and text-to-speech.
# An Orca settings file contains one or more profiles.
CLI_LOAD_PROFILE = _("Load profile")

# Translators: This message is presented to the user when the specified profile
# could not be loaded. A profile stores a group of Orca settings configured for
# a particular purpose, such as a Spanish profile which would include Spanish
# braille and Spanish text-to-speech. The string substituted in is the user-
# provided profile name.
CLI_LOAD_PROFILE_ERROR = _("Profile could not be loaded: %s")

# Translators: This message is presented to the user who attempts to launch Orca
# from some other environment than the graphical desktop.
CLI_NO_DESKTOP_ERROR = _("Cannot start the screen reader because it cannot connect to the Desktop.")

CLI_OTHER_ORCAS_ERROR = _(
    # Translators: This message is presented to the user when he/she tries to launch
    # Orca, but Orca is already running.
    "Another screen reader process is already running for this "
    "session.\nRun “orca --replace” to replace that "
    "process with a new one.",
)

# Translators: This string indicates to the user what should be provided when
# using the '-p, --profile' command line option.
CLI_PROFILE_NAME = _("NAME")

# Translators: This is the description of command line option '--speech-system'
# which allows you to specify a speech system to use. A speech system provides
# various synthesizers with different voices and languages.
# This option can be used to override the configured default speech system.
CLI_SPEECH_SYSTEM = _("Speech system")

# Translators: This message is presented to the user when the specified speech
# system is unavailable. A speech system provides various synthesizers with
# different voices and languages. The first string substituted in is the user-
# provided speech system. The second string substituted is a comma separated
# list of available speech systems.
CLI_SPEECH_SYSTEM_ERROR = _("Speech system “%s” is unavailable (available: %s)")

# Translators: This string indicates to the user what should be provided when
# using the '--speech-system' command line option.
CLI_SPEECH_SYSTEM_NAME = _("NAME")

# Translators: This is the description of command line option '-v, --version'
# which prints the version of Orca. E.g. '1.23.4'.
CLI_VERSION = _("Version of this application")

# Translators: This is the description of command line option '-r, --replace'
# which tells Orca to replace any existing Orca process that might be running.
CLI_REPLACE = _("Replace a currently running instance of this screen reader")

# Translators: this is the description of command line option '-h, --help'
# which lists all the available command line options.
CLI_HELP = _("Show this help message and exit")

# Translators: This is the description of command line option '--debug' which
# causes debugging output for Orca to be sent to a file. The YYYY-MM-DD-HH:MM:SS
# portion of the string indicates the file name will be formed from the current
# date and time with 'debug' in front and '.out' at the end. The 'debug' and
# '.out' portions of this string should not be translated (i.e. it should always
# start with 'debug' and end with '.out', regardless of the locale.).
CLI_ENABLE_DEBUG = _("Send debug output to debug-YYYY-MM-DD-HH:MM:SS.out")

# Translators: This is the description of command line option '--debug-file'
# which allows the user to override the default date-based name of the debugging
# output file.
CLI_DEBUG_FILE = _("Send debug output to the specified file")

# Translators: This string indicates to the user what should be provided when
# using the '--debug-file' command line option.
CLI_DEBUG_FILE_NAME = _("FILE")

# Translators: This is the description of command line option '--approve-extension'
# which allows the user to approve a user extension for loading.
CLI_APPROVE_EXTENSION = _("Approve a user extension for loading")

# Translators: This is the description of command line option '--revoke-extension'
# which allows the user to revoke approval for a user extension.
CLI_REVOKE_EXTENSION = _("Revoke approval for a user extension")

# Translators: This string indicates to the user what should be provided when
# using the '--approve-extension' or '--revoke-extension' command line options.
CLI_EXTENSION_FILENAME = _("FILENAME")

# Translators: This message is presented when the user tries to approve an
# extension file that does not exist. The string substitution is the file path.
CLI_EXTENSION_NOT_FOUND = _("Extension not found: %s")

# Translators: This message is presented when a user extension has been approved
# for loading. The string substitution is the extension filename.
CLI_EXTENSION_APPROVED = _("Approved extension: %s")

# Translators: This message is presented when approval for a user extension has
# been revoked. The string substitution is the extension filename.
CLI_EXTENSION_REVOKED = _("Revoked approval for: %s")

# Translators: This message is presented when the user tries to revoke an
# extension that was not approved. The string substitution is the filename.
CLI_EXTENSION_NOT_APPROVED = _("Extension not approved: %s")

EXTENSION_APPROVAL_SAVE_FAILED = presentables.Message(
    "extension-approval-save-failed",
    # Translators: Users must approve an extension before Orca will load it.
    # This message is presented if Orca cannot save the user's decision to grant
    # or revoke that approval. On the command line, Orca prints the message with
    # the extension's filename or package name substituted for %s. In Preferences,
    # Orca presents it in speech and braille using the extension's display name.
    _('Could not save the approval status of "%s".'),
    ("name",),
)

CLI_EXTENSION_APPROVED_BUT_DISABLED = _(
    # Translators: This warning is presented after approving an extension that is
    # currently disabled. The string substitution is the extension's class name.
    "Warning: %s is currently disabled and will not load until enabled."
)

# Translators: This is the description of command line option '-s, --setup'
# that will place the user in Orca's GUI preferences window.
CLI_GUI_SETUP = _("Show the preferences window")

# Translators: This text is the description displayed when Orca is launched
# from the command line and the help text is displayed.
CLI_EPILOG = _("Report bugs on https://gitlab.gnome.org/GNOME/orca/-/issues.")

CLIPBOARD_CONTAINS = presentables.Message(
    "clipboard-contains",
    # Translators: Orca has a command to present the contents of the clipboard without
    # the user having to switch to a clipboard manager. This message is spoken by Orca
    # before speaking the text which is in the clipboard. The string substitution is
    # for the clipboard contents.
    _("Clipboard contains: %s"),
    ("contents",),
)

# Translators: Orca normal speaks the text which was just deleted from a
# document via command. Depending on the circumstances, that might be a
# large string. Therefore, if the text which has just been deleted from a
# document matches the clipboard contents, Orca will indicate that fact
# instead of presenting the full string which was just deleted. This message
# is the full/verbose indication.
CLIPBOARD_CUT_FULL = presentables.Message("clipboard-cut-full", _("Cut selection to clipboard."))

# Translators: Orca normal speaks the text which was just deleted from a
# document via command. Depending on the circumstances, that might be a
# large string. Therefore, if the text which has just been deleted from a
# document matches the clipboard contents, Orca will indicate that fact
# instead of presenting the full string which was just deleted. This message
# is the brief indication.
CLIPBOARD_CUT_BRIEF = presentables.Message("clipboard-cut-brief", C_("clipboard", "cut"))

CLIPBOARD_COPIED_FULL = presentables.Message(
    "clipboard-copied-full",
    # Translators: This message is the detailed message presented when the contents
    # of the clipboard have changed and match the current selection.
    _("Copied selection to clipboard."),
)

# Translators: This message is the brief message presented when the contents
# of the clipboard have changed and match the current selection.
CLIPBOARD_COPIED_BRIEF = presentables.Message("clipboard-copied-brief", C_("clipboard", "copied"))

CLIPBOARD_PASTED_FULL = presentables.Message(
    "clipboard-pasted-full",
    # Translators: Orca normal speaks the text which was just inserted into a
    # document via command. Depending on the circumstances, that might be a
    # large string. Therefore, if the text which has just been inserted into a
    # document matches the clipboard contents, Orca will indicate that fact
    # instead of presenting the full string which was just inserted. This message
    # is the full/verbose indication.
    _("Pasted contents from clipboard."),
)

# Translators: Orca normal speaks the text which was just inserted into a
# document via command. Depending on the circumstances, that might be a
# large string. Therefore, if the text which has just been inserted into a
# document matches the clipboard contents, Orca will indicate that fact
# instead of presenting the full string which was just inserted. This message
# is the brief indication.
CLIPBOARD_PASTED_BRIEF = presentables.Message("clipboard-pasted-brief", C_("clipboard", "pasted"))

CHAT_BUDDY_TYPING_OFF = presentables.Message(
    "chat-buddy-typing-off",
    # Translators: In chat applications, it is often possible to see that a "buddy"
    # is typing currently (e.g. via a keyboard icon or status text). Some users like
    # to have this typing status announced by Orca; others find that announcement
    # unpleasant. Therefore, it is a setting in Orca. This string to be translated
    # is presented when the value of the setting is toggled.
    _("Do not announce when your buddies are typing."),
)

CHAT_BUDDY_TYPING_ON = presentables.Message(
    "chat-buddy-typing-on",
    # Translators: In chat applications, it is often possible to see that a "buddy"
    # is typing currently (e.g. via a keyboard icon or status text). Some users like
    # to have this typing status announced by Orca; others find that announcement
    # unpleasant. Therefore, it is a setting in Orca. This string to be translated
    # is presented when the value of the setting is toggled.
    _("announce when your buddies are typing."),
)

CHAT_MESSAGE_FROM_ROOM = presentables.Message(
    "chat-message-from-room",
    # Translators: In chat applications, Orca automatically presents incoming
    # messages in speech and braille. If a user is in multiple conversations or
    # channels at the same time, it can be confusing to know what room or channel
    # a given message came from just from hearing/reading it. This string to be
    # translated is presented to the user to clarify where an incoming message
    # came from. The name of the chat room is the string substitution.
    _("Message from chat room %s"),
    ("room",),
)

# Translators: This message is presented to inform the user that a new chat
# conversation has been added to the existing conversations. The "tab" here
# refers to the tab which contains the label for a GtkNotebook page. The
# label on the tab is the string substitution.
CHAT_NEW_TAB = presentables.Message("chat-new-tab", _("New chat tab %s"), ("name",))

CHAT_ROOM_NAME_PREFIX_OFF = presentables.Message(
    "chat-room-name-prefix-off",
    # Translators: In chat applications, Orca automatically presents incoming
    # messages in speech and braille. If a user is in multiple conversations or
    # channels at the same time, it can be confusing to know what room or channel
    # a given message came from just from hearing/reading it. For this reason, Orca
    # has an option to present the name of the room first ("#a11y <joanie> hello!"
    # instead of "<joanie> hello!"). This string to be translated is presented when
    # the value of the setting is toggled.
    _("Do not speak chat room name."),
)

CHAT_ROOM_NAME_PREFIX_ON = presentables.Message(
    "chat-room-name-prefix-on",
    # Translators: In chat applications, Orca automatically presents incoming
    # messages in speech and braille. If a user is in multiple conversations or
    # channels at the same time, it can be confusing to know what room or channel
    # a given message came from just from hearing/reading it. For this reason, Orca
    # has an option to present the name of the room first ("#a11y <joanie> hello!"
    # instead of "<joanie> hello!"). This string to be translated is presented when
    # the value of the setting is toggled.
    _("speak chat room name."),
)

CHAT_SEPARATE_HISTORIES_OFF = presentables.Message(
    "chat-separate-histories-off",
    # Translators: Orca has a command to review previous chat room messages in
    # speech and braille. Some users prefer to have this message history combined
    # (e.g. the last ten messages which came in, no matter what room they came
    # from). Other users prefer to have specific room history (e.g. the last ten
    # messages from #a11y). Therefore, this is a setting in Orca. This string to be
    # translated is presented when the value of the setting is toggled.
    _("Do not provide chat room specific message histories."),
)

CHAT_SEPARATE_HISTORIES_ON = presentables.Message(
    "chat-separate-histories-on",
    # Translators: Orca has a command to review previous chat room messages in
    # speech and braille. Some users prefer to have this message history combined
    # (e.g. the last ten messages which came in, no matter what room they came
    # from). Other users prefer to have specific room history (e.g. the last ten
    # messages from #a11y). Therefore, this is a setting in Orca. This string to be
    # translated is presented when the value of the setting is toggled.
    _("Provide chat room specific message histories."),
)

# Translators: This is presented when the user tries to navigate the chat message
# history but there are no messages.
CHAT_NO_MESSAGES = presentables.Message("chat-no-messages", _("No chat messages"))

# Translators: This phrase is spoken to inform the user that what is about to
# be said is code or preformatted text, such as content inside an HTML 'pre'
# or 'code' element.
CONTENT_CODE_START = presentables.Message("content-code-start", C_("content", "code start"))

# Translators: This phrase is spoken to inform the user that they have reached
# the end of code or preformatted text, such as content inside an HTML 'pre'
# or 'code' element.
CONTENT_CODE_END = presentables.Message("content-code-end", C_("content", "code end"))

CONTENT_DELETION_START = presentables.Message(
    "content-deletion-start",
    # Translators: This phrase is spoken to inform the user that what is about to
    # be said is content marked for deletion in a document, such as content which
    # is inside an HTML 'del' element, or the removed code in a diff.
    C_("content", "deletion start"),
)

# Translators: This phrase is spoken to inform the user that they have reached
# the end of content marked for deletion in a document, such as content which
# is inside an HTML 'del' element, or the removed code in a diff.
CONTENT_DELETION_END = presentables.Message("content-deletion-end", C_("content", "deletion end"))

CONTENT_INSERTION_START = presentables.Message(
    "content-insertion-start",
    # Translators: This phrase is spoken to inform the user that what is about to
    # be said is content marked for insertion in a document, such as content which
    # is inside an HTML 'ins' element, or the added code in a diff.
    C_("content", "insertion start"),
)

CONTENT_INSERTION_END = presentables.Message(
    "content-insertion-end",
    # Translators: This phrase is spoken to inform the user that they have reached
    # the end of content marked for deletion in a document, such as content which
    # is inside an HTML 'ins' element, or the added code in a diff.
    C_("content", "insertion end"),
)

# Translators: This phrase is spoken to inform the user that what is about to
# be said is content marked/highlighted in a document, such as content which
# is inside an HTML 'mark' element.
CONTENT_MARK_START = presentables.Message("content-mark-start", C_("content", "highlight start"))

# Translators: This phrase is spoken to inform the user that they have reached
# the end of content marked/highlighted in a document, such as content which
# is inside an HTML 'mark' element.
CONTENT_MARK_END = presentables.Message("content-mark-end", C_("content", "highlight end"))

# Translators: This phrase is spoken to inform the user that what is about to
# be said is content marked/highlighted in a document, such as content which
# is inside an HTML 'mark' element or which has the CSS custom highlight applied.
CONTENT_MARKED = presentables.Message("content-marked", C_("content", "highlighted"))

CONTENT_SUGGESTION_END = presentables.Message(
    "content-suggestion-end",
    # Translators: This phrase is spoken to inform the user that the content being
    # presented is the end of an inline suggestion a document. A "suggestion" is a
    # proposed change. This change can include the insertion and/or deletion
    # of content, and would typically be seen in a collaborative editor, such as
    # in Google Docs.
    C_("content", "suggestion end"),
)

# Translators: This is for navigating document content by moving to the start
# or end of a container. Examples of containers include tables, lists, and
# blockquotes. If the user attempts to use this command in an object which is
# not a container, this message will be presented.
CONTAINER_NOT_IN_A = presentables.Message("container-not-in-a", _("Not in a container."))

# Translators: This message is presented when the user selects all of the items
# in a container that supports selection, such as a GUI table or a list of icons.
CONTAINER_SELECTED_ALL = presentables.Message("container-selected-all", _("all items selected"))

# Translators: This message is presented when the user is in a date picker and
# navigates to the item which reflects the current date.
CURRENT_DATE = presentables.Message("current-date", _("Current date"))

# Translators: This message is presented wwhen the user is in a time picker/schedule
# and navigates to the item which reflects the current time.
CURRENT_TIME = presentables.Message("current-time", _("Current time"))

# Translators: This message is presented when the user is in a map or flow chart and
# navigates to the item which reflects the current location.
CURRENT_LOCATION = presentables.Message("current-location", _("Current location"))

# Translators: This message is presented when the user is in a table of contents or
# other set of pagination links and navigates to the item which reflects the current
# page.
CURRENT_PAGE = presentables.Message("current-page", _("Current page"))

# Translators: This message is presented when the user is in a wizard or other
# step-based interface and navigates to the item which reflects the current step.
CURRENT_STEP = presentables.Message("current-step", _("Current step"))

# Translators: This message is presented when the user is in a list of generic or
# unspecified items and navigates to the link/object which reflects the current item.
CURRENT_ITEM = presentables.Message("current-item", _("Current item"))

CPU_AND_MEMORY_USAGE_UNKNOWN = presentables.Message(
    "cpu-and-memory-usage-unknown",
    # Translators: Orca has a command to report CPU and memory usage. This message
    # is presented to the user when they use this command but Orca was unable to
    # retrieve this information.
    _("CPU and memory usage unknown"),
)

CPU_AND_MEMORY_USAGE_LEVELS = presentables.Message(
    "cpu-and-memory-usage-levels",
    # Translators: Orca has a command to report CPU and memory usage levels. This
    # message presents the levels to the user.
    _("CPU: %d%%. Memory: %d%%"),
    ("cpu", "memory"),
)

DEBUG_CLEAR_CACHE_FAILED = presentables.Message(
    "debug-clear-cache-failed",
    # Translators: Orca has a command for advanced users and developers to clear
    # the AT-SPI cache in case there is stale information due to an application
    # bug. This message is presented when the user tried to clear the cache but
    # an error occurred.
    _("Clearing cache failed."),
)

# Translators: Orca has a command for advanced users and developers to clear
# the AT-SPI cache in case there is stale information due to an application
# bug. This message is presented when the user performs the command.
DEBUG_CLEAR_CACHE = presentables.Message("debug-clear-cache", _("Clearing cache."))

# Translators: The "default" button in a dialog box is the button that gets
# activated when Enter is pressed anywhere within that dialog box. The string
# substitution is the name of the button (e.g. "OK" or "Close").
DEFAULT_BUTTON_IS = presentables.Message("default-button-is", _("Default button is %s"), ("name",))

DEFAULT_BUTTON_IS_GRAYED = presentables.Message(
    "default-button-is-grayed",
    # Translators: The "default" button in a dialog box is the button that gets
    # activated when Enter is pressed anywhere within that dialog box. This
    # message is presented when the default button was found but is insensitive /
    # grayed out / cannot be activated. The string substitution is the name of
    # the button (e.g. "OK" or "Close"). When translating "Grayed," please use
    # the same word used for the string in object_properties.py.
    _("Default button is %s. Grayed"),
    ("name",),
)

DEFAULT_BUTTON_NOT_FOUND = presentables.Message(
    "default-button-not-found",
    # Translators: The "default" button in a dialog box is the button that gets
    # activated when Enter is pressed anywhere within that dialog box. Orca has
    # a command to present the default button. This is the message Orca will
    # present if it could not find the default button.
    _("Default button not found"),
)

# Translators: this message is presented when the user tries to perform a command
# specific to dialog boxes, such as presenting the default button, but is not in
# a dialog.
DIALOG_NOT_IN_A = presentables.Message("dialog-not-in-a", _("Not in a dialog"))

# Translators: when the user selects (highlights) or unselects text in a
# document, Orca will speak information about what they have selected or
# unselected. This message is presented when the user selects the entire
# document by pressing Ctrl+A.
DOCUMENT_SELECTED_ALL = presentables.Message("document-selected-all", _("entire document selected"))

DOCUMENT_UNSELECTED_ALL = presentables.Message(
    "document-unselected-all",
    # Translators: when the user selects (highlights) or unselects text in a
    # document, Orca will speak information about what they have selected or
    # unselected. This message is presented when the entire document had been
    # selected but the user presses a key (e.g. an arrow key) causing the
    # selection to be completely removed.
    _("entire document unselected"),
)

DYNAMIC_COLUMN_HEADER_SET = presentables.Message(
    "dynamic-column-header-set",
    # Translators: Orca allows you to dynamically define which row of a spreadsheet
    # or table should be treated as containing column headers. This message is
    # presented when the user sets the row to a particular row number.
    _("Dynamic column header set for row %d"),
    ("row",),
)

DYNAMIC_COLUMN_HEADER_CLEARED = presentables.Message(
    "dynamic-column-header-cleared",
    # Translators: Orca allows you to dynamically define which row of a spreadsheet
    # or table should be treated as containing column headers. This message is
    # presented when the user unsets the row so it is no longer treated as if it
    # contained column headers.
    _("Dynamic column header cleared."),
)

DYNAMIC_ROW_HEADER_SET = presentables.Message(
    "dynamic-row-header-set",
    # Translators: Orca allows you to dynamically define which column of a
    # spreadsheet or table should be treated as containing column headers. This
    # message is presented when the user sets the column to a particular column
    # number.
    _("Dynamic row header set for column %s"),
    ("column",),
)

DYNAMIC_ROW_HEADER_CLEARED = presentables.Message(
    "dynamic-row-header-cleared",
    # Translators: Orca allows you to dynamically define which column of a
    # spreadsheet or table should be treated as containing column headers. This
    # message is presented when the user unsets the column so it is no longer
    # treated as if it contained row headers.
    _("Dynamic row header cleared."),
)

# Translators: this is used to announce that the current input line in a
# spreadsheet is blank/empty.
EMPTY = presentables.Message("empty", _("empty"))

# Translators: This is the size of a file in kilobytes
FILE_SIZE_KB = presentables.Message("file-size-kb", _("%.2f kilobytes"), ("size",))

# Translators: This is the size of a file in megabytes
FILE_SIZE_MB = presentables.Message("file-size-mb", _("%.2f megabytes"), ("size",))

FLAT_REVIEW_APPENDED = presentables.Message(
    "flat-review-appended",
    # Translators: the 'flat review' feature of Orca allows the blind user to
    # explore the text in a window in a 2D fashion.  That is, Orca treats all
    # the text from all objects in a window (e.g., buttons, labels, etc.) as a
    # sequence of words in a sequence of lines.  This message is presented to
    # let the user know that he/she successfully appended the contents under
    # flat review onto the existing contents of the clipboard.
    _("Appended contents to clipboard."),
)

# Translators: the 'flat review' feature of Orca allows the blind user to
# explore the text in a window in a 2D fashion.  That is, Orca treats all
# the text from all objects in a window (e.g., buttons, labels, etc.) as a
# sequence of words in a sequence of lines.  This message is presented to
# let the user know that he/she successfully copied the contents under flat
# review to the clipboard.
FLAT_REVIEW_COPIED = presentables.Message("flat-review-copied", _("Copied contents to clipboard."))

# Translators: the 'flat review' feature of Orca allows the blind user to
# explore the text in a window in a 2D fashion.  That is, Orca treats all
# the text from all objects in a window (e.g., buttons, labels, etc.) as a
# sequence of words in a sequence of lines.  This message is presented to
# let the user know that he/she attempted to use a flat review command when
# not using flat review.
FLAT_REVIEW_NOT_IN = presentables.Message("flat-review-not-in", _("Not using flat review."))

# Translators: the 'flat review' feature of Orca allows the blind user to
# explore the text in a window in a 2D fashion.  That is, Orca treats all
# the text from all objects in a window (e.g., buttons, labels, etc.) as a
# sequence of words in a sequence of lines.  This message is presented to
# let the user know he/she just entered flat review.
FLAT_REVIEW_START = presentables.Message("flat-review-start", _("Entering flat review."))

# Translators: the 'flat review' feature of Orca allows the blind user to
# explore the text in a window in a 2D fashion.  That is, Orca treats all
# the text from all objects in a window (e.g., buttons, labels, etc.) as a
# sequence of words in a sequence of lines.  This message is presented to
# let the user know he/she just entered flat review.
FLAT_REVIEW_STOP = presentables.Message("flat-review-stop", _("Leaving flat review."))

FLAT_REVIEW_RESTRICTED = presentables.Message(
    "flat-review-restricted",
    # Translators: the 'flat review' feature of Orca allows the blind user to
    # explore the text in a window in a 2D fashion.  That is, Orca treats all
    # the text from all objects in a window (e.g., buttons, labels, etc.) as a
    # sequence of words in a sequence of lines.  This message is presented to
    # let the user know that flat review is being restricted to the current
    # object of interest.
    _("Flat review restricted to the current object"),
)

FLAT_REVIEW_LOCATION_UNCHANGED = presentables.Message(
    "flat-review-location-unchanged",
    # Translators: the 'flat review' feature of Orca allows the blind user to
    # explore the text in a window in a 2D fashion.  That is, Orca treats all
    # the text from all objects in a window (e.g., buttons, labels, etc.) as a
    # sequence of words in a sequence of lines.  This message is presented when
    # the user asks Orca to move focus to the flat review location but neither the
    # focus nor the caret could be moved there.
    _("Location unchanged"),
)

FLAT_REVIEW_UNRESTRICTED = presentables.Message(
    "flat-review-unrestricted",
    # Translators: the 'flat review' feature of Orca allows the blind user to
    # explore the text in a window in a 2D fashion.  That is, Orca treats all
    # the text from all objects in a window (e.g., buttons, labels, etc.) as a
    # sequence of words in a sequence of lines.  This message is presented to
    # let the user know that flat review is unrestricted,
    # that is, the entire window can be explored.
    _("Flat review unrestricted"),
)

# Translators: this means a particular cell in a spreadsheet has a formula
# (e.g., "=sum(a1:d1)")
HAS_FORMULA = presentables.Message("has-formula", _("has formula"))

# Translators: this message will be presented to indicate the focused object
# will cause a dialog to appear if activated.
HAS_POPUP_DIALOG = presentables.Message("has-popup-dialog", _("opens dialog"))

# Translators: this message will be presented to indicate the focused object
# will cause a grid to appear if activated. A grid is an interactive table.
HAS_POPUP_GRID = presentables.Message("has-popup-grid", _("opens grid"))

# Translators: this message will be presented to indicate the focused object
# will cause a listbox to appear if activated.
HAS_POPUP_LISTBOX = presentables.Message("has-popup-listbox", _("opens listbox"))

# Translators: this message will be presented to indicate the focused object
# will cause a menu to appear if activated.
HAS_POPUP_MENU = presentables.Message("has-popup-menu", _("opens menu"))

# Translators: this message will be presented to indicate the focused object
# will cause a tree to appear if activated. A tree is a list with sub-levels
# which can be expanded or collapsed, similar to the list of folders in an
# email client.
HAS_POPUP_TREE = presentables.Message("has-popup-tree", _("opens tree"))

# Translators: this message will be presented to indicate the focused object
# will cause a popup to appear if activated.
HAS_POPUP = presentables.Message("has-popup", _("opens popup"))

# Translators: The following string is spoken to let the user know that he/she
# is on a link within an image map. An image map is an image/graphic which has
# been divided into regions. Each region can be clicked on and has an associated
# link. Please see http://en.wikipedia.org/wiki/Imagemap for more information
# and examples.
IMAGE_MAP_LINK = presentables.Message("image-map-link", _("image map link"))

KB_ALREADY_BOUND = presentables.Message(
    "kb-already-bound",
    # Translators: This is a spoken and/or brailled message letting the user know
    # that the key combination (e.g., Ctrl+Alt+f) they just entered has already been
    # bound to another command and is thus unavailable. The string substituted in is
    # the name of the command which already has the binding.
    _("The key entered is already bound to %s"),
    ("command",),
)

KB_ORCA_MODIFIER_NOT_ALLOWED = presentables.Message(
    "kb-orca-modifier-not-allowed",
    # Translators: This is a spoken and/or brailled message letting the user know
    # that the key combination they just entered cannot be used for the command
    # being edited because it includes the Orca modifier. Some commands, such as the
    # one which leaves sleep mode, must work while the Orca modifier is not available.
    _("This command cannot be bound to a key using the Orca modifier"),
)

KB_CAPTURED = presentables.Message(
    "kb-captured",
    # Translators: This is a spoken and/or brailled message letting the user know
    # that Orca has recorded a new key combination (e.g. Alt+Ctrl+g) as a result of
    # their input. The string substituted in is the new key combination.
    _("Key captured: %s. Press enter to confirm."),
    ("key",),
)

KB_CAPTURED_CONFIRMATION = presentables.Message(
    "kb-captured-confirmation",
    # Translators: This is a spoken and/or brailled message letting the user know
    # that Orca has assigned a new key combination (e.g. Alt+Ctrl+g) as a result of
    # their input. The string substituted in is the new key combination.
    _("The new key is: %s"),
    ("key",),
)

# Translators: This is a spoken and/or brailled message letting the user know
# Orca is about to delete an existing key combination (e.g. Alt+Ctrl+g) as a
# result of their input.
KB_DELETED = presentables.Message("kb-deleted", _("Key binding deleted. Press enter to confirm."))

KB_DELETED_CONFIRMATION = presentables.Message(
    "kb-deleted-confirmation",
    # Translators: This is a spoken and/or brailled message letting the user know
    # Orca has deleted an existing key combination (e.g. Alt+Ctrl+g) as a result of
    # their input.
    _("The keybinding has been removed."),
)

# Translators: This is a spoken and/or brailled message letting the user know
# that a pronunciation dictionary entry has been deleted. The string substituted
# in is the word that was deleted.
PRONUNCIATION_DELETED = presentables.Message("pronunciation-deleted", _("%s deleted"), ("phrase",))

# Translators: This is a spoken and/or brailled message asking the user to press
# a new key combination (e.g., Alt+Ctrl+g) to create a new key binding for an
# Orca command.
KB_ENTER_NEW_KEY = presentables.Message("kb-enter-new-key", _("enter new key"))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command. The
# following string is a brief message which will be presented to the user who
# is cycling amongst the various echo options.
KEY_ECHO_KEY_BRIEF = presentables.Message("key-echo-key-brief", C_("key echo", "key"))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command.
KEY_ECHO_KEY_FULL = presentables.Message("key-echo-key-full", _("Echo set to key."))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command. The
# following string is a brief message which will be presented to the user who
# is cycling amongst the various echo options.
KEY_ECHO_NONE_BRIEF = presentables.Message("key-echo-none-brief", C_("key echo", "None"))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command.
KEY_ECHO_NONE_FULL = presentables.Message("key-echo-none-full", _("Echo set to None."))

KEY_ECHO_KEY_AND_WORD_BRIEF = presentables.Message(
    "key-echo-key-and-word-brief",
    # Translators: Orca has an "echo" setting which allows the user to configure
    # what is spoken in response to a key press. Given a user who typed "Hello
    # world.":
    # - key echo: "H e l l o space w o r l d period"
    # - word echo: "Hello" spoken when the space is pressed;
    #   "world" spoken when the period is pressed.
    # - sentence echo: "Hello world" spoken when the period
    #   is pressed.
    # A user can choose to have no echo, one type of echo, or multiple types of
    # echo and can cycle through the various levels quickly via a command. The
    # following string is a brief message which will be presented to the user who
    # is cycling amongst the various echo options.
    C_("key echo", "key and word"),
)

KEY_ECHO_KEY_AND_WORD_FULL = presentables.Message(
    "key-echo-key-and-word-full",
    # Translators: Orca has an "echo" setting which allows the user to configure
    # what is spoken in response to a key press. Given a user who typed "Hello
    # world.":
    # - key echo: "H e l l o space w o r l d period"
    # - word echo: "Hello" spoken when the space is pressed;
    #   "world" spoken when the period is pressed.
    # - sentence echo: "Hello world" spoken when the period
    #   is pressed.
    # A user can choose to have no echo, one type of echo, or multiple types of
    # echo and can cycle through the various levels quickly via a command.
    _("Echo set to key and word."),
)

KEY_ECHO_SENTENCE_BRIEF = presentables.Message(
    "key-echo-sentence-brief",
    # Translators: Orca has an "echo" setting which allows the user to configure
    # what is spoken in response to a key press. Given a user who typed "Hello
    # world.":
    # - key echo: "H e l l o space w o r l d period"
    # - word echo: "Hello" spoken when the space is pressed;
    #   "world" spoken when the period is pressed.
    # - sentence echo: "Hello world" spoken when the period
    #   is pressed.
    # A user can choose to have no echo, one type of echo, or multiple types of
    # echo and can cycle through the various levels quickly via a command. The
    # following string is a brief message which will be presented to the user who
    # is cycling amongst the various echo options.
    C_("key echo", "sentence"),
)

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command.
KEY_ECHO_SENTENCE_FULL = presentables.Message("key-echo-sentence-full", _("Echo set to sentence."))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command. The
# following string is a brief message which will be presented to the user who
# is cycling amongst the various echo options.
KEY_ECHO_WORD_BRIEF = presentables.Message("key-echo-word-brief", C_("key echo", "word"))

# Translators: Orca has an "echo" setting which allows the user to configure
# what is spoken in response to a key press. Given a user who typed "Hello
# world.":
# - key echo: "H e l l o space w o r l d period"
# - word echo: "Hello" spoken when the space is pressed;
#   "world" spoken when the period is pressed.
# - sentence echo: "Hello world" spoken when the period
#   is pressed.
# A user can choose to have no echo, one type of echo, or multiple types of
# echo and can cycle through the various levels quickly via a command.
KEY_ECHO_WORD_FULL = presentables.Message("key-echo-word-full", _("Echo set to word."))

KEY_ECHO_WORD_AND_SENTENCE_BRIEF = presentables.Message(
    "key-echo-word-and-sentence-brief",
    # Translators: Orca has an "echo" setting which allows the user to configure
    # what is spoken in response to a key press. Given a user who typed "Hello
    # world.":
    # - key echo: "H e l l o space w o r l d period"
    # - word echo: "Hello" spoken when the space is pressed;
    #   "world" spoken when the period is pressed.
    # - sentence echo: "Hello world" spoken when the period
    #   is pressed.
    # A user can choose to have no echo, one type of echo, or multiple types of
    # echo and can cycle through the various levels quickly via a command. The
    # following string is a brief message which will be presented to the user who
    # is cycling amongst the various echo options.
    C_("key echo", "word and sentence"),
)

KEY_ECHO_WORD_AND_SENTENCE_FULL = presentables.Message(
    "key-echo-word-and-sentence-full",
    # Translators: Orca has an "echo" setting which allows the user to configure
    # what is spoken in response to a key press. Given a user who typed "Hello
    # world.":
    # - key echo: "H e l l o space w o r l d period"
    # - word echo: "Hello" spoken when the space is pressed;
    #   "world" spoken when the period is pressed.
    # - sentence echo: "Hello world" spoken when the period
    #   is pressed.
    # A user can choose to have no echo, one type of echo, or multiple types of
    # echo and can cycle through the various levels quickly via a command.
    _("Echo set to word and sentence."),
)

# Translators: This brief message indicates that indentation will not be
# spoken.
INDENTATION_OFF_BRIEF = presentables.Message("indentation-off-brief", C_("indentation", "Disabled"))

INDENTATION_OFF_FULL = presentables.Message(
    "indentation-off-full",
    # Translators: This detailed message indicates that indentation will not be
    # spoken.
    _("Spoken indentation disabled."),
)

# Translators: This brief message indicates that indentation will be spoken.
INDENTATION_ON_BRIEF = presentables.Message("indentation-on-brief", C_("indentation", "Enabled"))

# Translators: This detailed message indicates that indentation will be
# spoken.
INDENTATION_ON_FULL = presentables.Message("indentation-on-full", _("Spoken indentation enabled."))

# Translators: Orca announces when a widget has an associated error, such as
# disallowed characters in an input, or a must-check box that is not checked
# (e.g. "I read and agree to the terms of service."). When this error message
# goes away as a consequence of the user fixing the error, Orca will present
# this string. When translating this string please use language similar to
# that used for `C_("error", "invalid entry")` in object_properties.py.
INVALID_ENTRY_FIXED = presentables.Message("invalid-entry-fixed", C_("error", "Entry valid."))

INVALID_REGULAR_EXPRESSION = presentables.Message(
    "invalid-regular-expression",
    # Translators: the Orca "Find" dialog allows a user to search for text in a
    # window using regular expressions. This message lets the user know that the
    # regular expression they entered is invalid.
    _("Invalid regular expression"),
)

LEARN_MODE_START_BRAILLE = presentables.Message(
    "learn-mode-start",
    # Translators: Orca has a "Learn Mode" that will allow the user to type any key
    # on the keyboard and hear what the effects of that key would be.  The effects
    # might be what Orca would do if it had a handler for the particular key
    # combination, or they might just be to echo the name of the key if Orca doesn't
    # have a handler. This message is what is presented on the braille display when
    # entering Learn Mode.
    _("Learn mode.  Press escape to exit."),
)

LEARN_MODE_START_SPEECH = presentables.Message(
    LEARN_MODE_START_BRAILLE.id,
    _(
        # Translators: Orca has a "Learn Mode" that will allow the user to type any key
        # on the keyboard and hear what the effects of that key would be.  The effects
        # might be what Orca would do if it had a handler for the particular key
        # combination, or they might just be to echo the name of the key if Orca doesn't
        # have a handler. This message is what is spoken to the user when entering Learn
        # Mode.
        "Entering learn mode.  Press any key to hear its function.  "
        "To view the screen reader's documentation, press F1. "
        "To get a list of the screen reader's shortcuts, press F2. "
        "To exit learn mode, press the escape key.",
    ),
)

# Translators: This message is presented when a user is navigating within
# an article and then navigates out of it.
LEAVING_ARTICLE = presentables.Message("leaving-article", C_("role", "leaving article."))

# Translators: This message is presented when a user is navigating within a
# blockquote and then navigates out of it.
LEAVING_BLOCKQUOTE = presentables.Message("leaving-blockquote", _("leaving blockquote."))

# Translators: This message is presented when a user is navigating within
# a code block and then navigates out of it.
LEAVING_CODE = presentables.Message("leaving-code", C_("role", "leaving code."))

# Translators: In web content, authors can identify an element which contains
# detailed information about another element. For instance, for a password
# field, there may be a list of requirements (number of characters, number of
# special symbols, etc.). For an image, there may be an extended description
# before or after the image. Often there are visual clues connecting the
# detailed information to its related object. We need to convey this non-visually.
# This message is presented when a user just navigated out of a container holding
# detailed information about another object.
# See https://w3c.github.io/aria/#aria-details
LEAVING_DETAILS = presentables.Message("leaving-details", _("leaving details."))

# Translators: This message is presented when a user is navigating within a
# document (e.g. an embedded PDF viewer or the rendered preview of a document)
# and then navigates out of it into the surrounding page.
LEAVING_DOCUMENT = presentables.Message("leaving-document", _("leaving document."))

# Translators: This message is presented when a user is navigating within
# an object and then navigates out of it. The word or phrase that follows
# "leaving" should be consistent with the translation provided for the
# corresponding term with context "role" found in object_properties.py
LEAVING_FEED = presentables.Message("leaving-feed", C_("role", "leaving feed."))

# Translators: This message is presented when a user is navigating within
# an object and then navigates out of it. The word or phrase that follows
# "leaving" should be consistent with the translation provided for the
# corresponding term with context "role" found in object_properties.py
LEAVING_FIGURE = presentables.Message("leaving-figure", C_("role", "leaving figure."))

# Translators: This message is presented when a user is navigating within a
# form and then navigates out of it.
LEAVING_FORM = presentables.Message("leaving-form", _("leaving form."))

# Translators: This message is presented when a user is navigating within a
# panel and then navigates out of it. A grouping is a container of related
# widgets.
LEAVING_GROUPING = presentables.Message("leaving-grouping", _("leaving grouping."))

LEAVING_LANDMARK_BANNER = presentables.Message(
    "leaving-landmark-banner",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving banner."),
)

LEAVING_LANDMARK_COMPLEMENTARY = presentables.Message(
    "leaving-landmark-complementary",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving complementary content."),
)

LEAVING_LANDMARK_CONTENTINFO = presentables.Message(
    "leaving-landmark-contentinfo",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving information."),
)

LEAVING_LANDMARK_MAIN = presentables.Message(
    "leaving-landmark-main",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving main content."),
)

LEAVING_LANDMARK_NAVIGATION = presentables.Message(
    "leaving-landmark-navigation",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving navigation."),
)

LEAVING_LANDMARK_REGION = presentables.Message(
    "leaving-landmark-region",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving region."),
)

LEAVING_LANDMARK_SEARCH = presentables.Message(
    "leaving-landmark-search",
    # Translators: This message is presented when a user is navigating within
    # a type of landmark and then navigates out of it. The word or phrase that
    # follows "leaving" should be consistent with the translation provided for
    # the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving search."),
)

# Translators: This message is presented when a user is navigating within a
# list and then navigates out of it.
LEAVING_LIST = presentables.Message("leaving-list", _("leaving list."))

# Translators: This message is presented when a user is navigating within a
# panel and then navigates out of it. A panel is a generic container of
# objects, such as a group of related form fields.
LEAVING_PANEL = presentables.Message("leaving-panel", _("leaving panel."))

# Translators: This message is presented when a user is navigating within a
# table and then navigates out of it.
LEAVING_TABLE = presentables.Message("leaving-table", _("leaving table."))

# Translators: This message is presented when a user is navigating within a
# tooltip in a web application and then navigates out of it.
LEAVING_TOOL_TIP = presentables.Message("leaving-tool-tip", _("leaving tooltip."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_ABSTRACT = presentables.Message("leaving-abstract", C_("role", "leaving abstract."))

LEAVING_ACKNOWLEDGMENTS = presentables.Message(
    "leaving-acknowledgments",
    # Translators: This message is presented when a user is navigating within
    # a document container and then navigates out of it. The word or phrase
    # that follows "leaving" should be consistent with the translation provided
    # for the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving acknowledgments."),
)

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_AFTERWORD = presentables.Message("leaving-afterword", C_("role", "leaving afterword."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_APPENDIX = presentables.Message("leaving-appendix", C_("role", "leaving appendix."))

LEAVING_BIBLIOGRAPHY = presentables.Message(
    "leaving-bibliography",
    # Translators: This message is presented when a user is navigating within
    # a document container and then navigates out of it. The word or phrase
    # that follows "leaving" should be consistent with the translation provided
    # for the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving bibliography."),
)

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_CHAPTER = presentables.Message("leaving-chapter", C_("role", "leaving chapter."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_COLOPHON = presentables.Message("leaving-colophon", C_("role", "leaving colophon."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_CONCLUSION = presentables.Message("leaving-conclusion", C_("role", "leaving conclusion."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_CREDIT = presentables.Message("leaving-credit", C_("role", "leaving credit."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_CREDITS = presentables.Message("leaving-credits", C_("role", "leaving credits."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_DEDICATION = presentables.Message("leaving-dedication", C_("role", "leaving dedication."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_ENDNOTES = presentables.Message("leaving-endnotes", C_("role", "leaving endnotes."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_EPIGRAPH = presentables.Message("leaving-epigraph", C_("role", "leaving epigraph."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_EPILOGUE = presentables.Message("leaving-epilogue", C_("role", "leaving epilogue."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_ERRATA = presentables.Message("leaving-errata", C_("role", "leaving errata."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_EXAMPLE = presentables.Message("leaving-example", C_("role", "leaving example."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_FOREWORD = presentables.Message("leaving-foreword", C_("role", "leaving foreword."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_GLOSSARY = presentables.Message("leaving-glossary", C_("role", "leaving glossary."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_INDEX = presentables.Message("leaving-index", C_("role", "leaving index."))

LEAVING_INTRODUCTION = presentables.Message(
    "leaving-introduction",
    # Translators: This message is presented when a user is navigating within
    # a document container and then navigates out of it. The word or phrase
    # that follows "leaving" should be consistent with the translation provided
    # for the corresponding term with context "role" found in object_properties.py
    C_("role", "leaving introduction."),
)

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_PAGELIST = presentables.Message("leaving-pagelist", C_("role", "leaving page list."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_PART = presentables.Message("leaving-part", C_("role", "leaving part."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_PREFACE = presentables.Message("leaving-preface", C_("role", "leaving preface."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_PROLOGUE = presentables.Message("leaving-prologue", C_("role", "leaving prologue."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_PULLQUOTE = presentables.Message("leaving-pullquote", C_("role", "leaving pullquote."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_QNA = presentables.Message("leaving-qna", C_("role", "leaving QNA."))

# Translators: This message is presented when a user is navigating within a
# suggestion and then navigates out of it. A "suggestion" is a container with
# a proposed change. This change can include the insertion and/or deletion
# of content, and would typically be seen in a collaborative editor, such as
# in Google Docs.
LEAVING_SUGGESTION = presentables.Message("leaving-suggestion", C_("role", "leaving suggestion."))

# Translators: This message is presented when a user is navigating within
# a document container and then navigates out of it. The word or phrase
# that follows "leaving" should be consistent with the translation provided
# for the corresponding term with context "role" found in object_properties.py
LEAVING_TOC = presentables.Message("leaving-toc", C_("role", "leaving table of contents."))

# Translators: Orca has a "Learn Mode" that will allow the user to type any key
# on the keyboard and hear what the effects of that key would be.  The effects
# might be what Orca would do if it had a handler for the particular key
# combination, or they might just be to echo the name of the key if Orca doesn't
# have a handler. This message is what is presented in speech and braille when
# exiting Learn Mode.
LEARN_MODE_STOP = presentables.Message("learn-mode-stop", _("Exiting learn mode."))

# Translators: this indicates that this piece of text is a hypertext link.
LINK = presentables.Message("link", _("link"))

# Translators: this is an indication that a given link points to an object
# that is on the same page.
LINK_SAME_PAGE = presentables.Message("link-same-page", _("same page"))

# Translators: this is an indication that a given link points to an object
# that is at the same site (but not on the same page as the link).
LINK_SAME_SITE = presentables.Message("link-same-site", _("same site"))

# Translators: this is an indication that a given link points to an object
# that is at a different site than that of the link.
LINK_DIFFERENT_SITE = presentables.Message("link-different-site", _("different site"))

# Translators: this refers to a link to a file, where the first item is the
# protocol (ftp, ftps, or file) and the second item the name of the file being
# linked to.
LINK_TO_FILE = presentables.Message("link-to-file", _("%(uri)s link to %(file)s"), ("uri", "file"))

# Translators: this message conveys the protocol of a link eg. http, mailto.
LINK_WITH_PROTOCOL = presentables.Message("link-with-protocol", _("%s link"), ("protocol",))

LINK_WITH_PROTOCOL_VISITED = presentables.Message(
    "link-with-protocol-visited",
    # Translators: this message conveys the protocol of a link eg. http, mailto.
    # along with the visited state of that link.
    _("visited %s link"),
    ("protocol",),
)

# Translators: Orca presents this brief message when the user reaches the
# bottom of a list of messages, such as a chat history or notifications.
LIST_BOTTOM = presentables.Message("list-bottom", _("Bottom"))

# Translators: Orca presents this brief message when the user reaches the
# top of a list of messages, such as a chat history or notifications.
LIST_TOP = presentables.Message("list-top", _("Top"))

LIVE_REGIONS_ALL_OFF = presentables.Message(
    "live-regions-all-off",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # The "politeness" level is an indication of when the user wishes to be notified
    # about a change to live region content. Examples include: never ("off"), when
    # idle ("polite"), and when there is a change ("assertive"). Orca has several
    # features to facilitate accessing live regions. This message is presented to
    # inform the user that Orca's live region's "politeness" level has changed to
    # "off" for all of the live regions.
    _("All live regions set to off"),
)

LIVE_REGIONS_ALL_RESTORED = presentables.Message(
    "live-regions-all-restored",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # The "politeness" level is an indication of when the user wishes to be notified
    # about a change to live region content. Examples include: never ("off"), when
    # idle ("polite"), and when there is a change ("assertive"). Orca has several
    # features to facilitate accessing live regions. This message is presented to
    # inform the user that Orca's live region's "politeness" level for all live
    # regions has been restored to their original values.
    _("live regions politeness levels restored"),
)

LIVE_REGIONS_LEVEL_ASSERTIVE = presentables.Message(
    "live-regions-level-assertive",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # The "politeness" level is an indication of when the user wishes to be notified
    # about a change to live region content. Examples include: never ("off"), when
    # idle ("polite"), and when there is a change ("assertive"). Orca has several
    # features to facilitate accessing live regions. This message is presented to
    # inform the user that Orca's live region's "politeness" level has changed for
    # the current live region.
    _("setting live region to assertive"),
)

LIVE_REGIONS_LEVEL_OFF = presentables.Message(
    "live-regions-level-off",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # The "politeness" level is an indication of when the user wishes to be notified
    # about a change to live region content. Examples include: never ("off"), when
    # idle ("polite"), and when there is a change ("assertive"). Orca has several
    # features to facilitate accessing live regions. This message is presented to
    # inform the user that Orca's live region's "politeness" level has changed for
    # the current live region.
    _("setting live region to off"),
)

LIVE_REGIONS_LEVEL_POLITE = presentables.Message(
    "live-regions-level-polite",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # The "politeness" level is an indication of when the user wishes to be notified
    # about a change to live region content. Examples include: never ("off"), when
    # idle ("polite"), and when there is a change ("assertive"). Orca has several
    # features to facilitate accessing live regions. This message is presented to
    # inform the user that Orca's live region's "politeness" level has changed for
    # the current live region.
    _("setting live region to polite"),
)

# Translators: A live region is an area of a web page that is periodically
# updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
# Orca has several features to facilitate accessing live regions. This message
# is presented in response to a command that toggles whether or not Orca pays
# attention to changes in live regions.
LIVE_REGIONS_DISABLED = presentables.Message("live-regions-disabled", _("Live regions disabled"))

# Translators: A live region is an area of a web page that is periodically
# updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
# Orca has several features to facilitate accessing live regions. This message
# is presented in response to a command that toggles whether or not Orca pays
# attention to changes in live regions.
LIVE_REGIONS_ENABLED = presentables.Message("live-regions-enabled", _("Live regions enabled"))

LIVE_REGIONS_SUPPORT_DISABLED = presentables.Message(
    "live-regions-support-disabled",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # Orca has several features to facilitate accessing live regions. This message
    # is presented when the user attempts to perform a live region command, but
    # live region support is disabled.
    _("Live region support is disabled"),
)

LIVE_REGIONS_NO_MESSAGES = presentables.Message(
    "live-regions-no-messages",
    # Translators: A live region is an area of a web page that is periodically
    # updated, e.g. stock ticker. https://w3c.github.io/aria/#dfn-live-region
    # Orca has several features to facilitate accessing live regions. This message
    # is presented when the user tries to navigate through live region messages,
    # but there are no messages to navigate.
    _("No live region messages"),
)

LOCATION_NOT_FOUND_FULL = presentables.Message(
    "location-not-found-full",
    # Translators: Orca has a command that allows the user to move the mouse pointer
    # to the current object. This is a detailed message which will be presented if
    # for some reason Orca cannot identify/find the current location.
    _("Could not find current location."),
)

CHARACTER_FORMATTING_NOT_AVAILABLE = presentables.Message(
    "character-formatting-not-available",
    # Translators: Orca has a command which presents formatting information for the
    # current text character. Examples of this information include font family, font
    # size, bold, italic, underline, foreground color, and background color. This
    # message is presented when the current character does not expose any formatting
    # information to Orca.
    _("Character format unknown."),
)

CHARACTER_FORMATTING_DEFAULT = presentables.Message(
    "character-formatting-default",
    # Translators: Orca has a command which presents formatting information for the
    # current text character. Examples of this information include font family, font
    # size, bold, italic, underline, foreground color, and background color. This
    # message is presented when Orca obtains formatting information, but none of the
    # formatting attributes configured to be presented differ from their default
    # values.
    _("Default character format."),
)

LOCKING_KEY_STATE_OFF = presentables.Message(
    "locking-key-state-off",
    # Translators: This string is used to present the state of a locking key, such
    # as Caps Lock. If Caps Lock is "off", then letters typed will appear in
    # lowercase; if Caps Lock is "on", they will instead appear in uppercase. This
    # string is also applied to Num Lock and potentially will be applied to similar
    # keys in the future.
    C_("locking key state", "off"),
)

# Translators: This string is used to present the state of a locking key, such
# as Caps Lock. If Caps Lock is "off", then letters typed will appear in
# lowercase; if Caps Lock is "on", they will instead appear in uppercase. This
# string is also applied to Num Lock and potentially will be applied to similar
# keys in the future.
LOCKING_KEY_STATE_ON = presentables.Message("locking-key-state-on", C_("locking key state", "on"))

MODIFIER_KEYS_STATE_UNAVAILABLE = presentables.Message(
    "modifier-keys-state-unavailable",
    # Translators: Orca has a command to present the state of modifier keys. This message
    # is presented if the modifier key state cannot be obtained from the system.
    _("Modifier key state is not available."),
)

# Translators: This is to inform the user of the presence of the red squiggly
# line which indicates that a given word is not spelled correctly.
MISSPELLED = presentables.Message("misspelled", _("misspelled"))

# Translators: Orca tries to provide more compelling output of the spell check
# dialog in some applications. The first thing it does is let the user know
# what the misspelled word is.
MISSPELLED_WORD = presentables.Message("misspelled-word", _("Misspelled word: %s"), ("word",))

MISSPELLED_WORD_CONTEXT = presentables.Message(
    "misspelled-word-context",
    # Translators: Orca tries to provide more compelling output of the spell check
    # dialog in some applications. The second thing it does is give the phrase
    # containing the misspelled word in the document. This is known as the context.
    _("Context is %s"),
    ("context",),
)

# Translators: Orca has a number of commands that override the default
# behavior within an application. For instance, on a web page, "h" moves
# you to the next heading. What should happen when you press an "h" in
# an entry on a web page depends: If you want to resume reading content,
# "h" should move to the next heading; if you want to enter text, "h"
# should not move you to the next heading. Similarly, if you are
# at the bottom of an entry and press Down arrow, should you leave the
# entry? Again, it depends on if you want to resume reading content or
# if you are editing the text in the entry. Because Orca doesn't know
# what you want to do, it has two modes: In browse mode, Orca treats
# key presses as commands to read the content; in focus mode, Orca treats
# key presses as something that should be handled by the focused widget.
# This string is the message presented when Orca switches to browse mode.
MODE_BROWSE = presentables.Message("mode-browse", _("Browse mode"))

# Translators: Orca has a number of commands that override the default
# behavior within an application. For instance, on a web page, "h" moves
# you to the next heading. What should happen when you press an "h" in
# an entry on a web page depends: If you want to resume reading content,
# "h" should move to the next heading; if you want to enter text, "h"
# should not move you to the next heading. Similarly, if you are
# at the bottom of an entry and press Down arrow, should you leave the
# entry? Again, it depends on if you want to resume reading content or
# if you are editing the text in the entry. Because Orca doesn't know
# what you want to do, it has two modes: In browse mode, Orca treats
# key presses as commands to read the content; in focus mode, Orca treats
# key presses as something that should be handled by the focused widget.
# This string is the message presented when Orca switches to focus mode.
MODE_FOCUS = presentables.Message("mode-focus", _("Focus mode"))

# Translators: (Please see the previous, detailed translator notes about
# Focus mode and Browse mode.) In order to minimize the amount of work Orca
# users need to do to switch between focus mode and browse mode, Orca attempts
# to automatically switch to the mode which is appropriate to the current
# web element. Sometimes, however, this automatic mode switching is not what
# the user wants. A good example being web apps which have their own keyboard
# navigation and use interaction model. As a result, Orca has a command which
# enables setting a "sticky" focus mode which disables all automatic toggling.
# This string is the message presented when Orca switches to sticky focus mode.
MODE_FOCUS_IS_STICKY = presentables.Message("mode-focus-is-sticky", _("Focus mode is sticky."))

# Translators: (Please see the previous, detailed translator notes about
# Focus mode and Browse mode.) In order to minimize the amount of work Orca
# users need to do to switch between focus mode and browse mode, Orca attempts
# to automatically switch to the mode which is appropriate to the current
# web element. Sometimes, however, this automatic mode switching is not what
# the user wants. A good example being web apps which have their own keyboard
# navigation and use interaction model. As a result, Orca has a command which
# enables setting a "sticky" browse mode which disables all automatic toggling.
# This string is the message presented when Orca switches to sticky browse mode.
MODE_BROWSE_IS_STICKY = presentables.Message("mode-browse-is-sticky", _("Browse mode is sticky."))

# Translators: Orca has two modes for reading web pages and similar content:
# focus mode and browse mode. Focus mode passes key presses to the application
# for handling. Browse mode intercepts keys for Orca commands and caret navigation.
# This string is the message presented when the user tries to toggle browse mode
# and is not in document content where this mode is applicable.
DOCUMENT_NOT_IN_A = presentables.Message("document-not-in-a", _("Not in a document."))

# Translators: When presenting the content of a line on a web page, Orca by
# default presents the full line, including any links or form fields on that
# line, in order to reflect the on-screen layout as seen by sighted users.
# Not all users like this presentation, however, and prefer to have objects
# treated as if they were on individual lines, such as is done by Windows
# screen readers, so that unrelated objects (e.g. links in a navbar) are not
# all jumbled together. As a result, this is now configurable. If layout mode
# is enabled, Orca will present the full line as it appears on the screen; if
# it is disabled, Orca will treat each object as if it were on a separate line,
# both for presentation and navigation. This string is presented when the user
# switches to layout mode via an Orca command.
MODE_LAYOUT = presentables.Message("mode-layout", _("Layout mode."))

# Translators: When presenting the content of a line on a web page, Orca by
# default presents the full line, including any links or form fields on that
# line, in order to reflect the on-screen layout as seen by sighted users.
# Not all users like this presentation, however, and prefer to have objects
# treated as if they were on individual lines, such as is done by Windows
# screen readers, so that unrelated objects (e.g. links in a navbar) are not
# all jumbled together. As a result, this is now configurable. If layout mode
# is enabled, Orca will present the full line as it appears on the screen; if
# it is disabled, Orca will treat each object as if it were on a separate line,
# both for presentation and navigation. This string is presented when the user
# toggles layout mode off via an Orca command and switches to the aforementioned
# object-based presentation.
MODE_OBJECT = presentables.Message("mode-object", _("Object mode."))

# Translators: Orca supports desktop and laptop keyboard layouts. This message
# is presented when the user switches to the desktop keyboard layout.
KEYBOARD_LAYOUT_DESKTOP = presentables.Message("keyboard-layout-desktop", _("Desktop layout."))

# Translators: Orca supports desktop and laptop keyboard layouts. This message
# is presented when the user switches to the laptop keyboard layout.
KEYBOARD_LAYOUT_LAPTOP = presentables.Message("keyboard-layout-laptop", _("Laptop layout."))

# Translators: This message is presented to the user when the command to move
# the mouse pointer to a particular object is believed to have succeeded.
MOUSE_MOVED_SUCCESS = presentables.Message("mouse-moved-success", _("Pointer moved to object."))

# Translators: Orca has a feature to speak the item under the pointer. This feature,
# known as mouse review, can be enabled and disabled via command. The following is
# the message which Orca will present when mouse review is toggled off via command.
MOUSE_REVIEW_DISABLED = presentables.Message("mouse-review-disabled", _("Mouse review disabled."))

# Translators: Orca has a feature to speak the item under the pointer. This feature,
# known as mouse review, can be enabled and disabled via command. The following is
# the message which Orca will present when mouse review is toggled on via command.
MOUSE_REVIEW_ENABLED = presentables.Message("mouse-review-enabled", _("Mouse review enabled."))

# Translators: the object navigator allows users to explore UI objects presented
# as a hierarchy. This message is spoken when the current node in the hierarchy
# has no children.
NAVIGATOR_NO_CHILDREN = presentables.Message("navigator-no-children", _("No children."))

# Translators: the object navigator allows users to explore UI objects presented
# as a hierarchy. This message is spoken when the current node in the hierarchy
# has no next sibling.
NAVIGATOR_NO_NEXT = presentables.Message("navigator-no-next", _("No next."))

# Translators: the object navigator allows users to explore UI objects presented
# as a hierarchy. This message is spoken when the current node in the hierarchy
# has no parent.
NAVIGATOR_NO_PARENT = presentables.Message("navigator-no-parent", _("No parent."))

# Translators: the object navigator allows users to explore UI objects presented
# as a hierarchy. This message is spoken when the current node in the hierarchy
# has no previous sibling.
NAVIGATOR_NO_PREVIOUS = presentables.Message("navigator-no-previous", _("No previous."))

NAVIGATOR_SIMPLIFIED_ENABLED = presentables.Message(
    "navigator-simplified-enabled",
    # Translators: the object navigator allows users to explore UI objects presented
    # as a hierarchy. This hierarchy can be simplified to aid with navigation. This
    # message is spoken when the simplified view is enabled.
    _("Simplified navigation enabled."),
)

NAVIGATOR_SIMPLIFIED_DISABLED = presentables.Message(
    "navigator-simplified-disabled",
    # Translators: the object navigator allows users to explore UI objects presented
    # as a hierarchy. This hierarchy can be simplified to aid with navigation. This
    # message is spoken when the simplified view is disabled.
    _("Simplified navigation disabled."),
)

NO_ACTIONS_FOUND_ON = presentables.Message(
    "no-actions-found-on",
    # Translators: Orca has a command which presents a menu with accessible actions
    # that can be performed on the current object. This is the message that Orca
    # presents when the object has no actions. The string substitution will be the
    # name of the object if it has a name (e.g. "OK" or "Close") or it's accessible,
    # localized rolename if it does not.
    _("No actions found on: %s"),
    ("name",),
)

# Translators: This is for navigating document content by moving from annotation
# to annotation. Annotations include content insertions, content deletions,
# suggestions, and highlights. This is a detailed message which will be presented to
# the user if no more annotations can be found.
NO_MORE_ANNOTATIONS = presentables.Message("no-more-annotations", _("No more annotations."))

# Translators: This is for navigating document content by moving from blockquote
# to blockquote. This is a detailed message which will be presented to the user
# if no more blockquotes can be found.
NO_MORE_BLOCKQUOTES = presentables.Message("no-more-blockquotes", _("No more blockquotes."))

# Translators: This is for navigating document content by moving from button
# to button. This is a detailed message which will be presented to the user
# if no more buttons can be found.
NO_MORE_BUTTONS = presentables.Message("no-more-buttons", _("No more buttons."))

# Translators: This is for navigating document content by moving from check
# box to check box. This is a detailed message which will be presented to the
# user if no more check boxes can be found.
NO_MORE_CHECK_BOXES = presentables.Message("no-more-check-boxes", _("No more check boxes."))

# Translators: This is for navigating document content by moving from 'large
# object' to 'large object'. A 'large object' is a logical chunk of text,
# such as a paragraph, a list, a table, etc. This is a detailed message which
# will be presented to the user if no more check boxes can be found.
NO_MORE_LARGE_OBJECTS = presentables.Message("no-more-large-objects", _("No more large objects."))

# Translators: This is for navigating document content by moving amongst web
# elements which have an "onClick" action. This is a detailed message which
# will be presented to the user if no more clickable elements can be found.
NO_MORE_CLICKABLES = presentables.Message("no-more-clickables", _("No more clickables."))

# Translators: This is for navigating document content by moving from combo
# box to combo box. This is a detailed message which will be presented to the
# user if no more combo boxes can be found.
NO_MORE_COMBO_BOXES = presentables.Message("no-more-combo-boxes", _("No more combo boxes."))

# Translators: This is for navigating document content by moving from entry
# to entry. This is a detailed message which will be presented to the user
# if no more entries can be found.
NO_MORE_ENTRIES = presentables.Message("no-more-entries", _("No more entries."))

# Translators: This is for navigating document content by moving from form
# field to form field. This is a detailed message which will be presented to
# the user if no more form fields can be found.
NO_MORE_FORM_FIELDS = presentables.Message("no-more-form-fields", _("No more form fields."))

# Translators: This is for navigating document content by moving from heading
# to heading. This is a detailed message which will be presented to the user
# if no more headings can be found.
NO_MORE_HEADINGS = presentables.Message("no-more-headings", _("No more headings."))

NO_MORE_HEADINGS_AT_LEVEL = presentables.Message(
    "no-more-headings-at-level",
    # Translators: This is for navigating document content by moving from heading
    # to heading at a particular level (i.e. only <h1> or only <h2>, etc.). This
    # is a detailed message which will be presented to the user if no more headings
    # at the desired level can be found.
    _("No more headings at level %d."),
    ("level",),
)

# Translators: This is for navigating document content by moving from iframe
# to iframe. This is a detailed message which will be presented to the user
# if no more iframes can be found.
NO_MORE_IFRAMES = presentables.Message("no-more-iframes", _("No more internal frames."))

# Translators: This is for navigating document content by moving from image
# to image. This is a detailed message which will be presented to the user
# if no more images can be found.
NO_MORE_IMAGES = presentables.Message("no-more-images", _("No more images."))

# Translators: This is for navigating document content by moving from landmark
# to landmark. ARIA role landmarks are the W3C defined HTML tag attribute 'role'
# used to identify important parts of a webpage like banners, main content,
# search, etc. This is a detailed message which will be presented to the user if
# no more landmarks can be found.
NO_MORE_LANDMARKS = presentables.Message("no-more-landmarks", _("No more landmarks."))

# Translators: This is for navigating document content by moving from link to
# link (regardless of visited state). This is a detailed message which will be
# presented to the user if no more links can be found.
NO_MORE_LINKS = presentables.Message("no-more-links", _("No more links."))

# Translators: This is for navigating document content by moving from bulleted/
# numbered list to bulleted/numbered list. This is a detailed message which will
# be presented to the user if no more lists can be found.
NO_MORE_LISTS = presentables.Message("no-more-lists", _("No more lists."))

# Translators: This is for navigating document content by moving from bulleted/
# numbered list item to bulleted/numbered list item. This is a detailed message
# which will be presented to the user if no more list items can be found.
NO_MORE_LIST_ITEMS = presentables.Message("no-more-list-items", _("No more list items."))

# Translators: This is for navigating document content by moving from live
# region to live region. A live region is an area of a web page that is
# periodically updated, e.g. stock ticker. This is a detailed message which
# will be presented to the user if no more live regions can be found. For
# more info, see https://w3c.github.io/aria/#dfn-live-region
NO_MORE_LIVE_REGIONS = presentables.Message("no-more-live-regions", _("No more live regions."))

# Translators: This is for navigating document content by moving from math
# expression to math expression. This is a detailed message which will be
# presented to the user if no more math expressions can be found.
NO_MORE_MATH = presentables.Message("no-more-math", _("No more math expressions."))

# Translators: This is for navigating document content by moving from paragraph
# to paragraph. This is a detailed message which will be presented to the user
# if no more paragraphs can be found.
NO_MORE_PARAGRAPHS = presentables.Message("no-more-paragraphs", _("No more paragraphs."))

# Translators: This is for navigating document content by moving from radio
# button to radio button. This is a detailed message which will be presented to
# the user if no more radio buttons can be found.
NO_MORE_RADIO_BUTTONS = presentables.Message("no-more-radio-buttons", _("No more radio buttons."))

# Translators: This is for navigating document content by moving from separator
# to separator (e.g. <hr> tags). This is a detailed message which will be
# presented to the user if no more separators can be found.
NO_MORE_SEPARATORS = presentables.Message("no-more-separators", _("No more separators."))

# Translators: This is for navigating document content by moving from table to
# to table. This is a detailed message which will be presented to the user if
# no more tables can be found.
NO_MORE_TABLES = presentables.Message("no-more-tables", _("No more tables."))

NO_MORE_UNVISITED_LINKS = presentables.Message(
    "no-more-unvisited-links",
    # Translators: This is for navigating document content by moving from unvisited
    # link to unvisited link. This is a detailed message which will be presented to
    # the user if no more unvisited links can be found.
    _("No more unvisited links."),
)

# Translators: This is for navigating document content by moving from visited
# link to visited link. This is a detailed message which will be presented to
# the user if no more visited links can be found.
NO_MORE_VISITED_LINKS = presentables.Message("no-more-visited-links", _("No more visited links."))

# Translators: Orca has a dedicated command to speak the currently-selected
# text. This message is what Orca will present if the user performs this
# command when no text is selected.
NO_SELECTED_TEXT = presentables.Message("no-selected-text", _("No selected text."))

# Translators: Orca has a dedicated command to speak detailed information
# about the currently-focused link. This message is what Orca will present
# if the user performs this command when not on a link.
NOT_ON_A_LINK = presentables.Message("not-on-a-link", _("Not on a link."))

# Translators: Orca has commands to navigate among objects by object type.
# When the user moves to a focusable object, such as a button, Orca grabs
# focus on the object. This should update the focus in the GUI, e.g. so the
# user could then use native application keyboard shortcuts (Tab, Space, Enter)
# to interact with the application. Unfortunately, not all apps support
# updating the focus in response to a grab. Therefore Orca will present this
# message to indicate that the focus was not updated.
NOT_FOCUSED = presentables.Message("not-focused", _("Not focused."))

# Translators: This is a brief message which Orca presents when the user gives
# a command to navigate to something or find something and the desired target
# cannot be found.
NOT_FOUND = presentables.Message("not-found", _("Not found"))

# Translators: This message alerts the user to the fact that what will be
# presented next came from a notification.
NOTIFICATION = presentables.Message("notification", _("Notification"))

NOTIFICATION_NO_MESSAGES = presentables.Message(
    "notification-no-messages",
    # Translators: This message is presented to the user when the notifications list
    # is empty.
    _("No notification messages"),
)

NUMBER_STYLE_DIGITS_BRIEF = presentables.Message(
    "number-style-digits-brief",
    # Translators: Orca has a setting through which users can control how a number is
    # spoken. The options are digits ("1 2 3") and words ("one hundred and twenty
    # three"). There is an associated Orca command for quickly toggling between the
    # two options. This string to be translated is the brief message spoken when the
    # user has enabled speaking numbers as digits.
    C_("number style", "digits"),
)

NUMBER_STYLE_DIGITS_FULL = presentables.Message(
    "number-style-digits-full",
    # Translators: Orca has a setting through which users can control how a number is
    # spoken. The options are digits ("1 2 3") and words ("one hundred and twenty
    # three"). There is an associated Orca command for quickly toggling between the
    # two options. This string to be translated is the verbose message spoken when
    # the user has enabled speaking numbers as digits.
    _("Speak numbers as digits."),
)

NUMBER_STYLE_WORDS_BRIEF = presentables.Message(
    "number-style-words-brief",
    # Translators: Orca has a setting through which users can control how a number is
    # spoken. The options are digits ("1 2 3") and words ("one hundred and twenty
    # three"). There is an associated Orca command for quickly toggling between the
    # two options. This string to be translated is the brief message spoken when the
    # user has enabled speaking numbers as words.
    C_("number style", "words"),
)

NUMBER_STYLE_WORDS_FULL = presentables.Message(
    "number-style-words-full",
    # Translators: Orca has a setting through which users can control how a number is
    # spoken. The options are digits ("1 2 3") and words ("one hundred and twenty
    # three"). There is an associated Orca command for quickly toggling between the
    # two options. This string to be translated is the verbose message spoken when
    # the user has enabled speaking numbers as words.
    _("Speak numbers as words."),
)

# Translators: This brief message is presented to indicate the state of widgets
# (checkboxes, push buttons, toggle buttons) on a toolbar which are associated
# with text formatting (bold, italics, underlining, justification, etc.).
OFF = presentables.Message("off", _("off"))

# Translators: This brief message is presented to indicate the state of widgets
# (checkboxes, push buttons, toggle buttons) on a toolbar which are associated
# with text formatting (bold, italics, underlining, justification, etc.).
ON = presentables.Message("on", _("on"))

# Translators: This message is presented to the user when a web page or similar
# item has started loading.
PAGE_LOADING_START = presentables.Message("page-loading-start", _("Loading.  Please wait."))

# Translators: This message is presented to the user when a web page or similar
# item has finished loading.
PAGE_LOADING_END = presentables.Message("page-loading-end", _("Finished loading."))

PAGE_LOADING_END_NAMED = presentables.Message(
    "page-loading-end-named",
    # Translators: This message is presented to the user when a web page or similar
    # item has finished loading. The string substitution is for the name of the
    # object which has just finished loading (most likely the page's title).
    _("Finished loading %s."),
    ("name",),
)

# Translators: This message is presented to the user when the page of the
# current document changes, e.g. as a result of navigation or scrolling.
# The string substitution is the number of the current page.
PAGE_NUMBER = presentables.Message("page-number", _("Page %d"), ("page",))

# Translators: When the user loads a new web page, they can optionally have Orca
# automatically summarize details about the page, such as the number of elements
# (landmarks, forms, links, tables, etc.). The following string precedes the
# presentation of the summary. The string substitution is a list of items, such
# as "10 headings, 1 form, 52 links".
PAGE_SUMMARY_PREFIX = presentables.Message("page-summary-prefix", _("Page has %s."), ("summary",))

# Translators: This is a detailed message which will be presented as the user
# cycles amongst his/her saved profiles. A "profile" is a collection of settings
# which apply to a given task, such as a "Spanish" profile which would use
# Spanish text-to-speech and Spanish braille and selected when reading Spanish
# content. The string representing the profile name is created by the user.
PROFILE_CHANGED = presentables.Message("profile-changed", _("Profile set to %s."), ("name",))

# Translators: This is an error message presented when the user attempts to
# cycle among his/her saved profiles, but no profiles can be found. A profile
# is a collection of settings which apply to a given task, such as a "Spanish"
# profile which would use Spanish text-to-speech and Spanish braille and
# selected when reading Spanish content.
PROFILE_NOT_FOUND = presentables.Message("profile-not-found", _("No profiles found."))

# Translators: This message will be presented when the user requests the
# name of the currently active profile. A profile is a collection of settings
# which apply to a given task, such as a "Spanish" profile which would use
# Spanish text-to-speech and Spanish braille.
PROFILE_CURRENT = presentables.Message("profile-current", _("Current profile is %s."), ("name",))

PROGRESS_BAR_NUMBER = presentables.Message(
    "progress-bar-number",
    # Translators: this is an index value so that we can present value changes
    # regarding a specific progress bar in environments where there are multiple
    # progress bars (e.g. in the Firefox downloads dialog).
    _("Progress bar %d."),
    ("number",),
)

PUNCTUATION_ALL_BRIEF = presentables.Message(
    "punctuation-all-brief",
    # Translators: This brief message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    C_("spoken punctuation", "All"),
)

PUNCTUATION_ALL_FULL = presentables.Message(
    "punctuation-all-full",
    # Translators: This detailed message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    _("Punctuation level set to all."),
)

PUNCTUATION_MOST_BRIEF = presentables.Message(
    "punctuation-most-brief",
    # Translators: This brief message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    C_("spoken punctuation", "Most"),
)

PUNCTUATION_MOST_FULL = presentables.Message(
    "punctuation-most-full",
    # Translators: This detailed message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    _("Punctuation level set to most."),
)

PUNCTUATION_NONE_BRIEF = presentables.Message(
    "punctuation-none-brief",
    # Translators: This brief message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    C_("spoken punctuation", "None"),
)

PUNCTUATION_NONE_FULL = presentables.Message(
    "punctuation-none-full",
    # Translators: This detailed message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    _("Punctuation level set to none."),
)

PUNCTUATION_SOME_BRIEF = presentables.Message(
    "punctuation-some-brief",
    # Translators: This brief message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    C_("spoken punctuation", "Some"),
)

PUNCTUATION_SOME_FULL = presentables.Message(
    "punctuation-some-full",
    # Translators: This detailed message will be presented as the user cycles
    # through the different levels of spoken punctuation. The options are:
    # All punctuation marks will be spoken, None will be spoken, Most will be
    # spoken, or Some will be spoken.
    _("Punctuation level set to some."),
)

APP_PREFERENCES_UNAVAILABLE = presentables.Message(
    "app-preferences-unavailable",
    # Translators: Orca lets users customize screen reader settings for a specific
    # application. This message is presented when the user asks to open those
    # preferences but Orca cannot identify the current application.
    _("Cannot open preferences for an unknown application."),
)

# Translators: This message is presented to the user when Orca's preferences
# have been reloaded.
SETTINGS_RELOADED = presentables.Message("settings-reloaded", _("Screen reader settings reloaded."))

# Translators: Orca has a dedicated command to speak the currently-selected
# text. This message is spoken by Orca before speaking the text which is
# selected. The string substitution is for the selected text.
SELECTED_TEXT_IS = presentables.Message("selected-text-is", _("Selected text is: %s"), ("text",))

# Translators: Orca normal speaks the text which was just deleted from a
# document via command. Depending on the circumstances, that might be a
# large string. Therefore, if the text which has just been deleted from a
# document matches the previously-selected contents, Orca will indicate that
# fact instead of presenting the full string which was just deleted.
SELECTION_DELETED = presentables.Message("selection-deleted", _("Selection deleted."))

# Translators: Orca normal speaks the text which was just inserted into a
# document via command. Depending on the circumstances, that might be a
# large string. Therefore, if the text which has just been inserted into a
# document is also already selected, it is likely that the insertion is
# due to having been restored (e.g. the user selected text, deleted it,
# and then pressed Ctrl+Z to undo that deletion). In this instance, Orca
# will indicate the restoration rather than presenting the full string
# which was just inserted.
SELECTION_RESTORED = presentables.Message("selection-restored", _("Selection restored."))

# Translators: This message is presented to the user when text had been
# selected in a document and no longer is, e.g. as the result of navigating
# without holding down the shift key.
SELECTION_REMOVED = presentables.Message("selection-removed", _("Text unselected."))

SIZE_AND_POSITION_BRIEF = presentables.Message(
    "size-and-position-brief",
    # Translators: Orca has a command which presents the size and position of the
    # current object in pixels. This string refers to the brief/non-verbose output
    # presented in response to the command. The string substitutions are all for
    # quantities (in pixels).
    _("Size: %d, %d. Location: %d, %d."),
    ("width", "height", "x", "y"),
)

SIZE_AND_POSITION_FULL = presentables.Message(
    "size-and-position-full",
    # Translators: Orca has a command which presents the size and position of the
    # current object in pixels. This string refers to the full/verbose output
    # presented in response to the command. The string substitutions are all for
    # quantities (in pixels).
    _("Width: %d. Height: %d. %d from left. %d from top."),
    ("width", "height", "x", "y"),
)

# Translators: This message is presented to the user when speech synthesis
# has been temporarily turned off.
SPEECH_DISABLED = presentables.Message("speech-disabled", _("Speech disabled."))

# Translators: This message is presented to the user when speech synthesis
# has been turned back on.
SPEECH_ENABLED = presentables.Message("speech-enabled", _("Speech enabled."))

BRAILLE_MONITOR_ENABLED = presentables.Message(
    "braille-monitor-enabled",
    # Translators: The on-screen braille display is a graphical window that displays a
    # visual representation of what would be shown on a connected braille display,
    # including the braille dots and the text characters they correspond to. This
    # message is presented to the user when the on-screen braille display has been
    # turned on.
    _("On-screen braille enabled."),
)

BRAILLE_MONITOR_DISABLED = presentables.Message(
    "braille-monitor-disabled",
    # Translators: The on-screen braille display is a graphical window that displays a
    # visual representation of what would be shown on a connected braille display,
    # including the braille dots and the text characters they correspond to. This
    # message is presented to the user when the on-screen braille display has been
    # turned off.
    _("On-screen braille disabled."),
)

SPEECH_MONITOR_ENABLED = presentables.Message(
    "speech-monitor-enabled",
    # Translators: The on-screen speech display is a graphical window that displays a
    # scrolling log of all text spoken by the screen reader. This message is presented
    # to the user when the on-screen speech display has been turned on.
    _("On-screen speech enabled."),
)

SPEECH_MONITOR_DISABLED = presentables.Message(
    "speech-monitor-disabled",
    # Translators: The on-screen speech display is a graphical window that displays a
    # scrolling log of all text spoken by the screen reader. This message is presented
    # to the user when the on-screen speech display has been turned off.
    _("On-screen speech disabled."),
)

SLEEP_MODE_DISABLED_FOR = presentables.Message(
    "sleep-mode-disabled-for",
    # Translators: Orca has a sleep mode which causes Orca to essentially behave as
    # if it were not running for a given application. Some use cases include self-
    # voicing apps with associated commands (e.g. ChromeVox) and VMs. In the former
    # case, the self-voicing app is expected to provide all needed commands as well
    # as speech and braille. In the latter case, we want to ensure that Orca's
    # commands and speech/braille do not interfere with that of the VM and any
    # screen reader being used in that VM. Thus when an application is being used
    # in sleep mode, nearly all Orca commands become unbound/free, and nothing is
    # spoken or brailled. But if the user toggles sleep mode off or switches to
    # another application window, Orca commands, speech, and braille immediately
    # resume working. This string is the message Orca presents when sleep mode is
    # disabled by the user. The string substitution is the name of the application.
    # For example "Sleep mode disabled for VirtualBox."
    _("Sleep mode disabled for %s."),
    ("application",),
)

SLEEP_MODE_ENABLED_FOR = presentables.Message(
    "sleep-mode-enabled-for",
    # Translators: Orca has a sleep mode which causes Orca to essentially behave as
    # if it were not running for a given application. Some use cases include self-
    # voicing apps with associated commands (e.g. ChromeVox) and VMs. In the former
    # case, the self-voicing app is expected to provide all needed commands as well
    # as speech and braille. In the latter case, we want to ensure that Orca's
    # commands and speech/braille do not interfere with that of the VM and any
    # screen reader being used in that VM. Thus when an application is being used
    # in sleep mode, nearly all Orca commands become unbound/free, and nothing is
    # spoken or brailled. But if the user toggles sleep mode off or switches to
    # another application window, Orca commands, speech, and braille immediately
    # resume working. This string is the message Orca presents when sleep mode is
    # enabled by the user. The string substitution is the name of the application.
    # For example "Sleep mode enabled for VirtualBox."
    _("Sleep mode enabled for %s."),
    ("application",),
)

SLEEP_MODE_DISABLED_FOR_UNKNOWN_APP = presentables.Message(
    "sleep-mode-disabled-for-unknown-app",
    # Translators: Orca has a sleep mode which causes Orca to essentially behave as
    # if it were not running for a given application. Some use cases include self-
    # voicing apps with associated commands (e.g. ChromeVox) and VMs. In the former
    # case, the self-voicing app is expected to provide all needed commands as well
    # as speech and braille. In the latter case, we want to ensure that Orca's
    # commands and speech/braille do not interfere with that of the VM and any
    # screen reader being used in that VM. Thus when an application is being used
    # in sleep mode, nearly all Orca commands become unbound/free, and nothing is
    # spoken or brailled. But if the user toggles sleep mode off or switches to
    # another application window, Orca commands, speech, and braille immediately
    # resume working. This string is the message Orca presents when sleep mode is
    # disabled by the user and Orca cannot identify the application because it
    # provides no accessibility information.
    _("Sleep mode disabled for an unknown application."),
)

SLEEP_MODE_ENABLED_FOR_UNKNOWN_APP = presentables.Message(
    "sleep-mode-enabled-for-unknown-app",
    # Translators: Orca has a sleep mode which causes Orca to essentially behave as
    # if it were not running for a given application. Some use cases include self-
    # voicing apps with associated commands (e.g. ChromeVox) and VMs. In the former
    # case, the self-voicing app is expected to provide all needed commands as well
    # as speech and braille. In the latter case, we want to ensure that Orca's
    # commands and speech/braille do not interfere with that of the VM and any
    # screen reader being used in that VM. Thus when an application is being used
    # in sleep mode, nearly all Orca commands become unbound/free, and nothing is
    # spoken or brailled. But if the user toggles sleep mode off or switches to
    # another application window, Orca commands, speech, and braille immediately
    # resume working. This string is the message Orca presents when sleep mode is
    # enabled by the user and Orca cannot identify the application because it
    # provides no accessibility information.
    _("Sleep mode enabled for an unknown application."),
)

# Translators: This string announces speech rate change.
SPEECH_FASTER = presentables.Message("speech-faster", _("faster."))

# Translators: This string announces speech rate change.
SPEECH_SLOWER = presentables.Message("speech-slower", _("slower."))

# Translators: This string announces speech pitch change.
SPEECH_HIGHER = presentables.Message("speech-higher", _("higher."))

# Translators: This string announces speech pitch change.
SPEECH_LOWER = presentables.Message("speech-lower", _("lower."))

# Translators: This string announces speech volume change.
SPEECH_LOUDER = presentables.Message("speech-louder", _("louder."))

# Translators: This string announces speech volume change.
SPEECH_SOFTER = presentables.Message("speech-softer", _("softer."))

# Translators: This string announces speech inflection (pitch range) change.
SPEECH_MORE_INFLECTION = presentables.Message("speech-more-inflection", _("more inflection."))

# Translators: This string announces speech inflection (pitch range) change.
SPEECH_LESS_INFLECTION = presentables.Message("speech-less-inflection", _("less inflection."))

SPEECH_VERBOSITY_BRIEF = presentables.Message(
    "speech-verbosity-brief",
    # Translators: Orca's verbosity levels control how much (or how little)
    # Orca will speak when presenting objects as the user navigates within
    # applications and reads content. The two levels are "brief" and "verbose".
    # The following string is a message spoken to the user upon toggling
    # this setting via command.
    C_("Speech", "Verbosity level: brief"),
)

SPEECH_VERBOSITY_VERBOSE = presentables.Message(
    "speech-verbosity-verbose",
    # Translators: Orca's verbosity levels control how much (or how little)
    # Orca will speak when presenting objects as the user navigates within
    # applications and reads content. The two levels are "brief" and "verbose".
    # The following string is a message spoken to the user upon toggling
    # this setting via command.
    C_("Speech", "Verbosity level: verbose"),
)

# Translators: This message is presented to the user when Orca is launched.
START_ORCA = presentables.Message("start-orca", _("Screen reader on."))

# Translators: This message is presented to the user when Orca is quit.
STOP_ORCA = presentables.Message("stop-orca", _("Screen reader off."))

STATUS_BAR_NOT_FOUND_FULL = presentables.Message(
    "status-bar-not-found-full",
    # Translators: Orca has a command to present the contents of the status bar.
    # This is a detailed message which will be presented if Orca cannot find the
    # status bar (e.g. because there isn't one).
    _("Status bar not found"),
)

# Translators: the Orca "Find" dialog allows a user to search for text in a
# window and then move focus to that text.  For example, they may want to find
# the "OK" button.  This message lets them know a string they were searching
# for was not found.
STRING_NOT_FOUND = presentables.Message("string-not-found", _("string not found"))

STRUCTURAL_NAVIGATION_KEYS_OFF = presentables.Message(
    "structural-navigation-keys-off",
    # Translators: The structural navigation keys are designed to move around in
    # a document or other container by object type. H moves you to the next heading,
    # Shift H to the previous heading, T to the next table, and so on. This message
    # is presented when the user disables the structural navigation feature of Orca.
    _("Structural navigation disabled"),
)

STRUCTURAL_NAVIGATION_KEYS_DOCUMENT = presentables.Message(
    "structural-navigation-keys-document",
    # Translators: The structural navigation keys are designed to move around in
    # a document or other container by object type. H moves you to the next heading,
    # Shift H to the previous heading, T to the next table, and so on. This message
    # is presented when the user enables the structural navigation feature for
    # navigating within the current document.
    _("Document mode"),
)

STRUCTURAL_NAVIGATION_KEYS_GUI = presentables.Message(
    "structural-navigation-keys-gui",
    # Translators: The structural navigation keys are designed to move around in
    # a document or other container by object type. H moves you to the next heading,
    # Shift H to the previous heading, T to the next table, and so on. This message
    # is presented when the user enables the structural navigation feature for
    # navigating within the GUI of the current application.
    _("GUI mode"),
)

STRUCTURAL_NAVIGATION_NOT_SUPPORTED_FULL = presentables.Message(
    "structural-navigation-not-supported-full",
    # Translators: Orca has a command that allows the user to move to the next
    # structural navigation object. In Orca, "structural navigation" refers to
    # quickly moving through a container by jumping amongst objects of a given
    # type, such as from link to link, or from heading to heading, or from form
    # field to form field. In order for this functionality to work, Orca uses
    # the AtspiCollection interface. If an object claims to not support that
    # interface, Orca will present this message to the user to indicate that
    # structural navigation is not available. This is the detailed version.
    _("Not supported for this location."),
)

STRUCTURAL_NAVIGATION_NOT_SUPPORTED_BRIEF = presentables.Message(
    "structural-navigation-not-supported-brief",
    # Translators: Orca has a command that allows the user to move to the next
    # structural navigation object. In Orca, "structural navigation" refers to
    # quickly moving through a container by jumping amongst objects of a given
    # type, such as from link to link, or from heading to heading, or from form
    # field to form field. In order for this functionality to work, Orca uses
    # the AtspiCollection interface. If an object claims to not support that
    # interface, Orca will present this message to the user to indicate that
    # structural navigation is not available. This is the brief version.
    C_("structural navigation", "Not supported"),
)

TABLE_CELL_COORDINATES = presentables.Message(
    "table-cell-coordinates",
    # Translators: This message describes the (row, col) position of a table cell.
    _("Row %(row)d, column %(column)d."),
    ("row", "column"),
)

# Translators: When users are navigating a table, they sometimes want the entire
# row of a table read; other times they want just the current cell presented.
# This string is a message presented to the user when this setting is toggled.
TABLE_MODE_CELL = presentables.Message("table-mode-cell", _("Speak cell"))

# Translators: When users are navigating a table, they sometimes want the entire
# row of a table read; other times they want just the current cell presented.
# This string is a message presented to the user when this setting is toggled.
TABLE_MODE_ROW = presentables.Message("table-mode-row", _("Speak row"))

# Translators: a uniform table is one in which each table cell occupies one row
# and one column (i.e. a perfect grid). In contrast, a non-uniform table is one
# in which at least one table cell occupies more than one row and/or column.
TABLE_NON_UNIFORM = presentables.Message("table-non-uniform", _("Non-uniform"))

# Translators: This is for navigating document content by moving from table cell
# to table cell. If the user gives a table navigation command but is not in a
# table, presents this message.
TABLE_NOT_IN_A = presentables.Message("table-not-in-a", _("Not in a table."))

TABLE_NAVIGATION_DISABLED = presentables.Message(
    "table-navigation-disabled",
    # Translators: Orca has commands for navigating within a table, e.g. to the
    # next cell in a given direction. This string is the message that will be
    # presented when those commands are disabled.
    _("Table navigation disabled."),
)

TABLE_NAVIGATION_ENABLED = presentables.Message(
    "table-navigation-enabled",
    # Translators: Orca has commands for navigating within a table, e.g. to the
    # next cell in a given direction. This string is the message that will be
    # presented when those commands are enabled.
    _("Table navigation enabled."),
)

# Translators: Orca has a modal math navigation mode for exploring math
# expressions via MathCAT. This string is presented when entering that mode.
MATH_NAVIGATION_ENTERED = presentables.Message("math-navigation-entered", _("MathCAT on."))

# Translators: Orca has a modal math navigation mode for exploring math
# expressions via MathCAT. This string is presented when leaving that mode.
MATH_NAVIGATION_EXITED = presentables.Message("math-navigation-exited", _("MathCAT off."))

# Translators: Orca has a modal math navigation mode for exploring math
# expressions via MathCAT. This is presented when the user tries to enter
# math navigation but is not on a math element.
MATH_NAVIGATION_NOT_IN_MATH = presentables.Message("math-navigation-not-in-math", _("Not in math."))

MATH_NAVIGATION_ESCAPE_HINT = presentables.Message(
    "math-navigation-escape-hint",
    # Translators: Orca has a modal math navigation mode for exploring math
    # expressions via MathCAT. This hint is presented when the user reaches the
    # edge of the expression and cannot move further in the current direction.
    _("Press Escape to exit."),
)

# Translators: This is a message presented to users when the columns in a table
# have been reordered.
TABLE_REORDERED_COLUMNS = presentables.Message("table-reordered-columns", _("Columns reordered"))

# Translators: This is a message presented to users when the rows in a table
# have been reordered.
TABLE_REORDERED_ROWS = presentables.Message("table-reordered-rows", _("Rows reordered"))

# Translators: this is in reference to a column in a table. The substitution
# is the index (e.g. the first column is "column 1").
TABLE_COLUMN = presentables.Message("table-column", _("column %d"), ("column",))

TABLE_COLUMN_DETAILED = presentables.Message(
    "table-column-detailed",
    # Translators: this is in reference to a column in a table. If the user is in
    # the first column of a table with five columns, the position is "column 1 of 5"
    _("column %(index)d of %(total)d"),
    ("index", "total"),
)

# Translators: This is for navigating document content by moving from table cell
# to table cell. This is the message presented when the user attempts to move to
# the cell below the current cell and is already in the last row.
TABLE_COLUMN_BOTTOM = presentables.Message("table-column-bottom", _("Bottom of column."))

# Translators: This is for navigating document content by moving from table cell
# to table cell. This is the message presented when the user attempts to move to
# the cell above the current cell and is already in the first row.
TABLE_COLUMN_TOP = presentables.Message("table-column-top", _("Top of column."))

TABLE_COLUMN_SELECTED = presentables.Message(
    "table-column-selected",
    # Translators: this message is spoken to announce that a table column just became
    # selected (e.g as a result of navigation via Shift + Arrows). The string substitution
    # is the column label (e.g. "B").
    _("Column %s selected"),
    ("column",),
)

TABLE_COLUMN_RANGE_SELECTED = presentables.Message(
    "table-column-range-selected",
    # Translators: this message is spoken to announce that multiple table columns just
    # became selected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the label of the first column in the range. The second string
    # substitution is the label in the last column in the range. An example message for
    # Calc would be "Columns B through F selected".
    _("Columns %s through %s selected"),
    ("first", "last"),
)

TABLE_COLUMN_RANGE_UNSELECTED = presentables.Message(
    "table-column-range-unselected",
    # Translators: this message is spoken to announce that multiple table columns just
    # became unselected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the label of the first column in the range. The second string
    # substitution is the label in the last column in the range. An example message for
    # Calc would be "Columns B through F unselected".
    _("Columns %s through %s unselected"),
    ("first", "last"),
)

TABLE_COLUMN_UNSELECTED = presentables.Message(
    "table-column-unselected",
    # Translators: this message is spoken to announce that a table column just became
    # unselected (e.g as a result of navigation via Shift + Arrows). The string substitution
    # is the column label (e.g. "B").
    _("Column %s unselected"),
    ("column",),
)

# Translators: this is in reference to a row in a table. The substitution is
# the index (e.g. the first row is "row 1").
TABLE_ROW = presentables.Message("table-row", _("row %d"), ("row",))

TABLE_ROW_DETAILED = presentables.Message(
    "table-row-detailed",
    # Translators: this is in reference to a row in a table. If the user is in the
    # the first row of a table with five rows, the position is "row 1 of 5"
    _("row %(index)d of %(total)d"),
    ("index", "total"),
)

# Translators: This is for navigating document content by moving from table cell
# to table cell. This is the message presented when the user attempts to move to
# the left of the current cell and is already in the first column.
TABLE_ROW_BEGINNING = presentables.Message("table-row-beginning", _("Beginning of row."))

# Translators: This is for navigating document content by moving from table cell
# to table cell. This is the message presented when the user attempts to move to
# the right of the current cell and is already in the last column.
TABLE_ROW_END = presentables.Message("table-row-end", _("End of row."))

# Translators: This message is presented to the user to confirm that he/she just
# deleted a table row.
TABLE_ROW_DELETED = presentables.Message("table-row-deleted", _("Row deleted."))

TABLE_ROW_DELETED_FROM_END = presentables.Message(
    "table-row-deleted-from-end",
    # Translators: This message is presented to the user to confirm that he/she just
    # deleted the last row of a table.
    _("Last row deleted."),
)

# Translators: This message is presented to the user to confirm that he/she just
# inserted a table row.
TABLE_ROW_INSERTED = presentables.Message("table-row-inserted", _("Row inserted."))

TABLE_ROW_INSERTED_AT_END = presentables.Message(
    "table-row-inserted-at-end",
    # Translators: This message is presented to the user to confirm that he/she just
    # inserted a table row at the end of the table. This typically happens when the
    # user presses Tab from within the last cell of the table.
    _("Row inserted at the end of the table."),
)

# Translators: this message is spoken to announce that a table row just became selected
# (e.g as a result of navigation via Shift + Arrows). The string substitution is the row
# label (e.g. "2").
TABLE_ROW_SELECTED = presentables.Message("table-row-selected", _("Row %s selected"), ("row",))

TABLE_ROW_RANGE_SELECTED = presentables.Message(
    "table-row-range-selected",
    # Translators: this message is spoken to announce that multiple table rows just
    # became selected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the label of the first row in the range. The second string
    # substitution is the label of the last row in the range. An example message for
    # Calc would be "Rows 2 through 10 selected".
    _("Rows %s through %s selected"),
    ("first", "last"),
)

TABLE_ROW_RANGE_UNSELECTED = presentables.Message(
    "table-row-range-unselected",
    # Translators: this message is spoken to announce that multiple table rows just
    # became unselected (e.g as a result of navigation via Shift + Arrows). The first
    # string substitution is the label of the first row in the range. The second string
    # substitution is the label of the last row in the range. An example message for
    # Calc would be "Rows 2 through 10 unselected".
    _("Rows %s through %s unselected"),
    ("first", "last"),
)

TABLE_ROW_UNSELECTED = presentables.Message(
    "table-row-unselected",
    # Translators: this message is spoken to announce that a table row just became
    # unselected (e.g as a result of navigation via Shift + Arrows). The string
    # substitution is the row label (e.g. "2").
    _("Row %s unselected"),
    ("row",),
)

# Translators: when the user selects (highlights) text in a document, Orca lets
# them know.
TEXT_SELECTED = presentables.Message("text-selected", C_("text", "selected"))

# Translators: when the user unselects (un-highlights) text in a document, Orca
# lets them know.
TEXT_UNSELECTED = presentables.Message("text-unselected", C_("text", "unselected"))

# Translators: Orca has a feature to speak the time when the user presses a
# shortcut key. This is one of the alternative formats that the user may wish
# it to be presented with.
TIME_FORMAT_24_HMS_WITH_WORDS = _("%H hours, %M minutes and %S seconds")

# Translators: Orca has a feature to speak the time when the user presses a
# shortcut key. This is one of the alternative formats that the user may wish
# it to be presented with.
TIME_FORMAT_24_HM_WITH_WORDS = _("%H hours and %M minutes")

# Translators: this is information about a unicode character reported to the
# user.  The value is the unicode number value of this character in hex.
UNICODE = presentables.Message("unicode", _("Unicode %s"), ("code",))

# Translators: This string is presented when an application's undo command is
# used in a document resulting in a change to that document's contents.
UNDO = presentables.Message("undo", C_("command", "undo"))

# Translators: This string is presented when an application's redo command is
# used in a document resulting in a change to that document's contents.
REDO = presentables.Message("redo", C_("command", "redo"))

# Translators: This message presents the Orca version number.
VERSION = presentables.Message("version", _("Screen reader version %s.") % version)

# Translators: This is presented when the user has navigated to a line with only
# whitespace characters (space, tab, etc.) on it.
WHITE_SPACE = presentables.Message("white-space", _("white space"))

# Translators: when the user is attempting to locate a particular object and the
# top of a page or list is reached without that object being found, we "wrap" to
# the bottom and continue looking upwards. We need to inform the user when this
# is taking place.
WRAPPING_TO_BOTTOM = presentables.Message("wrapping-to-bottom", _("Wrapping to bottom."))

# Translators: when the user is attempting to locate a particular object and the
# bottom of a page or list is reached without that object being found, we "wrap"
# to the top and continue looking downwards. We need to inform the user when
# this is taking place.
WRAPPING_TO_TOP = presentables.Message("wrapping-to-top", _("Wrapping to top."))

# Translators, normally layered panes and tables have items in them. Thus it is
# noteworthy when this is not the case. This message is presented to the user to
# indicate the current layered pane or table contains zero items.
ZERO_ITEMS = presentables.Message("zero-items", _("0 items"))


def cell_span(rowspan: int, colspan: int) -> str:
    """Returns a string description of the cell span in a table."""

    span_string = ""
    if colspan > 1 and rowspan > 1:
        # Translators: The cell here refers to a cell within a table within a
        # document. We need to announce when the cell occupies or "spans" more
        # than a single row and/or column.
        span_string = ngettext("Cell spans %d row", "Cell spans %d rows", rowspan) % rowspan

        # Translators: this represents the number of columns in a table.
        span_string += ngettext(" %d column", " %d columns", colspan) % colspan
    elif colspan > 1:
        # Translators: The cell here refers to a cell within a table within a
        # document. We need to announce when the cell occupies or "spans" more
        # than a single row and/or column.
        span_string = ngettext("Cell spans %d column", "Cell spans %d columns", colspan) % colspan
    elif rowspan > 1:
        # Translators: The cell here refers to a cell within a table within a
        # document. We need to announce when the cell occupies or "spans" more
        # than a single row and/or column.
        span_string = ngettext("Cell spans %d row", "Cell spans %d rows", rowspan) % rowspan

    return span_string


CELL_SPAN = presentables.Message("cell-span", cell_span, ("rowspan", "colspan"))


def character_count(count: int) -> str:
    """Returns a string description of the number of characters in a string."""

    # Translators: This message describes the number of characters in a string.
    return ngettext("%d characters", "%d characters", count) % count


CHARACTER_COUNT = presentables.Message("character-count", character_count, ("count",))


def selected_character_count(count: int) -> str:
    """Returns a string description of the number of selected characters in a string."""

    # Translators: This message describes the number of characters that were just
    # selected in a body of text.
    return ngettext("%d character selected", "%d characters selected", count) % count


SELECTED_CHARACTER_COUNT = presentables.Message(
    "selected-character-count", selected_character_count, ("count",)
)


def unselected_character_count(count: int) -> str:
    """Returns a string description of the number of unselected characters in a string."""

    # Translators: This message describes the number of characters that were just
    # unselected in a body of text.
    return ngettext("%d character unselected", "%d characters unselected", count) % count


UNSELECTED_CHARACTER_COUNT = presentables.Message(
    "unselected-character-count", unselected_character_count, ("count",)
)


def characters_too_long(count: int) -> str:
    """Returns a string description of the number of characters that don't fit in a cell."""

    # Translators: People can enter a string of text that is too wide to be
    # fully displayed in a spreadsheet cell. This message will be spoken if
    # such a cell is encountered.
    return ngettext("%d character too long", "%d characters too long", count) % count


CHARACTERS_TOO_LONG = presentables.Message("characters-too-long", characters_too_long, ("count",))


def dialog_count_braille(count: int) -> str:
    """Returns a string description for braille of the number of unfocused alerts and dialogs."""

    # Translators: This message informs the user how many unfocused alert and
    # dialog windows a newly (re)focused application has. It is added at the
    # end of a braille message containing the app which just claimed focus.
    return ngettext("(%d dialog)", "(%d dialogs)", count) % count


DIALOG_COUNT_BRAILLE = presentables.Message("dialog-count", dialog_count_braille, ("count",))


def dialog_count_speech(count: int) -> str:
    """Returns a string description for speech of the number of unfocused alerts and dialogs."""

    # Translators: This message informs the user how many unfocused alert and
    # dialog windows a newly (re)focused application has. It is added at the
    # end of a spoken message containing the app which just claimed focus.
    return ngettext("%d unfocused dialog", "%d unfocused dialogs", count) % count


DIALOG_COUNT_SPEECH = presentables.Message(DIALOG_COUNT_BRAILLE.id, dialog_count_speech, ("count",))


def file_size_bytes(size: int) -> str:
    """Returns a string description of the size of a file in bytes."""

    # Translators: This is the size of a file in bytes
    return ngettext("%d byte", "%d bytes", size) % size


FILE_SIZE_BYTES = presentables.Message("file-size-bytes", file_size_bytes, ("size",))


def files_found(count: int) -> str:
    """Returns a string description of the number of files found."""

    # Translators: This message informs the user hoq many files were found as
    # a result of a search.
    return ngettext("%d file found", "%d files found", count) % count


FILES_FOUND = presentables.Message("files-found", files_found, ("count",))


def form_count(count: int) -> str:
    """Returns a string description of the number of forms in a document."""

    # Translators: This message presents the number of forms in a document.
    return ngettext("%d form", "%d forms", count) % count


FORM_COUNT = presentables.Message("form-count", form_count, ("count",))


def heading_count(count: int) -> str:
    """Returns a string description of the number of headings in a document."""

    # Translators: This message presents the number of headings in a document.
    return ngettext("%d heading", "%d headings", count) % count


HEADING_COUNT = presentables.Message("heading-count", heading_count, ("count",))


def item_count(count: int) -> str:
    """Returns a string description of the number of items in a layered pane or table."""

    # Translators: This message presents the number of items in a layered pane
    # or table.
    return ngettext("%d item", "%d items", count) % count


ITEM_COUNT = presentables.Message("item-count", item_count, ("count",))


def landmark_count(count: int) -> str:
    """Returns a string description of the number of landmarks in a document."""

    # Translators: This message presents the number of landmarks in a document.
    # ARIA role landmarks are the W3C defined HTML tag attribute 'role' used to
    # identify important part of webpage like banners, main context, search etc.
    return ngettext("%d landmark", "%d landmarks", count) % count


LANDMARK_COUNT = presentables.Message("landmark-count", landmark_count, ("count",))


def items_found(count: int) -> str:
    """Returns a string description of the number of items found in a search."""

    # Translators: Orca has several commands that search for, and present a list
    # of, objects based on one or more criteria. This is a message that will be
    # presented to the user to indicate how many matching items were found.
    return ngettext("%d item found", "%d items found", count) % count


ITEMS_FOUND = presentables.Message("items-found", items_found, ("count",))


def leaving_n_blockquotes(count: int) -> str:
    """Returns a string description of the number of blockquotes being exited."""

    # Translators: This message is presented when a user is navigating within a
    # series of nested blockquotes, such as can be seen in deep email threads,
    # and then navigates out of several levels at once.
    return ngettext("Leaving %d blockquote.", "Leaving %d blockquotes.", count) % count


LEAVING_N_BLOCKQUOTES = presentables.Message(
    "leaving-n-blockquotes", leaving_n_blockquotes, ("count",)
)


def leaving_n_lists(count: int) -> str:
    """Returns a string description of the number of lists being exited."""

    # Translators: This message is presented when a user is navigating within a
    # series of nested lists and then navigates out of several levels at once.
    return ngettext("Leaving %d list.", "Leaving %d lists.", count) % count


LEAVING_N_LISTS = presentables.Message("leaving-n-lists", leaving_n_lists, ("count",))


def list_item_count(count: int) -> str:
    """Returns a string description of the number of items in a list."""

    if count == -1:
        # Translators: This message describes a list in web content for which the
        # size is unknown. Examples include unlimited scrolling news/article feeds
        # on social media sites, and message lists on services such as gmail where
        # you're currently viewing messages 1-100 out of some huge, unspecified
        # number. Normally Orca announces "list with n items" when the count is
        # known. This is the corresponding message for the unknown-count scenario.
        return _("List of unknown size")

    # Translators: This message describes a bulleted or numbered list.
    return ngettext("List with %d item", "List with %d items", count) % count


LIST_ITEM_COUNT = presentables.Message("list-item-count", list_item_count, ("count",))
LIST_SIZE_UNKNOWN = presentables.Message("list-size-unknown", list_item_count(-1))


def available_list_item_count(count: int) -> str:
    """Returns a string description of the number of available items in a list."""

    # Translators: This message describes the number of available items in a list which
    # also contains unavailable items. Available items are those which the user can
    # navigate to and interact with; unavailable items are insensitive.
    return ngettext("List with %d available item", "List with %d available items", count) % count


AVAILABLE_LIST_ITEM_COUNT = presentables.Message(
    "available-list-item-count", available_list_item_count, ("count",)
)


def nested_list_item_count(count: int) -> str:
    """Returns a string description of the number of items in a nested list."""

    # Translators: This message describes the number of items of a bulleted or numbered list
    # that is inside of another list.
    return ngettext("Nested list with %d item", "Nested list with %d items", count) % count


NESTED_LIST_ITEM_COUNT = presentables.Message(
    "nested-list-item-count", nested_list_item_count, ("count",)
)


def feed_article_count(count: int) -> str:
    """Returns a string description of the number of articles in a feed."""

    if count == -1:
        # Translators: This message describes a news/article feed whose size is
        # unknown, such as can be found on social media sites that have unlimited
        # scrolling, adding and/or removing items as the user moves up or down.
        # Normally Orca announces "feed with n articles" when the count is known.
        # This is the corresponding message for the unknown-count scenario.
        return _("Feed of unknown size")

    # Translators: This message describes the number of articles (news items,
    # social media posts, etc.) in a feed.
    return ngettext("Feed with %d article", "Feed with %d articles", count) % count


FEED_ARTICLE_COUNT = presentables.Message("feed-article-count", feed_article_count, ("count",))
FEED_SIZE_UNKNOWN = presentables.Message("feed-size-unknown", feed_article_count(-1))


def description_list_term_count(count: int) -> str:
    """Returns a string description of the number of terms in a description list."""

    # Translators: This message describes a description list.
    # See https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dl
    # Note that the "term" here corresponds to the "dt" element
    return (
        ngettext("Description list with %d term", "Description list with %d terms", count) % count
    )


DESCRIPTION_LIST_TERM_COUNT = presentables.Message(
    "description-list-term-count", description_list_term_count, ("count",)
)


def tab_list_item_count(count: int) -> str:
    """Returns a string description of the number of items in a tab list."""

    # Translators: A GtkNotebook (https://docs.gtk.org/gtk4/class.Notebook.html) is an
    # example of a "tab list". This message describes the tab list to the user.
    return ngettext("Tab list with %d tab", "Tab list with %d tabs", count) % count


TAB_LIST_ITEM_COUNT = presentables.Message("tab-list-item-count", tab_list_item_count, ("count",))


def value_count_for_term(count: int) -> str:
    """Returns a string description of the number of values for a term in a description list."""

    # Translators: This message describes a description list.
    # A given term ("dt" element) can have 0 or more values ("dd" elements).
    # This message presents the number values a particular term has.
    # See https://developer.mozilla.org/en-US/docs/Web/HTML/Element/dl
    return ngettext("%d value", "%d values", count) % count


VALUE_COUNT_FOR_TERM = presentables.Message(
    "value-count-for-term", value_count_for_term, ("count",)
)


def messages_count(count: int) -> str:
    """Returns a string description of the number of messages in a list."""

    # Translators: This message is presented to inform the user of the number of
    # messages in a list.
    return ngettext("%d message.\n", "%d messages.\n", count) % count


MESSAGES_COUNT = presentables.Message("messages-count", messages_count, ("count",))


def percentage(value: int) -> str:
    """Returns a string description of a percentage value."""

    # Translators: This message is presented to inform the user of the value of
    # a slider, progress bar, or other such component.
    return ngettext("%d percent.", "%d percent.", value) % value


PERCENTAGE = presentables.Message("percentage", percentage, ("value",))


def percent_read(value: int) -> str:
    """Returns a string description of the percentage of a document that has been read."""

    # Translators: This message announces the percentage of the document that
    # has been read. The value is calculated by knowing the index of the current
    # position divided by the total number of objects on the page.
    return ngettext("%d percent of document read", "%d percent of document read", value) % value


PERCENT_READ = presentables.Message("percent-read", percent_read, ("value",))


def pixel_count(n_pixels: int) -> str:
    """Returns a string description of the number of pixels in a measurement."""

    # Translators: this represents a text attribute expressed in pixels, such as
    # a margin, indentation, font size, etc.
    return ngettext("%d pixel", "%d pixels", n_pixels) % n_pixels


PIXEL_COUNT = presentables.Message("pixel-count", pixel_count, ("n_pixels",))


def repeated_char_count(repeated_char: str, count: int) -> str:
    """Returns a string description of the number of repeated characters in a line."""

    return ngettext(
        # Translators: Orca will tell you how many characters are repeated on a line
        # of text. For example: "22 space characters". The %d is the number and the
        # %s is the spoken word for the character.
        "%(count)d %(repeatChar)s character",
        "%(count)d %(repeatChar)s characters",
        count,
    ) % {"count": count, "repeatChar": repeated_char}


REPEATED_CHAR_COUNT = presentables.Message(
    "repeated-char-count", repeated_char_count, ("repeated_char", "count")
)


def selected_items_count(selected: int, total: int) -> str:
    """Returns a string description of the number of selected items in a group."""

    return ngettext(
        # Translators: This message is presented to indicate the number of selected
        # objects (e.g. icons) and the total number of those objects.
        "%(index)d of %(total)d item selected",
        "%(index)d of %(total)d items selected",
        total,
    ) % {"index": selected, "total": total}


SELECTED_ITEMS_COUNT = presentables.Message(
    "selected-items-count", selected_items_count, ("selected", "total")
)


def shortcuts_found_orca(count: int) -> str:
    """Returns a string description of the number of Orca commands found."""

    # Translators: This message is presented when the user is in a list of
    # Orca commands and their current keyboard shortcuts. It appears as the
    # title of the dialog containing the list.
    return (
        ngettext("%d Screen reader command found.", "%d Screen reader commands found.", count)
        % count
    )


SHORTCUTS_FOUND_ORCA = presentables.Message(
    "shortcuts-found-orca", shortcuts_found_orca, ("count",)
)


def spaces_count(count: int) -> str:
    """Returns a string description of the number of space characters in a string."""

    # Translators: This message is presented to inform the user of the number of
    # space characters in a string.
    return ngettext("%d space", "%d spaces", count) % count


SPACES_COUNT = presentables.Message("spaces-count", spaces_count, ("count",))


def tabs_count(count: int) -> str:
    """Returns a string description of the number of tab characters in a string."""

    # Translators: This message is presented to inform the user of the number of
    # tab characters in a string.
    return ngettext("%d tab", "%d tabs", count) % count


TABS_COUNT = presentables.Message("tabs-count", tabs_count, ("count",))


def table_count(count: int) -> str:
    """Returns a string description of the number of tables in a document."""

    # Translators: This message presents the number of tables in a document.
    return ngettext("%d table", "%d tables", count) % count


TABLE_COUNT = presentables.Message("table-count", table_count, ("count",))


def table_size(n_rows: int, n_columns: int) -> str:
    """Returns a string description of the size of a table."""

    if n_rows == -1:
        if n_columns == -1:
            # Translators: This message describes a table for which both the
            # number of rows and the number of columns are unknown. Normally
            # Orca announces the table dimensions (e.g. "table with 100 rows
            # 15 columns"). When both counts are unknown, it presents this.
            return _("table of unknown size")

        return (
            ngettext(
                # Translators: This message describes a table for which the number of
                # rows is unknown, but the number of columns is known. This might occur
                # in a vertically infinitely scrollable table or grid on the web.
                "table with %d column, row count unknown",
                "table with %d columns, row count unknown",
                n_columns,
            )
            % n_columns
        )

    if n_columns == -1:
        return (
            ngettext(
                # Translators: This message describes a table for which the number of
                # columns is unknown, but the number of rows is known. This might occur
                # in a horizontally infinitely scrollable table or grid on the web.
                "table with %d row, column count unknown",
                "table with %d rows, column count unknown",
                n_rows,
            )
            % n_rows
        )

    # Translators: this represents the number of rows in a table.
    row_string = ngettext("table with %d row", "table with %d rows", n_rows) % n_rows

    if n_columns == 0:
        return row_string

    # Translators: this represents the number of columns in a table.
    col_string = ngettext("%d column", "%d columns", n_columns) % n_columns

    return row_string + " " + col_string


TABLE_SIZE = presentables.Message("table-size", table_size, ("n_rows", "n_columns"))
TABLE_SIZE_UNKNOWN = presentables.Message("table-size-unknown", table_size(-1, -1))
TABLE_ROWS_UNKNOWN = presentables.Message(
    "table-rows-unknown", lambda n_columns: table_size(-1, n_columns), ("n_columns",)
)
TABLE_COLUMNS_UNKNOWN = presentables.Message(
    "table-columns-unknown", lambda n_rows: table_size(n_rows, -1), ("n_rows",)
)


def get_table_size_message(rows: int, columns: int) -> presentables.MessageText:
    """Only offers the dimensions we know as template fields."""

    if rows == -1:
        if columns == -1:
            return TABLE_SIZE_UNKNOWN
        return TABLE_ROWS_UNKNOWN % columns
    if columns == -1:
        return TABLE_COLUMNS_UNKNOWN % rows
    return TABLE_SIZE % (rows, columns)


def seconds_ago(count: int) -> str:
    """Returns a string description of how long ago something took place in seconds."""

    # Translators: This message informs the user how long ago something took
    # place in terms of seconds.
    return ngettext("%d second ago", "%d seconds ago", count) % count


SECONDS_AGO = presentables.Message("seconds-ago", seconds_ago, ("count",))


def minutes_ago(count: int) -> str:
    """Returns a string description of how long ago something took place in minutes."""

    # Translators: This message informs the user how long ago something took
    # place in terms of minutes.
    return ngettext("%d minute ago", "%d minutes ago", count) % count


MINUTES_AGO = presentables.Message("minutes-ago", minutes_ago, ("count",))


def hours_ago(count: int) -> str:
    """Returns a string description of how long ago something took place in hours."""

    # Translators: This message informs the user how long ago something took
    # place in terms of hours.
    return ngettext("%d hour ago", "%d hours ago", count) % count


HOURS_AGO = presentables.Message("hours-ago", hours_ago, ("count",))


def days_ago(count: int) -> str:
    """Returns a string description of how long ago something took place in days."""

    # Translators: This message informs the user how long ago something took
    # place in terms of days.
    return ngettext("%d day ago", "%d days ago", count) % count


DAYS_AGO = presentables.Message("days-ago", days_ago, ("count",))


def memory_usage_gb(used: float, total: float) -> str:
    """Returns a string description of the memory usage in GB."""

    # Translators: Orca has a command to report CPU and memory usage levels. This
    # message presents the amount of memory used and total amount in GB.
    return _("%(used).1f of %(total).1f GB used.") % {"used": used, "total": total}


MEMORY_USAGE_GB = presentables.Message("memory-usage-gb", memory_usage_gb, ("used", "total"))


def memory_usage_mb(used: float, total: float) -> str:
    """Returns a string description of the memory usage in MB."""

    # Translators: Orca has a command to report CPU and memory usage levels. This
    # message presents the amount of memory used and total amount in MB.
    return _("%(used).1f of %(total).1f MB used.") % {"used": used, "total": total}


MEMORY_USAGE_MB = presentables.Message("memory-usage-mb", memory_usage_mb, ("used", "total"))


def unvisited_link_count(count: int) -> str:
    """Returns a string description of the number of unvisited links in a document."""

    # Translators: This message presents the number of unvisited links in a
    # document.
    return ngettext("%d unvisited link", "%d unvisited links", count) % count


UNVISITED_LINK_COUNT = presentables.Message(
    "unvisited-link-count", unvisited_link_count, ("count",)
)


def visited_link_count(count: int) -> str:
    """Returns a string description of the number of visited links in a document."""

    # Translators: This message presents the number of visited links in a
    # document.
    return ngettext("%d visited link", "%d visited links", count) % count


VISITED_LINK_COUNT = presentables.Message("visited-link-count", visited_link_count, ("count",))
