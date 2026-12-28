set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
mkdir results
export PYTHONPATH=/work GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
trial() {
    name=$1-$2
    HOME=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
    export HOME XDG_RUNTIME_DIR="$HOME" CUA_DRIVER_RS_HOME="$HOME/cua"
    echo "$@" >>results/order
    rc=0
    setpriv --reuid=nobody --regid=nogroup --clear-groups timeout -k 5 90         xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
        openbox >"$HOME/wm.log" 2>&1 &
        /work/out/pair "$@"
    ' sh "$@" </dev/null >results/"$name".log 2>results/"$name".err || rc=$?
    echo "$name $rc" >>results/status
    if test -f "$HOME/proof.png"; then cp "$HOME/proof.png" "results/$name.png"; fi
}
while read -r n keys a b c; do
    for arm in "$a" "$b" "$c"; do trial "$n" "$arm" "$keys"; done
done <local/pluma-native-waits/plan
for arm in native direct; do
    trial 18 "$arm" x
    trial 57 "$arm" zq
done
trial 79 cua z
cat results/status
