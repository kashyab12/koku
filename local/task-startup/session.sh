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
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_QPA_PLATFORM=xcb
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance:/work/local/app-holdout
dpkg-query -W featherpad pluma libqt5gui5 python3 xvfb at-spi2-core >&2
for number in 27 64 38 93 52 15; do
    case "$number" in
        27) arms="cua mako ready" ;;
        93) arms="cua ready mako" ;;
        64) arms="mako ready cua" ;;
        52) arms="mako cua ready" ;;
        38) arms="ready mako cua" ;;
        *) arms="ready cua mako" ;;
    esac
    for app in featherpad pluma; do
        for arm in $arms; do
            XDG_RUNTIME_DIR=$(mktemp -d)
            chown nobody:nogroup "$XDG_RUNTIME_DIR"
            export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
            if setpriv --reuid=nobody --regid=nogroup --clear-groups timeout -k 5 90 \
                xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
                    openbox >"$HOME/wm.log" 2>&1 &
                    python3 local/task-startup/loop.py "$@" >"$HOME/result"
                ' sh "$arm" "$app" "$number" >&2 && test -s "$HOME/result"; then
                cat "$HOME/result"
            else
                printf '{"app":"%s","arm":"%s","number":%s,"model":"scripted","passed":false,"stage":"session","error":"Interrupted","tasks":[]}\n' "$app" "$arm" "$number"
                exit 1
            fi
        done
    done
done
