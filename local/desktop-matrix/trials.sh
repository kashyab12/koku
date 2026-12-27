set -eu
test "$(ls /sys/class/net)" = lo
export SHELL=/bin/sh GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance:/work/local/app-holdout
pairs="cua:4172 mako:4172 mako:8236 cua:8236"
if test "${DIAGNOSTIC:-0}" = 1; then pairs="mako:4172 mako:8236"; fi
for pair in $pairs; do
    for app in vscode firefox; do
        export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
        export XDG_RUNTIME_DIR="$HOME" CUA_DRIVER_RS_HOME="$HOME/cua"
        setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 360 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
            export ACCESSIBILITY_ENABLED=1
            gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus \
                --method org.freedesktop.DBus.Properties.Set org.a11y.Status IsEnabled "<true>"
            openbox >"$HOME/wm.log" 2>&1 &
            python3 local/desktop-matrix/tasks.py "$@" >"$HOME/result"
        ' sh "${pair%:*}" "$app" "${pair#*:}" >&2 || true
        if test -s "$HOME/result"; then
            cat "$HOME/result"
        else
            printf '{"app":"%s","arm":"%s","seed":"%s","passed":false,"failure":"session failed","tree_bytes":[],"steps_us":[]}\n' "$app" "${pair%:*}" "${pair#*:}"
        fi
    done
done
