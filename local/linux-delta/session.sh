# Only inside run.sh's disconnected, disposable Debian container.
set -eu
test -f /.dockerenv && test "$PWD" = /work || exit 2
test "$(ls /sys/class/net)" = lo
sha256sum -c >&2 <<'HASHES'
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
94c9501d7a255bd0d14e39d602c550c9211b9ab675590e481bd0938f7fb121e6  smoke.py
HASHES
tar xzf cua.gz
test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
sh platform/linux/build.sh >&2
CC=gcc CXX=g++ sh engine/build.sh /work/out >&2
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance
sh reference/platform/linux/build.sh >&2
export PYTHONPATH="$PYTHONPATH:/work/local/real-apps:/work/local/app-holdout"
dpkg-query -W mousepad galculator pluma libatk-bridge2.0-0 >&2
cc -std=c11 -O2 -Wall -Wextra -Werror -Iinclude local/linux-delta/test.c platform/linux/x11.c \
    $(pkg-config --cflags atspi-2) $(pkg-config --cflags --libs gio-2.0 json-glib-1.0 xcb xcb-res xcb-composite xcb-keysyms) -o out/test-delta
G_DEBUG=fatal-warnings ./out/test-delta >&2
XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR"
MD_LINUX_DELTA=1 timeout 15 xvfb-run -a dbus-run-session -- python3 local/linux-delta/live.py >&2
for trial in $(seq 1 "$1"); do
    case $((trial % 3)) in
        1) arms="before delta cua";;
        2) arms="delta cua before";;
        0) arms="cua before delta";;
    esac
    for task in ${2:-calc changed keys dialog cancel buttons edit pluma}; do
        for arm in $arms; do
            XDG_RUNTIME_DIR=$(mktemp -d)
            export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
            timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
                openbox >"$HOME/wm.log" 2>&1 &
                python3 local/linux-delta/trial.py "$@" >"$HOME/result"
            ' sh "$arm" "$task" "$trial" >&2
            cat "$HOME/result"
        done
    done
done
