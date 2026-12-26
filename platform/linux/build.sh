#!/bin/sh
set -eu
cd "$(dirname "$0")"
flags="-std=c11 -Wall -Wextra -Werror ${CFLAGS:--O2}"
cc $flags -I../../include -fPIC -shared driver.c x11.c -o libmd_linux.so \
   $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms) -Wl,-z,defs
