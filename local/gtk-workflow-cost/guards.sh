set -eu
test -f /.dockerenv && test "$PWD" = /work || exit 2
test "$(ls /sys/class/net)" = lo
export MD_LINUX_DELTA=1 MD_LINUX_TRANSITIONS=1
export PYTHONPATH=/work/engine:/work/platform/linux
python3 local/gtk-workflow-cost/test_targeted.py
python3 local/gtk-workflow-cost/test_check.py
mkdir -p out
# Use the current walker signature with the older, four-argument test.
sed 's/children_list, 0)/children_list, 0, 0, FALSE, FALSE)/g' local/linux-delta/test.c > local/gtk-workflow-cost/delta.c
flags=$(pkg-config --cflags atspi-2; pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms)
cc -std=c11 -O2 -Wall -Wextra -Werror -Iinclude local/gtk-workflow-cost/delta.c platform/linux/x11.c $flags -o out/test-delta
cc -std=c11 -O2 -Wall -Wextra -Werror -Iinclude local/office-matrix/test-guards.c platform/linux/x11.c $flags -Wl,--wrap=g_dbus_connection_call_sync -o out/test-guards
G_DEBUG=fatal-warnings out/test-guards
G_DEBUG=fatal-warnings out/test-delta
export GDK_BACKEND=x11 NO_AT_BRIDGE=0 GTK_A11Y=always
XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR"
timeout 15 xvfb-run -a dbus-run-session -- python3 local/linux-delta/live.py
sh platform/linux/run.sh
