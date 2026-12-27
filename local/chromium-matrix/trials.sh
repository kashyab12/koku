set -eu
test "$(ls /sys/class/net)" = lo
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance:/work/local/app-holdout
for pair in cua:4172 mako:4172 mako:8236 cua:8236; do
    for app in chromium electron; do
        export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
        export XDG_RUNTIME_DIR="$HOME" CUA_DRIVER_RS_HOME="$HOME/cua"
        setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 180 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
            export ACCESSIBILITY_ENABLED=1
            gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus \
                --method org.freedesktop.DBus.Properties.Set org.a11y.Status IsEnabled "<true>"
            openbox >"$HOME/wm.log" 2>&1 &
            python3 local/chromium-matrix/matrix.py "$@" >"$HOME/result"
        ' sh "${pair%:*}" "$app" "${pair#*:}" >&2
        cat "$HOME/result"
    done
done
