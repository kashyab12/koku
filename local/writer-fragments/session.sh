set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
sed -n '/^export /p' build >settings
. ./settings
export PYTHONPATH="$PYTHONPATH:/work/local/office-matrix:/work/local/writer-reliability"
XDG_RUNTIME_DIR=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR"
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
    openbox >"$HOME/wm.log" 2>&1 &
    python3 local/writer-fragments/probe.py "$@"
' sh "$@"
if test -f "$HOME/primary.png"; then cp "$HOME/primary.png" /work/; fi
