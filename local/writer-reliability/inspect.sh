set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
h=local/writer-reliability
sed '/^env, layout, arm =/,$d' "$h/trial.py" >"$h/observer.py"
sed -n '/^export /p' build >settings
. ./settings
export PYTHONPATH="$PYTHONPATH:/work/local/office-matrix"
for arm in mako cua; do
    XDG_RUNTIME_DIR=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
    export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
    setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
        openbox >"$HOME/wm.log" 2>&1 &
        python3 local/writer-reliability/inspect_long.py "$@"
    ' sh "$arm"
done
