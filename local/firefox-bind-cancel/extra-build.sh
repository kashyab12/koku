set -eu
test "$(ls /sys/class/net)" = lo
sed -i '/^    x_close(host);$/a\
    return 0;' windows.c
cc -std=c11 -Wall -Wextra -Werror -O2 -ffunction-sections -Wl,--gc-sections \
    -Iinclude -Iplatform/linux reuse.c -o reuse \
    $(pkg-config --cflags --libs gio-2.0 xcb xcb-res xcb-composite xcb-keysyms)
cp extra.sh local/desktop-matrix/trials.sh
sh local/desktop-matrix/session.sh
