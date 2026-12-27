#!/bin/sh

set -eux -o pipefail

git clone --depth 1 https://gitlab.gnome.org/GNOME/at-spi2-core.git
cd at-spi2-core
mkdir _build

# The build runs two scanners at once, and one can delete the other's cached files.
export GI_SCANNER_DISABLE_CACHE=1

meson setup --prefix=/usr _build .
meson compile -C _build
meson install -C _build
