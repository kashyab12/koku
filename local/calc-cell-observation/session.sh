set -eu
test -f /.dockerenv && test "$(uname -m)" = aarch64 && test "$(ls /sys/class/net)" = lo && test "$PWD" = /work || exit 1
export SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
export XDG_RUNTIME_DIR="$HOME"
echo "$HOME"
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 100 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
openbox >"$HOME/wm.log" 2>&1 &
python3 -u fixture.py
' </dev/null
