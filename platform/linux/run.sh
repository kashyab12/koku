#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = case ]; then
    # A previous session's bus may still be unlinking its socket.
    export XDG_RUNTIME_DIR="$(mktemp -d "$XDG_RUNTIME_DIR/case.XXXXXXXX")"
    ./fixture "$2" >/dev/null &
    fixture=$!
    trap 'kill "$fixture" 2>/dev/null || true; wait "$fixture" 2>/dev/null || true' EXIT
    G_DEBUG=fatal-warnings ./test "$fixture" "$2"
    exit
fi
if [ "${1:-}" = suite ]; then
    if [ "$GDK_BACKEND" = wayland ]; then
        weston --backend=x11-backend.so --socket=md-test --idle-time=0 --log="$XDG_RUNTIME_DIR/weston.log" &
        compositor=$!
        unset DISPLAY
        trap 'kill "$compositor" || true; wait "$compositor" || true' EXIT
        export WAYLAND_DISPLAY="$XDG_RUNTIME_DIR/md-test"
        timeout 5 sh -c 'until [ -S "$WAYLAND_DISPLAY" ]; do sleep .02; done'
    fi
    if [ "$GDK_BACKEND" = x11 ]; then
        dbus-run-session -- sh ./run.sh case explicit-dialog
    fi
    for mode in normal toggle disabled readonly duplicate twin modal resize replace-control add-twin role-twin late-modal late-twin active; do
        dbus-run-session -- sh ./run.sh case "$mode"
    done
    exit
fi
flags="-std=c11 -Wall -Wextra -Werror ${CFLAGS:--O2}"
sh build.sh
cc $flags -I../../include test-label.c x11.c -o test-label -Wl,--wrap=g_dbus_connection_call_sync \
    $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
G_DEBUG=fatal-warnings ./test-label
cc $flags -I../../include test-web-dialog.c x11.c -o test-web-dialog \
    $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
G_DEBUG=fatal-warnings ./test-web-dialog
cc $flags fixture.c $(pkg-config --cflags --libs gtk+-3.0) -o fixture
cc $flags test.c -I../../include -L. -lmd_linux -Wl,-rpath,'$ORIGIN' $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 gdk-pixbuf-2.0) -o test
export XDG_RUNTIME_DIR="$(mktemp -d)"
trap 'rm -rf "$XDG_RUNTIME_DIR"' EXIT
export NO_AT_BRIDGE=0 GTK_A11Y=always
unset AT_SPI_BUS_ADDRESS DBUS_SESSION_BUS_ADDRESS WAYLAND_DISPLAY WAYLAND_SOCKET XDG_SESSION_TYPE
GDK_BACKEND=x11 xvfb-run -a -s "-screen 0 800x600x24 -extension Composite" dbus-run-session -- sh ./run.sh case no-composite
GDK_BACKEND=x11 xvfb-run -a -s "-screen 0 1280x1024x24 -noreset" sh ./run.sh suite
GDK_BACKEND=wayland xvfb-run -a -s "-screen 0 1280x1024x24 -noreset" sh ./run.sh suite
