set -eu
export CUA_DRIVER_RS_TELEMETRY_ENABLED=0 CUA_TELEMETRY_ENABLED=0 CUA_DRIVER_RS_UPDATE_CHECK=0
export XDG_RUNTIME_DIR="$(mktemp -d)" NO_AT_BRIDGE=0 GTK_A11Y=always
export HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua" XDG_SESSION_TYPE="$GDK_BACKEND"
if [ "$GDK_BACKEND" = wayland ]; then
    weston --backend=x11-backend.so --socket=sample --idle-time=0 --log="$HOME/weston.log" &
    unset DISPLAY
    export WAYLAND_DISPLAY=sample CUA_DRIVER_RS_ENABLE_WAYLAND=1
    timeout 5 sh -c 'until [ -S "$XDG_RUNTIME_DIR/sample" ]; do sleep .02; done'
else
    openbox >"$HOME/wm.log" 2>&1 &
fi
desktop=$!
./cua-driver serve --embedded --socket "$HOME/upstream" >"$HOME/log" 2>&1 &
server=$!
trap 'kill "$server" "$desktop" 2>/dev/null || true; wait "$desktop" 2>/dev/null || true' EXIT
timeout 5 sh -c 'until [ -S "$HOME/upstream" ]; do sleep .02; done' || { head "$HOME/log"; exit 1; }
python3 experiments/linux-latest-benchmark/run.py
