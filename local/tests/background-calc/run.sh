set -eu
test -f /.dockerenv && test "$(ls /sys/class/net)" = lo && test "$PWD" = /work || exit 1
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
umask 077
export HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
export XDG_RUNTIME_DIR="$HOME"
echo "$HOME"
exec setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 45 xvfb-run -a -s '-screen 0 800x600x24 -noreset -nolisten tcp' sh -ec '
cd "$HOME"
openbox >wm.log 2>&1 &
wm=$!
until xprop -root _NET_CLIENT_LIST | grep -q WINDOW; do kill -0 "$wm"; sleep .01; done
KOKU_DISPOSABLE_XVFB=1 /work/editor &
editor=$!
until test -f ready; do kill -0 "$editor"; sleep .01; done
launch() {
    env -u DISPLAY -u XAUTHORITY SAL_USE_VCLPLUGIN=svp soffice --headless --nodefault --norestore --nofirststartwizard "-env:UserInstallation=file://$HOME/$1" "--accept=pipe,name=$1;urp;StarOffice.ComponentContext"
}
pipe() { echo calc$(tr -d - </proc/sys/kernel/random/uuid); }
pid() {
    while :; do
        found=$(pgrep -f "^/usr/lib/libreoffice/program/soffice.bin .*name=$1;" || true)
        test "$(echo "$found" | wc -l)" -eq 1 || exit 1
        if test -n "$found" && test -S "/tmp/OSL_PIPE_$(id -u)_$1"; then echo "$found"; return; fi
        sleep .02
    done
}
a=$(pipe)
b=$(pipe)
launch "$a" &
one=$!
launch "$b" &
two=$!
x=$(pid "$a")
y=$(pid "$b")
echo "writers=$x,$y"
grep -E "^Vm(HWM|RSS):" "/proc/$x/status" "/proc/$y/status"
wc -c foreground
env -u DISPLAY -u XAUTHORITY URE_BOOTSTRAP=vnd.sun.star.pathname:/usr/lib/libreoffice/program/fundamentalrc /work/test "$x" "$a" "$y" "$b" "${LAYOUT:-0}"
wc -c foreground
if test "${DROP_POSTCONDITION+x}" = x; then
    touch done
    wait "$editor"
    kill "$wm"
    exit 0
fi
wait "$one"
wait "$two"
test ! -e ".~lock.target.fods#"
test ! -e "/tmp/OSL_PIPE_$(id -u)_$a"
test ! -e "/tmp/OSL_PIPE_$(id -u)_$b"
touch done
wait "$editor"
kill "$wm"
'
