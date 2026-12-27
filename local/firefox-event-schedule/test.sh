set -eu
test "$(ls /sys/class/net)" = lo
sh platform/linux/build.sh
cat platform/linux/driver.c controls.c | cc -std=c11 -O2 -Iinclude -Iplatform/linux -Wall -Wextra -Werror -ffunction-sections -Wl,--gc-sections -x c - $(pkg-config --cflags --libs atspi-2 gio-2.0 json-glib-1.0) -o /tmp/controls
/tmp/controls
python3 -B local/firefox-modal-scope/test.py
python3 -B test.py
sh worker-test.sh < worker-test.cpp
sh worker-test.sh < verification.cpp
python3 -B parity.py
