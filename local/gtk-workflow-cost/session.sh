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
export PYTHONPATH="$PYTHONPATH:/work/local/real-apps:/work/local/app-holdout"
export PYTHONPATH="$PYTHONPATH:/work/platform/linux"
export MD_LINUX_DELTA=1 MD_LINUX_TRANSITIONS=1
dpkg-query -W mousepad galculator libatk-bridge2.0-0 >&2
for session in $(seq 1 "$1"); do
    for pair in $(seq 1 "$2"); do
        arms="mako cua"
        if test $(((session+pair)%2)) = 1; then arms="cua mako"; fi
        for task in ${3:-calc buttons dialog edit}; do
            order=0
            for arm in $arms; do
                order=$((order+1))
                XDG_RUNTIME_DIR=$(mktemp -d)
                export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
                if timeout 45 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
                    openbox >"$HOME/wm.log" 2>&1 &
                    exec python3 local/gtk-workflow-cost/trial.py "$@" >"$HOME/result"
                ' sh "$arm" "$task" "s$session" "$pair" "$order" >&2 && test -s "$HOME/result"; then
                    cat "$HOME/result"
                else
                    printf '{"v":1,"arm":"%s","task":"%s","session":"s%s","pair":%d,"order":%d,"status":"unknown"}\n' "$arm" "$task" "$session" "$pair" "$order"
                fi
            done
        done
    done
done
