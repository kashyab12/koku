set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
export MD_LINUX_GRAPH=1
mkdir -p out
cc -std=c11 -Wall -Wextra -Werror -O2 -Iinclude local/gtk-graph/test.c platform/linux/x11.c \
    -o out/test-graph $(pkg-config --cflags atspi-2) \
    $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
export XDG_RUNTIME_DIR=$(mktemp -d)
export HOME=$XDG_RUNTIME_DIR NO_AT_BRIDGE=0 GTK_A11Y=always GDK_BACKEND=x11
timeout 30 xvfb-run -a dbus-run-session -- python3 local/gtk-graph/live.py
timeout 30 xvfb-run -a dbus-run-session -- sh -ec '
    openbox >"$HOME/wm.log" 2>&1 &
    exec python3 local/gtk-graph/chooser.py
'
sed '/^GDK_BACKEND=wayland/d' platform/linux/run.sh > platform/linux/xsuite
sh platform/linux/xsuite
