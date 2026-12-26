set -eu
export XDG_RUNTIME_DIR="$(mktemp -d)" NO_AT_BRIDGE=0 GTK_A11Y=always
export HOME="$XDG_RUNTIME_DIR" XDG_SESSION_TYPE="$GDK_BACKEND"
if [ "$GDK_BACKEND" = wayland ]; then
    weston --backend=x11-backend.so --socket=sample --idle-time=0 --log="$HOME/weston.log" &
    desktop=$!
    unset DISPLAY
    export WAYLAND_DISPLAY=sample
    timeout 5 sh -c 'until [ -S "$XDG_RUNTIME_DIR/sample" ]; do sleep .02; done'
else
    openbox >"$HOME/wm.log" 2>&1 &
    desktop=$!
fi
trap 'kill "$desktop" 2>/dev/null || true; wait "$desktop" 2>/dev/null || true' EXIT
PYTHONPATH=engine timeout 180 python3 -B local/duel/linux/bench.py "$1"
