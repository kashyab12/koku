set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_QPA_PLATFORM=xcb
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance:/work/local/app-holdout
for i in $(seq 1 16); do
    if [ $((i%2)) = 0 ]; then arms="ready mako"; else arms="mako ready"; fi
    for arm in $arms; do
        export XDG_RUNTIME_DIR=$(mktemp -d)
        chown nobody:nogroup "$XDG_RUNTIME_DIR"
        export HOME="$XDG_RUNTIME_DIR"
        setpriv --reuid=nobody --regid=nogroup --clear-groups timeout -k 5 15 \
            xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
                openbox >"$HOME/wm.log" 2>&1 &
                python3 local/task-startup/probe.py "$1" >"$HOME/probe"
            ' sh "$arm" >&2
        cat "$HOME/probe"
    done
done
