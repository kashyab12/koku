set -eu
test "$(ls /sys/class/net)" = lo
cc -std=c11 -Wall -Wextra -Werror -O2 -ffunction-sections -Wl,--gc-sections \
    -Iinclude -Iplatform/linux windows.c -o windows \
    $(pkg-config --cflags --libs gio-2.0 xcb xcb-res xcb-composite xcb-keysyms)
cat >local/desktop-matrix/trials.sh <<'GUEST'
set -eu
test "$(ls /sys/class/net)" = lo
grep -q 'rdinit=/bin/sh' /proc/cmdline
setpriv --reuid=nobody --regid=nogroup --clear-groups xvfb-run -a -s '-screen 0 1280x1024x24 -noreset' ./windows
echo '{"controls":"passed"}'
GUEST
sh local/desktop-matrix/session.sh
