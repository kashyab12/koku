set -eu
test "$(ls /sys/class/net)" = lo
cc -std=c11 -Wall -Wextra -Werror -O2 -ffunction-sections -Wl,--gc-sections \
    -Iinclude -Iplatform/linux windows.c -o windows \
    $(pkg-config --cflags --libs gio-2.0 xcb xcb-res xcb-composite xcb-keysyms)
{ echo '#include <cstdlib>'; sed '/^int main()/,$d' engine/worker.cpp; cat budget.cpp; } |
    g++ -std=c++20 -O2 -Wall -Wextra -Werror -Iengine -x c++ - -o budget
{ sed '/^int32_t execute/,$d' engine/worker.cpp; echo "}"; cat worker-test.cpp; } |
    g++ -std=c++20 -O2 -Wall -Werror -ffunction-sections -Wl,--gc-sections -Iengine -x c++ - -o worker-test
