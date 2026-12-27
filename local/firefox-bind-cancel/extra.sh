set -eu
test "$(ls /sys/class/net)" = lo
grep -q 'rdinit=/bin/sh' /proc/cmdline
setpriv --reuid=nobody --regid=nogroup --clear-groups xvfb-run -a ./reuse
setpriv --reuid=nobody --regid=nogroup --clear-groups env PYTHONPATH=/work/engine python3 -B frozen.py
echo '{"extra":"passed"}'
