project('orca',
  version: '52.alpha',
  meson_version: '>= 1.0.0',
)

python = import('python')
gnome = import('gnome')
i18n = import('i18n')

python_minimum_version = '3.11'
python3 = python.find_installation('python3', required: true)
if not python3.language_version().version_compare(f'>= @python_minimum_version@')
  error(f'Python @python_minimum_version@ or newer is required.')
endif

# Check versions without requiring development files for AT-SPI's private dependencies.
pkg_config = find_program('pkg-config', 'pkgconf')
pkg_config_env = environment({'PKG_CONFIG_PATH': get_option('pkg_config_path')})
if meson.has_external_property('pkg_config_libdir')
  pkg_config_env.set('PKG_CONFIG_LIBDIR', meson.get_external_property('pkg_config_libdir'))
endif
if meson.has_external_property('sys_root')
  pkg_config_env.set('PKG_CONFIG_SYSROOT_DIR', meson.get_external_property('sys_root'))
endif

foreach package : ['atspi-2', 'atk-bridge-2.0']
  result = run_command(pkg_config, '--modversion', package, env: pkg_config_env, check: false)
  if result.returncode() != 0
    error(f'Could not determine the version of @package@. ' + result.stderr().strip())
  endif
  version = result.stdout().strip()
  if not version.version_compare('>= 2.60.0')
    error(f'@package@ 2.60.0 or newer is required (found @version@).')
  endif
endforeach
dependency('pygobject-3.0', version: '>= 3.18')

# Verify the AT-SPI Python overrides are installed. See at-spi2-core#172.
libdir = python3.get_path('purelib').replace(python3.get_path('data'), get_option('prefix'))
atspi_override_command = ' '.join([
  'import sys;',
  'sys.path.insert(1, "' + libdir + '");',
  'import gi;',
  'gi.require_version("Atspi", "2.0");',
  'from gi.repository import Atspi;',
  'sys.exit(0 if Atspi.Accessible.__hash__.__module__ == "gi.overrides.Atspi" else 1)',
])
atspi_override_test = run_command(python3, '-c', atspi_override_command, check: false)
if atspi_override_test.returncode() != 0
  error('AT-SPI Python overrides (gi/overrides/Atspi.py) are not installed. '
        + 'Rebuild at-spi2-core with Python available at configure time.')
endif

# Hard Python module dependencies
dasbus_result = python.find_installation('python3', modules:['dasbus'], required: false)
if not dasbus_result.found()
  error('dasbus is required for D-Bus remote controller interface')
endif

# End users might not have the Gtk development libraries installed, making pkg-config fail.
# Therefore, check this dependency via python.
gtk_major_version = '3'
gtk_minor_version = '24'
gtk_command = ' '.join([
  'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk;',
  'print(f"{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}");',
  f'failed = Gtk.get_major_version() != @gtk_major_version@ or Gtk.get_minor_version() < @gtk_minor_version@;',
  'exit(failed)'
])
gtk_test = run_command(python3, '-c', gtk_command, check: false)
description = f'GTK @gtk_major_version@.@gtk_minor_version@'
version = gtk_test.stdout().strip()
if gtk_test.returncode() != 0
  error(f'@description@ failed (found @version@)')
endif

# Optional python modules with their descriptions
optional_modules = {
  'babel': 'language display names',
  'brlapi': 'braille output',
  'louis': 'contracted braille',
  'psutil': 'system information commands',
}

summary = {}
foreach module, description : optional_modules
  result = python.find_installation('python3', modules:[module], required: false)
  if result.found()
    summary += {description: f'yes (found @module@)'}
  else
    summary += {description: f'no (missing @module@)'}
  endif
endforeach

# Query AT-SPI's build dependencies without requiring libXRes on the build host.
requires = run_command(
  pkg_config, '--print-requires-private', 'atspi-2', env: pkg_config_env, check: false
)
xres = 'unknown'
if requires.returncode() == 0
  xres = 'xres' in requires.stdout().split() ? 'yes' : 'no'
endif
summary += {'AT-SPI built with libXRes (X11 mouse review)': xres}

# MathCAT support for presentation of math in speech and braille
mathcat_rules_dir = ''
if get_option('mathcat')
  cargo = find_program('cargo', required: false)
  if not cargo.found()
    error('MathML support comes from MathCAT. Install cargo or run setup with -Dmathcat=false.')
  endif
  subproject('mathcat-py')
  mathcat_rules_dir = get_option('prefix') / get_option('datadir') / 'mathcat' / 'Rules'
  summary += {'mathcat': 'yes (found cargo, building MathCATForPython)'}
else
  summary += {'mathcat': 'no (disabled)'}
endif

# Optional synthesizer services
speech_output = []
if python.find_installation('python3', modules:['speechd'], required: false).found()
  speech_output += ['speechd']
endif

# Experimental (checked via pkg-config)
if get_option('spiel')
  dependency('spiel-1.0',
            version: '>= 1.0.1',
           fallback: ['spiel', 'spiel_lib_dep'],
    default_options: [
      'docs=false',
      'tests=false',
      'werror=false',
    ],
  )
  speech_output += ['spiel']
endif

if speech_output.length() > 0
  summary += {'speech output': 'yes (found @0@)'.format(', '.join(speech_output))}
else
  summary += {'speech output': 'no (missing speechd, spiel)'}
endif

# Integration with session startup
systemd = dependency('systemd', required: false)
systemd_user_unit_dir = systemd.get_variable(
    'systemd_user_unit_dir',
    pkgconfig_define: ['prefix', get_option('prefix')],
    default_value: get_option('prefix') / 'lib' / 'systemd' / 'user'
)
install_data(
    'orca.service',
    install_dir: systemd_user_unit_dir
)
i18n.merge_file(
  input: 'orca.desktop.in',
  output: '@BASENAME@',
  type: 'desktop',
  po_dir: meson.project_source_root() / 'po',
  install: true,
  install_dir: get_option('datadir') / 'applications',
)
i18n.merge_file(
  input: 'orca-autostart.desktop.in',
  output: '@BASENAME@',
  type: 'desktop',
  po_dir: meson.project_source_root() / 'po',
  install: true,
  install_dir: get_option('sysconfdir') / 'xdg' / 'autostart',
)

gnome.post_install(
  glib_compile_schemas: true,
  gtk_update_icon_cache: true,
)

summary += {'Install dir': python.find_installation('python3').get_install_dir()}

subdir('docs')
subdir('help')
subdir('icons')
subdir('po')
subdir('src')
# The schemas generated in data depend on the list of library sources defined in src.
subdir('data')
subdir('tests')

summary(summary)

# This may be removed once Spiel is widely available
if get_option('force_fallback_for').contains('spiel')
  warning('Spiel is being built as a subproject that may need to be updated.\n\n' +
          '    See the README.md in this directory or in the Orca repository at:\n' +
          '    https://gitlab.gnome.org/GNOME/orca/blob/main/README.md#experimental-features\n')
endif
