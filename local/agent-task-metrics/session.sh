# Only inside run.sh's disconnected, disposable Debian container.
set -eu
test -f /.dockerenv && test "$PWD" = /work || exit 2
test "$(ls /sys/class/net)" = lo
sha256sum -c >&2 <<'HASHES'
1811def87c98d5195efbd2016b8dda257029bc7b61f1d2b75190653ac91c3102  local/editor-task-cost/loop.py
b1250a39e215b1cce2c0cfe7c6c310e8db33b91ada12e353d49ed12a97348790  cua.gz
94c9501d7a255bd0d14e39d602c550c9211b9ab675590e481bd0938f7fb121e6  smoke.py
HASHES
tar xzf cua.gz
test "$(./cua-driver --version)" = "cua-driver 0.86.1-nightly.20261225.51723782266"
sh platform/linux/build.sh >&2
CC=gcc CXX=g++ sh engine/build.sh /work/out >&2
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 QT_QPA_PLATFORM=xcb
export GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 NO_AT_BRIDGE=0 GTK_A11Y=always LANG=C.UTF-8
export CUA_DRIVER_RS_TELEMETRY_ENABLED=false CUA_DRIVER_RS_UPDATE_CHECK=0
export PYTHONPATH=/work:/work/engine:/work/local/conformance:/work/local/app-holdout:/work/local/task-startup
dpkg-query -W featherpad pluma libqt5gui5 python3 xvfb at-spi2-core >&2
here=local/agent-task-metrics
sha256sum -c >&2 <<'PINS'
248dfc3911869ec493c76e65bf2fcf7f615828b0254c12b473182f0f81d3a707  weights/model.safetensors
8414cab924d8b9b33013f0d221c5862f365ee9be39c5c2bfae8a5a9e970478a6  weights/tokenizer.json
0daed7749b4f02b8f76240d5444551d7b08712dab4d0adb8239c56ba823bb7b4  weights/config.json
PINS
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH=$PYTHONPATH:/work/local/editor-task-cost:/work/lib
patch -s -o - local/editor-task-cost/loop.py < "$here/meter.patch" > "$here/measured.py"
wc -c cua-driver out/worker platform/linux/libmd_linux.so weights/* >&2
du -sb lib >&2
python3 "$here/schedule.py" > /work/plan
while read -r block number app arm mode; do
    XDG_RUNTIME_DIR=$(setpriv --reuid=nobody --regid=nogroup --clear-groups mktemp -d)
    export XDG_RUNTIME_DIR HOME="$XDG_RUNTIME_DIR" CUA_DRIVER_RS_HOME="$XDG_RUNTIME_DIR/cua"
    if setpriv --reuid=nobody --regid=nogroup --clear-groups timeout -k 5 90 \
        xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' dbus-run-session -- sh -ec '
            openbox >"$HOME/wm.log" 2>&1 &
            python3 local/agent-task-metrics/measured.py "$@" >"$HOME/result"
        ' sh "$arm" "$app" "$number" "$block" "$mode" >&2 && test -s "$HOME/result"; then
        cat "$HOME/result"
    else
        printf '{"block":%s,"app":"%s","arm":"%s","number":%s,"model":"scripted","passed":false,"stage":"session","error":"Interrupted","tasks":[]}\n' "$block" "$app" "$arm" "$number"
        exit 1
    fi
done < /work/plan
python3 "$here/footprint.py" >&2
