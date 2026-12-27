set -eu
test -f /.dockerenv && test "$PWD" = /work && test "$(ls /sys/class/net)" = lo || exit 2
base=local/gtk-graph
sed '/^base=/,$d' local/chooser-cost/session.sh > setup
. ./setup
if test "${1:-}" = trace; then
    python3 "$base/trace.py"
    printf 'fresh 1 1\ngraph 1 2\n' > orders
else
    python3 -c 'import itertools
for b, arms in enumerate(itertools.permutations(("fresh", "graph", "cua")), 1):
    for order, arm in enumerate(arms, 1):
        print(arm, b, order)' > orders
fi
while read -r arm block order; do
    for task in chooser editor; do
        XDG_RUNTIME_DIR=$(mktemp -d)
        export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
        if timeout 45 xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
            openbox >"$HOME/wm.log" 2>&1 &
            exec python3 local/gtk-graph/bench.py "$@" >"$HOME/result"
        ' sh "$arm" "$block" "$order" 1 "$task" </dev/null >&2 && test -s "$HOME/result"; then
            cat "$HOME/result"
        else
            printf '{"arm":"%s","block":%d,"order":%d,"task":"%s","status":"unknown"}\n' "$arm" "$block" "$order" "$task"
        fi
    done
done < orders
