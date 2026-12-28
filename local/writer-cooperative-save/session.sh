set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
export SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export PYTHONPATH=/work/local/writer-logical-boundaries:/work/local/writer-reliability:/work/local/writer-fragments
HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
export HOME XDG_RUNTIME_DIR="$HOME"
setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 75 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset -nolisten tcp' dbus-run-session -- sh -ec '
    openbox >"$HOME/wm.log" 2>&1 &
    python3 -B local/writer-cooperative-save/experiment.py "$@"
' sh "$@"
if test -f "$HOME/primary.png"; then cp "$HOME/primary.png" /work/; fi
