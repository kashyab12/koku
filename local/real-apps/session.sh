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
dpkg-query -W mousepad galculator >&2
if [ "${1:-}" = --paired ]; then
    sh reference/platform/linux/build.sh >&2
    exec python3 "$PWD/local/real-apps/paired.py" "${2:-4}"
fi
export MD_LINUX_TRANSITIONS=1
: >results.jsonl
for arm in cua mako mako cua; do
    for task in edit calc dialog buttons; do
        XDG_RUNTIME_DIR=$(mktemp -d)
        export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
        timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
            openbox >"$HOME/wm.log" 2>&1 &
            python3 local/real-apps/flows.py "$@" >>results.jsonl
        ' sh "$arm" "$task" >&2
    done
done
cat results.jsonl
