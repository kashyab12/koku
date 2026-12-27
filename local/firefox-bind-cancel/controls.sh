set -eu
test "$(ls /sys/class/net)" = lo
grep -q 'rdinit=/bin/sh' /proc/cmdline
export PYTHONPATH=/work/engine
./budget
./worker-test
setpriv --reuid=nobody --regid=nogroup --clear-groups xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' ./windows
setpriv --reuid=nobody --regid=nogroup --clear-groups python3 -B stall.py
echo '{"controls":"passed"}'
