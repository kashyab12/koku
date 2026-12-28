set -eu
here=local/writer-reliability
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
mkdir proofs
# Use the pinned build, hashes and exports without entering the old trial loop.
sed '/^: >results.jsonl/,$d' local/office-matrix/session.sh >build
envname=$1
set -- writer
. ./build
export PYTHONPATH="$PYTHONPATH:/work/local/office-matrix"
trial() {
    XDG_RUNTIME_DIR=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d) || return
    export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
    setpriv --reuid=nobody --regid=nogroup --clear-groups timeout 90 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
        openbox >"$HOME/wm.log" 2>&1 &
        python3 local/writer-reliability/trial.py "$@" >"$HOME/result"
    ' sh "$@" >&2 </dev/null || return
    test -s "$HOME/result" && cat "$HOME/result"
}
while read -r env layout arm; do
    test "$envname" = "$env" || continue
    if ! trial "$env" "$layout" "$arm"; then
        printf '{"env":"%s","layout":"%s","arm":"%s","passed":false,"stage":"wrapper","error":"setup, timeout or missing result, outcome uncertain"}\n' "$env" "$layout" "$arm"
    fi
    mkdir "proofs/$layout-$arm"
    for shot in "$HOME"/*.png; do
        if test -f "$shot"; then cp "$shot" "proofs/$layout-$arm/"; fi
    done
done <"$here/schedule"
