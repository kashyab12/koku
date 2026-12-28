set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
sed -n '/^export /p' build >exports
. ./exports
export PYTHONPATH="$PYTHONPATH:/work/local/office-matrix"
export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
export XDG_RUNTIME_DIR="$HOME" CUA_DRIVER_RS_HOME="$HOME/cua"
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
    openbox >"$HOME/wm.log" 2>&1 &
    python3 local/calc-workbook-reliability/trial.py "$@"
' sh "$@" </dev/null
mkdir "$1"
cp "$HOME"/result.json "$HOME"/*.png "$HOME"/*.ods "$1/"
